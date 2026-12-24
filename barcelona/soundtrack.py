"""Soundtrack for the flight, synthesised from scratch (no samples, no licences): music + ambience + the sounds of what the camera passes.
python soundtrack.py out.wav          48 kHz stereo, exactly as long as the film"""
import sys, math, wave
import numpy as np
from scipy.signal import butter, sosfilt, fftconvolve
import camera

SR = 48000; T = camera.SECONDS; N = SR * T; t = np.arange(N) / SR; rng = np.random.default_rng(12)
mixL = np.zeros(N, np.float32); mixR = np.zeros(N, np.float32); wetL = np.zeros(N, np.float32); wetR = np.zeros(N, np.float32)
TR = camera.T_(); env = lambda pts: np.interp(t, *zip(*pts)).astype(np.float32)


def filt(x, kind, f, order=2): return sosfilt(butter(order, np.array(f) / (SR / 2) if np.ndim(f) else f / (SR / 2), kind, output='sos'), x).astype(np.float32)


def noise(n=N, seed=0): return np.random.default_rng(seed).normal(0, 1, n).astype(np.float32)


def put(x, at, gain=1.0, pan=0.0, wet=.0):
    """add mono sound x at time `at`; pan -1 left ... 1 right; wet = share sent to the reverb"""
    i = int(at * SR); a = max(0, -i); b = min(len(x), N - i)
    if b <= a: return
    y = x[a:b] * gain; l = math.cos((pan + 1) * math.pi / 4); r = math.sin((pan + 1) * math.pi / 4); s = slice(i + a, i + b)
    mixL[s] += y * l; mixR[s] += y * r
    if wet: wetL[s] += y * l * wet; wetR[s] += y * r * wet


def adsr(n, a, d, s, r): e = np.ones(n, np.float32) * s; na, nd, nr = int(a * SR), int(d * SR), int(r * SR); na = min(na, n); e[:na] = np.linspace(0, 1, na); k = min(nd, n - na); e[na:na + k] = np.linspace(1, s, nd)[:k]; nr = min(nr, n); e[-nr:] *= np.linspace(1, 0, nr); return e


midi = lambda m: 440.0 * 2 ** ((m - 69) / 12)

# ------------------------------------------------------------------ music: 84 bpm, D minor -> F major when the basilica appears
BPM = 84.0; BEAT = 60 / BPM; BAR = 4 * BEAT
PROG = [(50, 57, 62, 65, 69), (46, 53, 58, 62, 65), (41, 53, 57, 60, 65), (48, 55, 60, 64, 67)]          # Dm  Bb  F  C
PROG2 = [(41, 53, 57, 60, 65, 69), (48, 55, 60, 64, 67, 72), (50, 57, 62, 65, 69, 74), (46, 53, 58, 62, 65, 70)]     # F  C  Dm  Bb


def pad(notes, dur, bright=900.0):
    n = int((dur + 1.6) * SR); tt = np.arange(n) / SR; L = np.zeros(n, np.float32); R = np.zeros(n, np.float32)
    for m in notes:
        for k, d in enumerate((-.07, .0, .08)):
            f = midi(m + d); ph = rng.uniform(0, 6.28); w = sum(np.sin(2 * np.pi * f * h * tt + ph * h) / h ** 1.35 for h in range(1, 9) if f * h < 9000).astype(np.float32); g = .5 + .5 * k / 2
            L += w * (1 - g * .7); R += w * (.3 + g * .7)
    e = adsr(n, 1.1, .4, .85, 1.5); return filt(L * e, 'low', bright), filt(R * e, 'low', bright)


def pluck(m, dur=1.6, bright=.996):       # nylon-string guitar, Karplus-Strong
    f = midi(m); p = max(2, int(SR / f)); n = int(dur * SR); b = rng.uniform(-1, 1, p).astype(np.float64); b = np.convolve(np.r_[b[-3:], b], [.2, .3, .3, .2], 'valid')[:p]; out = np.zeros(n); buf = b.copy(); i = 0
    while i < n: k = min(p, n - i); out[i:i + k] = buf[:k]; buf = bright * (.5 * buf + .5 * np.roll(buf, 1)); i += p
    return (out * np.minimum(1, np.arange(n) / 60) * np.exp(-np.arange(n) / SR * 1.2)).astype(np.float32)


