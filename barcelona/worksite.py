"""Night works on the middle strip of Passeig de Sant Joan: a new main is being welded while the city drives past on both sides.
The camera flies along the pipe at 2.6 m, past the welder, through the sparks of the grinder and under the pipe bridge.
Local frame: x = metres up the boulevard from u = 262, y = metres to the left of its axis, z = up.   python worksite.py  saves cache/worksite.blend for tests."""
import math
import numpy as np, bpy
from kit import *
import camera, flightplan as fp, alive, people as P
from street import glass_mat

pi = math.pi; U0 = 262.0; G0 = .035; PY, PZ, PR = 1.20, 1.05, .50           # axis height and radius of the main pipe
X0, X1 = -54.0, 37.3; WELD = np.array([1.90, 1.06, 1.565]); GRIND = np.array([-19.55, 1.04, 1.60]); DECK = 1.04; DECK2 = .93      # height of the platforms of the welder and of the grinder
STEEL, GALV, RED, COPPER, CONC, YELLOW, RUBBER, ORANGE, WHITE, WOOD, DARK, GLASS, AMBER, LAMP_Y, LAMP_B, BLUE_LED, ORANGE_LED, SCREEN, HANDLE, SAND, GREEN, BLUE, POST = range(23)


def world(p): q = np.atleast_2d(np.asarray(p, float)); w = np.c_[np.array([fp.uv(U0 + a, -b) for a, b in q[:, :2]]), q[:, 2]]; return w if np.ndim(p) > 1 else w[0]


def place(o, p=(0, 0, 0), yaw=0.0): o.location = world(np.asarray(p, float)); o.rotation_euler = (0, 0, camera.A_ANG + yaw); return o


def now(nt): v = nt.node('ShaderNodeValue'); v.name = 'Now'; return v.outputs[0]


def tick(m): camera.key(m.node_tree, 'nodes["Now"].outputs[0].default_value', np.array([[0.0], [(camera.FRAMES - 1) / camera.FPS]]), np.array([1, camera.FRAMES], np.float32), single=True); return m


# ---------------------------------------------------------------------------------------------------- materials
def materials():
    obj = lambda nt: nt.node('ShaderNodeTexCoord').outputs['Object']
    def paint(base, dirt=(.045, .032, .022), rough=.42, metal=.0, k=1.0, rust=.16):      # painted steel: streaks that run down, chipped spots, dust on top
        def f(nt):
            p = obj(nt); s = nt.sep(p); n1 = nt.noise(p, 1.6 * k, 5, .62); n2 = nt.noise(nt.vmath('MULTIPLY', p, (9, 9, .9)), 1.7 * k, 4, .6); n3 = nt.noise(p, 34 * k, 3, .6); up = nt.math('MAXIMUM', nt.sep(nt.node('ShaderNodeNewGeometry').outputs['Normal'])[2], 0.0)
            c = nt.mix(nt.maprange(nt.add(n1, nt.mul(n2, .6)), .62, 1.05), base, nt.mix(.5, base, dirt)); c = nt.mix(nt.mul(nt.mul(up, n1), .45), c, (.20, .17, .13)); chip = nt.maprange(nt.add(n3, nt.mul(n1, .5)), .86 - rust * .2, .92 - rust * .2); c = nt.mix(nt.mul(chip, .85), c, (.16, .055, .02)); return nt.bsdf(c, nt.mixf(n1, rough - .10, rough + .22), metal, nt.bump(nt.add(nt.mul(n3, .4), nt.mul(chip, -.6)), .25, .004), spec=.5, coat=.12)
        return f
    def beacon(nt): r = nt.attr('phase'); f = nt.fract(nt.sub(nt.mul(now(nt), 1.15), r)); on = nt.add(nt.mul(nt.lt(f, .16), 1.0), .06); return nt.emission((1.0, .36, .02), nt.mul(on, 58.0))
    def led(col, e): return lambda nt: nt.emission(col, nt.mul(e, nt.add(.85, nt.mul(.15, nt.math('SINE', nt.mul(nt.add(now(nt), nt.attr('phase')), 9.0))))))
    screen = lambda nt: nt.emission(nt.mix(nt.gt(nt.fract(nt.mul(nt.sep(obj(nt))[0], 23.0)), .55), (.05, .25, .12), (.25, 1.0, .55)), 5.0)
    M = [mat('Site Pipe', paint((.27, .285, .29), rough=.40, metal=.25)), mat('Site Galvanised', lambda nt: nt.bsdf(nt.mix(nt.voronoi(obj(nt), 26.0, out='Color'), (.36, .37, .38), (.50, .51, .52), clamp=True), .36, .85, nt.bump(nt.noise(obj(nt), 60, 2), .12, .002))), mat('Site Red', paint((.50, .035, .022), rust=.10)), mat('Site Copper', lambda nt: nt.bsdf(nt.mix(nt.noise(obj(nt), 5, 5, .65), (.75, .30, .14), (.34, .12, .055)), .24, 1.0)), mat('Site Concrete', lambda nt: nt.bsdf(nt.mix(nt.noise(obj(nt), 7, 6, .7), (.34, .32, .29), (.20, .185, .165)), .92, normal=nt.bump(nt.noise(obj(nt), 40, 5, .7), .5, .006))),
         mat('Site Yellow', paint((.72, .42, .015), k=1.4, rust=.22)), mat('Site Rubber', color=(.013, .013, .014), rough=.55), mat('Site Orange', paint((.78, .16, .012), k=1.2, rust=0)), mat('Site White', lambda nt: nt.bsdf(nt.mix(nt.maprange(nt.noise(obj(nt), 9, 5, .65), .45, .8), (.74, .73, .70), (.34, .32, .29)), .5)), mat('Site Wood', lambda nt: nt.bsdf(nt.mix(nt.noise(nt.vmath('MULTIPLY', obj(nt), (2, 26, 26)), 1.2, 4, .6), (.36, .22, .11), (.17, .095, .045)), .85)), mat('Site Dark', color=(.025, .027, .03), rough=.4, metal=.5), glass_mat(), tick(mat('Site Beacon', beacon)), emat('Site Tube Yellow', (1.0, .70, .18), 42.0, False), emat('Site Tube Blue', (.62, .84, 1.0), 48.0, False), tick(mat('Site Blue', led((.05, .26, 1.0), 95.0))), tick(mat('Site Amber', led((1.0, .34, .03), 80.0))), mat('Site Screen', screen), mat('Site Handle', color=(.55, .02, .015), rough=.3, coat=.5),
         mat('Site Sand', lambda nt: nt.bsdf(nt.mix(nt.noise(obj(nt), 9, 6, .7), (.42, .31, .19), (.24, .165, .095)), .97, normal=nt.bump(nt.noise(obj(nt), 70, 4, .8), .9, .012))), mat('Site Green', paint((.02, .20, .09), k=1.4)), mat('Site Machine Blue', paint((.02, .11, .34), k=1.4)), emat('Site Post Lamp', (1.0, .66, .16), 13.0, False)]
    for m in M:
        if m.name in ('Site Beacon', 'Site Blue', 'Site Amber', 'Site Screen'): m.cycles.emission_sampling = 'NONE'
    return M


# ---------------------------------------------------------------------------------------------------- pipes
def bend(pts, r, k=9):
    """polyline with rounded corners of radius r"""
    p = [np.asarray(q, float) for q in pts]; out = [p[0]]
    for a, b, c in zip(p[:-2], p[1:-1], p[2:]): d0, d1 = (a - b) / np.linalg.norm(a - b), (c - b) / np.linalg.norm(c - b); q = np.linspace(0, 1, k)[:, None]; s, e = b + d0 * r, b + d1 * r; w = .5523; out += list((1 - q) ** 3 * s + 3 * (1 - q) ** 2 * q * (s + (b - s) * w) + 3 * (1 - q) * q ** 2 * (e + (b - e) * w) + q ** 3 * e)
    return np.array(out + [p[-1]])


def frame(c, d):
    """matrix whose z axis points along d, origin at c"""
    d = np.asarray(d, float) / np.linalg.norm(d); t = np.array([0, 0, 1.0]) if abs(d[2]) < .9 else np.array([1.0, 0, 0]); a = np.cross(t, d); a /= np.linalg.norm(a); b = np.cross(d, a); M = np.eye(4); M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = a, b, d, c; return M


HEX = lambda r, h: cyl((0, 0, 0), (0, 0, h), r, n=6)


def flange(m, c, d, r, bolts=20, t=.05, mat_=GALV):
    """two bolted rings around a pipe of radius r"""
    F = frame(c, d); R_ = r * 1.30; rr = r * 1.155
    for s in (-1, 1): m.add(lathe([(r * .995, s * .012), (R_ - .008, s * .012), (R_, s * .02), (R_, s * (t + .004)), (R_ - .008, s * (t + .012)), (r * 1.07, s * (t + .012)), (r * 1.035, s * (t + .055)), (r * .998, s * (t + .085))][::s], 48), mat_, F, smooth=False)
    m.add(lathe([(R_ * .975, -.012), (R_ * .975, .012)], 40), RUBBER, F); a = np.arange(bolts) * 2 * pi / bolts; B = lambda z, k: [F @ T(math.cos(q) * rr, math.sin(q) * rr, z) @ R('z', q * k) for q in a]; s = r * .052 + .006
    m.many(HEX(s, .022), B(t + .012, 1.7), GALV); m.many(HEX(s, .024), B(-t - .036, 2.3), GALV); m.many(cyl((0, 0, 0), (0, 0, 2 * t + .10), s * .55, n=7), B(-t - .055, 1), GALV)


def seam(m, c, d, r): a = np.linspace(0, 2 * pi, 72, endpoint=False); F = frame(c, d); q = np.c_[np.cos(a) * (r + .002), np.sin(a) * (r + .002), .003 * np.sin(a * 24)]; m.add(tube(xf(q, F), .0085, 5, close=True), DARK, smooth=True)


