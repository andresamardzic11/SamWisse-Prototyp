"""The one-take: 120 s, 24 fps, no cut.   Space -> through a cloud -> promenade -> boulevard -> metro -> Sagrada Familia -> Avinguda Diagonal -> Torre Glories -> space.

The part inside the city is ONE smooth curve. It is computed in the coordinate frame of the metro set, because the metro is where the film
secretly jumps from Placa de Tetuan to the Sagrada Familia: the closed train (and the camera inside it) is moved between two frames.
The fall from space and the climb back are exponential: every second the distance to the city shrinks (grows) by the same factor.

To change the flight edit WAY below: (time in s, position, look-at point, lens in mm, exposure).   python camera.py   prints speeds and clearances.
"""
import math
import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.ndimage import gaussian_filter1d
import flightplan as fp

FPS, SECONDS = 24, 120
FRAMES = FPS * SECONDS
T_ARC, T_GATE, T_METRO, T_POND = 22.6, 41.0, 41.6, 55.4      # Arc de Triomf, top of the metro stairs, underground, out of the metro again
_OLD, _NEW = [15.6, 30.2, 56.3, 75.2, 86.2], [13.4, 23.2, 41.0, 55.0, 62.6]
at = lambda t: float(np.interp(t, _OLD, _NEW))                       # times of the first version of the film -> times of this one (metro set, traffic lights ...)
T_JUMP = round(at(65.5) * FPS) / FPS          # the invisible cut, in the middle of the tunnel
T_SPLINE = at(83.2)        # from here on nothing is in the way
T_DIVE, T_CLIMB = 12.6, 99.2      # end of the fall, begin of the climb
D0, D1, D_END = 2.5e6, 62.0, 2.9e6      # metres from the target: first frame, end of the fall, last frame

# ---- metro set frames: local x = travel direction, y = left, z = up, origin = top of the entrance stairs
A_ORG = np.array([*fp.uv(552.0, -2.0), .14]); A_ANG = math.atan2(fp.U[1], fp.U[0])
EXIT_LOCAL = np.array([104.0, .4, 0.0]); B_EXIT = np.array([-176.4, 957.8, .14]); B_ANG = math.atan2(-.657, -.754)


def rot(a): c, s = math.cos(a), math.sin(a); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])


B_ORG = B_EXIT - rot(B_ANG) @ EXIT_LOCAL
to_A = lambda p: (np.asarray(p, float) - A_ORG) @ rot(A_ANG)          # world -> local
to_B = lambda p: (np.asarray(p, float) - B_ORG) @ rot(B_ANG)
from_A = lambda q: np.asarray(q, float) @ rot(A_ANG).T + A_ORG
from_B = lambda q: np.asarray(q, float) @ rot(B_ANG).T + B_ORG

STAIR_A, STAIR_B = (0.0, 12.0, -1.7, 1.7), (95.5, 102.3, -1.25, 2.05)     # openings in the street: x0, x1, y0, y1


def openings():
    import shapely
    return [shapely.Polygon([f([x, y, 0])[:2] for x, y in ((a, c), (b, c), (b, d), (a, d))]) for f, (a, b, c, d) in ((from_A, STAIR_A), (from_B, STAIR_B))]


uv = lambda u, v, z: to_A([*fp.uv(u, v), z])                          # boulevard coordinates
M = lambda x, y, z: np.array([x, y, z], float)                        # metro coordinates
W = lambda x, y, z: to_B([x, y, z])                                   # world coordinates near the basilica
_g = np.array([math.cos(fp.SF_ANGLE), math.sin(fp.SF_ANGLE)]); _n = np.array([-_g[1], _g[0]])


def sf(phi, r, z):
    """around the basilica: phi 0 = in front of the Nativity facade (NE), 90 = Glory facade (SE), 180 = Passion (SW), 270 = apse (NW)"""
    a = math.radians(phi); return W(*(fp.SF + r * (math.cos(a) * _n + math.sin(a) * _g)), z)


DG = lambda s, o, z: W(*fp.diag(s, o), z)       # Avinguda Diagonal: metres along the avenue, metres to the left
TG = fp.GLORIES                                         # Torre Glories
tg = lambda deg, r, z: W(*(TG + r * np.array([math.cos(math.radians(deg)), math.sin(math.radians(deg))])), z)
ease = lambda x: (lambda u: u * u * u * (u * (u * 6 - 15) + 10))(np.clip(x, 0, 1))