def kick(): n = int(.38 * SR); q = np.arange(n) / SR; return (np.sin(2 * np.pi * (46 * q + 60 * .045 * (1 - np.exp(-q / .045)))) * np.exp(-q * 9)).astype(np.float32)
def hat(d=.05): n = int(d * 4 * SR); return filt(rng.normal(0, 1, n).astype(np.float32), 'high', 7500) * np.exp(-np.arange(n) / SR / d)
def clap():      # palmas
    n = int(.16 * SR); q = np.arange(n) / SR; x = filt(rng.normal(0, 1, n).astype(np.float32), 'band', (1100, 3400)); return x * (np.exp(-q * 55) + .7 * np.exp(-np.abs(q - .011) * 300)).astype(np.float32)
def bell(f, dur=5.0, g=1.0): n = int(dur * SR); q = np.arange(n) / SR; return sum(a * np.sin(2 * np.pi * f * r * q) * np.exp(-q * d) for r, a, d in ((.5, .5, .5), (1, 1, .8), (1.19, .55, 1.1), (1.5, .35, 1.4), (2, .6, 1.8), (2.52, .3, 2.6), (3.01, .22, 3.5))).astype(np.float32) * g


def music():
    bars = int(T / BAR) + 1; pads = {}
    lev = env([(0, .25), (5, .55), (14, .8), (28, .85), (31, 1), (54, 1), (58.2, .35), (60, .22), (73.5, .25), (75.6, .9), (86, 1), (104, 1.05), (113, .9), (118.5, .35), (120, 0)]); L = np.zeros(N, np.float32); R = np.zeros(N, np.float32); D = np.zeros(N, np.float32)
    def add(buf, x, at, g=1.0): i = int(at * SR); k = min(len(x), N - i); buf[i:i + k] += x[:k] * g if k > 0 else 0
    ks, hs, hl, cl = kick(), hat(.03), hat(.09), clap()
    for b in range(bars):
        at = b * BAR
        if at >= T - .5: break
        grand = at > 74.0; ch = (PROG2 if grand else PROG)[b % 4]; key = (b % 4, grand)
        if key not in pads: pads[key] = pad(ch, BAR, 2700.0 if grand else 1500.0)
        l, r = pads[key]; add(L, l, at, .030); add(R, r, at, .030)
        root = ch[0] - (12 if ch[0] > 45 else 0); n = int(BAR * SR); q = np.arange(n) / SR; add(D, (np.sin(2 * np.pi * midi(root) * q) + .25 * np.sin(4 * np.pi * midi(root) * q)).astype(np.float32) * adsr(n, .02, .3, .75, .25), at, .092 if at > 14 else .045)
        if at > 4:         # guitar arpeggio, eighth notes
            pat = (0, 2, 3, 4, 3, 2, 4, 3) if b % 2 else (0, 3, 2, 4, 2, 3, 4, 2)
            for k, j in enumerate(pat):
                if 58 < at + k * BEAT / 2 < 73.4 and k % 4: continue
                x = pluck(ch[min(j, len(ch) - 1)] + (12 if (j and grand) else 0), 1.7); s = .5 + .28 * math.sin(k * 1.7 + b); g = .215 * (1.15 if k % 4 == 0 else .85) * rng.uniform(.85, 1.1); add(L, x, at + k * BEAT / 2 + rng.normal(0, .004), g * (1 - s * .6)); add(R, x, at + k * BEAT / 2 + .006, g * (.4 + s * .6))
        drums = 29.5 < at < 55.5 or 85.0 < at < 113
        if drums:
            for k in range(4): add(D, ks, at + k * BEAT, .40 if k in (0, 2) else .22)
            for k in range(8): x = hl if k % 4 == 3 else hs; add(L, x, at + k * BEAT / 2, .050); add(R, x, at + k * BEAT / 2 + .004, .066)
            for k in (1, 2.5, 3): add(L, cl, at + k * BEAT, .15); add(R, cl, at + k * BEAT + .009, .18)
        elif 15 < at < 29.6: [add(D, ks, at + k * BEAT, .26) for k in (0, 2)]
        if grand and at > 84:    # soaring line above the city
            for k, m in enumerate(((81, 79), (76, 79), (77, 81), (82, 77))[b % 4]): nn = int(BAR / 2 * SR * 1.25); q = np.arange(nn) / SR; vib = 1 + .004 * np.sin(2 * np.pi * 5.1 * q) * np.minimum(1, q * 1.4); y = sum(np.sin(2 * np.pi * midi(m) * h * np.cumsum(vib) / SR) / h ** 1.9 for h in (1, 2, 3, 4)).astype(np.float32) * adsr(nn, .35, .3, .8, .7); add(L, y, at + k * BAR / 2, .035); add(R, y, at + k * BAR / 2 + .012, .035)
    under = env([(0, 9000), (56, 9000), (58.6, 520), (73, 520), (75.4, 12000), (120, 12000)]); lo = lambda x: filt(x, 'low', 520, 2)          # the music sinks below ground together with the camera
    w = np.clip((under - 520) / 8000, 0, 1); L = (L * w + lo(L) * (1 - w)) * lev; R = (R * w + lo(R) * (1 - w)) * lev; D = D * lev
    mixL[:] += L + D * .7; mixR[:] += R + D * .7; wetL[:] += L * .35; wetR[:] += R * .35


