"""Der Taktplan von "Fallen". Alles haengt an Schlaegen b der Geschichte (0 bis 32), nicht an Sekunden.
Die Geschichte laeuft halb so schnell wie der Song: Songschlag B = 2 b + 0,5. Der halbe Schlag Versatz legt Tore, Landung und Lichtstoesse auf die Snare, Schritte und Brueche auf das Raster.
Die Figur faellt auf ein Moebiusband aus Beton, rennt eine Runde, waehrend es hinter ihr zerfaellt, und faellt kopfueber auf das naechste Band.
Der Loop schliesst sich, weil jedes Band H Meter unter dem vorigen haengt: Bild 385 ist Bild 1, nur ein Band tiefer."""
import math
import numpy as np
BPM, BEATS, BILDER, SEK = 120.0, 32, 24, 32.0; FRAMES = round(SEK * BILDER); FPS = 2 * BILDER; V0 = .25   # FPS: Bilder je Sekunde der Geschichte, V0: Vorlauf bis zum ersten Songschlag
R, HW, TH = 17.0, 3.5, .9; L = 2 * math.pi * R; H = 92.0      # Radius, halbe Breite, Dicke, Umfang, Abstand der Baender
LAND, JUMP0, JUMP1, STOP, DROP = 4.5, 15.0, 16.5, 24.5, 27.0  # Landung auf der Snare; im Sprung setzen die Drums aus (Songschlag 32 = 15,75)
TORE = [1.5 + 2 * k for k in range(16)]; KICKS = sorted((B - .5) / 2 for k in range(8) for B in (.5 + 4 * k, 3. + 4 * k)); SNARES = [1.5 + 2 * k for k in range(16)]   # Tore, Kicks in Schlaegen der Geschichte, Snares in Songschlaegen (nur die erste Haelfte hat Drums)
S_END = L - 2.6; ISLE = 5.4                                   # hier bleibt die Figur stehen; so lang ist die letzte Insel


def beat(f): return (f - 1) / FRAMES * BEATS - V0
def bild(b): return 1 + (b + V0) * FRAMES / BEATS
def sm(x): x = min(1., max(0., x)); return x * x * (3 - 2 * x)
def ramp(b, a, c): return sm((b - a) / (c - a))
def split(b): return (b, 0.) if b < DROP else (b - BEATS, -H)   # e = Schlag im eigenen Band, dazu Hoehe dieses Bandes


# ---------- Band ----------
def axes(th, c):
    """vorn, rechts, oben bei Umlaufwinkel th und Verdrehung c"""
    rad = np.array([math.cos(th), math.sin(th), 0.]); z = np.array([0., 0., 1.]); return np.array([-math.sin(th), math.cos(th), 0.]), rad * math.cos(c) + z * math.sin(c), z * math.cos(c) - rad * math.sin(c)
def band(s, w=0., h=0.):
    """Bandkoordinaten (Laufmeter, quer, Hoehe ueber der Lauffläche) -> Welt"""
    th = s / R; f, r, n = axes(th, th / 2); return R * np.array([math.cos(th), math.sin(th), 0.]) + r * w + n * (h + TH / 2)


# ---------- Lauf ----------
def _speed(b): return ramp(b, LAND + .1, LAND + 1.1) * (1 - ramp(b, 23.3, STOP))
_B = np.linspace(LAND, STOP, 2001); _V = np.array([_speed(b) for b in _B]); _S = np.concatenate([[0], np.cumsum((_V[1:] + _V[:-1]) / 2)]); _S *= S_END / _S[-1]
def run(b): return float(np.interp(b, _B, _S))
def when(s): return float(np.interp(s, _S, _B))
GAP = (run(JUMP0) + .5, run(JUMP1) - .5)
def hop(b): u = (b - JUMP0) / (JUMP1 - JUMP0); return 4 * 1.55 * u * (1 - u) if 0 < u < 1 else 0.
def drop(e): u = (e - (DROP - BEATS)) / (LAND - DROP + BEATS); return min(1., max(0., u)) ** 2
def foot(e):
    """Standpunkt der Figur im eigenen Band; e < LAND heisst: noch im Fall von oben"""
    if e >= LAND: return band(run(e), 0, hop(e))
    a = band(S_END) + np.array([0, 0, H]); z = band(0.); d = drop(e); k = ramp(e, DROP - BEATS, LAND); return np.array([a[0] + (z[0] - a[0]) * k, a[1] + (z[1] - a[1]) * k, a[2] + (z[2] - a[2]) * d])
