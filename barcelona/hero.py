"""Which building walls face the camera corridor: these get real modelled facades (street.py), the generic city skips them."""
import numpy as np, shapely, os, pickle
import rasters, flightplan as fp
from kit import CACHE

# areas in which the camera is at street level (local metres)
BOULEVARD = shapely.LineString([fp.uv(20, 0), fp.uv(590, -4)]).buffer(74, cap_style='flat')
PROMENADE = shapely.LineString([fp.uv(-345, 0), fp.uv(30, 0)]).buffer(88, cap_style='flat')
SAGRADA = shapely.Point(-268, 895).buffer(172)
MARINA = shapely.LineString([(-172, 819), (30, 605)]).buffer(40, cap_style='flat')
DIAGONAL = shapely.LineString([fp.diag(-24, 0), fp.diag(482, 0)]).buffer(47, cap_style='flat')
ZONES = [BOULEVARD, PROMENADE, SAGRADA, MARINA, DIAGONAL]


def edges():
    """-> dict of arrays: p0, p1 (n,2), z0, z1, bid, zone; outward normal is to the right of p0->p1 for CCW rings."""
    fn = f'{CACHE}/hero_edges.pkl'
    if os.path.exists(fn) and os.path.getmtime(fn) > max(os.path.getmtime(f) for f in (__file__, fp.__file__, rasters.__file__)): return pickle.load(open(fn, 'rb'))
    b = rasters.load('buildings'); co, ro, po = b['co'].astype(float), b['ro'], b['po']; z = shapely.unary_union(ZONES).buffer(30); near = []
    for i in np.where(b['dist'] < 190)[0]:
        ring = co[ro[po[i]]:ro[po[i] + 1]]; pg = shapely.Polygon(ring)
        if pg.is_valid and pg.intersects(z): near.append((i, ring, pg))
    solid = [n[2].area > 45 and not n[2].buffer(-2.3).is_empty for n in near]   # thin slivers cannot hold rooms
    polys = np.array([n[2] for n in near], dtype=object); tops = np.array([b['top'][n[0]] for n in near]); tree = shapely.STRtree(polys); out = []
    for k, (i, ring, pg) in enumerate(near):
        if not solid[k]: continue
        # merge almost collinear vertices first
        r = np.asarray(pg.simplify(0.35).exterior.coords)
        if not shapely.LinearRing(r).is_ccw: r = r[::-1]
        for a, c in zip(r[:-1], r[1:]):
            L = np.hypot(*(c - a))
            if L < 2.4: continue
            d = (c - a) / L; n = np.array([d[1], -d[0]]); mid = (a + c) / 2
            zi = next((j for j, Z in enumerate(ZONES) if Z.contains(shapely.Point(mid + n * 1.5))), None)
            if zi is None: continue
            # neighbours directly in front of the wall hide its lower part
            hid = 0.0; test = [shapely.Point(mid + n * o + d * s * L * .3) for o in (.8, 5.0) for s in (-1, 0, 1)]
            for t_, pt in enumerate(test):
                for j in tree.query(pt, 'intersects'):
                    if j != k: hid = max(hid, tops[j])
            if tops[k] - hid < 3 or hid > 2.0: continue
            out.append((*a, *c, b['base'][i], b['top'][i], b['bid'][i], zi, i))
    A = np.array(out); r = dict(p0=A[:, :2], p1=A[:, 2:4], z0=A[:, 4], z1=A[:, 5], bid=A[:, 6].astype(int), zone=A[:, 7].astype(int), rec=A[:, 8].astype(int))
    pickle.dump(r, open(fn, 'wb')); return r


if __name__ == '__main__':
    fn = f'{CACHE}/hero_edges.pkl'; os.path.exists(fn) and os.remove(fn)
    e = edges(); L = np.hypot(*(e['p1'] - e['p0']).T); print('hero walls', len(L), 'length', L.sum().round(), 'buildings', len(set(e['bid'].tolist())), np.bincount(e['zone']))