def patch(m, x0, x1, a0, a1, mat_, tip=False, r=PR + .0035):
    """paint on the main pipe; angles in degrees, 90 = top, 0 = towards the camera side"""
    n = max(2, int(abs(a1 - a0) / 6)); k = 2; mid = (a0 + a1) / 2
    def f(i, j): x = x0 + (x1 - x0) * i; w = 1 - i if tip else 1.0; q = np.radians(mid + (a0 + (a1 - a0) * j - mid) * w); return np.stack([x, PY + r * np.cos(q), PZ + r * np.sin(q)], -1)
    I, J = np.meshgrid(np.linspace(0, 1, k), np.linspace(0, 1, n), indexing='ij'); v = np.stack([f(i, j) for i, j in zip(I.ravel(), J.ravel())]); i = (np.arange(k - 1)[:, None] * n + np.arange(n - 1)).ravel(); m.add((v, np.stack([i, i + n, i + n + 1, i + 1], 1)), mat_)


def handwheel(m, c, d, r, mat_=HANDLE):
    F = frame(c, d); a = np.linspace(0, 2 * pi, 40, endpoint=False); m.add(tube(xf(np.c_[np.cos(a) * r, np.sin(a) * r, np.zeros(40)], F), r * .075, 8, close=True), mat_, smooth=True); m.add(cyl((0, 0, -.05), (0, 0, .05), r * .20, n=16), mat_, F, smooth=True); [m.add(tube(xf(np.array([(math.cos(q) * r * .16, math.sin(q) * r * .16, 0), (math.cos(q + .12) * r * .6, math.sin(q + .12) * r * .6, .015), (math.cos(q + .2) * r * .97, math.sin(q + .2) * r * .97, 0)]), F), r * .055, 6), mat_, smooth=True) for q in np.arange(5) * 2 * pi / 5]; m.add(HEX(r * .09, .05), GALV, F @ T(0, 0, .05))


def gauge(m, c, d, r=.075):
    F = frame(c, d); m.add(cyl((0, 0, -.045), (0, 0, 0), r, n=24), DARK, F, smooth=False); m.add(cyl((0, 0, 0), (0, 0, .002), r * .92, n=24), WHITE, F); m.add(lathe([(r * .92, 0), (r, .012), (r * 1.02, 0)], 24), GALV, F); [m.add(box(.004, r * .16, .001, (0, r * .72, .003)), RUBBER, F @ R('z', q)) for q in np.linspace(-2.2, 2.2, 13)]; m.add(box(.005, r * .75, .001, (0, r * .30, .004)), HANDLE, F @ R('z', -.7))


def valve(m, x):
    c = np.array([x, PY, PZ]); flange(m, c - (.42, 0, 0), (1, 0, 0), PR); flange(m, c + (.42, 0, 0), (1, 0, 0), PR); m.add(lathe([(PR * 1.02, -.36), (PR * 1.20, -.22), (PR * 1.25, 0), (PR * 1.20, .22), (PR * 1.02, .36)], 40), BLUE, frame(c, (1, 0, 0)), smooth=True); m.add(lathe([(.30, .45), (.30, .62), (.38, .62), (.38, .70), (.24, .74), (.20, .95), (.13, 1.0), (.10, 1.16)], 28), BLUE, T(*c), smooth=False); a = np.arange(10) * 2 * pi / 10; m.many(HEX(.026, .03), [T(c[0] + .34 * math.cos(q), c[1] + .34 * math.sin(q), c[2] + .70) for q in a], GALV)
    [m.add(cyl(c + (s * .11, 0, .72), c + (s * .08, 0, 1.24), .02, n=8), BLUE) for s in (-1, 1)]; m.add(cyl(c + (0, 0, 1.0), c + (0, 0, 1.46), .022, n=10), GALV); handwheel(m, c + (0, 0, 1.30), (0, 0, 1), .33); gauge(m, c + (-.62, .36, .56), (-.35, .85, .4)); m.add(cyl(c + (-.62, .30, .40), c + (-.62, .34, .54), .012, n=6), COPPER)


def main_pipe(m):
    path = bend([(X0, PY, -.8), (X0, PY, PZ), (X1, PY, PZ), (X1, PY, 5.45), (X1, 12.4, 5.45), (X1, 12.4, -.3)], .95, 13); m.add(tube(path, PR, 56, caps=False), STEEL, smooth=True); fl = [x for x in np.arange(X0 + 2.1, X1 - 1.2, 6.0) if min(abs(x + 30.0), abs(x - 22.0)) > 1.2]
    for x in fl: flange(m, (x, PY, PZ), (1, 0, 0), PR)
    for x in np.arange(X0 + 5.1, X1 - 1.2, 6.0): seam(m, (x, PY, PZ), (1, 0, 0), PR)
    valve(m, -30.0); valve(m, 22.0); [flange(m, (X1, PY, z), (0, 0, 1), PR) for z in (2.35, 4.15)]; [flange(m, (X1, y, 5.45), (0, 1, 0), PR) for y in (2.6, 7.0, 11.2)]; flange(m, (X0, PY, .22), (0, 0, 1), PR); r = np.random.default_rng(7)
    for i, x in enumerate(np.arange(X0 + 3.4, X1 - 2.5, 4.6)):      # painted arrows, bars and rings, no words
        if min(abs(x + 30), abs(x - 22), abs(x - 1.9)) < 2.0: continue
        k = i % 4
        if k == 0: patch(m, x, x + .55, 38, 50, WHITE); patch(m, x + .55, x + .95, 28, 60, WHITE, True)
        elif k == 1: [patch(m, x + .16 * j, x + .16 * j + .085, 5, 175, YELLOW if j % 2 else RUBBER) for j in range(4)]
        elif k == 2: [patch(m, x + .07 * j, x + .07 * j + (.05 if r.random() < .5 else .022), 30, 58, WHITE) for j in range(9)]; patch(m, x + .72, x + 1.02, 30, 58, ORANGE)
        else: patch(m, x, x + .30, -10, 190, BLUE); patch(m, x + .42, x + .50, 20, 70, WHITE); patch(m, x + .56, x + .64, 20, 70, WHITE)
    for x in np.arange(X0 + 3.6, X1 - 1.0, 3.0):      # saddles
        if min(abs(x + 30), abs(x - 22)) < .7 or min(abs(x - f) for f in fl) < .2: x += .32
        m.add(box(.34, 1.02, .44, (x, PY, G0 + .22)), CONC); m.add(box(.24, .92, .05, (x, PY, G0 + .465)), GALV); a = np.linspace(-pi, 0, 15); m.add(loft([[(x + s * .09, PY + math.cos(q) * rr, PZ + math.sin(q) * rr) for s, rr in ((-1, PR + .003), (1, PR + .003), (1, PR + .035), (-1, PR + .035))] for q in a]), DARK); m.add(box(.18, .06, .20, (x, PY - .30, PZ - .47)), DARK); m.add(box(.18, .06, .20, (x, PY + .30, PZ - .47)), DARK)
        if int(round(x)) % 2 == 0: m.add(loft([[(x + s * .035, PY + math.cos(q) * rr, PZ + math.sin(q) * rr) for s, rr in ((-1, PR + .003), (1, PR + .003), (1, PR + .012), (-1, PR + .012))] for q in np.linspace(0, pi, 19)]), GALV); [m.add(HEX(.018, .03), GALV, T(x, PY + s * (PR + .03), PZ + .01)) for s in (-1, 1)]


def small_pipes(m):
    red = bend([(X0 + 1.5, 1.98, -.4), (X0 + 1.5, 1.98, .46), (-24.0, 1.98, .46), (-24.0, 1.98, .86), (-21.0, 1.98, .86), (-21.0, 1.98, .46), (20.0, 1.98, .46), (20.0, 1.98, .95), (24.2, 1.98, .95), (24.2, 1.98, .46), (X1 - .4, 1.98, .46), (X1 - .4, 1.98, -.4)], .30, 7); m.add(tube(red, .115, 26, caps=False), RED, smooth=True); d = lambda x, z=.46: flange(m, (x, 1.98, z), (1, 0, 0), .115, 8, .022, RED); [d(x) for x in np.arange(X0 + 4, X1 - 2, 4.5) if not (-24.6 < x < -20.4 or 19.4 < x < 24.8)]; d(-22.5, .86); d(22.0, .95)
    m.add(lathe([(.125, -.16), (.17, -.10), (.17, .10), (.125, .16)], 20), RED, frame((-12.0, 1.98, .46), (1, 0, 0)), smooth=True); m.add(cyl((-12, 1.98, .55), (-12, 1.98, .84), .02, n=8), GALV); handwheel(m, (-12, 1.98, .84), (0, 0, 1), .16, YELLOW)
    for k in range(3):
        z = .84 + .105 * k; y = 1.775 + .012 * k; q = bend([(X0 + 2.4 + .2 * k, y, .05), (X0 + 2.4 + .2 * k, y, z), (-33.0 + .16 * k, y, z), (-33.0 + .16 * k, y + .30, z + .02), (-27.4 - .16 * k, y + .30, z + .02), (-27.4 - .16 * k, y, z), (18.9 + .16 * k, y, z), (18.9 + .16 * k, y + .34, z + .30), (25.2 - .16 * k, y + .34, z + .30), (25.2 - .16 * k, y, z), (X1 - 1.4 - .2 * k, y, z), (X1 - 1.4 - .2 * k, y, .05)], .12, 6); m.add(tube(q, .036, 14, caps=False), COPPER, smooth=True)
        for x in np.arange(X0 + 6, X1 - 3, 3.0): m.add(cyl((x - .035 + .2 * k, y, z), (x + .035 + .2 * k, y, z), .044, n=14), GALV)
    for x in np.arange(X0 + 4.6, X1 - 2, 3.0): m.add(box(.05, .05, 1.16, (x, 1.87, G0 + .58)), GALV); m.add(box(.045, .34, .045, (x, 1.84, .78)), GALV); m.add(box(.07, .30, .05, (x, 1.96, .33)), GALV); m.add(box(.22, .30, .02, (x, 1.90, G0 + .01)), GALV)
    r = np.random.default_rng(3)      # cables and hoses that wander over the ground
    for j, (y, rad, mt) in enumerate(((2.35, .022, RUBBER), (2.46, .030, RUBBER), (2.58, .018, ORANGE), (2.72, .026, RUBBER), (.32, .03, RUBBER), (.18, .02, BLUE))): x = np.arange(X0 + 2, X1 + 1, .45); w = np.cumsum(r.normal(0, .05, len(x))); w -= np.linspace(w[0], w[-1], len(w)); w = .16 * np.sin(x * .55 + j) + .6 * np.convolve(w, np.ones(9) / 9, 'same'); m.add(tube(np.c_[x, y + np.clip(w, -.24, .24), np.full(len(x), G0 + rad)], rad, 8), mt, smooth=True)
    for x in (-41.0, -8.6, 15.2): m.add(loft([[(x - .30, y, G0), (x + .30, y, G0), (x + .22, y, G0 + .065), (x - .22, y, G0 + .065)] for y in (2.15, 2.95)]), YELLOW); m.add(box(.10, .82, .012, (x, 2.55, G0 + .07)), RUBBER)


