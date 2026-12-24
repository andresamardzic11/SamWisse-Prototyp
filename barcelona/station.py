"""A space station that drifts past in the first calm seconds, between the camera and the earth: truss, eight solar wings, radiators, modules with lit windows, two docked ships.
It is built 30 times too large and flies 30 times farther away: a million metres from the origin numbers are too coarse for a small thing close to the lens.
Its light is painted in (a cold edge from the hidden sun, the glow of the earth from below), so it costs no lamps.   python station.py   saves cache/station.blend for tests."""
import math
import numpy as np, bpy
from kit import *
import camera

pi = math.pi; BIG = 30.0; T0, T1 = .9, 6.4
WHITE, FOIL, CELL, DARK, STEEL, WINDOW, REDL, STROBE, RADI = range(9)


def materials():
    sun = np.array([.62, .30, .72]); sun /= np.linalg.norm(sun)

    def lit(c, rough=.5, gain=1.0, cells=False):
        def f(nt):
            g = nt.node('ShaderNodeNewGeometry'); n = g.outputs['Normal']; o = nt.node('ShaderNodeTexCoord').outputs['Object']; key = nt.math('MAXIMUM', nt.vmath('DOT_PRODUCT', n, tuple(sun)), 0.0); low = nt.maprange(nt.sep(n)[2], .3, -1.0, 0, 1); col = c
            if cells:      # solar cells: small dark panes between thin golden lines
                s = nt.sep(o); a = nt.math('MAXIMUM', nt.gt(nt.fract(nt.mul(s[0], 1.0)), .93), nt.gt(nt.fract(nt.mul(s[1], 1.0)), .93)); b = nt.white(nt.vmath('FLOOR', o)); col = nt.mix(a, nt.mix(b, (.010, .018, .050), (.030, .050, .120)), (.62, .36, .10))
            else: w = nt.noise(o, 1.3, 5, .65); col = nt.mix(nt.maprange(w, .35, .7), tuple(x * .55 for x in c), c)
            rim = nt.math('POWER', nt.node('ShaderNodeLayerWeight').outputs['Facing'], 4.0); e = nt.vmath('SCALE', col, scale=nt.add(nt.mul(key, 1.15 * gain), .035)); e = nt.mix(1.0, e, nt.vmath('MULTIPLY', col, nt.vmath('SCALE', (.30, .42, .62), scale=nt.mul(low, .55 * gain))), 'ADD', False); e = nt.mix(1.0, e, nt.vmath('SCALE', (.55, .72, 1.0), scale=nt.mul(nt.mul(rim, nt.gt(key, .02)), .30)), 'ADD', False); return nt.emission(e, 1.0)
        return f
    M = [mat('Station White', lit((.72, .73, .74))), mat('Station Foil', lit((.80, .52, .20), gain=1.2)), mat('Station Cells', lit((.1, .1, .1), cells=True, gain=1.5)), mat('Station Dark', lit((.09, .09, .10))), mat('Station Steel', lit((.44, .46, .50))), emat('Station Window', (1.0, .74, .42), 5.0, False), emat('Station Red', (1.0, .04, .03), 26.0, False), emat('Station Strobe', (.95, .98, 1.0), 60.0, False), mat('Station Radiator', lit((.86, .87, .90), gain=1.1))]
    for m in M: m['nofog'] = 1; m.cycles.emission_sampling = 'NONE'
    return M


def tin(m, a, b, r, mt=WHITE, rings=5, n=28):
    """pressurised module: rings, handrails, a cone at each end"""
    a, b = np.array(a, float), np.array(b, float); d = b - a; q = d / np.linalg.norm(d); m.add(cyl(a, b, r, n=n, caps=False), mt, smooth=True); m.add(cyl(b, b + q * r * .45, r, r * .55, n), mt); m.add(cyl(a - q * r * .45, a, r * .55, r, n), mt); [m.add(cyl(a + d * f, a + d * f + q * .12, r * 1.035, n=n), STEEL) for f in np.linspace(.04, .96, rings)]; u = np.cross(q, (0, 0, 1.0)); u = u / np.linalg.norm(u) if np.linalg.norm(u) > .1 else np.array([1.0, 0, 0]); w = np.cross(u, q)
    for k in range(6): e = u * math.cos(k * pi / 3 + .5) + w * math.sin(k * pi / 3 + .5); m.add(cyl(a + d * .1 + e * (r + .10), a + d * .9 + e * (r + .10), .03, n=5), STEEL)
    for k, f in enumerate(np.linspace(.18, .82, 4)): e = u * math.cos(k * 1.9) + w * math.sin(k * 1.9); c = a + d * f + e * r; m.add(cyl(c, c + e * .07, .22, n=14), DARK); m.add(cyl(c + e * .07, c + e * .09, .16, n=14), WINDOW)


