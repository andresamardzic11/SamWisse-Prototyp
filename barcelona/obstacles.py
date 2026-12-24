"""Everything solid along the flight as a cloud of points on a 25 cm grid:   python obstacles.py   (after build.py, about two minutes)
clearance(p) then tells within a second how far each camera position is from the next wall, branch, lamp or cable, so the flight can be tuned without Blender."""
import os, sys, time
import numpy as np
import flightplan as fp

FILE = os.path.join(os.environ.get('BCN_CACHE', os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cache')), 'obstacles.npz'); CELL = .25
SOLID = ('CITY', 'ARC', 'LANDMARKS', 'SAGRADA', 'STREET', 'FACADES', 'GAUDI', 'WORKSITE', 'DETAILS', 'TRENCH')
_t = None


def tree():
    global _t
    if _t is None:
        from scipy.spatial import cKDTree
        z = np.load(FILE); _t = (cKDTree(z['p'].astype(np.float32) * CELL + z['o'], balanced_tree=False, compact_nodes=False), z['k'], [str(n) for n in z['names']])
    return _t


def clearance(p, far=8.0):
    """-> distance to the nearest solid point, name of what it belongs to"""
    T, k, names = tree(); d, i = T.query(np.asarray(p, float), distance_upper_bound=far); ok = np.isfinite(d); return np.where(ok, d, far), [names[k[j]] if o else '' for j, o in zip(np.minimum(i, len(k) - 1), ok)]


def corridor():
    """(N, 2) points on the ground every 6 m, radius around them that is sampled"""
    import shapely; l = shapely.LineString(fp.PLAN_LINE) if not hasattr(fp.PLAN_LINE, 'length') else fp.PLAN_LINE; return l.buffer(48)


def build(blend='master.blend', only=None, out=FILE):
    """samples the surface of everything near the flight; the whole city needs about 9 GB of memory, so run it alone.
    python obstacles.py details.blend DETAILS   adds a single part from its small test scene to what is already there"""
    import bpy, shapely, shapely.prepared; from kit import CACHE; t0 = time.time(); bpy.ops.wm.open_mainfile(filepath=f'{CACHE}/{blend}'); s = bpy.context.scene; Z = shapely.unary_union([corridor(), shapely.Point(fp.SF).buffer(110), shapely.Point(fp.GLORIES).buffer(70)]); x0, y0, x1, y1 = Z.bounds
    for c in bpy.context.view_layer.layer_collection.children: c.exclude = c.name not in (only or SOLID)
    s.frame_set(1); dg = bpy.context.evaluated_depsgraph_get(); sm = {}; rng = np.random.default_rng(1); acc = {}; names = []; o = np.array([x0, y0, -15.0]); n = 0

    def sample(ob):
        key = ob.name
        if key in sm: return sm[key]
        me = ob.data; me.calc_loop_triangles(); nv = len(me.vertices); co = np.empty(nv * 3, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3); nt = len(me.loop_triangles); tr = np.empty(nt * 3, np.int32); me.loop_triangles.foreach_get('vertices', tr); tr = tr.reshape(-1, 3); sm[key] = (co, tr, np.linalg.norm(np.cross(co[tr[:, 1]] - co[tr[:, 0]], co[tr[:, 2]] - co[tr[:, 0]]), axis=1) / 2 if nt else np.zeros(0)); return sm[key]
    for i in dg.object_instances:
        ob = i.object
        if ob.type != 'MESH': continue
        nm = (i.parent.name + '/' if i.is_instance and i.parent else '') + ob.name
        if any(q in nm for q in ('Far', 'Sea', 'Hills', 'Horizon', 'Clouds', 'Terrain', 'Spark', 'Smoke', 'Firework', 'Walker', 'Tram Body', 'Tram Seated', 'Tram Standing', 'Test Ground')): continue
        M = np.array(i.matrix_world, np.float32); co, tr, ar = sample(ob)
        if not len(tr): continue
        if i.is_instance and not (x0 - 15 < M[0, 3] < x1 + 15 and y0 - 15 < M[1, 3] < y1 + 15): continue
        w = co @ M[:3, :3].T + M[:3, 3]; sc = abs(np.linalg.det(M[:3, :3])) ** (2 / 3); c = w[tr].mean(1); k = shapely.contains_xy(Z, c[:, 0], c[:, 1]) & (c[:, 2] < 215) if len(tr) < 4e5 or not i.is_instance else np.ones(len(tr), bool); big = ar * sc > 2e4
        k |= big
        if not k.any(): continue
        T_, A = tr[k], ar[k] * sc; cnt = np.maximum(1, np.ceil(A / (CELL * CELL) * 2.2)).astype(int); cnt = np.minimum(cnt, 400000)
        if 'tree' in nm.lower() and len(cnt) > 3000: q = rng.random(len(cnt)) < .35; T_, cnt = T_[q], cnt[q]
        j = np.repeat(np.arange(len(T_)), cnt); a, b = rng.random((2, len(j)), dtype=np.float32); f = a + b > 1; a[f], b[f] = 1 - a[f], 1 - b[f]; p = w[T_[j, 0]] * (1 - a - b)[:, None] + w[T_[j, 1]] * a[:, None] + w[T_[j, 2]] * b[:, None]; p = p[shapely.contains_xy(Z, p[:, 0], p[:, 1]) & (p[:, 2] < 215)] if big.any() or len(p) > 2e5 else p; q = np.unique(np.round((p - o) / CELL).astype(np.int32), axis=0); lab = nm.split('.')[0]
        if lab not in names: names.append(lab)
        acc.setdefault(names.index(lab), []).append(q); n += len(q)
        if len(acc[names.index(lab)]) > 400: acc[names.index(lab)] = [np.unique(np.concatenate(acc[names.index(lab)]), axis=0)]
    P, K = [], []
    for k, v in acc.items(): q = np.unique(np.concatenate(v), axis=0); P.append(q); K.append(np.full(len(q), k, np.int16))
    P, K = np.concatenate(P), np.concatenate(K)
    if only: z = np.load(FILE); old = [str(q) for q in z['names']]; keep = np.array([not q.startswith(only[0] + ':') for q in old]); k0 = keep[z['k']]; K = np.r_[z['k'][k0], K + len(old)].astype(np.int16); P = np.concatenate([z['p'][k0], P + np.round((o - z['o']) / CELL).astype(np.int32)]); o = z['o']; names = old + [f'{only[0]}: {q}' for q in names]
    np.savez(out, p=P.astype(np.int16) if P.max() < 32767 else P, k=K, o=o, names=np.array(names)); print('obstacles', len(P), 'points', len(names), 'kinds', round(time.time() - t0, 1), 's')


if __name__ == '__main__': build(sys.argv[1], sys.argv[2:3]) if len(sys.argv) > 2 else build()
