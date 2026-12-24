"""The one-take: 120 s, 24 fps, no cut.

Everything is ONE smooth curve. It is computed in the coordinate frame of the metro set, because the metro is where the film
secretly jumps from Placa de Tetuan to the Sagrada Familia: the closed train (and the camera inside it) is moved between two frames.

To change the flight edit WAY below: (time in s, position, look-at point, lens in mm, exposure).   python camera.py   prints speeds and clearances.
"""
import math
import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.ndimage import gaussian_filter1d
import flightplan as fp

FPS, SECONDS = 24, 120
FRAMES = FPS * SECONDS
T_JUMP = 65.5          # the invisible cut, in the middle of the tunnel
T_SPLINE = 83.2        # from here on nothing is in the way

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


WAY = [   # t, position, look at, lens, exposure
    # A - from the dark sea to the lights
    (0.0,  uv(-2010, -30, 9),     uv(-1300, 10, 40),    28, 1.05),
    (3.0,  uv(-1840, 0, 15),      uv(-1100, 10, 50),    27, 1.05),
    (6.0,  uv(-1560, 50, 62),     uv(-700, 15, 40),     26, 1.00),
    (8.5,  uv(-1235, 72, 100),    uv(-400, 6, 24),      25, 0.95),
    (11.0, uv(-880, 40, 84),      uv(-190, 2, 10),      25, 0.95),
    (13.4, uv(-560, 8, 38),       uv(-40, 0, 8),        24, 1.00),
    (15.6, uv(-355, 0, 9.0),      uv(0, 0, 9),          23, 1.05),
    # B - promenade and Arc de Triomf
    (18.0, uv(-262, .6, 4.4),     uv(0, 0, 9.5),        22, 1.10),
    (21.6, uv(-168, -1.2, 3.2),   uv(0, 0, 9.0),        22, 1.10),
    (25.4, uv(-84, .4, 3.0),      uv(0, 0, 10.5),       21, 1.05),
    (28.6, uv(-22, .2, 4.2),      uv(26, 0, 8.6),       21, 1.05),
    (30.2, uv(8, 0, 4.8),         uv(90, -1.5, 4.6),    22, 1.05),
    # C - Passeig de Sant Joan
    (33.0, uv(68, -1.3, 4.4),     uv(170, -1.2, 4.2),   22, 1.05),
    (37.5, uv(160, -1.0, 2.7),    uv(258, .4, 3.6),     22, 1.05),
    (42.0, uv(250, -1.9, 3.3),    uv(345, -2.4, 4.0),   22, 1.05),
    (46.5, uv(342, -1.1, 2.7),    uv(440, -.8, 3.8),    22, 1.05),
    (51.0, uv(436, -2.4, 3.8),    uv(536, -2.4, 3.2),   22, 1.05),
    (54.4, uv(508, -2.0, 3.4),    uv(556, -2.0, .4),    21, 1.00),
    (56.3, uv(543, -2.0, 2.5),    uv(560.5, -2.0, -3.6), 20, 0.80),
    # D - metro: stairs, hall, platform, train, platform, escalator
    (57.6, M(5.6, 0, -1.25),      M(18, 0, -3.8),       19, 0.55),
    (59.0, M(16.0, 0, -2.90),     M(27, .1, -4.5),      19, 0.45),
    (60.4, M(27.0, .3, -4.05),    M(38, -.5, -8.2),     19, 0.45),
    (61.6, M(36.6, .1, -7.75),    M(44.5, -4.0, -7.9),  19, 0.45),
    (62.7, M(43.2, -2.6, -7.70),  M(49, -4.9, -7.8),    18, 0.45),
    (63.8, M(46.6, -4.55, -7.62), M(62, -4.6, -7.85),   18, 0.45),
    (66.4, M(56.5, -4.6, -7.60),  M(74, -4.6, -7.85),   18, 0.45),
    (68.9, M(67.2, -4.55, -7.62), M(77, -4.0, -7.8),    18, 0.45),
    (70.4, M(74.2, -3.30, -7.70), M(81, -.3, -7.3),      18, 0.45),
    (71.8, M(80.8, -.35, -7.35),  M(93, -.42, -3.4),      19, 0.45),
    (73.6, M(92.6, -.42, -3.9),   M(105, -.35, 4.2),      19, 0.60),
    # E - Sagrada Familia
    (75.2, M(103.6, -.35, 1.9),     W(-262, 884, 34),     19, 0.70),
    (77.6, W(-187.5, 948.2, 1.9), W(-272, 876, 44),     19, 0.62),
    (80.2, W(-213, 926, 1.25),    W(-276, 872, 48),     19, 0.55),
    (83.2, W(-243, 898, 5.5),     W(-280, 868, 40),     20, 0.50),
    (86.2, sf(4, 62, 22),         sf(0, 26, 40),        21, 0.45),
    (89.4, sf(18, 60, 62),        sf(8, 16, 78),        22, 0.45),
    (93.0, sf(62, 70, 106),       sf(20, 2, 116),       22, 0.45),
    (96.8, sf(118, 66, 140),      sf(100, 1, 142),      23, 0.45),
    (100.4, sf(180, 58, 168),     sf(180, 0, 158),      24, 0.45),
    (104.0, sf(240, 70, 190),     sf(240, 0, 160),      24, 0.50),
    # F - the whole city
    (108.0, sf(268, 150, 226),    sf(90, 60, 110),      25, 0.65),
    (113.0, sf(272, 292, 292),    sf(90, 420, 60),      26, 0.85),
    (120.0, sf(272, 420, 345),    sf(90, 560, 40),      26, 0.95),
]