def frame(e):
    """Achsen, in denen Kamera und Figur denken. Im Fall dreht sich die Welt um die letzte halbe Drehung weiter"""
    if e >= LAND: s = run(e); return axes(s / R, s / R / 2)
    k = ramp(e, DROP - BEATS, -.1); th = (1 - k) * (S_END / R - 2 * math.pi); return axes(th, math.pi + (1 - k) * (S_END / R / 2 - math.pi) + math.pi * k)


# ---------- Zerfall ----------
def breaks(s, rnd=0.):
    """Schlag, auf dem das Stueck bei Laufmeter s bricht: rueckt in Achteln nach, die Luecke bricht vorab, die Insel zuletzt"""
    if s > L - ISLE: return DROP
    if GAP[0] < s < GAP[1]: return 13.5 + .5 * (s - GAP[0]) / (GAP[1] - GAP[0]) + rnd * .2
    b = when(max(0, s)); lag = 1.55 - .55 * ramp(b, 17, 23); return min(25.5, math.ceil((b + lag) * 2) / 2) + rnd * .16


# ---------- Kamera ----------
class Loop:
    """Periodische Kurve durch Stuetzpunkte, ohne Ueberschwingen, leicht geglaettet"""
    def __init__(s, keys, sigma=.16):
        k = sorted(keys); x = np.array([q[0] for q in k], float); y = np.array([q[1:] for q in k], float); x = np.concatenate([x - BEATS, x, x + BEATS]); y = np.concatenate([y] * 3); h = np.diff(x)[:, None]; d = np.diff(y, axis=0) / h; m = np.zeros_like(y); a, b = d[:-1], d[1:]; w1, w2 = 2 * h[1:] + h[:-1], h[1:] + 2 * h[:-1]
        with np.errstate(divide='ignore', invalid='ignore'): t = (w1 + w2) / (w1 / a + w2 / b)
        m[1:-1] = np.where(a * b > 0, t, 0); s.x, s.y, s.m, s.g = x, y, m, sigma
    def raw(s, b):
        i = int(np.clip(np.searchsorted(s.x, b, 'right') - 1, 0, len(s.x) - 2)); h = s.x[i + 1] - s.x[i]; t = (b - s.x[i]) / h; return (2*t**3 - 3*t**2 + 1) * s.y[i] + (t**3 - 2*t**2 + t) * h * s.m[i] + (3*t**2 - 2*t**3) * s.y[i + 1] + (t**3 - t**2) * h * s.m[i + 1]
    def __call__(s, b): b %= BEATS; o = np.linspace(-2, 2, 9); w = np.exp(-o * o / 2); w /= w.sum(); return sum(q * s.raw(b + p * s.g) for p, q in zip(o, w))
# Schlag | Kamera: voraus, rechts, hoch | Ziel: voraus, rechts, hoch | Brennweite | Rollen
CAM = Loop([
    (0.0, -4.2, 2.2, 7.6,   1.2, -1.6, -6.0, 24, 4),   (1.6, -4.4, 1.6, 6.4,   1.0, -1.2, -6.0, 22, -4), (3.2, -4.5, 1.1, 5.0,   1.4, -.6, -3.0, 20, -7),
    (4.7, -4.6, 1.3, 1.9,   1.7, 0, .7, 20, -4),       (5.7, -4.0, .7, .8,     3.0, 0, 1.2, 18, 3),      (6.7, -3.2, -1.1, .6,   3.0, .1, 1.3, 17, 5),
    (8.4, .4, -2.8, 1.1,    .2, .2, 1.1, 18, 0),       (10.1, 4.3, -1.2, .9,  -3.0, .1, 1.15, 20, -4),  (10.9, 4.4, -.2, .7,  -2.9, 0, 1.15, 20, -1),
    (11.7, 3.5, -1.8, .8,  -1.8, 0, 1.1, 20, -2),      (12.5, 1.8, -2.65, 1.1,  -.5, 0, 1.1, 19, -1),     (13.4, -.5, -2.35, 1.35,  1.2, .1, 1.0, 18, 1),     (14.6, -2.9, -2.1, 1.5,  3.3, .2, .85, 18, 4),
    (15.7, -1.1, -3.0, .75,  1.4, 0, 1.2, 18, -4),     (16.4, -2.2, -2.25, 1.35,  2.0, 0, 1.1, 18, -2),     (17.2, -3.2, -1.3, .95,  2.6, 0, 1.1, 18, 0),     (18.5, -3.3, .3, .8,     3.0, 0, 1.3, 17, 4),
    (19.6, -2.6, 1.9, 1.9,  2.6, -.1, 1.0, 18, 5),     (21.0, .7, 2.45, 1.6,     .2, 0, 1.1, 18, 2),
    (22.4, 3.7, 1.5, 1.2,  -2.4, 0, 1.1, 20, -3),      (23.5, 4.4, -.7, .9,  -2.0, 0, 1.1, 21, -2),
    (24.8, 6.2, -3.0, 1.7,  -.4, 0, .8, 24, 2),        (26.4, 8.8, -6.2, 3.0,  -.2, 0, .5, 26, 5),       (27.6, 6.8, -5.2, 1.6,   0, 0, .9, 24, 8),
    (28.8, 1.2, -4.5, 4.0,  .2, .1, -.3, 23, 8),       (30.1, -2.4, -2.4, 6.4,   .7, -.3, -2.6, 23, 8),   (31.4, -4.1, 1.7, 7.7,   1.1, -1.4, -5.7, 24, 5)], .26)


