"""Frames -> finished film with sound.

python encode.py ../frames/final ../output/barcelona.mp4 [--fps 24] [--step 1] [--crf 16] [--audio soundtrack.wav]
--step 2     only every second frame was rendered, the missing ones are interpolated
--start 960 --count 120     only a piece of the film, with the right piece of sound"""
import argparse, os, subprocess, sys, tempfile, glob
from PIL import Image

a = argparse.ArgumentParser(); A = a.add_argument
A('frames'); A('out'); A('--fps', type=int, default=24); A('--step', type=int, default=1); A('--crf', type=int, default=16); A('--audio', default=''); A('--scale', default='', help='e.g. 1920:1080'); A('--preset', default='slow'); A('--start', type=int, default=1); A('--count', type=int, default=0)
a = a.parse_args(); here = os.path.dirname(os.path.abspath(__file__)); fs = sorted(f for f in glob.glob(os.path.join(a.frames, '[0-9]*.*')) if f.lower().endswith(('.png', '.jpg')))
if not fs: sys.exit('no frames found in ' + a.frames)
have = {int(os.path.splitext(os.path.basename(f))[0]): f for f in fs}; last = max(have); want = list(range(a.start, (a.start + a.count if a.count else last + 1), a.step)); miss = [k for k in want if k not in have]
if miss: print(f'warning: {len(miss)} frames missing (first: {miss[:8]}), the previous frame is held instead')
W, H = Image.open(fs[0]).size
if a.scale: W, H = map(int, a.scale.split(':'))
tmp = tempfile.mkdtemp(); lst = os.path.join(tmp, 'list.txt'); cur = have[min(have)]
with open(lst, 'w') as f:
    for k in want: cur = have.get(k, cur); f.write(f"file '{os.path.abspath(cur)}'\nduration {a.step / a.fps:.6f}\n")
    f.write(f"file '{os.path.abspath(cur)}'\n")


dur = len(want) * a.step / a.fps; cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-stats', '-f', 'concat', '-safe', '0', '-i', lst]; flt = [f'[0:v]scale={W}:{H}:flags=lanczos,setsar=1' + (f',minterpolate=fps={a.fps}:mi_mode=mci:mc_mode=aobmc:vsbmc=1' if a.step > 1 else f',fps={a.fps}') + '[v0]']; v = 'v0'; n = 1
if dur > 100: flt.append(f'[{v}]fade=in:st=0:d=0.8,fade=out:st={dur - 1.4}:d=1.4[vf]'); v = 'vf'          # the whole film: soft beginning and end, nothing is ever written over the picture
if a.audio: cmd += ['-ss', f'{(a.start - 1) / a.fps:.3f}', '-i', a.audio]          # a piece from the middle gets the matching piece of sound
cmd += ['-filter_complex', ';'.join(flt), '-map', f'[{v}]'] + (['-map', f'{n}:a', '-c:a', 'aac', '-b:a', '256k', '-shortest'] if a.audio else []) + ['-c:v', 'libx264', '-preset', a.preset, '-crf', str(a.crf), '-pix_fmt', 'yuv420p', '-movflags', '+faststart', '-r', str(a.fps), a.out]
os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True); subprocess.run(cmd, check=True); print('written', a.out, f'{os.path.getsize(a.out) / 1e6:.1f} MB, {dur:.1f} s, {W}x{H}')