# ---------------------------------------------------------------------------------------------------- platforms, fans, machines
def platform(m, x0, x1, y0, y1, z, back=True):
    n = int((x1 - x0) / .034); m.many(box(.005, y1 - y0, .032), [T(x0 + (i + .5) * (x1 - x0) / n, (y0 + y1) / 2, z - .016) for i in range(n)], GALV); k = int((y1 - y0) / .10); m.many(box(x1 - x0, .007, .010), [T((x0 + x1) / 2, y0 + (i + .5) * (y1 - y0) / k, z - .006) for i in range(k)], GALV)
    [m.add(box(x1 - x0 + .06, .05, .09, ((x0 + x1) / 2, y, z - .045)), YELLOW) for y in (y0, y1)]; [m.add(box(.05, y1 - y0, .09, (x, (y0 + y1) / 2, z - .045)), YELLOW) for x in (x0, x1)]; xs = np.linspace(x0, x1, max(2, int((x1 - x0) / 1.1) + 1))
    for x in xs: [m.add(box(.05, .05, z - .09 - G0, (x, y, (z - .09 + G0) / 2)), YELLOW) for y in (y0, y1)]; [m.add(box(.16, .16, .015, (x, y, G0 + .008)), GALV) for y in (y0, y1)]
    for a, b in zip(xs[:-1], xs[1:]): m.add(cyl((a, y0, G0 + .1), (b, y0, z - .12), .014, n=6), YELLOW); m.add(cyl((b, y1, G0 + .1), (a, y1, z - .12), .014, n=6), YELLOW)
    rail = [(x0, y1, z), (x0, y1, z + 1.06), (x0, y0, z + 1.06), (x1, y0, z + 1.06), (x1, y1, z + 1.06), (x1, y1, z)] if back else [(x0, y0, z), (x0, y0, z + 1.06), (x1, y0, z + 1.06), (x1, y0, z)]; m.add(tube(bend(rail, .09, 6), .021, 10), YELLOW, smooth=True); mid = [(x0, y1, z + .55), (x0, y0, z + .55), (x1, y0, z + .55), (x1, y1, z + .55)] if back else [(x0, y0, z + .55), (x1, y0, z + .55)]; m.add(tube(bend(mid, .07, 5) if back else mid, .017, 8), YELLOW, smooth=True)
    [m.add(cyl((x, y0, z), (x, y0, z + 1.05), .019, n=10), YELLOW) for x in xs[1:-1]]; [m.add(cyl((x, y0, z), (x, y0, z + 1.05), .019, n=10), YELLOW) for x in (x0, x1)]; m.add(box(x1 - x0, .006, .10, ((x0 + x1) / 2, y0, z + .05)), YELLOW)


def reel(m, c, r=.36, w=.42):
    F = T(*c) @ R('x', pi / 2)
    for s in (-1, 1): m.add(lathe([(0.001, s * w / 2), (r, s * w / 2), (r, s * (w / 2 + .035)), (.001, s * (w / 2 + .035))][::s], 40), ORANGE, F); m.many(cyl((0, 0, 0), (0, 0, .05), .045, n=14), [F @ T(math.cos(q) * r * .62, math.sin(q) * r * .62, s * w / 2 + (-.004 if s > 0 else -.046)) for q in np.arange(6) * pi / 3], DARK)
    for k in range(3): t = np.linspace(0, 2 * pi * 11, 300); rr = r * (.42 + .13 * k); m.add(tube(xf(np.c_[np.cos(t) * rr, np.sin(t) * rr, np.linspace(-w / 2 + .03, w / 2 - .03, 300) * (1 if k % 2 else -1)], F), .017, 6), RUBBER, smooth=True)
    [m.add(tube([(c[0] - .30, c[1] + s * .27, c[2] - r - .04), (c[0], c[1] + s * .27, c[2]), (c[0] + .30, c[1] + s * .27, c[2] - r - .04)], .018, 8), YELLOW) for s in (-1, 1)]; m.add(cyl((c[0], c[1] - .30, c[2]), (c[0], c[1] + .30, c[2]), .02, n=10), GALV)


def bottles(m, c):
    for i, (dx, mt) in enumerate(((0, DARK), (.25, GREEN))): q = np.array(c) + (dx, 0, 0); m.add(lathe([(.10, 0), (.112, .02), (.112, 1.02), (.10, 1.12), (.06, 1.20), (.035, 1.23), (.035, 1.30)], 22), mt, T(*q), smooth=True); m.add(lathe([(.1125, .98), (.101, 1.121), (.061, 1.201)], 22), (BLUE, WHITE)[i], T(*q), smooth=True); m.add(cyl(q + (0, 0, 1.30), q + (0, 0, 1.36), .022, n=8), COPPER); handwheel(m, q + (0, 0, 1.38), (0, 0, 1), .035, GREEN); gauge(m, q + (.03, .09, 1.33), (0, 1, .25), .034); gauge(m, q + (-.05, .08, 1.33), (-.4, 1, .25), .034)
    m.add(tube(np.array(c) + np.array([(x, y, .85) for x, y in ((-.13, .125), (.38, .125), (.38, -.125), (-.13, -.125))]), .008, 5, close=True), GALV)


def welding_machine(m, c, yaw=0.0):
    F = T(*c) @ R('z', yaw); m.add(box(.62, .30, .44, (0, 0, .30)), HANDLE, F); m.add(box(.64, .32, .05, (0, 0, .085)), DARK, F); m.add(box(.64, .32, .035, (0, 0, .535)), DARK, F); m.add(box(.40, .008, .15, (-.05, .152, .42)), DARK, F); m.add(box(.17, .006, .07, (-.13, .157, .43)), SCREEN, F); [m.add(cyl((x, .15, z), (x, .185, z), .022, n=12), RUBBER, F) for x, z in ((.05, .43), (.12, .43), (-.18, .24), (.0, .24), (.18, .24))]; m.add(tube([(-.22, 0, .55), (-.20, 0, .64), (.20, 0, .64), (.22, 0, .55)], .014, 8), DARK, F, smooth=True); [m.add(box(.012, .006, .14, (-.26 + .03 * i, -.153, .28)), DARK, F) for i in range(18)]


def fan_parts():
    f = MB(); R0 = 1.02; a = np.arange(48) * 2 * pi / 48; sq = np.array([[np.clip(1.62 * math.cos(q), -1.15, 1.15), 0, np.clip(1.62 * math.sin(q), -1.15, 1.15)] for q in a]); ci = np.c_[np.cos(a) * (R0 + .03), np.zeros(48), np.sin(a) * (R0 + .03)]; i = np.arange(48); j = (i + 1) % 48      # square housing with a round mouth, front towards +y
    for y, s in ((0, 1), (-.42, -1)): v = np.r_[sq, ci] + (0, y, 0); q = np.stack([i, j, j + 48, i + 48], 1); f.add((v, q if s < 0 else q[:, ::-1]), STEEL)
    v = np.r_[sq, sq - (0, .42, 0)]; f.add((v, np.stack([i, j, j + 48, i + 48], 1)), STEEL); F = R('x', -pi / 2); f.add(lathe([(R0 + .07, -.05), (R0 + .03, 0), (R0, .06), (R0, .40)], 64), YELLOW, F, smooth=True); f.add(lathe([(R0 + .03, 0), (R0 + .07, -.05), (R0 + .11, 0)], 64), YELLOW, F, smooth=True)
    for y, st in ((.075, .072), (-.44, .14)):      # wire guards
        for rr in np.arange(.13, R0 + .06, st): k = max(16, int(rr * 58)); q = np.linspace(0, 2 * pi, k, endpoint=False); f.add(tube(np.c_[np.cos(q) * rr, np.full(k, y + .03 * (1 - (rr / R0) ** 2)), np.sin(q) * rr], .0036, 4, close=True), GALV, smooth=True)
        for q in np.arange(12) * pi / 6: rr = np.linspace(.13, R0 + .07, 6); f.add(tube(np.c_[np.cos(q) * rr, y - .006 + .03 * (1 - (rr / R0) ** 2), np.sin(q) * rr], .0055, 5), GALV)
    f.add(cyl((0, -.42, 0), (0, -.12, 0), .16, n=24), BLUE, smooth=False); f.many(box(.012, .22, .03), [T(math.cos(q) * .165, -.28, math.sin(q) * .165) @ R('y', -q) for q in np.arange(16) * pi / 8], BLUE); [f.add(box(.05, .05, 2 * R0, (0, -.36, 0)), DARK, R('y', q)) for q in (pi / 4, -pi / 4)]
    [f.add(box(.07, .62, .30, (x, -.21, -1.28)), DARK) for x in (-.95, .95)]; [f.add(cyl((x, y, -1.15 + z), (x, y + .012, -1.15 + z), .02, n=6), GALV) for x in (-1.08, 1.08) for z in (.08, 1.15, 2.22) for y in (0,)]; f.add(box(.34, .012, .12, (.86, .006, 1.05)), YELLOW)
    r = MB(); r.add(lathe([(.001, .13), (.10, .115), (.175, .05), (.185, -.08), (.17, -.12)][::-1], 28), DARK, R('x', -pi / 2), smooth=True); n = 9
    for b in range(7):
        q = b * 2 * pi / 7; t = np.linspace(0, 1, n); V = []
        for s in t: rad = .17 + (R0 - .19) * s; ch = .20 + .17 * math.sin(pi * min(.25 + .62 * s, 1)); pitch = math.radians(52 - 30 * s); lag = .20 * s ** 1.6; e = np.array([math.cos(q + lag), 0, math.sin(q + lag)]); g = np.array([-math.sin(q + lag), 0, math.cos(q + lag)]); V.append([e * rad + g * ch * u * math.cos(pitch) + np.array([0, 1, 0]) * (ch * u * math.sin(pitch) + .025 * (1 - 4 * u * u)) for u in np.linspace(-.5, .5, 7)])
        V = np.array(V); k = (np.arange(n - 1)[:, None] * 7 + np.arange(6)).ravel(); r.add((V.reshape(-1, 3), np.stack([k, k + 7, k + 8, k + 1], 1)), DARK if b else YELLOW, smooth=True)
    return f, r


