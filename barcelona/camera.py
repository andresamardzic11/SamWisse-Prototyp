"""The one-take: 120 s, 24 fps, no cut. A calm look at the earth, a fall through the clouds, then low and fast through Barcelona: over the heads on the promenade,
along the balconies, a hard stop at the welder, down into the metro, up between the towers of the Sagrada Familia, head first down again, under the trees of
Avinguda Diagonal, past Torre Glories, over the edge into the sunken Gran Via, out of it past an airliner and back into space.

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
T_ARC, T_GATE, T_METRO, T_POND = 21.6, 36.9, 37.35, 45.9      # Arc de Triomf, top of the metro stairs, underground, out of the metro again
_OLD, _NEW = [15.6, 30.2, 56.3, 75.2, 86.2], [13.4, 22.3, 36.9, 45.6, 49.6]
at = lambda t: float(np.interp(t, _OLD, _NEW))                       # times of the first version of the film -> times of this one (metro set, traffic lights ...)
T_JUMP = round(at(65.5) * FPS) / FPS          # the invisible cut, in the middle of the tunnel
T_DIVE, T_CLIMB = 12.6, 100.0      # end of the fall, begin of the climb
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
gv = lambda s, o, z: W(*fp.gran(s, o), z)      # the sunken Gran Via: metres along it, metres to the left, height (the road lies at -13)
tg = lambda deg, r, z: W(*(TG + r * np.array([math.cos(math.radians(deg)), math.sin(math.radians(deg))])), z)
ease = lambda x: (lambda u: u * u * u * (u * (u * 6 - 15) + 10))(np.clip(x, 0, 1))


def dive(t):
    """fall from space towards the promenade -> (position, look-at) in the frame of the metro set"""
    t = np.atleast_1d(np.asarray(t, float)); a = 4.4; run = lambda x: np.where(x < a, x * x / (2 * a), x - a / 2); k = math.log(D0 / D1) / float(run(np.array(T_DIVE))); D = D0 * np.exp(-k * run(np.clip(t, 0, T_DIVE + 1.2))); l = np.log10(D)
    el = np.radians(np.interp(l, [1.7, 2.0, 2.5, 3.0, 3.6, 4.6, 5.6, 6.4], [3.0, 5.0, 13, 27, 43, 47, 43, 37])); tw = np.radians(np.interp(l, [1.8, 2.6, 3.6, 5.0, 6.4], [0, -1.5, -9, -20, -30])); G = np.array([*fp.uv(-338, 0), 6.5]); u, v = np.append(fp.U, 0), np.append(fp.V, 0)
    p = G + D[:, None] * (np.cos(el)[:, None] * (-u * np.cos(tw)[:, None] + v * np.sin(tw)[:, None]) + np.sin(el)[:, None] * np.array([0, 0, 1.0])); f = G - p; f /= np.linalg.norm(f, axis=1)[:, None]
    up = np.radians(np.interp(l, [1.8, 2.3, 3.2, 4.2, 5.4, 6.4], [1.2, 2.0, 5.0, 1.0, 2.0, 7.5])); h = np.hypot(f[:, 0], f[:, 1]); e = np.arcsin(f[:, 2]) + up; g = np.c_[f[:, 0] / h * np.cos(e), f[:, 1] / h * np.cos(e), np.sin(e)]; return to_A(p), to_A(p + g * 100)


A0, EL0 = 87.0, math.radians(15.0); OUT = np.array([994.0, -.8, 13.5])      # the climb begins above the end of the trench: distance to the point it leaves behind, steepness, place (metres along the Gran Via, to the left, up)


def climb(t):
    """out of the trench and back into space, looking back at the city"""
    t = np.atleast_1d(np.asarray(t, float)); x = t - T_CLIMB; T1 = 114.8 - T_CLIMB; c = 3.4; run = lambda x: np.where(x < T1 - c, x, T1 - c + (lambda y: y - y * y / (2 * c))(np.clip(x - T1 + c, 0, c))); k = math.log(D_END / A0) / (T1 - c / 2); D = A0 * np.exp(k * run(np.maximum(x, -1.5))) * (1 + .028 * np.maximum(t - 113, 0)); l = np.log10(D)
    el = np.radians(np.interp(l, [1.94, 2.25, 2.5, 2.8, 3.3, 4.0, 5.0, 6.4], [math.degrees(EL0), 17, 22, 32, 41, 45, 42, 35])); el = gaussian_filter1d(el, 6, mode='nearest') if len(el) > 60 else el; az = np.radians(np.interp(l, [2.0, 4.2, 6.5], [math.degrees(fp.GV_ANGLE), 46.5, 48])); g0 = np.array([*fp.gran(OUT[0] - A0 * math.cos(EL0), OUT[1]), OUT[2] - A0 * math.sin(EL0)]); w = ease((l - 3.0) / 1.7)[:, None]; G = g0 * (1 - w) + np.array([150., 500., 0.0]) * w
    p = G + D[:, None] * np.c_[np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), np.sin(el)]; f = G - p; f /= np.linalg.norm(f, axis=1)[:, None]; up = np.radians(np.interp(l, [2, 2.6, 3.4, 4.6, 5.6, 6.4], [8, 8, 5.0, 1.5, 4.0, 9.0]) + 1.6 * ease((t - 113) / 7)); h = np.hypot(f[:, 0], f[:, 1]); e = np.arcsin(f[:, 2]) + up; g = np.c_[f[:, 0] / h * np.cos(e), f[:, 1] / h * np.cos(e), np.sin(e)]; return to_B(p), to_B(p + g * 100)


def airliner(t):
    """the big plane that follows the Gran Via, climbing, and that the camera overtakes on its way out -> world position, heading, climb"""
    t = np.atleast_1d(np.asarray(t, float)); x = t - 98.6; return np.c_[fp.gran(966.0 + 55.0 * x, 21.5), 50.0 + 10.0 * .5 * np.logaddexp(0, x / .5)], fp.GV_ANGLE, math.atan2(10.0, 55.0)


_d = lambda t: dive(t)[0][0]; _c = lambda t: climb(t)[0][0]
WAY = [   # t, position, lens, exposure
    # A - end of the fall from space (see dive)
    (0.0, _d(11.0), 24, 1.00), (3.0, _d(11.0), 24, 1.00), (7.6, _d(11.0), 24, 0.95), (11.0, _d(11.0), 23, 0.95), (11.6, _d(11.6), 22, 1.0), (12.2, _d(12.2), 21, 1.02),
    # B - promenade: skims the heads, brushes the lamps on the left, one swing up over the crowd, brushes the lamps on the right, shoots through the Arc de Triomf
    (12.9, uv(-354, 0, 8.0), 19, 1.10),
    (13.6, uv(-322, -.8, 3.1), 18, 1.14),
    (14.4, uv(-287, -5.6, 2.8), 18, 1.14),
    (15.2, uv(-253, -9.0, 2.9), 18, 1.14),
    (16.0, uv(-219, -8.3, 4.9), 18, 1.12),
    (16.8, uv(-186, -3.0, 9.8), 19, 1.10),
    (17.6, uv(-153, 4.5, 11.6), 19, 1.08),
    (18.4, uv(-119, 9.0, 7.4), 19, 1.10),
    (19.2, uv(-84, 9.4, 3.5), 18, 1.12),
    (20.0, uv(-50, 5.2, 2.8), 18, 1.12),
    (20.8, uv(-16, 1.2, 3.2), 18, 1.08),
    (21.6, uv(18, -.4, 3.9), 18, 1.08),
    # C - Passeig de Sant Joan: along the balconies, full speed to the welder, a hard stop, full speed again under the pipe bridge, over two crossings, through the arches of light and over the edge
    (22.4, uv(51, 6.6, 9.0), 19, 1.08),
    (23.1, uv(79, 15.6, 15.6), 20, 1.05),
    (23.75, uv(106, 20.2, 15.4), 19, 1.08),
    (24.4, uv(134, 20.5, 13.6), 19, 1.08),
    (25.0, uv(158, 18.2, 12.8), 19, 1.08),
    (25.55, uv(178, 11.3, 10.0), 18, 1.08),
    (26.05, uv(196, 2.6, 5.2), 18, 1.08),
    (26.5, uv(213, -2.5, 3.0), 18, 1.05),
    (26.95, uv(230, -3.05, 2.7), 19, 1.02),
    (27.35, uv(243.5, -3.05, 2.6), 20, 1.00),
    (27.75, uv(252.8, -3.0, 2.55), 21, 1.00),
    (28.2, uv(258.2, -3.0, 2.5), 22, .98),
    (28.75, uv(261.8, -2.95, 2.5), 23, .98),
    (29.3, uv(265.2, -2.95, 2.5), 23, .98),
    (29.7, uv(269.6, -2.9, 2.55), 22, 1.00),
    (30.05, uv(276.6, -2.9, 2.6), 20, 1.02),
    (30.4, uv(287.6, -2.8, 2.7), 19, 1.05),
    (30.75, uv(301.5, -2.6, 2.95), 18, 1.08),
    (31.2, uv(321.5, -3.1, 4.8), 18, 1.10),
    (31.7, uv(343, -3.6, 5.0), 18, 1.10),
    (32.3, uv(368, -2.5, 3.3), 18, 1.10),
    (32.9, uv(393, -1.1, 2.9), 18, 1.10),
    (33.5, uv(418, .1, 2.95), 18, 1.10),
    (34.1, uv(442, .6, 4.5), 18, 1.10),
    (34.45, uv(456, .4, 4.9), 18, 1.10),
    (34.95, uv(475, -.5, 3.9), 18, 1.08),
    (35.4, uv(491, -1.5, 3.4), 18, 1.05),
    (35.85, uv(506, -2.0, 3.3), 18, 1.02),
    (36.25, uv(518.5, -2.0, 3.3), 18, 1.00),
    (36.65, uv(530, -2.0, 3.25), 18, .95),
    (37.0, uv(539, -2.0, 3.1), 18, .85),
    (37.35, uv(547, -2.0, 2.45), 18, .75),
    # D - metro: stairs, hall, platform, train, platform, escalator
    *[(at(t), p, ln, ex) for t, p, ln, ex in (
        (58.1, M(3.9, 0, .55),        18, 0.60),
        (59.0, M(12.4, 0, -2.35),     18, 0.48),
        (60.4, M(26.0, .3, -3.95),    18, 0.45),
        (61.6, M(36.6, .1, -7.75),    18, 0.45),
        (62.7, M(43.2, -2.6, -7.70),  18, 0.45),
        (63.8, M(46.6, -4.55, -7.62), 18, 0.45),
        (66.4, M(56.5, -4.6, -7.60),  18, 0.45),
        (68.9, M(67.2, -4.55, -7.62), 18, 0.45),
        (70.4, M(74.75, -3.24, -7.70), 18, 0.45),
        (71.8, M(80.8, -.35, -7.35),  18, 0.45),
        (73.6, M(92.6, -.42, -3.9),   18, 0.60),
        (75.2, M(103.6, -.35, 1.9),   18, 0.68))],
    # E - Sagrada Familia: over the pond, straight up the Nativity facade, between the bell towers, around the great tower
    (46.3, SL(6.8, 146, 2.0), 18, 0.62),
    (46.85, SL(4.6, 125, 1.15), 18, 0.58),
    (47.5, SL(4.2, 99, 4.6), 18, 0.52),
    (48.2, SL(3.0, 76, 19), 18, 0.48),
    (48.9, SL(1.6, 58, 44), 18, 0.45),
    (49.6, SL(.7, 44, 70), 18, 0.42),
    (50.3, SL(.8, 32, 90), 18, 0.42),
    (51.0, SL(8.0, 24, 105), 19, 0.42),
    (51.7, SL(20.5, 15, 118), 20, 0.42),
    (52.45, SL(27.5, -5, 131), 21, 0.43),
    (53.2, SL(18.5, -23, 143), 21, 0.43),
    (53.95, SL(-1.0, -29, 152), 21, 0.44),
    (54.7, SL(-21, -20, 161), 21, 0.45),
    (55.45, SL(-29, 0, 169), 21, 0.46),
    (56.2, SL(-20, 21, 178), 21, 0.48),
    (56.95, SL(1.0, 30, 185), 20, 0.52),
    # F - head first down to Carrer de la Marina, low under the chains and stars of light, hard left, low under the trees of Avinguda Diagonal
    (57.7, SL(24, 37, 180), 19, 0.58),
    (58.4, SL(45, 49, 154), 18, 0.68),
    (59.0, SL(66, 61, 112), 18, 0.80),
    (59.6, SL(92, 71, 62), 18, 0.92),
    (60.2, SL(121, 75.4, 23), 18, 1.04),
    (60.8, SL(151, 75.8, 6.2), 18, 1.08),
    (61.4, SL(180, 75.6, 3.7), 18, 1.10),
    (62.0, SL(206, 75.4, 4.5), 18, 1.10),
    (62.6, SL(232, 75.4, 3.5), 18, 1.10),
    (63.2, SL(258, 75.2, 4.3), 18, 1.10),
    (63.8, SL(284, 75.2, 3.5), 18, 1.10),
    (64.4, SL(311, 76.4, 4.0), 18, 1.10),
    (65.0, SL(338, 77.6, 5.6), 18, 1.08),
    (65.6, SL(365, 78.6, 6.4), 18, 1.06),
    (66.2, SL(391, 78.4, 6.0), 18, 1.06),
    (66.8, DG(4.6, 15.4, 5.6), 18, 1.06),
    (67.4, DG(18.5, 1.0, 5.2), 18, 1.06),
    (68.05, DG(42, -3.0, 4.3), 18, 1.08),
    (68.75, DG(72, -2.2, 3.3), 18, 1.10),
    (69.4, DG(100, -1.3, 3.0), 18, 1.12),
    (70.05, DG(128, -1.9, 2.9), 18, 1.12),
    (70.7, DG(156, -3.7, 2.7), 18, 1.12),
    (71.05, DG(170.5, -8.4, 2.75), 18, 1.12),
    (71.4, DG(185, -13.6, 2.9), 18, 1.12),
    (72.1, DG(215, -14.9, 3.1), 18, 1.12),
    (72.8, DG(246, -14.2, 3.0), 18, 1.12),
    (73.15, DG(261, -11.5, 2.85), 18, 1.12),
    (73.5, DG(276, -4.9, 2.8), 18, 1.12),
    (74.2, DG(307, .2, 3.0), 18, 1.12),
    (74.9, DG(339, -2.3, 3.1), 18, 1.12),
    (75.6, DG(370, -1.5, 3.7), 18, 1.12),
    (76.18, DG(400, -1.7, 7.0), 18, 1.10),
    # G - Torre Glories: over the tree tops between the houses, up and close past the glowing skin of the tower, across the square
    (76.75, DG(436, -3, 11.8), 18, 1.06),
    (77.47, DG(494, -6, 16.5), 18, 1.02),
    (78.27, DG(574, -9, 17.5), 18, 0.98),
    (79.05, DG(660, -16, 19.0), 18, 0.95),
    (79.83, DG(748, -35, 24.5), 19, 0.92),
    (80.61, DG(824, -70, 36.0), 19, 0.88),
    (81.31, DG(886, -97, 45.5), 20, 0.86),
    (82.03, tg(262, 36, 50), 20, 0.86),
    (82.40, tg(303, 29, 52), 19, 0.86),
    (82.77, tg(345, 31, 51), 19, 0.88),
    (83.35, gv(-203, -150, 45), 19, 0.92),
    (84.09, gv(-155, -103, 38), 18, 0.96),
    (84.74, gv(-104, -59, 29), 18, 1.00),
    (85.25, gv(-59, -28, 21), 18, 1.00),
    (85.74, gv(-11, -8, 11.5), 18, 1.00),
    # H - Gran Via: over the edge into the trench, along its walls, under the bridges, through the rings of light and a cloud of steam
    (86.13, gv(28, -.5, 2.6), 18, 1.00),
    (86.52, gv(65, 1.8, -5.0), 18, 1.00),
    (86.94, gv(102, .8, -8.4), 18, 1.00),
    (87.65, gv(157, -5.6, -9.0), 18, 1.00),
    (88.5, gv(216, -12.0, -8.2), 18, 1.00),
    (89.3, gv(270, -7.8, -6.0), 18, 1.00),
    (90.2, gv(331, -1.4, -6.6), 18, 1.00),
    (91.1, gv(392, 1.2, -6.8), 19, 1.00),
    (92.2, gv(467, 0, -6.4), 19, 1.00),
    (92.6, gv(494, 0, -6.4), 19, 1.00),
    (92.95, gv(518, .5, -6.0), 18, 1.00),
    (94.0, gv(590, 2.2, -6.4), 18, 1.00),
    (94.9, gv(651, -3.6, -8.0), 18, 1.00),
    (95.8, gv(712, 3.0, -6.6), 18, 1.00),
    (96.7, gv(773, 7.6, -6.2), 18, 1.00),
    (97.6, gv(834, 2.6, -7.4), 18, 1.00),
    (98.5, gv(896, -2.4, -6.2), 18, 1.00),
    (98.95, gv(927, -2.4, -4.2), 18, .98),
    (99.45, gv(959, -1.6, 2.2), 18, .95),
    *[(t, _c(t), 18 + 2.4 * min(t - 100.0, 1) + (t - 100.0) * .42, .92 + (t - 100.0) * .01) for t in (100.0, 100.4, 100.8, 101.4, 102.0, 102.6, 103.2, 103.8, 104.4, 105.0)],
    (112.0, _c(105.0), 24, 1.00), (120.0, _c(105.0), 25, 1.00),
]
AHEAD = [(0, .7), (12, .65), (22, .60), (26, .62), (28.0, 1.0), (29.5, .9), (30.6, .6), (36, .5), (37.6, .62), (44.4, .7), (45.6, .55), (48.5, .5), (50.5, .72), (55.5, .8), (57.3, .5), (60, .55), (66, .55), (75, .6), (80, .75), (83, .7), (86, .6), (90, .8), (98, .75), (100, .7), (120, .7)]     # how many seconds the camera looks ahead along its own way
LOOK = [   # from, to, seconds to turn there, point, weight: things the camera must not miss
    (13.4, 20.2, 1.0, uv(6, 0, 10.0), .40),                # the Arc de Triomf
    (27.95, 29.55, .75, uv(270.0, .30, 1.75), .80),        # stop at the welder, the pipe and the fans
    (46.1, 49.2, .7, SL(0, 25, 112), .62),                 # the towers
    (50.9, 52.3, .9, SL(0, 0, 150), .60),                  # the great tower with its cross
    (52.6, 54.3, 1.3, SL(-21, -3, 137), .55),             # the star of the Virgin Mary
    (54.9, 56.2, 1.4, SL(0, 0, 171), .50),                 # the cross
    (57.3, 58.8, .9, SL(120, 78, 20), .5),                 # the abyss
    (78.4, 81.9, .9, W(*fp.GLORIES, 80), .40),             # Torre Glories
    (84.2, 86.1, .7, gv(150, 0, -8.0), .45),               # the mouth of the trench
    (100.2, 101.2, .9, lambda t: to_B(airliner(t)[0]), .42)]      # the airliner
LEAN = [(23.1, 24.9, .7, -16), (36.7, 37.5, .5, -9), (49.4, 50.3, .6, 8), (76.6, 77.8, .6, -8), (84.9, 86.2, .6, -7), (87.6, 89.2, .8, -6), (89.6, 91.0, .9, -3), (93.6, 95.0, .8, -5), (95.4, 96.5, .7, 10), (97.0, 98.4, .7, -8), (99.1, 100.4, .7, -10), (100.9, 102.4, .8, 15), (116.5, 130, 6.0, 9)]     # from, to, seconds to get there, extra degrees of roll (positive = left wing down)

NOD = [(52.2, 57.2, 1.3, -19)]      # from, to, soft edge, degrees: high up at the cross the camera looks down on the lights of the city, not into the empty sky


def window(t, a, b, r): return ease((t - a) / r + .5) * (1 - ease((t - b) / r + .5))


def smooth(y, s): return gaussian_filter1d(y, s, axis=0, mode='nearest')


def track(sway=1.0):
    """-> dict with per-frame arrays: local/world position, rotation matrices, lens, exposure"""
    tk = np.array([w[0] for w in WAY]); P = np.array([w[1] for w in WAY]); N = FPS * 3; t = np.arange(-N, FRAMES + N) / FPS; m0, m1 = at(57.6), at(75.2)
    def way(x):
        """the smooth curve through all points of WAY; monotone in the narrow metro so that it never swings into a wall"""
        k1, k2 = (tk > 10.5) & (tk <= at(60.4) + .01), (tk >= at(71.8) - .01) & (tk < 105.5); a = CubicSpline(tk[k1], P[k1], bc_type='natural')(np.clip(x, tk[k1][0], tk[k1][-1])); b = CubicSpline(tk[k2], P[k2], bc_type='natural')(np.clip(x, tk[k2][0], tk[k2][-1])); m = PchipInterpolator(tk, P)(np.clip(x, 0, SECONDS)); w1 = ease((x - m0) / .7)[:, None]; w2 = ease((x - m1 + .9) / .7)[:, None]; q = a * (1 - w1) + m * w1; return q * (1 - w2) + b * w2
    raw = way(t); inner = window(t, m0, m1, .8)[:, None]; city = smooth(raw, 3.2) * (1 - inner) + smooth(raw, 5.0) * inner; (pd, _), (pc, _) = dive(t), climb(t); w = ease((t - 11.3) / 1.4)[:, None]; p = pd * (1 - w) + city * w; w = ease((t - T_CLIMB - .1) / 1.3)[:, None]; p = p * (1 - w) + pc * w
    ln = gaussian_filter1d(PchipInterpolator(tk, [w[2] for w in WAY])(np.clip(t, 0, SECONDS)), 8); ex = gaussian_filter1d(PchipInterpolator(tk, [w[3] for w in WAY])(np.clip(t, 0, SECONDS)), 8)
    unit = lambda a: a / np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-9); path = lambda x: np.stack([np.interp(x, t, p[:, i]) for i in range(3)], 1); la = np.interp(t, *zip(*AHEAD)); f = unit(path(t + la) - p)
    for a, b, r, q, g in LOOK: w = window(t, a, b, r)[:, None] * g; f = unit(f * (1 - w) + unit((q(t) if callable(q) else np.asarray(q)) - p) * w)
    f = unit(smooth(f, 3.6)); (pd, qd), (pc, qc) = dive(t), climb(t); w = ease((t - 11.2) / 1.6)[:, None]; f = unit(unit(qd - pd) * (1 - w) + f * w); 
    yaw = np.unwrap(np.arctan2(f[:, 1], f[:, 0])); pit = np.arcsin(np.clip(f[:, 2], -1, 1)); g = unit(qc - pc); yc = np.unwrap(np.arctan2(g[:, 1], g[:, 0])); i = int((T_CLIMB + 1.2 - t[0]) * FPS); yc += 2 * math.pi * round((yaw[i] + math.pi - yc[i]) / (2 * math.pi)); w = ease((t - T_CLIMB - .2) / 3.1); yaw = yaw * (1 - w) + yc * w; pit = pit * (1 - w) + np.arcsin(np.clip(g[:, 2], -1, 1)) * w      # out of the trench it swings around to the left, past the plane, and looks back
    vel = np.gradient(p, 1 / FPS, axis=0); acc = np.gradient(vel, 1 / FPS, axis=0); left = np.c_[-np.sin(yaw), np.cos(yaw)]
    # lean into the curves: sideways acceleration as somebody on a rope feels it; upright in the metro and in space
    lean = np.interp(t, [0, 12, 13, T_GATE - .8, T_GATE + .8, m1, m1 + 1.2, 50, 58, 60, 78, 80, 86, 98, 100, 102.0], [0, 0, .42, .42, .30, .30, .42, .36, .34, .34, .42, .36, .20, .20, .2, 0]); roll = np.clip(np.arctan2(smooth((acc[:, :2] * left).sum(1), 4), 9.81) * lean, -.37, .37)
    for a, b, r, g in LEAN: roll = roll + math.radians(g) * window(t, a, b, r)
    roll = smooth(roll, 5.0) + SPIN(t)
    for a, b, r, g in NOD: pit = pit + math.radians(g) * window(t, a, b, r)
    n = lambda a, b, c: np.sin(t * a + c) * .6 + np.sin(t * b + 2 * c) * .4; spd = np.linalg.norm(vel, axis=1); amp = np.interp(t, [0, 9, 13, T_GATE, T_METRO, m1, m1 + 1, 56, 61, 76, 80, 86, 99, 103], [.0, .2, 1.2, 1.2, .8, .8, 1.0, .7, 1.3, 1.3, .6, 1.0, .8, 0]) * sway; low = np.clip((spd - 14) / 22, 0, 1) * np.interp(t, [0, 12, 13, 56, 60, 76, 79, 85, 87, 99, 101], [0, 0, 1, .4, 1, 1, .3, .3, .8, .8, 0]) * sway
    yaw = yaw + .0042 * n(2.4, 4.1, .3) * amp + .0021 * n(17.3, 23.9, 1.1) * low; pit = pit + .0040 * n(2.9, 4.7, 1.7) * amp + .0024 * n(19.1, 26.3, 2.3) * low; roll = roll + .010 * n(1.7, 2.9, 2.9) * amp + .0036 * n(14.7, 21.1, .6) * low; p = p + np.c_[n(1.9, 3.2, 4.1), n(1.7, 2.9, 5.3), n(2.3, 3.6, 6.1)] * (.035 * amp)[:, None]
    k = slice(N, N + FRAMES); full = p; p, yaw, pit, roll, ln, ex, tt = p[k], yaw[k], pit[k], roll[k], ln[k], ex[k], t[k]; b = tt >= T_JUMP - 1e-6; wp = np.where(b[:, None], from_B(p), from_A(p)); wy = yaw + np.where(b, B_ANG, A_ANG)
    return dict(t=tt, local=p, pos=wp, yaw=wy, pitch=pit, roll=roll, lens=ln, exposure=ex, after=b, way=(t, full))


def SPIN(t):
    """tilt during the fall: level, a slow lean to the right while the city fills the picture, level again above the promenade; a last lazy lean on the way out"""
    d = np.interp(t, [0, 1.5, 4.0, 6.5, 8.6, 10.2, 11.6, 12.9, 120], [0, 2, 1, -5, -14, -13, -7, 0, 0]); d = smooth(d, 12) if len(d) > 60 else d; return np.radians(d + 12 * window(t, 103.6, 109.0, 3.0))


T_SUNRISE = 114.6       # the sun comes up behind the edge of the earth
R_E = 6.371e6; SUN_SIDE, SUN_UP = 13.0, 1.15      # degrees to the right of the picture centre, above the edge of the earth in the last frame


def sunrise():
    """direction of the sun in the last pictures, in world axes: it stands a little above the edge of the earth"""
    p = T_()['pos'][-1] + (0, 0, R_E); r = np.linalg.norm(p); up = p / r; g = np.array([TG[0], TG[1], R_E]) - p; h = g - up * (g @ up); h /= np.linalg.norm(h); s = np.cross(h, up); a = math.radians(SUN_SIDE); h = h * math.cos(a) + s * math.sin(a); dip = math.acos(R_E / r) - math.radians(SUN_UP); return h * math.cos(dip) - up * math.sin(dip)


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


def t_at_diag(s):
    """time at which the camera passes s metres along Avinguda Diagonal"""
    tr = T_(); m = (tr['t'] > 67.2) & (tr['t'] < 80); return np.interp(s, np.maximum.accumulate(fp.to_diag(tr['pos'][m][:, :2])[0]), tr['t'][m])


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