# ------------------------------------------------------------------ ambience along the flight
def ambience():
    sea = env([(0, 1), (5, .7), (9, .15), (12, 0), (120, 0)]); sw = (.55 + .45 * np.sin(2 * np.pi * t / 6.1 + 1) ** 2).astype(np.float32); [np.add(m, filt(noise(seed=s), 'low', 900) * sea * sw * .20, out=m) for m, s in ((mixL, 1), (mixR, 2))]
    sp = np.interp(t, TR['t'], np.linalg.norm(np.gradient(TR['local'], 1 / camera.FPS, axis=0), axis=1)); hgt = np.interp(t, TR['t'], TR['pos'][:, 2]); outside = env([(0, 1), (56.4, 1), (58, .0), (74, 0), (75.5, 1), (120, 1)]); wind = (np.clip(sp / 140, 0, 1) ** .8 * .10 + np.clip(hgt / 300, 0, 1) * .035).astype(np.float32) * outside
    for m, s in ((mixL, 3), (mixR, 4)): m += filt(noise(seed=s), 'band', (180, 1300), 1) * wind
    city = (env([(0, .15), (10, .4), (16, .8), (30, 1), (56, 1), (57.6, .25), (58.6, 0), (74.2, 0), (76, .9), (84, .5), (92, .25), (120, .2)])); mo = filt(noise(seed=5), 'low', 170) * .5 + filt(noise(seed=6), 'band', (220, 700), 1) * .05
    mixL[:] += mo * city * .22; mixR[:] += np.roll(mo, 900) * city * .22
    # murmur of people: many short vowel-like bursts, never intelligible
    crowd = [(16.5, 29.5, 24, .030), (31, 55, 13, .022), (59, 73, 15, .020), (75.5, 86, 20, .030)]
    for a, b, dens, g in crowd:
        for _ in range(int((b - a) * dens)):
            f0 = rng.choice([rng.uniform(95, 150), rng.uniform(170, 260)]); d = rng.uniform(.09, .34); n = int(d * SR); q = np.arange(n) / SR; ph = 2 * np.pi * np.cumsum(f0 * (1 + rng.uniform(-.12, .12) * q / d)) / SR; F = rng.choice([500, 620, 730, 400]); x = sum(np.sin(ph * h) * math.exp(-((f0 * h - F) / 260) ** 2 / 2) + .35 * np.sin(ph * h) * math.exp(-((f0 * h - F * 2.2) / 330) ** 2 / 2) for h in range(1, 13)).astype(np.float32) * np.hanning(n).astype(np.float32); put(x, rng.uniform(a, b), g * rng.uniform(.3, 1), rng.uniform(-.9, .9), .5)