def flash(b):
    """Lichtstoss auf jeder Snare; ohne Drums ruhiges Licht"""
    B = (2 * b + .5) % 64; return sum(math.exp(-((B - q) % 64) * 2.6) for q in SNARES) + .2 * ramp(B, 32, 36) * (1 - ramp(B, 61, 64))
def blend(b): b %= BEATS; return 1. if b < LAND or b >= DROP else 1 - ramp(b, LAND, 6.2) if b < 10 else ramp(b, DROP - 1.8, DROP)
def anchor(e):
    """Standpunkt, leicht geglaettet, damit die Kamera beim Aufprall nachfedert"""
    o = np.linspace(-2, 2, 7); w = np.exp(-o * o / 2); w /= w.sum(); return sum(q * foot(max(DROP - BEATS, min(DROP, e + p * .10))) for p, q in zip(o, w))
def camera(b):
    """Weltposition, Zielpunkt, Oben-Richtung, Brennweite, Rollen"""
    e, z0 = split(b); v = CAM(b); f, r, n = frame(e); k = blend(b); A = anchor(e); s = run(e) if e >= LAND else (0. if e > -2 else S_END - L); hh = hop(e) * .55
    def pt(a, w, u):
        q = A + f * a + r * w + n * u
        if k >= 1 or e < 0: return q
        return q * k + band(s + a, w, u + hh) * (1 - k)
    C, T = pt(*v[:3]), pt(*v[3:6]); amp = sum(math.exp(-(b - q) * 5.) for q in KICKS if q <= b < q + 1.4) * .012 + (.16 * math.exp(-(e - LAND) * 3.2) if e >= LAND else 0) + (.05 * math.exp(-(b - DROP) * 3) if b >= DROP else 0)
    C = C + n * amp * math.sin(b * 23.) + r * amp * .7 * math.sin(b * 31. + 1); o = np.array([0, 0, z0]); return C + o, T + o, n, v[6], math.radians(v[7])


# ---------- Figur ----------
class Cyc:
    def __init__(s, keys): k = sorted(keys); x = np.array([q[0] for q in k]); y = np.array([q[1:] for q in k], float); s.x = np.concatenate([x - 1, x, x + 1]); s.y = np.concatenate([y] * 3)
    def __call__(s, p):
        p %= 1; i = np.searchsorted(s.x, p, 'right') - 1; t = (p - s.x[i]) / (s.x[i + 1] - s.x[i]); a, b, c, d = s.y[i - 1:i + 3]; return .5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)
