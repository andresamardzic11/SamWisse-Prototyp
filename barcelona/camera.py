"""The one-take: 120 s, 24 fps, no cut. The camera hunts a shooting star: out of space, through a cloud, in wild swings through the streets, down into the metro,
up between the towers of the Sagrada Familia, head first down again, under the trees of Avinguda Diagonal, around Torre Glories and back into space.

The part inside the city is ONE smooth curve. It is computed in the coordinate frame of the metro set, because the metro is where the film
secretly jumps from Placa de Tetuan to the Sagrada Familia: the closed train (and the camera inside it) is moved between two frames.
The fall from space and the climb back are exponential: every second the distance to the city shrinks (grows) by the same factor.

To change the flight edit WAY below: (time in s, position, lens in mm, exposure).   python camera.py   prints speeds and, after obstacles.py has run, how close the camera comes to things.
"""
import math
import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.ndimage import gaussian_filter1d
import flightplan as fp

FPS, SECONDS = 24, 120
FRAMES = FPS * SECONDS
T_ARC, T_GATE, T_METRO, T_POND = 21.9, 40.2, 40.8, 52.6      # Arc de Triomf, top of the metro stairs, underground, out of the metro again
_OLD, _NEW = [15.6, 30.2, 56.3, 75.2, 86.2], [13.4, 22.4, 40.2, 52.2, 57.0]
at = lambda t: float(np.interp(t, _OLD, _NEW))                       # times of the first version of the film -> times of this one (metro set, traffic lights ...)
T_JUMP = round(at(65.5) * FPS) / FPS          # the invisible cut, in the middle of the tunnel
T_DIVE, T_CLIMB = 12.6, 99.6      # end of the fall, begin of the climb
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


SL = lambda x, y, z: W(*(fp.SF + x * _g + y * _n), z)     # inside the plan of the basilica: x towards the Glory facade, y towards the Nativity facade and Carrer de la Marina (y = 77)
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
    t = np.atleast_1d(np.asarray(t, float)); x = t - T_CLIMB; b = 2.2; T1 = 114.8 - T_CLIMB; c = 3.4; a0 = 52.0; run = lambda x: np.where(x < b, x * x / (2 * b), np.where(x < T1 - c, x - b / 2, T1 - c - b / 2 + (lambda y: y - y * y / (2 * c))(np.minimum(x - T1 + c, c)))); k = math.log(D_END / a0) / float(run(np.array(T1))); D = a0 * np.exp(k * run(np.maximum(x, 0))) * (1 + .028 * np.maximum(t - 113, 0)); l = np.log10(D)
    el = np.radians(np.interp(l, [1.71, 2.0, 2.6, 3.2, 4.0, 5.0, 6.4], [36, 38, 40, 44, 46, 42, 35])); az = np.radians(PchipInterpolator([1.70, 1.80, 2.0, 2.3, 2.7, 3.3, 4.2, 5.2, 6.5], [-78, -44, -6, 16, 28, 36, 42, 46, 48])(np.clip(l, 1.70, 6.5))); G = np.array([*TG, 118.0]) * (1 - ease((l - 2.3) / 1.4))[:, None] + np.array([150., 500., 0.0]) * ease((l - 2.3) / 1.4)[:, None]
    p = G + D[:, None] * np.c_[np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), np.sin(el)]; f = G - p; f /= np.linalg.norm(f, axis=1)[:, None]; up = np.radians(np.interp(l, [2, 3, 4.6, 5.6, 6.4], [0, 3.0, 0.5, 4.0, 9.0]) + 1.6 * ease((t - 113) / 7)); h = np.hypot(f[:, 0], f[:, 1]); e = np.arcsin(f[:, 2]) + up; g = np.c_[f[:, 0] / h * np.cos(e), f[:, 1] / h * np.cos(e), np.sin(e)]; return to_B(p), to_B(p + g * 100)


