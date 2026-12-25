"""Set pieces for the second half of the chase: Avinguda Diagonal with trams, a night market under strings of light and many people, people on Carrer de la Marina,
the tower crane of the basilica and the fireworks around Torre Glories.   Everything is placed along the flight (camera.py) and moves by itself."""
import math
import numpy as np, bpy, shapely
from kit import *
import alive, camera, flightplan as fp, movers, people as P, street as ST
from worksite import particles, spark_mat, flicker

pi = math.pi; KERB = .14; AD = math.atan2(fp.DU[1], fp.DU[0]); T1 = (camera.FRAMES - 1) / camera.FPS; FR2 = np.array([1, camera.FRAMES], np.float32); FACE = lambda a: a + pi / 2
WHITE, GREEN, DARK, GLASS, RUBBER, LED, SEAT, POLE, FLOOR, HEAD, TAIL, STEEL, SIGN, PANEL = range(14)
TRACKS = (-11.5, 9.2); TRAMS = [('A', TRACKS[0], 1, float(camera.t_at_diag(184.0)), 207.0, 9.0), ('B', TRACKS[1], -1, float(camera.t_at_diag(299.0)), 338.0, 9.5)]      # name, track, direction, time, metres along the avenue at that time, speed
D3 = lambda s, o, z=0.0: np.c_[fp.diag(np.atleast_1d(s), 0) + np.multiply.outer(np.broadcast_to(np.atleast_1d(o), np.shape(np.atleast_1d(s))), fp.DV), np.broadcast_to(z, np.shape(np.atleast_1d(s)))]


def tram_at(t): return [(*fp.diag(s0 + d * v * (t - t0), o), AD + (0 if d > 0 else pi), 36.5, 2.5, ('tram', i)) for i, (_, o, d, t0, s0, v) in enumerate(TRAMS)]      # x, y, direction, length, width, name: for tidy.py


# ---------------------------------------------------------------------------------------------------- tram
def tram_mats():
    return [mat('Tram Shell', color=(.62, .64, .62), rough=.22, coat=.7), mat('Tram Stripe', color=(.01, .30, .145), rough=.25, coat=.7), mat('Tram Black', color=(.012, .013, .014), rough=.18, coat=.5), ST.glass_mat(), mat('Tram Bellows', color=(.02, .02, .022), rough=.75), emat('Tram Light', (.95, .98, 1.0), 13.0, False), mat('Tram Seat', lambda nt: nt.bsdf(nt.mix(nt.gt(nt.noise(nt.node('ShaderNodeTexCoord').outputs['Object'], 30, 2), .52), (.02, .22, .12), (.03, .30, .30)), .8)), mat('Tram Pole', color=(.75, .50, .02), rough=.25, coat=.4), mat('Tram Floor', color=(.10, .105, .11), rough=.55), emat('Tram Headlight', (.92, .96, 1.0), 260.0, False), emat('Tram Taillight', (1.0, .02, .012), 70.0, False), mat('Tram Steel', color=(.45, .46, .48), rough=.3, metal=.9), emat('Tram Display', (1.0, .45, .04), 20.0, False), mat('Tram Lining', color=(.50, .51, .50), rough=.45)]


