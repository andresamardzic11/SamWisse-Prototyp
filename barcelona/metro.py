"""Metro L2: entrance stairs, ticket hall, platform, a walk-through train of the 9000 series, tunnel and the escalator up to the Sagrada Familia.

The train never moves during the ride: stations and tunnel slide past it (empty STRIP), and in the dark tunnel the whole set (empty METRO_ROOT)
jumps together with the camera from Placa de Tetuan to the Sagrada Familia. Local axes: x travel direction, y left, z up (camera.py)."""
import math
import numpy as np, bpy
from kit import *
from facades import text_mesh
import alive, camera, movers, people as P

pi = math.pi; ZM, ZP, ZT = -4.6, -9.2, -10.3; D = 112.0; YE = -3.15; CARS = [3.65 + 17 * k for k in range(-1, 6)]; DOORS = [2.6, 6.55, 10.45, 14.4]; YC, HW, HT = -4.62, 1.36, 2.24
TILE, FLOOR, WHITE, DARK, STEEL, LILA, BLUE, LITE, YELL, STEP, AD, RUB, RED, GLAS, SEAT, SIGN, CONC, TUNL, BEAD, LEDT, BLACK, COOL = range(22)
T_IN, T_OPEN1, T_CLOSE, T_GO, T_STOP, T_OPEN2 = (camera.at(t) for t in (60.7, 60.75, 63.95, 64.35, 69.0, 69.05))      # arrival, doors, departure, arrival, doors


def poster(cell, gain):
    """invented advertising: bold colour fields, one per panel, no real brands"""
    def f(nt):
        p = nt.node('ShaderNodeTexCoord').outputs['Object']; c = cell(nt); h = nt.white(c); h2 = nt.white(nt.vmath('ADD', c, (7.3, 1.1, 3.7)))
        def hsv(a, s_, v): n = nt.node('ShaderNodeCombineColor', mode='HSV'); nt.put(n.inputs[0], nt.fract(a)); nt.put(n.inputs[1], s_); nt.put(n.inputs[2], v); return n.outputs[0]
        q = nt.sep(p); n = nt.noise(nt.vmath('ADD', p, nt.xyz(nt.mul(h, 40), nt.mul(h2, 40), 0)), .9, 1); a = hsv(h, .82, .75); b = hsv(nt.add(h, .42), .75, .35); d = hsv(nt.add(h, .12), .35, 1.0); r = nt.mix(nt.maprange(n, .44, .46), a, b); r = nt.mix(nt.maprange(n, .58, .60), r, d); st = nt.gt(nt.math('SINE', nt.mul(q[2], nt.add(9.0, nt.mul(h2, 26)))), .80); r = nt.mix(nt.mul(st, nt.gt(n, .5)), r, (1, 1, .95)); return nt.emission(r, gain)
    return f


def mats():
    pos = lambda nt: nt.node('ShaderNodeTexCoord').outputs['Object']
    def tile(nt): p = pos(nt); s = nt.sep(p); b = nt.node('ShaderNodeTexBrick'); nt.put(b.inputs['Vector'], nt.xyz(nt.add(s[0], s[1]), s[2], 0)); [nt.put(b.inputs[k], x) for k, x in dict(Scale=1.0, Color1=(.60, .60, .57), Color2=(.70, .70, .68), Mortar=(.24, .24, .23)).items()]; b.inputs['Brick Width'].default_value = .40; b.inputs['Row Height'].default_value = .20; b.inputs['Mortar Size'].default_value = .004; b.offset = 0; return nt.bsdf(b.outputs[0], .16, spec=.5, normal=nt.bump(nt.mul(b.outputs['Fac'], -1.0), .4, .003))
    def floor(nt): p = pos(nt); c = nt.voronoi(p, 95, out='Color'); r = nt.sep(c)[0]; return nt.bsdf(nt.mix(nt.gt(r, .74), nt.mix(r, (.19, .19, .195), (.25, .25, .25)), (.35, .345, .33)), nt.mixf(nt.noise(p, .8, 3), .12, .30), spec=.5)
    ad = poster(lambda nt: nt.vmath('FLOOR', nt.vmath('MULTIPLY', pos(nt), (.27, .4, 0))), 1.5)
    def glass(nt): f = nt.math('POWER', nt.node('ShaderNodeLayerWeight').outputs['Facing'], 3.0); t = nt.node('ShaderNodeBsdfTransparent'); t.inputs[0].default_value = (.86, .90, .90, 1); return nt.mixsh(nt.add(.06, nt.mul(f, .7)), t.outputs[0], nt.bsdf((.01, .01, .01), .03, spec=.9))
    def conc(nt): p = pos(nt); return nt.bsdf(nt.mix(nt.noise(p, .7, 5, .65), (.07, .068, .065), (.17, .165, .155)), .85, normal=nt.bump(nt.noise(p, 12, 4), .4, .02))
    return [mat('Metro Tile', tile), mat('Metro Floor', floor), mat('Metro White', color=(.66, .66, .65), rough=.35), mat('Metro Dark', color=(.05, .05, .055), rough=.4), mat('Metro Steel', color=(.55, .56, .57), rough=.28, metal=.9), mat('L2 Lilac', color=(.30, .035, .33), rough=.3), mat('L5 Blue', color=(.01, .08, .36), rough=.3), emat('Metro Light', (1.0, .97, .90), 9.0), mat('Tactile Yellow', color=(.70, .48, .02), rough=.6), mat('Stair Step', lambda nt: nt.bsdf(nt.mix(nt.noise(pos(nt), 18, 3), (.20, .20, .20), (.32, .31, .30)), .5)), mat('Metro Ad', ad), mat('Rubber', color=(.02, .02, .02), rough=.7), mat('TMB Red', color=(.55, .02, .02), rough=.28, coat=.6), mat('Metro Glass', glass), mat('Metro Seat', color=(.20, .10, .28), rough=.45), emat('Sign Text', (1.0, 1.0, 1.0), 3.0, False), mat('Concrete', conc), mat('Tunnel Wall', conc), emat('Tunnel Lamp', (1.0, .80, .50), 60.0), emat('LED Amber', (1.0, .46, .05), 6.0, False), mat('Metro Black', color=(.012, .012, .013), rough=.25), emat('Exit Green', (.05, .9, .35), 4.0, False)]


