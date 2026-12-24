"""Does the camera fly through anything?   python check_hits.py [first last step]        GAP=1.0 also lists what it misses by less than a metre
Compares the camera with the bounding boxes of every instance (people, cars, trees, lamps, furniture) near the path."""
import os, sys, numpy as np, bpy
from mathutils import Vector
a, b, st = (list(map(int, sys.argv[1:4])) + [330, 2100, 5][len(sys.argv) - 1:])[:3]
bpy.ops.wm.open_mainfile(filepath='../cache/master.blend'); s = bpy.context.scene; vl = bpy.context.view_layer
for c in vl.layer_collection.children:
    if c.name in ('CITY', 'KEEP', 'LANDMARKS', 'FACADES', 'ORBIT', 'SAGRADA', 'ARC') or c.name.startswith('LIB'): c.exclude = True
hit = {}; GAP = float(os.environ.get('GAP', .30)); seen = 0
for f in range(a, b + 1, st):
    s.frame_set(f); dg = bpy.context.evaluated_depsgraph_get(); cam = s.camera.evaluated_get(dg).matrix_world.translation.copy()
    for i in dg.object_instances:
        if not i.is_instance: continue
        m = i.matrix_world; d = (m.translation - cam)
        seen += 1
        if abs(d.x) > 9 or abs(d.y) > 9 or abs(d.z) > 14 or i.object.type != 'MESH': continue
        q = m.inverted_safe() @ cam; bb = i.object.bound_box; k = m.to_scale().x; lo, hi = Vector(bb[0]), Vector(bb[6]); g = max(max(lo[j] - q[j], q[j] - hi[j]) for j in range(3)) * k
        if g < GAP:
            key = (i.parent.name if i.parent else '', i.object.name); o = hit.get(key)
            if not o or g < o[0]: hit[key] = (g, f, tuple(round(x, 1) for x in q))
for k, v in sorted(hit.items(), key=lambda e: e[1][1]): print(f'frame {v[1]:5d} t={v[1] / 24:6.2f}  gap {v[0]:6.2f} m  {k[0]} / {k[1]}  camera in object space {v[2]}')
print('hits:', len(hit), ' instances looked at:', seen)