def track(sway=1.0):
    """-> dict with per-frame arrays: local/world position, rotation matrices, lens, exposure"""
    tk = np.array([w[0] for w in WAY]); P = np.array([w[1] for w in WAY]); L = np.array([w[2] for w in WAY]); t = np.arange(-FPS * 2, FRAMES + FPS * 2) / FPS
    # centripetal feel without overshoot: monotone interpolation in time, then smoothing keeps the acceleration gentle
    # in the open air around the towers a real spline flies rounder circles; it takes over between T_SPLINE and the next point
    def curve(Y, s):
        u = np.clip(t, 0, SECONDS); y = PchipInterpolator(tk, Y)(u); k = tk >= T_SPLINE - 3.5; w = np.clip((u - T_SPLINE) / 3.0, 0, 1)[:, None]; w = w * w * (3 - 2 * w)
        return smooth(y * (1 - w) + CubicSpline(tk[k], Y[k], bc_type='natural')(np.maximum(u, tk[k][0])) * w, s)
    tight = np.interp(t, [0, 54, 57, 75, 79, 86, 120], [15, 11, 5.5, 5.5, 9, 16, 26])      # smoothing radius in frames, small in the narrow metro
    def smooth(y, s): lv = [6, 10, 16, 26]; ys = np.stack([gaussian_filter1d(y, k * s, axis=0, mode='nearest') for k in lv]); w = np.clip(tight, lv[0], lv[-1]); i = np.clip(np.searchsorted(lv, w, side='right') - 1, 0, len(lv) - 2); f = ((w - np.array(lv)[i]) / (np.array(lv)[i + 1] - np.array(lv)[i]))[:, None]; k = np.arange(len(t)); return ys[i, k] * (1 - f) + ys[i + 1, k] * f
    p = curve(P, 1.0); q = curve(L, 1.15); ln = gaussian_filter1d(PchipInterpolator(tk, [w[3] for w in WAY])(np.clip(t, 0, SECONDS)), 14); ex = gaussian_filter1d(PchipInterpolator(tk, [w[4] for w in WAY])(np.clip(t, 0, SECONDS)), 10)
    f = q - p; f /= np.linalg.norm(f, axis=1, keepdims=True); f = gaussian_filter1d(f, 5, axis=0); f /= np.linalg.norm(f, axis=1, keepdims=True)
    yaw = np.unwrap(np.arctan2(f[:, 1], f[:, 0])); pit = np.arcsin(f[:, 2]); vel = np.gradient(p, 1 / FPS, axis=0); sp = np.linalg.norm(vel, axis=1); yr = np.gradient(yaw, 1 / FPS); roll = gaussian_filter1d(np.clip(-yr * np.clip(sp, 3, 28) / 9.81 * .55, -.16, .16), 14)
    n = lambda a, b, c: np.sin(t * a + c) * .6 + np.sin(t * b + 2 * c) * .4; amp = np.interp(t, [0, 14, 18, 56, 58, 76, 80, 104, 120], [.4, .5, 1, 1, .8, .8, .8, .5, .3]) * sway
    yaw = yaw + .0032 * n(1.9, 3.1, .3) * amp; pit = pit + .0028 * n(2.3, 3.7, 1.7) * amp; roll = roll + .004 * n(1.3, 2.1, 2.9) * amp; p = p + np.c_[n(1.7, 2.9, 4.1), n(1.5, 2.6, 5.3), n(2.1, 3.3, 6.1)] * (.035 * amp)[:, None]
    k = slice(FPS * 2, FPS * 2 + FRAMES); p, yaw, pit, roll, ln, ex, t = p[k], yaw[k], pit[k], roll[k], ln[k], ex[k], t[k]; b = t >= T_JUMP; wp = np.where(b[:, None], from_B(p), from_A(p)); wy = yaw + np.where(b, B_ANG, A_ANG)
    return dict(t=t, local=p, pos=wp, yaw=wy, pitch=pit, roll=roll, lens=ln, exposure=ex, after=b)