def passes():
    """whoosh of the vehicles that pass the camera: taken from the real traffic simulation"""
    try: import traffic; P = traffic.fly_bys()
    except Exception as e: print('fly-bys from schedule:', e); r = np.random.default_rng(3); P = [(x, r.choice([-1, 1]) * r.uniform(3, 9), r.choice(['car', 'moto', 'car', 'bus'], p=[.4, .3, .2, .1])) for x in np.arange(31.0, 55.0, .62) + r.uniform(-.2, .2, 39)]
    for at, side, kind in P:
        n = int(2.4 * SR); q = np.arange(n) / SR - 1.2; near = 1 / (1 + (q * 17 / max(abs(side), 2.5)) ** 2); x = filt(rng.normal(0, 1, n).astype(np.float32), 'band', (150, 1500) if kind != 'bus' else (80, 700), 1) * near.astype(np.float32) * .17
        if kind in ('moto', 'bus'): f = (92 if kind == 'moto' else 48) * (1 - .10 * np.tanh(q * 5)); ph = 2 * np.pi * np.cumsum(f) / SR; x = x + (sum(np.sin(ph * h) / h for h in range(1, 9)) * near * (.045 if kind == 'moto' else .07)).astype(np.float32)
        l = np.clip(np.sign(side) * (.35 + .5 * (1 - near)), -1, 1); i = int((at - 1.2) * SR); a = max(0, -i); b = min(n, N - i); g = min(1.0, 5 / max(abs(side), 3.0))
        if b > a: s = slice(i + a, i + b); mixL[s] += x[a:b] * g * np.sqrt((1 - l[a:b]) / 2); mixR[s] += x[a:b] * g * np.sqrt((1 + l[a:b]) / 2)
    for at, f, pan in ((34.2, 415, -.6), (41.7, 370, .5), (49.3, 440, -.3)): n = int(.34 * SR); q = np.arange(n) / SR; put((np.sign(np.sin(2 * np.pi * f * q)) * .5 + np.sign(np.sin(2 * np.pi * f * 1.26 * q)) * .5).astype(np.float32) * adsr(n, .01, .02, .9, .06), at, .020, pan, .6)       # distant horns


def light_tunnel():
    """the light arches of Placa de Tetuan: a soft gust and a rising glass note for each one, then the ticking of the pedestrian signal"""
    import plaza
    for k, (u, m) in enumerate(zip(plaza.ARCHES, (79, 84, 86, 88, 91))):
        at = float(camera.t_at_u(u)); n = int(1.2 * SR); q = np.arange(n) / SR - .6; near = (1 / (1 + (q * 17 / 3.3) ** 2)).astype(np.float32)
        for buf, sd in ((mixL, 0), (mixR, 1)): i = int((at - .6) * SR); buf[i:i + n] += filt(noise(n, 700 + 2 * k + sd), 'band', (260, 2400), 1) * near * .085
        put(bell(midi(m), 3.0) * np.minimum(1, np.arange(int(3.0 * SR)) / (.012 * SR)).astype(np.float32), at - .02, .040, (-.5, .4, -.2, .5, 0)[k], .9)
    for at in np.arange(55.2, 57.3, .30): n = int(.045 * SR); q = np.arange(n) / SR; put((np.sin(2 * np.pi * 1850 * q) * np.hanning(n)).astype(np.float32), at, .016, -.25, .3)