def tram_body():
    """32 m, five modules, the way it runs in Barcelona; x forward, seats and standing places are returned for the passengers"""
    m = MB(); seats, stand = [], []; L = [6.6, 6.0, 6.0, 6.0, 6.6]; x = 16.2; mods = []
    for l in L: mods.append((x - l, x)); x -= l + .42
    prof = lambda z: np.interp(z, [.30, .95, 2.60, 3.02, 3.22, 3.30], [1.17, 1.225, 1.165, 1.03, .80, .40])
    def wall(x0, x1, z0, z1, mt, s, d=0.0):
        zs = np.linspace(z0, z1, max(2, int((z1 - z0) / .22) + 1)); v = np.array([(xx, s * (prof(z) + d), z) for z in zs for xx in (x0, x1)]); i = np.arange(len(zs) - 1) * 2; q = np.stack([i, i + 1, i + 3, i + 2], 1); m.add((v, q if s < 0 else q[:, ::-1]), mt)
    for k, (a, b) in enumerate(mods):
        c = (a + b) / 2; w = b - a; doors = [(c - .68, c + .68)] if k in (1, 2, 3) else [((a + .55 if k == 0 else b - 1.85), (a + 1.85 if k == 0 else b - .55))]
        for s in (-1, 1):
            edges = [a] + [e for d in doors for e in d] + [b]; solid = list(zip(edges[::2], edges[1::2]))
            for p, q in solid:
                wall(p, q, .30, .62, DARK, s); wall(p, q, .62, .90, GREEN, s, .004); wall(p, q, .90, 1.02, WHITE, s); wall(p, q, 2.56, 3.02, WHITE, s); n = max(1, int(round((q - p) / 1.55))); xs = np.linspace(p, q, n + 1); [wall(u + .045, v - .045, 1.02, 2.56, GLASS, s, -.012) for u, v in zip(xs[:-1], xs[1:])]; [wall(u - .045, u + .045, 1.02, 2.56, DARK, s) for u in xs]
            for p, q in doors:
                wall(p, q, 2.56, 3.02, WHITE, s); mid = (p + q) / 2
                for u, v in ((p + .02, mid - .008), (mid + .008, q - .02)): wall(u + .05, v - .05, .44, 2.46, GLASS, s, -.02); wall(u, u + .05, .36, 2.54, DARK, s, .006); wall(v - .05, v, .36, 2.54, DARK, s, .006); wall(u, v, .36, .44, DARK, s, .006); wall(u, v, 2.46, 2.54, DARK, s, .006)
                m.add(cyl((mid - .10, s * 1.24, 1.0), (mid - .10, s * 1.24, 1.8), .014, n=6), POLE); m.add(cyl((mid + .10, s * 1.24, 1.0), (mid + .10, s * 1.24, 1.8), .014, n=6), POLE); m.add(box(q - p, .012, .03, (mid, s * 1.20, 2.60)), SIGN)
        zz = np.array([3.02, 3.22, 3.30]); sec = lambda xx: [(xx, -prof(z), z) for z in zz] + [(xx, prof(z), z) for z in zz[::-1]]; m.add(loft([sec(a), sec(b)], close=False), WHITE, smooth=False); m.add(box(w * .72, 1.35, .26, (c, 0, 3.44)), WHITE); [m.add(box(.03, 1.30, .18, (c + dx, 0, 3.585)), DARK) for dx in np.arange(-w * .30, w * .31, .22)]
        # inside: floor, ceiling, two rows of light, seats, poles
        m.add(box(w, 2.30, .05, (c, 0, .36)), FLOOR); m.add(box(w, 1.9, .03, (c, 0, 2.86)), PANEL); [m.add(box(w - .2, .12, .02, (c, y, 2.835)), LED) for y in (-.52, .52)]
        rows = [x_ for x_ in np.arange(a + .55, b - .3, .78) if not any(p - .30 < x_ < q + .30 for p, q in doors)]
        for i, x_ in enumerate(rows):
            for s in (-1, 1):
                for y in ((.86,) if i % 3 == 2 else (.86, .42)):
                    if k == 0 and x_ > b - 1.7 or k == 4 and x_ < a + 1.7: continue
                    f = 1 if i % 2 == 0 else -1; m.add(box(.42, .41, .06, (x_, s * y, .80)), SEAT); m.add(box(.06, .41, .62, (x_ - f * .21, s * y, 1.12)), SEAT); m.add(box(.10, .36, .40, (x_, s * y, .58)), STEEL); seats.append((x_, s * y, .83, 0 if f > 0 else pi))
        for p, q in doors: [m.add(cyl((xx, y, .38), (xx, y, 2.84), .017, n=8), POLE) for xx in (p - .12, q + .12) for y in (-.74, .74)]; stand += [((p + q) / 2 + dx, y, .385, r) for dx, y, r in ((-.42, -.42, .3), (.36, -.30, 2.6), (.05, .48, -1.6), (-.55, .25, 1.4))]
        [m.add(cyl((a + .1, y, 2.18), (b - .1, y, 2.18), .015, n=6), POLE) for y in (-.62, .62)]; [m.add(box(1.5, .16, .30, (c + dx, s * .78, .24)), DARK) for dx in (-w * .25, w * .25) for s in (-1, 1)]
    for (a, _), (_, b) in zip(mods[:-1], mods[1:]):      # bellows
        for i, xx in enumerate(np.linspace(b, a, 9)[:-1]): r = 1.0 if i % 2 else .94; h = (a - b) / 8; ss = lambda q, r: [(q, -1.16 * r, .42), (q, -1.16 * r, 2.75), (q, -.9 * r, 3.04 * (r + 1) / 2), (q, .9 * r, 3.04 * (r + 1) / 2), (q, 1.16 * r, 2.75), (q, 1.16 * r, .42)]; m.add(loft([ss(xx, r), ss(xx + h, 1.94 - r)], close=False), RUBBER)
    for sgn, xe in ((1, mods[0][1]), (-1, mods[-1][0])):      # cabs with a raked windscreen
        zs = np.array([.30, .62, .90, 1.10, 1.45, 1.85, 2.25, 2.60, 2.90, 3.10, 3.22]); nose = np.interp(zs, [.30, .75, 1.10, 2.60, 3.22], [1.32, 1.52, 1.46, .72, .18]); a = np.linspace(-pi / 2, pi / 2, 21); G = np.array([[(xe + sgn * n_ * max(math.cos(q), 0) ** .62, prof(z) * np.sign(math.sin(q)) * abs(math.sin(q)) ** .72, z) for q in a] for z, n_ in zip(zs, nose)]); K = len(a)
        for i in range(len(zs) - 1):
            for j in range(K - 1): zc, yc = (zs[i] + zs[i + 1]) / 2, abs(G[i, j, 1] + G[i, j + 1, 1]) / 2; mt = DARK if zc < .60 else GREEN if zc < .90 else GLASS if 1.10 < zc < 2.60 and yc < .90 else DARK if 1.0 < zc < 2.62 else WHITE; q = np.array([[0, 1, 3, 2]]); m.add((np.array([G[i, j], G[i, j + 1], G[i + 1, j], G[i + 1, j + 1]]), q if sgn > 0 else q[:, ::-1]), mt, smooth=False)
        [m.add(sphere(.085, 12, 8, (xe + sgn * 1.30, s * .72, .78)), HEAD if sgn > 0 else TAIL, smooth=True) for s in (-1, 1)]; [m.add(box(.03, .34, .035, (xe + sgn * 1.22, s * .80, .98)), HEAD if sgn > 0 else TAIL) for s in (-1, 1)]; m.add(box(.05, 1.0, .20, (xe + sgn * .80, 0, 2.48)), SIGN); m.add(box(.9, 1.9, .06, (xe + sgn * .45, 0, .62)), PANEL)
        [m.add(tube([(xe - sgn * .1, s * 1.18, 2.35), (xe + sgn * .25, s * 1.46, 2.42), (xe + sgn * .32, s * 1.48, 2.10)], .03, 6), DARK) for s in (-1, 1)]
    c = (mods[2][0] + mods[2][1]) / 2; [m.add(tube([(c - .55, y, 3.60), (c + .50, y * .8, 4.55), (c - .15, y * .6, 5.42)], .024, 6), STEEL) for y in (-.42, .42)]; [m.add(cyl((c - .15 + d, -.72, 5.44), (c - .15 + d, .72, 5.44), .022, n=6), DARK) for d in (-.14, .14)]
    return m, seats, stand


def trams(C, lib):
    """one tram on the right track that the camera overtakes at arm's length, one that comes the other way behind the trees"""
    M = tram_mats(); m, seats, stand = tram_body(); me = m.mesh('Tram Body', M); rng = np.random.default_rng(56); D = TRAMS
    for tag, o, d, t0, s0, v in D:      # centre of the tram is at s0 when t = t0
        ob = bpy.data.objects.new('Tram ' + tag, me); C.objects.link(ob); camera.key(ob, 'location', D3([s0 - d * v * t0, s0 + d * v * (T1 - t0)], o, .17), FR2); ob.rotation_euler = (0, 0, AD + (0 if d > 0 else pi)); q = np.array([s for s in seats if rng.random() < .74]); n = len(q); k = rng.integers(0, alive.NC, n); hp = [lib['hips'][i] for i in k]; y = FACE(q[:, 3]); p = np.array([(a[0] - (math.cos(b) * h[0] - math.sin(b) * h[1]), a[1] - (math.sin(b) * h[0] + math.cos(b) * h[1]), a[2] + .115 - h[2]) for a, b, h in zip(q, y, hp)])
        a = scatter(f'Tram Seated {tag}', lib['sit'], p, alive.pick(k, alive.NC, 11), y, 1.0, C, rnd=rng.random(n)); a.parent = ob; q = np.array([s for s in stand if rng.random() < .85]); n = len(q); a = scatter(f'Tram Standing {tag}', lib['stand'], q[:, :3], alive.pick(rng.choice([0, 1, 2, 3, 15, 15, 3, 14], n), alive.NS, 12), q[:, 3] + rng.normal(0, .3, n), rng.uniform(.95, 1.03, n), C, rnd=rng.random(n)); a.parent = ob
        for i, x in enumerate((-12.5, -6.2, 0, 6.2, 12.5)): l = light(f'Tram Light {tag}{i}', 'POINT', (x, 0, 2.45), 34, (.95, .98, 1.0), .22, C); l.parent = ob
        for s in (-1, 1): l = light(f'Tram Beam {tag}{s}', 'SPOT', (17.8, s * .72, .80), 700, (.92, .96, 1.0), .08, C, (0, -math.radians(82), 0), spot_size=1.0, spot_blend=.6); l.parent = ob
    print('tram faces', m.faces, 'seats', len(seats))