def q4(m, a, b, c, d, mt): m.add((np.array([a, b, c, d], float), np.array([[0, 1, 2, 3]])), mt)
def slab(m, x0, x1, y0, y1, z0, z1, mt): m.add(box(x1 - x0, y1 - y0, z1 - z0, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)), mt)


def text(m, s, size, p, face, mt=SIGN, d=0.0):
    """flat text at p; face: '-y', '+y', '-x', '+x' = direction the text looks at"""
    v, f = text_mesh(s, size, d); v = v * (-1, 1, 1) if v[:, 0].max() < -v[:, 0].min() * .2 else v; M = {'-y': np.eye(4), '+y': R('z', pi), '-x': R('z', -pi / 2), '+x': R('z', pi / 2)}[face]; [m.add((v, [g] if np.ndim(g) == 1 else g), mt, T(*p) @ M) for g in f]


def stairs(m, x0, x1, z0, z1, y0, y1, n):
    """solid flight from (x0, z0) to (x1, z1)"""
    dx, dz = (x1 - x0) / n, (z1 - z0) / n
    for k in range(n): xa = x0 + dx * k; zt = z0 + dz * (k + (1 if dz < 0 else 1)); slab(m, xa, xa + dx + .02, y0, y1, zt - .34, zt, STEP); slab(m, xa + (0 if dz > 0 else dx - .05), xa + (.05 if dz > 0 else dx), y0 + .02, y1 - .02, zt, zt + .003, YELL)


def rail(m, pts, z=.92, r=.024):
    p = np.array(pts, float); m.add(tube(p + (0, 0, z), r, 8), STEEL, smooth=True); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; [m.add(cyl(tuple(q), tuple(q + (0, 0, z)), .016, n=6), STEEL) for q in (np.array([np.interp(s, L, p[:, k]) for k in range(3)]) for s in np.arange(.1, L[-1], 1.4))]


