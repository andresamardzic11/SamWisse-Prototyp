"""Soundtrack of the chase, synthesised from scratch (no samples, no licences): a fast score with drums, strings, brass and Spanish guitar, and the sounds of everything the camera passes.
python soundtrack.py out.wav          48 kHz stereo, exactly as long as the film"""
import sys, math, wave, functools
import numpy as np
from scipy.signal import butter, sosfilt, fftconvolve
from scipy.ndimage import uniform_filter1d
import camera, flightplan as fp

SR = 48000; T = camera.SECONDS; N = SR * T; t = np.arange(N) / SR; rng = np.random.default_rng(12); pi2 = 2 * np.pi
TR = camera.T_(); FT = TR['t']; A = camera.at; env = lambda pts: np.interp(t, *zip(*pts)).astype(np.float32); midi = lambda m: 440.0 * 2 ** ((m - 69) / 12)
BPM = 135.7; BAR = 240 / BPM; T0 = .52; bar = lambda b: T0 + b * BAR; S16 = BAR / 16          # chosen so that the bars fall on the big moments of the flight


class Bus:
    def __init__(s): s.x = np.zeros((2, N), np.float32); s.w = np.zeros((2, N), np.float32)

    def put(s, x, at, gain=1.0, pan=0.0, wet=0.0):
        """adds sound x (mono or stereo) at time `at`; pan -1 left ... 1 right; wet = share sent to the reverb"""
        x = np.asarray(x, np.float32); i = int(round(at * SR)); n = x.shape[-1]; a = max(0, -i); b = min(n, N - i)
        if b <= a: return
        g = (math.cos((pan + 1) * math.pi / 4) * 1.2, math.sin((pan + 1) * math.pi / 4) * 1.2)
        for c in (0, 1):
            y = (x if x.ndim == 1 else x[c])[a:b] * (gain * g[c]); s.x[c, i + a:i + b] += y
            if wet: s.w[c, i + a:i + b] += y * wet


MUS, DRM, FX = Bus(), Bus(), Bus()


def filt(x, kind, f, order=2): return sosfilt(butter(order, np.array(f) / (SR / 2) if np.ndim(f) else f / (SR / 2), kind, output='sos'), x).astype(np.float32)
def noise(n=N, seed=None): return (np.random.default_rng(seed) if seed is not None else rng).normal(0, 1, n).astype(np.float32)
def Q(d): return np.arange(int(d * SR)) / SR
def adsr(n, a, d, s, r): e = np.ones(n, np.float32) * s; na, nd, nr = int(a * SR), int(d * SR), int(r * SR); na = min(na, n); e[:na] = np.linspace(0, 1, na); k = min(nd, n - na); e[na:na + k] = np.linspace(1, s, nd)[:k]; nr = min(nr, n); e[-nr:] *= np.linspace(1, 0, nr); return e
def saw(f, q, det=0.0, top=9000.0): f = f * 2 ** (det / 12); return sum(np.sin(pi2 * f * h * q + h * 1.7) / h for h in range(1, max(2, min(40, int(top / f)))))


# ------------------------------------------------------------------ instruments
@functools.lru_cache(None)
def spic(m, v):      # short bow stroke of a string section
    q = Q(.34); x = sum(saw(midi(m), q, d, 7000) for d in (-.09, 0, .08)) / 3; x = filt(x, 'low', 900 + 2600 * v); x = x * np.minimum(1, q / .007) * np.exp(-q * (13 - 4 * v)); return (x + filt(noise(len(q), m), 'band', (1500, 5000), 1) * np.exp(-q * 60) * .10 * v).astype(np.float32)
@functools.lru_cache(None)
def bass(m, d): q = Q(d); x = np.sin(pi2 * midi(m) * q) + .55 * np.tanh(1.6 * filt(saw(midi(m), q, .04, 2500), 'low', 420)); return (x * adsr(len(q), .006, .12, .62, .05)).astype(np.float32)
@functools.lru_cache(None)
def brass(notes, d, open_=2600):
    n = int((d + .5) * SR); q = np.arange(n) / SR; out = []
    for s in (-1, 1): x = sum(saw(midi(m), q, s * .05 + k * .03, 6000) for m in notes for k in (-1, 1)) / len(notes); lo, hi = filt(x, 'low', 420), filt(x, 'low', open_); w = np.interp(q, [0, .05, .22, d, d + .5], [0, .25, 1, .55, 0]); out.append((lo * (1 - w) + hi * w) * adsr(n, .02, .2, .8, .5))
    return np.array(out, np.float32)
@functools.lru_cache(None)
def pad(notes, d, bright):
    n = int((d + 1.2) * SR); q = np.arange(n) / SR; out = []
    for s in (-1, 1): x = sum(saw(midi(m), q, d_ * s + .02, 6000) * (.7 + .3 * np.sin(pi2 * .23 * q + m)) for m in notes for d_ in (-.08, .06)); out.append(filt(x, 'low', bright) * adsr(n, .35, .3, .9, 1.15) / len(notes))
    return np.array(out, np.float32)
