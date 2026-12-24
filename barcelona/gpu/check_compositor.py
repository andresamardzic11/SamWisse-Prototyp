"""Tries the glow effect on the graphics card with a tiny picture. Started by render.py as a process of its own, because Blender crashes completely when the graphics driver of a
rented machine is incomplete. Prints OK when the picture is right."""
import os, sys, tempfile
import numpy as np, bpy

bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene; r = s.render; fn = os.path.join(tempfile.mkdtemp(), 'check.png')
w = bpy.data.worlds.new('w'); s.world = w; bg = next((n for n in w.node_tree.nodes if n.type == 'BACKGROUND'), None) if w.node_tree else None
if bg: bg.inputs[0].default_value = (.2, .5, .8, 1)
else: w.color = (.2, .5, .8)
c = bpy.data.objects.new('c', bpy.data.cameras.new('c')); s.collection.objects.link(c); s.camera = c
r.engine = 'CYCLES'; s.cycles.device = 'CPU'; s.cycles.samples = 1; s.cycles.use_denoising = False; r.resolution_x, r.resolution_y = 96, 54
g = bpy.data.node_groups.new('p', 'CompositorNodeTree'); g.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor'); a, b, o = (g.nodes.new(n) for n in ('CompositorNodeRLayers', 'CompositorNodeGlare', 'NodeGroupOutput')); b.inputs['Type'].default_value = 'Bloom'
g.links.new(a.outputs['Image'], b.inputs['Image']); g.links.new(b.outputs['Image'], o.inputs[0]); s.compositing_node_group = g; r.use_compositing = True; r.compositor_device = 'GPU'
r.image_settings.file_format = 'PNG'; r.filepath = fn; bpy.ops.render.render(write_still=True); m = np.array(bpy.data.images.load(fn).pixels[:]).reshape(-1, 4).mean(0)
print('OK' if m[2] > m[0] + .05 and m[1] > .2 else f'WRONG {m}', flush=True)