def dive(t):
    """fall from space towards the promenade -> (position, look-at) in the frame of the metro set"""
    t = np.atleast_1d(np.asarray(t, float)); a = 2.6; run = lambda x: np.where(x < a, x * x / (2 * a), x - a / 2); k = math.log(D0 / D1) / float(run(np.array(T_DIVE))); D = D0 * np.exp(-k * run(np.clip(t, 0, T_DIVE + 1.2))); l = np.log10(D)
    el = np.radians(np.interp(l, [1.7, 2.0, 2.5, 3.0, 3.6, 4.6, 5.6, 6.4], [3.0, 5.0, 13, 27, 43, 47, 43, 37])); tw = np.radians(np.interp(l, [1.8, 2.6, 3.6, 5.0, 6.4], [0, -1.5, -9, -20, -30])); G = np.array([*fp.uv(-338, 0), 6.5]); u, v = np.append(fp.U, 0), np.append(fp.V, 0)
    p = G + D[:, None] * (np.cos(el)[:, None] * (-u * np.cos(tw)[:, None] + v * np.sin(tw)[:, None]) + np.sin(el)[:, None] * np.array([0, 0, 1.0])); f = G - p; f /= np.linalg.norm(f, axis=1)[:, None]
    up = np.radians(np.interp(l, [1.8, 2.3, 3.2, 4.2, 5.4, 6.4], [1.2, 2.0, 5.0, 1.0, 2.0, 7.5])); h = np.hypot(f[:, 0], f[:, 1]); e = np.arcsin(f[:, 2]) + up; g = np.c_[f[:, 0] / h * np.cos(e), f[:, 1] / h * np.cos(e), np.sin(e)]; return to_A(p), to_A(p + g * 100)


def climb(t):
    """from the top of Torre Glories back into space, looking back at the city"""
    t = np.atleast_1d(np.asarray(t, float)); x = t - T_CLIMB; b = 2.4; T1 = 114.8 - T_CLIMB; c = 3.4; a0 = 95.0; run = lambda x: np.where(x < b, x * x / (2 * b), np.where(x < T1 - c, x - b / 2, T1 - c - b / 2 + (lambda y: y - y * y / (2 * c))(np.minimum(x - T1 + c, c)))); k = math.log(D_END / a0) / float(run(np.array(T1))); D = a0 * np.exp(k * run(np.maximum(x, 0))) * (1 + .010 * np.maximum(t - 113, 0)); l = np.log10(D)
    el = np.radians(np.interp(l, [1.97, 2.6, 3.2, 4.0, 5.0, 6.4], [28, 34, 42, 46, 42, 35])); az = np.radians(np.interp(l, [1.97, 2.6, 3.6, 5.0, 6.4], [-2, 12, 28, 40, 48])); G = np.array([*TG, 118.0]) * (1 - ease((l - 2.3) / 1.4))[:, None] + np.array([150., 500., 0.0]) * ease((l - 2.3) / 1.4)[:, None]
    p = G + D[:, None] * np.c_[np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), np.sin(el)]; f = G - p; f /= np.linalg.norm(f, axis=1)[:, None]; up = np.radians(np.interp(l, [2, 3, 4.6, 5.6, 6.4], [0, 3.0, 0.5, 4.0, 9.0]) + 1.6 * ease((t - 113) / 7)); h = np.hypot(f[:, 0], f[:, 1]); e = np.arcsin(f[:, 2]) + up; g = np.c_[f[:, 0] / h * np.cos(e), f[:, 1] / h * np.cos(e), np.sin(e)]; return to_B(p), to_B(p + g * 100)


