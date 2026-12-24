"""Top-down maps: ground colour and a baked street-light map. The light map lights the whole city without a single real lamp,
which keeps the far city noise-free and cheap to render."""
import os, sys, math, hashlib
import numpy as np
from PIL import Image, ImageDraw
from scipy import fft as sfft
import shapely
import flightplan as fp


def put(im, kind, tag):
    """write a texture in one go, so that an interrupted build never leaves half a file behind"""
    im.save(f'{CACHE}/_{kind}_{tag}.tmp', 'PNG'); os.replace(f'{CACHE}/_{kind}_{tag}.tmp', f'{CACHE}/{kind}_{tag}.png')


HERE = os.path.dirname(os.path.abspath(__file__)); DATA = os.path.join(HERE, 'data')
CACHE = os.environ.get('BCN_CACHE', os.path.join(os.path.dirname(HERE), 'cache')); os.makedirs(CACHE, exist_ok=True)
Image.MAX_IMAGE_PIXELS = None
INNER = (-1750., -2250., 2250., 2150., 7168)     # x0, y0, x1, y1, pixels wide
OUTER = (-8600., -5200., 7000., 6500., 6240)
LIGHT_MAX = 6.0


_L = {}


def load(n):
    # NpzFile decompresses on every access, so keep plain arrays
    if n not in _L:
        with np.load(os.path.join(DATA, n + '.npz')) as z: _L[n] = {k: z[k] for k in z.files}
        if n == 'buildings': _L[n] = _drop(_L[n], DROP); _L[n]['dist'] = _dist(_L[n])
    return _L[n]


def _dist(b):
    """distance of every building to the flight path: decides how much detail it gets"""
    import shapely, flightplan
    co, ro, po = b['co'], b['ro'], b['po']; first = ro[po[:-1]]; n = ro[po[:-1] + 1] - first; i = np.repeat(np.arange(len(n)), n); j = np.arange(len(i)) - np.repeat(np.r_[0, np.cumsum(n)[:-1]], n) + np.repeat(first, n)
    d = shapely.distance(shapely.points(co[j].astype(float)), shapely.LineString(flightplan.PLAN_LINE)); out = np.full(len(n), 1e9); np.minimum.at(out, i, d); return out.astype(np.float32)


DROP = [(167., -481.)]     # mapped huts that are replaced by modelled street furniture (the news stand at Arc de Triomf)


def _drop(b, pts):
    co, ro, po = b['co'], b['ro'], b['po']; f = ro[po[:-1]]; keep = np.ones(len(po) - 1, bool)
    for p in pts: d = np.hypot(*(co[f] - p).T); c = np.where((d < 9) & (b['top'] < 7))[0]; keep[c] = False
    rk = np.repeat(keep, np.diff(po)); ck = np.repeat(rk, np.diff(ro)); r = {k: v[keep] for k, v in b.items() if k not in ('co', 'ro', 'po')}
    r.update(co=co[ck], ro=np.r_[0, np.cumsum(np.diff(ro)[rk])].astype(ro.dtype), po=np.r_[0, np.cumsum(np.diff(po)[keep])].astype(po.dtype)); return r


def kelvin_rgb(t):
    from math import log
    t = t / 100.0
    r = 255 if t <= 66 else 329.7 * (t - 60) ** -0.1332
    g = 99.47 * log(t) - 161.12 if t <= 66 else 288.12 * (t - 60) ** -0.0755
    b = 255 if t >= 66 else (0 if t <= 19 else 138.52 * log(t - 10) - 305.04)
    c = np.clip(np.array([r, g, b]) / 255.0, 0, 1) ** 2.2
    return c / (c @ [0.2126, 0.7152, 0.0722])


def h01(s, k=0): return int(hashlib.md5(f'{s}{k}'.encode()).hexdigest()[:8], 16) / 0xffffffff


KELV = [2000, 2150, 2400, 2700, 2900, 3000, 3200, 4000]


