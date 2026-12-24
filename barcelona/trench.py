"""The sunken Gran Via behind Placa de les Glories: a motorway at the bottom of a trench, 14 metres below the houses. Thousands of small lights on its walls, pipes, fans,
lit workshops, bridges, truss gantries, three rings of light, a cloud of steam, trams between glowing rails, and a few small drones that fly ahead of the camera.
Axis, width and the crossing streets are real (flightplan.py), the trench is deeper than the real one and what hangs on its walls is invented.
Local frame: x = metres along the Gran Via from the gate, y = metres to the left of its axis, z = up, street level = 0.   python trench.py   saves cache/trench.blend for tests."""
import math
import numpy as np, bpy
from kit import *
import camera, flightplan as fp, movers

pi = math.pi; DEEP, WALL, LIP = -13.0, 15.5, 11.0; X0, X1 = -70.0, 1230.0; L = 12.0; YW = fp.GV_ANGLE
CONC, PANEL, DARK, STEEL, PIPE, RED, YEL, CABLE, COOL, WARM, CYAN, REDL, GREEN, GLASS, HALL, FLOOR, RUST, WHITE, AMBER, BLUEL, GRATE, STRIPE, TUBE, WINDOW, SIGNR, SIGNA, NBLUE, NGOLD = range(28)
RINGS = (467.0, 480.5, 494.0); RING_Z, RING_R = -6.4, 5.9; GANTRY = (150.0, 405.0, 660.0); TRUSS = (330.0, 850.0); WALK = 600.0; STEAM = 718.0
TRACK = (2.05, -2.05); LANES = (6.25, 9.55, 12.75)


def put(o): o.location = (*fp.GO, 0.0); o.rotation_euler = (0, 0, YW); return o
def world(p): p = np.atleast_2d(np.asarray(p, float)); return np.c_[fp.gran(p[:, 0], 0) + np.outer(p[:, 1], fp.GN), p[:, 2]]
def now(nt): v = nt.node('ShaderNodeValue'); v.name = 'Now'; return v.outputs[0]
def tick(m): camera.key(m.node_tree, 'nodes["Now"].outputs[0].default_value', np.array([[0.0], [(camera.FRAMES - 1) / camera.FPS]]), np.array([1, camera.FRAMES], np.float32), single=True); return m


# ---------------------------------------------------------------------------------------------------- materials
def materials():
    pos = lambda nt: nt.node('ShaderNodeTexCoord').outputs['Object']; night = (.030, .060, .135)      # a little cold sky light in the depth, so that nothing drowns in black

    def concrete(c1, c2, wet=.0):
        def f(nt):
            p = pos(nt); s = nt.sep(p); n = nt.noise(p, .55, 6, .62); m = nt.noise(p, 5.0, 5, .65); run = nt.noise(nt.vmath('MULTIPLY', p, (2.6, 2.6, .10)), 1.0, 5, .6); c = nt.mix(n, c1, c2); c = nt.mix(nt.mul(nt.maprange(run, .50, .72), .72), c, (.018, .017, .016)); c = nt.mix(nt.mul(nt.maprange(m, .55, .75), .35), c, (.16, .15, .14)); return nt.bsdf(c, nt.mixf(nt.maprange(run, .45, .7), .82, .38), spec=.4, normal=nt.bump(nt.add(nt.mul(m, .7), nt.mul(n, .5)), .5, .02), emit=nt.mix(1.0, c, night, 'MULTIPLY', False), estr=.55)
        return f

    def paint(c, rough=.38, metal=.0):
        def f(nt):
            p = pos(nt); n = nt.noise(p, 3.2, 6, .66); run = nt.noise(nt.vmath('MULTIPLY', p, (7, 7, .5)), 1.0, 5, .6); d = nt.mul(nt.maprange(run, .52, .74), .8); k = nt.mix(d, nt.mix(n, tuple(x * .72 for x in c), c), (.040, .028, .020)); return nt.bsdf(k, nt.mixf(d, rough, .85), metal, nt.bump(n, .25, .01), emit=nt.mix(1.0, k, night, 'MULTIPLY', False), estr=.5, coat=.25)
        return f

    def road(nt):
        """asphalt with lanes, tracks and puddles; everything from the position"""
        p = pos(nt); s = nt.sep(p); x, y = s[0], s[1]; ay = nt.math('ABSOLUTE', y); n = nt.noise(p, .35, 6, .65); g = nt.noise(p, 22.0, 3, .7); wet = nt.maprange(nt.noise(nt.vmath('MULTIPLY', p, (.16, .42, 1)), 1.0, 5, .62), .44, .60, 0, 1, 'SMOOTHSTEP'); c = nt.mix(g, (.020, .021, .024), (.052, .053, .058)); c = nt.mix(nt.mul(n, .5), c, (.018, .018, .020))
        line = lambda y0, w: nt.lt(nt.math('ABSOLUTE', nt.sub(ay, y0)), w); dash = nt.lt(nt.fract(nt.div(x, 9.0)), .38); wear = nt.maprange(nt.noise(p, 9.0, 4, .7), .30, .52); white = nt.math('MAXIMUM', nt.mul(nt.math('MAXIMUM', line(7.9, .075), line(11.15, .075)), dash), line(14.35, .10)); yel = line(4.62, .10); trk = nt.lt(ay, 4.05); c = nt.mix(trk, c, nt.mix(g, (.050, .049, .047), (.115, .112, .105))); c = nt.mix(nt.mul(white, wear), c, (.62, .62, .60)); c = nt.mix(nt.mul(yel, wear), c, (.66, .42, .03)); r = nt.mixf(wet, .62, .07); r = nt.mixf(trk, r, .75); return nt.bsdf(nt.mix(wet, c, nt.vmath('SCALE', c, scale=.55)), r, spec=.6, normal=nt.bump(nt.mul(g, nt.inv(nt.mul(wet, .92))), .30, .008), emit=nt.mix(1.0, c, night, 'MULTIPLY', False), estr=.6)

    def hall(nt):      # the lit rooms behind the wall, light painted in
        p = pos(nt); n = nt.noise(p, 1.3, 4, .6); return nt.emission(nt.mix(n, (.55, .46, .34), (.90, .84, .72)), nt.mul(.42, nt.maprange(nt.noise(p, .35, 2), .3, .7, .55, 1.35)))

    def glass(nt): f = nt.math('POWER', nt.node('ShaderNodeLayerWeight').outputs['Facing'], 3.0); t = nt.node('ShaderNodeBsdfTransparent'); t.inputs[0].default_value = (.80, .88, .92, 1); return nt.mixsh(nt.add(.08, nt.mul(f, .75)), t.outputs[0], nt.bsdf((.01, .012, .015), .04, spec=.9))
    def grate(nt): p = nt.sep(pos(nt)); a = nt.math('MAXIMUM', nt.lt(nt.fract(nt.mul(p[0], 16.0)), .30), nt.lt(nt.fract(nt.mul(p[1], 9.0)), .22)); return nt.mixsh(a, nt.node('ShaderNodeBsdfTransparent').outputs[0], nt.bsdf((.20, .21, .22), .45, .8, emit=(.006, .010, .020), estr=1.0))
    def stripe(nt): p = nt.sep(pos(nt)); q = nt.gt(nt.fract(nt.mul(nt.add(nt.add(p[0], p[1]), p[2]), 1.15)), .5); c = nt.mix(q, (.70, .040, .025), (.80, .56, .03)); return nt.bsdf(c, .45, emit=c, estr=.22, coat=.4)
    lamp = lambda n, c, e: emat('Trench ' + n, c, e, False)
    return [mat('Trench Concrete', concrete((.085, .090, .098), (.17, .172, .175))), mat('Trench Panel', concrete((.046, .056, .072), (.098, .112, .132))), mat('Trench Dark', color=(.018, .020, .024), rough=.42, metal=.3), mat('Trench Steel', color=(.36, .38, .41), rough=.34, metal=.85), mat('Trench Pipe', paint((.33, .36, .39), .34, .35)), mat('Trench Red', paint((.46, .030, .022))), mat('Trench Yellow', paint((.62, .37, .02))), mat('Trench Cable', color=(.014, .015, .017), rough=.6), lamp('Cool Light', (.70, .86, 1.0), 16.0), lamp('Warm Light', (1.0, .60, .24), 15.0), lamp('Edge Light', (.06, .70, 1.0), 4.6), lamp('Red Light', (1.0, .035, .02), 18.0), lamp('Exit Light', (.05, 1.0, .32), 7.0), mat('Trench Glass', glass), mat('Trench Hall', hall), mat('Trench Road', road), mat('Trench Rust', paint((.30, .13, .055), .7, .2)), mat('Trench White', paint((.60, .61, .60), .32)), lamp('Amber Light', (1.0, .36, .03), 20.0), lamp('Blue Light', (.06, .22, 1.0), 26.0), mat('Trench Grating', grate), mat('Trench Stripes', stripe),
            lamp('Tube', (.62, .82, 1.0), 4.2), lamp('Window', (1.0, .66, .32), 3.4), lamp('Sign Red', (1.0, .030, .015), 6.5), lamp('Sign Amber', (1.0, .40, .04), 7.5), lamp('Neon Blue', (.035, .16, 1.0), 11.0), lamp('Neon Gold', (1.0, .50, .12), 7.0)]