_d = lambda t: tuple(x[0] for x in dive(t)); _c = lambda t: tuple(x[0] for x in climb(t))
WAY = [   # t, position, look at, lens, exposure
    # A - the last moment of the fall from space (see dive)
    (0.0,  *_d(11.0), 24, 1.00), (3.0, *_d(11.0), 24, 1.00), (7.6, *_d(11.0), 24, 0.95), (11.0, *_d(11.0), 24, 0.95), (11.5, *_d(11.5), 23.5, 1.0), (12.0, *_d(12.0), 23, 1.02), (12.4, *_d(12.4), 23, 1.05),
    # B - promenade and Arc de Triomf
    (13.6, uv(-340, .4, 6.4),     uv(-70, 0, 9.0),      22, 1.08),
    (15.2, uv(-268, 1.4, 4.2),    uv(0, 0, 9.5),        21, 1.10),
    (17.6, uv(-168, -1.7, 3.1),   uv(0, 0, 9.0),        21, 1.10),
    (19.8, uv(-86, .7, 3.0),      uv(0, 0, 10.5),       20, 1.05),
    (21.7, uv(-22, .2, 4.1),      uv(34, 0, 8.2),       20, 1.05),
    (22.6, uv(8, 0, 4.7),         uv(90, -1.0, 4.4),    21, 1.05),
    # C - Passeig de Sant Joan: low, fast, leaning into the curves
    (24.2, uv(56, .8, 4.0),       uv(150, 0, 3.4),      21, 1.05),
    (26.0, uv(112, 2.9, 3.9),     uv(205, -.6, 3.0),    21, 1.05),
    (27.9, uv(172, -.8, 3.3),     uv(258, .2, 2.3),     21, 1.05),
    (29.5, uv(217, -3.0, 3.3),    uv(263, .1, 1.7),     22, 1.02),
    (31.2, uv(251, -3.1, 3.0),    uv(280, .3, 1.9),     22, 1.00),
    (32.8, uv(291, -2.8, 3.4),    uv(360, -1.0, 2.8),   21, 1.03),
    (34.6, uv(346, .6, 4.1),      uv(436, 1.2, 3.4),    21, 1.05),
    (36.5, uv(408, 1.9, 3.8),     uv(500, -2.0, 3.2),   21, 1.05),
    (38.4, uv(466, -1.9, 3.2),    uv(553, -2.3, 2.6),   21, 1.05),
    (39.75, uv(506, -2.0, 3.35),  uv(556, -2.0, .4),    21, 1.00),
    (41.0, uv(543, -2.0, 2.5),    uv(560.5, -2.0, -3.6), 20, 0.80),
    # D - metro: stairs, hall, platform, train, platform, escalator
    *[(at(t), p, q, ln, ex) for t, p, q, ln, ex in (
        (57.6, M(5.6, 0, -1.25),      M(18, 0, -3.8),       19, 0.55),
        (59.0, M(16.0, 0, -2.90),     M(27, .1, -4.5),      19, 0.45),
        (60.4, M(27.0, .3, -4.05),    M(38, -.5, -8.2),     19, 0.45),
        (61.6, M(36.6, .1, -7.75),    M(44.5, -4.0, -7.9),  19, 0.45),
        (62.7, M(43.2, -2.6, -7.70),  M(49, -4.9, -7.8),    18, 0.45),
        (63.8, M(46.6, -4.55, -7.62), M(62, -4.6, -7.85),   18, 0.45),
        (66.4, M(56.5, -4.6, -7.60),  M(74, -4.6, -7.85),   18, 0.45),
        (68.9, M(67.2, -4.55, -7.62), M(77, -4.0, -7.8),    18, 0.45),
        (70.4, M(74.2, -3.30, -7.70), M(81, -.3, -7.3),     18, 0.45),
        (71.8, M(80.8, -.35, -7.35),  M(93, -.42, -3.4),    19, 0.45),
        (73.6, M(92.6, -.42, -3.9),   M(105, -.35, 4.2),    19, 0.60),
        # E - Sagrada Familia
        (75.2, M(103.6, -.35, 1.9),   W(-262, 884, 34),     19, 0.70),
        (77.6, W(-187.5, 948.2, 1.9), W(-272, 876, 44),     19, 0.62),
        (80.2, W(-213, 926, 1.25),    W(-276, 872, 48),     19, 0.55),
        (83.2, W(-243, 898, 5.5),     W(-280, 868, 40),     20, 0.50),
        (86.2, sf(4, 62, 22),         sf(0, 26, 40),        21, 0.45))],
    (64.7, sf(18, 60, 62),        sf(8, 16, 78),        22, 0.45),
    (67.0, sf(62, 70, 106),       sf(20, 2, 116),       22, 0.45),
    (69.4, sf(118, 66, 140),      sf(100, 1, 142),      23, 0.45),
    (71.7, sf(180, 60, 166),      sf(180, 0, 158),      24, 0.45),
    (73.9, sf(238, 68, 184),      sf(232, 0, 160),      24, 0.50),
    (76.0, sf(292, 84, 172),      sf(300, 26, 120),     23, 0.60),
    # F - down again: Carrer de la Marina, left turn, under the trees of Avinguda Diagonal
    (78.0, W(-240, 922, 128),     W(-60, 690, 12),      22, 0.80),
    (80.0, W(-150, 797, 66),      W(28, 596, 8),        21, 0.95),
    (81.6, W(-76, 720, 34),       W(84, 612, 10),       21, 1.00),
    (82.9, W(-8, 657, 20.5),      DG(130, -1, 6),       21, 1.02),
    (84.2, W(58, 624, 15),        DG(190, -2, 4.5),     21, 1.05),
    (85.4, DG(88, 2.2, 9.6),      DG(215, -2, 3.8),     21, 1.05),
    (86.6, DG(140, -2.0, 4.6),    DG(245, -1.4, 3.6),   21, 1.05),
    (88.2, DG(205, -1.2, 3.4),    DG(305, -2.2, 3.6),   21, 1.05),
    (90.0, DG(281, -2.8, 3.5),    DG(385, -1.4, 4.2),   21, 1.05),
    (91.7, DG(355, -1.5, 3.8),    DG(465, -1.6, 9.0),   21, 1.05),
    # G - Torre Glories
    (93.1, DG(424, -1.6, 7.6),    tg(200, 10, 62),      21, 1.00),
    (94.6, DG(508, -4, 24),       tg(200, 4, 78),       21, 0.95),
    (96.1, W(660, 770, 54),       W(*TG, 88),           21, 0.90),
    (97.7, W(812, 754, 98),       W(*TG, 100),          21, 0.85),
    (99.2, tg(-64, 97, 146),      W(*TG, 110),          22, 0.85),
    (100.4, tg(-22, 112, 176),    W(*TG, 114),          22, 0.85),
    *[(t, *_c(t), 22 + (t - 101.2) * .3, .86 + (t - 101.2) * .02) for t in (101.4, 101.9, 102.4, 102.9, 103.4, 103.9, 104.4, 104.9, 105.4)],
    (112.0, *_c(105.4), 24, 1.00), (120.0, *_c(105.4), 25, 1.00),
]