def hall(m, x0, x1, name, holes, col=LILA, seed=0):
    """platform hall between x0 and x1; holes: x ranges of the ceiling left open for stairs"""
    zc = -5.5; slab(m, x0, x1, YE, 3.6, ZP - .3, ZP, FLOOR); slab(m, x0, x1, -17.6, -11.05, ZP - .3, ZP, FLOOR); slab(m, x0, x1, YE + .10, YE + .22, ZP, ZP + .004, WHITE); slab(m, x0, x1, YE + .45, YE + .85, ZP, ZP + .006, YELL); slab(m, x0, x1, -11.27, -11.15, ZP, ZP + .004, WHITE); slab(m, x0, x1, -11.05, YE, ZT - .3, ZT, CONC); slab(m, x0, x1, YE - .02, YE, ZT, ZP - .02, CONC); slab(m, x0, x1, -11.05, -11.03, ZT, ZP - .02, CONC)
    for y in (3.6, -17.6): s = 1 if y > 0 else -1; slab(m, x0, x1, min(y, y + s * .2), max(y, y + s * .2), ZP, zc, TILE); slab(m, x0, x1, y - (.03 if s > 0 else 0), y + (.03 if s < 0 else 0), ZP + 2.35, ZP + 2.80, BLACK); slab(m, x0, x1, y - (.035 if s > 0 else 0), y + (.035 if s < 0 else 0), ZP + 2.26, ZP + 2.35, col)
    for a, b in zip([x0] + [h[1] for h in holes], [h[0] for h in holes] + [x1]): slab(m, a, b, -1.9, 3.6, zc, zc + .2, WHITE); [slab(m, a, b, y, y + .05, zc - .05, zc, DARK) for y in np.arange(-1.6, 3.5, .62)]
    for h in holes: slab(m, *h, 2.35, 3.6, zc, zc + .2, WHITE)
    slab(m, x0, x1, -17.6, -1.9, zc, zc + .2, WHITE); [slab(m, x0, x1, y, y + .05, zc - .05, zc, DARK) for y in np.arange(-17.2, -2, .62)]
    for y in (-2.35, -11.9): [slab(m, x, x + 3.7, y - .09, y + .09, zc - .16, zc - .06, STEEL) or slab(m, x + .04, x + 3.66, y - .06, y + .06, zc - .175, zc - .16, LITE) for x in np.arange(x0 + .3, x1 - 3, 4.2)]
    [slab(m, x, x + 3.0, 1.15, 1.27, zc - .10, zc - .06, LITE) for x in np.arange(x0 + .6, x1 - 3, 4.2) if not any(h[0] - 3 < x < h[1] for h in holes)]
    for x in np.arange(x0 + 7, x1 - 4, 15.0): text(m, name, .36, (x, 3.565, ZP + 2.575), '-y'); text(m, name, .36, (x + 4, -17.565, ZP + 2.575), '+y')
    for x in np.arange(x0 + 3.2, x1 - 3, 7.5):
        for y, s in ((3.57, -1), (-17.57, 1)): slab(m, x - 1.55, x + 1.55, min(y, y + s * .06), max(y, y + s * .06), ZP + .62, ZP + 2.12, STEEL); slab(m, x - 1.47, x + 1.47, min(y + s * .06, y + s * .07), max(y + s * .06, y + s * .07), ZP + .70, ZP + 2.04, AD)
    for x in np.arange(x0 + 5, x1 - 5, 11.0): slab(m, x - .9, x + .9, 2.75, 3.15, ZP + .42, ZP + .47, STEEL); [slab(m, x + k - .03, x + k + .03, 2.8, 3.1, ZP, ZP + .42, STEEL) for k in (-.7, .7)]; m.add(cyl((x + 2.2, 3.2, ZP), (x + 2.2, 3.2, ZP + .85), .19, n=14), STEEL)
    for x in np.arange(x0 + 10, x1 - 8, 22.0):   # hanging direction signs
        if any(h[0] - 1 < x < h[1] + 1 for h in holes): continue
        slab(m, x - .07, x + .07, -1.6, 1.4, ZP + 2.72, ZP + 3.10, BLACK); [m.add(cyl((x, y, ZP + 3.1), (x, y, zc), .02, n=6), STEEL) for y in (-1.2, 1.0)]; slab(m, x - .078, x + .078, -1.5, -1.16, ZP + 2.76, ZP + 3.06, col); text(m, 'L2', .20, (x - .085, -1.33, ZP + 2.91), '-x'); text(m, 'Badalona Pompeu Fabra', .15, (x - .085, .25, ZP + 2.91), '-x', LEDT)
    for x in np.arange(x0 + 2.6, x1 - 2, 9.5): m.add(cyl((x, 2.30, ZP), (x, 2.30, zc), .19, n=18), STEEL, smooth=True) if not any(h[0] - .5 < x < h[1] + .5 for h in holes) else None
    for y in (-4.02, -5.22, -8.60, -9.80): slab(m, x0, x1, y - .035, y + .035, ZT, ZT + .16, STEEL)
    [slab(m, x, x + .25, -11.0, YE - .05, ZT, ZT + .05, CONC) for x in np.arange(x0, x1, 1.5)]


def closing(m, x, zc=-5.5):   # wall with the two tunnel mouths
    for a, b in ((YE - .2, 3.8), (-17.8, -11.0)): slab(m, x - .1, x + .1, a, b, ZT, zc + .2, TILE)
    slab(m, x - .1, x + .1, -11.0, YE - .2, ZP + 2.9, zc + .2, CONC)


