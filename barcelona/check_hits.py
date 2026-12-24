"""Does the camera fly through anything?   python check_hits.py [near]        lists every surface it crosses or passes closer than `near` metres (.45)
Exact, against the real triangles: first everything that stands still (20 seconds), then people, cars, bikes and trains frame by frame (7 minutes; STILL=1 leaves that out, FROM=900 TO=1100 checks only these frames)."""
import os, sys, time, numpy as np, bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from scipy.spatial import cKDTree
import camera
NEAR = float(sys.argv[1]) if len(sys.argv) > 1 else .45; F0, F1 = int(os.environ.get('FROM', 181)), int(os.environ.get('TO', 2552)); HERE = os.path.dirname(os.path.abspath(__file__)); t0 = time.time()
bpy.ops.wm.open_mainfile(filepath=HERE + '/../cache/master.blend'); s = bpy.context.scene; s.render.use_simplify = True; s.render.simplify_subdivision = 0; T = camera.T_(); P = T['pos']; J = int(np.argmax(T['after']))      # J: the hidden jump in the tunnel
OK = ('Clouds', 'Trench Steam', 'Trench Beams')      # the clouds on the way down, the steam, the light on the road


def triangles(ob):
    me = ob.data; me.calc_loop_triangles(); v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', v); t = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get('vertices', t); return v.reshape(-1, 3), t.reshape(-1, 3)


def tree(ob, way=None, reach=0):
    """search tree of a mesh; of a very large one only the triangles near the way"""
    v, t = triangles(ob)
    if way is not None:
        a = v[t]; c = a.mean(1); r = np.linalg.norm(a - c[:, None], axis=2).max(1); d = cKDTree(way).query(c)[0]; t = t[d < r + reach]
        if not len(t): return None
        u, i = np.unique(t, return_inverse=True); v = v[u]; t = i.reshape(-1, 3)
    return BVHTree.FromPolygons(v.tolist(), t.tolist()) if len(t) else None


def gap(tr, a, b, scale):
    """how close the step from a to b comes to the surface in metres, -1 when it goes through"""
    d = b - a; L = d.length
    if L > 1e-6 and tr.ray_cast(a, d / L, L)[0] is not None: return -1.0
    return min([q[3] * scale for q in (tr.find_nearest(b, NEAR / scale), tr.find_nearest((a + b) / 2, NEAR / scale)) if q[0] is not None] or [9.0])


def show(hit, title):
    print(title, f'({time.time() - t0:.0f} s)')
    for k, (m, f) in sorted(hit.items(), key=lambda e: e[1][1]): print(f'   frame {f:5d}   ' + ('THROUGH' if m < 0 else f'{m:.2f} m ') + f'   {k[0]} / {k[1]}')
    if not hit: print('   nothing')


def note(hit, k, m, f):
    if m < NEAR and (k not in hit or m < hit[k][0]): hit[k] = (m, f)


def moves(o): return any(m.type == 'NODES' and m.node_group and m.node_group.name.startswith(('Mover', 'Loop')) for m in o.modifiers) or any(k in o.name for k in ('People', 'Standing', 'Seated', 'Train', 'Tram', 'Doors', 'Crew', 'Station', 'Tunnel', 'Drone', 'Airliner'))


def meshes(): return ((i.object, i.matrix_world.copy(), i.parent.name if i.is_instance and i.parent else i.object.name) for i in bpy.context.evaluated_depsgraph_get().object_instances if i.object.type == 'MESH' and i.object.data and len(i.object.data.polygons))


movers = {o.name for o in [bpy.data.objects[n] for n in {o.name for o in s.collection.all_objects if o}] if moves(o)}
f = np.array([k for k in range(F0, F1) if k != J]); A, B = P[f - 1], P[f]; mid = (A + B) / 2; reach = NEAR + np.linalg.norm(B - A, axis=1).max() / 2; K = cKDTree(mid); hit, trees = {}, {}; s.frame_set(1000)
for ob, M, par in meshes():
    if par in movers or par.startswith(OK): continue
    m = np.array(M); c = np.array(ob.bound_box); w = np.c_[c, np.ones(8)] @ m.T[:, :3]; o = w.mean(0); r = np.linalg.norm(w - o, axis=1).max()
    k = np.where((mid > w.min(0) - reach).all(1) & (mid < w.max(0) + reach).all(1))[0] if r > 14 else np.array(K.query_ball_point(o, r + reach), int)
    if not len(k): continue
    I = np.linalg.inv(m); sc = np.linalg.norm(m[:3, 0]); a, b = (X[k] @ I[:3, :3].T + I[:3, 3] for X in (A, B)); q = ((np.minimum(a, b) < c.max(0) + NEAR / sc) & (np.maximum(a, b) > c.min(0) - NEAR / sc)).all(1); k, a, b = k[q], a[q], b[q]
    if not len(k): continue
    if len(ob.data.polygons) > 150000: tr = tree(ob, np.concatenate([a, b]), reach / sc)
    else: tr = trees[ob.name] if ob.name in trees else trees.setdefault(ob.name, tree(ob))
    if tr: [note(hit, (par, ob.name), gap(tr, Vector(x), Vector(y), sc), int(f[j]) + 1) for j, x, y in zip(k, a, b)]
show(hit, 'standing things')
if not int(os.environ.get('STILL', 0)):
    for o in [bpy.data.objects[n] for n in {o.name for o in s.collection.all_objects if o}]:
        if o.name not in movers and o.type != 'CAMERA': o.hide_viewport = True
    hit, trees = {}, {}
    for k in range(F0, F1 + 1):
        s.frame_set(k); q1 = Vector(P[k - 1]); q0 = Vector(P[k - 2]) if k - 1 != J else q1
        for ob, M, par in meshes():
            c = np.array(ob.bound_box); sc = max(M.to_scale())
            if (M.translation - q1).length > np.linalg.norm(np.abs(c).max(0)) * sc + 1.5: continue
            I = M.inverted_safe(); a, b = I @ q0, I @ q1
            if (np.minimum(a, b) > c.max(0) + NEAR / sc).any() or (np.maximum(a, b) < c.min(0) - NEAR / sc).any(): continue
            loop = any(m.type == 'NODES' for m in ob.original.modifiers); tr = None if loop else trees.get(ob.name)      # some people are a new mesh in every frame
            if tr is None: tr = tree(ob); trees[ob.name] = tr
            if tr: note(hit, (par, ob.name), gap(tr, a, b, sc), k)
    show(hit, 'moving things')
