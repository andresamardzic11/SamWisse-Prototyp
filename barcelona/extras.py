"""Small things that make the city breathe: boats, a ferry, planes, metro signs at the entrances."""
import math
import numpy as np, bpy
from kit import *
import camera, flightplan as fp, mats as MT
from facades import text_mesh

pi = math.pi


def sign(C, p, yaw, name):
    """the red TMB-style diamond with an M on a post, plus the station name"""
    m = MB(); M = [mat('Sign Steel', color=(.45, .46, .47), rough=.3, metal=.9), emat('Metro Red', (1.0, .035, .03), 4.5), emat('Metro White Glow', (1, 1, 1), 7.0, False), mat('Sign Black', color=(.012, .012, .013), rough=.3)]; m.add(cyl((0, 0, 0), (0, 0, 4.1), .06, n=12), 0, smooth=True); r = .62
    for s in (1, -1): d = np.array([(s * .07, 0, r), (s * .07, -s * r, 0), (s * .07, 0, -r), (s * .07, s * r, 0)]) + (0, 0, 4.55); m.add((d, np.array([[0, 1, 2, 3]])), 1); v, f = text_mesh('M', .74, 0); [m.add((np.c_[np.full(len(v), s * .078), v[:, 0] * s, v[:, 2] + 4.55], [q] if np.ndim(q) == 1 else q), 2) for q in f]
    d = lambda x: [(x, 0, 4.55 + r), (x, -r, 4.55), (x, 0, 4.55 - r), (x, r, 4.55)]; m.add(loft([d(.069), d(-.069)], cap=False) if False else (np.array(d(.069) + d(-.069)), np.array([[0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])), 3); m.add(box(.08, 2.3, .40, (0, 0, 3.45)), 3)
    for s in (1, -1): v, f = text_mesh(name, .24, 0); [m.add((np.c_[np.full(len(v), s * .045), v[:, 0] * s, v[:, 2] + 3.45], [q] if np.ndim(q) == 1 else q), 2) for q in f]
    o = m.obj('Metro Sign ' + name, M, C); o.location = p; o.rotation_euler = (0, 0, yaw); return o


def boats(C):
    rng = np.random.default_rng(6); lib = lib_coll('LIB boats'); hull = mat('Boat White', color=(.6, .6, .58), rough=.35); wd = mat('Boat Dark', color=(.05, .06, .09), rough=.4); lt = emat('Boat Light', (1.0, .74, .44), 4.5, False); rd, gn = emat('Port Red', (1, .03, .02), 60, False), emat('Starboard Green', (.03, 1, .3), 60, False); M = [hull, wd, lt, rd, gn, emat('Mast Light', (1.0, .93, .82), 90, False), emat('Deck Light', (1.0, .82, .58), 14, False)]
    a = MB(); sec = lambda x, w, z: [(x, -w, z), (x, -w * .8, -.6), (x, w * .8, -.6), (x, w, z)]; a.add(loft([sec(-6, 1.7, 1.1), sec(-2, 2.0, 1.1), sec(3, 1.6, 1.25), sec(6.4, .1, 1.6)]), 0, smooth=True); a.add(box(4.2, 2.2, 1.0, (-1.2, 0, 1.6)), 0); [a.add(box(.62, 2.24, .30, (x, 0, 1.75)), 2) for x in (-2.9, -2.0, -1.1, -.2)]; a.add(cyl((-3.0, 0, 15), (.6, 0, 15), .012, n=3), 1); a.add(loft([[(-4.9, -.16, 2.7), (-4.9, .16, 2.7), (-4.9, .12, 3.0), (-4.9, -.12, 3.0)], [(.5, -.16, 2.7), (.5, .16, 2.7), (.5, .10, 3.15), (.5, -.10, 3.15)]]), 1); a.add(sphere(.07, 6, 4, (-3.6, 0, 2.45)), 6); a.add(cyl((.6, 0, 1), (.6, 0, 15), .09, .05, 8), 0); a.add(cyl((.6, 0, 2.6), (-5, 0, 2.6), .07, n=6), 0); a.add(sphere(.11, 8, 6, (.6, 0, 15.1)), 5); a.add(sphere(.1, 6, 4, (5.6, .5, 1.8)), 3); a.add(sphere(.1, 6, 4, (5.6, -.5, 1.8)), 4); lib_obj(lib, 'b0sail', a, M)
    b = MB(); b.add(loft([sec(-9, 2.4, 1.6), sec(0, 2.7, 1.7), sec(6, 2.0, 2.0), sec(10, .1, 2.6)]), 0, smooth=True); b.add(loft([[(-6, -1.9, 1.7), (-6, 1.9, 1.7), (-6, 1.7, 3.4), (-6, -1.7, 3.4)], [(3, -1.7, 1.7), (3, 1.7, 1.7), (1.5, 1.5, 3.4), (1.5, -1.5, 3.4)]]), 0); [b.add(box(.95, 3.86, .62, (x, 0, 2.72)), 2) for x in np.arange(-5.4, 1.6, 1.25)]; b.add(box(4.2, 2.6, .08, (-2.6, 0, 4.7)), 0); [b.add(cyl((x, y, 3.4), (x, y, 4.7), .035, n=5), 1) for x in (-4.5, -.7) for y in (-1.2, 1.2)]; b.add(box(3.4, .06, .05, (-2.6, 0, 4.62)), 6); b.add(cyl((-1, 0, 4.7), (-1, 0, 6.6), .03, n=5), 1); b.add(sphere(.10, 8, 6, (-1, 0, 6.7)), 5); b.add(box(.05, 1.9, .30, (-8.7, 0, 1.9)), 6); lib_obj(lib, 'b1motor', b, M)
    pos, yaw, idx = [], [], []
    for u in np.arange(-2700, -1720, 34):
        for v in np.arange(-1500, 1500, 90):
            if rng.random() < .16 and abs(v + 20) > 28: pos.append((*fp.uv(u + rng.uniform(-15, 15), v + rng.uniform(-40, 40)), -1.3)); yaw.append(rng.uniform(0, 6.3)); idx.append(int(rng.random() < .35))
    scatter('Boats', lib, pos, idx, yaw, 1.0, C); f = MB()   # a lit cruise ship on the horizon
    f.add(loft([[(x, -w, 12), (x, -w * .7, -1), (x, w * .7, -1), (x, w, 12)] for x, w in ((-140, 14), (60, 16), (110, 10), (150, .5))]), 0, smooth=True)
    for k in range(7): f.add(box(215 - k * 9, 28 - k * .8, 3.0, (-25 - k * 2, 0, 13.6 + 3.2 * k)), 0); [f.add(box(208 - k * 9, .2, 1.3, (-25 - k * 2, s * (14.1 - .4 * k), 13.8 + 3.2 * k)), 2) for s in (1, -1)]
    f.add(box(16, 9, 11, (-85, 0, 40)), 1); o = f.obj('Cruise Ship', M, C); o.location = (*fp.uv(-5200, -2600), -1.3); o.rotation_euler = (0, 0, camera.A_ANG + 1.35); print('boats', len(pos))


def airliner():
    """a two-engine airliner, 38 m long, nose towards +x, wheels out"""
    zz = lambda y: -.9 + (y - 1.4) * .0895      # height of the wing
    m = MB(); ring = lambda x, r, z=0.0, n=16: [(x, r * math.cos(a), z + r * math.sin(a)) for a in np.arange(n) * 2 * pi / n]; m.add(loft([ring(19.0, .10, -.5), ring(18.4, .72, -.40), ring(17.2, 1.32, -.20), ring(15.4, 1.80, -.05), ring(12.5, 1.98), ring(-7.0, 1.98), ring(-12.0, 1.62, .28), ring(-16.0, .95, .75), ring(-18.8, .30, 1.10)]), 0, smooth=True)
    def slab(p, q, t, mt): m.add(loft([[(x0, y, z + t0), (x1, y, z), (x0 - (x0 - x1) * .3, y, z - t0)] for (x0, x1, y, z), t0 in zip((p, q), t)]), mt)      # wing: leading edge, trailing edge, distance from the middle, height
    for s in (-1, 1):
        slab((4.6, -3.2, s * 1.4, -.9), (-3.2, -5.2, s * 17.6, .55), (.42, .10), 0); slab((-5.0, -5.6, s * 17.6, .55), (-5.3, -5.9, s * 18.0, 2.4), (.06, .03), 0); slab((-14.6, -17.8, s * .4, 1.3), (-17.4, -19.0, s * 6.6, 1.9), (.16, .05), 0); m.add(loft([ring(4.6, 1.02), ring(4.2, 1.16), ring(2.4, 1.14), ring(.6, .70)]), 0, T(0, s * 5.8, -1.85), smooth=True); m.add(cyl((4.62, s * 5.8, -1.85), (4.50, s * 5.8, -1.85), .92, n=16), 1); m.add(box(2.6, .22, .9, (2.0, s * 5.8, -.95)), 0)
        m.add(cyl((4.30, s * 5.8, -1.85), (4.62, s * 5.8, -1.85), .30, .02, 14), 0); [m.add(box(.05, .16, .66, (0, 0, .58)), 1, T(4.34, s * 5.8, -1.85) @ R('x', a) @ R('z', .5)) for a in np.arange(18) * pi / 9]; m.add(loft([ring(.6, .52), ring(-.7, .34), ring(-1.3, .06)]), 1, T(0, s * 5.8, -1.85), smooth=True)      # fan and nozzle
        for y in (3.4, 7.8, 10.6, 13.6): x0 = -3.0 - (y - 1.4) * .123; m.add(loft([[(x0 + 1.9, s * y - .05, zz(y) - .10), (x0 + 1.9, s * y + .05, zz(y) - .10), (x0 + 1.9, s * y, zz(y) - .16)], [(x0 + .3, s * y - .17, zz(y) - .12), (x0 + .3, s * y + .17, zz(y) - .12), (x0 + .3, s * y, zz(y) - .52)], [(x0 - 1.5, s * y - .03, zz(y) - .10), (x0 - 1.5, s * y + .03, zz(y) - .10), (x0 - 1.5, s * y, zz(y) - .16)]]), 0)      # fairings below the flaps
        m.add(cyl((-1.6, s * 2.9, -1.2), (-1.5, s * 2.9, -3.75), .13, n=10), 1); m.add(cyl((-1.5, s * 2.9, -2.6), (-2.6, s * 1.6, -1.5), .07, n=8), 1); m.add(box(1.5, .04, 1.3, (-1.6, s * 3.35, -2.0)), 0); [m.add(cyl((-1.5, s * 2.9 + w - .17, -3.85), (-1.5, s * 2.9 + w + .17, -3.85), .58, n=22), 1) for w in (-.42, .42)]      # wheels
        m.many(box(.26, .05, .36), np.array([T(x, s * 1.955, .42) for x in np.arange(-10.5, 14.0, .55) if abs(x - 1.2) > .4]), 2); m.add(sphere(.16, 8, 6, (-4.4, s * 18.0, .62)), 4 if s > 0 else 3); m.add(sphere(.20, 8, 6, (3.6, s * 2.6, -1.0)), 5)
    m.add(cyl((14.2, 0, -1.7), (14.3, 0, -3.9), .10, n=10), 1); [m.add(cyl((14.3, w - .12, -4.05), (14.3, w + .12, -4.05), .40, n=20), 1) for w in (-.28, .28)]; [m.add(sphere(.13, 8, 6, (14.42, w, -2.7)), 5) for w in (-.2, .2)]; [m.add(box(.9, .05, .95, (14.0, w, -2.35)), 0) for w in (-.55, .55)]; m.add(loft([ring(5.4, 1.2, -.95), ring(4.2, 1.7, -.75), ring(-4.6, 1.7, -.75), ring(-6.4, 1.1, -.70)]), 0, smooth=True); [m.add(box(.95, .03, 1.95, (x, w * 1.965, -.02)), 6) for x in (15.1, -10.9) for w in (-1, 1)]; [m.add(box(24.0, .02, .14, (1.0, w * 1.93, -.42)), 6) for w in (-1, 1)]
    m.add(loft([[(-12.6, -.16, 1.6), (-12.6, .16, 1.6), (-17.6, .16, 1.6), (-17.6, -.16, 1.6)], [(-17.0, -.06, 8.0), (-17.0, .06, 8.0), (-19.4, .06, 8.0), (-19.4, -.06, 8.0)]]), 6); m.add(box(.05, 1.9, .5, (17.15, 0, .55)), 1); return m


def planes(C):
    """far lights in the sky, and one airliner that follows the Gran Via, the camera overtakes it on its way back into space"""
    M = [emat('Strobe White', (1, 1, 1), 2600, False), emat('Beacon Red', (1, .05, .03), 1500, False), mat('Plane Body', color=(.3, .3, .32))]; n = camera.FRAMES; fr = np.arange(1, n + 1, dtype=np.float32); t = (fr - 1) / 24
    for i, (p0, d, sp) in enumerate((((-3800, 5200, 1500), (1.0, -.62, -.05), 92), ((5200, 1900, 2300), (-1, .10, .02), 120), ((2600, -5200, 900), (-.92, -.30, -.035), 80))):
        m = MB(); m.add(cyl((-18, 0, 0), (18, 0, 0), 2, n=10), 2); m.add(box(5, 34, .5, (0, 0, 0)), 2); m.add(sphere(.9, 8, 6, (17, 0, -1.8)), 0); m.add(sphere(.6, 8, 6, (0, 17, 0)), 1); m.add(sphere(.6, 8, 6, (0, -17, 0)), 0); o = m.obj(f'Plane {i}', M, C); d = np.array(d) / np.linalg.norm(d); camera.key(o, 'location', np.array(p0) + np.outer(t * sp, d), fr); o.rotation_euler = (0, 0, math.atan2(d[1], d[0]))
    A = [mat('Airliner White', lambda nt: nt.addsh(nt.bsdf((.62, .64, .67), .28, coat=.6), nt.emission((.55, .62, .75), .035))), mat('Airliner Dark', color=(.015, .016, .02), rough=.2), emat('Cabin Window', (1.0, .82, .55), 9.0, False), emat('Wing Green', (.03, 1.0, .25), 900.0, False), emat('Wing Red', (1.0, .03, .02), 900.0, False), emat('Landing Light', (1.0, .97, .90), 2200.0, False), mat('Airliner Fin', color=(.02, .16, .42), rough=.3, coat=.6)]
    w = (t > 88) & (t < 108); p, yaw, climb = camera.airliner(t); o = airliner().obj('Airliner', A, C); camera.key(o, 'location', p[w], fr[w]); o.rotation_euler = (0, -climb - math.radians(3), yaw); o['nokeep'] = 1
    for nm, q, e, c in (('Tail', (-15.5, 0, 9.0), 900, (.9, .95, 1.0)), ('Belly', (2, 0, -6.0), 1500, (1.0, .75, .45)), ('Top', (3, 0, 7.5), 1300, (.75, .85, 1.0))): l = light(f'Airliner {nm}', 'POINT', q, e, c, .5, C); l.parent = o
    # a second one on its way to land: the falling camera shoots past it, close on the left above
    c = camera.T_(); i = int(AIR_2 * camera.FPS); y2 = c['yaw'][i]; v = np.array([math.cos(y2), math.sin(y2), 0]); q0 = c['pos'][i] + np.array([-math.sin(y2), math.cos(y2), 0]) * 27.0 + (0, 0, 9.0); w2 = (t > 7.8) & (t < 12.2); o2 = bpy.data.objects.new('Airliner 2', o.data); C.objects.link(o2); camera.key(o2, 'location', (q0 + np.outer((t - AIR_2) * 74.0, v - (0, 0, .05)))[w2], fr[w2]); o2.rotation_euler = (0, .0, y2); o2['nokeep'] = 1; l = light('Airliner 2 Belly', 'POINT', (2, 0, -7.0), 1500, (1.0, .72, .42), .5, C); l.parent = o2
    s = MB(); s.add(sphere(.24, 8, 6, (0, 0, 2.15)), 0); s.add(sphere(.22, 8, 6, (-4.4, 18.05, .9)), 1); s.add(sphere(.22, 8, 6, (-4.4, -18.05, .9)), 1); q = s.obj('Airliner Strobes', [emat('Airliner Beacon', (1.0, .04, .03), 5000, False), emat('Airliner Strobe', (.95, .98, 1.0), 9000, False)], C); q.parent = o; ph = (t * 1.25) % 1; on = (ph < .10) | ((ph > .18) & (ph < .26)); camera.key(q, 'scale', np.repeat(np.where(on, 1.0, .02)[w][:, None], 3, 1), fr[w])


AIR_2 = 10.45      # the falling camera passes the plane that is about to land
AIR_T = float(np.arange(9600, 10400)[np.argmin(np.linalg.norm(camera.airliner(np.arange(9600, 10400) / 100)[0] - np.stack([np.interp(np.arange(9600, 10400) / 100, camera.T_()['t'], camera.T_()['pos'][:, i]) for i in range(3)], 1), axis=1))]) / 100      # the moment the camera is closest to the airliner


def build(C, ctx):
    a = camera.from_A([-.6, 2.15, 0]); b = camera.from_B([102.9, 2.5, 0]); sign(C, (a[0], a[1], .14), camera.A_ANG, 'Tetuan'); sign(C, (b[0], b[1], .14), camera.B_ANG, 'Sagrada Família'); boats(C); planes(C)
