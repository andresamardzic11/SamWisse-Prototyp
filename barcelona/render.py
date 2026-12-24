"""Resumable frame renderer. Finished frames are skipped, so it can be stopped and restarted at any time.

python render.py --out ../frames/final --device OPTIX                     one GPU, all frames
python render.py --out ../frames/final --device OPTIX --gpu 1 --shard 1/2 second GPU takes every other frame
python render.py --out ../frames/test --frames 1,500,1040 --res 960 540   single frames
"""
import argparse, os, sys, time, json
import bpy
import look

a = argparse.ArgumentParser(); A = a.add_argument
A('--blend', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'cache', 'master.blend')); A('--out', required=True); A('--start', type=int, default=1); A('--end', type=int, default=2880); A('--step', type=int, default=1); A('--frames', default=''); A('--res', type=int, nargs=2, default=(1920, 1080)); A('--spp', type=int, default=64); A('--noise', type=float, default=.02)
A('--device', default='CPU', choices=('CPU', 'CUDA', 'OPTIX', 'HIP', 'ONEAPI', 'METAL')); A('--gpu', type=int, default=None, help='use only this GPU'); A('--threads', type=int, default=0); A('--shard', default='0/1', help='i/n: this worker renders every n-th frame'); A('--no-blur', action='store_true'); A('--format', default='PNG', choices=('PNG', 'JPEG', 'OPEN_EXR')); A('--glow', type=float, default=1.0); A('--bounces', type=int, default=6); A('--limit', type=float, default=0, help='stop after this many minutes')
a = a.parse_args(); os.makedirs(a.out, exist_ok=True); t0 = time.time(); bpy.ops.wm.open_mainfile(filepath=os.path.abspath(a.blend)); s = bpy.context.scene

if a.device != 'CPU':
    p = bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type = a.device; p.get_devices_for_type(a.device) if hasattr(p, 'get_devices_for_type') else p.get_devices(); g = [d for d in p.devices if d.type == a.device]
    if not g: sys.exit(f'No {a.device} device found. Is the NVIDIA driver visible (nvidia-smi)?')
    for i, d in enumerate(g): d.use = a.gpu is None or i == a.gpu
    for d in p.devices:
        if d.type == 'CPU': d.use = False
    print('GPU:', [d.name for d in g if d.use], flush=True)
ex = s.view_settings.exposure; look.cycles(s, a.spp, a.res, 'CPU' if a.device == 'CPU' else 'GPU', mblur=not a.no_blur, bounces=a.bounces); s.cycles.adaptive_threshold = a.noise; look.compositor(s, a.glow)
if a.device != 'CPU':
    s.cycles.denoising_use_gpu = True
    try: s.render.compositor_device = 'GPU'
    except Exception: pass
if a.threads: s.render.threads_mode = 'FIXED'; s.render.threads = a.threads
s.render.image_settings.file_format = a.format; ext = dict(PNG='png', JPEG='jpg', OPEN_EXR='exr')[a.format]
if a.format == 'JPEG': s.render.image_settings.quality = 95
i, n = map(int, a.shard.split('/')); fr = [int(x) for x in a.frames.split(',')] if a.frames else list(range(a.start, a.end + 1, a.step)); fr = fr[i::n]; done = 0; times = []; log = open(os.path.join(a.out, f'log_{i}.jsonl'), 'a')
for f in fr:
    fn = os.path.join(a.out, f'{f:05d}.{ext}')
    if os.path.exists(fn) and os.path.getsize(fn) > 0: continue
    if a.limit and time.time() - t0 > a.limit * 60: break
    t = time.time(); s.frame_set(f); tmp = os.path.join(a.out, f'tmp_{i}_{f:05d}.{ext}'); s.render.filepath = tmp; bpy.ops.render.render(write_still=True); os.replace(tmp, fn); times.append(time.time() - t); done += 1; log.write(json.dumps(dict(frame=f, sec=round(times[-1], 2))) + '\n'); log.flush(); left = sum(1 for x in fr if x > f); av = sorted(times[-25:])[len(times[-25:]) // 2]; print(f'frame {f}  {times[-1]:.1f} s   median {av:.1f} s   {left} left, about {left * av / 3600:.1f} h', flush=True)
print(f'done: {done} frames in {(time.time() - t0) / 60:.1f} min', flush=True)