def track(sway=1.0):
    """-> dict with per-frame arrays: local/world position, rotation matrices, lens, exposure"""
    tk = np.array([w[0] for w in WAY]); P = np.array([w[1] for w in WAY]); L = np.array([w[2] for w in WAY]); t = np.arange(-FPS * 2, FRAMES + FPS * 2) / FPS
    # centripetal feel without overshoot: monotone interpolation in time, then smoothing keeps the acceleration gentle
    # in the open air around the towers a real spline flies rounder circles; it takes over between T_SPLINE and the next point
    def curve(Y, s):
        u = np.clip(t, 0, SECONDS); y = PchipInterpolator(tk, Y)(u); k = (tk >= T_SPLINE - 2.7) & (tk < 103); w = np.clip((u - T_SPLINE) / 2.2, 0, 1)[:, None]; w = w * w * (3 - 2 * w)
        return smooth(y * (1 - w) + CubicSpline(tk[k], Y[k], bc_type='natural')(np.clip(u, tk[k][0], tk[k][-1])) * w, s)
    tight = np.interp(t, [0, T_GATE - 1.5, T_METRO, at(75), at(79), at(86.2), 75, 80, 92, 96, 120], [10, 9, 5, 5, 7, 13, 20, 13, 10, 16, 16])      # smoothing radius in frames, small in the narrow metro
    def smooth(y, s): lv = [5, 8, 13, 21]; ys = np.stack([gaussian_filter1d(y, k * s, axis=0, mode='nearest') for k in lv]); w = np.clip(tight, lv[0], lv[-1]); i = np.clip(np.searchsorted(lv, w, side='right') - 1, 0, len(lv) - 2); f = ((w - np.array(lv)[i]) / (np.array(lv)[i + 1] - np.array(lv)[i]))[:, None]; k = np.arange(len(t)); return ys[i, k] * (1 - f) + ys[i + 1, k] * f
    p = curve(P, 1.0); q = curve(L, 1.15); ln = gaussian_filter1d(PchipInterpolator(tk, [w[3] for w in WAY])(np.clip(t, 0, SECONDS)), 14); ex = gaussian_filter1d(PchipInterpolator(tk, [w[4] for w in WAY])(np.clip(t, 0, SECONDS)), 10)
    unit = lambda a: a / np.linalg.norm(a, axis=1, keepdims=True); f = unit(gaussian_filter1d(unit(q - p), 4, axis=0))
    (pd, qd), (pc, qc) = dive(t), climb(t); w = ease((t - 11.3) / 1.5)[:, None]; p = pd * (1 - w) + p * w; f = unit(unit(qd - pd) * (1 - w) + f * w); w = ease((t - 101.0) / 1.8)[:, None]; p = p * (1 - w) + pc * w; f = unit(f * (1 - w) + unit(qc - pc) * w)
    yaw = np.unwrap(np.arctan2(f[:, 1], f[:, 0])); pit = np.arcsin(f[:, 2]); vel = np.gradient(p, 1 / FPS, axis=0); acc = np.gradient(vel, 1 / FPS, axis=0); left = np.c_[-np.sin(yaw), np.cos(yaw)]
    # lean into the curves: sideways acceleration as the passenger feels it; upright in the metro and in space
    lean = np.interp(t, [0, 12, 14, T_GATE - 1.2, T_GATE + .6, at(80), at(86), 79, 81, 92, 97, 100, 103], [0, 0, 1, 1, .25, .25, .5, .7, 1.1, 1.1, .7, .4, 0]); roll = gaussian_filter1d(np.clip(np.arctan2((acc[:, :2] * left).sum(1), 9.81) * lean, -.44, .44), 9)
    n = lambda a, b, c: np.sin(t * a + c) * .6 + np.sin(t * b + 2 * c) * .4; amp = np.interp(t, [0, 9, 14, T_GATE, T_METRO, at(76), at(80), 72, 82, 93, 99, 103], [.0, .1, 1.1, 1.1, .8, .8, .8, .5, 1.1, 1.1, .4, 0]) * sway
    yaw = yaw + .0036 * n(2.1, 3.5, .3) * amp; pit = pit + .0032 * n(2.6, 4.1, 1.7) * amp; roll = roll + .006 * n(1.5, 2.4, 2.9) * amp; p = p + np.c_[n(1.9, 3.2, 4.1), n(1.7, 2.9, 5.3), n(2.3, 3.6, 6.1)] * (.035 * amp)[:, None]
    k = slice(FPS * 2, FPS * 2 + FRAMES); p, yaw, pit, roll, ln, ex, t = p[k], yaw[k], pit[k], roll[k], ln[k], ex[k], t[k]; b = t >= T_JUMP - 1e-6; wp = np.where(b[:, None], from_B(p), from_A(p)); wy = yaw + np.where(b, B_ANG, A_ANG)
    return dict(t=t, local=p, pos=wp, yaw=wy, pitch=pit, roll=roll, lens=ln, exposure=ex, after=b)