def road_lamps():
    """Lamp positions along all streets: (x, y, height, intensity, kelvin). Mapped lamps are used where they exist."""
    r = load('roads'); co, off, cls, names, W = r['co'], r['off'], r['cls'], r['names'], r['widths']; cn = list(r['classes'])
    inten = dict(motorway=1.5, trunk=1.5, primary=1.45, secondary=1.25, tertiary=1.1, residential=.95, living_street=.75, unclassified=.8, service=.4, pedestrian=.8, footway=0, cycleway=0)
    out = []; rng = np.random.default_rng(3)
    for i in range(len(cls)):
        c = cn[cls[i]]; I = inten.get(c, 0)
        if I <= 0: continue
        p = co[off[i]:off[i + 1]].astype(float); s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
        if s[-1] < 6: continue
        step = 30. if c in ('motorway', 'trunk', 'service') else 25.
        t = np.arange((s[0] + step * .5) if s[-1] > step else s[-1] / 2, s[-1], step)
        x = np.interp(t, s, p[:, 0]); y = np.interp(t, s, p[:, 1]); k = np.clip(np.searchsorted(s, t, 'right') - 1, 0, len(p) - 2)
        d = p[k + 1] - p[k]; d /= np.maximum(np.hypot(*d.T), 1e-6)[:, None]; n = np.c_[d[:, 1], -d[:, 0]]
        side = np.where(np.arange(len(t)) % 2 == 0, 1, -1); o = W[cls[i]] / 2 + 1.2
        key = names[i] or f'r{i // 7}'; kv = KELV[int(h01(key) * 7.999)]
        out.append(np.c_[x + n[:, 0] * o * side, y + n[:, 1] * o * side, np.full(len(t), 9. if I > .9 else 6.), np.full(len(t), I) * rng.uniform(.8, 1.2, len(t)), np.full(len(t), kv)])
    L = np.concatenate(out)
    q = load('points')['street_lamp'].astype(float); L2 = np.c_[q, np.full(len(q), 6.), np.full(len(q), .7) * rng.uniform(.7, 1.2, len(q)), rng.choice([2200, 2700, 3000, 3500], len(q))]
    t = shapely.STRtree(shapely.points(L[:, :2])); near = t.query(shapely.points(L2[:, :2]), 'dwithin', 13.0)[0]
    keep = np.ones(len(L2), bool); keep[near] = False; A = np.concatenate([L, L2[keep]]); A = np.concatenate([np.c_[A, np.ones(len(A))], park_lamps(r, cn, A), floodlights()]); return A


