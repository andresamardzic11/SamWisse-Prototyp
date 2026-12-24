"""Turns raw Overture Maps / Copernicus files into compact arrays the Blender build reads.

Only needed if you want to refresh or re-crop the map; the results are committed in data/.
    python prep_data.py <folder with *.parquet and dem.tif>
Map data (c) OpenStreetMap contributors, Overture Maps Foundation (ODbL); DEM (c) DLR/Airbus, Copernicus.
"""
import sys, os, collections
import numpy as np, shapely, shapely.strtree
import pyarrow.parquet as pq
from geo import ll2xy, xy2ll, P

RAW = sys.argv[1] if len(sys.argv) > 1 else 'raw'
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(7)

# extent of the modelled city in local metres
X0, Y0, X1, Y1 = -8600, -5200, 7000, 6500


def tab(t, cols):
    tb = pq.read_table(f'{RAW}/{t}.parquet', columns=cols + ['geometry', 'bbox'])
    bb = tb['bbox'].combine_chunks()
    lo0, la0 = xy2ll(X0, Y0); lo1, la1 = xy2ll(X1, Y1)
    m = (bb.field('xmin').to_numpy() < lo1) & (bb.field('xmax').to_numpy() > lo0) & \
        (bb.field('ymin').to_numpy() < la1) & (bb.field('ymax').to_numpy() > la0)
    tb = tb.filter(m)
    g = shapely.from_wkb(tb['geometry'].to_numpy(zero_copy_only=False))
    g = shapely.transform(g, lambda c: np.c_[ll2xy(c[:, 0], c[:, 1])])
    return tb, g


def col(tb, c, fill=np.nan):
    a = tb[c].to_pylist()
    return np.array([fill if v is None else v for v in a], float)


def pack_polys(polys):
    """list of shapely Polygons -> flat arrays (coords, ring offsets, polygon->ring offsets)"""
    co, ro, po = [], [0], [0]
    n = 0; r = 0
    for p in polys:
        for ring in [p.exterior] + list(p.interiors):
            c = np.asarray(ring.coords)[:-1]
            co.append(c); n += len(c); ro.append(n); r += 1
        po.append(r)
    return np.concatenate(co).astype(np.float32), np.array(ro, np.int32), np.array(po, np.int32)


# --- the flight corridor (used only to choose level of detail) ----------------------------------
import flightplan
import flightplan as fp
path = shapely.LineString(flightplan.PLAN_LINE)

# --- buildings ----------------------------------------------------------------------------------
print('buildings')
bt, bg = tab('building', ['id', 'height', 'num_floors', 'class', 'subtype', 'has_parts', 'names', 'is_underground'])
pt, pg = tab('building_part', ['building_id', 'height', 'min_height', 'num_floors', 'is_underground'])
bid = np.array(bt['id'].to_pylist()); hasp = np.array([bool(v) for v in bt['has_parts'].to_pylist()])
bh = col(bt, 'height'); bf = col(bt, 'num_floors'); bcls = bt['class'].to_pylist(); bsub = bt['subtype'].to_pylist()
bname = [(n or {}).get('primary') for n in bt['names'].to_pylist()]
bug = np.array([bool(v) for v in bt['is_underground'].to_pylist()])
pb = np.array(pt['building_id'].to_pylist()); ph = col(pt, 'height'); pf = col(pt, 'num_floors'); pm = col(pt, 'min_height', 0.)
pug = np.array([bool(v) for v in pt['is_underground'].to_pylist()])
cls_of = dict(zip(bid, zip(bcls, bsub)))


def btype(c, s):
    if s == 'religious': return 3
    if c in ('office', 'commercial', 'hotel', 'hospital', 'public', 'government') or s in ('commercial', 'medical', 'civic'): return 1
    if s in ('industrial', 'transportation', 'service', 'outbuilding') or c in ('industrial', 'warehouse', 'storage_tank', 'roof', 'shed'): return 2
    return 0