_tr = None
def T_(): global _tr; _tr = _tr or track(); return _tr


def t_at_u(u):
    """time at which the camera passes boulevard coordinate u"""
    tr = T_(); m = tr['t'] < 57; cu = fp.to_uv(tr['pos'][m][:, :2])[0]; return np.interp(u, np.maximum.accumulate(cu), tr['t'][m])


def matrix(tr, i):
    y, p, r = tr['yaw'][i], tr['pitch'][i], tr['roll'][i]; f = np.array([math.cos(y) * math.cos(p), math.sin(y) * math.cos(p), math.sin(p)]); s = np.cross(f, (0, 0, 1)); s /= np.linalg.norm(s); u = np.cross(s, f); c, d = math.cos(r), math.sin(r); s2 = s * c + u * d; u2 = u * c - s * d; m = np.eye(4); m[:3, 0] = s2; m[:3, 1] = u2; m[:3, 2] = -f; m[:3, 3] = tr['pos'][i]; return m


def bake(scene, coll):
    """camera with one key per frame; the jump inside the tunnel is a hard step, so motion blur never sees it"""
    import bpy
    from mathutils import Matrix
    tr = T_(); c = bpy.data.cameras.new('One Take'); o = bpy.data.objects.new('One Take', c); coll.objects.link(o); scene.camera = o; c.clip_start = .04; c.clip_end = 60000; c.sensor_width = 36; o.rotation_mode = 'QUATERNION'; n = len(tr['t']); fr = np.arange(1, n + 1, dtype=np.float32); qs = np.array([Matrix(matrix(tr, i)[:3, :3].tolist()).to_quaternion() for i in range(n)])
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
    print('  t     u/v or local x,y      z   speed  yaw/s  pit/s   acc  lens  roll')
    for s in np.r_[np.arange(0, 56, 2), np.arange(56, 78, 1), np.arange(78, 120, 2)]:
        i = int(s * FPS); a = tr['pos'][i]; u, w = fp.to_uv(a[:2]); where = f'u {u:7.1f} v {w:6.1f}' if s < 57 else f'x {p[i, 0]:7.1f} y {p[i, 1]:6.1f}' if s < 75.5 else f'X {a[0]:7.1f} Y {a[1]:6.1f}'; print(f'{s:5.1f}  {where}  {a[2]:6.1f}  {v[i]:5.1f}  {yr[i]:5.1f}  {pr[i]:5.1f}  {acc[min(i, len(acc) - 1)]:5.1f}  {tr["lens"][i]:4.1f}  {math.degrees(tr["roll"][i]):5.1f}')