# ---------------------------------------------------------------------------------------------------- the wall: five pieces of 12 metres, they stand at y = 0 and look towards -y
def rail(m, x0, x1, y, z, h=1.05, mt=STEEL, posts=1.5):
    [m.add(cyl((x0, y, z + h * k), (x1, y, z + h * k), .022 if k == 1 else .013, n=6, caps=False), mt) for k in (1, .66, .33)]; [m.add(box(.035, .035, h, (x, y, z + h / 2)), mt) for x in np.arange(x0 + posts / 2, x1, posts)]


def ladder(m, x, y, z0, z1): [m.add(cyl((x + s * .22, y, z0), (x + s * .22, y, z1), .018, n=5), YEL) for s in (-1, 1)]; [m.add(cyl((x - .22, y, z), (x + .22, y, z), .012, n=4, caps=False), YEL) for z in np.arange(z0 + .2, z1, .30)]


def dots(m, r, n, x0, x1, z0, z1, y=-.13, size=(.05, .09), mix=(.42, .40, .10, .08)):
    """many tiny lamps in rows, the way windows and signals look from a moving train"""
    k = r.choice(4, n, p=np.array(mix) / sum(mix)); xs = np.round(r.uniform(x0, x1, n) / .24) * .24; zs = np.round(r.uniform(z0, z1, n) / .30) * .30; w = r.uniform(*size, n)
    for j, mt in enumerate((WARM, COOL, AMBER, REDL)):
        q = np.where(k == j)[0]; M = np.tile(np.eye(4), (len(q), 1, 1)); M[:, 0, 0] = w[q] * np.where(r.random(len(q)) < .3, 3.2, 1.0); M[:, 1, 1] = .05; M[:, 2, 2] = w[q]; M[:, 0, 3], M[:, 1, 3], M[:, 2, 3] = xs[q], y, zs[q]; m.many(box(1, 1, 1), M, mt)


def bay(kind, seed):
    m = MB(); r = np.random.default_rng(seed); z1 = -1.15; hole = dict(hall=(1.6, 10.6, -11.9, -7.9), rooms=(1.4, 10.8, -11.6, -9.0)).get(kind)
    # wall panels with open joints
    for x in np.arange(0, L, 3.0):
        for a, b in ((-13.0, -10.05), (-10.0, -7.05), (-7.0, -4.05), (-4.0, z1)):
            if hole and x + 1.5 > hole[0] - 1.2 and x + 1.5 < hole[1] + 1.2 and a < hole[3] - .4 and b > hole[2]: continue
            d = r.uniform(0, .05); m.add(box(2.93, .30 + d, b - a, (x + 1.5, .15 - d / 2, (a + b) / 2)), PANEL if r.random() < .72 else CONC); [m.add(cyl((x + 1.5 + sx * 1.25, -d - .02, zz), (x + 1.5 + sx * 1.25, -d + .01, zz), .035, n=6), STEEL) for sx in (-1, 1) for zz in (a + .28, b - .28)]
    m.add(box(L, .1, 12.0, (L / 2, .36, -7.1)), DARK) if not hole else None
    if hole:
        a, b, c, d = hole; [m.add(box(b2 - a2, .34, d2 - c2, ((a2 + b2) / 2, .15, (c2 + d2) / 2)), PANEL) for a2, b2, c2, d2 in ((0, a, -13, -7.0), (b, L, -13, -7.0), (a, b, d, -7.0), (a, b, -13.0, c))]; [m.add(box(.14, .5, d - c + .2, (x, .05, (c + d) / 2)), YEL) for x in (a, b)]; m.add(box(b - a + .2, .5, .16, ((a + b) / 2, .05, d)), YEL); D = 7.5 if kind == 'hall' else 3.4
        for q in ([(a, D, c), (b, D, c), (b, D, d), (a, D, d)], [(a, .3, c), (a, D, c), (a, D, d), (a, .3, d)], [(b, D, c), (b, .3, c), (b, .3, d), (b, D, d)], [(a, .3, d), (a, D, d), (b, D, d), (b, .3, d)], [(a, .3, c), (b, .3, c), (b, D, c), (a, D, c)]): m.add((np.array(q), np.array([[0, 1, 2, 3]])), HALL)
        [m.add(box(1.7, .12, .06, (x, y, d - .12)), TUBE) for x in np.arange(a + 1.2, b, 2.2) for y in np.arange(1.2, D, 2.4)]
        if kind == 'hall':
            [m.add(box(.35, .35, d - c, (x, 4.0, (c + d) / 2)), CONC) for x in (a + 2.2, a + 6.6)]; [m.add(box(1.8, .7, .9, (x, D - .6, c + .45)), RED if i % 2 else BLUEL if i == 2 else STEEL) for i, x in enumerate(np.arange(a + 1.2, b - .8, 2.1))]; [m.add(cyl((x, D - 1.7, c), (x, D - 1.7, c + .9), .28, n=14), (RUST, YEL, PIPE)[i % 3]) for i, x in enumerate(np.arange(a + .8, b - .5, .85))]; m.add(box(b - a, .18, .28, ((a + b) / 2, 2.4, d - .55)), YEL); m.add(box(.5, .5, .5, (a + 5.0, 2.4, d - .85)), YEL); m.add(cyl((a + 5.0, 2.4, d - 1.1), (a + 5.0, 2.4, c + 1.6), .012, n=4), CABLE)
            for sx in (-1, 1): x = a + 4.4 + sx * 2.35; m.add(box(1.75, 3.9, .62, (x, 3.6, c + .72)), WHITE if sx > 0 else RED); m.add(box(1.5, 2.2, .52, (x, 3.8, c + 1.28)), GLASS); [m.add(cyl((x + q * .86, 3.6 + w, c + .33), (x + q * .70, 3.6 + w, c + .33), .33, n=16), DARK) for q in (-1, 1) for w in (-1.25, 1.25)]; [m.add(box(.35, .03, .14, (x + q * .6, 1.64, c + .82)), REDL) for q in (-1, 1)]
        else:
            [m.add(box(.10, .20, d - c, (x, .1, (c + d) / 2)), DARK) for x in np.arange(a + 1.55, b, 1.55)]; m.add(box(b - a, .012, d - c, ((a + b) / 2, .12, (c + d) / 2)), GLASS); [m.add(box(1.2, .6, .75, (x, 1.7, c + .38)), DARK) for x in np.arange(a + .9, b, 1.55)]; [m.add(box(.62, .05, .38, (x, 1.45, c + 1.02)), (COOL, CYAN, WARM)[i % 3]) for i, x in enumerate(np.arange(a + .9, b, 1.55))]; [m.add(box(.44, .30, 1.15, (x + .1, 2.3, c + .62)), (RED, WHITE, DARK)[i % 3]) for i, x in enumerate(np.arange(a + .9, b, 1.55))]; [m.add(sphere(.13, 10, 8, (x + .1, 2.3, c + 1.32)), RUST, smooth=True) for x in np.arange(a + .9, b, 1.55)]
    # pillar with the bracket that carries the street above
    m.add(box(.80, .75, 11.9, (0, -.30, -7.05)), CONC); m.add(loft([[(-.32, -.65, -3.6), (.32, -.65, -3.6), (.32, .1, -3.6), (-.32, .1, -3.6)], [(-.26, -4.35, -1.62), (.26, -4.35, -1.62), (.26, -4.35, -1.12), (-.26, -4.35, -1.12)]]), CONC); m.add(box(.52, 4.5, .55, (0, -2.2, -1.42)), CONC); [m.add(box(.06, .04, .20, (0, -.70, z)), COOL if kind != 'fans' else AMBER) for z in (-8.3, -9.2, -10.1)]; m.add(box(.82, .77, .5, (0, -.30, -12.7)), STRIPE)
    # pipes, flanges, brackets
    for y, z, rr, mt in ((-.62, -3.15, .27, PIPE), (-.52, -3.80, .17, RED), (-.46, -4.24, .11, PIPE), (-.44, -4.54, .08, YEL), (-.42, -4.78, .055, STEEL)):
        m.add(cyl((0, y, z), (L, y, z), rr, n=16 if rr > .15 else 10, caps=False), mt, smooth=True); [m.add(cyl((x, y, z), (x + .09, y, z), rr * 1.42, n=16), STEEL) for x in ((3.0, 3.1, 9.0, 9.1) if rr > .15 else (6.0,))]
    [m.add(box(.07, .95, .07, (x, -.45, z)), DARK) for x in np.arange(1.5, L, 3.0) for z in (-3.52, -4.90)]; [m.add(box(.07, .07, 1.9, (x, -.06, -4.0)), DARK) for x in np.arange(1.5, L, 3.0)]
    # cable tray
    [m.add(box(L, .03, .10, (L / 2, y, -2.35)), STEEL) for y in (-.95, -.35)]; [m.add(box(.04, .6, .03, (x, -.65, -2.38)), STEEL) for x in np.arange(.2, L, .4)]
    for i in range(9): y = -.90 + .058 * i; xs = np.linspace(0, L, 13); m.add(tube(np.c_[xs, np.full(13, y), -2.32 + .02 * np.sin(xs * 1.3 + i) + .035 * (i % 3)], .021 + .006 * (i % 2), 5, caps=False), CABLE if i % 4 else RED, smooth=True)
    # gallery with a railing, lamps below it
    m.add(box(L, 1.0, .03, (L / 2, -.62, -7.30)), GRATE); [m.add(box(L, .05, .16, (L / 2, y, -7.36)), DARK) for y in (-1.12, -.12)]; rail(m, 0, L, -1.10, -7.28); [m.add(box(.06, 1.0, .10, (x, -.6, -7.42)), DARK) for x in np.arange(1.0, L, 2.0)]; [m.add(box(.9, .10, .05, (x, -.62, -7.46)), WARM) for x in (2.4, 6.0, 9.6)]
    # kerb with a line of light, reflectors
    m.add(loft([[(x, -1.35, -13.0), (x, -1.18, -12.72), (x, -1.0, -12.05), (x, -.72, -12.05), (x, -.62, -13.0)] for x in (L, 0)]), CONC); m.add(box(L, .05, .05, (L / 2, -1.03, -12.02)), CYAN); [m.add(box(.12, .02, .12, (x, -1.12, -12.45)), AMBER) for x in np.arange(1.0, L, 2.0)]
    if kind == 'doors':
        for x in (3.4, 8.2): m.add(box(1.25, .10, 2.25, (x, -.06, -11.05)), RED); m.add(box(1.45, .08, 2.45, (x, -.03, -11.0)), DARK); m.add(box(.62, .05, .30, (x, -.16, -9.58)), GREEN); m.add(box(.5, .02, .5, (x, -.12, -10.45)), WINDOW); m.add(box(1.0, .10, 2.05, (x, -.08, -6.25)), DARK); m.add(box(.40, .03, .80, (x, -.15, -5.95)), WINDOW); m.add(box(.5, .05, .22, (x, -.18, -5.05)), GREEN)
        ladder(m, 5.8, -.30, -12.0, -7.3); [m.add(box(.55, .28, .75, (x, -.22, -9.0)), YEL if i % 2 else DARK) for i, x in enumerate((1.3, 5.0, 6.7, 10.5))]
    elif kind == 'boxes':
        for i, x in enumerate(np.arange(1.0, 11.0, 1.05)): h = r.uniform(1.4, 2.3); m.add(box(.95, .55, h, (x + .4, -.32, -12.0 + h / 2)), (DARK, PIPE, WHITE, YEL)[r.integers(0, 4)]); [m.add(box(.045, .02, .045, (x + .15 + .11 * a_, -.61, -12.0 + h - .25 - .13 * b_)), (REDL, GREEN, AMBER, COOL)[r.integers(0, 4)]) for a_ in range(5) for b_ in range(4) if r.random() < .6]; m.add(cyl((x + .4, -.3, -12.0 + h), (x + .4, -.3, -7.4), .05 + .03 * (i % 2), n=8), STEEL)
        [m.add(box(1.5, .35, 1.0, (x, -.28, -5.9)), PIPE) for x in (2.6, 5.4, 8.2)]; [m.add(box(1.4, .02, .04, (x, -.47, -5.65 - .09 * q)), DARK) for x in (2.6, 5.4, 8.2) for q in range(7)]
    elif kind == 'fans':
        for x in (3.4, 8.6): m.add(box(4.2, .5, 4.2, (x, .02, -9.9)), DARK); m.add(lathe([(2.02, -.2), (1.92, 0), (1.88, .25), (1.88, .7)][::-1], 40), YEL, T(x, -.62, -9.9) @ R('x', -pi / 2), smooth=True); [m.add(tube([(x + math.cos(q) * rr, -.92, -9.9 + math.sin(q) * rr) for q in np.linspace(0, 2 * pi, 40, endpoint=False)], .012, 4, close=True), STEEL) for rr in (.5, .85, 1.2, 1.55, 1.9)]; [m.add(cyl((x, -.92, -9.9), (x + math.cos(q) * 1.95, -.92, -9.9 + math.sin(q) * 1.95), .016, n=5), STEEL) for q in np.arange(8) * pi / 4]; [m.add(box(.5, .05, .07, (x + dx, -.30, -7.62)), AMBER) for dx in (-1.2, 1.2)]
        m.add(cyl((0, -.55, -6.0), (L, -.55, -6.0), .42, n=20, caps=False), WHITE, smooth=True); [m.add(cyl((x, -.55, -6.0), (x + .12, -.55, -6.0), .50, n=20), STEEL) for x in (1.0, 6.0, 11.0)]
    if kind != 'rooms': dots(m, r, 46, .7, 11.6, -6.8, -5.1)
    dots(m, r, 34, .7, 11.6, -3.0, -1.6, y=-.05); (kind in ('doors',)) and dots(m, r, 60, .8, 11.4, -9.4, -7.8)
    return m


