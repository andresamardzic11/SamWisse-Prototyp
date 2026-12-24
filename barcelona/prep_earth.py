"""One-time preparation of data/earth.npz: coast lines and towns around Barcelona in azimuthal coordinates (km east, km north).
Needs land.json (Natural Earth 1:10m land, public domain, from the npm package world-atlas) and cities.json ([lon, lat, population], GeoNames, CC BY 4.0, from the npm package all-the-cities).
python prep_earth.py FOLDER_WITH_BOTH_FILES"""
import json, sys
import numpy as np, shapely, shapely.affinity
from geo import LAT0, LON0
R = 6371.0; D = sys.argv[1]


def aeqd(lon, lat):
    p, l = np.radians(lat), np.radians(np.asarray(lon) - LON0); p0 = np.radians(LAT0); c = np.arccos(np.clip(np.sin(p0) * np.sin(p) + np.cos(p0) * np.cos(p) * np.cos(l), -1, 1)); k = np.where(c > 1e-9, c / np.maximum(np.sin(c), 1e-12), 1.0) * R
    return np.stack([k * np.cos(p) * np.sin(l), k * (np.cos(p0) * np.sin(p) - np.sin(p0) * np.cos(p) * np.cos(l))], -1)


L = json.load(open(f'{D}/land.json')); L = L['features'] if 'features' in L else [L]; box = shapely.box(-40, 5, 50, 74); co, off, hole = [], [0], []
for f in L:
    # rings that cross the date line jump from +180 to -180 degrees: unroll them first
    parts = f['geometry']['coordinates'] if f['geometry']['type'] == 'MultiPolygon' else [f['geometry']['coordinates']]; un = lambda r: (lambda a: np.c_[np.unwrap(a[:, 0], period=360), a[:, 1]])(np.asarray(r, float)); P = [shapely.make_valid(shapely.Polygon(un(q[0]), [un(h) for h in q[1:]])) for q in parts]; g = shapely.union_all([shapely.affinity.translate(q, o).intersection(box) for q in P for o in (-360, 0, 360)])
    for q in (g.geoms if hasattr(g, 'geoms') else [g]):
        if q.geom_type != 'Polygon': continue
        for i, r in enumerate([q.exterior] + list(q.interiors)):
            a = np.asarray(shapely.segmentize(r, .4).coords); p = aeqd(a[:, 0], a[:, 1]); d = np.hypot(*p.T).min(); p = np.asarray(shapely.LineString(p).simplify(.05 if d < 600 else 1.2 if d < 1500 else 3).coords)
            if len(p) > 3 and abs(shapely.Polygon(p).area) > (.3 if d < 600 else 30): co.append(p.astype(np.float32)); off.append(off[-1] + len(p)); hole.append(i > 0)
c = np.array(json.load(open(f'{D}/cities.json'))); p = aeqd(c[:, 0], c[:, 1]); d = np.hypot(*p.T); k = d < 3600
np.savez_compressed('data/earth.npz', co=np.concatenate(co), off=np.array(off, np.int32), hole=np.array(hole), town=p[k].astype(np.float32), pop=c[k, 2].astype(np.float32)); print('rings', len(hole), 'points', off[-1], 'towns', int(k.sum()))