def station_a():
    m = MB(); x1 = 86.0; hall(m, 22.0, x1, 'Tetuan', [(24.0, 32.6)]); closing(m, x1); closing(m, 21.9)
    # stairs from the street
    stairs(m, 0, 9.4, .14, ZM, -1.7, 1.7, 29); slab(m, 9.4, 25.0, -5.2, 5.2, ZM - .3, ZM, FLOOR)
    for y, s in ((1.7, 1), (-1.7, -1)): slab(m, -.2, 12.0, min(y, y + s * .15), max(y, y + s * .15), ZM, .14, TILE); slab(m, -.2, 12.15, min(y, y + s * .15), max(y, y + s * .15), .14, 1.12, CONC); slab(m, -.25, 12.2, min(y - s * .02, y + s * .17), max(y - s * .02, y + s * .17), 1.12, 1.17, STEEL); rail(m, [(0, y - s * .10, .14), (9.4, y - s * .10, ZM), (10.4, y - s * .10, ZM)]); slab(m, .2, 11.4, y - (.02 if s > 0 else 0), y + (.02 if s < 0 else 0), -.62, -.50, LITE)
    slab(m, 12.0, 12.15, -1.85, 1.85, ZM + 3.0, 1.12, CONC); slab(m, 11.95, 12.2, -1.87, 1.87, 1.12, 1.17, STEEL); slab(m, 11.96, 12.0, -1.7, 1.7, ZM + 3.0, .14, TILE); slab(m, 11.93, 11.97, -1.25, 1.25, ZM + 3.12, ZM + 3.62, BLACK); slab(m, 11.92, 11.97, -1.2, -.80, ZM + 3.17, ZM + 3.57, LILA); text(m, 'L2', .26, (11.91, -1.0, ZM + 3.37), '-x'); text(m, 'Tetuan', .30, (11.91, .15, ZM + 3.37), '-x')
    # ticket hall
    zc = ZM + 2.95; slab(m, 9.4, 12.0, 1.7, 5.2, zc, zc + .2, WHITE); slab(m, 9.4, 12.0, -5.2, -1.7, zc, zc + .2, WHITE); slab(m, 12.0, 34.0, -5.2, 5.2, zc, zc + .2, WHITE); [slab(m, 9.4, 34.0, y, y + .2, ZM, zc, TILE) for y in (5.2, -5.4)]; slab(m, 9.3, 9.45, 1.7, 5.2, ZM, zc, TILE); slab(m, 9.3, 9.45, -5.2, -1.7, ZM, zc, TILE); slab(m, 33.9, 34.1, -5.2, 5.2, -5.5, zc, TILE)
    [slab(m, x, x + 1.2, y - .3, y + .3, zc - .03, zc - .005, LITE) for x in np.arange(12.6, 33, 2.4) for y in (-2.6, 2.6)]; slab(m, 9.4, 25.0, 5.15, 5.19, ZM + 2.2, ZM + 2.3, LILA); slab(m, 9.4, 25.0, -5.19, -5.15, ZM + 2.2, ZM + 2.3, LILA)
    for y in np.arange(-4.6, 5.0, .92): slab(m, 14.3, 15.9, y - .10, y + .10, ZM, ZM + 1.0, STEEL); slab(m, 14.25, 14.30, y - .06, y + .06, ZM + .80, ZM + .92, COOL); slab(m, 14.6, 15.6, y - .11, y + .11, ZM + 1.0, ZM + 1.03, BLACK)
    for x in (11.0, 12.3, 18.5, 19.8): slab(m, x - .5, x + .5, 4.5, 5.2, ZM, ZM + 1.95, RED if x < 15 else DARK); slab(m, x - .32, x + .32, 4.47, 4.5, ZM + 1.05, ZM + 1.6, AD)
    for x in (17.4, 20.4, 23.0): slab(m, x - .85, x + .85, -5.2, -5.12, ZM + .6, ZM + 1.95, STEEL); slab(m, x - .78, x + .78, -5.12, -5.11, ZM + .67, ZM + 1.88, AD)
    slab(m, 22.4, 22.55, -1.7, 1.7, ZM + 2.35, ZM + 2.80, BLACK); text(m, 'L2  Badalona Pompeu Fabra', .19, (22.39, .1, ZM + 2.57), '-x'); slab(m, 22.38, 22.4, -1.62, -1.25, ZM + 2.40, ZM + 2.75, LILA)
    # stairs to the platform (a fixed flight and an escalator)
    stairs(m, 25.0, 33.2, ZM, ZP, -.55, 1.7, 29); esc(m, 25.0, 33.2, ZM, ZP, -1.7, -.6)
    for y in (1.75, -1.75): slab(m, 25.0, 32.6, y - .06, y + .06, ZP, ZM + .02, TILE) if y > 0 else None; slab(m, 25.0, 32.6, y - .04, y + .04, ZM, ZM + 1.05, GLAS)
    slab(m, 25.0, 34.0, -5.2, -1.85, ZM - .3, ZM, FLOOR); slab(m, 25.0, 34.0, 1.85, 5.2, ZM - .3, ZM, FLOOR); rail(m, [(25.0, 1.6, ZM), (33.2, 1.6, ZP)]); return m


def esc(m, x0, x1, z0, z1, y0, y1):
    """escalator: steps, balustrades, handrails"""
    n = int(abs(x1 - x0) / .40); stairs(m, x0, x1, z0, z1, y0 + .16, y1 - .16, n); s = (z1 - z0) / (x1 - x0)
    for y in (y0 + .08, y1 - .08): q4(m, (x0 - .6, y, z0 - .1), (x1 + .6, y, z1 - .1), (x1 + .6, y, z1 + .92), (x0 - .6, y, z0 + .92), STEEL); q4(m, (x0, y + .02, z0 + .25), (x1, y + .02, z1 + .25), (x1, y + .02, z1 + .85), (x0, y + .02, z0 + .85), GLAS); m.add(tube([(x0 - .9, y, z0 + .75), (x0 - .7, y, z0 + .95), (x0, y, z0 + .97), (x1, y, z1 + .97), (x1 + .7, y, z1 + .95), (x1 + .9, y, z1 + .75)], .045, 8), RUB, smooth=True)