def metro_sounds():
    import metro as M; hall = env([(57.2, 0), (58.6, 1), (73.2, 1), (74.8, 0)]); hum = sum(np.sin(2 * np.pi * f * t) * a for f, a in ((100, .5), (200, .3), (300, .16))).astype(np.float32); mixL[:] += hum * hall * .012; mixR[:] += hum * hall * .012
    # gate beep, escalator rumble
    n = int(.13 * SR); q = np.arange(n) / SR; put((np.sin(2 * np.pi * 1760 * q) * adsr(n, .004, .01, .9, .04)).astype(np.float32), 59.45, .05, .2, .8); esc = env([(70.2, 0), (71.4, 1), (73.8, 1), (74.6, 0)]); mixL[:] += filt(noise(seed=8), 'band', (60, 260), 1) * esc * .12; mixR[:] += filt(noise(seed=9), 'band', (60, 260), 1) * esc * .12
    # train arrives, doors, motor sweep, ride, brakes
    roll = env([(57.4, 0), (59.6, .55), (60.6, .75), (M.T_IN, .12), (M.T_OPEN1, .03), (M.T_GO, .03), (M.T_GO + .9, .65), (66, 1), (67.4, .9), (M.T_STOP, .06), (71.5, .0)]); mixL[:] += filt(noise(seed=10), 'band', (50, 420), 1) * roll * .42; mixR[:] += filt(noise(seed=11), 'band', (50, 420), 1) * roll * .42
    v = env([(57, 0), (58.2, 12), (M.T_IN, 0), (M.T_GO, 0), (66.2, 17), (M.T_STOP, 0), (120, 0)]); ph = 2 * np.pi * np.cumsum(60 + v * 46) / SR; mot = (np.sin(ph) + .5 * np.sin(2 * ph) + .3 * np.sin(3.02 * ph)).astype(np.float32) * np.clip(v / 6, 0, 1); mixL[:] += mot * .020; mixR[:] += mot * .020
    for k in np.arange(M.T_GO + 1.0, M.T_STOP - .6, .46):       # rail joints
        for d in (0, .11): n = int(.09 * SR); x = filt(rng.normal(0, 1, n).astype(np.float32), 'low', 320) * np.exp(-np.arange(n) / SR * 45); put(x, k + d, .34, rng.uniform(-.3, .3), .2)
    def chime(at): [put((np.sin(2 * np.pi * f * np.arange(int(.42 * SR)) / SR) * np.exp(-np.arange(int(.42 * SR)) / SR * 6)).astype(np.float32), at + k * .24, .085, 0, .7) for k, f in enumerate((987.8, 784.0))]
    def door(at): n = int(.75 * SR); x = filt(rng.normal(0, 1, n).astype(np.float32), 'band', (900, 5200), 1) * adsr(n, .05, .3, .35, .3); put(x, at, .075, .2, .5); k = int(.1 * SR); put(filt(rng.normal(0, 1, k).astype(np.float32), 'low', 240) * np.exp(-np.arange(k) / SR * 50), at + .62, .5, 0, .4)
    chime(M.T_OPEN1 - .35); door(M.T_OPEN1); [put((np.sin(2 * np.pi * 1318 * np.arange(int(.12 * SR)) / SR)).astype(np.float32) * np.hanning(int(.12 * SR)).astype(np.float32), M.T_CLOSE - .9 + .22 * k, .05, 0, .6) for k in range(4)]; door(M.T_CLOSE); chime(M.T_STOP - .5); door(M.T_OPEN2)


def basilica():
    for k, f in enumerate((196.0, 261.6, 233.1, 174.6, 196.0, 261.6)): put(bell(f, 6.0), 76.6 + k * 1.72, .060, -.25 + .1 * k, .9)
    for k, f in enumerate((130.8, 174.6, 130.8)): put(bell(f, 8.0), 104.2 + k * 2.9, .05, .1, 1.0)
    # rising shimmer while spiralling around the towers
    e = env([(84, 0), (94, .6), (102, 1), (108, .4), (112, 0)]); s = sum(np.sin(2 * np.pi * midi(m) * t + i) * (.5 + .5 * np.sin(2 * np.pi * t * (.21 + .07 * i))) for i, m in enumerate((84, 88, 91, 96))).astype(np.float32); mixL[:] += s * e * .008; mixR[:] += np.roll(s, 700) * e * .008


def reverb():
    n = int(3.2 * SR); q = np.arange(n) / SR; out = []
    for w, s in ((wetL, 21), (wetR, 22)): ir = filt(noise(n, s), 'band', (160, 5200), 1) * np.exp(-q * 2.1).astype(np.float32); ir[:int(.012 * SR)] = 0; ir /= np.sqrt((ir ** 2).sum()); out.append(fftconvolve(w, ir)[:N].astype(np.float32))
    return out


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else 'soundtrack.wav'
    for f in (music, ambience, passes, light_tunnel, metro_sounds, basilica): f(); print(f.__name__, 'peak %.2f' % np.abs(mixL).max(), flush=True)
    a, b = reverb(); L, R = mixL + a * .42, mixR + b * .42; L, R = (filt(x, 'high', 28) for x in (L, R)); L, R = (x + .55 * filt(x, 'high', 2200, 1) for x in (L, R)); fade = env([(0, 0), (1.6, 1), (117.2, 1), (119.9, 0), (120, 0)]); X = np.stack([L * fade, R * fade], 1)
    rms = np.sqrt(np.convolve((X ** 2).mean(1), np.ones(SR // 5) / (SR // 5), 'same')); X *= .15 / np.percentile(rms, 85); X = np.tanh(X * 1.15) / 1.15; X *= .89 / np.abs(X).max()          # gentle limiter
    with wave.open(out, 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((X * 32767).astype('<i2').tobytes())
    print('written', out, 'rms per 10 s:', [round(float(np.sqrt((X[i * SR:(i + 10) * SR] ** 2).mean())), 3) for i in range(0, T, 10)])
