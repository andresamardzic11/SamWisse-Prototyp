"""Speed-up for animation rendering. Cycles bakes the transform of meshes that are used only once into one big acceleration structure and has to
rebuild all of it as soon as anything moves. A second, never visible user of every mesh (far below the ground) keeps each mesh separate and loaded,
so a new frame only updates positions."""
import numpy as np, bpy
from kit import *

DEPTH = -9000.0


def keep_loaded():
    C = coll('KEEP'); n = 0; libs = set()
    for o in list(bpy.context.scene.objects):
        if o.get('nokeep') or o.type != 'MESH' or o.hide_render and not (o.animation_data and o.animation_data.action): continue
        gn = [m for m in o.modifiers if m.type == 'NODES']
        for m in gn:
            for nd in m.node_group.nodes:
                if nd.bl_idname == 'GeometryNodeCollectionInfo' and nd.inputs['Collection'].default_value: libs.add(nd.inputs['Collection'].default_value.name)
        if gn or len(o.data.polygons) == 0: continue
        d = bpy.data.objects.new('KEEP ' + o.name, o.data); d.location = (0, 0, DEPTH); C.objects.link(d); n += 1
    for l in sorted(libs):
        c = bpy.data.collections[l]; k = len([o for o in c.objects if o.type == 'MESH'])
        if k and k == len(c.objects): scatter('KEEP ' + l, c, np.c_[np.arange(k) * 3.0, np.zeros(k), np.full(k, DEPTH - 500)], np.arange(k), 0.0, 1.0, C); n += k
    print('kept loaded:', n, 'meshes,', len(libs), 'libraries'); return C