def light_bars(m, xs, y, z):
    for i, x in enumerate(xs): m.add(box(2.02, .10, .07, (x, y, z + .05)), DARK); m.add(cyl((x - .95, y, z), (x + .95, y, z), .026, n=12), LAMP_Y if i % 2 else LAMP_B, smooth=True); [m.add(box(.05, .11, .10, (x + s * .985, y, z + .02)), GALV) for s in (-1, 1)]
    a, b = xs[0] - 1.2, xs[-1] + 1.2; m.add(box(b - a, .05, .06, ((a + b) / 2, y - .02, z + .13)), YELLOW); [m.add(box(.07, .07, z + .10 - G0, (x, y - .16, (z + .10 + G0) / 2)), YELLOW) for x in np.linspace(a, b, max(2, int((b - a) / 4.8) + 1))]


def balloon(m, x, y, z=4.5):
    m.add(cyl((x, y, G0), (x, y, z - .5), .028, .02, 10), GALV); [m.add(tube([(x + .62 * math.cos(q), y + .42 * math.sin(q), G0), (x, y, 1.15)], .016, 6), GALV) for q in np.arange(3) * 2 * pi / 3 + .4]; m.add(box(.50, .32, .42, (x, y - .02, G0 + .24)), YELLOW)
    m.add(lathe([(.001, -.40), (.28, -.34), (.47, -.16), (.52, .02), (.48, .18)], 28), LAMP_B, T(x, y, z), smooth=True); m.add(lathe([(.481, .18), (.30, .33), (.001, .39)], 28), WHITE, T(x, y, z), smooth=True)


def bollards(m):
    for i, x in enumerate(np.arange(X0 - 1, X1 + 5, 3.0)): y = 3.27; m.add(cyl((x, y, G0), (x, y, G0 + .05), .11, n=14), RUBBER); m.add(cyl((x, y, G0 + .05), (x, y, .80), .040, n=12), ORANGE, smooth=True); [m.add(cyl((x, y, z), (x, y, z + .09), .0415, n=12), WHITE, smooth=True) for z in (.42, .60)]; m.add(lathe([(.045, .80), (.062, .82), (.062, .93), (.03, .96), (.001, .965)], 14), POST, T(x, y, 0), smooth=True)


def barriers(m):
    """red and white barrier along the lane on the right with running amber lamps"""
    prof = [(-.20, 0), (.20, 0), (.20, .10), (.075, .32), (.055, .92), (-.055, .92), (-.075, .32), (-.20, .10)]
    for i, x in enumerate(np.arange(X0 - 2, X1 + 4, 1.52)): m.add(loft([[(x + s * .74, -1.02 + a, G0 + b) for a, b in prof[::-1]] for s in (-1, 1)]), HANDLE if i % 2 else WHITE); m.add(box(.10, .04, .16, (x, -1.02, G0 + .99)), DARK) if i % 2 == 0 else None; m.add(cyl((x, -1.02 - .035, G0 + 1.10), (x, -1.02 + .035, G0 + 1.10), .085, n=18), AMBER, phase=(i * .08) % 1.0) if i % 2 == 0 else None


def arrow_board(m, x=-57.6, y=.15):
    m.add(box(.05, 1.50, .98, (x, y, 1.62)), DARK); m.add(box(.03, 1.58, 1.06, (x + .02, y, 1.62)), YELLOW); [m.add(cyl((x + .1, y + s * .55, G0), (x + .06, y + s * .55, 1.2), .03, n=8), GALV) for s in (-1, 1)]; m.add(box(.8, 1.3, .12, (x + .2, y, G0 + .09)), DARK); L = [(-.55 + .16 * k, 0) for k in range(7)] + [(.41 - .15 * k, s * .13 * (k + 1)) for k in range(3) for s in (-1, 1)]     # the lamps run towards the lane
    for a, b in L: m.add(cyl((x - .026, y - a, 1.62 + b), (x - .055, y - a, 1.62 + b), .042, n=12), AMBER, phase=((a + .55) * .55) % 1.0)


def bridge(m):
    """the pipe crosses the lanes on a truss"""
    x, za, zb, y0, y1, w = X1, 4.70, 6.22, .60, 12.95, .70; ys = np.linspace(y0, y1, 11)
    for s in (-1, 1):
        for z in (za, zb): m.add(box(.09, y1 - y0, .09, (x + s * w, (y0 + y1) / 2, z)), YELLOW)
        for i, (a, b) in enumerate(zip(ys[:-1], ys[1:])): m.add(cyl((x + s * w, a, za if i % 2 else zb), (x + s * w, b, zb if i % 2 else za), .028, n=8), YELLOW); m.add(cyl((x + s * w, b, za), (x + s * w, b, zb), .024, n=8), YELLOW); m.add(box(.14, .012, .20, (x + s * w, a, za + .03)), YELLOW)
        [m.add(box(.14, .14, zb - G0, (x + s * w, y, (zb + G0) / 2)), YELLOW) for y in (y0, y1)]; [m.add(box(.36, .36, .03, (x + s * w, y, G0 + .015)), GALV) for y in (y0, y1)]
        m.add(box(.02, y1 - y0 - .4, .26, (x + s * (w + .056), (y0 + y1) / 2, za + .02)), DARK); q = np.arange(y0 + .5, y1 - .3, .92)
        for i, y in enumerate(q): m.add(lathe([(.001, -.055), (.05, -.04), (.062, 0), (.062, .03)], 14), (BLUE_LED, ORANGE_LED)[i % 2], T(x + s * (w + .02), y, za - .06), smooth=True, phase=i * .37); m.add(cyl((x + s * (w + .066), y, za + .02), (x + s * (w + .095), y, za + .02), .05, n=14), (ORANGE_LED, BLUE_LED)[i % 2], phase=i * .21)
    for y in ys: m.add(box(2 * w, .06, .06, (x, y, za)), YELLOW); m.add(box(2 * w, .05, .05, (x, y, zb)), YELLOW)
    for y in (3.2, 6.4, 9.6): m.add(box(1.36, .22, .05, (x, y, za + .13)), GALV)
    n = 18; yy = np.linspace(1.6, 11.6, n + 1)      # height warning stripes on the edge that the drivers see
    for i in range(n): m.add(box(.024, (yy[1] - yy[0]) * .98, .15, (x + w + .058, (yy[i] + yy[i + 1]) / 2, za - .18)), HANDLE if i % 2 else WHITE); m.add(box(.024, (yy[1] - yy[0]) * .98, .15, (x - w - .058, (yy[i] + yy[i + 1]) / 2, za - .18)), WHITE if i % 2 else HANDLE)


def generator(m, x, y):
    m.add(box(2.3, .84, .95, (x, y, G0 + .72)), BLUE); m.add(box(2.4, .92, .14, (x, y, G0 + .16)), DARK); m.add(box(2.34, .88, .05, (x, y, G0 + 1.22)), DARK); [m.add(box(.62, .012, .022, (x - .62, y + .425, G0 + .42 + .045 * i)), DARK) for i in range(14)]; m.add(box(.56, .016, .44, (x + .60, y + .425, G0 + .80)), DARK); m.add(box(.20, .01, .11, (x + .50, y + .436, G0 + .90)), SCREEN); [m.add(cyl((x + .40 + .1 * i, y + .43, G0 + .70), (x + .40 + .1 * i, y + .46, G0 + .70), .02, n=10), (HANDLE, GREEN, YELLOW, WHITE)[i]) for i in range(4)]; m.add(tube([(x - .9, y, G0 + 1.2), (x - .9, y, G0 + 1.55), (x - 1.0, y, G0 + 1.68)], .04, 10), DARK, smooth=True); [m.add(cyl((x + s * .8, y - .45, G0 + .16), (x + s * .8, y + .45, G0 + .16), .16, n=18), RUBBER) for s in (-1, 1)]