_d = lambda t: dive(t)[0][0]; _c = lambda t: climb(t)[0][0]
WAY = [   # t, position, lens, exposure
    # A - end of the fall from space (see dive)
    (0.0, _d(11.0), 24, 1.00), (3.0, _d(11.0), 24, 1.00), (7.6, _d(11.0), 24, 0.95), (11.0, _d(11.0), 23, 0.95), (11.6, _d(11.6), 22, 1.0), (12.2, _d(12.2), 21, 1.02),
    # B - promenade: skims the heads, swings up over the lamps, falls, swings again and shoots through the Arc de Triomf
    (12.9, uv(-352, 0, 9.0), 19, 1.08),
    (13.7, uv(-312, -1.0, 3.0), 18, 1.10),
    (14.6, uv(-272, -6.5, 8.5), 19, 1.10),
    (15.6, uv(-232, -13.5, 17.0), 21, 1.05),
    (16.5, uv(-200, -9.0, 14.0), 21, 1.05),
    (17.4, uv(-162, 1.5, 3.4), 18, 1.10),
    (18.3, uv(-122, 9.0, 8.8), 19, 1.05),
    (19.2, uv(-88, 13.5, 17.5), 21, 1.02),
    (20.1, uv(-56, 7.0, 15.0), 21, 1.02),
    (21.0, uv(-21, .8, 6.6), 19, 1.05),
    (21.9, uv(17, -.6, 4.0), 18, 1.05),
    # C - Passeig de Sant Joan: along the balconies, across the crossing, past the welder, under the pipe bridge, over the tree tops, down into the metro
    (22.8, uv(52, 7.0, 9.5), 19, 1.05),
    (23.7, uv(82, 16.5, 16.8), 20, 1.02),
    (24.5, uv(108, 20.3, 15.6), 19, 1.05),
    (25.3, uv(136, 20.4, 13.6), 19, 1.05),
    (26.0, uv(159, 18.0, 13.0), 19, 1.05),
    (26.6, uv(178, 11.0, 10.2), 18, 1.05),
    (27.2, uv(197, 2.0, 5.0), 18, 1.05),
    (27.8, uv(215, -2.6, 2.9), 19, 1.03),
    (28.5, uv(233, -3.05, 2.7), 20, 1.00),
    (29.3, uv(249, -3.0, 2.6), 22, 1.00),
    (30.1, uv(262, -2.95, 2.55), 23, 0.98),
    (30.9, uv(278, -2.9, 2.6), 21, 1.00),
    (31.6, uv(298, -2.6, 2.9), 19, 1.03),
    (32.3, uv(321, -4.5, 5.6), 18, 1.05),
    (33.2, uv(349, -14.0, 17.2), 20, 1.00),
    (34.1, uv(376, -22.2, 22.6), 21, 0.98),
    (35.0, uv(404, -18.5, 20.5), 21, 1.00),
    (35.8, uv(431, -8.0, 12.6), 19, 1.05),
    (36.6, uv(459, .4, 4.2), 18, 1.05),
    (37.3, uv(481, 1.9, 4.0), 18, 1.05),
    (37.9, uv(499, .8, 9.6), 19, 1.05),
    (38.5, uv(514, -1.0, 12.4), 20, 1.02),
    (39.1, uv(527, -1.9, 10.8), 20, 1.00),
    (39.7, uv(538, -2.0, 6.6), 19, 0.95),
    (40.3, uv(548, -2.0, 2.5), 18, 0.80),
    # D - metro: stairs, hall, platform, train, platform, escalator
    *[(at(t), p, ln, ex) for t, p, ln, ex in (
        (57.6, M(5.6, 0, -.55),       18, 0.55),
        (59.0, M(16.0, 0, -2.90),     18, 0.45),
        (60.4, M(27.0, .3, -4.05),    18, 0.45),
        (61.6, M(36.6, .1, -7.75),    18, 0.45),
        (62.7, M(43.2, -2.6, -7.70),  18, 0.45),
        (63.8, M(46.6, -4.55, -7.62), 18, 0.45),
        (66.4, M(56.5, -4.6, -7.60),  18, 0.45),
        (68.9, M(67.2, -4.55, -7.62), 18, 0.45),
        (70.4, M(74.2, -3.30, -7.70), 18, 0.45),
        (71.8, M(80.8, -.35, -7.35),  18, 0.45),
        (73.6, M(92.6, -.42, -3.9),   18, 0.60),
        (75.2, M(103.6, -.35, 1.9),   18, 0.68))],
    # E - Sagrada Familia: over the pond, straight up the Nativity facade, between the bell towers, around the great tower
    (53.0, SL(6.8, 146, 2.0), 18, 0.62),
    (53.7, SL(4.6, 125, 1.15), 18, 0.58),
    (54.5, SL(4.2, 99, 4.6), 18, 0.52),
    (55.3, SL(3.0, 76, 19), 18, 0.48),
    (56.1, SL(1.6, 58, 44), 18, 0.45),
    (56.9, SL(.7, 44, 70), 18, 0.42),
    (57.7, SL(.8, 32, 90), 18, 0.42),
    (58.5, SL(8.0, 24, 105), 19, 0.42),
    (59.3, SL(20.5, 15, 118), 20, 0.42),
    (60.2, SL(27.5, -5, 131), 21, 0.43),
    (61.1, SL(18.5, -23, 143), 21, 0.43),
    (62.0, SL(-1.0, -29, 152), 21, 0.44),
    (62.9, SL(-21, -20, 161), 21, 0.45),
    (63.8, SL(-29, 0, 169), 21, 0.46),
    (64.7, SL(-20, 21, 178), 21, 0.48),
    (65.6, SL(1.0, 30, 185), 20, 0.52),
    # F - head first down to Carrer de la Marina, left turn, under the trees of Avinguda Diagonal
    (66.5, SL(24, 37, 180), 19, 0.58),
    (67.3, SL(45, 49, 154), 18, 0.68),
    (68.0, SL(66, 61, 112), 18, 0.80),
    (68.7, SL(92, 71, 62), 18, 0.92),
    (69.4, SL(121, 75.2, 24), 18, 1.02),
    (70.1, SL(152, 75.0, 7.2), 18, 1.05),
    (70.8, SL(183, 75.0, 4.0), 18, 1.05),
    (71.7, SL(217, 71.8, 11.6), 19, 1.05),
    (72.6, SL(247, 69.0, 16.8), 20, 1.03),
    (73.5, SL(279, 75.5, 14.8), 20, 1.03),
    (74.4, SL(312, 80.0, 12.0), 19, 1.05),
    (75.5, SL(346, 77.5, 12.0), 19, 1.05),
    (76.5, DG(3, 47, 14.5), 19, 1.05),
    (77.5, DG(35, 20, 15.8), 19, 1.05),
    (78.4, DG(66, 5, 14.6), 18, 1.05),
    (79.2, DG(95, -.8, 9.4), 18, 1.05),
    (80.0, DG(124, -1.8, 3.9), 18, 1.08),
    (80.8, DG(153, -4.4, 2.7), 18, 1.08),
    (81.6, DG(183, -13.4, 2.9), 18, 1.08),
    (82.4, DG(214, -14.9, 3.1), 18, 1.08),
    (83.2, DG(246, -13.4, 3.0), 18, 1.08),
    (84.0, DG(277, -4.6, 2.8), 18, 1.08),
    (84.8, DG(309, -.9, 3.0), 18, 1.08),
    (85.6, DG(341, -2.4, 3.2), 18, 1.08),
    (86.4, DG(375, -1.4, 4.6), 18, 1.08),
    (87.1, DG(408, -1.8, 8.8), 18, 1.05),
    # G - Torre Glories: catapulted up and in a corkscrew around it
    (87.9, DG(462, -4, 20), 19, 1.02),
    (88.9, DG(532, -14, 34), 20, 0.98),
    (90.0, DG(612, -28, 44), 20, 0.94),
    (91.1, DG(702, -48, 46), 20, 0.90),
    (92.1, DG(790, -72, 45), 20, 0.88),
    (93.0, DG(872, -104, 48), 20, 0.86),
    (93.8, tg(254, 44, 55), 20, 0.85),
    (94.6, tg(306, 36, 66), 19, 0.85),
    (95.4, tg(358, 35, 79), 19, 0.85),
    (96.2, tg(410, 35, 93), 19, 0.85),
    (97.0, tg(462, 35, 106), 19, 0.85),
    (97.8, tg(514, 35, 118), 19, 0.85),
    (98.6, tg(564, 36, 129), 20, 0.85),
    (99.4, tg(612, 40, 140), 21, 0.85),
    *[(t, _c(t), 21 + (t - 100.2) * .5, .86 + (t - 100.2) * .02) for t in (100.2, 100.8, 101.4, 102.0, 102.6, 103.2, 103.8, 104.4, 105.0)],
    (112.0, _c(105.0), 24, 1.00), (120.0, _c(105.0), 25, 1.00),
]
AHEAD = [(0, .7), (12, .65), (22, .62), (27.5, .75), (30, .95), (32, .6), (39, .5), (41, .75), (50.5, .8), (52.5, .6), (56, .55), (58, .8), (64, .9), (66, .55), (69, .6), (76, .6), (86, .65), (92, .8), (100, .7), (120, .7)]     # how many seconds the camera looks ahead along its own way
LOOK = [   # from, to, seconds to turn there, point, weight: things the camera must not miss
    (13.6, 20.6, 1.0, uv(4, 0, 12.0), .35),                # the Arc de Triomf
    (28.0, 30.7, .7, uv(265, -.9, 1.6), .55),              # the welder
    (32.6, 35.0, .8, uv(470, 0, 7.0), .55),                # the boulevard from above
    (53.0, 56.6, .8, SL(0, 25, 112), .62),                 # the towers
    (58.6, 60.5, .8, SL(0, 0, 150), .60),                  # the great tower with its cross
    (60.8, 62.45, .5, SL(-21, -3, 137), .82),              # the star of the Virgin Mary catches fire
    (62.6, 65.0, .6, SL(0, 0, 171), .78),                  # the cross
    (65.6, 67.6, .7, SL(120, 78, 20), .5),                 # the abyss
    (90.4, 99.6, 1.0, W(*fp.GLORIES, 92), .56)]            # Torre Glories
