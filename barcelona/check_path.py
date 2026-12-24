"""Collision check of the flight against buildings:  python check_path.py"""
import numpy as np, shapely, rasters, camera, flightplan as fp
tr = camera.T_(); b = rasters.load('buildings'); co, ro, po = b['co'].astype(float), b['ro'], b['po']; idx = np.where(b['dist'] < 420)[0]; P = []; keep = []
for i in idx:
    r = co[ro[po[i]]:ro[po[i] + 1]]; g = shapely.Polygon(r)
    P.append(g if g.is_valid else g.buffer(0)); keep.append(i)
T = shapely.STRtree(P); top = b['top'][keep]; out = {}; mn = []
for k in range(0, len(tr['t']), 4):
    t = tr['t'][k]; p = tr['pos'][k]
    if 57.5 < t < 74.3: continue
    pt = shapely.Point(p[:2]); near = T.query(pt, 'dwithin', 6.0)
    for j in near:
        if top[j] + 1.0 > p[2]: d = P[j].distance(pt); out.setdefault(int(keep[j]), []).append((round(float(t), 1), round(d, 1), round(float(p[2]), 1), round(float(top[j]), 1)))
for j, v in out.items(): q = min(v, key=lambda x: x[1]); g = P[keep.index(j)]; print('building', j, 'area %.0f' % g.area, 'closest %.1f m at t=%.1f (camera z %.1f, roof %.1f)' % (q[1], q[0], q[2], q[3]), 'uv', [round(float(x)) for x in fp.to_uv(np.array(g.centroid.coords[0]))], 'xy', [round(x) for x in g.centroid.coords[0]])
print('checked', len(out), 'conflicts')