def stock(m):
    """spare pipes on timber, sand, cones, tools"""
    for k, (dy, dz) in enumerate(((0, 0), (.29, 0), (-.29, 0), (.145, .25), (-.145, .25))): m.add(lathe([(.125, 0), (.142, 0), (.142, 7.6), (.125, 7.6), (.125, 0)], 22), (GALV, RED, GALV, RED, GALV)[k], frame((11.6, .06 + dy, G0 + .27 + dz), (1, 0, 0)), smooth=False)
    [m.add(box(.10, .95, .12, (x, .06, G0 + .06)), WOOD) for x in (12.4, 15.2, 18.2)]; r = np.random.default_rng(12); n = 26; a = np.arange(n) * 2 * pi / n; H = [(1.0, 0), (.82, .16), (.60, .36), (.36, .52), (.14, .62), (.001, .64)]
    for c, k in (((28.6, .0), .72), ((-49.5, -.05), .66)): V = [[(c[0] + math.cos(q) * rr * 1.5 * k * (1 + .10 * math.sin(3 * q + rr * 5)), c[1] + math.sin(q) * rr * k * (1 + .08 * math.sin(5 * q)), G0 + z * k * (1 + .06 * math.sin(4 * q + 1))) for q in a] for rr, z in H]; m.add(loft(V, caps=False), SAND, smooth=True)
    for x, y in [(X0 - 5 + .9 * k, 2.9 - .30 * k) for k in range(6)] + [(-45.5, .3), (-13.8, .35), (5.6, 2.95), (26.4, .5), (31.2, 2.9), (34.0, .2), (-37.0, 2.95)]: m.add(box(.34, .34, .035, (x, y, G0 + .018)), RUBBER); m.add(lathe([(.135, .035), (.030, .70), (.018, .705)], 20), ORANGE, T(x, y, G0), smooth=True); m.add(lathe([(.1015, .26), (.080, .39)], 20), WHITE, T(x, y, G0), smooth=True); m.add(lathe([(.0665, .48), (.0525, .57)], 20), WHITE, T(x, y, G0), smooth=True)
    for x, y, q in ((-14.9, .30, .2), (6.0, .38, -.1), (25.0, .30, .5)): F = T(x, y, G0) @ R('z', q); m.add(box(.50, .24, .20, (0, 0, .11)), HANDLE, F); m.add(tube([(-.16, 0, .21), (-.15, 0, .29), (.15, 0, .29), (.16, 0, .21)], .010, 6), GALV, F); m.add(cyl((.42, -.1, .025), (.86, .08, .025), .016, n=8), GALV, F); m.add(cyl((.40, .12, .03), (.78, .22, .03), .024, n=8), WOOD, F)
    [m.add(box(1.7, .92, .022, (x, 2.62, G0 + .012)), GALV) for x in (-3.4, -1.6, .2, 2.0, 3.8, 5.6)]


def digger():
    """1.5 ton mini excavator; the parts turn around their own origins"""
    b = MB()
    for s in (-1, 1): q = np.linspace(0, 2 * pi, 44, endpoint=False); c = np.c_[np.where(np.cos(q) > 0, .55, -.55) + .19 * np.cos(q), np.full(44, s * .40), .22 + .19 * np.sin(q)]; b.add(loft([[p + (0, w, 0), p + (0, -w, 0), (p - (0, 0, .22)) * (.93, 1, .80) + (0, -w, .22), (p - (0, 0, .22)) * (.93, 1, .80) + (0, w, .22)] for p, w in [(p, .115) for p in np.r_[c, c[:1]]]], caps=False), RUBBER); [b.add(cyl((x, s * .30, .22), (x, s * .50, .22), .14, n=18), DARK) for x in (-.55, .55)]; [b.add(cyl((x, s * .31, .12), (x, s * .49, .12), .07, n=12), DARK) for x in (-.28, 0, .28)]
    b.add(box(.8, .56, .16, (0, 0, .34)), DARK); b.add(box(.06, .98, .26, (.92, 0, .20)), ORANGE); b.add(box(.36, .10, .08, (.72, .2, .22)), ORANGE); b.add(box(.36, .10, .08, (.72, -.2, .22)), ORANGE)
    c = MB(); c.add(cyl((0, 0, 0), (0, 0, .10), .30, n=28), DARK); c.add(loft([[(-.72, -.47, .10), (.42, -.47, .10), (.42, .47, .10), (-.72, .47, .10)], [(-.78, -.48, .46), (.44, -.48, .46), (.44, .48, .46), (-.78, .48, .46)]]), ORANGE); c.add(loft([[(-.80, -.46, .46), (-.26, -.46, .46), (-.26, .46, .46), (-.80, .46, .46)], [(-.74, -.42, 1.02), (-.30, -.42, 1.02), (-.30, .42, 1.02), (-.74, .42, 1.02)]]), ORANGE); [c.add(box(.012, .62, .018, (-.80, 0, .56 + .05 * i)), DARK) for i in range(8)]
    for x, y in ((-.24, .42), (-.24, -.42), (.36, .42), (.36, -.42)): c.add(tube([(x, y, .46), (x * .96, y * .97, 1.72)], .026, 8), DARK)
    c.add(box(.76, .98, .05, (.06, 0, 1.74)), ORANGE); c.add(box(.42, .44, .10, (-.10, 0, .66)), RUBBER); c.add(box(.10, .42, .46, (-.28, 0, .90)), RUBBER); [c.add(cyl((.22, y, .46), (.17, y, .96), .014, n=6), DARK) or c.add(sphere(.03, 10, 6, (.17, y, .98)), RUBBER) for y in (-.22, .22)]; c.add(cyl((-.28, .33, 1.77), (-.28, .33, 1.88), .05, n=14), AMBER, phase=.3); [c.add(box(.06, .14, .09, (.45, y, 1.70)), LAMP_B) for y in (-.32, .32)]; c.add(box(.22, .26, .24, (.52, 0, .34)), DARK)
    a = MB(); L = 1.62; a.add(loft([[(x - .055 * nz, y, z + .055) for x, y, z, nz in ((0, -.07, 0, 0), (0, .07, 0, 0), (0, .07, -.13, 0), (0, -.07, -.13, 0))], [(.55, -.075, .40), (.55, .075, .40), (.62, .075, .20), (.62, -.075, .20)], [(1.05, -.07, .56), (1.05, .07, .56), (1.07, .07, .36), (1.07, -.07, .36)], [(L, -.05, .50), (L, .05, .50), (L, .05, .38), (L, -.05, .38)]]), ORANGE); a.add(cyl((.05, 0, -.20), (.48, 0, .12), .045, n=12), DARK); a.add(cyl((.40, 0, .06), (.72, 0, .22), .024, n=10), GALV); a.add(cyl((.55, 0, .52), (1.12, 0, .66), .040, n=12), DARK); a.add(cyl((1.05, 0, .645), (1.52, 0, .70), .02, n=10), GALV); a.add(tube([(.1, .09, .02), (.55, .10, .42), (1.05, .09, .58), (1.55, .07, .50)], .012, 6), RUBBER)
    s = MB(); s.add(loft([[(-.20, -.05, .16), (-.20, .05, .16), (-.12, .05, -.02), (-.12, -.05, -.02)], [(.05, -.06, .10), (.05, .06, .10), (.05, .06, -.10), (.05, -.06, -.10)], [(1.02, -.04, .05), (1.02, .04, .05), (1.02, .04, -.05), (1.02, -.04, -.05)]]), ORANGE); s.add(cyl((.1, 0, .16), (.62, 0, .15), .035, n=12), DARK); s.add(cyl((.55, 0, .15), (.92, 0, .12), .018, n=10), GALV)
    k = MB(); q = np.radians(np.linspace(-150, 40, 14)); sec = np.c_[.20 * np.cos(q), np.zeros(14), -.20 + .24 * np.sin(q)]; k.add(loft([[p + (0, -.26, 0), p + (0, .26, 0), p * (.90, 1, .92) + (0, .25, -.012), p * (.90, 1, .92) + (0, -.25, -.012)] for p in sec]), DARK); [k.add((np.r_[sec, [[0, 0, -.02]]] + (0, y, 0), [np.array([[14, i, i + 1] for i in range(13)]), np.array([[14, i + 1, i] for i in range(13)])]), DARK) for y in (-.26, .26)]; [k.add(box(.12, .05, .035, (-.21 - .02, y, -.33)), GALV) for y in (-.21, -.07, .07, .21)]; k.add(box(.12, .14, .10, (0, 0, .0)), DARK)
    return b, c, a, s, k