def station_b():
    m = MB(); x0 = 34.0; hall(m, x0, 126.0, 'Sagrada Família', [(83.5, 96.0)]); closing(m, x0); closing(m, 126.0)
    # escalator hall straight up to the street
    xa, xb = 84.0, 102.0; k = (0 - ZP) / (xb - xa); esc(m, xa, xb, ZP, .14, -1.2, .35); stairs(m, xa, xb, ZP, .14, .45, 2.0, 57); z = lambda x: ZP + (x - xa) * k
    for y, s in ((-1.25, -1), (2.05, 1)):
        P_ = [(xa - .5, y, ZP), (xb + .3, y, ZP), (xb + .3, y, .14), (95.5, y, .14), (xa - .5, y, -5.3)]; m.add((np.array(P_), [np.array([[0, 1, 2, 3, 4]])]), TILE); slab(m, 95.4, xb + .3, min(y, y + s * .15), max(y, y + s * .15), .14, 1.12, CONC); slab(m, 95.35, xb + .35, min(y - s * .02, y + s * .17), max(y - s * .02, y + s * .17), 1.12, 1.17, STEEL)
        for x in np.arange(xa + 1.6, xb - 3, 2.1): zz = z(x); q4(m, (x - .5, y - s * .02, zz + 1.05), (x + .5, y - s * .02, zz + 1.05 + k), (x + .5, y - s * .02, zz + 2.25 + k), (x - .5, y - s * .02, zz + 2.25), AD)
    slab(m, 95.35, 95.5, -1.4, 2.2, .14, 1.12, CONC); zc = lambda x: min(z(x) + 3.35, .0); m.add((np.array([(xa - .6, -1.25, -5.4), (xa - .6, 2.05, -5.4), (95.5, 2.05, zc(95.5)), (95.5, -1.25, zc(95.5))]), np.array([[0, 1, 2, 3]])), WHITE)
    for x in np.arange(xa + .4, 95, 1.7): a = (x - xa + .6) / (95.5 - xa + .6); zz = -5.4 + a * (zc(95.5) + 5.4); q4(m, (x, .05, zz - .03), (x, .75, zz - .03), (x + 1.0, .75, zz + .37), (x + 1.0, .05, zz + .37), LITE)
    slab(m, 82.9, 83.05, -1.5, 2.2, ZP + 2.70, ZP + 3.12, BLACK); text(m, 'Sortida   Sagrada Família', .20, (82.88, .45, ZP + 2.91), '-x'); slab(m, 82.86, 82.9, -1.45, -1.05, ZP + 2.75, ZP + 3.07, COOL); return m


def tunnel():
    """from the end of station A to the start of station B (strip coordinates of A)"""
    m = MB(); a, b = 85.9, 34.0 + D; prof = [(YE - .1, ZT), (YE - .1, ZP + 1.6), (YE - 1.0, ZP + 2.9), (-7.1, ZP + 3.5), (-10.0, ZP + 2.9), (-11.0, ZP + 1.6), (-11.0, ZT)]
    for (y0, z0), (y1, z1) in zip(prof[:-1], prof[1:]): q4(m, (a, y0, z0), (b, y0, z0), (b, y1, z1), (a, y1, z1), TUNL)
    slab(m, a, b, -11.0, YE - .1, ZT - .2, ZT, CONC); [slab(m, a, b, y - .035, y + .035, ZT, ZT + .16, STEEL) for y in (-4.02, -5.22, -8.6, -9.8)]
    for x in np.arange(a + 2, b, 3.0): [slab(m, x, x + .22, min(y0, y1) - .02, max(y0, y1) + .02, min(z0, z1), max(z0, z1), CONC) for (y0, z0), (y1, z1) in (prof[:2], prof[5:7])]
    for x in np.arange(a + 4, b, 6.0): slab(m, x, x + .9, YE - .22, YE - .12, ZP + 1.35, ZP + 1.50, BEAD); slab(m, x + 3, x + 3.9, -10.98, -10.88, ZP + 1.35, ZP + 1.50, BEAD)
    for z in (ZP + .5, ZP + .7, ZP + .9): m.add(cyl((a, YE - .18, z), (b, YE - .18, z), .035, n=6), RUB); m.add(cyl((a, -10.92, z), (b, -10.92, z), .035, n=6), RUB)
    return m