def deck():
    """12 metres of the street that hangs over the trench: ribs, lamps, the lip with its line of light, parapet; built for the left side"""
    m = MB(); y0, y1 = -(WALL - LIP), .4; m.add(box(L, y1 - y0, .22, (L / 2, (y0 + y1) / 2, -1.02)), CONC); [m.add(box(.22, y1 - y0 - .5, .34, (x, (y0 + y1) / 2 + .1, -1.26)), CONC) for x in np.arange(1.5, L, 1.5) if x % 12]; m.add(loft([[(x, y0 - .10, -1.35), (x, y0 - .16, -.2), (x, y0 - .10, 1.02), (x, y0 + .16, 1.02), (x, y0 + .16, -1.35)] for x in (L, 0)]), PANEL)
    [m.add(box(2.92, .03, .55, (x + 1.5, y0 - .16, -.55)), WHITE) for x in np.arange(0, L, 3.0)]; m.add(box(L, .05, .05, (L / 2, y0 - .18, -1.16)), TUBE); m.add(box(L, .04, .04, (L / 2, y0 - .15, .96)), CYAN); rail(m, 0, L, y0 + .02, 1.02, .5, posts=2.0); [m.add(box(1.15, .16, .05, (x, y, -1.16)), WINDOW if y > -2 else TUBE) for x in (2.2, 5.2, 8.2, 11.2) for y in (-1.2, -3.3)]; m.add(cyl((0, -2.2, -1.62), (L, -2.2, -1.62), .11, n=10, caps=False), RED, smooth=True); m.add(cyl((0, -2.6, -1.58), (L, -2.6, -1.58), .07, n=8, caps=False), STEEL, smooth=True)
    return m


def mast():
    """lamp post on the parapet, arm over the trench"""
    m = MB(); m.add(cyl((0, 0, .9), (0, 0, 8.2), .10, .06, 10), DARK); m.add(tube([(0, 0, 8.0), (0, -.6, 8.6), (0, -2.2, 8.75)], [.05, .045, .035], 8), DARK, smooth=True); m.add(box(.34, 1.1, .10, (0, -2.4, 8.70)), DARK); m.add(box(.26, .95, .03, (0, -2.4, 8.64)), COOL); return m


# ---------------------------------------------------------------------------------------------------- what spans the trench
def digits(m, s, size, p, mt, face=1):
    from facades import text_mesh
    v, f = text_mesh(s, size, 0.0); q = np.c_[np.full(len(v), 0.0), v[:, 0] * face, v[:, 2]] + p; [m.add((q, [g] if np.ndim(g) == 1 else g), mt) for g in f]