# ---------------------------------------------------------------------------------------------------- sparks and smoke
def particles(name, C, origin, V, life, phase, size, m, ground, drag=1.1, stretch=2.2):
    """V (n, 3) start speeds. Everything is a closed formula of the time, so any frame can be rendered on its own"""
    n = len(V); g = 9.81; ts = np.linspace(0, 3, 600); ex = (1 - np.exp(-drag * ts)) / drag; z = origin[2] + np.outer(V[:, 2], ex) - .5 * g * ts ** 2 - ground; hit = np.argmax(z < 0, axis=1); hit = np.where(z.min(1) < 0, ts[hit], 9.0); vz = np.abs(V[:, 2] * np.exp(-drag * hit) - g * hit) * .32; o8 = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1.0]]); f8 = np.array([[0, 2, 4], [2, 1, 4], [1, 3, 4], [3, 0, 4], [2, 0, 5], [1, 2, 5], [3, 1, 5], [0, 3, 5]]); d = V / np.linalg.norm(V, axis=1)[:, None]
    off = np.repeat(size, 6)[:, None] * (np.tile(o8, (n, 1)) + np.repeat(d, 6, 0) * ((np.tile(o8, (n, 1)) * np.repeat(d, 6, 0)).sum(1) * (stretch - 1))[:, None]); F = (f8[None] + (np.arange(n) * 6)[:, None, None]).reshape(-1, 3); me = bpy.data.meshes.new(name); me.from_pydata(off.tolist(), [], F.tolist()); me.materials.append(m); rep = lambda a: np.repeat(np.asarray(a, np.float32), 6, axis=0)
    for k, a in dict(life=life, phase=phase, hit=hit, vz=vz).items(): me.attributes.new(k, 'FLOAT', 'POINT').data.foreach_set('value', rep(a))
    me.attributes.new('v0', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', rep(V).ravel()); o = bpy.data.objects.new(name, me); C.objects.link(o); grp = bpy.data.node_groups.new(name, 'GeometryNodeTree'); [grp.interface.new_socket('Geometry', in_out=io, socket_type='NodeSocketGeometry') for io in ('INPUT', 'OUTPUT')]
    nt = NT(grp); gi, go = nt.node('NodeGroupInput'), nt.node('NodeGroupOutput'); A = lambda k, ty='FLOAT': gn_named(nt, k, ty); t = nt.node('GeometryNodeInputSceneTime').outputs['Seconds']; q = nt.fract(nt.add(nt.div(t, A('life')), A('phase'))); age = nt.mul(q, A('life')); e = nt.div(nt.sub(1.0, nt.math('EXPONENT', nt.mul(age, -drag))), drag); p = nt.vmath('SCALE', A('v0', 'FLOAT_VECTOR'), scale=e); vs = nt.sep(p); z1 = nt.add(nt.sub(vs[2], nt.mul(nt.mul(age, age), g / 2)), float(origin[2])); s = nt.math('MAXIMUM', nt.sub(age, A('hit')), 0.0); z2 = nt.add(ground, nt.math('MAXIMUM', nt.sub(nt.mul(A('vz'), s), nt.mul(nt.mul(s, s), g / 2)), 0.0)); zz = nt.mixf(nt.gt(age, A('hit')), z1, z2)
    grow = nt.mul(nt.math('MINIMUM', nt.mul(q, 18.0), 1.0), nt.math('MINIMUM', nt.mul(nt.sub(1.0, q), 6.0), 1.0)); pos = nt.vmath('ADD', nt.xyz(nt.add(vs[0], float(origin[0])), nt.add(vs[1], float(origin[1])), zz), nt.vmath('SCALE', nt.node('GeometryNodeInputPosition').outputs[0], scale=grow)); sp = nt.node('GeometryNodeSetPosition'); nt.L.new(gi.outputs[0], sp.inputs['Geometry']); nt.L.new(pos, sp.inputs['Position']); st = nt.node('GeometryNodeStoreNamedAttribute', data_type='FLOAT', domain='POINT'); nt.L.new(sp.outputs[0], st.inputs['Geometry']); st.inputs['Name'].default_value = 'age'; nt.L.new(q, st.inputs['Value']); nt.L.new(st.outputs[0], go.inputs[0]); md = o.modifiers.new('fly', 'NODES'); md.node_group = grp; o.visible_shadow = False; o.visible_diffuse = False; o['nokeep'] = 1; return place(o)


def spark_mat(name, hot, warm, cold, e):
    def f(nt): a = nt.attr('age'); return nt.emission(nt.ramp(a, [(0, hot), (.35, warm), (1, cold)]), nt.mul(nt.mul(e, nt.maprange(nt.node('ShaderNodeCameraData').outputs['View Distance'], .5, 5.0, .10, 1)), nt.math('EXPONENT', nt.mul(a, -2.6))))
    m = mat(name, f); m.cycles.emission_sampling = 'NONE'; return m


def smoke(C, c, col, name):
    """thin smoke that climbs from the weld, lit from below"""
    def f(nt):
        p = nt.sep(nt.node('ShaderNodeTexCoord').outputs['Object']); t = now(nt); w = nt.noise(nt.xyz(nt.mul(p[0], 1.6), nt.mul(p[1], 3.0), nt.sub(nt.mul(p[2], 1.1), nt.mul(t, .75))), 1.7, 5, .58, dims='3D'); wide = nt.add(.10, nt.mul(p[2], .30)); r = nt.div(nt.math('ABSOLUTE', nt.add(p[0], nt.mul(nt.sub(nt.noise(nt.xyz(0, 0, nt.sub(nt.mul(p[2], .8), nt.mul(t, .5))), 1.0, 2), .5), nt.mul(p[2], .7)))), wide); a = nt.mul(nt.mul(nt.maprange(r, .15, 1.0, 1, 0, 'SMOOTHSTEP'), nt.maprange(w, .42, .72, 0, 1, 'SMOOTHSTEP')), nt.mul(nt.maprange(p[2], 0, .25, 0, 1), nt.maprange(p[2], .9, 2.4, 1, 0))); near = nt.maprange(nt.node('ShaderNodeCameraData').outputs['View Distance'], 1.0, 2.6); a = nt.mul(nt.mul(a, near), .30)
        return nt.mixsh(a, nt.node('ShaderNodeBsdfTransparent').outputs[0], nt.emission(nt.mix(nt.maprange(p[2], 0, 1.4), col, (.05, .05, .06)), 1.0))
    m = tick(mat(name, f)); m.cycles.emission_sampling = 'NONE'; b = MB(); [b.add((np.array([(-.9, d, 0), (.9, d, 0), (.9, d, 2.4), (-.9, d, 2.4)]), np.array([[0, 1, 2, 3]])), 0, R('z', q)) for q, d in ((.12, 0), (-.5, .05), (.75, -.05))]; o = b.obj(name, [m], C); o.visible_shadow = False; o['nokeep'] = 1; return place(o, c)


def flicker(seed, on, base=.55):
    """brightness of an arc for every frame; on = list of (start, end) seconds"""
    r = np.random.default_rng(seed); t = np.arange(camera.FRAMES) / camera.FPS; f = base + (1 - base) * r.random(len(t)); f *= np.where(r.random(len(t)) < .10, .25, 1); w = np.zeros(len(t))
    for a, b in on: w = np.maximum(w, ((t >= a) & (t < b)).astype(float))
    return f * w


# ---------------------------------------------------------------------------------------------------- people
def worker_mats(ms, c, col, name):
    """the same person materials, but with reflective work clothes, gloves and hard hat; needs the point attribute rest"""
    pic = {k: P.PACK['mats'][q]['tex'] for k in ('top', 'bottom') for q in P.PACK['mats'] if P.MI[q] == c.slot[k]}
    def vest(nt):
        p = nt.sep(nt.attr('rest', 'Vector')); x, y, z = nt.math('ABSOLUTE', p[0]), p[1], p[2]; bar = lambda c, h: nt.lt(nt.math('ABSOLUTE', nt.sub(z, c)), h); s = nt.math('MAXIMUM', nt.math('MAXIMUM', bar(1.10, .027), bar(1.25, .027)), nt.mul(nt.lt(nt.math('ABSOLUTE', nt.sub(x, .115)), .025), nt.gt(z, 1.10))); s = nt.mul(s, nt.lt(x, .235)); sl = nt.mul(nt.gt(x, .30), nt.lt(nt.math('ABSOLUTE', nt.sub(nt.math('FLOORED_MODULO', nt.sub(x, .06), .16), .08)), .024)); s = nt.math('MAXIMUM', s, sl); o = nt.node('ShaderNodeTexCoord').outputs['Object']; w, _a = P.code(nt, pic['top']); n = nt.noise(o, 9, 4, .6); c = nt.vmath('SCALE', nt.mix(nt.mul(n, .5), col, nt.vmath('SCALE', col, scale=.45)), scale=nt.maprange(w, .25, 1.5, .35, 1.25)); face = nt.math('POWER', nt.inv(nt.node('ShaderNodeLayerWeight').outputs['Facing']), 1.0); bp = nt.bump(P.weave(nt, w, o, 700, .12), .55, .005)
        return nt.mixsh(s, nt.bsdf(c, .75, spec=.3, normal=bp, emit=c, estr=.10, sheen=.2), nt.bsdf((.62, .64, .66), .32, .55, normal=bp, emit=(.75, .80, .86), estr=nt.mul(face, .55)))
    def trousers(nt): p = nt.sep(nt.attr('rest', 'Vector')); s = nt.lt(nt.math('ABSOLUTE', nt.sub(p[2], .34)), .028); w, _a = P.code(nt, pic['bottom']); o = nt.node('ShaderNodeTexCoord').outputs['Object']; bp = nt.bump(P.weave(nt, w, o, 700, .12), .5, .004); return nt.mixsh(s, nt.bsdf(nt.vmath('SCALE', nt.mix(nt.noise(o, 8, 4), (.022, .028, .052), (.050, .056, .072)), scale=nt.maprange(w, .2, 2.2, .4, 1.7)), .85, normal=bp), nt.bsdf((.6, .62, .64), .35, .5, emit=(.75, .8, .86), estr=.40))
    q = list(ms); q[c.slot['top']] = mat(f'Work {name}', vest); q[c.slot['bottom']] = mat('Work Trousers', trousers); q[P.BAG] = mat('Work Glove', lambda nt: nt.bsdf(nt.mix(nt.noise(nt.node('ShaderNodeTexCoord').outputs['Object'], 25, 3), (.42, .27, .12), (.24, .14, .06)), .85, normal=nt.bump(nt.noise(nt.node('ShaderNodeTexCoord').outputs['Object'], 60, 3), .4, .004))); q[P.PROP] = mat('Work Tool', color=(.03, .16, .12), rough=.35); q[P.HELM] = mat(f'Work Helmet {name}', color=dict(Orange=(.70, .69, .64), Yellow=(.72, .40, .01), Lime=(.03, .13, .42))[name], rough=.22, coat=.6); return q


def equip(c, *what):
    """hard hat, welding shield, gloves, tools; added as rigid parts of the rest pose"""
    add = lambda vf, b, m, sm=False: c.add(vf, b, m, sm); o = np.array([0, c.head[1] + .004, c.crown - .118]); c.tool = None; c.shave(o[2] + (.030 if 'hat' in what else .16))
    for k, (r, t) in enumerate(zip(c.rest, c.tag)):       # work gloves
        if t == 'skin' and np.isin(np.take_along_axis(r[2][0], r[2][1].argmax(1)[:, None], 1), [i for i, b in enumerate(P.BN) if 'Hand' in b or 'Finger' in b or 'Thumb' in b]).mean() > .7: V = r[0].copy(); n = np.zeros_like(V); F = r[1]; q = np.cross(V[F[:, 2]] - V[F[:, 0]], V[F[:, 3]] - V[F[:, 1]]); q[F[:, 2] == F[:, 3]] = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])[F[:, 2] == F[:, 3]]; [np.add.at(n, F[:, i], q) for i in range(4)]; c.rest[k] = (V + n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12) * .0028, F, r[2], P.BAG, True, r[5]); c._all = None
    if 'hat' in what:
        n = 30; a = np.arange(n) * 2 * pi / n; sec = []
        for q in np.linspace(0, .97, 9): e = q * pi / 2; sec.append(np.c_[np.cos(a) * .108 * math.cos(e) ** .8, np.sin(a) * .128 * math.cos(e) ** .8, np.full(n, .030 + .118 * math.sin(e))] + o)
        add(loft(sec), 'Head', P.HELM, True); br = np.clip(-np.sin(a), 0, 1); add(loft([np.c_[np.cos(a) * .110, np.sin(a) * .130, np.full(n, .036)] + o, np.c_[np.cos(a) * (.122 + .004 * br), np.sin(a) * (.142 + .048 * br), .026 - .010 * br] + o, np.c_[np.cos(a) * .108, np.sin(a) * .128, np.full(n, .022)] + o]), 'Head', P.HELM, True); t = np.linspace(-1.2, 1.2, 14); [add(tube(np.c_[np.full(14, x), np.sin(t) * .132, .030 + .121 * np.cos(t)] + o, .007, 6), 'Head', P.HELM, True) for x in (-.03, 0, .03)]
    if 'shield' in what:
        t = np.linspace(-1.25, 1.25, 13); V = [np.c_[np.sin(t) * .118 * w, -np.cos(t) * .165 * w - .010, np.full(13, z)] + o for z, w in ((.105, .82), (.07, .97), (-.02, 1.0), (-.10, .95), (-.165, .74), (-.185, .60))]; g = np.concatenate(V); i = (np.arange(5)[:, None] * 13 + np.arange(12)).ravel(); add((g, np.stack([i, i + 1, i + 14, i + 13], 1)), 'Head', P.PROP, True); add(box(.115, .012, .066, tuple(o + (0, -.183, .022))), 'Head', P.PROP); add(box(.094, .004, .046, tuple(o + (0, -.190, .022))), 'Head', P.SCREEN); a = np.linspace(-1.35, 1.35, 15); add(P.ribbon(np.c_[np.sin(a) * .098, .008 + 0 * a, np.cos(a) * .118 + .004] + o, np.c_[np.sin(a), 0 * a, np.cos(a)], .03, .006), 'Head', P.PROP)
    M = c.hand('R', .026, 0, -.024); put = lambda vf, m, sm=False, side='Right', M=M: add(P.xf_(vf, M), side + 'Hand', m, sm)       # x out of the palm, y towards the little finger, z towards the wrist
    if 'torch' in what: put(tube([(.02, .11, .03), (.004, .06, .004), (0, 0, 0), (0, -.06, 0), (0, -.115, -.012), (0, -.165, -.058)], [.009, .013, .0145, .0145, .012, .009], 10), P.PROP, True); put(tube([(0, -.158, -.050), (0, -.190, -.086)], .012, 10), P.SOLE, True); c.tool = (M @ np.r_[0, -.196, -.094, 1])[:3]
    if 'grinder' in what: put(cyl((0, .10, .0), (0, -.17, .0), .031, n=16), P.PROP, True); put(cyl((0, -.17, .0), (0, -.235, .0), .036, n=16), P.SOLE, True); put(cyl((.0, -.205, -.03), (0, -.205, -.062), .022, n=12), P.SOLE, True); put(cyl((0, -.205, -.060), (0, -.205, -.066), .070, n=28), P.SOLE); put(cyl((.03, -.205, .0), (.14, -.205, .0), .014, n=10), P.PROP, True); c.tool = (M @ np.r_[0, -.275, -.063, 1])[:3]
    if 'tablet' in what: L = c.hand('L', .022, -.035, -.055); add(P.xf_(loft([np.c_[np.full(20, x), P.rounded(.19, .26, .012)] for x in (-.005, -.004, .004, .005)]), L), 'LeftHand', P.PROP); add(P.xf_(box(.001, .168, .232, (.0055, 0, 0)), L), 'LeftHand', P.SCREEN)
    if 'wand' in what: [(add(P.xf_(cyl((0, .055, .02), (0, -.075, -.03), .016, n=12), c.hand(k, .026, 0, -.024)), n + 'Hand', P.SOLE, True), add(P.xf_(cyl((0, -.075, -.03), (0, -.41, -.16), .020, n=14), c.hand(k, .026, 0, -.024)), n + 'Hand', P.SCREEN, True)) for k, n in (('L', 'Left'), ('R', 'Right'))]
    return c