LEG = Cyc([(0, 32, -18, 4), (.14, 6, -34, 12), (.32, -26, -14, -28), (.46, -18, -72, -30), (.62, 26, -118, -10), (.78, 66, -98, 6), (.90, 54, -44, 10)])   # Huefte, Knie, Fuss
def pose(b):
    """Winkel (Grad um die Querachse, dazu Spreizung und Drehung) fuer alle Gelenke"""
    e, _ = split(b); p = b - .5; lA, lB = LEG(p), LEG(p + .5); sw = math.sin(2 * math.pi * (p + .08))
    q = dict(huefte=np.array([-7, 0, 9 * sw]), brust=np.array([-10, 0, -20 * sw]), kopf=np.array([10, 0, 9 * sw]), osR=np.array([lA[0], 2, 0]), usR=np.array([lA[1], 0, 0]), fR=np.array([lA[2], 0, 0]), osL=np.array([lB[0], -2, 0]), usL=np.array([lB[1], 0, 0]), fL=np.array([lB[2], 0, 0]),
             oaL=np.array([-6 + 52 * sw, 30, 0]), uaL=np.array([84 + 16 * sw, 0, 0]), oaR=np.array([-14 - 22 * sw, 26, 0]), uaR=np.array([18 - 10 * sw, 0, 0]))
    def to(w, **t):
        for k, v in t.items(): q[k] = q[k] * (1 - w) + np.array(v, float) * w
    j = ramp(b, JUMP0 - .05, JUMP0 + .35) * (1 - ramp(b, JUMP1 - .35, JUMP1 + .1)); to(j, osR=(78, 2, 0), usR=(-40, 0, 0), fR=(-8, 0, 0), osL=(-46, -2, 0), usL=(-26, 0, 0), fL=(-34, 0, 0), oaL=(34, 4, 0), uaL=(34, 0, 0), oaR=(-58, -10, 0), uaR=(16, 0, 0), brust=(-16, 0, 6), kopf=(14, 0, 0))
    st = ramp(b, 23.7, 24.7); br = math.sin(b * math.pi) * 2.5; to(st, huefte=(-8, 0, 12), brust=(-20 + br, 0, 6), kopf=(6 + 16 * ramp(b, 25.4, 26), 0, -26 * ramp(b, 24.9, 25.5) + 44 * ramp(b, 25.8, 26.6)), osR=(26, 10, 0), usR=(-34, 0, 0), fR=(14, 0, 0), osL=(-4, -10, 0), usL=(-22, 0, 0), fL=(18, 0, 0), oaL=(10, 6, 0), uaL=(34, 0, 0), oaR=(-4, 24, 0), uaR=(8, 0, 0))
    u = 1. if e < LAND - .7 else 1 - ramp(e, LAND - .7, LAND); u = u if e < LAND else 0.; u *= ramp(e, DROP - BEATS, DROP - BEATS + 1.2) if e < 0 else 1.
    if u: w1, w2 = math.sin(e * 2.1), math.sin(e * 2.7 + 1.2); to(u, huefte=(6, 0, 6 * w1), brust=(16, 5 * w2, 8 * w1), kopf=(-22, 0, 10 * w2), osR=(46 + 16 * w1, 12, 0), usR=(-66 - 18 * w2, 0, 0), fR=(-24, 0, 0), osL=(-6 - 16 * w1, -14, 0), usL=(-38 + 20 * w2, 0, 0), fL=(-26, 0, 0), oaL=(38 + 14 * w2, -62, 0), uaL=(34 + 10 * w1, 0, 0), oaR=(52 + 10 * w1, -48, 0), uaR=(22, 0, 0))
    c = ramp(e, LAND - .7, LAND + .05) * (1 - ramp(e, LAND + .12, LAND + .95)) if 0 < e < 7 else 0.; to(c, huefte=(-30, 0, 0), brust=(-34, 0, 8), kopf=(34, 0, 0), osR=(104, 8, 0), usR=(-116, 0, 0), fR=(22, 0, 0), osL=(62, -12, 0), usL=(-122, 0, 0), fL=(26, 0, 0), oaL=(38, -16, 0), uaL=(24, 0, 0), oaR=(-30, -30, 0), uaR=(26, 0, 0)); return q, c, st, u
def body(b):
    """Standpunkt, Achsen (vorn, rechts, oben) der Figur, Hocke 0..1. Im Fall ein halber Salto vorwaerts"""
    e, z0 = split(b); P0 = foot(e) + np.array([0, 0, z0]); _, c, st, u = pose(b)
    if e >= LAND:
        f, r, n = frame(e); fl = 1 - st if not JUMP0 < b < JUMP1 else 0.; lift = (.05 + .05 * math.cos(4 * math.pi * (b - .5 - .42))) * fl * ramp(b, LAND + .5, LAND + 1.2); return P0 + n * lift, f, r, n, c
    a = math.pi * (1 - ramp(e, DROP - BEATS + .3, 3.7)); y, z = np.array([0, 1., 0]), np.array([0, 0, 1.]); f0, _, n0 = axes(S_END / R, S_END / R / 2)   # Start kopfueber: oben = -z
    n = z * math.cos(a) + y * math.sin(a) * 1.; f = np.array([0, math.cos(a), -math.sin(a)]); k = ramp(e, DROP - BEATS, DROP - BEATS + 1.6)
    # am Anfang zeigt "vorn" weiter in Laufrichtung: Drehung um die Hochachse einblenden
    yaw = math.pi * (1 - ramp(e, DROP - BEATS, 1.5)); cy, sy = math.cos(yaw), math.sin(yaw); f = f * cy + np.cross(n, f) * sy + n * np.dot(n, f) * (1 - cy); f = f0 * (1 - k) + f * k; n = n0 * (1 - k) + n * k; f /= np.linalg.norm(f); n -= f * np.dot(f, n); n /= np.linalg.norm(n); return P0, f, np.cross(f, n), n, c