def truss(m, y0, y1, z0, z1, w, mt, r=.055, step=1.5):
    ys = np.linspace(y0, y1, int((y1 - y0) / step) + 1)
    for s in (-1, 1):
        [m.add(box(.13, y1 - y0, .13, (s * w, (y0 + y1) / 2, z)), mt) for z in (z0, z1)]
        for i, (a, b) in enumerate(zip(ys[:-1], ys[1:])): m.add(cyl((s * w, a, z0 if i % 2 else z1), (s * w, b, z1 if i % 2 else z0), r, n=6), mt); m.add(cyl((s * w, a, z0), (s * w, a, z1), r * .8, n=6), mt)
    [m.add(cyl((-w, a, z), (w, b, z), r * .7, n=5), mt) for i, (a, b) in enumerate(zip(ys[:-1], ys[1:])) for z in (z0, z1)]


def gantry(no):
    """truss with signals over the lanes; looks towards the camera (-x)"""
    m = MB(); z0, z1 = -4.2, -2.7; truss(m, -15.1, 15.1, z0, z1, .55, STEEL); [m.add(box(.42, .42, 9.0, (x, s * 14.9, -8.6)), STEEL) for s in (-1, 1) for x in (-.55, .55)]; m.add(box(1.2, 30.2, .03, (0, 0, z0 + .12)), GRATE); rail(m, 0, .01, 0, z1) if False else None
    for i, y in enumerate((-12.75, -9.55, -6.25, 6.25, 9.55, 12.75)):      # a sign over every lane: speed limit or cross
        m.add(box(.22, 1.65, 1.65, (-.78, y, -3.30)), DARK); q = np.linspace(0, 2 * pi, 28, endpoint=False)
        if y < 0: m.add(tube(np.c_[np.full(28, -.91), y + np.cos(q) * .66, -3.30 + np.sin(q) * .66], .062, 5, close=True), SIGNR); digits(m, ('80', '80', '60')[i], .78, (-.915, y, -3.30), TUBE, -1)
        else: [m.add(box(.03, 1.5, .13, (0, 0, 0)), SIGNR, T(-.91, y, -3.30) @ R('x', a)) for a in (pi / 4, -pi / 4)]
    m.add(box(.25, 4.4, 1.9, (-.80, 0, -3.35)), DARK); digits(m, no, 1.75, (-.94, 0, -3.38), SIGNA, -1); [m.add(box(.03, 4.3, .04, (-.94, 0, z)), SIGNR) for z in (-2.48, -4.24)]; [m.add(sphere(.12, 8, 6, (-.7, y, z1 + .2)), REDL, smooth=True) for y in np.arange(-14, 14.1, 4.0)]; [m.add(box(.08, .9, .05, (.2, y, z0 - .04)), TUBE) for y in np.arange(-13.2, 13.3, 2.4)]
    return m


def pipe_bridge():
    """a yellow truss that carries three big pipes across, stairs of light below"""
    m = MB(); truss(m, -15.2, 15.2, -4.3, -2.1, 1.35, YEL, .07, 2.0); [m.add(cyl((x, -15.4, z), (x, 15.4, z), r, n=28, caps=False), mt, smooth=True) for x, z, r, mt in ((-.62, -3.45, .52, PIPE), (.55, -3.62, .36, RED), (.55, -2.72, .36, PIPE))]
    [m.add(cyl((x, y, z), (x, y + .14, z), r * 1.28, n=28), STEEL) for x, z, r in ((-.62, -3.45, .52), (.55, -3.62, .36), (.55, -2.72, .36)) for y in (-12, -6, -.1, 6, 12)]; [m.add(box(.16, .9, .07, (s * 1.44, y, -4.40)), AMBER if s < 0 else COOL) for s in (-1, 1) for y in np.arange(-14.0, 14.1, 1.6)]; [m.add(sphere(.13, 8, 6, (-1.45, y, -2.0)), REDL, smooth=True) for y in np.arange(-14, 14.1, 3.5)]
    [m.add(box(.5, .5, 9.0, (x, s * 14.8, -8.5)), YEL) for s in (-1, 1) for x in (-1.35, 1.35)]; m.add(box(.05, 26.0, .5, (-1.46, 0, -4.05)), STRIPE); return m


def bridge(half):
    """the real streets above: beams, lamps, a bright edge"""
    m = MB(); w = half; m.add(box(2 * w, 2 * LIP + 2, .30, (0, 0, -.32)), CONC); [m.add(box(.55, 2 * LIP + 8.6, .95, (x, 0, -.92)), CONC) for x in np.arange(-w + .4, w, 2.1)]; [m.add(box(2 * w - 1, .30, .55, (0, y, -.80)), CONC) for y in np.arange(-10, 10.1, 4.0)]
    for s in (-1, 1): m.add(loft([[(s * (w + .05), y, -1.45), (s * (w + .28), y, -.3), (s * (w + .20), y, 1.05), (s * (w - .06), y, 1.05), (s * (w - .06), y, -1.45)][::s] for y in (-LIP - .1, LIP + .1)]), PANEL); m.add(box(.06, 2 * LIP, .08, (s * (w + .27), 0, -1.28)), CYAN if s < 0 else TUBE); m.add(box(.05, 2 * LIP, .05, (s * (w + .24), 0, .98)), SIGNA); [m.add(cyl((s * (w + .08), y, 1.05), (s * (w + .08), y, 1.65), .022, n=6), STEEL) for y in np.arange(-10.5, 10.6, 1.5)]; m.add(cyl((s * (w + .08), -LIP, 1.62), (s * (w + .08), LIP, 1.62), .028, n=6), STEEL); [m.add(box(.05, .9, .42, (s * (w + .30), y, -.55)), WHITE) for y in np.arange(-9.9, 10, 1.1)]
    [m.add(box(1.3, .18, .05, (x, y, -1.42)), WINDOW) for x in np.arange(-w + 1.5, w, 2.1) for y in (-8, -4, 0, 4, 8)]; [m.add(cyl((x, y, .1), (x, y, 7.0), .07, .045, 8), DARK) or m.add(box(.8, .28, .08, (x + .3, y, 7.0)), DARK) or m.add(box(.7, .22, .03, (x + .3, y, 6.95)), WARM) for x in (-w + .8,) for y in (-7.5, 0, 7.5)]; return m