def kneel(ph, reach=(62, 6), fore=(74, -12), look=26):
    """on one knee, bent over the work"""
    s = alive.s_; a = {'Hips': (8, 0, 0), 'LeftUpLeg': (-92, -12, 0), 'LeftLeg': (92, 0, 0), 'LeftFoot': (-6, 0, 0), 'RightUpLeg': (-4, 8, 0), 'RightLeg': (92, 0, 0), 'RightFoot': (38, 0, 0), 'RightToeBase': (-50, 0, 0), 'Spine': (17 + 1.2 * s(ph, 2), 0, 2 * s(ph)), 'Spine1': (12, 1.5 * s(ph, 1, .2), 0), 'Neck': (12, 0, 0), 'Head': (look - 12 + 2 * s(ph, 2, .1), 0, 4 * s(ph, 1, .4))}
    a.update(P.arm(-1, (reach[0] + 2.5 * s(ph, 3), reach[1] + 2 * s(ph, 2)), (fore[0] + 4 * s(ph, 3, .1), fore[1] + 5 * s(ph, 2, .1)))); a.update(P.arm(1, (reach[0] - 6 + 2 * s(ph, 2, .3), reach[1] + 6), (fore[0] + 6 + 3 * s(ph, 2, .4), fore[1] - 12))); return a


def lean(ph, d=0.0):
    """standing, bent forward over the pipe with the machine in both hands"""
    s = alive.s_; a = {'Hips': (32 + 1.5 * s(ph, 2), 0, 0), 'LeftUpLeg': (-34, -7, 0), 'LeftLeg': (16, 0, 0), 'LeftFoot': (-6, 0, 8), 'RightUpLeg': (-14, 7, 0), 'RightLeg': (10, 0, 0), 'RightFoot': (-14, 0, -14), 'Spine': (14, 0, 3 * s(ph)), 'Spine1': (10, 0, 4 * s(ph, 2)), 'Neck': (4, 0, 0), 'Head': (6, 0, 5 * s(ph, 1, .3))}; a.update(P.arm(-1, (60 + d + 3 * s(ph, 3), 10), (74 + d + 6 * s(ph, 3, .1), -14))); a.update(P.arm(1, (66 + d + 3 * s(ph, 3, .1), 6), (84 + d + 5 * s(ph, 3, .2), -26))); return a


def crank(ph):
    """turns the big hand wheel"""
    q = 2 * pi * 3 * ph; c, d = math.cos(q), math.sin(q); s = alive.s_; a = {'Hips': (14 + 3 * c, 0, 5 * d), 'LeftUpLeg': (-20, -7, 0), 'LeftLeg': (14, 0, 0), 'LeftFoot': (-8, 0, 10), 'RightUpLeg': (4, 7, 0), 'RightLeg': (8, 0, 0), 'RightFoot': (-26, 0, -14), 'Spine': (8, 0, 7 * d), 'Spine1': (6, 0, 9 * d), 'Neck': (6, 0, 0), 'Head': (10, 0, -6 * d)}; a.update(P.arm(-1, (40 + 14 * c, 4 + 12 * d), (76 + 12 * c, -8 + 14 * d))); a.update(P.arm(1, (40 - 14 * c, 4 - 12 * d), (76 - 12 * c, -8 - 14 * d))); return a


def wands(ph):
    s = alive.s_; a = alive.body(ph, 1.0, (0, 10)); u = .5 + .5 * s(ph, 6); a.update(P.arm(1, (50 + 60 * u, 30), (100 + 60 * u, 10))); a.update(P.arm(-1, (50 + 60 * u, 30), (100 + 60 * u, 10))); return a


def aim(c, make, target, p, yaw):
    """turns the arms until the tool has the height of the target, then moves the person until it touches it -> loop, place"""
    def tip(fn):
        o = []
        for k in range(6): c.points(fn(k / 6)); o.append((c.G[c.N['RightHand']] @ np.r_[c.tool, 1])[:3] + c.off)
        return R('z', yaw)[:3, :3] @ np.mean(o, 0)
    d = min(np.arange(-46, 47, 2.0), key=lambda d: abs(tip(make(d))[2] + p[2] - target[2]) + .0004 * abs(d)); fn = make(d); t = tip(fn); q = np.array([target[0] - t[0], target[1] - t[1], p[2]]); print('   tool', c.id, 'arms', d, 'moved', (q - p).round(2), 'height off', round(float(t[2] + p[2] - target[2]), 3)); return fn, q


def crew(C, ms):
    """everybody who works here; needs the person materials of people.py"""
    lib, tabs = lib_coll('LIB crew'), lib_coll('LIB loops'); O, Y, L = ((.95, .17, .008), 'Orange'), ((.80, .74, .02), 'Yellow'), ((.42, .85, .03), 'Lime'); W_ = lambda i, *a, **k: P.Char(dict(id=i, acc=a, **k)); hat = lambda c, *a: equip(c, 'hat', *a)
    A = [('welder', equip(W_('w0'), 'shield', 'torch'), lambda p: kneel(p, (88, 2), (100, -14), 24), Y, (1.82, .22, DECK), pi), ('grinder', hat(W_('w1'), 'grinder'), lean, O, (-19.76, .42, DECK2), pi - .25), ('valve', hat(W_('w2', grip=True)), crank, L, (22.0, .28, G0), pi), ('wands', hat(W_('w3', grip=True), 'wand'), wands, O, (-51.6, .15, G0), pi / 2), ('chief', hat(W_('w4', 'glasses'), 'tablet'), lambda p: alive.talk(p, .1, 1.2, 16), L, (-26.6, .02, G0), pi / 2 + .5), ('mate', hat(W_('w3')), alive.listen, O, (-25.6, .10, G0), -pi / 2 - .3), ('radio', hat(W_('w2', 'phone')), alive.call, Y, (9.6, .34, G0), pi * .8), ('pointer', hat(W_('w1')), alive.point, O, (32.6, .12, G0), pi * .75), ('look', hat(W_('w0')), lambda p: alive.up(p, .2), L, (33.7, .22, G0), pi * .6)]
    for tag, c, fn, mm, p, yaw in A:
        if tag == 'welder': fn, p = aim(c, lambda d: (lambda ph: kneel(ph, (88 + d, 2), (100 + d, -14), 24)), WELD + (0, -.02, .03), p, yaw)
        if tag == 'grinder': fn, p = aim(c, lambda d: (lambda ph: lean(ph, d)), GRIND + (0, -.02, .02), p, yaw)
        old = alive.P_MATS[0]; alive.P_MATS[0] = worker_mats(ms, c, *mm); keep = alive.VAR; alive.VAR = 1; alive.loops(lib, tabs, 'w_' + tag, c, fn, len(tag)); alive.VAR = keep; alive.P_MATS[0] = old; o = lib.objects[f'0_w_{tag}']; me = o.data; r = (c.points({}) * 1.75 / (c.crown - min(v[:, 2].min() for v, *_x in c.rest))).astype(np.float32); at = me.attributes.new('rest', 'FLOAT_VECTOR', 'POINT'); at.data.foreach_set('vector', r.ravel()) if len(r) == len(me.vertices) else print('rest does not fit', tag); lib.objects.unlink(o); C.objects.link(o); o.name = 'Crew ' + tag; o['nokeep'] = 1; q = np.array(p, float); place(o, q, yaw)
    return len(A)