CLOUD_Z = 5200.0       # height of the cloud layer in which space and city are exchanged


def space_cuts():
    """frames (0-based) of the two exchanges between the globe and the modelled city, both inside a cloud"""
    z = T_()['pos'][:, 2]; h = FRAMES // 2; return int(np.argmax(z[:h] < CLOUD_Z)), h + int(np.argmax(z[h:] > CLOUD_Z))


def cloud_points(): return [T_()['pos'][i] for i in space_cuts()]


in_city = lambda t: (lambda a, b: (np.asarray(t) * FPS > a - .5) & (np.asarray(t) * FPS < b - .5))(*space_cuts())


_tr = None
def T_(): global _tr; _tr = _tr or track(); return _tr


def t_at_u(u):
    """time at which the camera passes boulevard coordinate u"""
    tr = T_(); m = (tr['t'] < T_METRO) & (tr['t'] > 12); cu = fp.to_uv(tr['pos'][m][:, :2])[0]; return np.interp(u, np.maximum.accumulate(cu), tr['t'][m])


def matrix(tr, i):
    y, p, r = tr['yaw'][i], tr['pitch'][i], tr['roll'][i]; f = np.array([math.cos(y) * math.cos(p), math.sin(y) * math.cos(p), math.sin(p)]); s = np.cross(f, (0, 0, 1)); s /= np.linalg.norm(s); u = np.cross(s, f); c, d = math.cos(r), math.sin(r); s2 = s * c + u * d; u2 = u * c - s * d; m = np.eye(4); m[:3, 0] = s2; m[:3, 1] = u2; m[:3, 2] = -f; m[:3, 3] = tr['pos'][i]; return m