# landmarks that get hand-built models: remove them from the generic city
LM = {'sagrada': (P(41.40362, 2.17440), 62), 'arc': (np.array([221.2, -550.7]), 14), 'glories': (P(41.40350, 2.18945), 26),
      'collserola': (P(41.41725, 2.11425), 30), 'tibidabo': (P(41.42215, 2.11875), 32), 'whotel': (P(41.36845, 2.19005), 46),
      'arts': (P(41.38690, 2.19655), 24), 'mapfre': (P(41.38780, 2.19740), 24), 'mnac': (P(41.36840, 2.15335), 92)}


def is_lm(cx, cy, rad):
    for k, (c, r) in LM.items():
        if (cx - c[0]) ** 2 + (cy - c[1]) ** 2 < r * r: return True
    return False


rec = []  # polygon, base, top, type, source index
bset = set(bid[hasp].tolist())
partset = set(pb.tolist())
cent = shapely.centroid(bg); bx = shapely.get_x(cent); by = shapely.get_y(cent); barea = shapely.area(bg)
bdist = shapely.distance(shapely.points(bx, by), path)
bidx = {b: i for i, b in enumerate(bid)}
far = 2600.
# parts
pc = shapely.centroid(pg); px = shapely.get_x(pc); py = shapely.get_y(pc); pa = shapely.area(pg)
pd_ = shapely.distance(shapely.points(px, py), path)
partarea = collections.defaultdict(float); farh = collections.defaultdict(float)
for i in range(len(pb)):
    if pug[i] or not np.isfinite(px[i]): continue
    f = pf[i]; h = ph[i] if np.isfinite(ph[i]) else (f * 3.15 + 1.2 if np.isfinite(f) and f > 0 else np.nan)
    if not np.isfinite(h) or h < 2: continue
    if pd_[i] < far:
        if pa[i] < 5 or is_lm(px[i], py[i], 0): continue
        c, s = cls_of.get(pb[i], (None, None))
        for q in (pg[i].geoms if pg[i].geom_type == 'MultiPolygon' else [pg[i]]):
            rec.append((q, pm[i] if pm[i] > 2 else 0., h, btype(c, s), pb[i]))
        partarea[pb[i]] += pa[i]
    else:
        partarea[pb[i]] += pa[i]; farh[pb[i]] += pa[i] * h
nparts = len(rec)
# whole buildings
eix = shapely.box(-2600, -900, 1300, 1500)
near = [i for i in range(len(bid)) if not bug[i] and np.isfinite(bx[i])]
unknown = []
for i in near:
    if is_lm(bx[i], by[i], 0) and barea[i] < 9000: continue
    if bcls[i] in ('storage_tank',) and barea[i] < 60: continue
    if bid[i] in partarea and partarea[bid[i]] > 0.35 * barea[i]:
        if bdist[i] < far: continue
        h = farh[bid[i]] / max(partarea[bid[i]], 1)
    elif np.isfinite(bh[i]): h = bh[i]
    elif np.isfinite(bf[i]) and bf[i] > 0: h = bf[i] * 3.15 + 1.2
    else: h = np.nan
    if h < 2: h = 3
    a = barea[i]
    if bdist[i] > far and a < 45: continue
    if a < 9: continue
    if not np.isfinite(h):
        if bdist[i] < far and a > 60: unknown.append(i); continue
        b = btype(bcls[i], bsub[i])
        h = rng.uniform(4, 9) if b == 2 or a < 70 else rng.choice([8, 11, 14, 17, 20])
    g = bg[i]
    for q in (g.geoms if g.geom_type == 'MultiPolygon' else [g]):
        rec.append((q, 0., h, btype(bcls[i], bsub[i]), bid[i]))
