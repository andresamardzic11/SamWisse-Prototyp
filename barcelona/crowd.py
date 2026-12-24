"""Fills the walk of the camera with people: strollers, groups, terrace guests, tourists at the Sagrada Familia, passengers in the metro."""
import math
import numpy as np, bpy, shapely
from scipy.spatial import cKDTree
from kit import *
import flightplan as fp, camera, people as P, movers, hero, alive

pi = math.pi; KERB = .14; FACE = lambda a: a + pi / 2   # yaw that makes a person (built facing -y) look into direction a
AU = camera.A_ANG


def clear_of_camera(p, r=1.45, a=None, sp=None, tr=None):
    """where the camera flies at eye level nobody may stand (or walk, if a, sp, tr are given) closer than r"""
    c = camera.T_(); k = (c['pos'][:, 2] < 2.95) & ((c['t'] > camera.at(74.6)) | (c['t'] < camera.at(57))); t, q = c['t'][k][::2], c['pos'][k][::2, :2]; p = np.atleast_2d(p)[:, :2]; out = np.ones(len(p), bool)
    for i in range(len(p)): w = p[i] if a is None else p[i] + np.outer((t - tr[i]) * sp[i], (math.cos(a[i]), math.sin(a[i]))); out[i] = np.hypot(*(q - w).T).min() > r
    return out


def walkers(ctx, rng, n_prom=300, n_boul=330, n_sag=230):
    ob = ctx['obstacles']; tree = cKDTree(ob[:, :2]); rmax = ob[:, 2].max(); cr = np.load(f'{CACHE}/crossings.npy'); walk = shapely.unary_union([ctx['raised'].buffer(-.3)] + [shapely.Point(c).buffer(5.5) for c in cr]).difference(ctx['water'].buffer(1.1)); shapely.prepare(walk); b = np.load(f'{CACHE}/hero_edges.pkl', allow_pickle=True); Bt = shapely.STRtree([shapely.LineString([p, q]) for p, q in zip(b['p0'], b['p1'])]); out = []
    def ok(p, a, sp, t0, t1):
        t = np.arange(t0, t1, .35); q = p + np.outer(t * sp, (math.cos(a), math.sin(a)))
        if not shapely.contains_xy(walk, q[:, 0], q[:, 1]).all(): return False
        for qi, near in zip(q, tree.query_ball_point(q, rmax + .35)):
            if any(np.hypot(*(ob[k, :2] - qi)) < ob[k, 2] + .33 for k in near): return False
        return not len(Bt.query(shapely.LineString([q[0], q[-1]]), 'dwithin', .55))
    def fill(n, samp, w0, w1):
        c = tries = 0
        while c < n and tries < n * 60:
            tries += 1; p, a, tr = samp(); sp = float(np.clip(rng.normal(1.22, .2), .75, 1.75))
            if not ok(p, a, sp, w0, w1): continue
            k = 1 if rng.random() < .62 else 2 if rng.random() < .8 else 3; sd = np.array([-math.sin(a), math.cos(a)])
            for j in range(k):   # couples and small groups side by side
                q = p + sd * (.62 * j) + rng.normal(0, .05, 2)
                if j and not ok(q, a, sp, w0, w1): break
                out.append((*q, KERB, a, sp * rng.uniform(.985, 1.015), tr)); c += 1
    def prom(): u = rng.uniform(-325, 36); v = rng.uniform(-10.5, 11) if rng.random() < .72 else rng.uniform(-25, 26); return fp.uv(u, v), AU + (0 if rng.random() < .5 else pi) + rng.normal(0, .05), camera.t_at_u(u)
    def boul():
        u = rng.uniform(44, 556); s = rng.random() < .5; v = rng.uniform(8.6, 23) if s else rng.uniform(-26, -11.5); return fp.uv(u, v), AU + (0 if rng.random() < .5 else pi) + rng.normal(0, .02), camera.t_at_u(u)
    def zebra(): c = cr[rng.integers(len(cr))]; return c + rng.normal(0, 1.2, 2), rng.uniform(0, 2 * pi), camera.t_at_u(float(np.clip(fp.to_uv(c)[0], 0, 550)))
    def sag(): r = rng.uniform(20, 165); a = rng.uniform(0, 2 * pi); p = np.array([-262., 900.]) + r * np.array([math.cos(a), math.sin(a)]) * .9; return p, rng.uniform(0, 2 * pi), rng.uniform(camera.at(75), camera.at(88))
    fill(n_prom, prom, -11, 5); fill(n_boul, boul, -9, 5); fill(n_sag, sag, -9, 9); out = np.array(out); return out[clear_of_camera(out, 1.45, out[:, 3], out[:, 4], out[:, 5])]


