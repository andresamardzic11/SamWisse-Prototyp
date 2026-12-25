"""The two squares with special lights. build(): Placa de Tetuan, the last second before the metro: a tunnel of light arches over the bike lane, trees wrapped in fairy lights, people who stop to look.
gaudi(): Placa de Gaudi in front of the basilica: lanterns floating on the pond, trees with fairy lights and floodlights, glowing globes in the grass.
Both have their own random numbers and their own objects, so changes here leave the rest of the film as it is."""
import math
import numpy as np, bpy, shapely
from kit import *
import alive, camera, flightplan as fp, movers, street as ST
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


def arch(star=True):
    m = MB(); r0, r1 = 3.30, 3.72; ball = sphere(.030, 6, 4); y3 = lambda q, y: np.c_[q[:, 0], np.full(len(q), y), q[:, 1]]; at = lambda P: np.array([T(*p) for p in P])
    for y in (-.16, .16):
        for r in (r0, r1): q = path(r); m.add(tube(y3(q, y), .018, 6), IRON, smooth=True); m.many(ball, at(y3(along(q, .17), y * 1.25)), BULB, smooth=True)
        a, b = along(path(r0), .36), along(path(r1), .385); k = min(len(a), len(b)); [m.add(cyl((a[i, 0], y, a[i, 1]), (b[j, 0], y, b[j, 1]), .007, n=4, caps=False), IRON) for i in range(k) for j in (i, i + 1) if j < k]
    q = path((r0 + r1) / 2); m.add(tube(y3(q, -.02), .020, 6), ROPE, smooth=True)
    for r in (r0, r1): [m.add(cyl((x, -.16, z), (x, .16, z), .008, n=4, caps=False), IRON) for x, z in along(path(r), .9)]
    for s in (-1, 1):   # ballast and a curl of gold light at the springing of the arch
        m.add(box(.62, .72, .22, (s * 3.51, 0, .11)), BASE); t = np.linspace(0, 2.6 * pi, 40); c = np.c_[s * (3.95 + (.40 - .042 * t) * np.cos(t)), np.full(40, 0.0), 2.25 + (.40 - .042 * t) * np.sin(t)]; m.add(tube(c, .017, 5), GOLD, smooth=True)
    for k in range(8 if star else 0):   # star at the crown
        a = k * pi / 4; L = .62 if k % 2 == 0 else .36; w = .075; e, f = np.array([math.cos(a), 0, math.sin(a)]), np.array([-math.sin(a), 0, math.cos(a)]); c = np.array([0, -.05, 2.0 + r1 + .30]); m.add((np.array([c + e * .05 + f * w, c + e * L, c + e * .05 - f * w, c + e * .05 + (0, .10, 0)]), np.array([[0, 1, 2], [0, 3, 1], [1, 3, 2]])), STAR)
    return m


def wrap(m, limbs, bulb):
    """a chain of lights wound around trunk and main branches"""
    for lev, p, r in limbs:
        if lev > 2: continue
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]; pitch = (.17, .15, .16)[lev]; rm = float(r.mean()) + .022; s = np.arange(.5 if lev == 0 else .05, L[-1], pitch * .115 / math.hypot(2 * pi * rm, pitch)); c = np.stack([np.interp(s, L, p[:, k]) for k in range(3)], 1); rr = np.interp(s, L, r) + .022; d = np.gradient(c, axis=0); d /= np.linalg.norm(d, axis=1, keepdims=True) + 1e-9
        e = np.cross(d, (.31, .95, .02)); e /= np.linalg.norm(e, axis=1, keepdims=True); f = np.cross(d, e); a = 2 * pi * s / pitch; q = c + (e * np.cos(a)[:, None] + f * np.sin(a)[:, None]) * rr[:, None]; m.many(bulb, np.array([T(*x) for x in q]), 2)