LEAN = [(23.7, 25.7, .6, -56), (33.5, 34.9, .7, 26), (57.2, 58.2, .4, 20), (87.0, 88.4, .7, -12), (116.5, 130, 6.0, 9)]     # from, to, seconds to get there, extra degrees of roll (positive = left wing down)


def window(t, a, b, r): return ease((t - a) / r + .5) * (1 - ease((t - b) / r + .5))


def smooth(y, s): return gaussian_filter1d(y, s, axis=0, mode='nearest')


def track(sway=1.0):
    """-> dict with per-frame arrays: local/world position, rotation matrices, lens, exposure"""
    tk = np.array([w[0] for w in WAY]); P = np.array([w[1] for w in WAY]); N = FPS * 3; t = np.arange(-N, FRAMES + N) / FPS; m0, m1 = at(57.6), at(75.2)
    def way(x):
        """the smooth curve through all points of WAY; monotone in the narrow metro so that it never swings into a wall"""
        k1, k2 = (tk > 10.5) & (tk <= at(60.4) + .01), (tk >= at(71.8) - .01) & (tk < 105.5); a = CubicSpline(tk[k1], P[k1], bc_type='natural')(np.clip(x, tk[k1][0], tk[k1][-1])); b = CubicSpline(tk[k2], P[k2], bc_type='natural')(np.clip(x, tk[k2][0], tk[k2][-1])); m = PchipInterpolator(tk, P)(np.clip(x, 0, SECONDS)); w1 = ease((x - m0) / .7)[:, None]; w2 = ease((x - m1 + .9) / .7)[:, None]; q = a * (1 - w1) + m * w1; return q * (1 - w2) + b * w2
    raw = way(t); inner = window(t, m0, m1, .8)[:, None]; city = smooth(raw, 3.2) * (1 - inner) + smooth(raw, 5.0) * inner; (pd, _), (pc, _) = dive(t), climb(t); w = ease((t - 11.3) / 1.4)[:, None]; p = pd * (1 - w) + city * w; w = ease((t - 100.2) / 1.6)[:, None]; p = p * (1 - w) + pc * w
    ln = gaussian_filter1d(PchipInterpolator(tk, [w[2] for w in WAY])(np.clip(t, 0, SECONDS)), 8); ex = gaussian_filter1d(PchipInterpolator(tk, [w[3] for w in WAY])(np.clip(t, 0, SECONDS)), 8)
    unit = lambda a: a / np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-9); path = lambda x: np.stack([np.interp(x, t, p[:, i]) for i in range(3)], 1); la = np.interp(t, *zip(*AHEAD)); f = unit(path(t + la) - p)
    for a, b, r, q, g in LOOK: w = window(t, a, b, r)[:, None] * g; f = unit(f * (1 - w) + unit(np.asarray(q) - p) * w)
    f = unit(smooth(f, 3.6)); (pd, qd), (pc, qc) = dive(t), climb(t); w = ease((t - 11.2) / 1.6)[:, None]; f = unit(unit(qd - pd) * (1 - w) + f * w); w = ease((t - 99.4) / 2.6)[:, None]; f = unit(f * (1 - w) + unit(qc - pc) * w)
    yaw = np.unwrap(np.arctan2(f[:, 1], f[:, 0])); pit = np.arcsin(np.clip(f[:, 2], -1, 1)); vel = np.gradient(p, 1 / FPS, axis=0); acc = np.gradient(vel, 1 / FPS, axis=0); left = np.c_[-np.sin(yaw), np.cos(yaw)]
    # lean into the curves: sideways acceleration as somebody on a rope feels it; upright in the metro and in space
    lean = np.interp(t, [0, 12, 13, T_GATE - .8, T_GATE + .8, m1, m1 + 1.2, 58, 66, 69, 90, 93, 100, 102.5], [0, 0, .85, .85, .35, .35, .8, .6, .6, .85, .85, .7, .5, 0]); roll = np.clip(np.arctan2(smooth((acc[:, :2] * left).sum(1), 4), 9.81) * lean, -.95, .95)
    for a, b, r, g in LEAN: roll = roll + math.radians(g) * window(t, a, b, r)
    roll = smooth(roll, 5.0) + SPIN(t)
    n = lambda a, b, c: np.sin(t * a + c) * .6 + np.sin(t * b + 2 * c) * .4; spd = np.linalg.norm(vel, axis=1); amp = np.interp(t, [0, 9, 13, T_GATE, T_METRO, m1, m1 + 1, 64, 70, 88, 99, 103], [.0, .2, 1.2, 1.2, .8, .8, 1.0, .7, 1.3, 1.3, .5, 0]) * sway; low = np.clip((spd - 14) / 22, 0, 1) * np.interp(t, [0, 12, 13, 64, 69, 90, 92], [0, 0, 1, .4, 1, 1, .25]) * sway
    yaw = yaw + .0042 * n(2.4, 4.1, .3) * amp + .0021 * n(17.3, 23.9, 1.1) * low; pit = pit + .0040 * n(2.9, 4.7, 1.7) * amp + .0024 * n(19.1, 26.3, 2.3) * low; roll = roll + .010 * n(1.7, 2.9, 2.9) * amp + .0036 * n(14.7, 21.1, .6) * low; p = p + np.c_[n(1.9, 3.2, 4.1), n(1.7, 2.9, 5.3), n(2.3, 3.6, 6.1)] * (.035 * amp)[:, None]
    k = slice(N, N + FRAMES); full = p; p, yaw, pit, roll, ln, ex, tt = p[k], yaw[k], pit[k], roll[k], ln[k], ex[k], t[k]; b = tt >= T_JUMP - 1e-6; wp = np.where(b[:, None], from_B(p), from_A(p)); wy = yaw + np.where(b, B_ANG, A_ANG)
    return dict(t=tt, local=p, pos=wp, yaw=wy, pitch=pit, roll=roll, lens=ln, exposure=ex, after=b, way=(t, full))