def train():
    body = MB(); L_, R_ = MB(), MB(); f = ZP; y0, y1 = YC - HW, YC + HW; q = camera.T_()['local'][:, :2]; tw = camera.T_()['t']; q = q[(tw > camera.at(60.6)) & (tw < camera.at(73))]; i = np.arange(0, len(q) - 1, .1); way = np.c_[np.interp(i, np.arange(len(q)), q[:, 0]), np.interp(i, np.arange(len(q)), q[:, 1])]; free = lambda x, y: np.hypot(way[:, 0] - x, way[:, 1] - y).min() > .38      # no pole where the camera squeezes through the door
    for ci, cx in enumerate(CARS):
        a, b = cx, cx + 17.0; dr = [cx + d for d in DOORS]
        slab(body, a, b, y0, y1, f - .12, f, RUB); slab(body, a, b, y0 + .1, y1 - .1, f - .85, f - .12, DARK); slab(body, a + .02, b - .02, y0 + .03, y1 - .03, f, f + .004, FLOOR)
        for y, s in ((y1, 1), (y0, -1)):
            ed = [a + .15] + [v for d in dr for v in (d - .66, d + .66)] + [b - .15]
            for xa, xb in zip(ed[0::2], ed[1::2]):   # panels between the doors with a window
                slab(body, xa, xb, y - (.06 if s > 0 else 0), y + (.06 if s < 0 else 0), f, f + .86, WHITE); slab(body, xa, xb, y - (.06 if s > 0 else 0), y + (.06 if s < 0 else 0), f + 1.88, f + HT, WHITE); w = xb - xa; [slab(body, v, v + .10, y - (.06 if s > 0 else 0), y + (.06 if s < 0 else 0), f + .86, f + 1.88, WHITE) for v in (xa, xb - .10)]; slab(body, xa + .10, xb - .10, y - .012, y + .012, f + .86, f + 1.88, GLAS); slab(body, xa, xb, y + s * .001, y + s * .006, f + .28, f + .52, RED)
                if w > 1.0:   # bench along the side, passengers sit on it
                    slab(body, xa + .12, xb - .12, y - s * .50 if s > 0 else y + .02, y - .02 if s > 0 else y + .50, f + .40, f + .46, SEAT); slab(body, xa + .12, xb - .12, y - .12 if s > 0 else y + .06, y - .06 if s > 0 else y + .12, f + .46, f + .88, SEAT); slab(body, xa + .12, xb - .12, y - .42 if s > 0 else y + .1, y - .1 if s > 0 else y + .42, f + .1, f + .40, DARK); [body.add(tube([(v, y - s * .50, f + .02), (v, y - s * .50, f + 1.1), (v, y - s * .38, f + 1.55), (v, y - s * .36, f + HT)], .017, 7), YELL, smooth=True) for v in (xa + .06, xb - .06) if free(v, y - s * .50) or print('no pole at', round(v, 2), s)]
            for d in dr:
                slab(body, d - .70, d + .70, y - (.10 if s > 0 else 0), y + (.10 if s < 0 else 0), f + 1.98, f + HT, WHITE); slab(body, d - .62, d + .62, y - s * .105 - .002, y - s * .105 + .002, f + 2.02, f + 2.18, LILA); [body.add(sphere(.022, 6, 4, (d - .5 + .11 * k, y - s * .11, f + 2.10)), WHITE) for k in range(10)]; slab(body, d - .66, d + .66, y - .03, y + .03, f - .02, f + .008, YELL)
                for M_, q in ((L_, -1), (R_, 1)): xa, xb = (d - .65, d) if q < 0 else (d, d + .65); yy = y + s * .03; slab(M_, xa, xb, yy - .018, yy + .018, f + .01, f + .80, RED); slab(M_, xa, xb, yy - .018, yy + .018, f + 1.80, f + 1.98, RED); slab(M_, xa, xa + .09, yy - .018, yy + .018, f + .80, f + 1.80, RED); slab(M_, xb - .09, xb, yy - .018, yy + .018, f + .80, f + 1.80, RED); slab(M_, xa + .09, xb - .09, yy - .008, yy + .008, f + .80, f + 1.80, GLAS); slab(M_, (xb - .02) if q < 0 else xa, xb if q < 0 else (xa + .02), yy - .024, yy + .024, f + .01, f + 1.98, RUB)
        # ceiling, light bands, grab rails, information screens
        sec = [(y0, f + HT), (y0 + .35, f + HT + .10), (YC, f + HT + .13), (y1 - .35, f + HT + .10), (y1, f + HT)]; [q4(body, (a, *p), (b, *p), (b, *q), (a, *q), WHITE) for p, q in zip(sec[:-1], sec[1:])]; sec2 = [(y0, f + HT), (y0 + .1, f + HT + .32), (y0 + .5, f + HT + .45), (y1 - .5, f + HT + .45), (y1 - .1, f + HT + .32), (y1, f + HT)]; [q4(body, (a + .1, *p), (b - .1, *p), (b - .1, *q), (a + .1, *q), WHITE) for p, q in zip(sec2[:-1], sec2[1:])]
        for y in (YC - .62, YC + .62): slab(body, a + .3, b - .3, y - .07, y + .07, f + HT + .055, f + HT + .075, LITE)
        for y in (YC - .55, YC + .55): body.add(cyl((a + .5, y, f + 1.98), (b - .5, y, f + 1.98), .015, n=7), YELL); [body.add(cyl((v, y, f + 1.98), (v, y, f + HT + .08), .010, n=5), YELL) for v in np.arange(a + 1, b, 2.0)]
        for d in dr[1:3]: slab(body, d + 1.95, d + 2.0, YC - .42, YC + .42, f + HT - .18, f + HT + .05, BLACK); text(body, 'Pròxima parada: Sagrada Família', .068, (d + 1.945, YC, f + HT - .07), '-x', LEDT)
        for xx, s in ((a, 1), (b, -1)):   # open gangway portal
            if (ci == 0 and s > 0) or (ci == len(CARS) - 1 and s < 0): slab(body, xx - .06, xx + .06, y0, y1, f, f + HT + .1, RED); continue
            for y in (y0 + .22, y1 - .22): slab(body, xx - .10, xx + .10, y - .22, y + .22, f, f + HT, DARK)
            slab(body, xx - .10, xx + .10, y0, y1, f + 2.06, f + HT + .3, DARK)
    return body, L_, R_