def wing(m, x, y0, s):
    """a pair of blankets on a mast, 34 metres long"""
    m.add(cyl((x, y0, 0), (x, y0 + s * 35.0, 0), .16, n=8), FOIL); [m.add(box(5.2, 33.0, .05, (x + q * 3.0, y0 + s * 18.0, 0)), CELL) for q in (-1, 1)]; [m.add(box(11.6, .35, .25, (x, y0 + s * v, 0)), STEEL) for v in (1.2, 34.7)]
    for i in range(22): v = 1.6 + i * 1.5; [m.add(cyl((x - .28, y0 + s * v, .28 * q), (x + .28, y0 + s * (v + 1.5), .28 * q), .03, n=4), FOIL) for q in (-1, 1)]


def station():
    m = MB(); L = 47.0; w = 1.6
    for a in (-w, w):      # main truss along x
        [m.add(cyl((-L, a, b), (L, a, b), .11, n=6), STEEL) for b in (-w, w)]
    xs = np.arange(-L, L + .1, 3.13)
    for i, (a, b) in enumerate(zip(xs[:-1], xs[1:])):
        for p, q in (((-w, -w), (w, -w)), ((w, -w), (w, w)), ((w, w), (-w, w)), ((-w, w), (-w, -w))): m.add(cyl((a, *p), (a, *q), .07, n=5), STEEL); m.add(cyl((a, *(p if i % 2 else q)), (b, *(q if i % 2 else p)), .055, n=5), STEEL)
        if i % 3 == 1: m.add(box(1.9, 1.7, 1.5, ((a + b) / 2, 0, .3)), FOIL if i % 2 else WHITE); m.add(box(.9, 2.9, .5, ((a + b) / 2, .4, -1.3)), DARK)
    for x in (-44, -31.5, 31.5, 44): [wing(m, x, s * 2.2, s) for s in (-1, 1)]; m.add(cyl((x, -2.4, 0), (x, 2.4, 0), .55, n=14), WHITE)
    for x in (-13.0, 13.0):      # radiators
        for k in (-1, 0, 1): m.add(box(3.0, .10, 21.0, (x + k * 3.2, 6.5, -11.5), ), RADI, T(0, 0, 0)); [m.add(box(2.9, .13, .06, (x + k * 3.2, 6.5, -1.6 - 2.1 * j)), STEEL) for j in range(10)]
        m.add(cyl((x - 4.6, 6.5, -1.0), (x + 4.6, 6.5, -1.0), .16, n=8), STEEL); m.add(cyl((x, 1.6, -.8), (x, 6.5, -1.0), .16, n=8), STEEL)
    z = -4.4; tin(m, (0, -21, z), (0, -9, z), 2.05); tin(m, (0, -7.6, z), (0, -2.0, z), 2.25, FOIL, 4); tin(m, (0, -.6, z), (0, 8.0, z), 2.15, WHITE, 6); tin(m, (0, 9.4, z), (0, 15.6, z), 2.2, WHITE, 5); tin(m, (1.8, 12.5, z), (9.4, 12.5, z), 2.1); tin(m, (-1.8, 12.5, z), (-13.0, 12.5, z), 2.1, WHITE, 7); tin(m, (0, -4.8, z - 1.8), (0, -4.8, z - 9.0), 1.45, FOIL, 4); tin(m, (0, 4.2, z - 1.9), (0, 4.2, z - 7.2), 2.0, WHITE, 4); tin(m, (0, 3.6, z + 2.0), (0, 3.6, z + 3.6), 1.6, FOIL, 3)
    c = np.array([0, 4.2, z - 8.6]); m.add(sphere(1.5, 20, 12, c), DARK, smooth=True); [m.add(box(.62, .62, .06, c + np.array([math.cos(a) * 1.18, math.sin(a) * 1.18, -.95])), WINDOW, None) for a in np.arange(6) * pi / 3]; m.add(cyl(c - (0, 0, 1.42), c - (0, 0, 1.52), .55, n=20), WINDOW)      # the window with the best view of the earth
    for p, q in (((0, -23.0, z), (0, -27.5, z)), ((0, -4.8, z - 10.4), (0, -4.8, z - 15.0))): a, b = np.array(p, float), np.array(q, float); m.add(cyl(a, b, 1.35, 1.35, 18), STEEL, smooth=True); m.add(sphere(1.4, 16, 10, a), WHITE, smooth=True); m.add(cyl(b, b + (b - a) * .10, 1.2, 1.5, 18), DARK); [m.add(box(8.6, .06, 1.6, (a + b) / 2 + (s * 6.0, 0, 0)) if abs((b - a)[1]) > 1 else box(8.6, 1.6, .06, (a + b) / 2 + (s * 6.0, 0, 0)), CELL) for s in (-1, 1)]
    m.add(tube([(6, 0, 1.8), (7.5, .6, 7.0), (3.0, 1.0, 12.5), (-3.0, .4, 13.2)], [.30, .28, .26, .22], 10), WHITE, smooth=True); m.add(box(1.4, 1.4, 1.0, (-3.6, .3, 13.2)), DARK); [m.add(sphere(.45, 12, 8, p), STEEL, smooth=True) for p in ((7.5, .6, 7.0), (3.0, 1.0, 12.5))]
    for x, y in ((-20, 0), (20, 0), (-6, 0)): m.add(cyl((x, y, 1.6), (x, y, 4.6), .08, n=6), STEEL); m.add(lathe([(.10, .5), (.9, .25), (1.35, .75)], 20), WHITE, T(x, y, 4.4), smooth=True)
    [m.add(sphere(.42, 10, 8, p), REDL if i % 2 else STROBE, smooth=True) for i, p in enumerate(((-47.4, 0, 0), (47.4, 0, 0), (0, -28.2, z), (0, 0, 5.4)))]; return m