# ---------------------------------------------------------------------------------------------------- everything together
def build(C, ms=None):
    M = materials(); one = lambda n, fn, *a: (lambda m: (fn(m, *a), place(m.obj(n, M, C)))[1])(MB()); one('Main Pipe', main_pipe); one('Small Pipes', small_pipes); one('Weld Platform', platform, -.35, 4.15, -.36, .60, DECK); one('Grind Platform', platform, -21.4, -18.0, -.36, .60, DECK2); one('Bollards', bollards); one('Barriers', barriers); one('Arrow Board', arrow_board); one('Pipe Bridge', bridge); one('Stock', stock); one('Generator', generator, -13.2, -.28); m = MB(); reel(m, (3.62, .12, DECK + .40)); bottles(m, (.02, -.08, DECK)); welding_machine(m, (2.95, -.02, DECK)); reel(m, (-10.4, -.16, G0 + .46), .42); welding_machine(m, (-18.5, -.05, DECK2)); reel(m, (6.0, -.12, G0 + .46), .42)
    c = np.linspace(0, 1, 26)[:, None]; hand = WELD + (.05, -.16, .10); a0 = np.array([2.78, .16, DECK + .24]); q = a0 * (1 - c) + hand * c; q[:, 2] -= .30 * np.sin(c[:, 0] * pi); q[:, 1] += .16 * np.sin(c[:, 0] * pi); m.add(tube(q, .013, 8), RUBBER, smooth=True); place(m.obj('Site Tools', M, C)); xs = np.arange(-7.6, 9.6, 2.4); one('Light Bars', light_bars, xs, -.62, 2.86); m = MB(); [balloon(m, x, y) for x, y in ((-34.4, -.52), (15.0, -.56))]; place(m.obj('Light Balloons', M, C))
    f, r = fan_parts(); fm, rm = f.mesh('Fan Housing', M), r.mesh('Fan Rotor', M); rng = np.random.default_rng(4); fr = np.array([1, camera.FRAMES], np.float32); T1 = (camera.FRAMES - 1) / camera.FPS
    for i, x in enumerate(xs):
        o = bpy.data.objects.new(f'Fan Housing {i}', fm); C.objects.link(o); place(o, (x, -.44, 1.52)); s = rng.uniform(4.2, 7.5) * 2 * pi / 3 * (1 if i % 3 else -1); o = bpy.data.objects.new(f'Fan Rotor {i}', rm); C.objects.link(o); place(o, (x, -.62, 1.52)); o.rotation_mode = 'YXZ'; z = o.rotation_euler[2]; a = rng.uniform(0, 6); camera.key(o, 'rotation_euler', np.array([[0, a, z], [0, a + s * T1, z]]), fr)
    # the excavator: slew, boom, stick and bucket move by keys; the bucket hangs over the flight path when the camera comes
    parts = digger(); names = ('Digger Tracks', 'Digger Cab', 'Digger Boom', 'Digger Stick', 'Digger Bucket'); ob = [b.obj(n, M, C) for b, n in zip(parts, names)]; place(ob[0], (-41.2, -.22, G0))
    for a, b, off in ((1, 0, (0, 0, .42)), (2, 1, (.52, 0, .40)), (3, 2, (1.62, 0, .44)), (4, 3, (1.02, 0, 0))): ob[a].parent = ob[b]; ob[a].location = off
    t = np.arange(0, camera.FRAMES, 6) / camera.FPS; F = (t * camera.FPS + 1).astype(np.float32); w = lambda k, f=0.0: np.sin(2 * pi * (t - 28.0) / k + f); Z = np.zeros(len(t)); camera.key(ob[1], 'rotation_euler', np.c_[Z, Z, math.radians(62) + .22 * w(9.0)], F); camera.key(ob[2], 'rotation_euler', np.c_[Z, math.radians(-52) + .07 * w(7.0, .5), Z], F); camera.key(ob[3], 'rotation_euler', np.c_[Z, math.radians(30) + .10 * w(6.0, 1.0), Z], F); camera.key(ob[4], 'rotation_euler', np.c_[Z, math.radians(35) + .35 * w(5.0), Z], F)
    # light
    lit = lambda n, k, p, e, col, s, **kw: place_light(light(n, k, (0, 0, 0), e, col, s, C, **kw), p); L = [lit(f'Site Bar {i}', 'POINT', (x, -.28, 2.70), 48, (1.0, .70, .22) if i % 2 else (.62, .84, 1.0), .16) for i, x in enumerate(xs) if i % 2 == 0 or i % 4 == 1]; [lit(f'Site Balloon {i}', 'POINT', (x, y, 4.45), 620, (.90, .95, 1.0), .42) for i, (x, y) in enumerate(((-34.4, -.52), (15.0, -.56)))]; [lit(f'Bridge Lamp {i}', 'POINT', (X1 + dx, y, 4.45), 46, col, .10) for i, (dx, y, col) in enumerate(((-.9, 2.2, (.06, .28, 1.0)), (.9, 4.6, (1.0, .36, .05)), (-.9, 7.4, (.06, .28, 1.0)), (.9, 10.2, (1.0, .36, .05))))]; [lit(f'Site Amber {i}', 'POINT', (x, -.95, 1.2), 10, (1.0, .40, .04), .08) for i, x in enumerate((-50, -26, 12, 28))]
    fr = np.arange(1, camera.FRAMES + 1, dtype=np.float32); on = [(18, 26.7), (26.9, 28.95), (29.1, 31.4), (31.8, 40)]; k = flicker(5, on); arc = lit('Welding Arc', 'POINT', WELD + (.0, .10, .13), 100, (.46, .70, 1.0), .03); camera.key(arc.data, 'energy', (330 * k)[:, None], fr, single=True); k2 = flicker(6, [(18, 42)], .7); g = lit('Grinder Glow', 'POINT', GRIND + (.25, .15, .10), 60, (1.0, .52, .14), .05); camera.key(g.data, 'energy', (55 * k2)[:, None], fr, single=True)
    core = emat('Arc Core', (.62, .82, 1.0), 2400.0, False); b = MB(); b.add(sphere(.012, 10, 8), 0); o = place(b.obj('Arc Core', [core], C), WELD + (0, 0, .012)); camera.key(o, 'scale', np.repeat(np.maximum(k, .02)[:, None] * 1.3, 3, 1), fr); o['nokeep'] = 1; o.visible_shadow = False
    rs = np.random.default_rng(77); n = 2600; d = rs.normal(0, 1, (n, 3)) * (1.15, .95, .75) + (0, .55, .75); sp = rs.gamma(2.2, 1.15, n) + .4; V = d / np.linalg.norm(d, axis=1)[:, None] * sp[:, None]; particles('Weld Sparks', C, WELD, V, rs.uniform(.35, 1.15, n), rs.random(n), rs.uniform(.0022, .0052, n), spark_mat('Weld Spark', (1.0, .84, .52), (1.0, .42, .08), (.85, .10, .014), 140.0), G0 + .01)
    n = 2600; a = rs.normal(0, .10, n); e = rs.normal(.17, .085, n); sp = rs.normal(8.8, 1.5, n).clip(4, 13); q = .62 + a; V = np.c_[np.cos(q) * np.cos(e), np.sin(q) * np.cos(e), np.sin(e)] * sp[:, None]; particles('Grinder Sparks', C, GRIND, V, rs.uniform(.30, .85, n), rs.random(n), rs.uniform(.0020, .0044, n), spark_mat('Grind Spark', (1.0, .74, .34), (1.0, .38, .06), (.80, .09, .012), 100.0), G0 + .01, 1.5, 3.4)
    smoke(C, WELD + (0, -.02, .04), (.16, .24, .36), 'Weld Smoke'); smoke(C, GRIND + (.1, 0, .04), (.20, .12, .06), 'Grind Smoke'); k = crew(C, ms) if ms else 0; print('worksite', len(C.all_objects), 'objects, faces', sum(len(o.data.polygons) for o in C.all_objects if o.type == 'MESH'), 'crew', k); return C


def place_light(o, p): o.location = world(np.asarray(p, float)); return o


if __name__ == '__main__':
    import city, mats as MT, look, time; t = time.time(); reset(); s = bpy.context.scene; ms = P.mats(); alive.P_MATS[0] = ms; build(coll('WORKSITE'), ms); city.sky(s); m = MB(); m.add(box(130, 9, .02, (0, 0, .015)), 0); place(m.obj('Test Ground', [mat('Test Ground', lambda nt: nt.bsdf(nt.mix(nt.noise(nt.node('ShaderNodeTexCoord').outputs['Object'], 3, 6), (.035, .036, .04), (.075, .075, .08)), .6))], coll('TEST'))); MT.add_fog(); camera.bake(s, coll('CAM')); s.frame_end = camera.FRAMES; look.cycles(s, 32, (1280, 720), mblur=True); look.compositor(s); [camera.key(s, 'view_settings.exposure', camera.T_()['exposure'][:, None], np.arange(1, camera.FRAMES + 1, dtype=np.float32), single=True)]; save(f'{CACHE}/worksite.blend'); print(round(time.time() - t, 1), 's')