def build(C):
    M = mats(); root = empty('METRO_ROOT', (0, 0, 0), 0.0, C); strip = empty('STRIP', (0, 0, 0), 0.0, C); strip.parent = root; tr = empty('TRAIN', (0, 0, 0), 0.0, C); tr.parent = root; par = lambda o, p: (setattr(o, 'parent', p), o)[1]
    par(station_a().obj('Station Tetuan', M, C), strip); b = par(station_b().obj('Station Sagrada Familia', M, C), strip); b.location = (D, 0, 0); par(tunnel().obj('Tunnel', M, C), strip); bd, dl, dr = train(); par(bd.obj('Train 9000', M, C), tr); dl = par(dl.obj('Doors L', M, C), tr); dr = par(dr.obj('Doors R', M, C), tr)
    # a few area lights carry most of the illumination, the visible tubes only glow
    def al(x, y, z, p, sx, sy, par_): o = light('Metro Area', 'AREA', (x, y, z), p, (1, .96, .89), sx, C, (0, 0, 0)); o.data.shape = 'RECTANGLE'; o.data.size_y = sy; o.data.cycles.is_portal = False; par(o, par_)
    for x in np.arange(30, 86, 11.0): al(x, -1.6, -5.72, 190, 8, .3, strip); al(x, -13.5, -5.72, 120, 8, .3, strip)
    for x in np.arange(40, 126, 11.0): al(x + D, -1.6, -5.72, 190, 8, .3, strip); al(x + D, -13.5, -5.72, 120, 8, .3, strip) if x < 100 else None
    for x in (14.5, 20.5, 28.5): al(x, 0, ZM + 2.85, 170, 2.5, 5, strip)
    al(5.5, 0, 1.0, 25, 6, 1.0, strip) if False else None
    for x, z in ((87.5, -4.4), (92, -2.4)): o = light('Metro Area', 'AREA', (x + D, .4, z), 90, (1, .96, .89), 2.6, C, (0, -.47, 0)); par(o, strip)
    for cx in CARS: al(cx + 4.3, YC, ZP + HT - .02, 46, 6, .5, tr); al(cx + 12.7, YC, ZP + HT - .02, 46, 6, .5, tr)
    # animation
    F = camera.FPS; n = camera.FRAMES; fr = np.arange(1, n + 1, dtype=np.float32); t = (fr - 1) / F; ease = lambda a, b: (lambda u: u * u * u * (u * (u * 6 - 15) + 10))(np.clip((t - a) / (b - a), 0, 1)); jump = int(np.argmax(camera.T_()['after'])); aft = t >= camera.T_JUMP
    org = np.where(aft[:, None], camera.B_ORG, camera.A_ORG) - (0, 0, .14); ang = np.where(aft, camera.B_ANG, camera.A_ANG); w = (t > camera.at(54.0)) & (t < camera.at(78.0)); f2 = fr[w]; j2 = int(np.argmax(aft[w])); camera.key(root, 'location', org[w], f2, j2); camera.key(root, 'rotation_euler', np.c_[0 * ang, 0 * ang, ang][w], f2, j2)
    u = np.clip((t - T_GO) / (T_STOP - T_GO), 0, 1); go = u * u * (3 - 2 * u); arr = 1 - np.clip((T_IN - t) / 4.2, 0, 1) ** 2.2; shk = lambda a: .006 * np.sin(t * 31 + a) * (go > 0) * (go < 1); camera.key(strip, 'location', np.c_[-D * go, 0 * t, 0 * t][w], f2); camera.key(tr, 'location', np.c_[-(1 - arr) * 95, shk(0), shk(2)][w], f2)
    op = (ease(T_OPEN1, T_OPEN1 + .5) - ease(T_CLOSE - .45, T_CLOSE) + ease(T_OPEN2, T_OPEN2 + .40)) * .63; camera.key(dl, 'location', np.c_[-op, 0 * op, 0 * op][w], f2); camera.key(dr, 'location', np.c_[op, 0 * op, 0 * op][w], f2); return dict(root=root, strip=strip, train=tr)