@functools.lru_cache(None)
def choir(notes, d):      # sung "ah": a buzz through the three resonances of the mouth
    n = int((d + 1.0) * SR); q = np.arange(n) / SR; out = []
    for s in (-1, 1):
        x = 0
        for i, m in enumerate(notes): ph = pi2 * np.cumsum(midi(m) * (1 + .0055 * np.sin(pi2 * (5.1 + .23 * i) * q + i + s) * np.minimum(1, q) + .0018 * s)) / SR; f = midi(m); x = x + sum(np.sin(ph * h) * (math.exp(-((f * h - 750) / 230) ** 2) + .55 * math.exp(-((f * h - 1180) / 260) ** 2) + .16 * math.exp(-((f * h - 2700) / 420) ** 2) + .10 / h) for h in range(1, max(2, min(30, int(3600 / f)))))
        out.append(x * adsr(n, .30, .3, .9, .95) / len(notes))
    return np.array(out, np.float32)
@functools.lru_cache(None)
def pluck(m, dur=1.2, bright=.996):       # nylon-string guitar, Karplus-Strong
    r = np.random.default_rng(m); f = midi(m); p = max(2, int(SR / f)); n = int(dur * SR); b = r.uniform(-1, 1, p); b = np.convolve(np.r_[b[-3:], b], [.2, .3, .3, .2], 'valid')[:p]; out = np.zeros(n); buf = b.copy(); i = 0
    while i < n: k = min(p, n - i); out[i:i + k] = buf[:k]; buf = bright * (.5 * buf + .5 * np.roll(buf, 1)); i += p
    return (out * np.minimum(1, np.arange(n) / 60) * np.exp(-np.arange(n) / SR * 1.6)).astype(np.float32)
@functools.lru_cache(None)
def kick(): q = Q(.36); return (np.sin(pi2 * (47 * q + 95 * .035 * (1 - np.exp(-q / .035)))) * np.exp(-q * 10) + .25 * filt(noise(len(q), 1), 'high', 2500) * np.exp(-q * 260)).astype(np.float32)
@functools.lru_cache(None)
def taiko(k): q = Q(1.1); f = (62, 78, 98)[k]; return ((np.sin(pi2 * (f * q + 40 * .05 * (1 - np.exp(-q / .05)))) * np.exp(-q * 5.2) + .4 * np.sin(pi2 * f * 1.59 * q) * np.exp(-q * 9)) + .5 * filt(noise(len(q), 7 + k), 'band', (180, 1100), 1) * np.exp(-q * 34)).astype(np.float32)
@functools.lru_cache(None)
def hat(k): q = Q(.22 if k else .06); return filt(noise(len(q), 40 + k), 'high', 7800) * np.exp(-q * (22 if k else 85)).astype(np.float32)
@functools.lru_cache(None)
def clap(k): q = Q(.16); x = filt(noise(len(q), 60 + k), 'band', (1000 + 150 * k, 3300), 1); return x * (np.exp(-q * 60) + .7 * np.exp(-np.abs(q - .009 - .002 * k) * 320)).astype(np.float32)      # palmas
@functools.lru_cache(None)
def crash(): q = Q(3.2); return filt(noise(len(q), 77), 'band', (2600, 12000), 1) * (np.exp(-q * 1.7) * np.minimum(1, q / .004)).astype(np.float32)
@functools.lru_cache(None)
def boom(): q = Q(3.6); return ((np.sin(pi2 * (31 * q + 60 * .16 * (1 - np.exp(-q / .16)))) * np.exp(-q * 1.5)) + .5 * filt(noise(len(q), 78), 'low', 190) * np.exp(-q * 3.2) * 2.4).astype(np.float32)
def bell(f, dur=5.0): q = Q(dur); return sum(a * np.sin(pi2 * f * r * q) * np.exp(-q * d) for r, a, d in ((.5, .5, .5), (1, 1, .8), (1.19, .55, 1.1), (1.5, .35, 1.4), (2, .6, 1.8), (2.52, .3, 2.6), (3.01, .22, 3.5))).astype(np.float32)
def glass(f, dur=1.6): q = Q(dur); return ((np.sin(pi2 * f * q) + .35 * np.sin(pi2 * f * 2.76 * q) * np.exp(-q * 5) + .15 * np.sin(pi2 * f * 5.4 * q) * np.exp(-q * 9)) * np.exp(-q * 3.2) * np.minimum(1, q / .003)).astype(np.float32)
def riser(d, f0=300, f1=5200):
    q = Q(d); u = q / d; x = np.zeros((2, len(q)), np.float32); K = 9
    for k in range(K): f = f0 * (f1 / f0) ** (k / (K - 1)); w = np.clip(1 - np.abs(u * (K - 1) - k), 0, 1).astype(np.float32); [np.add(x[c], filt(noise(len(q), 90 + 2 * k + c), 'band', (f * .7, min(f * 1.4, 20000)), 1) * w, out=x[c]) for c in (0, 1)]
    ph = pi2 * np.cumsum(110 * 2 ** (u * 2)) / SR; return x * (u ** 2.2).astype(np.float32) + (np.sin(ph) + .5 * np.sin(2 * ph) + .3 * np.sin(3.01 * ph)).astype(np.float32) * (u ** 2 * .22).astype(np.float32)