def groups(ctx, rng):
    """standing people: (x, y, z, yaw, pose index)"""
    ob = ctx['obstacles']; tree = cKDTree(ob[:, :2]); walk = ctx['raised'].buffer(-.4).difference(ctx['water'].buffer(1.0)); shapely.prepare(walk); out = []; free = lambda p, r=.5: shapely.contains_xy(walk, *p) and all(np.hypot(*(ob[k, :2] - p)) > ob[k, 2] + r for k in tree.query_ball_point(p, 3.0)); T_ = [1, 12, 0, 2, 7, 4, 3, 14]
    def group(p):
        k = rng.integers(2, 5); r = .45 + .12 * k; a0 = rng.uniform(0, 6.3)
        for j in range(k): a = a0 + 2 * pi * j / k + rng.normal(0, .15); q = p + r * np.array([math.cos(a), math.sin(a)]); out.append((*q, KERB, FACE(a + pi), int(rng.choice(T_)))) if free(q, .25) else None
    for n, f in ((26, lambda: fp.uv(rng.uniform(-320, 30), rng.uniform(-11, 11.5) if rng.random() < .6 else rng.uniform(-24, 25))), (44, lambda: fp.uv(rng.uniform(46, 552), rng.uniform(9, 22.5) if rng.random() < .5 else rng.uniform(-25.5, -12)))):
        c = 0
        while c < n: p = f(); c += 1; group(p) if free(p, .9) else None
    for _ in range(46):   # singles looking at phones or waiting
        p = fp.uv(rng.uniform(-320, 552), rng.choice([-1, 1]) * rng.uniform(9, 24)); out.append((*p, KERB, rng.uniform(0, 6.3), int(rng.choice([3, 8, 2, 4, 15])))) if free(p) else None
    for s in np.arange(-26, 1, 2.3):   # people photographing the Arc
        for v in (-3.4, 3.2): p = fp.uv(-52 + s + rng.normal(0, .5), v * rng.uniform(.8, 2.6)); out.append((*p, KERB, FACE(AU + rng.normal(0, .12)), int(rng.choice([5, 11, 10, 8])))) if rng.random() < .55 and free(p) else None
    sf = fp.SF; w = ctx['water']; pond = min((g for g in (w.geoms if hasattr(w, 'geoms') else [w])), key=lambda g: g.distance(shapely.Point(fp.POND))); ring = pond.buffer(1.9).exterior
    for s in np.arange(0, ring.length, 1.5):   # tourists around the pond
        p = np.array(ring.interpolate(s + rng.normal(0, .3)).coords[0]); d = sf - p; a = math.atan2(d[1], d[0])
        if rng.random() < .52 and free(p, .2) and abs(np.cross(np.r_[d / np.hypot(*d), 0], np.r_[p - camera.B_EXIT[:2], 0])[2]) > 2.2: out.append((*p, KERB, FACE(a + rng.normal(0, .3)), int(rng.choice([5, 10, 11, 13, 9, 7, 4, 8, 1]))))
    for _ in range(170):
        p = np.array([-262., 900.]) + rng.normal(0, 52, 2); d = sf - p; a = math.atan2(d[1], d[0])
        if free(p) and np.hypot(*d) > 46 and abs(np.cross(np.r_[(sf - camera.B_EXIT[:2]) / np.hypot(*(sf - camera.B_EXIT[:2])), 0], np.r_[p - camera.B_EXIT[:2], 0])[2]) > 2.4: out.append((*p, KERB, FACE(a + rng.normal(0, .5)), int(rng.choice([5, 10, 11, 13, 9, 7, 0, 4, 8, 6]))))
    out = np.array(out); return out[clear_of_camera(out)]


def seated(rng, hips):
    """guests on the terraces and on the benches: (x, y, z, yaw, pose)"""
    out = []; n = len(hips)
    def seat(p, a, zs): k = int(rng.integers(n)); y = FACE(a) + rng.normal(0, .10); h = hips[k]; c, s = math.cos(y), math.sin(y); out.append((p[0] - (c * h[0] - s * h[1]), p[1] - (s * h[0] + c * h[1]), zs + .115 - h[2], y, k))
    for x, y, ang in np.load(f'{CACHE}/seats.npy'):
        if rng.random() < .16: continue
        for k in range(4):
            if rng.random() < .66: a = ang + k * pi / 2 + pi / 4; seat(np.array([x, y]) + .74 * np.array([math.cos(a), math.sin(a)]), a + pi, KERB + .45)
    for x, y, a in np.load(f'{CACHE}/benches.npy'):
        for o in (-.52, .1, .62):
            if rng.random() < .30: seat(np.array([x, y]) + o * np.array([math.cos(a), math.sin(a)]) + .06 * np.array([-math.sin(a), math.cos(a)]), a + pi / 2, KERB + .44)
    out = np.array(out); return out[clear_of_camera(out)]


def build(C, ctx, metro=None):
    rng = np.random.default_rng(2024); L, stride, St, names, Si, chars, ms = P.library(); w = walkers(ctx, rng); n = len(w); T = 121.0; tab = movers.table('Walker Table', movers.straight(w[:, :3], w[:, 3], w[:, 4], T, w[:, 5]), C); k = rng.integers(0, len(P.WALKERS), n); amp = stride[k]
    o = movers.mover('Walkers', L, tab, T, np.arange(n), C, idx=k, stride=amp, ph0=rng.random(n), phases=P.NP, rot0=(0, 0, pi / 2), scale=rng.uniform(.95, 1.05, n), rnd=rng.random(n)); g = groups(ctx, rng); scatter('Standing People', St, g[:, :3], alive.pick(g[:, 4], alive.NS, 1), g[:, 3], rng.uniform(.95, 1.05, len(g)), C, rnd=rng.random(len(g))); hips = [np.array(x['hip']) for x in sorted(Si.objects, key=lambda x: x.name)][:alive.NC]; s = seated(rng, hips); scatter('Seated People', Si, s[:, :3], alive.pick(s[:, 4], alive.NC, 2), s[:, 3], 1.0, C, rnd=rng.random(len(s))); print('people: walking', n, 'standing', len(g), 'seated', len(s)); return dict(walk=L, stride=stride, stand=St, sit=Si, chars=chars, mats=ms, hips=hips, walkers=w, groups=g)


if __name__ == '__main__':
    import street, facades, city, time, traffic, pickle; reset(); t = time.time(); ctx = street.build(); traffic.build(coll('TRAFFIC')); build(coll('PEOPLE'), ctx); facades.build(coll('FACADES')); city.sky(bpy.context.scene); camera.bake(bpy.context.scene, coll('CAM')); save(f'{CACHE}/crowd.blend'); print(round(time.time() - t, 1), 's')
