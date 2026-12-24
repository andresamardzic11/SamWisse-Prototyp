"""Quick test render: python shot.py scene.blend out.png --pos x y z --look x y z [--lens 28] [--res 960 540] [--spp 16] [--frame 1]"""
import argparse, time, sys, math
import bpy
from mathutils import Vector
import look

a = argparse.ArgumentParser(); a.add_argument('blend'); a.add_argument('out'); a.add_argument('--pos', nargs=3, type=float); a.add_argument('--look', nargs=3, type=float); a.add_argument('--lens', type=float, default=28)
a.add_argument('--res', nargs=2, type=int, default=(960, 540)); a.add_argument('--spp', type=int, default=16); a.add_argument('--frame', type=int, default=1); a.add_argument('--fog', type=int, default=1); a.add_argument('--threads', type=int, default=0); a.add_argument('--exp', type=float, default=None)
a = a.parse_args(); t = time.time(); bpy.ops.wm.open_mainfile(filepath=a.blend); s = bpy.context.scene
if a.fog:
    import mats; mats.add_fog()
if a.pos:
    c = bpy.data.cameras.new('T'); o = bpy.data.objects.new('T', c); s.collection.objects.link(o); s.camera = o; o.location = a.pos; o.rotation_euler = (Vector(a.look) - Vector(a.pos)).to_track_quat('-Z', 'Y').to_euler(); c.lens = a.lens; c.clip_end = 60000; c.clip_start = .05
look.cycles(s, a.spp, a.res); look.compositor(s)
if a.exp is not None: s.view_settings.exposure = a.exp
if a.threads: s.render.threads_mode = 'FIXED'; s.render.threads = a.threads
s.frame_set(a.frame); s.render.filepath = a.out; t1 = time.time(); bpy.ops.render.render(write_still=True); print('LOAD %.1f RENDER %.1f' % (t1 - t, time.time() - t1))