# ------------------------------------------------------------------ score
Dm, C_, Bb, A7, F_, Gm, D_ = (50, 57, 62, 65), (48, 55, 60, 64), (46, 53, 58, 62), (45, 52, 57, 61), (41, 53, 57, 60), (43, 50, 55, 58), (50, 57, 62, 66)
CH = {}
for b0, seq in ((0, [Dm] * 4 + [Bb, C_, A7]), (7, [Dm, Dm, Bb, C_, A7, Dm, C_]), (14, [A7, Dm, Dm]), (17, [Dm, C_, Bb]), (20, [A7, Dm, Bb, Dm, C_]), (25, [C_, F_, C_, Dm, Bb, F_, C_]), (32, [Dm, A7]), (34, [Dm, C_, Bb, A7, Dm, F_, C_, A7, Bb]), (43, [Dm, F_, C_, Bb, A7]), (48, [Bb, C_, Dm, F_, Bb, C_, D_, D_]), (56, [Bb, C_, D_, D_, D_]), (61, [Bb, C_, D_, D_, D_, D_, D_, D_])): CH.update({b0 + i: c for i, c in enumerate(seq)})
FULL = [(7, 14.5), (17, 20.5), (34, 56)]; inn = lambda b, S=FULL: any(a <= b < c for a, c in S)
RIFF = (0, 0, 2, 0, 0, 3, 0, 2, 0, 0, 2, 0, 3, 0, 2, 1); ACC = (1, .45, .55, .8, .45, .5, .85, .45, .5, .9, .45, .5, .8, .5, .7, .5)


