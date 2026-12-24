"""Placa de Tetuan, the last second before the metro: a tunnel of light arches over the bike lane, trees wrapped in fairy lights, people who stop to look.
Has its own random numbers and its own objects, so changes here leave the rest of the film as it is."""
import math
import numpy as np, bpy, shapely
from kit import *
import camera, flightplan as fp, movers, street as ST
from facades import text_mesh

pi = math.pi; KERB = .14; MID = -2.0; YU, YV = ST.YAW_U, ST.YAW_V; FACE = lambda a: a + pi / 2
ARCHES = (526.4, 530.4, 534.4, 538.4, 542.4)                       # u of the five arches
TREES = [(531.6, -9.0, 0, 1.0), (537.6, -9.3, 1, 1.0), (542.3, -14.2, 2, .95), (532.4, 4.9, 2, .92), (537.4, 7.4, 0, .95), (542.0, 12.0, 1, 1.0)]   # u, v, kind, size
IRON, BULB, STAR, ROPE, BASE, GOLD = range(6)


def arch_mats():
    return [mat('Arch Frame', color=(.10, .10, .10), rough=.4, metal=.7), emat('Arch Bulb', (1.0, .55, .19), 21, False), emat('Arch Star', (.78, .89, 1.0), 11, False), emat('Arch Rope', (1.0, .46, .13), 5.5, False), mat('Arch Ballast', color=(.045, .045, .05), rough=.8), emat('Arch Gold', (1.0, .40, .07), 9, False)]


def path(r, z0=2.0, n=40):
    """outline of an arch: up, half circle, down; x across, z up"""
    a = np.linspace(pi, 0, n); return np.r_[[[-r, 0.0]], np.c_[r * np.cos(a), z0 + r * np.sin(a)], [[r, 0.0]]]


def along(p, d):
    """points every d metres on a polyline"""
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; s = np.arange(d / 2, L[-1], d); return np.stack([np.interp(s, L, p[:, k]) for k in range(p.shape[1])], 1)


def arch():
    m = MB(); r0, r1 = 3.30, 3.72; ball = sphere(.030, 6, 4); y3 = lambda q, y: np.c_[q[:, 0], np.full(len(q), y), q[:, 1]]; at = lambda P: np.array([T(*p) for p in P])
    for y in (-.16, .16):
        for r in (r0, r1): q = path(r); m.add(tube(y3(q, y), .018, 6), IRON, smooth=True); m.many(ball, at(y3(along(q, .17), y * 1.25)), BULB, smooth=True)
        a, b = along(path(r0), .36), along(path(r1), .385); k = min(len(a), len(b)); [m.add(cyl((a[i, 0], y, a[i, 1]), (b[j, 0], y, b[j, 1]), .007, n=4, caps=False), IRON) for i in range(k) for j in (i, i + 1) if j < k]
    q = path((r0 + r1) / 2); m.add(tube(y3(q, -.02), .020, 6), ROPE, smooth=True)
    for r in (r0, r1): [m.add(cyl((x, -.16, z), (x, .16, z), .008, n=4, caps=False), IRON) for x, z in along(path(r), .9)]
    for s in (-1, 1):   # ballast and a curl of gold light at the springing of the arch
        m.add(box(.62, .72, .22, (s * 3.51, 0, .11)), BASE); t = np.linspace(0, 2.6 * pi, 40); c = np.c_[s * (3.95 + (.40 - .042 * t) * np.cos(t)), np.full(40, 0.0), 2.25 + (.40 - .042 * t) * np.sin(t)]; m.add(tube(c, .017, 5), GOLD, smooth=True)
    for k in range(8):   # star at the crown
        a = k * pi / 4; L = .62 if k % 2 == 0 else .36; w = .075; e, f = np.array([math.cos(a), 0, math.sin(a)]), np.array([-math.sin(a), 0, math.cos(a)]); c = np.array([0, -.05, 2.0 + r1 + .30]); m.add((np.array([c + e * .05 + f * w, c + e * L, c + e * .05 - f * w, c + e * .05 + (0, .10, 0)]), np.array([[0, 1, 2], [0, 3, 1], [1, 3, 2]])), STAR)
    return m


def lettering():
    """BARCELONA in lights over the first arch"""
    m = MB(); v, f = text_mesh('BARCELONA', .78, .03); w = (v[:, 0].max() - v[:, 0].min()); v = v - [(v[:, 0].max() + v[:, 0].min()) / 2, 0, 0]; v[:, 0] *= 5.4 / w; [m.add((v + (0, -.22, 6.62), [q]), STAR) for q in f]
    for z in (6.20, 7.04): m.add(cyl((-2.95, -.12, z), (2.95, -.12, z), .016, n=6), IRON)
    for x in np.linspace(-2.9, 2.9, 7): m.add(cyl((x, -.12, 2.0 + math.sqrt(max(3.72 ** 2 - x * x, 0))), (x, -.12, 7.04), .012, n=5), IRON)
    q = along(np.array([[-2.95, 7.14], [2.95, 7.14]]), .17); m.many(sphere(.026, 6, 4), np.array([T(x, -.14, z) for x, z in q]), BULB, smooth=True); return m