def SPIN(t):
    """the fall: leans to and fro after the star, then one full corkscrew turn above the city; a last lazy lean on the way out"""
    d = np.interp(t, [0, .8, 2.6, 4.6, 6.0, 120], [0, 0, 24, -20, 0, 0]); d = smooth(d, 14) if len(d) > 60 else d; return np.radians(d - 360 * ease((t - 6.2) / 5.4) + 16 * window(t, 103.0, 109.0, 3.0))


# ---- the shooting star. It flies LEAD seconds ahead of the camera on the same way and winds around it; at the points of STAR it goes its own way
LEAD = [(0, .75), (11, .75), (13, .62), (21, .60), (27, .72), (28.6, 1.25), (31.2, 1.0), (32.4, .62), (38, .58), (40, .85), (T_JUMP, 1.0), (50, 1.0), (52.2, .75), (56, .72), (60, .95), (65, .85), (67, .62), (76, .62), (80, .7), (86, .62), (92, .72), (94, .46), (99, .46), (100, .6), (120, .7)]
WIND = [(0, .035), (11.0, .035), (12.5, 1.2), (21, .8), (26, 1.0), (28, .45), (31, .45), (33, 1.3), (38, .9), (40, .35), (41, .22), (51.5, .22), (53, .7), (57, 1.3), (59, 2.4), (65, 2.2), (69, 1.5), (74, 1.4), (79, .7), (86, .8), (89, 2.2), (93, 2.6), (99, 2.4), (100, 2.4)]      # radius of its winding in metres (in space: share of the height)
DART = [(0, 0), (12.5, 0), (13.5, 2.6), (21, 1.2), (23, 2.2), (25, 1.0), (27.6, .8), (28.5, 0), (32, .6), (33.5, 2.8), (36.5, 2.2), (39.5, .6), (40.5, 0), (52.5, 0), (54, 1.8), (58, 1.2), (60, 0), (65.5, 0), (67, 2.5), (70, 1.6), (77, 2.2), (79.5, .5), (86.5, .5), (88, 3.5), (92, 3), (94, 0), (120, 0)]     # how far it darts to the sides, metres
T_MARY = 61.95          # it touches the star on the tower of the Virgin Mary, which lights up
T_SUNRISE = 114.6       # it vanishes behind the edge of the earth, there the sun comes up
STAR = [   # points in the air (time, position): a loop around the pipe bridge while the camera passes the welder, the top of the basilica, the corkscrew around the tower
    [(28.4, None), (29.05, uv(285, -3.4, 4.6)), (29.5, uv(299.3, -4.2, 3.7)), (29.78, uv(303.4, -4.7, 5.6)), (30.06, uv(299.3, -5.2, 7.5)), (30.34, uv(295.4, -5.7, 5.7)), (30.62, uv(299.3, -6.0, 3.7)), (31.0, uv(307, -5.2, 4.8)), (31.5, None)],
    [(60.6, None), (61.3, SL(-6, -21, 146)), (T_MARY - .25, SL(-18.6, -8, 137.5)), (T_MARY, SL(-22.9, -3.2, 135.4)), (T_MARY + .3, SL(-24.6, 4.6, 139)), (62.7, SL(-14, 9.5, 153)), (63.2, SL(2, 9.5, 163)), (63.65, SL(10, -1, 169)), (64.1, SL(0, -9, 173)), (64.5, SL(-9, 2, 177)), (65.4, None)],
    [(92.9, None)] + [(t, tg(a + 32, 6.0 + 19.5 * (1 - max(0, ((z + 5) / 142 - .52) / .48) ** 2.15 if z < 136 else 0) ** .56, z + 5)) for t, a, z in ((93.8, 254, 55), (94.2, 280, 60), (94.6, 306, 66), (95.0, 332, 72.5), (95.4, 358, 79), (95.8, 384, 86), (96.2, 410, 93), (96.6, 436, 97), (97.0, 462, 100), (97.4, 488, 103), (97.8, 514, 105.5), (98.2, 539, 107.5), (98.6, 564, 109), (99.0, 588, 110), (99.4, 612, 111))] + [(100.3, None)]]      # close around the Torre Glories, between the facade and the camera