def bake(scene, coll):
    """camera with one key per frame; the jump inside the tunnel is a hard step, so motion blur never sees it"""
    import bpy
    from mathutils import Matrix
    tr = T_(); c = bpy.data.cameras.new('One Take'); o = bpy.data.objects.new('One Take', c); coll.objects.link(o); scene.camera = o; c.clip_start = .04; c.clip_end = 2e7; c.sensor_width = 36; o.rotation_mode = 'QUATERNION'; n = len(tr['t']); fr = np.arange(1, n + 1, dtype=np.float32); qs = np.array([Matrix(matrix(tr, i)[:3, :3].tolist()).to_quaternion() for i in range(n)])
    for i in range(1, n):
        if qs[i] @ qs[i - 1] < 0: qs[i] *= -1
    jump = int(np.argmax(tr['after'])); key(o, 'location', tr['pos'], fr, jump); key(o, 'rotation_quaternion', qs, fr, jump); key(c, 'lens', tr['lens'][:, None], fr, single=True); key(scene.view_settings, 'exposure', None, fr) if False else None
    scene['exposure_curve'] = [float(x) for x in tr['exposure']]; return o


def key(ob, path, val, fr, jump=None, single=False, interp='LINEAR'):
    """fast f-curves from arrays"""
    import bpy
    from bpy_extras import anim_utils
    if ob.animation_data is None: ob.animation_data_create()
    ad = ob.animation_data
    if ad.action is None: ad.action = bpy.data.actions.new(f'{ob.name} {path}'); ad.action_slot = ad.action.slots.new(ob.id_type, ob.name)
    bag = anim_utils.action_ensure_channelbag_for_slot(ad.action, ad.action_slot); val = np.asarray(val, float).reshape(len(fr), -1)
    if jump: fr = np.insert(np.asarray(fr, float), jump, fr[jump] - .5); val = np.insert(val, jump, val[jump] - .5 * (val[jump + 1] - val[jump]), axis=0)     # step half-way between two frames, outside of every shutter interval
    it = bpy.types.Keyframe.bl_rna.properties['interpolation'].enum_items
    for i in range(val.shape[1]):
        c = bag.fcurves.new(path, index=0 if single else i); c.keyframe_points.add(len(fr)); co = np.empty(2 * len(fr), np.float32); co[0::2] = fr; co[1::2] = val[:, i]; c.keyframe_points.foreach_set('co', co); c.keyframe_points.foreach_set('interpolation', np.full(len(fr), it[interp].value, np.int32))
        if jump: c.keyframe_points[jump - 1].interpolation = 'CONSTANT'
        c.update()


if __name__ == '__main__':
    tr = T_(); p = tr['local']; v = np.linalg.norm(np.diff(p, axis=0), axis=1) * FPS; yr = np.degrees(np.abs(np.diff(tr['yaw'] - np.where(tr['after'], B_ANG, A_ANG)))) * FPS; pr = np.degrees(np.abs(np.diff(tr['pitch']))) * FPS; acc = np.linalg.norm(np.diff(p, 2, axis=0), axis=1) * FPS ** 2
    print('space cuts at', [round(i / FPS, 2) for i in space_cuts()], 'jump', T_JUMP); print('  t     u/v or local x,y      z   km/h  yaw/s  pit/s   acc  lens  roll')
    for s in np.r_[np.arange(0, 12, 1), np.arange(12, 41, 1), np.arange(41, 57, 1), np.arange(57, 120, 1)]:
        i = int(s * FPS); a = tr['pos'][i]; u, w = fp.to_uv(a[:2]); where = f'u {u:7.1f} v {w:6.1f}' if s < T_METRO else f'x {p[i, 0]:7.1f} y {p[i, 1]:6.1f}' if s < T_POND else f'X {a[0]:7.1f} Y {a[1]:6.1f}'; print(f'{s:5.1f}  {where}  {a[2]:9.1f}  {v[i] * 3.6:7.0f}  {yr[i]:5.1f}  {pr[i]:5.1f}  {acc[min(i, len(acc) - 1)]:7.1f}  {tr["lens"][i]:4.1f}  {math.degrees(tr["roll"][i]):5.1f}')