def ring(k):
    """a ring of light big enough to fly through"""
    m = MB(); R_, n = RING_R, 72; q = np.linspace(0, 2 * pi, n, endpoint=False); C = lambda r, x: np.c_[np.full(n, x), np.cos(q) * r, np.sin(q) * r + RING_Z]
    [m.add(tube(C(r, x), .055, 6, close=True), STEEL, smooth=True) for r, x in ((R_ + .10, -.45), (R_ + .10, .45), (R_ + .72, 0))]
    for i in range(0, n, 2): a, b, c = C(R_ + .10, -.45)[i], C(R_ + .10, .45)[i], C(R_ + .72, 0)[(i + 1) % n]; m.add(cyl(a, c, .022, n=4, caps=False), STEEL); m.add(cyl(b, c, .022, n=4, caps=False), STEEL); m.add(cyl(a, b, .022, n=4, caps=False), STEEL)
    for i in range(24):      # tubes of light, blue and gold in turn
        t = np.linspace(i, i + .84, 7) * 2 * pi / 24; r = R_ + .02; mt = (NGOLD, NBLUE)[(i // 2 + k) % 2]; [m.add(tube(np.c_[np.full(7, x), np.cos(t) * r, np.sin(t) * r + RING_Z], .035, 6), mt, smooth=True) for x in (-.5, .5)]
    m.many(sphere(.045, 6, 4), np.array([T(-.52, math.cos(a) * (R_ + .72), math.sin(a) * (R_ + .72) + RING_Z) for a in np.arange(144) * 2 * pi / 144]), COOL); m.many(sphere(.03, 6, 4), np.array([T(x, math.cos(a) * (R_ + .36), math.sin(a) * (R_ + .36) + RING_Z) for a in np.arange(180) * 2 * pi / 180 for x in (-.35,)]), AMBER)
    for a in (pi * .16, pi * .84, pi * 1.16, pi * 1.84): y, z = math.cos(a), math.sin(a); s = (WALL - .4) / abs(y); [m.add(cyl((x, y * (R_ + .7), z * (R_ + .7) + RING_Z), (x * .4, y * s, max(z * s * .72 + RING_Z, DEEP + .6)), .05, n=8), STEEL) for x in (-.45, .45)]
    [m.add(cyl((0, s * 2.2, RING_Z + R_ + .5), (0, s * 3.6, -1.0), .02, n=4), CABLE) for s in (-1, 1)] if RING_Z + R_ < -1.2 else None; return m


def footbridge():
    """glass bridge low above the road, lit from inside"""
    m = MB(); z = -9.9; m.add(box(2.3, 30.6, .10, (0, 0, z)), GLASS); [m.add(box(.12, 30.6, .30, (s * 1.12, 0, z - .14)), STEEL) for s in (-1, 1)]; [m.add(box(2.2, .08, .16, (0, y, z - .12)), STEEL) for y in np.arange(-15, 15.1, 1.25)]; [m.add(box(1.7, .55, .03, (0, y, z - .06)), TUBE) for y in np.arange(-14.4, 14.5, 1.25)]
    for s in (-1, 1): m.add(cyl((s * 1.12, -15.3, z + 1.08), (s * 1.12, 15.3, z + 1.08), .035, n=8), STEEL, smooth=True); m.add(box(.03, 30.6, .03, (s * 1.12, 0, z + 1.02)), NGOLD); [m.add(box(.015, 1.38, .88, (s * 1.12, y, z + .55)), GLASS) for y in np.arange(-14.6, 14.7, 1.5)]; [m.add(box(.05, .05, 1.05, (s * 1.12, y, z + .55)), STEEL) for y in np.arange(-15.3, 15.4, 1.5)]
    return m


def gate():
    """the begin of the trench: two towers with bars of light and a striped edge; the end: the mouth of a tunnel"""
    m = MB()
    for s in (-1, 1):
        y = s * 13.1; m.add(box(2.6, 2.6, 29.0, (3.0, y, 1.5)), PANEL); [m.add(box(2.75, 2.75, .22, (3.0, y, z)), DARK) for z in np.arange(-11.5, 16.0, 1.9)]; [m.add(box(.10, .16, 1.45, (3.0 + dx, y - s * 1.34, z)), NGOLD if i % 3 else TUBE) for i, z in enumerate(np.arange(-10.6, 15.0, 1.9)) for dx in (-.9, 0, .9)]; [m.add(box(.10, 1.7, .16, (1.66, y, z)), SIGNA if i % 2 else TUBE) for i, z in enumerate(np.arange(-10.6, 15.0, 1.9))]; m.add(box(3.0, 3.0, .5, (3.0, y, 16.2)), DARK); m.add(cyl((3.0, y, 16.4), (3.0, y, 21.0), .06, .03, 8), STEEL); m.add(sphere(.24, 10, 8, (3.0, y, 21.1)), REDL, smooth=True); [m.add(box(.14, .14, 24.0, (1.6 + a, y - s * (1.3 if b else -1.3), 2.0)), STEEL) for a in (0, 2.8) for b in (0, 1)]
    m.add(box(1.0, 2 * LIP + 1, 1.5, (-.3, 0, .15)), CONC); m.add(box(.06, 2 * LIP, .75, (.24, 0, .35)), STRIPE); m.add(box(.06, 2 * LIP, .75, (-.84, 0, .55)), STRIPE); m.add(box(1.1, 2 * LIP + 1, .10, (-.3, 0, .95)), RED); m.add(box(.08, 2 * LIP, .08, (.28, 0, -.35)), WARM)
    for x, s in ((.0, 1), (X1 - 72.0, -1)):      # portal walls with two mouths, lamps in the tunnel behind
        m.add(box(.8, 31.0, 4.4, (x - s * .3, 0, -2.4)), CONC); m.add(box(.8, 1.4, 8.5, (x - s * .3, 0, -8.8)), CONC); [m.add(box(.10, 13.2, .12, (x + s * .14, t * 7.9, -4.75)), AMBER) for t in (-1, 1)]; [m.add(box(.10, .12, 8.0, (x + s * .14, t * y, -8.9)), AMBER) for t in (-1, 1) for y in (.95, 14.8)]
        for q in np.arange(4, 66, 6.0): [m.add(box(2.4, .22, .06, (x - s * q, y, -5.2)), WARM) for y in (-11, -5, 5, 11)]
        m.add(box(68.0, 31.0, .3, (x - s * 34.0, 0, -5.0)), CONC)
    return m


# ---------------------------------------------------------------------------------------------------- steam, drones, traffic
def steam_mat():
    """soft clouds of steam from the shafts in the road, lit blue from the side and gold from below"""
    def f(nt):
        g = nt.node('ShaderNodeNewGeometry'); p = g.outputs['Position']; o = nt.sep(nt.node('ShaderNodeTexCoord').outputs['Object']); face = nt.math('ABSOLUTE', nt.vmath('DOT_PRODUCT', g.outputs['Normal'], g.outputs['Incoming'])); t = now(nt); n = nt.noise(nt.vmath('SUBTRACT', p, nt.vmath('SCALE', (0, 0, 1.0), scale=nt.mul(t, 2.4))), .42, 6, .60); near = nt.maprange(nt.node('ShaderNodeCameraData').outputs['View Distance'], 1.0, 9.0, 0, 1, 'SMOOTHSTEP'); a = nt.mul(nt.mul(nt.maprange(face, .10, .95, 0, 1, 'SMOOTHSTEP'), nt.maprange(n, .36, .66, 0, 1, 'SMOOTHSTEP')), nt.mul(near, .46)); up = nt.maprange(o[2], -12.0, -1.0); c = nt.mix(up, (.46, .30, .17), (.17, .24, .36)); return nt.mixsh(a, nt.node('ShaderNodeBsdfTransparent').outputs[0], nt.emission(nt.vmath('SCALE', c, scale=nt.maprange(n, .3, .7, .55, 1.25)), 1.0))
    m = tick(mat('Trench Steam', f)); m.cycles.emission_sampling = 'NONE'; return m


def steam(C):
    r = np.random.default_rng(8); m = MB()
    for x0, y0, k in ((STEAM - 5, 5.0, 9), (STEAM + 3, -4.0, 10), (STEAM + 10, 1.5, 9), (300, 12.5, 4), (560, -12.5, 4), (905, 12.0, 4)):
        for i in range(k): h = i / max(k - 1, 1); q = 1.3 + 3.2 * h + r.uniform(0, .8); v, f = sphere(1.0, 20, 14); m.add((v * (q * r.uniform(1.0, 1.7), q, q * .85) + (x0 + r.normal(0, 1.6 + 2 * h), y0 + r.normal(0, 1.0 + 2.4 * h), DEEP + .5 + 10.5 * h), f), 0, smooth=True)
    o = put(m.obj('Trench Steam', [steam_mat()], C)); o.visible_shadow = o.visible_diffuse = False; o['nokeep'] = 1
    g = MB(); [g.add(box(1.8, 1.2, .04, (x, y, DEEP + .03)), 0) for x, y in ((STEAM - 5, 5.0), (STEAM + 3, -4.3), (STEAM + 10, 5.2))]; put(g.obj('Steam Shafts', [bpy.data.materials['Trench Dark']], C))


def drone():
    """racing drone, 2.2 m across, nose towards +x: dark carbon, white eyes, two blue jets behind"""
    m = MB(); m.add(loft([[(x, -w, z0), (x, w, z0), (x, w * .7, z1), (x, -w * .7, z1)] for x, w, z0, z1 in ((-.34, .06, -.05, .05), (-.15, .11, -.07, .09), (.18, .10, -.07, .08), (.36, .035, -.04, .02))]), 0)
    for sx in (-1, 1):
        for sy in (-1, 1): c = np.array([sx * .36, sy * .40, .02]); m.add(tube([(sx * .10, sy * .06, 0), c], [.030, .020], 6), 0); m.add(cyl(c - (0, 0, .03), c + (0, 0, .07), .040, n=12), 1); m.add(lathe([(.02, .075), (.235, .080)], 28), 2, T(*c)); m.add(tube([(c[0] + math.cos(a) * .25, c[1] + math.sin(a) * .25, .05) for a in np.linspace(0, 2 * pi, 24, endpoint=False)], .010, 5, close=True), 0); m.add(sphere(.022, 6, 4, c + (0, sy * .25, .04)), 3 if sx > 0 else 4)
    [m.add(sphere(.030, 8, 6, (.35, y, -.01)), 3) for y in (-.03, .03)]; [m.add(cyl((-.44, y, 0), (-.20, y, 0), .062, .075, 14), 0, smooth=False) or m.add(cyl((-.452, y, 0), (-.442, y, 0), .050, n=14), 5) for y in (-.17, .17)]; m.add(box(.30, .02, .16, (-.22, 0, .15)), 0); m.add(box(.02, .52, .012, (-.36, 0, .055)), 5); return m


def streak_mat():
    def f(nt): x = nt.sep(nt.node('ShaderNodeTexCoord').outputs['Object'])[0]; q = nt.maprange(x, -2.3, -.45, 0, 1); return nt.addsh(nt.node('ShaderNodeBsdfTransparent').outputs[0], nt.emission(nt.mix(q, (.04, .16, 1.0), (.42, .80, 1.0)), nt.mul(nt.math('POWER', q, 1.8), 6.5)))
    m = mat('Drone Streak', f); m.cycles.emission_sampling = 'NONE'; return m


DRONES = ((15.0, -3.2, -.5, 0.0), (22.0, 3.4, -1.2, 2.1), (33.0, .4, 1.0, 4.0))      # metres ahead of the camera, to the left, up, phase


def drones(C):
    """three small drones that race through the trench ahead of the camera; they come from behind and leave to the side"""
    T_ = camera.T_(); t = T_['t']; s, o = fp.to_gran(T_['pos'][:, :2]); z = T_['pos'][:, 2]; k = np.where((t > 85.6) & (t < 99.3))[0]; fr = (k + 1).astype(np.float32); M = [mat('Drone Carbon', color=(.020, .022, .026), rough=.28, coat=.6), mat('Drone Motor', color=(.35, .36, .38), rough=.3, metal=.9), mat('Drone Blur', lambda nt: nt.mixsh(.13, nt.node('ShaderNodeBsdfTransparent').outputs[0], nt.bsdf((.05, .05, .06), .3))), emat('Drone White', (.9, .96, 1.0), 60.0, False), emat('Drone Red', (1.0, .04, .03), 40.0, False), emat('Drone Jet', (.16, .48, 1.0), 14.0, False)]; me = drone().mesh('Drone', M); q = MB(); [q.add(cyl((-.45, y, 0), (-2.3, y * 1.08, 0), .040, .005, 8, caps=False), 0) for y in (-.17, .17)]; sm = q.mesh('Drone Streaks', [streak_mat()])
    for i, (ahead, y, h, ph) in enumerate(DRONES):
        tt = t[k]; come = camera.ease((tt - 86.3 - .25 * i) / 2.2); go = camera.ease((tt - 97.6 - .15 * i) / 1.8); a = -9.0 + (ahead + 9.0) * come + 60.0 * go; S = np.interp(tt + a / 68.0, t, s) - 0 * a; Y = np.interp(tt + a / 68.0, t, o) * .7 + y * (1 + .25 * np.sin(1.3 * tt + ph)) + 1.3 * np.sin(1.9 * tt + ph) * come; Z = np.interp(tt + a / 68.0, t, z) * .6 - 6.4 * .4 + h + .7 * np.sin(2.3 * tt + 1.7 * ph) * come; Z = np.where(tt > 97.6, Z * (1 - go) + np.minimum(Z, -5.4 - .8 * i) * go, Z); P = np.c_[S, Y, Z]; V = np.gradient(P, 1 / camera.FPS, axis=0); A = np.gradient(V[:, 1], 1 / camera.FPS); yaw = np.arctan2(V[:, 1], V[:, 0]); bank = -np.clip(np.arctan2(A, 9.81) * .8, -1.1, 1.1)
        for n, d in (('Drone', me), ('Drone Streak', sm)): ob = bpy.data.objects.new(f'{n} {i}', d); C.objects.link(ob); camera.key(ob, 'location', world(P), fr); camera.key(ob, 'rotation_euler', np.c_[bank, np.full(len(k), .16), yaw + YW], fr); ob.scale = (2.0,) * 3; ob['nokeep'] = 1; n == 'Drone Streak' and (setattr(ob, 'visible_shadow', False), setattr(ob, 'visible_diffuse', False))


def traffic(C):
    """six lanes of cars and two trams; positions are a formula of time (movers.straight)"""
    import traffic as TR; r = np.random.default_rng(404); lib = bpy.data.collections.get('LIB vehicles'); T0 = 92.0; P_, Y_, V_, K_ = [], [], [], []; names = TR.NAMES; t1 = 121.0
    if lib is None: return 0
    for i, y in enumerate([-a for a in LANES] + list(LANES)):
        d = 1 if y < 0 else -1; v = (24.0, 27.0, 30.0)[2 - i % 3] if y < 0 else (30.0, 27.0, 24.0)[i % 3]; x = X0 - 260.0
        while x < X1 + 260.0: x += r.uniform(17, 46) * (1.0 if i % 3 else .85); P_.append((x, y + r.normal(0, .12), DEEP + .02)); Y_.append(YW + (0 if d > 0 else pi)); V_.append(v * r.uniform(.97, 1.03)); K_.append(int(r.choice([0, 1, 2, 3, 4, 5, 8, 9], p=[.20, .19, .19, .16, .06, .10, .05, .05])))
    P_ = np.array(P_); W = world(P_); tab = movers.table('Trench Table', movers.straight(W, np.array(Y_), np.array(V_), t1, np.full(len(W), T0)), C); g = np.arange(len(W)); movers.mover('Trench Traffic', lib, tab, t1, g, C, idx=K_, rnd=r.random(len(W))); ax = {}
    LB = lib_coll('LIB trench beams'); pool = mat('Trench Headlight Pool', lambda nt: (lambda p: nt.addsh(nt.emission((1.0, .94, .82), nt.mul(nt.mul(nt.maprange(p[0], .2, 15.0, 1, 0, 'SMOOTHERSTEP'), nt.maprange(nt.math('ABSOLUTE', p[1]), .3, 2.1, 1, 0, 'SMOOTHERSTEP')), .30)), nt.node('ShaderNodeBsdfTransparent').outputs[0]))(nt.sep(nt.node('ShaderNodeTexCoord').outputs['Object']))); pool.cycles.emission_sampling = 'NONE'; glow = mat('Trench Taillight Pool', lambda nt: (lambda p: nt.addsh(nt.emission((1.0, .05, .02), nt.mul(nt.mul(nt.maprange(p[0], -.1, -4.5, 1, 0, 'SMOOTHERSTEP'), nt.maprange(nt.math('ABSOLUTE', p[1]), .3, 1.3, 1, 0, 'SMOOTHERSTEP')), .22)), nt.node('ShaderNodeBsdfTransparent').outputs[0]))(nt.sep(nt.node('ShaderNodeTexCoord').outputs['Object']))); glow.cycles.emission_sampling = 'NONE'
    b = MB(); b.add((np.array([[0, -2.2, .0], [15, -2.2, .0], [15, 2.2, .0], [0, 2.2, .0]]), np.array([[0, 1, 2, 3]])), 0); b.add((np.array([[-4.6, -1.4, .0], [0, -1.4, .0], [0, 1.4, .0], [-4.6, 1.4, .0]]), np.array([[0, 1, 2, 3]])), 1); lib_obj(LB, 'b0beam', b, [pool, glow]); movers.mover('Trench Beams', LB, tab, t1, g, C, offs=[(0, 0, .035)] * len(g)); return len(g)


def trams(C):
    me = bpy.data.meshes.get('Tram Body')
    if me is None: import details as D; me = D.tram_body()[0].mesh('Tram Body', D.tram_mats())
    for i, (y, d, x, t0, v) in enumerate(((TRACK[1], 1, 556.0, 93.5, 23.0), (TRACK[0], -1, 890.0, 97.4, 21.0), (TRACK[0], -1, 372.0, 90.0, 21.0), (TRACK[1], 1, 172.0, 87.4, 23.0))):
        ob = bpy.data.objects.new(f'Trench Tram {i}', me); C.objects.link(ob); T1 = (camera.FRAMES - 1) / camera.FPS; camera.key(ob, 'location', world([(x - d * v * t0, y, DEEP + .10), (x + d * v * (T1 - t0), y, DEEP + .10)]), np.array([1, camera.FRAMES], np.float32)); ob.rotation_euler = (0, 0, YW + (0 if d > 0 else pi))
        for x_ in (-10.5, 0, 10.5): l = light(f'Trench Tram Light {i}{x_}', 'POINT', (x_, 0, 2.45), 40, (.95, .98, 1.0), .25, C); l.parent = ob


def fans(C):
    """the rotors turn"""
    m = MB(); m.add(sphere(.30, 14, 10), 1, smooth=True); n = 7
    for b in range(9):
        a = b * 2 * pi / 9; V = []
        for s in np.linspace(0, 1, n): rad = .26 + 1.55 * s; ch = .30 + .26 * math.sin(pi * min(.25 + .62 * s, 1)); pit = math.radians(54 - 30 * s); lag = .24 * s ** 1.5; e = np.array([math.cos(a + lag), 0, math.sin(a + lag)]); g = np.array([-math.sin(a + lag), 0, math.cos(a + lag)]); V.append([e * rad + g * ch * u * math.cos(pit) + np.array([0, 1, 0]) * ch * u * math.sin(pit) for u in np.linspace(-.5, .5, 5)])
        V = np.array(V); i, j = np.meshgrid(np.arange(n - 1), np.arange(4), indexing='ij'); f = np.stack([i * 5 + j, i * 5 + j + 1, (i + 1) * 5 + j + 1, (i + 1) * 5 + j], -1).reshape(-1, 4); m.add((V.reshape(-1, 3), f), 0, smooth=True)
    return m.mesh('Trench Rotor', [bpy.data.materials['Trench Steel'], bpy.data.materials['Trench Dark']])


def roof_tiles():
    """pieces of 13 x 9 metres: solar panels, skylights, machines with fans, ducts, cooling towers"""
    out = []; SOL = STRIPE + 7
    def solar(m, x, y, n=6):
        a = .24; [m.add(box(1.04, 1.86, .035, (0, 0, 0)), SOL, T(x + (i - (n - 1) / 2) * 1.09, y, .62) @ R('x', a)) for i in range(n)]; [m.add(box(n * 1.09, .05, .05, (x, y + q * math.cos(a), .58 + q * math.sin(a))), STEEL) for q in (-.62, .62)]; [m.add(box(.05, .05, h, (x + s * n * .5, y + q, h / 2)), STEEL) for s in (-1, 0, 1) for q, h in ((-.62, .42), (.62, .72))]
    def unit(m, x, y):
        m.add(box(3.4, 2.1, 1.75, (x, y, 1.1)), WHITE); m.add(box(3.5, 2.2, .14, (x, y, .16)), DARK); [m.add(box(3.0, .03, .05, (x, y + s * 1.065, .5 + .13 * i)), DARK) for i in range(9) for s in (-1, 1)]
        for dx in (-.85, .85): m.add(lathe([(.66, 0), (.72, .22), (.62, .24)], 24), DARK, T(x + dx, y, 1.98), smooth=True); [m.add(box(1.15, .16, .02), STEEL, T(x + dx, y, 2.08) @ R('z', a) @ R('x', .4)) for a in np.arange(3) * pi / 3]; [m.add(tube([(x + dx + math.cos(a) * r, y + math.sin(a) * r, 2.22) for a in np.arange(20) * pi / 10], .010, 4, close=True), STEEL) for r in (.2, .4, .6)]
        m.add(box(.10, .02, .10, (x + 1.3, y - 1.075, 1.6)), GREEN); m.add(box(.08, .02, .08, (x + 1.1, y - 1.075, 1.6)), REDL)
    def duct(m, pts, w=.75, h=.55): [m.add(box(abs(b[0] - a[0]) + w, abs(b[1] - a[1]) + w, h, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, .75)), STEEL) for a, b in zip(pts[:-1], pts[1:])]; [m.add(box(w + .12 if abs(b[1] - a[1]) > .1 else .06, .06 if abs(b[1] - a[1]) > .1 else w + .12, h + .12, (a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f, .75)), PIPE) for a, b in zip(pts[:-1], pts[1:]) for f in np.linspace(0, 1, 6)]; [m.add(box(.08, w, .5, (a[0], a[1], .25)), DARK) for a in pts]
    def lamp(m, x, y): m.add(cyl((x, y, 0), (x, y, .85), .05, n=8), DARK); m.add(cyl((x, y, .85), (x, y, .97), .07, n=10), WARM)
    m = MB(); [solar(m, x, y) for x in (-3.3, 3.3) for y in (-3.2, -.5, 2.2)]; lamp(m, -6.3, 4.1); out.append(m)
    m = MB(); [solar(m, x, y) for x in (-3.3, 3.3) for y in (-3.4, -.8)]; duct(m, [(-6, 2.6), (3.0, 2.6), (3.0, 4.2)]); lamp(m, 6.2, 3.8); out.append(m)
    m = MB(); [m.add((np.array([(-5.6, y - 1.0, .35), (5.6, y - 1.0, .35), (5.6, y, 1.25), (-5.6, y, 1.25), (5.6, y + 1.0, .35), (-5.6, y + 1.0, .35)]), np.array([[0, 1, 2, 3], [3, 2, 4, 5]])), HALL) for y in (-2.4, 2.4)]
    for y in (-2.4, 2.4): [m.add(cyl((x, y + s * 1.0, .37), (x, y, 1.27), .045, n=5), DARK) for x in np.arange(-5.6, 5.7, 1.12) for s in (-1, 1)]; m.add(box(11.4, 2.2, .36, (0, y, .18)), WHITE); m.add(cyl((-5.6, y, 1.27), (5.6, y, 1.27), .06, n=6), DARK)
    lamp(m, 0, 0); out.append(m)
    m = MB(); [unit(m, x, y) for x, y in ((-4.0, -2.2), (.4, -2.2), (4.4, 2.3))]; duct(m, [(-4.0, -.9), (-4.0, 2.4), (2.4, 2.4)]); lamp(m, 5.8, -3.8); out.append(m)
    m = MB()
    for x in (-3.4, 1.6): m.add(lathe([(1.55, .2), (1.5, 2.4), (1.2, 2.8), (1.25, 3.0)], 28), WHITE, T(x, -1.2, 0), smooth=True); m.add(cyl((x, -1.2, 2.82), (x, -1.2, 2.86), 1.1, n=24), DARK); [m.add(box(2.0, .22, .02), STEEL, T(x, -1.2, 2.93) @ R('z', a) @ R('x', .4)) for a in np.arange(3) * pi / 3]; [m.add(cyl((x + s * .5, .3, .6), (x + s * .5, 4.2, .6), .14, n=12), (RED, PIPE)[s > 0], smooth=True) for s in (-1, 1)]
    m.add(cyl((-6.2, 3.2, .6), (6.2, 3.2, .6), .20, n=14), PIPE, smooth=True); m.add(cyl((5.2, -2.6, 0), (5.2, -2.6, 9.0), .09, .04, 8), STEEL); [m.add(box(1.3, .05, .05, (5.2, -2.6, z)), STEEL) for z in (6.0, 7.0, 8.0)]; m.add(sphere(.16, 10, 8, (5.2, -2.6, 9.1)), REDL, smooth=True); m.add(lathe([(.1, .0), (.6, .16), (.85, .45)], 20), WHITE, T(5.2, -2.9, 5.0) @ R('x', 1.2), smooth=True); lamp(m, -6.0, -3.8); out.append(m); return out


def roofs(C, M):
    import rasters, shapely; b = rasters.load('buildings'); co, ro, po = b['co'].astype(float), b['ro'], b['po']; r = np.random.default_rng(61); sol = mat('Solar Cells', lambda nt: (lambda p: nt.bsdf(nt.mix(nt.math('MAXIMUM', nt.gt(nt.fract(nt.mul(p[0], 6.0)), .94), nt.gt(nt.fract(nt.mul(p[1], 6.0)), .94)), (.006, .012, .040), (.20, .22, .26)), .09, spec=.8, emit=(.010, .020, .055), estr=.5))(nt.sep(nt.node('ShaderNodeTexCoord').outputs['Object']))); LR = lib_coll('LIB roof tiles'); [lib_obj(LR, f'r{i}', m, M + [sol]) for i, m in enumerate(roof_tiles())]; near = np.where(b['dist'] < 200)[0]; G = {int(i): shapely.Polygon(co[ro[po[i]]:ro[po[i] + 1]]).buffer(0) for i in near}; pos, idx, yaw = [], [], []; e = MB()
    for q in fp.ROOFS:
        i = min(G, key=lambda k: G[k].distance(shapely.Point(fp.gran(*q)))); g = G[i]; z = float(b['top'][i]) + .02; P_ = np.asarray(g.exterior.coords)[:-1]; s, o = fp.to_gran(P_); L_ = shapely.Polygon(np.c_[s, o]).buffer(0); inn = L_.buffer(-1.2); x0, y0, x1, y1 = L_.bounds
        for x in np.arange(x0 + 7.5, x1 - 5, 14.0):
            for y in np.arange(y0 + 5.5, y1 - 4, 10.0):
                if inn.contains(shapely.box(x - 6.6, y - 4.6, x + 6.6, y + 4.6)): pos.append((x, y, z)); idx.append(int(r.choice(5, p=[.34, .20, .20, .15, .11]))); yaw.append(0.0 if r.random() < .5 else pi)
        for ring_, h, mt, rr in ((L_.buffer(-.25), .95, STEEL, .03), (L_.buffer(-.30), .30, TUBE, .025)): c = np.asarray(shapely.segmentize(ring_.exterior if ring_.geom_type == 'Polygon' else max(ring_.geoms, key=lambda a: a.area).exterior, 8.0).coords)[:-1]; e.add(tube(np.c_[c, np.full(len(c), z + h)], rr, 4, close=True), mt); mt == STEEL and [e.add(cyl((x, y, z), (x, y, z + .95), .022, n=4), STEEL) for x, y in c]
    put(scatter('Trench Roof Tiles', LR, pos, idx, yaw, 1.0, C)); put(e.obj('Trench Roof Edges', M, C)); print('roof tiles', len(pos))


def build(C, lib=None):
    M = materials(); r = np.random.default_rng(19); LW = lib_coll('LIB trench walls'); kinds = ['doors', 'boxes', 'fans', 'hall', 'rooms', 'doors', 'boxes']; faces = 0
    for i, k in enumerate(kinds): b = bay(k, 100 + i); faces += b.faces; lib_obj(LW, f'w{i}_{k}', b, M)
    LD = lib_coll('LIB trench decks'); lib_obj(LD, 'd0', deck(), M); lib_obj(LD, 'd1mast', mast(), M); xs = np.arange(X0 - 2, X1, L); n = len(xs); seq = [int(q) for q in r.permutation(np.resize(np.arange(len(kinds)), 2 * n))]; [seq.__setitem__(i, (seq[i] + 1) % len(kinds)) for i in range(1, 2 * n) if seq[i] == seq[i - 1]]
    left = [(x, WALL, 0) for x in xs]; right = [(x + L, -WALL, 0) for x in xs]; put(scatter('Trench Walls', LW, left + right, seq, [0.0] * n + [pi] * n, 1.0, C, rnd=r.random(2 * n)))
    xd = np.arange(0, 1158, L); k = len(xd); put(scatter('Trench Decks', LD, [(x, WALL, 0) for x in xd] + [(x + L, -WALL, 0) for x in xd], 0, [0.0] * k + [pi] * k, 1.0, C)); xm = np.arange(18, 1150, 36.0); put(scatter('Trench Masts', LD, [(x, LIP + .05, 0) for x in xm] + [(x + 18, -LIP - .05, 0) for x in xm], 1, [0.0] * len(xm) + [pi] * len(xm), 1.0, C))
    f = MB(); f.add(box(X1 - X0, 2 * WALL, .2, ((X0 + X1) / 2, 0, DEEP - .1)), FLOOR); [f.add(box(X1 - X0, .07, .10, ((X0 + X1) / 2, y + s * .7175, DEEP + .06)), STEEL) for y in TRACK for s in (-1, 1)]; [f.add(box(X1 - X0, .09, .07, ((X0 + X1) / 2, y + s * 1.42, DEEP + .05)), CYAN) for y in TRACK for s in (-1, 1)]
    for s in (-1, 1): f.add(loft([[(x, s * 4.05, DEEP), (x, s * 4.18, DEEP + .72), (x, s * 4.34, DEEP + .72), (x, s * 4.47, DEEP)][::s] for x in (X0, X1)]), CONC); f.many(box(.10, .03, .16), np.array([T(x, s * 4.26, DEEP + .82) for x in np.arange(X0, X1, 4.0)]), AMBER if s < 0 else REDL)
    f.many(box(.26, 2.5, .14), np.array([T(x, y, DEEP + .0) for x in np.arange(X0, X1, .75) for y in TRACK]), CONC); put(f.obj('Trench Floor', M, C)); put(gate().obj('Trench Gate', M, C))
    for i, x in enumerate(GANTRY): o = put(gantry(('80', '65', '75')[i]).obj(f'Trench Gantry {i}', M, C)); o.location = (*fp.gran(x, 0), 0)
    for i, x in enumerate(TRUSS): o = put(pipe_bridge().obj(f'Trench Pipe Bridge {i}', M, C)); o.location = (*fp.gran(x, 0), 0)
    for i, (x, w) in enumerate(fp.BRIDGES): o = put(bridge(w).obj(f'Trench Bridge {i}', M, C)); o.location = (*fp.gran(x, 0), 0)
    for i, x in enumerate(RINGS): o = put(ring(i).obj(f'Trench Ring {i}', M, C)); o.location = (*fp.gran(x, 0), 0)
    o = put(footbridge().obj('Trench Footbridge', M, C)); o.location = (*fp.gran(WALK, 0), 0)
    rm = fans(C); t0, t1 = 80.0, 104.0      # rotors behind the grilles of the fan walls
    for i, q in enumerate(seq):
        if kinds[q] != 'fans' or i % 2 == 0 and False: continue
        x0 = xs[i % n]; s = 1 if i < n else -1
        if not 0 < x0 < 960: continue
        for xx in (3.4, 8.6): o = bpy.data.objects.new(f'Trench Rotor {i}{xx}', rm); C.objects.link(o); o.location = world([(x0 + (xx if s > 0 else L - xx), s * (WALL - .35), -9.9)])[0]; w = (9.0 + 4 * r.random()) * (1 if r.random() < .5 else -1); o.rotation_mode = 'YXZ'; camera.key(o, 'rotation_euler', np.array([[0, 0, YW + (0 if s > 0 else pi)], [0, w * (t1 - t0), YW + (0 if s > 0 else pi)]]), np.array([t0 * 24, t1 * 24], np.float32))
    # real light: long cold tubes below both edges, warm lamps at the gates, colour from the rings
    for i, x in enumerate(np.arange(12, 1000, 36.0)):
        for s in (-1, 1): l = light(f'Trench Tube {i}{s}', 'AREA', world([(x + (9 if s > 0 else -9), s * 11.8, -1.5)])[0], 210, (.62, .80, 1.0) if (i + (s > 0)) % 3 else (1.0, .66, .36), 15.0, C, (s * -.42, 0, YW)); l.data.shape = 'RECTANGLE'; l.data.size_y = .30
    for x, _ in fp.BRIDGES: [light(f'Trench Bridge Light {x:.0f}{y}', 'POINT', world([(x, y, -2.1)])[0], 260, kelvin(2700), .5, C) for y in (-6, 6)]
    for i, x in enumerate(RINGS): [light(f'Trench Ring Light {i}{k}', 'POINT', world([(x, math.cos(a) * (RING_R - .5), math.sin(a) * (RING_R - .5) + RING_Z)])[0], 240, c, .6, C) for k, (a, c) in enumerate(((0.6, (1.0, .60, .24)), (2.5, (.12, .32, 1.0)), (4.2, (1.0, .60, .24)), (5.4, (.12, .32, 1.0))))]
    for s in (-1, 1): light(f'Trench Gate Light {s}', 'POINT', world([(5.5, s * 10.6, 3.0)])[0], 900, kelvin(2900), .8, C)
    [light(f'Trench Steam Light {i}', 'POINT', world([(x, y, z)])[0], 420, c, 1.0, C) for i, (x, y, z, c) in enumerate(((STEAM, 8, -11.5, (1.0, .6, .28)), (STEAM + 6, -9, -10, (.3, .55, 1.0))))]
    steam(C); drones(C); cars = traffic(C); trams(C); roofs(C, M)
    if lib:      # people on the footbridge and on the galleries
        import alive; q = np.array([(WALK + r.uniform(-.7, .7), y + r.normal(0, .3), -9.85, r.uniform(0, 6.28)) for y in np.arange(-12, 12.1, 2.1)] + [(x + r.uniform(-3, 3), s * (WALL - .62), -7.28, r.uniform(0, 6.28)) for x in np.arange(60, 940, 21.0) for s in (-1, 1) if r.random() < .55]); m = len(q); put(scatter('Trench People', lib['stand'], q[:, :3], alive.pick(r.choice([0, 1, 2, 3, 7, 12, 14, 15, 18], m), alive.NS, 31), q[:, 3], r.uniform(.95, 1.05, m), C, rnd=r.random(m)))
    print('trench', len(C.all_objects), 'objects', faces, 'faces in the walls', 2 * n, 'pieces', cars, 'cars'); return C


if __name__ == '__main__':
    import city, crowd as CR, mats as MT, look, time, vehicles as V, people as P, traffic as TR; t = time.time(); reset(); s = bpy.context.scene
    LB = lib_coll('LIB vehicles'); VM = V.mats(); bodies = dict(V.cars()); bodies['bus12'] = V.bus(12.0, 'H12', 'Gornal'); bodies['bus18'] = V.bus(18, 'V19', 'Pl. Alfons Comín', True); ch = [P.Char({**P.WALKERS[i], 'acc': ('helmet',)}) for i in range(len(P.WALKERS))]; rd = V.riders(ch); [lib_obj(LB, f'v{i:02d}_{n}', bodies[n][0] if n in bodies else rd[n], VM + P.mats()) for i, n in enumerate(TR.NAMES)]
    build(coll('TRENCH')); city.sky(s); MT.add_fog(); camera.bake(s, coll('CAM')); s.frame_end = camera.FRAMES; look.cycles(s, 32, (1280, 720), mblur=True); look.compositor(s); camera.key(s, 'view_settings.exposure', camera.T_()['exposure'][:, None], np.arange(1, camera.FRAMES + 1, dtype=np.float32), single=True); save(f'{CACHE}/trench.blend'); print(round(time.time() - t, 1), 's')