def star_at(t):
    """-> position in the frame of the metro set, size (1 = 0.35 m)"""
    t = np.atleast_1d(np.asarray(t, float)); tt, full = T_()['way']; path = lambda x: np.stack([np.interp(x, tt, full[:, i]) for i in range(3)], 1); f = lambda tab: np.interp(t, *zip(*tab)); ld = f(LEAD) * (1 + (.24 * np.sin(1.35 * t) + .12 * np.sin(2.9 * t + 1)) * np.interp(t, [0, 12, 14, 39, 41, 52, 54, 92, 94], [0, 0, 1, 1, .4, .4, 1, 1, .4])); base = path(t + ld); q = path(t + ld + .06) - path(t + ld - .06); q /= np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-9); side = np.cross(q, (0, 0, 1.0)); side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-3); up = np.cross(side, q)
    cam = path(t); inA = t < T_JUMP; world = np.where(inA[:, None], from_A(cam), from_B(cam)); h = np.where(t < 60, world[:, 2], np.linalg.norm(world - np.array([*TG, 118.0]), axis=1)); space = (t < 12) | (t > 101); size = np.where(space, np.maximum(1.0, h / 105.0), 1.0)
    a = 2 * math.pi * (1.15 * t + .16 * np.sin(1.9 * t)); r = f(WIND) * np.where(t < 11.6, np.maximum(h, 30), 1.0); base = base + side * (np.cos(a) * r + f(DART) * np.sin(1.9 * t + .6 * np.sin(.9 * t)))[:, None] + up * (np.sin(a) * r * .8 + .35 * f(DART) * np.sin(2.7 * t + 1))[:, None]
    for L in STAR:
        P = np.array([p if p is not None else [np.nan] * 3 for _, p in L]); T = np.array([x for x, _ in L]); k = [0, -1]; P[k] = [np.array([np.interp(T[i], t, base[:, j]) for j in range(3)]) if len(t) > 400 else path(np.array([T[i] + np.interp(T[i], *zip(*LEAD))]))[0] for i in k]; w = window(t, T[0] + .25, T[-1] - .25, .5)[:, None]; base = base * (1 - w) + CubicSpline(T, P, bc_type='natural')(np.clip(t, T[0], T[-1])) * w
    street = window(t, 13.0, T_GATE - 1.6, .8) + window(t, 70.2, 86.8, .8); low = 2.35; z = base[:, 2]; base[:, 2] = z * (1 - street) + street * (low + np.logaddexp(0, (z - low) * 4) / 4)     # never through the crowd or the cars
    if (t < 3).any():      # the very first moment: from behind the camera, close past the lens
        x = np.clip((t - .35) / 2.1, 0, 1); (p, l) = dive(np.zeros(1)); f0 = (l - p)[0]; f0 /= np.linalg.norm(f0); s0 = np.cross(f0, (0, 0, 1.0)); s0 /= np.linalg.norm(s0); u0 = np.cross(s0, f0); near = cam + D0 * (f0 * (-.035 + .16 * x[:, None] ** 1.5) - s0 * (.060 - .02 * x[:, None]) + u0 * (.034 - .02 * x[:, None])); w = ease((t - .75) / 1.7)[:, None]; base = np.where(t[:, None] < 3, near * (1 - w) + base * w, base)
    if (t > 98).any():      # the way back: now the star follows the camera, then it overtakes everything and brings the sun
        G = to_B(np.array([*TG, 100.0])); d = G - cam; D = np.linalg.norm(d, axis=1, keepdims=True); d /= np.maximum(D, 1e-9); s1 = np.cross(d, (0, 0, 1.0)); s1 /= np.maximum(np.linalg.norm(s1, axis=1, keepdims=True), 1e-9); u1 = np.cross(s1, d); b = 2 * math.pi * .52 * (t - 100); q = np.interp(t, [100, 103, 108, 111.5], [.55, .42, .36, .42])[:, None]; r1 = np.interp(t, [100, 102, 108, 111, 112.5], [.05, .10, .11, .05, 0])[:, None]; back = cam + d * D * q + s1 * D * r1 * np.cos(b)[:, None] + u1 * D * r1 * np.sin(b)[:, None]; w = ease((t - 99.6) / 1.9)[:, None]; base = base * (1 - w) + back * w
        g = sunrise(); sp = to_B(from_B(cam) + g * 1.0) - cam; v = ease((t - 111.3) / (T_SUNRISE - 111.3))[:, None]; e = d * (1 - v) + sp * v; e /= np.maximum(np.linalg.norm(e, axis=1, keepdims=True), 1e-9); w = ease((t - 111.0) / 1.2)[:, None]; base = base * (1 - w) + (cam + e * D * (.42 + 1.5 * v)) * w
    return base, size