def build(C, ctx, lib):
    rng = np.random.default_rng(1714); at = lambda u, v, z=KERB: np.array([*fp.uv(u, v), z]); A = arch_mats(); LA = lib_coll('LIB arches'); lib_obj(LA, 'a0arch', arch(), A); lib_obj(LA, 'a1plain', arch(False), A); way = camera.T_()['pos']
    scatter('Light Arches', LA, [at(u, MID) for u in ARCHES], [int(np.linalg.norm(way - at(u, MID, KERB + 6.02), axis=1).min() < 1.0) for u in ARCHES], YV, 1.0, C)      # no star where the camera would fly right through it
    for k, u in enumerate(ARCHES): [light(f'Arch Light {k}{s}', 'POINT', at(u, MID + v, 4.5), 115, kelvin(2500), .35, C) for s, v in (('a', -2.3), ('b', 2.3))]
    # trees in fairy lights
    LT = lib_coll('LIB light trees'); tm = [bpy.data.materials['Plane Bark'], bpy.data.materials['Plane Leaves'], emat('Fairy Light', (1.0, .55, .20), 24, False)]; ball = sphere(.017, 5, 3)
    for k, (H, lv) in enumerate(((9.6, 9000), (10.4, 9500), (8.6, 8000))): limbs = []; m = ST.plane_tree(120 + k, H, lv, limbs=limbs); wrap(m, limbs, ball); lib_obj(LT, f't{k}', m, tm); print('light tree', k, m.faces)
    scatter('Light Trees', LT, [at(u, v) for u, v, *_ in TREES], [k for *_, k, s in TREES], rng.uniform(0, 6.28, len(TREES)), [s for *_, s in TREES], C, rnd=rng.random(len(TREES))); [light(f'Tree Light {k}', 'POINT', at(u, v, 4.4 * s), 150, kelvin(2400), .6, C) for k, (u, v, _, s) in enumerate(TREES)]
    n = len(fp.AVENUE); scatter('Avenue Trees', LT, np.c_[fp.AVENUE, np.full(n, .1)], np.arange(n) % 3, rng.uniform(0, 6.28, n), rng.uniform(1.0, 1.22, n), C, rnd=rng.random(n)); [light(f'Avenue Glow {k}', 'POINT', (*q, 4.6), 330, kelvin(2350), .8, C) for k, q in enumerate(fp.AVENUE[::2])]      # the avenue to the tower
    CL = lib_coll('LIB crown lights'); cm = [emat('Crown Light Gold', (1.0, .54, .17), 13, False), emat('Crown Light White', (.60, .80, 1.0), 9, False)]; r2 = np.random.default_rng(77)
    for k in range(3):      # bulbs laid over the crowns
        d = r2.normal(0, 1, (190, 3)); d /= np.linalg.norm(d, axis=1)[:, None]; d = d[d[:, 2] > -.45]; q = d * (4.1, 4.1, 3.4) * r2.uniform(.93, 1.08, (len(d), 1)) + (0, 0, 7.0); m = MB(); w = r2.random(len(q)) < (.12, .5, .88)[k]; [m.many(sphere(.036, 5, 3), np.array([T(*p) for p in q[s]]), i) for i, s in enumerate((~w, w))]; lib_obj(CL, f'c{k}', m, cm)
    scatter('Avenue Crowns', CL, np.c_[fp.AVENUE, np.full(n, .1)], (np.arange(n) // 2) % 3, r2.uniform(0, 6.28, n), r2.uniform(1.0, 1.15, n), C)
    # furniture from the street library
    F = {o.name[4:]: i for i, o in enumerate(sorted(bpy.data.collections['LIB furniture'].objects, key=lambda o: o.name))}; it = []; put = lambda n, u, v, yaw, tg=-99., tr=999., inv=1.: it.append((n, u, v, yaw, tg, tr, inv))
    for a, b in zip(ARCHES[:-1], ARCHES[1:]): [put('planter', (a + b) / 2, v, YU) for v in (MID - 3.55, MID + 3.55)]
    tg, tr_ = camera.T_GATE - 23.3, camera.T_GATE + 4.7; put('signal', 543.0, -7.9, YV + pi, tg, tr_, 1.); put('signal', 551.7, -6.5, YV + pi, tg, tr_, 1.); put('kiosk', 540.6, 9.3, math.atan2(-fp.V[1] * .75 - fp.U[1] * .66, -fp.V[0] * .75 - fp.U[0] * .66) - pi / 2); put('bench', 534.6, 4.6, YU + pi); put('bench', 534.9, -8.4, YU); put('bin', 536.3, 4.5, YU); put('bin', 551.3, 5.4, YU)
    scatter('Plaza Furniture', bpy.data.collections['LIB furniture'], [at(u, v) for _, u, v, *_ in it], [F[n] for n, *_ in it], [q[3] for q in it], 1.0, C, rnd=rng.random(len(it)), **{k: np.array([q[4 + j] for q in it]) for j, k in enumerate(('tg', 'tr', 'inv'))})
    # who stands here: (u, v, looks towards u, v, pose)
    S = [(528.4, -6.4, 545, -2, 5), (528.9, -7.2, 545, -3, 10), (529.0, 2.9, 545, -2, 11), (529.7, 3.4, 545, -2, 13), (533.6, -6.5, 534.3, -7.3, 1), (534.5, -7.2, 533.6, -6.6, 12), (533.7, -7.4, 534.4, -6.7, 7),
         (536.1, 2.7, 536.9, 3.5, 2), (537.0, 3.3, 536.1, 2.8, 7), (540.2, -6.9, 526, -2, 5), (540.9, -7.5, 526, -2, 9), (541.5, -6.6, 527, -2, 4), (541.2, 3.3, 541.9, 4.2, 12), (542.0, 4.3, 541.2, 3.3, 1), (542.2, 3.2, 541.4, 4.0, 14),
         (538.7, 6.9, 540.6, 9.2, 8), (539.8, 6.6, 540.6, 9.2, 0), (550.5, 3.2, 549.9, 3.9, 3), (551.0, 4.2, 550.4, 3.3, 7), (552.8, 1.0, 545, -1, 8), (550.6, -5.0, 545, -3, 2), (553.9, 1.2, 552.8, 1.9, 15)]
    p = np.array([at(u, v) for u, v, *_ in S]); q = np.array([at(a, b) for _, _, a, b, _ in S]); d = q - p; scatter('Plaza People', lib['stand'], p, alive.pick([s[4] for s in S], alive.NS, 6), FACE(np.arctan2(d[:, 1], d[:, 0])) + rng.normal(0, .08, len(S)), rng.uniform(.95, 1.05, len(S)), C, rnd=rng.random(len(S)))
    # who walks: over the zebra and across the square, never through each other, the furniture or the camera
    land, lane, _ = ST.gate_polys(); ok_area = ctx['raised'].union(ctx['bike']).intersection(shapely.Polygon([fp.uv(*x) for x in ((516, -26), (516, 26), (548, 26), (548, -26))])).buffer(-.35).union(shapely.Polygon([fp.uv(*x) for x in ((541, -4.2), (541, 4.4), (551, 4.4), (551, -4.2))])).union(land.buffer(-.3)).difference(shapely.Polygon([fp.uv(*x) for x in ((551.3, -4.4), (551.3, .5), (565, .5), (565, -4.4))]))
    block = [(*fp.uv(u, v), .5) for u, v, *_ in TREES] + [(*fp.uv(u, MID + s * 3.5), .55) for u in ARCHES for s in (-1, 1)] + [(*x[:2], .5) for x in p] + [(*fp.uv(u, v), dict(planter=.9, bench=1.1, kiosk=2.3).get(n, .4)) for n, u, v, *_ in it] + [(*o_[:2], o_[2] + .1) for o_ in ctx['obstacles'] if np.hypot(*(o_[:2] - fp.uv(538, 0))) < 34]; B = np.array(block); W = []
    old = np.concatenate([[(x[0], x[1], x[3], x[4], x[5]) for x in lib['walkers']]]); T0 = camera.T_GATE - .7; t = np.arange(T0 - 6.1, T0 + 3.2, .25); tr = lambda w: np.array(w[:2]) + np.outer((t - w[4]) * w[3], (math.cos(w[2]), math.sin(w[2]))); cam = camera.T_(); ci = np.searchsorted(cam['t'], t); cp = cam['pos'][ci][:, :2]; tracks = [tr(w) for w in old if np.hypot(*(w[:2] - fp.uv(538, 0))) < 60]
    st_old = lib['groups'][:, :2]; st_old = st_old[np.hypot(*(st_old - fp.uv(538, 0)).T) < 40]; print('people already on the square', len(st_old), 'walking near', len(tracks))
    for n, samp in ((13, lambda: (547.0, rng.choice([-1, 1]) * 1.0 * rng.uniform(1.1, 3.0) + (1.6 if rng.random() < 1 else 0), rng.choice([0, pi]) + rng.normal(0, .04), rng.uniform(T0 - 3.1, T0 + 2.4))), (12, lambda: (rng.uniform(524, 545), rng.uniform(-14, 13), rng.uniform(0, 2 * pi), rng.uniform(T0 - 2.6, T0 + 1.9)))):
        c = tries = 0
        while c < n and tries < 4000:
            tries += 1; u, v, a, t0 = samp(); w = (*fp.uv(u, v), a + YU, float(np.clip(rng.normal(1.25, .15), .9, 1.6)), t0); k = tr(w); near = np.abs(t - T0) < 3.1
            if not shapely.contains_xy(ok_area, k[near][:, 0], k[near][:, 1]).all() or np.hypot(*(k[near][:, None] - B[None, :, :2]).transpose(2, 0, 1)).__sub__(B[None, :, 2]).min() < .1: continue
            if len(st_old) and np.hypot(*(k[near][:, None] - st_old[None]).transpose(2, 0, 1)).min() < .7: continue
            if any(np.hypot(*(k[near] - q_[near]).T).min() < .75 for q_ in tracks) or np.hypot(*(k - cp).T).min() < 1.7 or (np.hypot(*(k[None, near] - cam['pos'][(cam['t'] > T0 - 2.6) & (cam['t'] < camera.at(57))][::3, None, :2]).transpose(2, 0, 1)).min() < 1.35): continue
            tracks.append(k); W.append((*w[:2], KERB, *w[2:])); c += 1
    W = np.array(W); n = len(W); k = rng.integers(0, len(lib['stride']), n); tab = movers.table('Plaza Table', movers.straight(W[:, :3], W[:, 3], W[:, 4], 121.0, W[:, 5]), C)
    import people as P
    movers.mover('Plaza Walkers', lib['walk'], tab, 121.0, np.arange(n), C, idx=k, stride=np.asarray(lib['stride'])[k], ph0=rng.random(n), phases=P.NP, rot0=(0, 0, pi / 2), scale=rng.uniform(.95, 1.05, n), rnd=rng.random(n)); print('plaza: standing', len(S), 'walking', n)


# ---------------------------------------------------------------------------------------------------- Placa de Gaudi
WATER = -.16; DARK, PAPER, LENS = range(3)


def spread(rng, inside, n, gap, clear, tries=9000):
    """up to n points inside a polygon, at least `gap` apart (a little more here, a little less there) and away from the discs `clear` = (x, y, r)"""
    x0, y0, x1, y1 = inside.bounds; out = []; clear = np.asarray(clear, float).reshape(-1, 3)
    for _ in range(tries):
        if len(out) >= n: break
        q = rng.uniform((x0, y0), (x1, y1)); g = gap * rng.choice([.55, 1.0, 1.7])
        if shapely.contains_xy(inside, *q) and (np.hypot(*(clear[:, :2] - q).T) > clear[:, 2]).all() and all(np.hypot(*(q - o)) > g for o in out): out.append(q)
    return np.array(out).reshape(-1, 2)


def gaudi(C, ctx):
    rng = np.random.default_rng(1852); cam = camera.T_(); fr = lambda t: int(camera.at(t) * 24); f = np.arange(fr(74.6), fr(83.2), 4); way = cam['pos'][f]; yaw = cam['yaw'][f]
    # lanterns on the water: a wooden tray with a paper shade, they drift a little during the shot
    glow = lambda name, a, b, h, e: mat(name, lambda nt: nt.emission(nt.mix(nt.maprange(nt.sep(nt.node('ShaderNodeTexCoord').outputs['Object'])[2], 0, h, 0, 1), nt.mix(nt.attr('rnd', 'Fac', 'INSTANCER'), a, (1.0, .42, .20)), b), e))
    paper = glow('Lantern Paper', (1.0, .47, .13), (.80, .20, .04), .30, 4.4); paper.cycles.emission_sampling = 'NONE'; LN = lib_coll('LIB lanterns')
    for k, (r, h) in enumerate(((.13, .24), (.11, .30), (.15, .20))): m = MB(); m.add(box(.34, .34, .035, (0, 0, .015)), DARK); m.add(lathe([(r, .035), (r * 1.10, h * .55), (r * .92, h + .035)], 12), PAPER, smooth=True); m.add(lathe([(r * .92, h + .035), (r * .93, h + .05), (r * .70, h + .05)], 12), DARK); lib_obj(LN, f'n{k}', m, [mat('Furn Wood'), paper])
    w = ctx['water']; pond = min((g for g in (w.geoms if hasattr(w, 'geoms') else [w])), key=lambda g: g.distance(shapely.Point(fp.POND))); q = spread(rng, pond.buffer(-1.3), 120, 1.9, [(*p[:2], 1.25) for p in cam['pos'][fr(77.1):fr(82.1):3]]); n = len(q); ob = scatter('Floating Lanterns', LN, np.c_[q, np.full(n, WATER)], rng.integers(0, 3, n), rng.uniform(0, 6.28, n), rng.uniform(.85, 1.2, n), C, rnd=rng.random(n))
    for fr, d in ((fr(70.8), (-.25, -.10, 0)), (fr(85.8), (.25, .16, 0))): ob.location = d; ob.keyframe_insert('location', frame=fr)
    for k, i in enumerate(rng.choice(n, min(n, 14), replace=False)): light(f'Lantern Light {k}', 'POINT', (*q[i], WATER + .42), 14, kelvin(2100), .12, C)
    # trees that frame the basilica: the near ones get chains of lights on trunk and branches (same random tree, so the chain fits), the others floodlights from below
    import tidy; me = bpy.data.objects['Hero Trees'].data; P, ix, rot, sc = (tidy.get(me, k) for k in ('position', 'idx', 'rot', 'scl')); d = P[:, None, :2] - way[None, :, :2]; r = np.hypot(d[..., 0], d[..., 1]); a = (np.arctan2(d[..., 1], d[..., 0]) - yaw[None] + pi) % (2 * pi) - pi; near = np.where((np.abs(a) < .82) & (r > 5), r, 999.).min(1); near[ix > 4] = 999
    A = np.where(near < 37)[0]; B = np.where((near >= 37) & (near < 74))[0]; LC = lib_coll('LIB light chains'); fm = [emat('Chain Bulb', (1.0, .50, .16), 9.5, False)] * 3; ball = sphere(.021, 5, 3)
    for k in range(5): limbs = []; ST.plane_tree(20 + k, (11.5, 12.5, 10.5, 13.0, 9.0)[k], 50, limbs=limbs); m = MB(); wrap(m, limbs, ball); lib_obj(LC, f'c{k}', m, fm)
    scatter('Light Chains', LC, P[A], ix[A], rot[A, 2], sc[A], C); mid = np.array(fp.POND); print('Placa de Gaudi: lanterns', n, 'trees with light chains', len(A), 'with floodlights', len(B))
    for k, i in enumerate(A): light(f'Chain Light {k}', 'POINT', P[i] + (0, 0, 5.0 * sc[i, 2]), 130, kelvin(2350), .6, C)
    LF = lib_coll('LIB floodlight'); m = MB(); m.add(cyl((0, 0, 0), (0, 0, .14), .13, n=12), DARK); m.add(cyl((0, 0, .14), (0, 0, .15), .10, n=12), LENS); lib_obj(LF, 'f0', m, [mat('Furn Metal'), paper, emat('Flood Lens', (1.0, .62, .28), 30, False)]); at_ = []
    from mathutils import Vector
    for k, i in enumerate(B): e = mid - P[i, :2]; e = e / np.hypot(*e); p = P[i] + (*(e * 1.5), .16); at_.append(p - (0, 0, .15)); top = P[i] + (0, 0, 7.0); light(f'Flood {k}', 'SPOT', p + (0, 0, .03), 520, kelvin(2500), .08, C, Vector(top - p).to_track_quat('-Z', 'Y').to_euler(), spot_size=1.9, spot_blend=.7)
    scatter('Flood Fixtures', LF, at_, 0, 0.0, 1.0, C)
    # glowing globes in the grass on both sides of the way
    G = lib_coll('LIB globes'); gm = emat('Globe', (1.0, .56, .22), 2.4, False)
    for k, r in enumerate((.17, .25, .34)): m = MB(); m.add(sphere(r, 20, 14, (0, 0, r * .92)), 0, smooth=True); lib_obj(G, f'g{k}', m, [gm])
    lawn = ctx['raised'].intersection(shapely.LineString(way[way[:, 0] > -200][:, :2]).buffer(19)).difference(pond.buffer(1.6)).difference(ctx['car'].buffer(1.5)); st = np.concatenate([tidy.get(bpy.data.objects['Standing People'].data, 'position')[:, :2], P[:, :2], tidy.get(bpy.data.objects['Street Furniture'].data, 'position')[:, :2], tidy.get(bpy.data.objects['Street Lamps'].data, 'position')[:, :2]]); st = st[np.hypot(*(st - way[14, :2]).T) < 60]
    q = spread(rng, lawn, 26, 2.6, [(*p, 1.0) for p in st] + [(*p[:2], 2.6) for p in way]); k = rng.integers(0, 3, len(q)); ob = scatter('Globes', G, np.c_[q, np.full(len(q), KERB)], k, 0.0, 1.0, C); ob.visible_shadow = False; print('globes', len(q))
    for j, (x, y) in enumerate(q): light(f'Globe Light {j}', 'POINT', (x, y, KERB + (.17, .25, .34)[k[j]]), (9, 16, 26)[k[j]], kelvin(2300), (.15, .22, .30)[k[j]], C)