def tracks(C):
    """rails in a strip of grass, poles and wires"""
    gm = bpy.data.materials.get('Hero Grass') or mat('Track Grass', lambda nt: nt.bsdf(nt.mix(nt.noise(nt.node('ShaderNodeTexCoord').outputs['Object'], 3.0, 6, .7), (.020, .055, .010), (.055, .095, .022)), .95, normal=nt.bump(nt.noise(nt.node('ShaderNodeTexCoord').outputs['Object'], 45, 3, .8), .9, .02))); M = [gm, mat('Rail', color=(.50, .50, .52), rough=.16, metal=1.0), mat('Track Kerb', color=(.30, .29, .27), rough=.85), mat('Mast', color=(.05, .06, .06), rough=.45, metal=.5), mat('Wire', color=(.02, .02, .02), rough=.5)]; b = MB(); a0, a1 = 62.0, 470.0; F = np.eye(4); F[:2, 0], F[:2, 1], F[:2, 3] = fp.DU, fp.DV, fp.diag(0, 0); cr = [s for s in (156.0, 288.0, 292.0) if s]
    for o in TRACKS:
        for p, q in ((a0, 146), (163, 278), (300, 362), (372, a1)): b.add(box(q - p, 2.75, .05, ((p + q) / 2, o, KERB + .005)), 0, F); [b.add(box(q - p, .12, .09, ((p + q) / 2, o + s * 1.44, KERB)), 2, F) for s in (-1, 1)]
        [b.add(box(a1 - a0, .068, .05, ((a0 + a1) / 2, o + s * .7175, KERB + .038)), 1, F) for s in (-1, 1)]; b.add(cyl((a0 - 20, o, 5.62), (a1 + 20, o, 5.62), .009, n=5), 4, F); b.add(cyl((a0 - 20, o, 6.35), (a1 + 20, o, 6.35), .007, n=5), 4, F); [b.add(cyl((s, o, 5.62), (s, o, 6.35), .004, n=3), 4, F) for s in np.arange(a0, a1, 6.0)]; w = o + (1.75 if o < 0 else -1.75)
        for s in np.arange(a0 + 12, a1, 31.0):
            if any(abs(s - c) < 10 for c in (156, 290, 367)): s += 11
            if np.hypot(*(camera.T_()['pos'][(camera.T_()['t'] > 67) & (camera.T_()['t'] < 77.5), :2] - fp.diag(s, w)).T).min() < 1.3: continue
            b.add(cyl((s, w, KERB), (s, w, 7.0), .085, .06, 12), 3, F); b.add(cyl((s, w, 6.62), (s, o - (.25 if o < 0 else -.25), 6.40), .03, n=8), 3, F); b.add(cyl((s, w, 5.90), (s, o - (.25 if o < 0 else -.25), 5.70), .022, n=8), 3, F)
    b.obj('Tram Tracks', M, C)


# ---------------------------------------------------------------------------------------------------- the walk under the trees
STALL_S = [s for s in np.arange(104, 420, 7.4) if min(abs(s - 156), abs(s - 290), abs(s - 367)) > 9]