R_E = 6.371e6; SUN_SIDE, SUN_UP = 13.0, 1.15      # degrees to the right of the picture centre, above the edge of the earth in the last frame


def sunrise():
    """direction of the sun in the last pictures, in world axes: it stands a little above the edge of the earth"""
    p = T_()['pos'][-1] + (0, 0, R_E); r = np.linalg.norm(p); up = p / r; g = np.array([TG[0], TG[1], R_E]) - p; h = g - up * (g @ up); h /= np.linalg.norm(h); s = np.cross(h, up); a = math.radians(SUN_SIDE); h = h * math.cos(a) + s * math.sin(a); dip = math.acos(R_E / r) - math.radians(SUN_UP); return h * math.cos(dip) - up * math.sin(dip)


def star():
    """-> dict with world positions and size of the star for every frame"""
    t = T_()['t']; fine = np.arange(0, SECONDS, 1 / 96); p, s = star_at(fine); p = np.stack([gaussian_filter1d(p[:, i], 4) for i in range(3)], 1); q = np.stack([np.interp(t, fine, p[:, i]) for i in range(3)], 1); b = t >= T_JUMP - 1e-6; return dict(t=t, pos=np.where(b[:, None], from_B(q), from_A(q)), size=np.interp(t, fine, s), fine=fine, local=p, fsize=s)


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
