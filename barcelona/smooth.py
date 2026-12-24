"""Calms the finished frames before they become a film. Optical flow finds every spot of the picture again in the neighbouring
frames and averages it there. That removes the shimmer of renders with few samples; moving things that do not match are left alone.
Missing frames are filled in between their neighbours.

python smooth.py ../frames/final ../frames/final_smooth [--radius 2] [--strength 1] [--jobs 8]"""
import argparse, glob, os, sys, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np, cv2

a = argparse.ArgumentParser(); A = a.add_argument
A('src'); A('dst'); A('--radius', type=int, default=2, help='how many neighbours on each side'); A('--strength', type=float, default=1.0); A('--jobs', type=int, default=0, help='0 = as many as processor and memory allow'); A('--start', type=int, default=0); A('--end', type=int, default=0); A('--no-fill', action='store_true'); A('--gap', type=int, default=4, help='longest gap that is filled in')
a = a.parse_args(); have = {int(os.path.splitext(os.path.basename(f))[0]): f for f in glob.glob(os.path.join(a.src, '[0-9]*.*')) if f.lower().endswith(('.png', '.jpg'))}
LUT = (255 * (np.arange(256) / 255) ** .6).astype(np.uint8)          # lifts the night so that the flow sees something in the dark


EXT = '.jpg' if have and all(f.lower().endswith('.jpg') for f in have.values()) else '.png'          # small disk: small pictures stay small


def gray(im): return cv2.GaussianBlur(cv2.LUT(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), LUT), (0, 0), .8)


def grid(h, w, _c={}):
    if (h, w) not in _c: y, x = np.mgrid[:h, :w].astype(np.float32); _c[h, w] = np.dstack([x, y])
    return _c[h, w]


def warp(im, f, mode=cv2.INTER_CUBIC): return cv2.remap(im, grid(*f.shape[:2]) + f, None, mode, borderMode=cv2.BORDER_REPLICATE)


def flow(p, q, _d=[]):
    if not _d: _d.append(cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM))
    return _d[0].calc(p, q, None)


def between(k):
    """the picture at time k, made from the nearest finished frames before and after"""
    lo = next((j for j in range(k - 1, k - a.gap, -1) if j in have), None); hi = next((j for j in range(k + 1, k + a.gap) if j in have), None)
    if lo is None or hi is None or hi - lo > a.gap: return None
    p, q = cv2.imread(have[lo]), cv2.imread(have[hi]); t = np.float32((k - lo) / (hi - lo)); gp, gq = gray(p), gray(q); f, b = flow(gp, gq), flow(gq, gp)
    tp, tq = -(1 - t) * t * f + t * t * b, (1 - t) ** 2 * f - t * (1 - t) * b; ep = np.linalg.norm(f + warp(b, f, cv2.INTER_LINEAR), axis=2); eq = np.linalg.norm(b + warp(f, b, cv2.INTER_LINEAR), axis=2)
    wp = (1 - t) * np.exp(-warp(ep, tp, cv2.INTER_LINEAR) / 1.5) + 1e-3; wq = t * np.exp(-warp(eq, tq, cv2.INTER_LINEAR) / 1.5) + 1e-3; s = cv2.GaussianBlur(wp / (wp + wq), (0, 0), 1.2)[..., None]
    return np.clip(warp(p, tp) * s + warp(q, tq) * (1 - s) + .5, 0, 255).astype(np.uint8)


def picture(k, _c={}):
    if k not in _c:
        for old in [j for j in _c if abs(j - k) > 2 * a.radius + 1]: del _c[old]
        im = cv2.imread(have[k]) if k in have else (None if a.no_fill else between(k)); _c[k] = None if im is None else (im, gray(im))
    return _c[k]


def calm(k):
    fn = os.path.join(a.dst, f'{k:05d}{EXT}')
    if os.path.exists(fn) and os.path.getmtime(fn) > max(os.path.getmtime(have[j]) for j in range(k - a.radius - 1, k + a.radius + 2) if j in have): return 0
    c = picture(k)
    if c is None: return 0
    im, g = c; cur = im.astype(np.float32); acc = cur.copy(); tot = np.ones(cur.shape[:2], np.float32); r = max(3, im.shape[0] // 180 | 1)
    for j in [j for d in range(1, a.radius + 1) for j in (k - d, k + d)]:
        n = picture(j) if j > 0 else None
        if n is None: continue
        w = warp(n[0], flow(g, n[1])).astype(np.float32); d = cur - w; m = np.abs(cv2.blur(d, (r, r))).max(axis=2); s = cv2.blur(np.abs(d).max(axis=2), (r, r))
        w1 = np.exp(-(m / (5 * a.strength)) ** 2 - (s / (13 * a.strength)) ** 2) * (1 - .18 * (abs(j - k) - 1)); acc += w * w1[..., None]; tot += w1
    tmp = fn[:-4] + '.tmp' + EXT; cv2.imwrite(tmp, np.clip(acc / tot[..., None] + .5, 0, 255).astype(np.uint8), [cv2.IMWRITE_PNG_COMPRESSION, 3] if EXT == '.png' else [cv2.IMWRITE_JPEG_QUALITY, 97]); os.replace(tmp, fn); return 1


def chunk(ks): cv2.setNumThreads(1); return sum(calm(k) for k in ks)


if __name__ == '__main__':
    if not have: sys.exit('no frames found in ' + a.src)
    if not a.jobs:
        h, w = cv2.imread(have[min(have)]).shape[:2]; cores = len(os.sched_getaffinity(0)) if hasattr(os, 'sched_getaffinity') else os.cpu_count()
        try: free = int(next(l for l in open('/proc/meminfo') if l.startswith('MemAvailable')).split()[1]) / 1e6
        except Exception: free = 8
        a.jobs = max(1, min(cores, 32, int(free / (.4 * w * h / 2e6 + .15))))
    os.makedirs(a.dst, exist_ok=True); ks = list(range(a.start or min(have), (a.end or max(have)) + 1)); t = time.time(); parts = [ks[i:i + 24] for i in range(0, len(ks), 24)]
    with ProcessPoolExecutor(a.jobs) as ex: n = sum(ex.map(chunk, parts))
    print(f'smoothed {n} of {len(ks)} frames in {time.time() - t:.0f} s')