def park_lamps(r, cn, have, step=27.0):
    """Warm lanterns along the paths of the parks.  Last column: 1 = the lamp itself is visible, 0 = only its light (floodlights)."""
    a = load('areas'); P = [shapely.Polygon(q[0]).buffer(0) for i, q in polys(a) if a['kind'][i] in (1, 3)]; P = [g for g in P if g.area > 3000 and abs(g.centroid.x - 150) < 1900 and abs(g.centroid.y + 350) < 1900]; T = shapely.STRtree(P); rng = np.random.default_rng(17); out = []; cell = {(int(x // 12), int(y // 12)) for x, y in have[:, :2]}
    for i in range(len(r['cls'])):
        if cn[r['cls'][i]] not in ('footway', 'path', 'pedestrian', 'track'): continue
        p = r['co'][r['off'][i]:r['off'][i + 1]].astype(float)
        if len(p) < 2 or abs(p[0, 0] - 150) > 2200 or abs(p[0, 1] + 350) > 2200 or not len(T.query(shapely.Point(p[len(p) // 2]), 'intersects')): continue
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
        for t in np.arange(min(step / 2, s[-1] / 2), s[-1], step):
            q = np.array([np.interp(t, s, p[:, 0]), np.interp(t, s, p[:, 1])]) + rng.normal(0, .8, 2); c = (int(q[0] // 12), int(q[1] // 12))
            if any((c[0] + dx, c[1] + dy) in cell for dx in (-1, 0, 1) for dy in (-1, 0, 1)): continue
            cell.add(c); out.append((*q, 6., .62 * rng.uniform(.75, 1.25), rng.choice([2400, 2700, 3000]), 1.0))
    print('park lamps', len(out)); return np.array(out)


# buildings with architectural lighting: centre, search radius, strength, kelvin (Parlament, Cascada, natural history museum, Born market, Estacio de Franca)
LIT = [((933, -883), 62, 1.5, 2700), ((724, -698), 30, 1.9, 3000), ((640, -850), 34, 1.3, 2700), ((484, -1145), 70, 1.1, 2400), ((643, -1301), 90, 1.2, 2700)]


def floodlights():
    b = load('buildings'); co, ro, po = b['co'].astype(float), b['ro'], b['po']; f = co[ro[po[:-1]]]; out = []
    for c, R, I, k in LIT:
        g = shapely.unary_union([shapely.Polygon(co[ro[po[i]]:ro[po[i] + 1]]).buffer(1.2) for i in np.where(np.hypot(*(f - c).T) < R)[0]])
        for e in (g.geoms if hasattr(g, 'geoms') else [g]):
            if e.area < 60: continue
            l = e.buffer(2.6).exterior; out += [(*l.interpolate(t).coords[0], 6., I, k, 0.0) for t in np.arange(0, l.length, 6.5)]
    print('floodlights', len(out)); return np.array(out)


def polys(z):
    co, ro, po = z['co'], z['ro'], z['po']
    for i in range(len(po) - 1): yield i, [co[ro[k]:ro[k + 1]] for k in range(po[i], po[i + 1])]


COL = dict(base=(118, 113, 106), road=(60, 60, 63), park=(52, 70, 38), wood=(38, 52, 30), plaza=(150, 140, 126), play=(140, 118, 90), pitch=(52, 98, 58), sand=(186, 164, 124),
           water=(16, 30, 40), pool=(60, 150, 170), yard=(100, 88, 78), bike=(120, 74, 62), rail=(70, 64, 58))
KIND = {1: 'park', 2: 'wood', 3: 'plaza', 4: 'play', 5: 'pitch', 6: 'sand', 7: 'water', 8: 'pool'}


def make(win, tag, lamps):
    x0, y0, x1, y1, w = win; s = w / (x1 - x0); h = int(round((y1 - y0) * s)); px = lambda p: [(float((a - x0) * s), float((y1 - b) * s)) for a, b in p]
    im = Image.new('RGB', (w, h), COL['base']); d = ImageDraw.Draw(im)
    a = load('areas'); order = np.argsort([{2: 0, 1: 1}.get(int(k), 2) for k in a['kind']], kind='stable'); P_ = dict(polys(a))
    for i in order:
        p = P_[i][0]
        if p[:, 0].max() < x0 or p[:, 0].min() > x1 or p[:, 1].max() < y0 or p[:, 1].min() > y1: continue
        d.polygon(px(p), fill=COL[KIND[int(a['kind'][i])]])
    b = load('buildings'); mask = Image.new('L', (w, h), 0); dm = ImageDraw.Draw(mask)
    for i, rings in polys(b):
        p = rings[0]
        if p[:, 0].max() < x0 or p[:, 0].min() > x1 or p[:, 1].max() < y0 or p[:, 1].min() > y1: continue
        q = px(p); dm.polygon(q, fill=255)
        for hole in rings[1:]: dm.polygon(px(hole), fill=0)
    r = load('roads'); cn = list(r['classes'])
    for i in range(len(r['cls'])):
        c = cn[r['cls'][i]]; p = r['co'][r['off'][i]:r['off'][i + 1]]
        if c in ('footway', 'steps', 'path', 'pedestrian', 'track'): continue
        if p[:, 0].max() < x0 or p[:, 0].min() > x1 or p[:, 1].max() < y0 or p[:, 1].min() > y1: continue
        d.line(px(p), fill=COL['bike'] if c == 'cycleway' else COL['rail'] if c in ('standard_gauge',) else COL['road'], width=max(1, int(round(r['widths'][r['cls'][i]] * s))), joint='curve')
    # open space enclosed by building blocks = dark courtyards
    from scipy import ndimage as ndi
    M = np.asarray(mask) > 0; g = max(1, int(round(1.6 * s))); closed = ndi.binary_closing(np.pad(M, g + 2), iterations=g)[g + 2:-g - 2, g + 2:-g - 2]
    lab, n = ndi.label(~closed); sz = np.bincount(lab.ravel()); court = (~closed) & (sz[lab] < 9000 * s * s); block = closed | court
    A = np.asarray(im).copy(); A[court & ~M] = np.minimum(A[court & ~M], COL['yard']); put(Image.fromarray(A), 'ground', tag)
    # light map: sum of cosine pools
    E = np.zeros((h, w, 3), np.float32); m = 4 * 9
    ix = ((lamps[:, 0] - x0) * s).astype(int); iy = ((y1 - lamps[:, 1]) * s).astype(int); ok = (ix >= 0) & (ix < w) & (iy >= 0) & (iy < h)
    for H in (6., 9.):
        k = ok & (lamps[:, 2] == H); D = np.zeros((h, w, 3), np.float32); rad = int(34 * s); yy, xx = np.mgrid[-rad:rad + 1, -rad:rad + 1] / s; r2 = xx ** 2 + yy ** 2
        K = (H * H * H / (H * H + r2) ** 1.5 * np.clip(1.15 - np.sqrt(r2) / 34, 0, 1)).astype(np.float32)
        rgb = {t: kelvin_rgb(t) for t in np.unique(lamps[k, 4])}; cc = np.array([rgb[t] for t in lamps[k, 4]]) * lamps[k, 3][:, None]
        sh = [sfft.next_fast_len(h + 2 * rad, True), sfft.next_fast_len(w + 2 * rad, True)]; FK = sfft.rfft2(K, sh, workers=2)
        for ch in range(3):
            np.add.at(D[..., ch], (iy[k], ix[k]), cc[:, ch])
            E[..., ch] += np.maximum(sfft.irfft2(sfft.rfft2(D[..., ch], sh, workers=2) * FK, sh, workers=2)[rad:rad + h, rad:rad + w], 0)
    E *= np.where(block, .05, 1.0)[..., None]
    E = np.minimum(E * 1.7, LIGHT_MAX) / LIGHT_MAX
    put(Image.fromarray((np.clip(E, 0, 1) ** (1 / 2.2) * 255 + .5).astype(np.uint8)), 'light', tag)
    return E


def build(force=False):
    if not force and all(os.path.exists(f'{CACHE}/{n}') for n in ('lamps.npy', 'ground_inner.png', 'ground_outer.png', 'light_inner.png', 'light_outer.png')): return
    L = road_lamps(); np.save(f'{CACHE}/lamps.npy', L); print('lamps', len(L))
    from concurrent.futures import ProcessPoolExecutor
    try: free = int(next(l for l in open('/proc/meminfo') if l.startswith('MemAvailable')).split()[1]) / 1e6
    except OSError: free = 16
    with ProcessPoolExecutor(2 if free > 9 else 1) as ex: list(ex.map(make, (INNER, OUTER), ('inner', 'outer'), (L, L)))      # needs about 3.5 GB each


if __name__ == '__main__':
    import time; t = time.time(); build(True); print('rasters', round(time.time() - t, 1), 's')
    for t in ('inner', 'outer'):
        for k in ('ground', 'light'): Image.open(f'{CACHE}/{k}_{t}.png').resize((900, int(900 * (1 if t == 'inner' else .75)))).save(f'{CACHE}/_{k}_{t}.jpg')