def passengers(C, set_, lib):
    """people in the hall, on both platforms and in the train; lib = result of crowd.build"""
    rng = np.random.default_rng(11); FACE = pi / 2; W, S_, Q = [], [], []; near = lambda x: (camera.T_()['local'][:, 0], camera.T_()['t'])
    lx, lt = near(0); tm = (lt > camera.at(55)) & (lt < camera.at(76)); tc = lambda x: float(np.interp(x, np.maximum.accumulate(lx[tm]), lt[tm]))
    def walk(x, y, a, sp, zf, off=0.0, tref=None):
        """zf(x) floor height; table of 12 points around the time the camera is there"""
        tr = tc(x) if tref is None else tref; tt = np.linspace(0, 121, 243); px = x + math.cos(a) * sp * (tt - tr); py = y + math.sin(a) * sp * (tt - tr); W.append(np.c_[px + off, py, zf(px), np.full(len(tt), a), sp * tt, (np.abs(tt - tr) < 13).astype(float)])
    zA = lambda x: np.interp(x, [0, 9.4, 25.0, 33.2], [.14, ZM, ZM, ZP]); zB = lambda x: np.interp(x, [84, 102], [ZP, .14])
    for x, y, d in ((3, 1.15, 1), (5.2, -1.15, -1), (7.6, 1.2, -1), (11, -1.2, 1), (13, 3.2, 1), (18, -2.8, -1), (20, 1.9, 1), (22.5, 3.4, -1), (27, 1.15, 1), (29.5, .95, -1), (31, 1.2, 1), (17.2, 1.3, -1)): walk(x, y, 0 if d > 0 else pi, rng.uniform(.6, .8) if (x < 9 or x > 25) else 1.25, zA)
    for x in np.arange(36, 80, 3.1): walk(x + rng.uniform(-1, 1), rng.uniform(.6, 1.9), 0 if rng.random() < .5 else pi, rng.uniform(.9, 1.4), lambda q: np.full(len(q), ZP))
    for x in np.arange(68, 100, 2.4): d = rng.random() < .65; walk(x + rng.uniform(-.6, .6), rng.uniform(.9, 1.6), 0 if d else pi, .62 if x > 83 else 1.2, zB, D)
    W_ = np.array(W); tab = movers.table('Metro Walker Table', W_, C); n = len(W_); k = rng.integers(0, len(P.WALKERS), n); o1 = movers.mover('Metro Walkers', lib['walk'], tab, .5, np.arange(n), C, idx=k, stride=lib['stride'][k], ph0=rng.random(n), phases=P.NP, rot0=(0, 0, FACE), rnd=rng.random(n))
    for off, xs in ((0.0, np.arange(35, 84, 1.9)), (D, np.arange(52, 122, 2.1))):   # waiting on the platforms
        for x in xs:
            if rng.random() < .55: S_.append((x + off + rng.uniform(-.5, .5), rng.uniform(1.9, 3.1) if rng.random() < .7 else rng.uniform(-2.0, -1.5), ZP, rng.normal(0, .5) + (0 if rng.random() < .7 else pi), int(rng.choice([0, 2, 3, 8, 4, 7, 1]))))
            if rng.random() < .7: S_.append((x + off, rng.uniform(-14.5, -11.9), ZP, pi + rng.normal(0, .5), int(rng.choice([0, 2, 3, 8, 4, 7]))))
    way, tw = camera.T_()['local'][:, :2], camera.T_()['t']; way = np.concatenate([way[(tw > camera.at(60.6)) & (tw < T_GO)], way[(tw > T_STOP) & (tw < camera.at(73))] + (D, 0)])      # nobody where the camera squeezes through
    S_ = np.array([q for q in S_ if not (abs(q[0] - 44.2) < 1.6 and q[1] < 0) and not (abs(q[0] - D - 74.2) < 2.2 and q[1] < 0) and np.hypot(*(way - np.array(q[:2])).T).min() > .75]); o2 = scatter('Platform People', lib['stand'], S_[:, :3], alive.pick(S_[:, 4], alive.NS, 3), S_[:, 3], 1.0, C, rnd=rng.random(len(S_)))
    I = []; hip = lib['hips']
    for cx in CARS[2:6]:
        ed = [cx + .15] + [v for d in DOORS for v in (cx + d - .66, cx + d + .66)] + [cx + 16.85]
        for y, s in ((YC + HW, 1), (YC - HW, -1)):
            for xa, xb in zip(ed[0::2], ed[1::2]):
                if xb - xa < 1.0: continue
                for x in np.arange(xa + .42, xb - .2, .56):
                    if rng.random() < .68: kk = int(rng.integers(len(hip))); yw = (0 if s > 0 else pi) + rng.normal(0, .08); h = hip[kk]; c_, s_ = math.cos(yw), math.sin(yw); Q.append((x - (c_ * h[0] - s_ * h[1]), y - s * .30 - (s_ * h[0] + c_ * h[1]), ZP + .46 + .10 - h[2], yw, kk))
            for d in DOORS:
                x = cx + d
                for e in (-.95, .95):
                    if rng.random() < .42 and abs(x + e - 44.2) > 1.2 and abs(x + e - 74.2) > 1.2: I.append((x + e, YC + s * rng.uniform(.80, .95), ZP, rng.uniform(0, 6.3), int(rng.choice([15, 3, 8, 0, 2, 7, 15]))))
    I, Q = np.array(I), np.array(Q); o3 = scatter('Train Standing', lib['stand'], I[:, :3], alive.pick(I[:, 4], alive.NS, 4), I[:, 3], .97, C, rnd=rng.random(len(I))); o4 = scatter('Train Seated', lib['sit'], Q[:, :3], alive.pick(Q[:, 4], alive.NC, 5), Q[:, 3], .97, C, rnd=rng.random(len(Q)))
    o1.parent = o2.parent = set_['strip']; tab.parent = None; o3.parent = o4.parent = set_['train']; print('metro people', n + len(S_) + len(I) + len(Q))


if __name__ == '__main__':
    import crowd, time; reset(); t = time.time(); C = coll('METRO'); s = build(C); L, st, St, nm, Si, ch, ms = P.library(); passengers(C, s, dict(walk=L, stride=st, stand=St, sit=Si, hips=[np.array(x['hip']) for x in sorted(Si.objects, key=lambda x: x.name)])); w = bpy.data.worlds.new('w'); bpy.context.scene.world = w; camera.bake(bpy.context.scene, coll('CAM')); save(f'{CACHE}/metro.blend'); print(round(time.time() - t, 1), 's')
