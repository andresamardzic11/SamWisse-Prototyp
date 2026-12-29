"""Prueft den Film ohne zu rendern: Naht, Figur im Bild, Sicht auf die Figur, Abstand der Kamera zu allem.  python check.py [Teil/Teile]"""
import os, sys, bpy, numpy as np
from mathutils import Vector
import plan as P
k, m = map(int, (sys.argv[1] if len(sys.argv) > 1 else '0/1').split('/'))
if k == 0:
    a, b = np.concatenate(P.camera(0)[:3]), np.concatenate(P.camera(P.BEATS - 1e-9)[:3]); a[[2, 5]] -= P.H; c, d = np.concatenate(P.body(0)[:4]), np.concatenate(P.body(P.BEATS - 1e-9)[:4]); c[2] -= P.H; print('Naht Kamera', np.abs(a - b).max().round(5), 'Figur', np.abs(c - d).max().round(5), flush=True)
bpy.ops.wm.open_mainfile(filepath=os.path.dirname(os.path.abspath(__file__)) + '/cache/fallen.blend'); s = bpy.context.scene; FIG = {'Jacke', 'Hosenbeine', 'Schuhe', 'Haende', 'Kapuze', 'Kordeln', 'Leere im Gesicht', 'Koffer', 'Staub', 'Splitter', 'Staubbild'}; zu, nah = [], []
obs = [o for o in bpy.data.objects if o.type == 'MESH' and o.name not in FIG and not o.name.startswith('Splitter')]; rad = {o.name: max((Vector(c).length for c in o.bound_box), default=0) for o in obs}
for f in range(1 + k, P.FRAMES + 1, m * (int(sys.argv[2]) if len(sys.argv) > 2 else 1)):
    s.frame_set(f); b = P.beat(f); C = Vector(P.camera(b)[0]); p, _, _, n, _ = P.body(b); mi = (9, '')
    ziele = [Vector(p + n * h) for h in (.5, 1.1, 1.7)]; verd = [None] * 3
    for o in obs:
        if o.hide_render: continue
        M = o.matrix_world; big = o.name.startswith('Band'); D = (M.translation - C).length - rad[o.name]
        if D > 12 and not big: continue
        I = M.inverted(); c = I @ C; ok, q, *_ = o.closest_point_on_mesh(c)
        if ok and (q - c).length < mi[0]: mi = ((q - c).length, o.name)
        for i, z in enumerate(ziele):
            if verd[i] is None:
                d = (I @ z) - c; hit, *_ = o.ray_cast(c, d.normalized(), distance=max(.01, d.length - .3))
                if hit: verd[i] = o.name
    if sum(v is not None for v in verd) >= 2: zu.append((f, round(b, 1), verd))
    if mi[0] < .45: nah.append((f, round(b, 1), round(mi[0], 2), mi[1]))
print('verdeckt', zu); print('Kamera zu nah', nah)