print('parts', nparts, 'records', len(rec), 'unknown height near path', len(unknown))
# Eixample lots without floor data: tall towards the street, low in the block interior
ug = [bg[i] for i in unknown]
bl = shapely.unary_union([g.buffer(1.0, join_style='mitre') for g in ug + [r[0] for r in rec if r[2] > 9 and path.distance(r[0].centroid) < far]]).buffer(-1.0, join_style='mitre')
blocks = [b for b in (bl.geoms if hasattr(bl, 'geoms') else [bl])]
inner = [shapely.Polygon(b.exterior).buffer(-24) for b in blocks]
inner = [g for g in inner if not g.is_empty and g.area > 60]
tree = shapely.STRtree(inner)
nsplit = 0
for i in unknown:
    g = bg[i].buffer(0); b = btype(bcls[i], bsub[i]); a = barea[i]
    h = float(rng.choice([5, 6, 6, 7, 7, 7, 8]) * 3.15 + 1.2) if b != 2 else rng.uniform(6, 14)
    hit = [inner[k] for k in tree.query(g, 'intersects')]
    if hit:
        core = shapely.unary_union(hit); lo = g.intersection(core); hi = g.difference(core.buffer(0.01)); nsplit += 1
    else: lo, hi = None, g
    for geo, hh in ((hi, h), (lo, 4.8)):
        if geo is None or geo.is_empty: continue
        if geo is hi and hit and geo.area < 40: hh = 4.8
        cut = [geo]
        if geo is hi and a > 1300 and b != 2 and hit:
            # one outline for a whole block: split it into lots so roofline and facades vary like the real thing
            X_ = fp.to_uv(np.asarray(geo.envelope.exterior.coords)); u_ = np.arange(X_[0].min(), X_[0].max() + 18, 17.) + rng.uniform(0, 9); v_ = np.arange(X_[1].min(), X_[1].max() + 18, 19.) + rng.uniform(0, 9)
            cut = [geo.intersection(shapely.Polygon([tuple(fp.uv(u0, v0)), tuple(fp.uv(u0, v0 + 19)), tuple(fp.uv(u0 + 17, v0 + 19)), tuple(fp.uv(u0 + 17, v0))])) for u0 in u_ - 17 for v0 in v_ - 19]
        for n_, cc in enumerate(cut):
            h2 = hh if len(cut) == 1 else float(rng.choice([5, 6, 6, 7, 7, 7, 8]) * 3.15 + 1.2)
            for q in (cc.geoms if hasattr(cc, 'geoms') else [cc]):
                if q.geom_type == 'Polygon' and q.area > 8: rec.append((q, 0., h2, b, f'{bid[i]}#{n_}' if len(cut) > 1 else bid[i]))
print('split', nsplit, 'total', len(rec))
geo = np.array([r[0] for r in rec], dtype=object)
c = shapely.centroid(geo); cx = shapely.get_x(c); cy = shapely.get_y(c)
d = shapely.distance(shapely.points(cx, cy), path)
tol = np.where(d < 350, 0.03, np.where(d < 1200, 0.25, np.where(d < far, 0.6, 2.0)))
geo = shapely.simplify(geo, tol)
ok = [i for i, g in enumerate(geo) if g.geom_type == 'Polygon' and not g.is_empty and g.area > 4]
ids = {b: k for k, b in enumerate(dict.fromkeys(r[4] for r in rec))}
co, ro, po = pack_polys([shapely.geometry.polygon.orient(geo[i], 1.0) for i in ok])
np.savez_compressed(f'{OUT}/buildings.npz', co=co, ro=ro, po=po, base=np.array([rec[i][1] for i in ok], np.float32),
                    top=np.array([rec[i][2] for i in ok], np.float32), typ=np.array([rec[i][3] for i in ok], np.int8),
                    bid=np.array([ids[rec[i][4]] for i in ok], np.int32), dist=d[ok].astype(np.float32))
print('buildings saved', len(ok), 'verts', len(co), 'near350', (d[ok] < 350).sum())