def stall_lib():
    """five market stalls: fruit, flowers, books, lamps, food; front towards -y"""
    lib = lib_coll('LIB stalls'); M = [mat('Stall Wood', lambda nt: nt.bsdf(nt.mix(nt.noise(nt.vmath('MULTIPLY', nt.node('ShaderNodeTexCoord').outputs['Object'], (2, 26, 26)), 1.2, 4), (.34, .20, .10), (.16, .09, .045)), .8)), mat('Stall Pole', color=(.06, .06, .065), rough=.4, metal=.6), emat('Stall Bulb', (1.0, .62, .25), 38.0, False)] + [mat(f'Stall Cloth {k}', color=c, rough=.9) for k, c in enumerate(((.62, .60, .55), (.50, .04, .03), (.03, .20, .30), (.62, .36, .03), (.05, .24, .09)))] + [mat(f'Goods {k}', color=c, rough=.45) for k, c in enumerate(((.75, .28, .02), (.55, .03, .025), (.12, .36, .03), (.72, .58, .04), (.30, .05, .24), (.80, .78, .72), (.05, .12, .40)))] + [emat(f'Shade {k}', c, 7.0, False) for k, c in enumerate(((1.0, .52, .16), (1.0, .18, .08), (.25, .75, 1.0), (.55, 1.0, .35)))]; r = np.random.default_rng(41)
    for k in range(5):
        m = MB(); m.add(box(3.0, .85, .06, (0, 0, .92)), 0); m.add(box(2.96, .04, .84, (0, -.40, .47)), 3 + (k + 1) % 5); [m.add(box(.06, .06, 2.3 if y > 0 else 2.55, (x, y, 1.15 if y > 0 else 1.275)), 1) for x in (-1.46, 1.46) for y in (-.42, .95)]; n = 10
        for i in range(n): x0, x1 = -1.62 + 3.24 * i / n, -1.62 + 3.24 * (i + 1) / n; c = 3 if i % 2 else 4 + k % 4; V = np.array([(x, y, z) for y, z in ((1.05, 2.30), (.2, 2.62), (-.85, 2.42), (-.87, 2.20)) for x in (x0, x1)]); m.add((V, np.array([[0, 1, 3, 2], [2, 3, 5, 4], [4, 5, 7, 6]])), c); m.add((V, np.array([[0, 2, 3, 1], [2, 4, 5, 3], [4, 6, 7, 5]])), c)
        [m.add(sphere(.045, 8, 6, (x, -.55, 2.26)), 2, smooth=True) for x in np.linspace(-1.3, 1.3, 7)]; m.add(cyl((-1.45, -.55, 2.31), (1.45, -.55, 2.31), .008, n=5), 1); m.add(box(2.9, .30, .05, (0, .35, 1.32)), 0)
        if k == 0: [m.add(box(.42, .36, .16, (x, y, 1.03)), 0) or m.many(sphere(.045, 8, 6), np.array([T(x + r.uniform(-.17, .17), y + r.uniform(-.14, .14), 1.12 + r.uniform(0, .07)) for _ in range(34)]), 8 + (i * 2 + int(y > 0)) % 5, smooth=True) for i, x in enumerate(np.linspace(-1.2, 1.2, 6)) for y in (-.20, .18)]
        elif k == 1:
            for x in np.linspace(-1.25, 1.25, 9):
                for y in (-.22, .16): m.add(lathe([(.07, 0), (.10, .20), (.105, .21)], 10), 0, T(x, y, .95)); q = [np.array([x + r.normal(0, .075), y + r.normal(0, .07), 1.28 + r.uniform(0, .20)]) for _ in range(16)]; m.many(sphere(.032, 7, 5), np.array([T(*p) for p in q]), 8 + r.integers(0, 6), smooth=True); [m.add(cyl((x, y, 1.12), tuple(p), .004, n=3, caps=False), 10) for p in q[:10]]
        elif k == 2: [m.add(box(.035 + .03 * r.random(), .20, .26 + .06 * r.random(), (x, .34, 1.48)), 8 + r.integers(0, 7)) for x in np.arange(-1.4, 1.4, .062)]; [m.add(box(.17, .24, .03, (x, y, .97 + .035 * j)), 8 + r.integers(0, 7), T(x, y, 0) @ R('z', r.normal(0, .15)) @ T(-x, -y, 0)) for x in np.arange(-1.3, 1.35, .24) for y in (-.24, .06) for j in range(r.integers(1, 5))]
        elif k == 3: [m.add(lathe([(.02, .12), (rr, .04), (rr * 1.1, -.08), (rr * .5, -.20)], 14), 15 + r.integers(0, 4), T(x, y, z), smooth=True) for x, y, z, rr in [(x, y, 1.95 + r.uniform(-.15, .12), r.uniform(.09, .16)) for x in np.linspace(-1.25, 1.25, 8) for y in (-.35, .2)]]; [m.add(lathe([(.08, 0), (.03, .10), (.10, .16), (.06, .30)], 12), 15 + r.integers(0, 4), T(x, r.uniform(-.25, .1), .95), smooth=True) for x in np.linspace(-1.3, 1.3, 11)]
        else: m.add(box(.9, .5, .22, (-.8, .05, 1.06)), 1); [m.add(cyl((-1.15 + .23 * i, -.10 + .2 * (i % 2), 1.18), (-1.15 + .23 * i, -.10 + .2 * (i % 2), 1.21), .085, n=14), 11 if i % 2 else 8) for i in range(4)]; [m.add(lathe([(.035, 0), (.045, .13)], 10), 13, T(.1 + .13 * (i % 9), -.2 + .16 * (i // 9), .95)) for i in range(22)]; m.add(lathe([(.24, 0), (.26, .32), (.20, .36)], 18), 1, T(1.15, .1, .95), smooth=True)
        lib_obj(lib, f'm{k}', m, M)
    return lib


def chains(name, C, place, stations, o0, o1, top, sag, window, seed, watt, stars=False, lamps=3):
    """light chains across a street or a walk; place(s, o) -> x, y. Paper lamps hang on every second one, or stars of light; the camera races underneath, nothing hangs in its way"""
    b = MB(); cam = camera.T_(); tf = np.arange(*window, 1 / 120); fly = np.stack([np.interp(tf, cam['t'], cam['pos'][:, i]) for i in range(3)], 1); M = [mat('Chain Cable', color=(.02, .02, .02), rough=.6), emat('Walk Bulb', (1.0, .58, .20), 34.0, False)] + [emat(f'Walk Lamp {i}', c, e, False) for i, (c, e) in enumerate((((1.0, .42, .10), 7.5), ((1.0, .13, .06), 8.0), ((1.0, .72, .30), 6.5), ((.18, .62, 1.0), 6.0)))] + [emat('Star Lamp White', (.62, .82, 1.0), 13.0, False), emat('Star Lamp Gold', (1.0, .46, .10), 15.0, False)]
    r = np.random.default_rng(seed); n = 0; ball = sphere(.040, 7, 5); at_ = []; mid, half = (o0 + o1) / 2, (o1 - o0) / 2; m = int((o1 - o0) / .30) + 1; o = np.linspace(o0, o1, m); q = (o - mid) / half
    for i, s in enumerate(stations):
        z = top + .25 * (i % 3) - sag * (1.0 if i % 2 else .84) * (1 - q ** 2); c = np.c_[place(s + 1.7 * (1 if i % 2 else -1) * q, o), z]; gap = np.sqrt(((c[::3, None] - fly[None]) ** 2).sum(2)).min()
        if gap < 1.6: continue
        b.add(tube(c, .008, 4, caps=False), 0); b.many(ball, np.array([T(*(p - (0, 0, .07))) for p in c[1:-1]]), 1, smooth=True); n += 1; k = m // 2
        if stars and i % 2 == 0 and np.sqrt(((c[k] - (0, 0, 1.0) - fly) ** 2).sum(1)).min() > 2.3:
            u = c[k + 3] - c[k - 3]; u[2] = 0; u /= np.linalg.norm(u); w = np.array([0, 0, 1.0]); p0 = c[k] - w * 1.10
            for R1, R2, mt in ((.95, .40, 6), (.55, .23, 7)): a = pi / 2 + np.arange(11) * pi / 5; rr = np.where(np.arange(11) % 2 == 0, R1, R2); P_ = p0 + np.outer(rr * np.cos(a), u) + np.outer(rr * np.sin(a), w); [b.add(cyl(tuple(x), tuple(y), .016, n=5, caps=False), mt) for x, y in zip(P_[:-1], P_[1:])]; b.many(sphere(.017, 6, 4), np.array([T(*(x + (y - x) * f)) for x, y in zip(P_[:-1], P_[1:]) for f in np.arange(.1, 1, .2)]), 1, smooth=True); [b.add(cyl(tuple(p0), tuple(x), .006, n=4, caps=False), 0) for x in P_[:-1]]
            b.add(cyl(tuple(c[k]), tuple(p0 + w * .95), .005, n=3, caps=False), 0)
        elif i % 2 == 0:
            for j in r.choice(np.arange(6, m - 6), lamps, replace=False): rr = r.uniform(.15, .27); p = c[j] - (0, 0, rr + .16); b.add(cyl(tuple(c[j]), tuple(p + (0, 0, rr)), .004, n=3, caps=False), 0); b.add(lathe([(rr * .30, rr * .95), (rr * .78, rr * .62), (rr, 0), (rr * .78, -rr * .62), (rr * .30, -rr * .95)][::-1], 14), 2 + r.integers(0, 4), T(*p), smooth=True)
        if i % 4 == 0: at_.append(c[k] - (0, 0, .5))
    b.obj(name, M, C); [light(f'{name} {i}', 'POINT', p, watt, kelvin(2450), .7, C) for i, p in enumerate(at_)]; print(name, n, 'chains', len(at_), 'lights')


def lights_over_the_walk(C):
    chains('Walk Light Chains', C, lambda s, o: fp.diag(0, 0) + np.outer(s, fp.DU) + np.outer(o, fp.DV), [s for s in np.arange(100, 440, 3.1) if min(abs(s - 156), abs(s - 290), abs(s - 367)) > 5.5], -8.0, 4.6, 6.15, 1.25, (67.6, 78), 9, 190)
    g = np.array([math.cos(fp.SF_ANGLE), math.sin(fp.SF_ANGLE)]); nn = np.array([-g[1], g[0]]); chains('Marina Light Chains', C, lambda x, y: fp.SF + np.outer(x, g) + np.outer(y, nn), [x for x in np.arange(104, 345, 7.0) if min(abs(x - 205), abs(x - 325)) > 9], 66.0, 85.0, 9.6, 1.5, (59.6, 66.8), 19, 420, stars=True)


CONE = (58.0, 607.2); CONE_H, CONE_R = 15.0, 3.6


def square(C, lib):
    """the square between Carrer de la Marina and the market: a tall cone of light chains in the bend of the flight, people around it, chains over the walk up to the first stall"""
    r = np.random.default_rng(515); chains('Square Light Chains', C, lambda s, o: fp.diag(0, 0) + np.outer(s, fp.DU) + np.outer(o, fp.DV), np.arange(27.0, 98, 3.4), -8.0, 4.6, 8.7, 1.25, (65.0, 70.0), 23, 210)
    b = MB(); [b.add(cyl((*p, KERB), (*p, 8.95), .07, .05, 10), 0) for s in np.arange(27.0, 98, 10.2) for p in (fp.diag(s, -8.15), fp.diag(s, 4.75)) if np.hypot(*(np.asarray(p) - CONE)) > 5.2]
    x, y = CONE; o = np.array([x, y, KERB]); n = 32; bulb = sphere(.034, 6, 4); ball = sphere(.15, 14, 9); M = [mat('Chain Cable', color=(.02, .02, .02), rough=.6), emat('Walk Bulb', (1.0, .58, .20), 34.0, False), emat('Star Lamp White', (.62, .82, 1.0), 13.0, False), emat('Star Lamp Gold', (1.0, .46, .10), 15.0, False)] + [emat(f'Cone Ball {i}', c, e, False) for i, (c, e) in enumerate((((1.0, .10, .04), 6.0), ((1.0, .60, .16), 6.0), ((.10, .34, 1.0), 7.0), ((.16, 1.0, .36), 4.0)))] + [mat('Cone Base', lambda nt: nt.bsdf(nt.mix(nt.noise(nt.node('ShaderNodeTexCoord').outputs['Object'], 9, 4), (.12, .012, .012), (.20, .02, .018)), .5))]
    b.add(cyl(o, o + (0, 0, CONE_H), .11, .05, 14), 0); b.add(lathe([(0, .52), (CONE_R + .05, .52), (CONE_R + .30, .40), (CONE_R + .34, 0)], 48), 8, T(*o), smooth=True); b.add(tube(np.c_[np.cos(np.linspace(0, 2 * pi, 49)[:-1]) * (CONE_R + .33), np.sin(np.linspace(0, 2 * pi, 49)[:-1]) * (CONE_R + .33), np.full(48, .30)] + o, .022, 6, close=True), 1); a = np.arange(n) * 2 * pi / n; q = np.linspace(0, 1, 74)
    for k in a: R_ = CONE_R * (1 - q) + .16; R_ = R_ - .38 * np.sin(pi * q) * (1 - q); c = np.c_[np.cos(k) * R_, np.sin(k) * R_, .58 + (CONE_H - .8) * q] + o; b.add(tube(c[::4], .007, 4, caps=False), 0); b.many(bulb, np.array([T(*p) for p in c]), 1, smooth=True)
    for h in np.arange(1.7, CONE_H - 1.5, 1.55): q_ = (h - .58) / (CONE_H - .8); R_ = CONE_R * (1 - q_) + .16 - .38 * math.sin(pi * q_) * (1 - q_) + .05; m = max(6, int(2 * pi * R_ / .62)); a = np.arange(m) * 2 * pi / m + r.uniform(0, 1); [b.add(ball, 4 + int(i + h) % 4, T(x + R_ * math.cos(k), y + R_ * math.sin(k), KERB + h + .10 * math.sin(4 * k)), smooth=True) for i, k in enumerate(a)]
    u = np.array([.525, .851, 0]); w = np.array([0, 0, 1.0]); p0 = o + w * (CONE_H + .95)      # the star looks at the camera that comes down the street
    for R1, R2, mt in ((1.15, .48, 2), (.68, .28, 3)): a = pi / 2 + np.arange(11) * pi / 5; rr = np.where(np.arange(11) % 2 == 0, R1, R2); P_ = p0 + np.outer(rr * np.cos(a), u) + np.outer(rr * np.sin(a), w); [b.add(cyl(tuple(p), tuple(z), .024, n=6, caps=False), mt) for p, z in zip(P_[:-1], P_[1:])]
    b.obj('Light Cone', M, C); [light(f'Light Cone {i}', 'POINT', (x + dx, y + dy, KERB + z), e, kelvin(2350), .8, C) for i, (dx, dy, z, e) in enumerate(((-1.6, -2.2, 1.6, 420), (1.4, -2.4, 3.2, 420), (0, 1.2, 5.5, 520), (0, -.4, 9.5, 380), (0, 0, 13.2, 180)))]
    S, seen = [], [np.array(CONE)]; tries = 0
    while len(S) < 26 and tries < 900:      # families and friends who look, talk and take pictures
        tries += 1; a = r.uniform(0, 2 * pi); R_ = r.uniform(CONE_R + 1.3, CONE_R + 5.2); p = np.array(CONE) + R_ * np.array([math.cos(a), math.sin(a)])
        if min(np.hypot(*(p - z)) for z in seen[1:]) < .74 if len(seen) > 1 else False: continue
        S.append((*p, KERB, int(r.choice([5, 11, 10, 13, 1, 7, 12, 14, 6, 9, 8, 3])), FACE(a + pi + r.normal(0, .3)))); seen.append(p)
    S = np.array(S); scatter('Square People', lib['stand'], S[:, :3], alive.pick(S[:, 3].astype(int), alive.NS, 77), S[:, 4], r.uniform(.95, 1.05, len(S)), C, rnd=r.random(len(S))); W = []
    for _ in range(26): s = r.uniform(14, 96); d = r.choice([-1, 1]); o_ = r.uniform(-6.6, 3.2); W.append((*D3(s, o_, KERB)[0], AD + (0 if d > 0 else pi), float(np.clip(r.normal(1.2, .2), .8, 1.7)), float(np.interp(s, (8, 97), (66.9, 69.3)))))
    W = np.array(W); n = len(W); k = r.integers(0, len(P.WALKERS), n); tab = movers.table('Square Walker Table', movers.straight(W[:, :3], W[:, 3], W[:, 4], 121.0, W[:, 5]), C); movers.mover('Square Walkers', lib['walk'], tab, 121.0, np.arange(n), C, idx=k, stride=np.asarray(lib['stride'])[k], ph0=r.random(n), phases=P.NP, rot0=(0, 0, pi / 2), scale=r.uniform(.95, 1.05, n), rnd=r.random(n)); print('square: standing', len(S), 'walking', n)


def crowd(C, lib):
    """who is out on the Diagonal and on Carrer de la Marina: strolling, running, buying, sitting; nobody in the way of the camera"""
    rng = np.random.default_rng(1212); cam = camera.T_(); r3 = lambda t0, t1: cam['pos'][(cam['t'] > t0) & (cam['t'] < t1)]; fly = r3(67.6, 77.4); low = fly[fly[:, 2] < 2.75]; tim = cam['t'][(cam['t'] > 67.6) & (cam['t'] < 77.4)][fly[:, 2] < 2.75]; sc = scatter('Market Stalls', stall_lib(), np.concatenate([D3(s, 3.05, KERB) for s in STALL_S]), np.arange(len(STALL_S)) % 5, AD + pi * 0, 1.0, C); [light(f'Stall Light {i}', 'POINT', D3(s, 2.35, 2.15)[0], 34, kelvin(2600), .25, C) for i, s in enumerate(STALL_S)]
    ST_, W = [], []
    for i, s in enumerate(STALL_S):      # sellers behind the table, customers in front of it
        ST_.append((*D3(s + rng.uniform(-.6, .6), 3.05 + .78, KERB)[0], rng.choice([1, 7, 12, 0]), FACE(AD - pi / 2)))
        for dx in rng.choice([-1.1, -.35, .4, 1.15], rng.integers(1, 4), replace=False): ST_.append((*D3(s + dx, 3.05 - .92 - rng.uniform(0, .25), KERB)[0], rng.choice([2, 0, 1, 10, 3, 4, 12, 18]), FACE(AD + pi / 2 + rng.normal(0, .35))))
    for s in np.arange(110, 430, 11.5):      # groups that stand and talk, dance, take pictures
        if min(abs(s - 156), abs(s - 290), abs(s - 367)) < 8: continue
        o = rng.choice([-5.9, -5.2, .2]); n = rng.integers(2, 5); a0 = rng.uniform(0, 2 * pi); kind = rng.random()
        for j in range(n): a = a0 + 2 * pi * j / n; q = D3(s + .62 * math.cos(a), o + .62 * math.sin(a), KERB)[0]; ST_.append((*q, rng.choice([19, 20, 21, 17]) if kind < .22 else rng.choice([1, 2, 7, 12, 18, 8]), FACE(AD + a + pi + rng.normal(0, .15))))
    S = np.array(ST_); ok = np.array([np.hypot(*(low[:, :2] - p[:2]).T).min() > .95 if len(low) else True for p in S]); S = S[ok]; n = len(S); scatter('Diagonal Standing', lib['stand'], S[:, :3], alive.pick(S[:, 3].astype(int), alive.NS, 21), S[:, 4], rng.uniform(.95, 1.05, n), C, rnd=rng.random(n)); still = S[:, :2]
    ts = np.linspace(-7, 5, 25); T0 = lambda s: float(np.interp(s, fp.to_diag(fly[:, :2])[0], cam['t'][(cam['t'] > 67.6) & (cam['t'] < 77.4)])); tracks_ = []; tries = 0
    while len(W) < 150 and tries < 9000:      # walkers and runners under the trees; time is measured from the moment the camera is there
        tries += 1; s = rng.uniform(92, 445); run = rng.random() < .12; o = rng.uniform(-6.4, 1.4); d = rng.choice([-1, 1]); sp = rng.uniform(2.6, 3.4) if run else float(np.clip(rng.normal(1.22, .2), .75, 1.7)); t = T0(s); q = np.c_[s + d * sp * ts, np.full(25, o)]; near = np.abs(ts) < 5
        if any(np.abs(q[near, 0] - c).min() < 4 for c in (156, 290, 367)): continue
        p = D3(q[:, 0], q[:, 1])[:, :2]
        if len(still) and np.hypot(*(p[near][:, None] - still[None]).transpose(2, 0, 1)).min() < .62: continue
        if len(low) and any(np.hypot(*(low[k, :2] - (D3(s + d * sp * (tim[k] - t), o)[0, :2]))) < .95 for k in range(0, len(low), 2)): continue
        if any(abs(t - t_) < 9 and np.hypot(*(p - (q_ + dv * (t - t_))).T).min() < .62 for q_, dv, t_ in tracks_): continue
        for j in range(1 if run or rng.random() < .5 else 2):
            o_ = o + .64 * j; p_ = D3(s, o_, KERB)[0]
            if j and (np.hypot(*(still - p_[:2]).T).min() < .8 or o_ > 1.7): break
            W.append((*p_, AD + (0 if d > 0 else pi), sp, t))
        tracks_.append((p, fp.DU * d * sp, t))
    n1 = len(W); fly2 = r3(60, 66.4); s_, y_ = [], []      # pavements of Carrer de la Marina: metres along the plan of the basilica, x towards the sea
    g = np.array([math.cos(fp.SF_ANGLE), math.sin(fp.SF_ANGLE)]); nn = np.array([-g[1], g[0]]); xs = (fly2[:, :2] - fp.SF) @ g; tt = cam['t'][(cam['t'] > 60) & (cam['t'] < 66.4)]; am = math.atan2(g[1], g[0])
    for _ in range(170):
        x = rng.uniform(96, 330); y = rng.choice([rng.uniform(66.6, 68.4), rng.uniform(82.6, 84.0)]); d = rng.choice([-1, 1]); t = float(np.interp(x, xs, tt))
        if min(abs(x - c) for c in (205, 260 if y > 75 else 205, 325)) < 13 or any(abs(x - a) < 1.1 and abs(y - b) < .62 for a, b in zip(s_, y_)): continue
        s_.append(x); y_.append(y); W.append((*(fp.SF + g * x + nn * y), KERB, am + (0 if d > 0 else pi), float(np.clip(rng.normal(1.2, .2), .8, 1.7)), t))
    W = np.array(W); n = len(W); k = rng.integers(0, len(P.WALKERS), n); tab = movers.table('Chase Walker Table', movers.straight(W[:, :3], W[:, 3], W[:, 4], 121.0, W[:, 5]), C); movers.mover('Chase Walkers', lib['walk'], tab, 121.0, np.arange(n), C, idx=k, stride=np.asarray(lib['stride'])[k], ph0=rng.random(n), phases=P.NP, rot0=(0, 0, pi / 2), scale=rng.uniform(.95, 1.05, n), rnd=rng.random(n)); print('Diagonal: standing', len(S), 'walking', n1, 'Marina walking', n - n1)


# ---------------------------------------------------------------------------------------------------- crane of the basilica
def crane(C):
    """tower crane on the Glory side, its jib turns slowly in the wind"""
    ax = np.array([math.cos(fp.SF_ANGLE), math.sin(fp.SF_ANGLE)]); p0 = fp.SF + ax * 47 + np.array([-ax[1], ax[0]]) * -24; H, w = 146.0, 1.05; M = [mat('Crane Yellow', color=(.70, .40, .015), rough=.45), mat('Crane Dark', color=(.05, .05, .055), rough=.5), emat('Crane White', (.92, .96, 1.0), 30.0, False), emat('Crane Red', (1.0, .03, .02), 260.0, False), mat('Crane Concrete', color=(.33, .32, .30), rough=.9), emat('Crane Cabin', (1.0, .80, .55), 5.0, False)]; m = MB(); r = .085; st = 2.5; zs = np.arange(0, H + .1, st)
    for x in (-w, w): [m.add(box(.17, .17, H, (x, y, H / 2)), 0) for y in (-w, w)]
    for i, z in enumerate(zs[:-1]):
        for a, b in (((-w, -w), (w, -w)), ((w, -w), (w, w)), ((w, w), (-w, w)), ((-w, w), (-w, -w))): m.add(cyl((*a, z), (*b, z), .035, n=5, caps=False), 0); m.add(cyl((*(a if i % 2 else b), z), (*(b if i % 2 else a), z + st), .03, n=5, caps=False), 0)
        if i % 4 == 2: m.add(box(.10, .10, st * 2.2, (-w - .02, -w - .02, z)), 2)
    m.add(box(5, 5, 1.2, (0, 0, .6)), 4); o = m.obj('Crane Mast', M, C); o.location = (*p0, 0); j = MB(); L, B = 46.0, 15.0; hh = 1.5
    for i, x in enumerate(np.arange(1.2, L, 1.9)):
        q = min(x + 1.9, L); [j.add(cyl((x, y, 0), (q, y, 0), .055, n=6, caps=False), 0) for y in (-.7, .7)]; j.add(cyl((x, 0, hh), (q, 0, hh), .065, n=6, caps=False), 0); [j.add(cyl((x, y, 0), ((x + q) / 2, 0, hh), .028, n=5, caps=False), 0) or j.add(cyl(((x + q) / 2, 0, hh), (q, y, 0), .028, n=5, caps=False), 0) for y in (-.7, .7)]; j.add(cyl((x, -.7, 0), (x, .7, 0), .028, n=5, caps=False), 0); j.add(box(1.2, .06, .06, (x + .9, 0, -.10)), 2) if i % 3 == 1 else None
    for x in np.arange(-B, -1.0, 1.9): [j.add(cyl((x, y, 0), (x + 1.9, y, 0), .06, n=6, caps=False), 0) for y in (-.7, .7)]; j.add(cyl((x, -.7, 0), (x + 1.9, .7, 0), .03, n=5, caps=False), 0)
    [j.add(box(1.0, 1.5, 2.6, (-B + 1.0 + 1.08 * i, 0, -1.3)), 4) for i in range(3)]; j.add(box(1.8, 1.8, 1.1, (0, 0, -.55)), 1); [j.add(cyl((x, y, 0), (0, 0, 8.0), .07, n=6), 0) for x in (-.8, .8) for y in (-.7, .7)]; [j.add(cyl((0, 0, 7.9), (x, 0, hh if x > 0 else .1), .028, n=5), 1) for x in (17.0, 34.0, -B + 1.5)]; j.add(box(1.5, 1.2, 1.9, (1.0, -1.35, -.95)), 0); j.add(box(1.3, .02, .9, (1.05, -1.965, -.75)), 5); j.add(box(.02, 1.0, .9, (1.765, -1.35, -.75)), 5); [j.add(sphere(.17, 10, 8, p), 3, smooth=True) for p in ((0, 0, 8.2), (L, 0, hh + .3), (-B, 0, .4))]; x = 27.0; j.add(box(1.3, 1.3, .25, (x, 0, -.25)), 1); [j.add(cyl((x + a, b, -.3), (x + a * .4, b * .4, -33.0), .014, n=4, caps=False), 1) for a in (-.4, .4) for b in (-.4, .4)]; j.add(box(.5, .3, .8, (x, 0, -33.4)), 0); j.add(cyl((x, 0, -33.8), (x, 0, -35.6), .02, n=5), 1); j.add(box(6.5, .32, .40, (x, 0, -35.9)), 1); [j.add(sphere(.09, 8, 6, (x + q, 0, -35.6)), 3) for q in (-3.1, 3.1)]
    o = j.obj('Crane Jib', M, C); o.location = (*p0, H + 1.4); t = np.arange(0, camera.FRAMES, 24) / camera.FPS; a = fp.SF_ANGLE + math.radians(-38) + .20 * np.sin((t - 60) / 9.0); camera.key(o, 'rotation_euler', np.c_[0 * t, 0 * t, a], (t * camera.FPS + 1).astype(np.float32)); o.rotation_mode = 'XYZ'; [light(f'Crane Light {i}', 'POINT', (*p0, z), 900, (.92, .96, 1.0), .5, C) for i, z in enumerate((60.0, 118.0))]; return p0


# ---------------------------------------------------------------------------------------------------- fireworks
PALETTE = [(1.0, .42, .06), (.08, .30, 1.0), (1.0, .04, .025), (.70, .85, 1.0), (.06, 1.0, .18), (1.0, .08, .42), (.40, .10, 1.0)]


def bursts():
    """(time, position, colour, size): always just behind the tower as the camera sees it, later around it seen from above"""
    cam = camera.T_(); out = []; r = np.random.default_rng(2026); G = np.array(fp.GLORIES)
    for i, t in enumerate(np.arange(77.6, 83.6, .44)): k = int((t + .4) * 24); c = cam['pos'][k]; d = r.uniform(230, 420); q = G - c[:2]; a = math.atan2(q[1], q[0]) + r.uniform(.10, .52) * (1 if i % 2 else -1) if t < 81 else cam['yaw'][k] + r.uniform(-.5, .5); p = np.array([*(c[:2] + d * np.array([math.cos(a), math.sin(a)])), 0]); p[2] = np.clip(c[2] + d * math.tan(r.uniform(.16, .40)), 80, 230); out.append((t, p, i % 7, r.uniform(.85, 1.25)))
    for i, t in enumerate(np.arange(100.4, 105.0, .26)): a = r.uniform(0, 2 * pi); q = r.uniform(40, 300); out.append((t, np.array([G[0] + 60 + q * math.cos(a), G[1] + 120 + q * math.sin(a), r.uniform(130, 260)]), (i * 3) % 7, r.uniform(1.0, 1.5)))
    fly = cam['pos'][(cam['t'] > 76) & (cam['t'] < 106)]; return [b for b in out if np.sqrt(((fly - b[1]) ** 2).sum(1)).min() > 38 * b[3]]


def fireworks(C):
    B = bursts(); r = np.random.default_rng(5); org, V, t0, life, col, size = [], [], [], [], [], []
    for i, (t, p, c, k) in enumerate(B):
        n = int(430 * k); d = r.normal(0, 1, (n, 3)); d /= np.linalg.norm(d, axis=1)[:, None]; kind = i % 3; sp = (62 + r.normal(0, 3.5, n) if kind == 0 else r.uniform(18, 64, n) if kind == 1 else np.where(r.random(n) < .5, 58, 30) + r.normal(0, 1.5, n)) * k; org.append(np.tile(p, (n, 1))); V.append(d * sp[:, None]); t0.append(np.full(n, t)); life.append(r.uniform(1.25, 2.3, n) * (1.35 if kind == 1 else 1)); cc = np.array(PALETTE[c]); c2 = np.array(PALETTE[(c + 3) % 7]); col.append(np.where(((r.random(n) < .5) & (kind == 2))[:, None], c2, cc)); size.append(r.uniform(.10, .19, n))
        m = 26; org.append(np.tile([p[0], p[1], 0], (m, 1)) + r.normal(0, .15, (m, 3))); up = np.array([0, 0, p[2] * 1.45]); V.append(np.tile(up, (m, 1)) + r.normal(0, .8, (m, 3))); t0.append(np.full(m, t - 1.25) + np.linspace(0, .22, m)); life.append(np.full(m, 1.25)); col.append(np.tile((1.0, .62, .24), (m, 1))); size.append(np.linspace(.20, .05, m))
        l = light(f'Firework {i}', 'POINT', p, 0, tuple(PALETTE[c]), 7.0, C); T_ = np.arange(camera.FRAMES) / camera.FPS - t; e = np.where(T_ > 0, np.exp(-np.maximum(T_, 0) / .42) * np.minimum(T_ / .06, 1), 0) * 3.4e5 * k; f = np.where(np.abs(T_) < 2.6)[0]; camera.key(l.data, 'energy', e[f][:, None], (f + 1).astype(np.float32), single=True)
    org, V, t0, life, col, size = (np.concatenate(q) for q in (org, V, t0, life, col, size)); m = mat('Firework Spark', lambda nt: nt.emission(nt.mix(nt.math('MINIMUM', nt.mul(nt.attr('age'), 9.0), 1.0), (1.0, .95, .85), nt.attr('col', 'Vector')), nt.mul(62.0, nt.math('EXPONENT', nt.mul(nt.attr('age'), -2.6))))); m['nofog'] = 1; m.cycles.emission_sampling = 'NONE'; o = shots('Fireworks', C, org, V, t0, life, col, size, m); print('fireworks', len(B), 'bursts', len(org), 'stars'); return [(t, float(np.linalg.norm(p - camera.T_()['pos'][min(int(t * 24), camera.FRAMES - 1)]))) for t, p, *_ in B]


def shots(name, C, org, V, t0, life, col, size, m, drag=1.75, g=5.5, stretch=6.0):
    """particles that live once"""
    n = len(V); o8 = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1.0]]); f8 = np.array([[0, 2, 4], [2, 1, 4], [1, 3, 4], [3, 0, 4], [2, 0, 5], [1, 2, 5], [3, 1, 5], [0, 3, 5]]); d = V / np.linalg.norm(V, axis=1)[:, None]; D = np.repeat(d, 6, 0); O = np.tile(o8, (n, 1)); off = np.repeat(size, 6)[:, None] * (O + D * ((O * D).sum(1) * (stretch - 1))[:, None]); F = (f8[None] + (np.arange(n) * 6)[:, None, None]).reshape(-1, 3); me = bpy.data.meshes.new(name); me.from_pydata(off.tolist(), [], F.tolist()); me.materials.append(m); rep = lambda a: np.repeat(np.asarray(a, np.float32), 6, axis=0).ravel(); c0 = org.mean(0)
    for k, a in dict(t0=t0, life=life).items(): me.attributes.new(k, 'FLOAT', 'POINT').data.foreach_set('value', rep(a))
    for k, a in dict(v0=V, org=org - c0, col=col).items(): me.attributes.new(k, 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', rep(a))
    o = bpy.data.objects.new(name, me); C.objects.link(o); o.location = c0; grp = bpy.data.node_groups.new(name, 'GeometryNodeTree'); [grp.interface.new_socket('Geometry', in_out=io, socket_type='NodeSocketGeometry') for io in ('INPUT', 'OUTPUT')]; nt = NT(grp); gi, go = nt.node('NodeGroupInput'), nt.node('NodeGroupOutput'); A = lambda k, ty='FLOAT': gn_named(nt, k, ty); t = nt.node('GeometryNodeInputSceneTime').outputs['Seconds']; age = nt.math('MAXIMUM', nt.sub(nt.sub(t, 1 / 24), A('t0')), 0.0); q = nt.math('MINIMUM', nt.div(age, A('life')), 1.0); age = nt.mul(q, A('life'))
    e = nt.div(nt.sub(1.0, nt.math('EXPONENT', nt.mul(age, -drag))), drag); p = nt.vmath('ADD', A('org', 'FLOAT_VECTOR'), nt.vmath('SCALE', A('v0', 'FLOAT_VECTOR'), scale=e)); s = nt.sep(p); grow = nt.mul(nt.math('MINIMUM', nt.mul(q, 25.0), 1.0), nt.math('MINIMUM', nt.mul(nt.sub(1.0, q), 3.0), 1.0)); pos = nt.vmath('ADD', nt.xyz(s[0], s[1], nt.sub(s[2], nt.mul(nt.mul(age, age), g / 2))), nt.vmath('SCALE', nt.node('GeometryNodeInputPosition').outputs[0], scale=grow)); sp = nt.node('GeometryNodeSetPosition'); nt.L.new(gi.outputs[0], sp.inputs['Geometry']); nt.L.new(pos, sp.inputs['Position']); st = nt.node('GeometryNodeStoreNamedAttribute', data_type='FLOAT', domain='POINT'); nt.L.new(sp.outputs[0], st.inputs['Geometry']); st.inputs['Name'].default_value = 'age'; nt.L.new(q, st.inputs['Value']); nt.L.new(st.outputs[0], go.inputs[0]); md = o.modifiers.new('fly', 'NODES'); md.node_group = grp; o.visible_shadow = False; o.visible_diffuse = False; o['nokeep'] = 1; return o


def build(C, lib):
    trams(C, lib); tracks(C); lights_over_the_walk(C); crowd(C, lib); crane(C); square(C, lib); f = fireworks(C); np.save(f'{CACHE}/fireworks.npy', np.array(f)); print('details', len(C.all_objects), 'objects'); return C


if __name__ == '__main__':
    import city, crowd as CR, mats as MT, look, time; t = time.time(); reset(); s = bpy.context.scene; L, stride, Sd, names, Si, chars, ms = P.library(); hips = [np.array(x['hip']) for x in sorted(Si.objects, key=lambda x: x.name)][:alive.NC]; build(coll('DETAILS'), dict(walk=L, stride=stride, stand=Sd, sit=Si, hips=hips)); city.sky(s); m = MB(); m.add(box(900, 900, .02, (*fp.diag(250, 0), .12)), 0); m.obj('Test Ground', [mat('Test Ground', color=(.06, .06, .065), rough=.6)], coll('TEST')); MT.add_fog(); camera.bake(s, coll('CAM')); s.frame_end = camera.FRAMES; look.cycles(s, 32, (1280, 720), mblur=True); look.compositor(s); camera.key(s, 'view_settings.exposure', camera.T_()['exposure'][:, None], np.arange(1, camera.FRAMES + 1, dtype=np.float32), single=True); save(f'{CACHE}/details.blend'); print(round(time.time() - t, 1), 's')