def score():
    duck = np.ones(N, np.float32); kicks = []
    for b in range(0, 68):
        c = CH[b]; at = bar(b); hard = inn(b); site = 14.5 <= b < 17; under = 20.5 <= b < 25.5; high = 25.5 <= b < 32.5; space = b < 4.2 or b >= 60; root = c[0] if c[0] < 46 else c[0] - 12
        # carpet of strings
        MUS.put(pad(c + (c[1] + 12,), BAR, 1100 if space or under else 1900 if hard or site else 2600), at, .16 if space else .10 if hard else .13, 0, .5)
        # racing strings, sixteenths
        if 5 <= b < 32.5 or 34 <= b < 58:
            for k in range(16):
                q = b + k / 16; full = inn(q); g = .30 if full else .10 if 15.5 <= q < 16.4 else .24 if 14.5 <= q < 17 else .17 if 20.5 <= q < 25.5 else .13 if 25.5 <= q < 32 else .10 + .05 * (q - 5); v = ACC[k] * (1 if full else .7)
                if 32 <= q < 34: break
                j = RIFF[k]; m = c[j] + (12 if c[j] < 56 else 0); MUS.put(spic(m, round(v, 1)), at + k * S16, g * v, -.45 + .1 * (k % 3), .18); full and MUS.put(spic(m + (12 if k % 4 else 7), round(v * .8, 1)), at + k * S16 + .004, g * v * .55, .5 - .08 * (k % 4), .2)
        # bass
        if hard or site or under:
            for k in ((0, 3, 6, 8, 11, 14) if hard else (0, 6, 12)): MUS.put(bass(root, round(S16 * 2.4, 3)), at + k * S16, .22 if hard else .19)
        elif not space: MUS.put(bass(root, round(BAR * .98, 3)), at, .15)
        # guitar: fast runs in the streets, single notes under ground and in space
        if (12 <= b < 14.5) or (37 <= b < 43) or (18 <= b < 20.5):
            for k in range(16):
                if b + k / 16 >= 20.5 > b: break
                m = c[(0, 1, 2, 3, 2, 3, 2, 1, 0, 2, 3, 2, 3, 2, 1, 2)[k]] + 12; MUS.put(pluck(m + (12 if k in (3, 5, 10, 12) else 0)), at + k * S16 + rng.normal(0, .002), .23 * (1.2 if k % 4 == 0 else .8), .25 * math.sin(k * 1.3), .25)
        elif under or b < 4.2 or b >= 61:
            for k in range(0, 16, 2 if under else 4): MUS.put(pluck(c[(0, 2, 3, 1, 2, 3, 2, 1)[k // 2]] + (12 if space else 0), 1.8), at + k * S16, .17, .4 * math.sin(k + b), .7)
        # drums
        if hard:
            for k in range(4): kicks.append((at + k * BAR / 4, .62))
            for k, d, g in ((0, 0, .55), (3, 1, .34), (6, 1, .40), (10, 2, .30), (11, 2, .34), (14, 1, .42)) if b % 2 == 0 else ((0, 0, .55), (3, 1, .34), (6, 1, .4), (8, 0, .4), (12, 2, .34), (13, 2, .38), (14, 1, .42), (15, 1, .46)): DRM.put(taiko(d), at + k * S16, g, (-.35, .3, .1)[d], .22)
            for k in range(16): DRM.put(hat(int(k % 4 == 2)), at + k * S16, (.10 if k % 4 == 2 else .055) * (1 if b > 8 else .6), .3 - .1 * (k % 3))
            for k in ((4, 7, 12, 15) if b % 2 else (4, 10, 12)): [DRM.put(clap(j), at + k * S16 + .006 * j, .15, (-.5, .1, .55)[j], .25) for j in range(3)]
        elif site and b != 15: [kicks.append((at + k * BAR / 4, .5)) for k in (0, 2)]; [DRM.put(taiko(1), at + k * S16, .3, 0, .2) for k in (0, 7, 10)]
        elif under:
            for k in range(0, 4): (20.5 <= b + k / 4 < 25) and kicks.append((at + k * BAR / 4, .34))
            for k in range(0, 16, 2): DRM.put(hat(0), at + k * S16, .035, .2)
        elif high and b >= 26: [DRM.put(taiko(d), at + k * S16, g * (.7 if b < 29 else 1), 0, .5) for k, d, g in ((0, 0, .6), (6, 1, .3), (8, 0, .4), (14, 2, .3))]
        elif 56 <= b < 60: [DRM.put(taiko(0), at + k * S16, .45, 0, .5) for k in (0, 8)]
        # brass and voices
        if b in (7, 9, 12, 17, 19, 34, 36, 38, 40, 42, 44, 46, 48, 50, 52, 54): MUS.put(brass((c[0], c[1], c[2], c[2] + 12 if c[2] < 60 else c[2]), .95), at, .24, 0, .4); MUS.put(brass((c[0], c[1], c[2]), .30), at + 10 * S16, .17, 0, .4)
        if high and b >= 26 or 48 <= b < 60: MUS.put(brass((c[0] - (0 if c[0] < 48 else 0), c[1], c[2], c[3]), BAR * .96, 1900), at, .13 if b < 29 else .17, 0, .45); MUS.put(choir((c[1], c[2], c[3], c[2] + 12, c[3] + 12), BAR), at, .30 if b >= 29 else .20, 0, .6)
        elif space: MUS.put(choir((c[1], c[2], c[3]), BAR), at, .10 if b < 60 else .16 if b < 64 else .30, 0, .8)
    for k in range(4, 40): MUS.put(glass(midi((74, 81, 77, 86, 81, 89, 86, 93)[k % 8]), 1.8), k * BAR / 8, .035, .6 * math.sin(k * 2.1), .9)      # stars
    for k in range(0, 60): MUS.put(glass(midi((74, 78, 81, 86, 90, 86, 81, 78)[k % 8] + (12 if k % 3 == 0 else 0)), 1.8), bar(60) + k * BAR / 8, .032, .6 * math.sin(k * 2.1), .9)
    MEL = [(28, 77, 1), (29, 76, .5), (29.5, 79, .5), (30, 81, 1), (31, 82, .5), (31.5, 81, .5), (32, 79, .6), (48, 77, 1), (49, 79, .75), (49.75, 76, .25), (50, 81, 1), (51, 84, 1), (52, 86, .75), (52.75, 82, .25), (53, 84, 1), (54, 86, 2), (56, 86, 1), (57, 88, 1), (58, 90, 1.6), (64.5, 81, 1), (65.5, 86, 2)]      # the tune above the roofs: horns and voices
    for b, m, d in MEL: MUS.put(brass((m - 12, m - 24), round(d * BAR, 2), 3000), bar(b), .19 if b < 60 else .09, -.15, .5); MUS.put(choir((m, m - 12), round(d * BAR, 2)), bar(b), .26, .15, .6)
    # signals for the big moments
    for at, g in ((bar(7), 1), (bar(12), .7), (bar(16.5), 1.0), (bar(20.5), .8), (bar(25.5), .55), (bar(28), .6), (bar(34), 1.1), (bar(43), .7), (bar(48), 1.25), (bar(52), .6), (bar(56), .9), (bar(60), .9), (bar(64.5), .75)): DRM.put(boom(), at, .62 * g, 0, .25); DRM.put(crash(), at, .11 * g, 0, .4)
    for a, b, g in ((4.2, 7, .30), (15.75, 16.5, .24), (24.3, 25.5, .14), (32, 34, .32), (46, 48, .36), (57.5, 60, .22)): FX.put(riser(bar(b) - bar(a)), bar(a), g, 0, .2)
    for k in range(12): b = 6 + (1 - (1 - k / 12) ** 1.6); DRM.put(taiko(k % 3), bar(b), .18 + .035 * k, 0, .3)      # roll before the first street
    for b0 in (33.45, 47.45): [DRM.put(taiko(k % 3), bar(b0 + .055 * k), .15 + .04 * k, 0, .3) for k in range(10)]
    for at, g in kicks: DRM.put(kick(), at, g); i = int(at * SR); n = min(int(.16 * SR), N - i); duck[i:i + n] = np.minimum(duck[i:i + n], 1 - .45 * np.exp(-np.arange(n) / SR / .055))
    MUS.x *= duck; dark = env([(0, 1), (bar(15.4), 1), (bar(15.65), .12), (bar(16.35), .12), (bar(16.5), 1), (bar(20.4), 1), (bar(20.9), 0), (bar(24.4), 0), (bar(25.5), 1), (T, 1)])          # the music holds its breath while the camera stops at the welder, and sinks below ground together with it
    for B in (MUS, DRM):
        for c in (0, 1): lo = filt(B.x[c], 'low', 480); B.x[c] = B.x[c] * dark + lo * (1 - dark); B.w[c] *= .3 + .7 * dark
    lev = env([(0, .5), (4, .8), (bar(7), 1), (bar(56), 1), (bar(60), .95), (bar(64.5), .95), (118.0, .55), (120, 0)]); MUS.x *= lev; MUS.w *= lev; DRM.x *= lev


# ------------------------------------------------------------------ sounds along the flight
def side_of(p):
    """how far to the right (-1 ... 1) a point is heard, and its distance, for every frame"""
    d = np.asarray(p, float) - TR['pos']; r = np.linalg.norm(d, axis=1); a = np.arctan2(d[:, 1], d[:, 0]) - TR['yaw']; return np.clip(-np.sin(a) * np.minimum(1, np.hypot(d[:, 0], d[:, 1]) / 2), -1, 1) * .85, r


def moving(x, p, near, lo=0.0, hi=T, power=1.0, wet=.1):
    """a sound that is always there, heard from the point (or the moving point) p"""
    pan, r = side_of(p); g = (near / np.maximum(r, near)) ** power * ((FT >= lo) & (FT <= hi)); g = np.interp(t, FT, g).astype(np.float32); pan = np.interp(t, FT, pan); l, r_ = np.cos((pan + 1) * np.pi / 4) * 1.2, np.sin((pan + 1) * np.pi / 4) * 1.2; y = x * g; FX.x[0] += (y * l).astype(np.float32); FX.x[1] += (y * r_).astype(np.float32); FX.w[0] += (y * l * wet).astype(np.float32); FX.w[1] += (y * r_ * wet).astype(np.float32)


def air():
    """wind: speed of the flight, and a hard gust for every quick turn"""
    v = np.linalg.norm(np.gradient(TR['local'], 1 / camera.FPS, axis=0), axis=1); space = np.interp(FT, [0, 6.2, 8.6, 98.8, 100.2, 104, 106.5, 120], [0, 0, 1, 1, .32, .32, 0, 0]); under = np.interp(FT, [36.7, 37.7, 45.0, 46.1], [0, 1, 1, 0]); roll = np.abs(np.gradient(np.unwrap(TR['roll']), 1 / camera.FPS)); yaw = np.gradient(np.unwrap(TR['yaw']), 1 / camera.FPS); sm = lambda x, k: np.convolve(x, np.hanning(k) / np.hanning(k).sum(), 'same')
    g1 = np.clip(sm(v, 9) / 60, 0, 1.6) ** 1.1 * space * (1 - .85 * under); g2 = np.clip(sm(roll + .8 * np.abs(yaw), 7) / 2.2, 0, 1.3) ** 1.5 * space * (1 - under); pan = np.interp(t, FT, np.clip(sm(yaw, 13) * .5, -.7, .7))
    for c in (0, 1): FX.x[c] += filt(noise(seed=3 + c), 'band', (160, 1100), 1) * np.interp(t, FT, g1).astype(np.float32) * .10 + filt(noise(seed=23 + c), 'band', (700, 3600), 1) * (np.interp(t, FT, g2) * (1 + (1 if c else -1) * pan)).astype(np.float32) * .085


def jet():
    """the two airliners the camera shoots past"""
    import extras; q = Q(5.0) - 2.2; near = 1 / (1 + (q * 3.2) ** 2); x = filt(noise(len(q), 91), 'band', (70, 900), 1) * .9 + filt(noise(len(q), 92), 'band', (900, 4200), 1) * .5 + .35 * np.sin(pi2 * np.cumsum(1500 - 420 * np.tanh(q * 3)) / SR); FX.put((x * near).astype(np.float32), extras.AIR_T - 2.2, .20, -.5, .3); FX.put((x * near ** 2.2).astype(np.float32), extras.AIR_2 - 2.2, .15, -.6, .3)


def passes():
    """whoosh of whatever the camera slips past: walls, lamps, trees, chains of light (from the obstacle check) and the vehicles of the traffic simulation"""
    import os, traffic; f = f'{os.path.dirname(os.path.abspath(__file__))}/../cache/obstacles.npz'
    if os.path.exists(f):
        import obstacles; k = np.where((FT > 12.4) & (FT < 103))[0]; tt = np.arange(12.4, 103, 1 / 96); P = np.stack([np.interp(tt, FT[k], TR['pos'][k, i]) for i in range(3)], 1); d, _ = obstacles.clearance(P); last = -9
        for i in np.argsort(d):
            if d[i] > 3.2: break
            if 37.2 < tt[i] < 45.6 or any(abs(tt[i] - q) < .16 for q in got_): continue
            got_.append(tt[i]); s = rng.choice([-1, 1]) * rng.uniform(.3, .85); n = int(.6 * SR); q = np.arange(n) / SR - .26; FX.put(filt(noise(n), 'band', (240, 2600), 1) * (1 / (1 + (q * 26) ** 2)).astype(np.float32), tt[i] - .26, .21 * (1.3 - d[i] / 3.4), s, .1)
    for at, side, kind in traffic.fly_bys():
        q = Q(2.0) - 1.0; near = 1 / (1 + (q * 20 / max(abs(side), 2.5)) ** 2); x = filt(noise(len(q)), 'band', (150, 1500) if kind != 'bus' else (80, 700), 1) * near.astype(np.float32) * .13; f0 = {'moto': 96, 'bus': 48}.get(kind, 62); ph = pi2 * np.cumsum(f0 * (1 - .12 * np.tanh(q * 6))) / SR; x = x + (sum(np.sin(ph * h) / h for h in range(1, 9)) * near * (.05 if kind == 'moto' else .06 if kind == 'bus' else .025)).astype(np.float32); FX.put(x, at - 1.0, min(1.0, 5 / max(abs(side), 3.0)), np.sign(side) * .6, .05)
    for at, f, pan in ((22.6, 415, -.6), (31.3, 370, .6), (33.9, 440, -.4), (62.1, 392, .5), (68.3, 415, -.5), (73.4, 370, .4), (88.9, 330, -.5), (94.6, 392, .5)): q = Q(.36); FX.put((np.sign(np.sin(pi2 * f * q)) * .5 + np.sign(np.sin(pi2 * f * 1.26 * q)) * .5).astype(np.float32) * adsr(len(q), .01, .02, .9, .06), at, .022, pan, .6)       # horns


got_ = []


def voices():
    """murmur of the people: many short vowel-like bursts, never intelligible; laughter"""
    for a, b, dens, g in ((13, 21.3, 26, .034), (22.2, 26.2, 14, .020), (30.6, 36.6, 14, .024), (37.4, 45.2, 16, .022), (45.8, 47.9, 14, .02), (60.6, 65.6, 9, .018), (69.2, 76.3, 34, .036)):
        for _ in range(int((b - a) * dens)):
            f0 = rng.choice([rng.uniform(95, 150), rng.uniform(170, 260)]); d = rng.uniform(.09, .34); q = Q(d); ph = pi2 * np.cumsum(f0 * (1 + rng.uniform(-.12, .12) * q / d)) / SR; F = rng.choice([500, 620, 730, 400]); x = sum(np.sin(ph * h) * math.exp(-((f0 * h - F) / 260) ** 2 / 2) + .35 * np.sin(ph * h) * math.exp(-((f0 * h - F * 2.2) / 330) ** 2 / 2) for h in range(1, 13)).astype(np.float32) * np.hanning(len(q)).astype(np.float32); FX.put(x, rng.uniform(a, b), g * rng.uniform(.3, 1), rng.uniform(-.9, .9), .4)


def the_trench():
    """six lanes of traffic between hard walls, bridges and rings that flash past, the whirr of the drones, steam, the trams"""
    import trench as R; g = env([(84.6, 0), (86.6, 1), (98.6, 1), (100.4, 0)]); q = (g > 0).astype(np.float32)
    for c in (0, 1): FX.x[c] += filt(noise(seed=141 + c), 'band', (70, 620), 1) * g * (.12 + .03 * np.sin(pi2 * .9 * t + 2 * c)).astype(np.float32); FX.w[c] += filt(noise(seed=143 + c), 'band', (300, 2400), 1) * g * .03
    s = fp.to_gran(TR['pos'][:, :2])[0]; k = (FT > 85) & (FT < 100.5); when = lambda x: float(np.interp(x, np.maximum.accumulate(s[k]), FT[k])); hits = [(x, .34) for x, _ in fp.BRIDGES] + [(x, .24) for x in R.GANTRY + R.TRUSS] + [(x, .20) for x in R.RINGS] + [(R.WALK, .16)]
    for x, v in hits: n = int(.7 * SR); u = np.arange(n) / SR - .30; FX.put(filt(noise(n), 'band', (90, 1500), 1) * (np.exp(-(u / .055) ** 2) + .35 * np.exp(-np.abs(u) * 11)).astype(np.float32), when(x) - .30, v, 0, .35)
    for i, x in enumerate(R.RINGS): FX.put(glass(midi((86, 90, 93)[i]), 2.2), when(x), .07, (-.5, .5, 0)[i], .9)
    n = int(1.6 * SR); u = np.arange(n) / SR - .7; FX.put(filt(noise(n), 'band', (1800, 9000), 1) * np.exp(-(u / .30) ** 2).astype(np.float32), when(R.STEAM) - .7, .16, 0, .5)
    for i, (f0, pan) in enumerate(((410, -.45), (455, .45), (380, .05))): w = f0 * (1 + .05 * np.sin(pi2 * .55 * t + 2 * i) + .02 * np.sin(pi2 * 1.7 * t + i)); ph = pi2 * np.cumsum(w) / SR; a = env([(86.6, 0), (88.2, 1), (97.6, 1), (99.0, 0)]); y = (sum(np.sin(ph * h) / h for h in (1, 2, 3, 4, 6)) * a * .0085).astype(np.float32); FX.x[0] += y * (1 - pan); FX.x[1] += y * (1 + pan)


def works():
    """night works on the boulevard: arc welder, grinder, generator, big fans, reversing beeper"""
    import worksite as WS, flightplan as fp; at = lambda x, y, z: np.array([*fp.uv(262.0 + x, -y), z]); cr = np.random.default_rng(4); arc = np.repeat(cr.random(N // 160 + 1) > .28, 160)[:N].astype(np.float32); buzz = np.sign(np.sin(pi2 * 100 * t)) * .5 + np.sin(pi2 * 200 * t) * .4; x = (filt(noise(seed=71), 'band', (900, 7000), 1) * (1.2 * np.abs(np.sin(pi2 * 50 * t)) + .3) + .35 * filt(buzz.astype(np.float32), 'high', 300, 1)) * filt(arc, 'low', 700, 1); moving(x.astype(np.float32) * .15, at(*WS.WELD), 2.2, 22.5, 34)
    y = filt(noise(seed=72), 'band', (2300, 7600), 1) + .5 * np.sin(pi2 * np.cumsum(1480 + 60 * np.sin(pi2 * 1.3 * t) + 25 * filt(noise(seed=73), 'low', 20, 1) * 30) / SR) + .3 * np.sin(pi2 * np.cumsum(2960 + 120 * np.sin(pi2 * 1.3 * t)) / SR); moving(y.astype(np.float32) * .10, at(*WS.GRIND), 2.0, 21.5, 32.5)
    moving((np.sign(np.sin(pi2 * 52 * t)) * .3 + np.sin(pi2 * 104 * t) * .4 + filt(noise(seed=74), 'band', (80, 500), 1) * .5).astype(np.float32) * .10, at(26, -2, 1), 4.0, 20.5, 36); fan = filt(noise(seed=75), 'band', (110, 900), 1) * (1 + .5 * np.sin(pi2 * 23 * t)); moving((fan * .30).astype(np.float32), at(9, 0, 1.4), 4.0, 22.5, 34)
    for k in np.arange(23.4, 31.4, .52): q = Q(.24); FX.put((np.sin(pi2 * 1240 * q) * np.hanning(len(q)) ** .3).astype(np.float32), k, .018, .5, .3)
    q = Q(.5); FX.put(filt(noise(len(q)), 'band', (90, 1300), 1) * (np.exp(-((q - .24) / .07) ** 2)).astype(np.float32), float(camera.t_at_u(299.3)) - .24, .42, 0, .2)      # under the pipe bridge


def tram():
    import details as D, flightplan as fp
    for i, (_, o, d, t0, s0, v) in enumerate(D.TRAMS):
        p = np.stack([np.array([*fp.diag(s0 + d * v * (x - t0), o), 1.2]) for x in FT]); x = filt(noise(seed=80 + i), 'band', (60, 480), 1) * .55 + filt(noise(seed=82 + i), 'band', (1400, 3200), 1) * .10 + (np.sin(pi2 * 318 * t) * .10 + np.sin(pi2 * 640 * t) * .05); moving(x.astype(np.float32) * .42, p, 4.0, t0 - 6, t0 + 6)
        for k in (0, .28, .56): FX.put(bell(1180 if i == 0 else 1050, 1.1), t0 + .15 + k, .055 if i == 0 else .03, -.6, .4)


def under_ground():
    import metro as M; hall = env([(A(57.2), 0), (A(58.6), 1), (A(73.2), 1), (A(74.8), 0)]); hum = sum(np.sin(pi2 * f * t) * a for f, a in ((100, .5), (200, .3), (300, .16))).astype(np.float32); FX.x += hum * hall * .012
    q = Q(.13); FX.put((np.sin(pi2 * 1760 * q) * adsr(len(q), .004, .01, .9, .04)).astype(np.float32), A(59.45), .05, .2, .8); esc = env([(A(70.2), 0), (A(71.4), 1), (A(73.8), 1), (A(74.6), 0)])
    for c in (0, 1): FX.x[c] += filt(noise(seed=8 + c), 'band', (60, 260), 1) * esc * .14
    roll = env([(A(57.4), 0), (A(59.6), .55), (A(60.6), .75), (M.T_IN, .12), (M.T_OPEN1, .03), (M.T_GO, .03), (M.T_GO + .5, .65), (A(66), 1), (A(67.4), .9), (M.T_STOP, .06), (M.T_STOP + 1.2, .0)])
    for c in (0, 1): FX.x[c] += filt(noise(seed=10 + c), 'band', (50, 420), 1) * roll * .46
    v = env([(A(57), 0), (A(58.2), 12), (M.T_IN, 0), (M.T_GO, 0), (A(66.2), 17), (M.T_STOP, 0), (120, 0)]); ph = pi2 * np.cumsum(60 + v * 46) / SR; FX.x += (np.sin(ph) + .5 * np.sin(2 * ph) + .3 * np.sin(3.02 * ph)).astype(np.float32) * np.clip(v / 6, 0, 1) * .022
    for k in np.arange(M.T_GO + .6, M.T_STOP - .3, .30):       # rail joints
        for d in (0, .08): q = Q(.09); FX.put(filt(noise(len(q)), 'low', 320) * np.exp(-q * 45).astype(np.float32), k + d, .36, rng.uniform(-.3, .3), .2)
    def chime(at): [FX.put((np.sin(pi2 * f * Q(.42)) * np.exp(-Q(.42) * 6)).astype(np.float32), at + k * .2, .085, 0, .7) for k, f in enumerate((987.8, 784.0))]
    def door(at): q = Q(.6); FX.put(filt(noise(len(q)), 'band', (900, 5200), 1) * adsr(len(q), .05, .3, .35, .25), at, .085, .2, .5); q = Q(.1); FX.put(filt(noise(len(q)), 'low', 240) * np.exp(-q * 50).astype(np.float32), at + .5, .5, 0, .4)
    chime(M.T_OPEN1 - .3); door(M.T_OPEN1); [FX.put((np.sin(pi2 * 1318 * Q(.1))).astype(np.float32) * np.hanning(len(Q(.1))).astype(np.float32), M.T_CLOSE - .7 + .18 * k, .05, 0, .6) for k in range(4)]; door(M.T_CLOSE); chime(M.T_STOP - .4); door(M.T_OPEN2)


def basilica():
    for k, f in enumerate((146.8, 220.0, 174.6, 196.0, 146.8, 220.0, 174.6)): FX.put(bell(f, 6.0), 46.5 + k * BAR, .085, -.3 + .1 * k, .9)
    q = Q(4.0); FX.put(filt(noise(len(q)), 'band', (500, 5000), 1) * (np.exp(-((q - 1.6) / .8) ** 2)).astype(np.float32), 44.6, .05, 0, .3)      # the pond


def fireworks():
    """the bang arrives later than the light, 343 metres per second"""
    import os; f = f'{os.path.dirname(os.path.abspath(__file__))}/../cache/fireworks.npy'; B = np.load(f) if os.path.exists(f) else [(x, 190.0) for x in np.arange(92.4, 104, .4)]
    for i, (t0, d) in enumerate(B):
        at = t0 + d / 343; g = min(1.0, 170 / d); q = Q(1.8); r = np.random.default_rng(300 + i); x = (np.sin(pi2 * (44 * q + 50 * .06 * (1 - np.exp(-q / .06)))) * np.exp(-q * 5) + 1.6 * filt(noise(len(q), 500 + i), 'low', 420, 1) * np.exp(-q * 7) + .25 * filt(noise(len(q), 540 + i), 'band', (600, 3000), 1) * np.exp(-q * 22)); s = r.uniform(-.7, .7); DRM.put(x.astype(np.float32), at, .30 * g, s, .5); c = np.zeros(int(1.6 * SR), np.float32); idx = (r.uniform(.15, 1.5, 70) * SR).astype(int); c[idx] = r.uniform(.3, 1, 70); FX.put(filt(fftconvolve(c, np.exp(-np.arange(400) / 60.0) * r.normal(0, 1, 400))[:len(c)].astype(np.float32), 'band', (1800, 9000), 1), at + .15, .11 * g, -s, .4)


def reverb(B, sec=2.8, sd=21):
    q = Q(sec); out = []
    for c in (0, 1): ir = filt(noise(len(q), sd + c), 'band', (170, 5600), 1) * np.exp(-q * 2.3).astype(np.float32); ir[:int(.014 * SR)] = 0; ir /= np.sqrt((ir ** 2).sum()); out.append(fftconvolve(B.w[c], ir)[:N].astype(np.float32))
    return np.array(out)


def part(names):
    for n in names: globals()[n]()
    return [B.x if np.any(B.x) else None for B in (MUS, DRM, FX)] + [B.w if np.any(B.w) else None for B in (MUS, DRM, FX)]


if __name__ == '__main__':
    import multiprocessing as mp
    out = sys.argv[1] if len(sys.argv) > 1 else 'soundtrack.wav'; rm = lambda x: float(np.sqrt((x ** 2).mean()))
    with mp.get_context('fork').Pool(3) as pool:
        for r in pool.imap(part, [('score',), ('air', 'jet', 'passes', 'voices', 'fireworks'), ('the_trench', 'works', 'tram', 'under_ground', 'basilica')]):
            for B, x, w in zip((MUS, DRM, FX), r[:3], r[3:]):
                if x is not None: B.x += x
                if w is not None: B.w += w
    print(f'music {rm(MUS.x):.3f}  drums {rm(DRM.x):.3f}  sounds {rm(FX.x):.3f}', flush=True)
    gain = dict(m=1.15, d=.58, f=1.45); X = gain['m'] * (MUS.x + .42 * reverb(MUS)) + gain['d'] * (DRM.x + .30 * reverb(DRM, 2.2, 31)) + gain['f'] * (FX.x + .42 * reverb(FX, 2.6, 41)); X = np.stack([filt(x, 'high', 26) for x in X]); X = np.stack([x + .55 * filt(x, 'high', 1800, 1) for x in X]); X *= env([(0, 0), (1.2, 1), (117.6, 1), (119.9, 0), (120, 0)])
    loud = lambda sec: np.sqrt(np.maximum(uniform_filter1d((X ** 2).mean(0).astype(float), int(sec * SR), mode='constant'), 0)); rms = loud(.2); X *= .16 / np.percentile(rms, 85); lev = loud(.5); X *= np.minimum(1, (.115 / np.maximum(lev, 1e-4)) ** .62); X = np.tanh(X * 1.7) / 1.7; X *= .90 / np.abs(X).max()          # gentle compressor and limiter
    with wave.open(out, 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((X.T * 32767).astype('<i2').tobytes())
    print('written', out, 'rms per 10 s:', [round(rm(X[:, i * SR:(i + 10) * SR]), 3) for i in range(0, T, 10)])