# --- roads --------------------------------------------------------------------------------------
print('roads')
st, sg = tab('segment', ['names', 'subtype', 'class', 'level_rules', 'road_flags', 'access_restrictions'])
W = dict(motorway=13, trunk=12, primary=12.5, secondary=10.5, tertiary=8, residential=7, living_street=5, unclassified=7,
         service=4, pedestrian=6, footway=2, cycleway=2.6, tram=6, standard_gauge=5, steps=2.5, path=1.6, track=2.5, subway=0)
RC = {k: i for i, k in enumerate(W)}
keep = []; rc = []; lev = []; one = []; nm = []
for i, (cl, lv, fl, ar, n) in enumerate(zip(st['class'].to_pylist(), st['level_rules'].to_pylist(), st['road_flags'].to_pylist(),
                                          st['access_restrictions'].to_pylist(), st['names'].to_pylist())):
    if cl not in W or sg[i].geom_type != 'LineString' or cl == 'subway': continue
    tun = any('is_tunnel' in (f['values'] or []) for f in (fl or []))
    l = 0
    for r in (lv or []): l = r['value'] or l
    if tun or l < 0: continue
    ow = any((a.get('when') or {}).get('heading') == 'backward' and a['access_type'] == 'denied' for a in (ar or []))
    keep.append(i); rc.append(RC[cl]); lev.append(l); one.append(ow); nm.append((n or {}).get('primary') or '')
g = shapely.simplify(sg[keep], 0.15)
off = np.cumsum([0] + [shapely.get_num_coordinates(x) for x in g]).astype(np.int32)
np.savez_compressed(f'{OUT}/roads.npz', co=shapely.get_coordinates(g).astype(np.float32), off=off, cls=np.array(rc, np.int8),
                    lev=np.array(lev, np.int8), oneway=np.array(one), names=np.array(nm), classes=np.array(list(W)), widths=np.array(list(W.values()), np.float32))
print('roads', len(keep), 'oneway', np.sum(one))

# --- points: trees, lamps, furniture --------------------------------------------------------------
lt, lg = tab('land', ['class', 'subtype'])
lc = np.array([x or '' for x in lt['class'].to_pylist()])
pts = lambda g: np.c_[shapely.get_x(g), shapely.get_y(g)].astype(np.float32)
isp = shapely.get_type_id(lg) == 0
trees = pts(lg[(lc == 'tree') & isp])
it, ig = tab('infrastructure', ['class', 'subtype'])
ic = np.array([x or '' for x in it['class'].to_pylist()]); cp = pts(shapely.centroid(ig))
poi = {k: cp[ic == k] for k in ('street_lamp', 'traffic_signals', 'bus_stop', 'bench', 'crossing', 'subway_station', 'bicycle_rental', 'recycling', 'waste_basket')}
# extra trees in woods and parks that have no individually mapped trees
ut, ugm = tab('land_use', ['class', 'subtype']); uc = np.array([x or '' for x in ut['class'].to_pylist()])
np.savez_compressed(f'{OUT}/points.npz', trees=trees, **poi)
print('trees', len(trees), {k: len(v) for k, v in poi.items()})

# --- areas ----------------------------------------------------------------------------------------
wt, wg = tab('water', ['class', 'subtype']); wc = np.array([x or '' for x in wt['class'].to_pylist()])
box = shapely.box(X0, Y0, X1, Y1)
KIND = {'park': 1, 'garden': 1, 'grass': 1, 'forest': 2, 'wood': 2, 'scrub': 2, 'heath': 2, 'pedestrian': 3, 'plaza': 3, 'playground': 4, 'pitch': 5, 'sand': 6, 'beach': 6,
        'cemetery': 1, 'flowerbed': 1, 'village_green': 1, 'dog_park': 4, 'golf_course': 1, 'grassland': 1, 'meadow': 1, 'recreation_ground': 1,
        'water': 7, 'pond': 7, 'lake': 7, 'river': 7, 'basin': 7, 'reservoir': 7, 'dock': 7, 'swimming_pool': 8, 'reflecting_pool': 7}