def build(C):
    o = station().obj('Space Station', materials(), C); T_ = camera.T_(); t = T_['t']; k = np.where((t >= T0 - .1) & (t <= T1 + .1))[0]; x = (t[k] - T0) / (T1 - T0); P, Q = [], []
    from mathutils import Euler, Matrix
    for i, u in zip(k, np.clip(x, 0, 1.05)):      # its way across the picture: from the lower left, close below the middle, out to the right
        M = np.array(camera.matrix(T_, i), float); d = 285.0 - 180.0 * u ** .8; f = 18.0 / T_['lens'][i]; px = -1.35 + 2.75 * u; py = -.62 + .52 * u; p = M @ np.array([px * f * d, py * f * d * .5625, -d, 0]) * BIG; P.append(M[:3, 3] + p[:3]); r = Matrix(M[:3, :3].tolist()) @ Euler((math.radians(64 - 10 * u), math.radians(-14 + 9 * u), math.radians(18 + 16 * u))).to_matrix(); Q.append(np.array(r.to_quaternion()))
    Q = np.array(Q); [Q.__setitem__(i, -Q[i]) for i in range(1, len(Q)) if Q[i] @ Q[i - 1] < 0]; fr = (k + 1).astype(np.float32); o.rotation_mode = 'QUATERNION'; o.scale = (BIG,) * 3; camera.key(o, 'location', np.array(P), fr); camera.key(o, 'rotation_quaternion', Q, fr); o['nokeep'] = 1; o.visible_diffuse = o.visible_glossy = o.visible_shadow = False; print('station', len(o.data.polygons), 'faces')


def shown(): return {'Space Station': lambda t: T0 <= t < T1}
