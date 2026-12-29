"""Rechnet Bilder. Fertige werden uebersprungen, also jederzeit anhalten und weitermachen.
python render.py --out bilder --device AUTO|CPU [--frames 1,50] [--res 1920 1080] [--spp 64] [--shard 0/2]"""
import argparse, os, sys, time, bpy
import schnitt
HERE = os.path.dirname(os.path.abspath(__file__)); a = argparse.ArgumentParser(); A = a.add_argument
A('--blend', default=HERE + '/cache/fallen.blend'); A('--out', required=True); A('--frames', default=''); A('--start', type=int, default=1); A('--end', type=int, default=0); A('--step', type=int, default=1); A('--res', type=int, nargs=2, default=(1920, 1080)); A('--spp', type=int, default=64); A('--device', default='AUTO'); A('--shard', default='0/1'); A('--threads', type=int, default=0); A('--schnitt', action='store_true', help='Bilder des gestreckten 20-Sekunden-Films statt der Szenenbilder'); a = a.parse_args()
os.makedirs(a.out, exist_ok=True); bpy.ops.wm.open_mainfile(filepath=os.path.abspath(a.blend)); s = bpy.context.scene; r = s.render; c = s.cycles; r.engine = 'CYCLES'; p = bpy.context.preferences.addons['cycles'].preferences; g = []
for kind in ('OPTIX', 'CUDA') if a.device == 'AUTO' else ():
    try: p.compute_device_type = kind; p.get_devices_for_type(kind); g = [d for d in p.devices if d.type == kind]
    except Exception: g = []
    if g: break
if not g and a.device == 'AUTO': sys.exit('Keine Grafikkarte gefunden. Mit --device CPU geht es auch ohne, nur langsam.')
for d in p.devices: d.use = d in g
c.device = 'GPU' if g else 'CPU'; r.resolution_x, r.resolution_y = a.res; r.resolution_percentage = 100; c.samples = a.spp; c.use_adaptive_sampling = True; c.adaptive_threshold = .03; c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'; c.denoising_use_gpu = bool(g); c.max_bounces = 3; c.diffuse_bounces = 2; c.glossy_bounces = 1; c.transparent_max_bounces = 64; c.sample_clamp_indirect = 3; c.caustics_reflective = c.caustics_refractive = False
if a.threads: r.threads_mode = 'FIXED'; r.threads = a.threads
r.use_motion_blur = True; r.motion_blur_shutter = .42; r.use_persistent_data = True; r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGB'; v = s.view_settings; v.view_transform = 'AgX'; v.look = 'AgX - High Contrast'; v.exposure = .32
k, m = map(int, a.shard.split('/')); fr = ([int(x) for x in a.frames.split(',')] if a.frames else list(range(a.start, (a.end or (schnitt.NEU if a.schnitt else s.frame_end)) + 1, a.step)))[k::m]
for f in fr:
    fn = f'{a.out}/{f:05d}.png'
    if os.path.exists(fn) and os.path.getsize(fn): continue
    t = time.time(); q = round(float(schnitt.quelle(f)), 3) if a.schnitt else f; s.frame_set(int(q), subframe=q - int(q)); r.motion_blur_shutter = .42 * (float(schnitt.quelle(f + .5) - schnitt.quelle(f - .5)) if a.schnitt and 1 < f < schnitt.NEU else 1); r.filepath = f'{a.out}/tmp_{k}_{f:05d}.png'; bpy.ops.render.render(write_still=True); os.replace(r.filepath, fn); print(f'Bild {f}  {time.time() - t:.1f} s', flush=True)
print('fertig')
