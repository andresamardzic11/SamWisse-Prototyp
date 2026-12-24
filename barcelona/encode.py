"""Frames -> finished film: sound, title, credits.

python encode.py ../frames/final ../output/barcelona.mp4 [--fps 24] [--step 1] [--crf 16] [--no-title] [--audio soundtrack.wav]
--step 2     only every second frame was rendered, the missing ones are interpolated
--start 960 --count 120     only a piece of the film, with the right piece of sound"""
import argparse, os, subprocess, sys, tempfile, glob
from PIL import Image, ImageDraw, ImageFont, ImageFilter

a = argparse.ArgumentParser(); A = a.add_argument
A('frames'); A('out'); A('--fps', type=int, default=24); A('--step', type=int, default=1); A('--crf', type=int, default=16); A('--no-title', action='store_true'); A('--audio', default=''); A('--scale', default='', help='e.g. 1920:1080'); A('--preset', default='slow'); A('--start', type=int, default=1); A('--count', type=int, default=0)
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


def font(size, bold=False):
    for n in (('DejaVuSans-Bold.ttf',) if bold else ('DejaVuSans-ExtraLight.ttf', 'DejaVuSans.ttf')):
        for d in ('/usr/share/fonts/truetype/dejavu/', '', 'C:/Windows/Fonts/', '/Library/Fonts/'):
            try: return ImageFont.truetype(d + n, size)
            except OSError: pass
    return ImageFont.load_default(size)


def card(lines, y, fn):
    """lines: (text, size as a share of the height, letter spacing, opacity)"""
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im); y = int(H * y)
    for txt, sz, sp, al in lines:
        ft = font(max(8, int(H * sz))); sp = int(H * sz * sp); w = sum(d.textlength(c, font=ft) + sp for c in txt) - sp; x = (W - w) / 2
        for c in txt: d.text((x, y), c, font=ft, fill=(255, 246, 232, int(255 * al))); x += d.textlength(c, font=ft) + sp
        y += int(H * max(sz * 1.75, .026))
    sh = Image.new('RGBA', im.size, (0, 0, 0, 0)); sh.paste((0, 0, 0, 170), mask=im.split()[3]); sh = sh.filter(ImageFilter.GaussianBlur(H / 180)); Image.alpha_composite(sh, im).save(fn); return fn


dur = len(want) * a.step / a.fps; cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-stats', '-f', 'concat', '-safe', '0', '-i', lst]; flt = [f'[0:v]scale={W}:{H}:flags=lanczos,setsar=1' + (f',minterpolate=fps={a.fps}:mi_mode=mci:mc_mode=aobmc:vsbmc=1' if a.step > 1 else f',fps={a.fps}') + '[v0]']; v = 'v0'; n = 1
if not a.no_title and dur > 100:
    cards = [(card([('BARCELONA', .088, .42, .96), ('DE NIT', .034, .95, .88)], .20, os.path.join(tmp, 't.png')), .8, 5.2), (card([('Map data © OpenStreetMap contributors, Overture Maps Foundation', .0185, .04, .80), ('Terrain: Copernicus DEM © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH, provided under COPERNICUS by the EU and ESA', .0135, .03, .66), ('Human base mesh: MakeHuman (CC0)     Made with Blender', .0135, .03, .66)], .872, os.path.join(tmp, 'c.png')), dur - 6.5, dur - .4)]
    for fn, t0, t1 in cards:
        cmd += ['-loop', '1', '-t', f'{dur:.3f}', '-i', fn]; flt.append(f'[{n}:v]format=rgba,fade=in:st={t0}:d=1.1:alpha=1,fade=out:st={t1 - 1.2}:d=1.2:alpha=1[c{n}]'); flt.append(f'[{v}][c{n}]overlay=0:0:shortest=1[v{n}]'); v = f'v{n}'; n += 1
    flt.append(f'[{v}]fade=in:st=0:d=1.2,fade=out:st={dur - 1.6}:d=1.6[vf]'); v = 'vf'
if a.audio: cmd += ['-ss', f'{(a.start - 1) / a.fps:.3f}', '-i', a.audio]          # a piece from the middle gets the matching piece of sound
cmd += ['-filter_complex', ';'.join(flt), '-map', f'[{v}]'] + (['-map', f'{n}:a', '-c:a', 'aac', '-b:a', '256k', '-shortest'] if a.audio else []) + ['-c:v', 'libx264', '-preset', a.preset, '-crf', str(a.crf), '-pix_fmt', 'yuv420p', '-movflags', '+faststart', '-r', str(a.fps), a.out]
os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True); subprocess.run(cmd, check=True); print('written', a.out, f'{os.path.getsize(a.out) / 1e6:.1f} MB, {dur:.1f} s, {W}x{H}')