A = []; K = []
for gg, cc in ((lg, lc), (ugm, uc), (wg, wc)):
    for x, k in zip(gg, cc):
        if k in KIND and x.geom_type in ('Polygon', 'MultiPolygon'):
            x = x.intersection(box) if not box.contains(x) else x
            for q in (x.geoms if hasattr(x, 'geoms') else [x]):
                if q.geom_type == 'Polygon' and q.area > (12 if k != 'swimming_pool' else 25):
                    A.append(q); K.append(KIND[k])
A = shapely.simplify(np.array(A, dtype=object), 0.3); ok = [i for i, a in enumerate(A) if a.geom_type == 'Polygon' and not a.is_empty]
co, ro, po = pack_polys([A[i] for i in ok]); np.savez_compressed(f'{OUT}/areas.npz', co=co, ro=ro, po=po, kind=np.array(K)[ok].astype(np.int8))
print('areas', len(ok), collections.Counter(np.array(K)[ok].tolist()))
big = shapely.box(X0 - 26000, Y0 - 26000, X1 + 26000, Y1 + 26000)
sea = [x for x, k in zip(wg, wc) if k in ('ocean', 'sea') and x.geom_type in ('Polygon', 'MultiPolygon')]
print('sea polys', len(sea), [round(s.area / 1e6, 1) for s in sea])
sea = shapely.simplify(shapely.unary_union(sea).intersection(big), 0.8)
sp = [q for q in (sea.geoms if hasattr(sea, 'geoms') else [sea]) if q.geom_type == 'Polygon' and q.area > 500]
co, ro, po = pack_polys(sp); np.savez_compressed(f'{OUT}/sea.npz', co=co, ro=ro, po=po)
piers = [x for x, k in zip(ig, ic) if k in ('pier', 'quay', 'breakwater', 'groyne') and x.geom_type in ('Polygon', 'MultiPolygon')]
print('sea parts', len(sp), 'piers', len(piers))

# --- terrain --------------------------------------------------------------------------------------
import rasterio
from scipy import ndimage as ndi
with rasterio.open(f'{RAW}/dem.tif') as r:
    step = 40.
    xs = np.arange(X0 - 6000, X1 + 6000 + 1, step); ys = np.arange(Y0 - 3000, Y1 + 9000 + 1, step)
    lo0, la0 = xy2ll(xs[0], ys[0]); lo1, la1 = xy2ll(xs[-1], ys[-1])
    win = rasterio.windows.from_bounds(lo0, la0, lo1, la1, r.transform); a = r.read(1, window=win, boundless=True, fill_value=0)
    T = r.window_transform(win)
    gx, gy = np.meshgrid(xs, ys); lo, la = xy2ll(gx, gy); c_, r_ = ~T * (lo, la)
    # the DEM is a surface model: a min filter plus smoothing approximates the bare ground
    m = ndi.gaussian_filter(ndi.minimum_filter(a, 5), 2.0)
    z = ndi.map_coordinates(m, [r_, c_], order=1, mode='nearest'); zraw = ndi.map_coordinates(ndi.gaussian_filter(a, 1.0), [r_, c_], order=1, mode='nearest')
np.savez_compressed(f'{OUT}/terrain.npz', x=xs.astype(np.float32), y=ys.astype(np.float32), z=np.round(z, 1).astype(np.float32), zraw=np.round(zraw, 1).astype(np.float32))
for k, ll in dict(arc=(41.39105, 2.18060), tetuan=(41.39475, 2.17555), sagrada=(41.4036, 2.1744), glories=(41.4035, 2.1894), gracia=(41.4036, 2.1560), tibi=(41.4225, 2.1187)).items():
    q = P(*ll); i = int((q[1] - ys[0]) / step); j = int((q[0] - xs[0]) / step); print('elev', k, round(float(z[i, j]), 1), round(float(zraw[i, j]), 1))
