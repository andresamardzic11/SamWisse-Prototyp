"""Small things that make the city breathe: boats, a ferry, planes, metro signs at the entrances, credits."""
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


def planes(C):
    M = [emat('Strobe White', (1, 1, 1), 2600, False), emat('Beacon Red', (1, .05, .03), 1500, False), mat('Plane Body', color=(.3, .3, .32))]; n = camera.FRAMES; fr = np.arange(1, n + 1, dtype=np.float32); t = (fr - 1) / 24
    for i, (p0, d, sp) in enumerate((((-3800, 5200, 1500), (1.0, -.62, -.05), 92), ((5200, 1900, 2300), (-1, .10, .02), 120), ((2600, -5200, 900), (-.92, -.30, -.035), 80))):
        m = MB(); m.add(cyl((-18, 0, 0), (18, 0, 0), 2, n=10), 2); m.add(box(5, 34, .5, (0, 0, 0)), 2); m.add(sphere(.9, 8, 6, (17, 0, -1.8)), 0); m.add(sphere(.6, 8, 6, (0, 17, 0)), 1); m.add(sphere(.6, 8, 6, (0, -17, 0)), 0); o = m.obj(f'Plane {i}', M, C); d = np.array(d) / np.linalg.norm(d); camera.key(o, 'location', np.array(p0) + np.outer(t * sp, d), fr); o.rotation_euler = (0, 0, math.atan2(d[1], d[0]))


def build(C, ctx):
    a = camera.from_A([-.6, 2.15, 0]); b = camera.from_B([102.9, 2.5, 0]); sign(C, (a[0], a[1], .14), camera.A_ANG, 'Tetuan'); sign(C, (b[0], b[1], .14), camera.B_ANG, 'Sagrada Família'); boats(C); planes(C)