def wrap(m, limbs, bulb):
    """a chain of lights wound around trunk and main branches"""
    for lev, p, r in limbs:
        if lev > 2: continue
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; pitch = (.17, .15, .16)[lev]; rm = float(r.mean()) + .022; s = np.arange(.5 if lev == 0 else .05, L[-1], pitch * .115 / math.hypot(2 * pi * rm, pitch)); c = np.stack([np.interp(s, L, p[:, k]) for k in range(3)], 1); rr = np.interp(s, L, r) + .022; d = np.gradient(c, axis=0); d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9
        e = np.cross(d, (.31, .95, .02)); e /= np.linalg.norm(e, axis=1, keepdims=True); f = np.cross(d, e); a = 2 * pi * s / pitch; q = c + (e * np.cos(a)[:, None] + f * np.sin(a)[:, None]) * rr[:, None]; m.many(bulb, np.array([T(*x) for x in q]), 2)


def build(C, ctx, lib):
    rng = np.random.default_rng(1714); at = lambda u, v, z=KERB: np.array([*fp.uv(u, v), z]); A = arch_mats(); LA = lib_coll('LIB arches'); lib_obj(LA, 'a0arch', arch(), A)
    scatter('Light Arches', LA, [at(u, MID) for u in ARCHES], 0, YV, 1.0, C); o = lettering().obj('Barcelona Lettering', A, C); o.location = at(ARCHES[0], MID); o.rotation_euler = (0, 0, YV)
    for k, u in enumerate(ARCHES): [light(f'Arch Light {k}{s}', 'POINT', at(u, MID + v, 4.5), 115, kelvin(2500), .35, C) for s, v in (('a', -2.3), ('b', 2.3))]
    # trees in fairy lights
    LT = lib_coll('LIB light trees'); tm = [bpy.data.materials['Plane Bark'], bpy.data.materials['Plane Leaves'], emat('Fairy Light', (1.0, .55, .20), 24, False)]; ball = sphere(.017, 5, 3)
    for k, (H, lv) in enumerate(((9.6, 9000), (10.4, 9500), (8.6, 8000))): limbs = []; m = ST.plane_tree(120 + k, H, lv, limbs=limbs); wrap(m, limbs, ball); lib_obj(LT, f't{k}', m, tm); print('light tree', k, m.faces)
    scatter('Light Trees', LT, [at(u, v) for u, v, *_ in TREES], [k for *_, k, s in TREES], rng.uniform(0, 6.28, len(TREES)), [s for *_, s in TREES], C, rnd=rng.random(len(TREES))); [light(f'Tree Light {k}', 'POINT', at(u, v, 4.4 * s), 150, kelvin(2400), .6, C) for k, (u, v, _, s) in enumerate(TREES)]
    # furniture from the street library
    F = {o.name[4:]: i for i, o in enumerate(sorted(bpy.data.collections['LIB furniture'].objects, key=lambda o: o.name))}; it = []; put = lambda n, u, v, yaw, tg=-99., tr=999., inv=1.: it.append((n, u, v, yaw, tg, tr, inv))
    for a, b in zip(ARCHES[:-1], ARCHES[1:]): [put('planter', (a + b) / 2, v, YU) for v in (MID - 3.55, MID + 3.55)]
    put('signal', 543.0, -7.9, YV + pi, 33., 61., 1.); put('signal', 551.7, -6.5, YV + pi, 33., 61., 1.); put('kiosk', 540.6, 9.3, math.atan2(-fp.V[1] * .75 - fp.U[1] * .66, -fp.V[0] * .75 - fp.U[0] * .66) - pi / 2); put('bench', 534.6, 4.6, YU + pi); put('bench', 534.9, -8.4, YU); put('bin', 536.3, 4.5, YU); put('bin', 551.3, 5.4, YU)
    scatter('Plaza Furniture', bpy.data.collections['LIB furniture'], [at(u, v) for _, u, v, *_ in it], [F[n] for n, *_ in it], [q[3] for q in it], 1.0, C, rnd=rng.random(len(it)), **{k: np.array([q[4 + j] for q in it]) for j, k in enumerate(('tg', 'tr', 'inv'))})
    # who stands here: (u, v, looks towards u, v, pose)
    S = [(528.4, -6.4, 545, -2, 5), (528.9, -7.2, 545, -3, 10), (529.0, 2.9, 545, -2, 11), (529.7, 3.4, 545, -2, 13), (533.6, -6.5, 534.3, -7.3, 1), (534.5, -7.2, 533.6, -6.6, 12), (533.7, -7.4, 534.4, -6.7, 7),
         (536.1, 2.7, 536.9, 3.5, 2), (537.0, 3.3, 536.1, 2.8, 7), (540.2, -6.9, 526, -2, 5), (540.9, -7.5, 526, -2, 9), (541.5, -6.6, 527, -2, 4), (541.2, 3.3, 541.9, 4.2, 12), (542.0, 4.3, 541.2, 3.3, 1), (542.2, 3.2, 541.4, 4.0, 14),
         (538.7, 6.9, 540.6, 9.2, 8), (539.8, 6.6, 540.6, 9.2, 0), (550.5, 3.2, 549.9, 3.9, 3), (551.0, 4.2, 550.4, 3.3, 7), (552.8, 1.0, 545, -1, 8), (550.6, -5.0, 545, -3, 2), (553.9, 1.2, 552.8, 1.9, 15)]
    p = np.array([at(u, v) for u, v, *_ in S]); q = np.array([at(a, b) for _, _, a, b, _ in S]); d = q - p; scatter('Plaza People', lib['stand'], p, [s[4] for s in S], FACE(np.arctan2(d[:, 1], d[:, 0])) + rng.normal(0, .08, len(S)), rng.uniform(.95, 1.05, len(S)), C, rnd=rng.random(len(S)))
    # who walks: over the zebra and across the square, never through each other, the furniture or the camera
    land, lane, _ = ST.gate_polys(); ok_area = ctx['raised'].union(ctx['bike']).intersection(shapely.Polygon([fp.uv(*x) for x in ((516, -26), (516, 26), (548, 26), (548, -26))])).buffer(-.35).union(shapely.Polygon([fp.uv(*x) for x in ((541, -4.2), (541, 4.4), (551, 4.4), (551, -4.2))])).union(land.buffer(-.3)).difference(shapely.Polygon([fp.uv(*x) for x in ((551.3, -4.4), (551.3, .5), (565, .5), (565, -4.4))]))
    block = [(*fp.uv(u, v), .5) for u, v, *_ in TREES] + [(*fp.uv(u, MID + s * 3.5), .55) for u in ARCHES for s in (-1, 1)] + [(*x[:2], .5) for x in p] + [(*fp.uv(u, v), dict(planter=.9, bench=1.1, kiosk=2.3).get(n, .4)) for n, u, v, *_ in it] + [(*o_[:2], o_[2] + .1) for o_ in ctx['obstacles'] if np.hypot(*(o_[:2] - fp.uv(538, 0))) < 34]; B = np.array(block); W = []
    old = np.concatenate([[(x[0], x[1], x[3], x[4], x[5]) for x in lib['walkers']]]); t = np.arange(49.5, 58.8, .25); tr = lambda w: np.array(w[:2]) + np.outer((t - w[4]) * w[3], (math.cos(w[2]), math.sin(w[2]))); cam = camera.T_(); ci = np.searchsorted(cam['t'], t); cp = cam['pos'][ci][:, :2]; tracks = [tr(w) for w in old if np.hypot(*(w[:2] - fp.uv(538, 0))) < 60]
    st_old = lib['groups'][:, :2]; st_old = st_old[np.hypot(*(st_old - fp.uv(538, 0)).T) < 40]; print('people already on the square', len(st_old), 'walking near', len(tracks))
    for n, samp in ((13, lambda: (547.0, rng.choice([-1, 1]) * 1.0 * rng.uniform(1.1, 3.0) + (1.6 if rng.random() < 1 else 0), rng.choice([0, pi]) + rng.normal(0, .04), rng.uniform(52.5, 58.0))), (12, lambda: (rng.uniform(524, 545), rng.uniform(-14, 13), rng.uniform(0, 2 * pi), rng.uniform(53.0, 57.5)))):
        c = tries = 0
        while c < n and tries < 4000:
            tries += 1; u, v, a, t0 = samp(); w = (*fp.uv(u, v), a + YU, float(np.clip(rng.normal(1.25, .15), .9, 1.6)), t0); k = tr(w); near = np.abs(t - 55.6) < 3.1
            if not shapely.contains_xy(ok_area, k[near][:, 0], k[near][:, 1]).all() or np.hypot(*(k[near][:, None] - B[None, :, :2]).transpose(2, 0, 1)).__sub__(B[None, :, 2]).min() < .1: continue
            if len(st_old) and np.hypot(*(k[near][:, None] - st_old[None]).transpose(2, 0, 1)).min() < .7: continue
            if any(np.hypot(*(k[near] - q_[near]).T).min() < .75 for q_ in tracks) or np.hypot(*(k - cp).T).min() < 1.7 or (np.hypot(*(k[None, near] - cam['pos'][(cam['t'] > 53) & (cam['t'] < 57)][::3, None, :2]).transpose(2, 0, 1)).min() < 1.35): continue
            tracks.append(k); W.append((*w[:2], KERB, *w[2:])); c += 1
    W = np.array(W); n = len(W); k = rng.integers(0, 12, n); tab = movers.table('Plaza Table', movers.straight(W[:, :3], W[:, 3], W[:, 4], 121.0, W[:, 5]), C)
    import people as P
    movers.mover('Plaza Walkers', lib['walk'], tab, 121.0, np.arange(n), C, idx=k, stride=np.asarray(lib['stride'])[k], ph0=rng.random(n), phases=P.NP, rot0=(0, 0, pi / 2), scale=rng.uniform(.95, 1.05, n), rnd=rng.random(n)); print('plaza: standing', len(S), 'walking', n)
