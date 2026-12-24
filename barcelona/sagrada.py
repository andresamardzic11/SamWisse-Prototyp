"""Sagrada Familia as of 2026 (Jesus tower with its illuminated cross completed). Local frame: x = towards the Glory facade (SE),
y = towards the Nativity facade (NE), z = up. Tower positions come from the mapped footprints."""
import math, sys
import numpy as np
import bpy, shapely
from kit import *
import flightplan as fp

rng = np.random.default_rng(1882)
pi = math.pi
ST_OLD, ST_NEW, GLOW, GL_COOL, GL_WARM, MOSAIC, WHITE, TREE, GOLD, DARK, STAR, ROOF, FRUIT, CROSS, WINL, MARY, LANTERN, EDGE = range(18)


def materials():
    def stone(c1, c2, sc):
        def f(nt):
            geo = nt.node('ShaderNodeNewGeometry'); p = geo.outputs['Position']; n = nt.noise(p, .22, 5, .62); m = nt.noise(p, 2.1, 4, .65); c = nt.mix(n, c1, c2); c = nt.mix(.55, c, nt.mix(m, (.42, .38, .34), (1.25, 1.2, 1.12)), 'MULTIPLY', False)
            z = nt.sep(p)[2]; br = nt.node('ShaderNodeTexBrick'); nt.put(br.inputs['Vector'], nt.xyz(nt.add(nt.sep(p)[0], nt.sep(p)[1]), z, 0)); nt.put(br.inputs['Scale'], 1.0); nt.put(br.inputs['Brick Width'], 1.1); nt.put(br.inputs['Row Height'], .48); nt.put(br.inputs['Mortar Size'], .018)
            return nt.bsdf(c, .92, spec=.2, normal=nt.bump(nt.add(nt.mul(m, .7), nt.mul(br.outputs['Fac'], -.25)), .5, .06 * sc))
        return f

    def glass(cols, st):
        def f(nt):
            p = nt.node('ShaderNodeNewGeometry').outputs['Position']; v = nt.voronoi(p, 1.9, out='Color'); r = nt.ramp(nt.sep(v)[0], [(i / (len(cols) - 1), c) for i, c in enumerate(cols)]); e = nt.voronoi(p, 1.9, 'DISTANCE_TO_EDGE'); lead = nt.maprange(e, .015, .04)
            return nt.bsdf((.01, .01, .012), .15, emit=nt.mix(lead, (0, 0, 0), r), estr=nt.mul(st, nt.add(nt.mul(nt.sep(v)[1], 1.1), .35)))
        return f

    def mosaic(nt):
        p = nt.node('ShaderNodeNewGeometry').outputs['Position']; v = nt.sep(nt.voronoi(p, 7.0, out='Color')); c = nt.ramp(v[0], [(0, (.62, .40, .07)), (.32, (.75, .72, .66)), (.55, (.55, .05, .03)), (.72, (.60, .42, .10)), (.88, (.08, .25, .12))], 'CONSTANT'); return nt.bsdf(c, nt.maprange(v[1], 0, 1, .12, .45), coat=.6, spec=.6)

    def ceramic(nt):      # broken white tiles, lit from below by their own projectors
        geo = nt.node('ShaderNodeNewGeometry'); p = geo.outputs['Position']; tone = nt.sep(nt.voronoi(p, 3.2, out='Color'))[0]; seam = nt.maprange(nt.voronoi(p, 3.2, 'DISTANCE_TO_EDGE'), .012, .04); up = nt.maprange(nt.sep(geo.outputs['Normal'])[2], .95, -.95, .04, .46)
        return nt.bsdf(nt.mix(seam, (.26, .23, .19), nt.mix(tone, (.74, .72, .67), (.88, .87, .84))), nt.maprange(tone, 0, 1, .12, .34), emit=(1.0, .90, .76), estr=nt.mul(nt.mul(up, nt.maprange(tone, 0, 1, .72, 1.0)), nt.mixf(seam, .35, 1.0)), coat=.6, normal=nt.bump(seam, .5, .02))

    def lantern(nt):      # glass with the light behind it, every pane a little different
        r = nt.node('ShaderNodeNewGeometry').outputs['Random Per Island']; return nt.bsdf((.03, .03, .03), .08, emit=nt.mix(r, (1.0, .60, .24), (1.0, .88, .66)), estr=nt.maprange(r, 0, 1, 1.5, 3.4), coat=1.0)

    cool = [(.02, .10, .85), (.0, .42, .75), (.02, .60, .32), (.22, .75, .15), (.75, .85, .30)]; warm = [(.85, .03, .015), (.95, .16, .01), (1.0, .42, .03), (1.0, .70, .16), (.75, .02, .10)]
    return [mat('SF Stone Old', stone((.30, .21, .13), (.47, .35, .23), 1.4)), mat('SF Stone New', stone((.50, .42, .32), (.66, .58, .46), .8)), emat('SF Tower Glow', (1.0, .60, .24), 1.5, False),
            mat('SF Glass Cool', glass(cool, 2.0)), mat('SF Glass Warm', glass(warm, 2.0)), mat('SF Mosaic', mosaic), mat('SF White Ceramic', color=(.80, .79, .75), rough=.25, coat=.6), mat('SF Tree', color=(.03, .16, .05), rough=.6),
            mat('SF Gold', color=(.80, .52, .16), rough=.3, metal=1.0), mat('SF Dark', color=(.03, .028, .026), rough=.9), emat('SF Star', (.93, .97, 1.0), 5.0), mat('SF Roof', stone((.42, .36, .29), (.56, .49, .40), .5)),
            mat('SF Fruit', lambda nt: nt.bsdf(nt.ramp(nt.node('ShaderNodeNewGeometry').outputs['Random Per Island'], [(0, (.70, .05, .02)), (.2, (.75, .33, .03)), (.4, (.70, .58, .06)), (.6, (.12, .34, .05)), (.8, (.32, .04, .22))], 'CONSTANT'), .2, coat=.7)),
            mat('SF Cross', ceramic), emat('SF Slit Light', (1.0, .72, .40), 1.15, False), emat('SF Mary Star', (.93, .97, 1.0), 9.0, False), mat('SF Lantern', lantern), emat('SF Edge Light', (.80, .91, 1.0), 4.5)]


def star_poly(n, r0, r1, rot=0.0):
    a = rot + np.arange(2 * n) * pi / n; r = np.where(np.arange(2 * n) % 2 == 0, r0, r1); return np.c_[np.cos(a) * r, np.sin(a) * r]


def arch(w, h, k=10, point=.25):
    """Pointed/parabolic arch outline in the xz plane (CCW), base centred at x = 0."""
    s = h - w * (.62 + point * .6); t = np.linspace(0, 1, k + 1); x = (1 - t) * w / 2; z = s + (h - s) * (1 - (1 - t) ** 2.0) ** (.62); R_ = np.c_[x, z]; L_ = np.c_[-x[::-1], z[::-1]]
    return np.r_[[[-w / 2, 0], [w / 2, 0]], R_, L_[1:]]


def ring_faces(outer, inner):
    n = len(outer); i = np.arange(n); j = (i + 1) % n; return np.stack([i, j, j + n, i + n], -1)


def window(w, h, glass, frame=ST_NEW, depth=-.08, mull=2, rose=True):
    """Arched window in the xz plane facing +y: moulded frame, tracery and leaded glass."""
    mb = MB(); o = arch(w + .7, h + .45); a = arch(w, h); f = lambda p, y: np.c_[p[:, 0], np.full(len(p), y), p[:, 1]]; n = len(o)
    V = np.r_[f(o, .0), f(o, .72), f(a, .72), f(a, -depth)]; q = ring_faces(o, a); mb.add((V, [q[:, ::-1], (q + n)[:, ::-1], (q + 2 * n)[:, ::-1]]), frame); k = len(a); mb.add((f(a, -depth + .02), np.arange(k)[::-1][None]), glass)
    for i in range(1, mull + 1): x = -w / 2 + w * i / (mull + 1); mb.add(box2(x - .09, -depth, 0, x + .09, -depth + .3, h - w * (.55 if rose else .3)), frame)
    for z in np.arange(2.2, h - w * .9, 2.4): mb.add(box2(-w / 2, -depth, z - .07, w / 2, -depth + .22, z + .07), frame)
    if rose:
        r = w * .30; c = h - w * .62; t = np.linspace(0, 2 * pi, 17)[:-1]
        for rr, th in ((r, .13), (r * .45, .10)): mb.add(tube(np.c_[np.cos(t) * rr, np.full(16, -depth + .12), c + np.sin(t) * rr], th, 5, close=True), frame, smooth=True)
        for q_ in t[::2]: mb.add(cyl((np.cos(q_) * r * .45, -depth + .12, c + np.sin(q_) * r * .45), (np.cos(q_) * r, -depth + .12, c + np.sin(q_) * r), .07, n=4, caps=False), frame)
    return mb


def pinnacle(h, r, m1=ST_NEW, m2=MOSAIC, n=6):
    mb = MB(); s = [(z, q, .72 + .28 * (i % 2)) for i, (z, q) in enumerate(((0, 1.0), (.16, .86), (.17, 1.12), (.22, .74), (.45, .52), (.46, .72), (.51, .42), (.80, .16), (.83, .34), (.88, .30), (1.0, .02)))]
    mb.add(loft([np.c_[star_poly(n, r * q, r * q * .72, i * .06), np.full(2 * n, z * h)] for i, (z, q, _) in enumerate(s[:5])]), m1); mb.add(loft([np.c_[star_poly(n, r * q, r * q * .72, i * .06), np.full(2 * n, z * h)] for i, (z, q, _) in enumerate(s[4:])]), m2)
    for a in np.arange(n) * 2 * pi / n: mb.add(sphere(r * .17, 7, 5, (np.cos(a) * r * .72, np.sin(a) * r * .72, .47 * h)), WHITE, smooth=True)
    return mb


def bell_tower(H, r0, st, kind):
    """Openwork parabolic bell tower: twelve ribs, helical stone louvres lit from inside, polychrome finial."""
    mb = MB(); zb, zt = 36.0, .795 * H; n = 12
    rad = lambda z: r0 * np.where(z < 30, 1.0, 1 - .56 * np.clip((z - 30) / (zt - 30), 0, 1.2) ** 1.9)
    z = np.linspace(0, zb, 14); mb.add(lathe(np.c_[rad(z) * .93, z], 36), st, smooth=True); z = np.linspace(zb - 1, zt, 26); mb.add(lathe(np.c_[rad(z) * .52, z], 18), GLOW, smooth=True)
    a = np.arange(n) * 2 * pi / n; zz = np.linspace(0, zt, 34)
    for q in a:
        r = rad(zz); c = np.c_[np.cos(q) * r, np.sin(q) * r, zz]; tn = np.array([-np.sin(q), np.cos(q), 0]); er = np.array([np.cos(q), np.sin(q), 0]); hw = (.30 - .12 * zz / zt)[:, None]; dp = .42
        mb.add(loft(np.stack([c - tn * hw - er * dp, c + tn * hw - er * dp, c + tn * hw * .8 + er * .10, c - tn * hw * .8 + er * .10], 1)), st)
    dz = 1.22; M = []
    for i in range(n):
        q = (i + .5) * 2 * pi / n
        for z_ in np.arange(zb + 1.0 + dz * i / n * 2, zt - .5, dz):
            r = float(rad(z_)); w = 2 * r * math.sin(pi / n) * .98; M.append(T(0, 0, z_) @ R('z', q) @ T(r * math.cos(pi / n) - .22, 0, 0) @ R('y', .72) @ S(.62, w, .16))
    mb.many(box(), M, st); M = []
    for i in range(n):   # slit windows of the solid base
        for z_ in (13, 20, 27, 33): q = (i + .5) * 2 * pi / n; M.append(T(0, 0, z_ + (i % 3) * 1.1) @ R('z', q) @ T(r0 * .93, 0, 0) @ S(.12, .42, 2.0))
    mb.many(box(), M, WINL)
    for zr in (zb, zb + (zt - zb) * .34, zb + (zt - zb) * .66, zt): r = float(rad(zr)); mb.add(lathe([(r * .9, zr - .5), (r + .28, zr - .32), (r + .34, zr), (r + .2, zr + .3), (r * .9, zr + .45)], 36), st, smooth=True)
    # finial
    h = H - zt; rt = float(rad(zt)); o = zt; sec = [(0, 1.0, .74), (.10, .82, .7), (.20, .95, .66), (.30, .66, .7), (.44, .50, .72), (.55, .62, .6), (.62, .42, .7)]
    mb.add(loft([np.c_[star_poly(6, rt * q, rt * q * s, i * .09), np.full(12, o + h * f)] for i, (f, q, s) in enumerate(sec)]), MOSAIC)
    for i, a_ in enumerate(np.arange(6) * pi / 3): mb.add(sphere(.24, 8, 6, (np.cos(a_) * rt * .98, np.sin(a_) * rt * .98, o + h * .2)), WHITE, smooth=True); mb.add(sphere(.19, 8, 6, (np.cos(a_ + .4) * rt * .66, np.sin(a_ + .4) * rt * .66, o + h * .55)), WHITE, smooth=True)
    c = o + h * .79; t = np.linspace(0, 2 * pi, 25)[:-1]; R1 = rt * .92
    for sy in (-1, 1): mb.add(tube(np.c_[np.cos(t) * R1, np.full(24, sy * .16), c + np.sin(t) * R1 * 1.12], .22, 7, close=True), MOSAIC, smooth=True)
    for q in t[::2]: mb.add(sphere(.21, 7, 5, (np.cos(q) * (R1 + .3), 0, c + np.sin(q) * (R1 * 1.12 + .3))), WHITE, smooth=True)
    for q in (pi / 4, 3 * pi / 4): d = np.array([math.cos(q), 0, math.sin(q)]) * R1; mb.add(cyl(np.array([0, 0, c]) - d, np.array([0, 0, c]) + d, .16, n=6), GOLD, smooth=True)
    mb.add(sphere(.42, 10, 8, (0, 0, c)), GOLD, smooth=True); mb.add(cyl((0, 0, c + R1 * 1.1), (0, 0, H), .16, .05, 6), GOLD); mb.add(sphere(.26, 8, 6, (0, 0, H)), WHITE, smooth=True)
    return mb


def facet_tower(prof, n, rows, st=ST_NEW, rib=.32, slit=True, tw=0.0):
    """Tall tower of triangulated stone panels (the tensioned-stone central towers) with triangular lit openings."""
    mb = MB(); p = np.asarray(prof, float); z = np.linspace(p[0, 1], p[-1, 1], rows + 1); r = np.interp(z, p[:, 1], p[:, 0]); a = np.arange(n) * 2 * pi / n; tv, tf, wv, wf = [], [], [], []
    for i in range(rows):
        for k in range(n):
            a0 = a[k] + tw * i; a1 = a0 + 2 * pi / n; P0 = np.array([math.cos(a0) * r[i], math.sin(a0) * r[i], z[i]]); P1 = np.array([math.cos(a1) * r[i], math.sin(a1) * r[i], z[i]]); a0 += tw; a1 += tw; P2 = np.array([math.cos(a1) * r[i + 1], math.sin(a1) * r[i + 1], z[i + 1]]); P3 = np.array([math.cos(a0) * r[i + 1], math.sin(a0) * r[i + 1], z[i + 1]])
            c = (P0 + P1 + P2 + P3) / 4; nrm = np.cross(P1 - P0, P3 - P0); nrm /= np.linalg.norm(nrm); w = np.linalg.norm(P1 - P0); cc = c + nrm * .13 * w; b = len(tv) * 1; tv += [P0, P1, P2, P3, cc]; tf += [[b, b + 1, b + 4], [b + 1, b + 2, b + 4], [b + 2, b + 3, b + 4], [b + 3, b, b + 4]]
            if slit:   # triangular openings along the diagonals
                for A, B in ((P0, P1), (P2, P3)):
                    m = (A + B) / 2; tip = m * .36 + cc * .64; u = (B - A) * .17; o = nrm * .06; b2 = len(wv); wv += [m - u + o + (cc - m) * .24, m + u + o + (cc - m) * .24, tip + o]; wf.append([b2, b2 + 1, b2 + 2])
    mb.add((np.array(tv), np.array(tf)), st)
    if wv: mb.add((np.array(wv), np.array(wf)), WINL)
    for k in range(n): mb.add(tube(np.c_[np.cos(a[k] + tw * np.arange(rows + 1)) * r, np.sin(a[k] + tw * np.arange(rows + 1)) * r, z], rib, 5), st, smooth=True)
    for i in range(0, rows + 1, max(rows // 5, 1)): mb.add(lathe([(r[i] - .1, z[i] - .35), (r[i] + rib + .15, z[i] - .2), (r[i] + rib + .2, z[i] + .15), (r[i] - .1, z[i] + .3)], n * 2), st)
    return mb


def star12(R1, core=.34, mt=STAR):
    """Stellated luminous star."""
    mb = MB(); g = (1 + 5 ** .5) / 2; d = np.array([(s1 * 1, s2 * g, 0) for s1 in (-1, 1) for s2 in (-1, 1)] + [(0, s1 * 1, s2 * g) for s1 in (-1, 1) for s2 in (-1, 1)] + [(s2 * g, 0, s1 * 1) for s1 in (-1, 1) for s2 in (-1, 1)], float); d /= np.linalg.norm(d[0])
    for q in d: mb.add(cyl(q * R1 * core * .5, q * R1, R1 * .17, .02, 5), mt)
    mb.add(sphere(R1 * core, 12, 8), mt); return mb


def statue(h=2.6, wings=False, seed=0):
    r = np.random.default_rng(seed); mb = MB(); n = 12; a = np.arange(n) * 2 * pi / n; S_ = []
    for f, w in ((0, .20), (.12, .19), (.35, .155), (.52, .13), (.62, .135), (.74, .16), (.80, .13), (.835, .055), (.86, .05)): S_.append(np.c_[np.cos(a) * w * h * (1 + .10 * np.sin(5 * a + f * 6 + seed) * (f < .6)), np.sin(a) * w * h * .72 * (1 + .1 * np.cos(4 * a + seed) * (f < .6)), np.full(n, f * h)])
    mb.add(loft(S_), ST_OLD, smooth=True); mb.add(sphere(.075 * h, 9, 7, (0, .01 * h, .925 * h), 1.25), ST_OLD, smooth=True)
    for s in (-1, 1): e = np.array([s * r.uniform(.17, .28) * h, r.uniform(.05, .2) * h, r.uniform(.52, .72) * h]); hnd = np.array([s * r.uniform(.02, .25) * h, r.uniform(.14, .28) * h, r.uniform(.6, .95) * h]); mb.add(tube([(s * .14 * h, 0, .76 * h), e, hnd], [.045 * h, .04 * h, .028 * h], 6), ST_OLD, smooth=True)
    if wings:
        for s in (-1, 1): u = np.linspace(0, 1, 7); mb.add(grid(6, 4, lambda p, q: np.stack([s * (.08 + p * .42) * h, -.10 * h - .12 * h * np.sin(p * 2), (.55 + .55 * np.sin(p * 1.9) - q * (.42 - .15 * p)) * h], -1)), ST_OLD, smooth=True)
    return mb


def noise2(x, y, seed=0, oct=5, gain=.55):
    """Cheap tiled value noise, good enough for melted-stone relief."""
    from scipy.ndimage import map_coordinates
    r = np.random.default_rng(seed); o = np.zeros_like(x); am = 1.0; tot = 0
    for k in range(oct): g = r.random((64, 64)); o += am * map_coordinates(g, [np.mod(y * 2 ** k, 64), np.mod(x * 2 ** k, 64)], order=3, mode='grid-wrap'); tot += am; am *= gain
    return o / tot


def nativity():
    """Nativity facade: three deep portals under dripping gables, statues, and the tree of life. In plane x (width) / z, relief along +y."""
    mb = MB(); W, H = 23.5, 58.0; nx, nz = 470, 560; x = np.linspace(-W, W, nx); z = np.linspace(0, H, nz); X, Z = np.meshgrid(x, z)
    # silhouettes: (centre, half width at base, gable height, portal width, portal height, protrusion)
    por = [(0, 9.6, 55.0, 8.6, 21.0, 8.2), (-15.4, 7.0, 33.0, 5.4, 13.0, 6.4), (15.4, 7.0, 33.0, 5.4, 13.0, 6.4)]; Y = np.full_like(X, -30.0); D = np.full_like(X, 0.0)
    wob = (noise2(X * .55, Z * .20, 3) - .5); drip = noise2(X * 1.7, Z * .33, 5, 5, .6); fine = noise2(X * 3.5, Z * 2.8, 8, 4, .6)
    for c, hw, gh, pw, ph, pr in por:
        u = (X - c) + wob * 1.2; t = np.clip(Z / gh, 0, 1); half = hw * np.where(t < .30, 1.0, (1 - (t - .30) / .70) ** .82) + .25; ins = np.clip((half - np.abs(u)) / 1.1, 0, 1); y = pr * (1 - .52 * t ** .8) * np.sqrt(ins) + (drip - .42) * 2.6 * (.35 + t) * ins + (fine - .5) * .75 * ins
        # nested archivolts cut deep into the gable
        for k in range(6):
            s = 1 - k * .115; w2 = pw / 2 * s; h2 = ph * (1 - k * .055); hz = h2 * np.clip(1 - (np.abs(X - c) / (w2 + 1e-6)) ** 2.1, 0, 1) ** .62; y = np.where((np.abs(X - c) < w2) & (Z < hz), np.minimum(y, pr * (.80 - .165 * k)), y)
        y = np.where(ins > 0, y, -30.0); Y = np.maximum(Y, y)
    wall = (drip - .45) * 1.1 + (fine - .5) * .5; Y = np.where((np.abs(X) < W) & (Z < 30 + 4 * noise2(X * .8, X * 0 + 2.2, 9)), np.maximum(Y, wall), Y); vis = Y > -20; Yc = np.where(vis, Y, 0.0)
    V = np.stack([X, Yc, Z], -1).reshape(-1, 3); i, j = np.meshgrid(np.arange(nz - 1), np.arange(nx - 1), indexing='ij'); F = np.stack([i * nx + j, (i + 1) * nx + j, (i + 1) * nx + j + 1, i * nx + j + 1], -1).reshape(-1, 4); ok = vis.ravel()[F].all(1); mb.add((V, F[ok]), ST_OLD, smooth=True)
    # rough back slabs so the gables are solid from behind
    for c, hw, gh, pw, ph, pr in por:
        t = np.linspace(0, 1, 18); half = hw * np.where(t < .30, 1.0, (1 - (t - .30) / .70) ** .82); mb.add(loft(np.stack([np.c_[c - half, np.full(18, -1.2), t * gh], np.c_[c + half, np.full(18, -1.2), t * gh], np.c_[c + half, np.full(18, .2), t * gh], np.c_[c - half, np.full(18, .2), t * gh]], 1)), ST_OLD)
    # doors, lit porches and lattice above them
    for c, _, _, pw, ph, pr in por:
        for s in (-1, 1): mb.add(box2(c + s * pw * .13 - pw * .10, pr * -.02 - .15, 0, c + s * pw * .13 + pw * .10, .12, ph * .42), GOLD)
        mb.add(box2(c - pw * .2, -.2, ph * .45, c + pw * .2, .05, ph * .72), GL_COOL); mb.add(cyl((c, pr * .35, 0), (c, pr * .35, ph * .45), .28, .24, 10), ST_OLD, smooth=True)
    # statues on consoles
    st = [statue(2.5, k % 3 == 0, k) for k in range(8)]; pos = []
    for c, hw, gh, pw, ph, pr in por:
        for s in (-1, 1):
            for z_ in np.arange(4.0, ph * 1.15, 3.1): pos.append((c + s * (pw / 2 + .75 + .25 * rng.random()), pr * (1 - .4 * z_ / gh) + .55, z_, 1.0))
        for q in np.linspace(-.8, .8, 5): pos.append((c + q * pw * .5, pr * .72, ph * (1.03 - .42 * q * q), 1.05)); pos.append((c + q * pw * .30, pr * .62 + .4, ph * (.52 + .06 * (1 - q * q)), .95))
        for z_ in np.arange(ph * 1.18, gh * .8, 4.2):
            for s in (-1, 0, 1): pos.append((c + s * hw * .45 * (1 - z_ / gh), pr * (1 - .5 * z_ / gh) + .9, z_, 1.1))
    for k, (x_, y_, z_, sc) in enumerate(pos): mb.merge(st[k % 8], T(x_, y_, z_) @ R('z', rng.uniform(-.5, .5)) @ S(sc)); mb.add(cyl((x_, y_ - .1, z_ - .7), (x_, y_, z_ + .03), .12, .42 * sc, 8), ST_OLD, smooth=True)
    # star of Bethlehem and the cypress with its white doves
    mb.add(sphere(.5, 8, 6, (0, 8.2, 22.6)), STAR); [mb.add(cyl((0, 8.2, 22.6), (math.cos(q) * 1.6, 8.25, 22.6 + math.sin(q) * 1.6), .16, .02, 4), STAR) for q in np.arange(8) * pi / 4]
    v, f = grid(28, 40, lambda a, b: np.stack([np.cos(a * 2 * pi) * 2.1 * np.sin(np.clip(b * 1.05 + .06, 0, 1) * pi) ** .7, np.sin(a * 2 * pi) * 1.9 * np.sin(np.clip(b * 1.05 + .06, 0, 1) * pi) ** .7, 45 + b * 15.5], -1), close_u=True); v = v + (noise2(v[:, 0] * 2.4 + 9, v[:, 2] * 1.7 + v[:, 1], 4)[:, None] - .5) * np.c_[v[:, 0], v[:, 1], v[:, 0] * 0] * .7; mb.add((v + (0, 3.6, 0), f), TREE, smooth=True)
    for k in range(18): q = rng.uniform(0, pi); z_ = rng.uniform(46.5, 57); rr = 2.2 * math.sin((z_ - 44) / 16.5 * pi) ** .7; b = (math.cos(q) * rr, 3.6 + math.sin(q) * rr, z_); mb.add(sphere(.24, 7, 5, b, .7), WHITE, smooth=True); mb.add(box(.95, .06, .26, (b[0], b[1] + .1, b[2] + .1)), WHITE)
    mb.add(cyl((0, 3.6, 59.5), (0, 3.6, 63), .2, .16, 6), MOSAIC); mb.add(box(2.2, .3, .36, (0, 3.6, 62)), MOSAIC); mb.add(sphere(.34, 8, 6, (0, 3.6, 63.4)), WHITE)
    return mb


def body():
    """Nave, transepts, apse, roofs."""
    mb = MB(); bay = 7.5
    def wall_run(p0, p1, z0, z1, n, wn, st=ST_NEW, gable=0.0, fruit=False, rows=1):
        p0 = np.array(p0, float); p1 = np.array(p1, float); L = np.linalg.norm(p1 - p0); d = (p1 - p0) / L; w = L / n; yaw = math.atan2(d[1], d[0]); mb.add(box2(0, -1.0, z0, L, 0, z1), st, T(p0[0], p0[1], 0) @ R('z', yaw) @ R('x', 0) @ S(1, -1, 1))
        for i in range(n):
            M = T(p0[0], p0[1], 0) @ R('z', yaw) @ T((i + .5) * w, 0, 0) @ S(-1, -1, 1); hh = (z1 - z0) / rows
            for r in range(rows): mb.merge(wn, M @ T(0, 0, z0 + hh * r + 2.0) @ S(w / bay, 1, (hh - 3.0) / 11.0))
            mb.add(box2(-w / 2 - .5, -.2, z0, -w / 2 + .5, 1.5, z1 + 1.5), st, M); mb.merge(PN, M @ T(-w / 2, .6, z1 + 1.4) @ S(.85, .85, .8))
            if gable:
                g = np.array([[-w / 2 + .3, z1], [w / 2 - .3, z1], [w * .20, z1 + gable * .62], [0, z1 + gable], [-w * .20, z1 + gable * .62]]); v, f = prism(g, -.5, .45, True, True); mb.add((v[:, [0, 2, 1]] * (1, 1, 1), [q[:, ::-1] for q in f]), st, M); mb.add(lathe([(.02, 0), (.9, .02), (.9, .25), (.02, .27)], 14), WINL, M @ T(0, .46, z1 + gable * .42) @ R('x', -pi / 2))
                if fruit:
                    for k in range(13): mb.add(sphere(rng.uniform(.30, .55), 8, 6, (rng.normal(0, .55), rng.normal(0, .45), z1 + gable + .3 + .17 * k)), FRUIT, M, smooth=True)
    PN = pinnacle(9, .8); wc = window(4.6, 11.0, GL_COOL); ww = window(4.6, 11.0, GL_WARM); x0, x1 = 17.0, 62.0; n = 6
    wall_run((x1, 22.5), (x0, 22.5), 0, 31, n, wc, gable=9, fruit=True, rows=2); wall_run((x0, -22.5), (x1, -22.5), 0, 31, n, ww, gable=9, fruit=True, rows=2)
    wall_run((x1, 9.4), (x0, 9.4), 31, 47, n, wc, gable=6); wall_run((x0, -9.4), (x1, -9.4), 31, 47, n, ww, gable=6)
    mb.add(box2(x0 - 4, -22.4, 30.0, x1, 22.4, 31.2), ROOF); r = np.array([[-9.4, 47], [9.4, 47], [0, 55.5]]); v, f = prism(r, 0, x1 - x0 + 4, True, True); mb.add((v[:, [2, 0, 1]] + (x0 - 4, 0, 0), f), ROOF); mb.add(box2(x0 - 4, -9.4, 31, x1, 9.4, 47), ST_NEW)
    for i in range(n):   # skylight pyramids on the roof
        cx = x0 + (i + .5) * bay; mb.merge(pinnacle(15, 1.7, ST_NEW, MOSAIC), T(cx, 0, 53))
        for s in (-1, 1): mb.add(loft([np.c_[star_poly(4, 2.6 * q, 2.2 * q), np.full(8, z)] for z, q in ((31, 1), (33, .95), (38, .25), (39.5, .04))]), ROOF, T(cx, s * 16, 0)); mb.add(box(1.1, 1.1, 1.8, (cx, s * 16, 33.4)), WINL)
    mb.add(box2(x1 - 1, -22.5, 0, x1 + 1.2, 22.5, 34), ST_NEW); g = np.array([[-22.5, 34], [22.5, 34], [10, 44], [9.4, 50], [0, 58], [-9.4, 50], [-10, 44]]); v, f = prism(g, 0, 2.2, True, True); mb.add((v[:, [2, 0, 1]] + (x1 - 1, 0, 0), f), ST_NEW)
    for y, w_, h_ in ((0, 1.4, 1.5), (-15.5, 1.0, 1.1), (15.5, 1.0, 1.1)): mb.merge(window(4.6, 11.0, GL_WARM if y < 0 else GL_COOL, mull=3), T(x1 + 1.2, y, 12) @ R('z', -pi / 2) @ S(w_, 1, h_))
    # transepts
    for s, wn in ((1, wc), (-1, ww)):
        for a, b in (((15, 30), (15, 22.5)), ((-15, 22.5), (-15, 30))): pass
        mb.add(box2(-15, min(s * 9, s * 30), 0, 15, max(s * 9, s * 30), 45), ST_NEW); v, f = prism(np.array([[-15, 45], [15, 45], [0, 57]]), 0, 21, True, True); mb.add((v[:, [0, 2, 1]] * (1, s, 1) + (0, s * 9, 0), [q[:, ::-1] if s > 0 else q for q in f]), ROOF)
        for x_ in (-15, 15): [mb.merge(wn, T(x_ + math.copysign(.02, x_), s * 26.2, z_) @ R('z', -math.copysign(pi / 2, x_)) @ S(.9, 1, 1.0)) for z_ in (4, 18, 32)]
    # apse with chapels
    cx, rr, m = -20.0, 23.0, 7; aa = np.linspace(pi / 2, 3 * pi / 2, m + 1); P = np.c_[cx + np.cos(aa) * rr, np.sin(aa) * rr]
    for i in range(m): a, b = P[i], P[i + 1]; wall_run(a, b, 0, 29, 1, wc if i < 3 else ww, ST_OLD, gable=8, rows=2)
    mb.add((np.r_[np.c_[P, np.full(m + 1, 29.0)], np.c_[cx + np.cos(aa) * 10, np.sin(aa) * 10, np.full(m + 1, 40.0)]], np.array([[i, i + 1, i + m + 2, i + m + 1] for i in range(m)])), ROOF); mb.add(lathe([(12, 30), (11.6, 47), (9.0, 52)], 14), ST_NEW, T(cx, 0, 0)); mb.add(box2(cx, -22.8, 0, -14, 22.8, 29.5), ST_NEW)
    for q in np.linspace(pi / 2, 3 * pi / 2, 15): mb.merge(pinnacle(13, .85, ST_OLD, ST_OLD), T(cx + math.cos(q) * (rr + .8), math.sin(q) * (rr + .8), 29)); mb.add(box(1.3, 1.3, 29, (cx + math.cos(q) * (rr + .7), math.sin(q) * (rr + .7), 14.5)), ST_OLD)
    # sacristy domes and cloister wall
    for sx, sy in ((-42, -31), (-42, 31)): mb.add(lathe([(9.6, 0), (9.6, 12), (9.0, 15), (7.2, 20.5), (4.4, 25.5), (1.8, 29), (.8, 30)], 12), ST_NEW, T(sx, sy, 0)); mb.merge(pinnacle(8, 1.2), T(sx, sy, 29)); [mb.merge(window(2.6, 8.6, GL_WARM, mull=1), T(sx, sy, 2) @ R('z', q) @ T(0, 9.28, 0)) for q in np.arange(12) * pi / 6 + pi / 12]; [mb.merge(PN, T(sx + math.cos(q) * 9.7, sy + math.sin(q) * 9.7, 12) @ S(.6)) for q in np.arange(12) * pi / 6]; [mb.add(box(.9, 2.2, 1.1), WINL, T(sx, sy, 0) @ R('z', q) @ T(6.5, 0, 22) @ R('y', -.7)) for q in np.arange(6) * pi / 3]
    return mb


def passion():
    """Passion facade: six leaning bone-like columns, the canopy and the upper colonnade."""
    mb = MB(); y0 = -40.5
    for i, x in enumerate((-15.5, -9.6, -3.6, 3.6, 9.6, 15.5)): mb.add(tube([(x * 1.18, y0 - 13.5, 0), (x * 1.12, y0 - 10.5, 4), (x, y0 - 6.0, 13), (x * .93, y0 - 2.5, 21), (x * .9, y0 - 1.2, 23)], [1.5, 1.0, .85, 1.0, 1.7], 10), ST_NEW, smooth=True)
    v, f = prism(np.array([[-22, 21.5], [22, 21.5], [17, 25.5], [0, 30.5], [-17, 25.5]]), 0, 9, True, True); mb.add((v[:, [0, 2, 1]] * (1, -1, 1) + (0, y0 + 1, 0), f), ST_NEW)
    for i in range(18): x = -17 + 2 * i; zt = 36 + 9 * (1 - abs(x) / 17); mb.add(tube([(x, y0 - 3.2, 26.5 + 4 * (1 - abs(x) / 17)), (x, y0 - 2.8, zt * .5 + 15.5), (x, y0 - 2.6, zt)], [.62, .34, .7], 8), ST_NEW, smooth=True)
    v, f = prism(np.array([[-19, 35], [0, 44.5], [19, 35], [19, 38], [0, 49], [-19, 38]]), 0, 5, True, True); mb.add((v[:, [0, 2, 1]] * (1, -1, 1) + (0, y0 - .5, 0), f), ST_NEW); mb.add(box2(-22, y0, 0, 22, y0 + 4, 34), ST_NEW)
    for x in (-8, 0, 8): mb.merge(window(4.2, 10, GL_WARM), T(x, y0, 1) @ R('z', pi)); mb.add(box2(x - 1.7, y0 - .3, 0, x + 1.7, y0, 5.5), GOLD)
    for k in range(14): mb.merge(statue(2.6, False, 40 + k), T(-13 + 2 * k, y0 - 1.6 - (k % 3) * .5, (0.2, 7.5, 14.5)[k % 3]) @ R('z', pi))
    return mb


def panel(mb, c, axis, glass):
    """one field between the ribs of the cross (c: its corners, axis: a point behind it): a glass pane set back in a ceramic frame, or a ceramic diamond"""
    m = c.mean(0); n = np.cross(c[1] - c[0], c[3] - c[0]); n /= np.linalg.norm(n) + 1e-9
    if n @ (m - axis) < 0: c, n = c[::-1], -n
    i = m + (c - m) * (.74 if glass else .80) - n * (.11 if glass else 0); mb.add((np.r_[c, i], np.array([[0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])), CROSS)
    mb.add((np.r_[i, [m - n * .04 if glass else m + n * .17]], np.array([[0, 1, 4], [1, 2, 4], [2, 3, 4], [3, 0, 4]])), LANTERN if glass else CROSS)


def cross_arm(mb, p, q, w0, w1, n):
    """arm of the cross: a twisting eight-sided shaft with ceramic ribs, glass panes, lines of light and a glass star at its end"""
    p, q = np.array(p, float), np.array(q, float); d = (q - p) / np.linalg.norm(q - p); u = np.array([0, 0, 1.0]) if abs(d[2]) < .5 else np.array([1.0, 0, 0]); v = np.cross(d, u); ts = np.linspace(0, 1, n + 1); fine = np.linspace(0, 1, 3 * n + 1)
    def ring(t, g=0.0): w = w0 + (w1 - w0) * abs(2 * t - .7) ** 1.6 + g; a = np.arange(8) * pi / 4 + pi / 8 + t * pi / 4; return p + (q - p) * t + np.outer(np.cos(a), u) * w + np.outer(np.sin(a), v) * w
    R_ = [ring(t) for t in ts]; ribs, lines = np.array([ring(t, .02) for t in fine]), np.array([ring(t, .12) for t in fine])
    for i in range(n):
        for j in range(8): k = (j + 1) % 8; panel(mb, np.array([R_[i][j], R_[i][k], R_[i + 1][k], R_[i + 1][j]]), p + (q - p) * (ts[i] + ts[i + 1]) / 2, (i + j) % 2 == 0)
        if i: mb.add(tube(R_[i], .05, 5, close=True), CROSS, smooth=True)
    for j in range(8):
        mb.add(tube(ribs[:, j], .085, 6), CROSS, smooth=True)
        if j % 2 == 0: mb.add(tube(lines[:, j], .026, 5), EDGE, smooth=True)
    e = R_[-1]; c = q + d * .45; mid = q + d * .20 + (e + np.roll(e, -1, 0) - 2 * q) * .27; mb.add(tube(ring(1, .05), .14, 8, close=True), GOLD, smooth=True)
    for j in range(8):      # the star: eight glass kites between gold bars, ceramic corners
        k, i = (j + 1) % 8, (j - 1) % 8; mb.add((np.array([e[j], mid[j], c, mid[i]]), np.array([[0, 1, 2, 3]])), LANTERN); mb.add((np.array([e[j], e[k], mid[j]]), np.array([[0, 1, 2]])), CROSS); mb.add(cyl(e[j], c, .04, n=5), GOLD); mb.add(cyl(mid[j], mid[k], .022, n=5), EDGE)
    mb.add(sphere(.20, 10, 7, c), GOLD, smooth=True)


def symbol(k):
    """the winged symbols of the four evangelists in white ceramic: angel, lion, ox and eagle, each with a glowing book"""
    mb = MB(); th = np.arange(32) * pi / 16; S_ = []; at = lambda y=0, z=0, **q: dict(y=y, z=z, **q)
    for r, z, f in ((.45, 126.6, .10), (1.10, 126.8, .10), (1.20, 127.9, .09), (.98, 129.1, .06), (1.10, 130.1, .03), (.84, 130.8, 0), (.40, 131.25, 0)): w = r * (1 + f * np.cos(th * 9 + z)); S_.append(np.c_[np.cos(th) * w, np.sin(th) * w * .86, np.full(32, z)])
    mb.add(loft(S_), CROSS, smooth=True); h = np.array([0, .22, 131.75])
    leaf = lambda L, w: grid(2, 6, lambda p, q: np.stack([(p - .5) * 2 * w * np.sin((q * .93 + .07) * pi).clip(0) ** .55, .28 * w * (1 - np.abs(2 * p - 1)) + .06 * L * q ** 2, -L * q], -1))      # a feather: a leaf with a raised quill, hanging down
    for s in (-1, 1):
        way = lambda t: np.array([s * (.55 + 3.1 * t), -.45 - .8 * math.sin(2.2 * t), 130.0 + 3.0 * math.sin(1.9 * t)]); mb.add(tube([way(t) for t in np.linspace(0, 1, 12)], np.linspace(.36, .10, 12), 8), CROSS, smooth=True)
        for n, a, b, w, y in ((14, 1.6, 3.1, .25, 0), (12, 1.0, 1.7, .23, .10), (10, .55, .85, .20, .19)):
            for t in np.linspace(0, 1, n): mb.add(leaf(a + (b - a) * t, w * (1 + .3 * t)), CROSS, T(*(way(t) + (0, y, 0))) @ R('y', -s * (.12 + 1.95 * t ** 1.2)))
        mb.add(tube([(s * .85, .1, 130.4), (s * 1.15, .55, 129.6), (s * .55, 1.12, 129.35)], [.27, .22, .15], 8), CROSS, smooth=True); mb.add(box(.60, .09, .84), CROSS, T(s * .29, 1.26, 129.62) @ R('z', s * .30) @ R('x', .25)); mb.add(box(.50, .03, .72), LANTERN, T(s * .29, 1.32, 129.64) @ R('z', s * .30) @ R('x', .25))
    if k == 0:      # angel with a halo
        mb.add(sphere(.46, 14, 10, h, 1.15), CROSS, smooth=True); mb.add(sphere(.53, 14, 10, h + (0, -.12, .08), 1.1), CROSS, smooth=True); a = np.arange(28) * pi / 14; mb.add(tube(np.c_[np.cos(a) * .92, np.full(28, -.12), h[2] + .12 + np.sin(a) * .92], .055, 6, close=True), GOLD, smooth=True)
        for q in a[::2]: mb.add(cyl((math.cos(q) * .98, -.12, h[2] + .12 + math.sin(q) * .98), (math.cos(q) * 1.28, -.12, h[2] + .12 + math.sin(q) * 1.28), .035, .008, 5), EDGE)
    elif k == 1:      # lion with its mane
        mb.add(sphere(.54, 14, 10, h), CROSS, smooth=True); mb.add(sphere(.30, 10, 8, h + (0, .52, -.14), .85), CROSS, smooth=True); mb.add(sphere(.09, 8, 6, h + (0, .82, -.06)), GOLD, smooth=True)
        for n, r, L, y in ((15, .50, .62, .10), (17, .52, .78, -.12), (15, .42, .85, -.34)):
            for q in np.arange(n) * 2 * pi / n + y: e = np.array([math.cos(q), 0, math.sin(q)]); mb.add(cyl(h + e * r + (0, y, 0), h + e * (r + L) + (0, y - .28, -.10), .15, .02, 6), CROSS)
    elif k == 2:      # ox with its horns
        mb.add(sphere(.50, 14, 10, h, 1.12), CROSS, smooth=True); mb.add(sphere(.36, 12, 8, h + (0, .56, -.30), .85), CROSS, smooth=True)
        for s in (-1, 1): mb.add(tube([h + q for q in ((s * .34, 0, .34), (s * .82, .05, .46), (s * 1.08, .16, .80), (s * 1.05, .26, 1.18))], [.15, .12, .08, .02], 8), GOLD, smooth=True); mb.add(leaf(.62, .16), CROSS, T(*(h + (s * .44, 0, .12))) @ R('y', -s * 1.35)); mb.add(sphere(.07, 7, 5, h + (s * .17, .88, -.24)), DARK, smooth=True)
    else:      # eagle with its beak
        mb.add(sphere(.46, 14, 10, h, 1.05), CROSS, smooth=True); mb.add(tube([h + q for q in ((0, .34, .02), (0, .72, -.02), (0, .94, -.18), (0, .96, -.36))], [.22, .17, .10, .02], 8), GOLD, smooth=True); [mb.add(sphere(.075, 8, 6, h + (s * .25, .36, .12)), EDGE, smooth=True) for s in (-1, 1)]
        for n, r, z in ((9, .92, 130.95), (10, 1.08, 130.35), (11, 1.10, 129.7), (12, 1.08, 129.0)): [mb.add(leaf(.95, .27), CROSS, T(math.cos(q) * r, math.sin(q) * r * .86, z) @ R('z', q - pi / 2) @ R('x', .10)) for q in np.arange(n) * 2 * pi / n]
    return mb


def towers():
    mb = MB()
    for x, y, h, r in ((15.6, 34.1, 98, 3.7), (8.3, 33.8, 107, 3.7), (-7.1, 33.4, 107, 3.7), (-14.6, 33.8, 98, 3.7)): mb.merge(bell_tower(h, r, ST_OLD, 'n'), T(x, y, 0))
    for x, y, h, r in ((-13.3, -37.1, 107, 4.0), (-6.1, -37.0, 112, 4.0), (8.0, -36.3, 112, 4.0), (15.2, -36.1, 107, 4.0)): mb.merge(bell_tower(h, r, ST_NEW, 'p'), T(x, y, 0))
    # evangelists with their winged, illuminated symbols
    for k, (x, y) in enumerate(((11.3, 11.0), (-10.8, 11.0), (-10.8, -11.4), (11.3, -11.4))):
        M = T(x, y, 0); mb.merge(facet_tower([(4.6, 45), (4.3, 70), (3.7, 95), (2.7, 112), (1.7, 121)], 8, 22), M); mb.merge(pinnacle(9, 1.9), M @ T(0, 0, 120)); mb.merge(symbol(k), M @ R('z', math.atan2(y, x) - pi / 2))
        [mb.merge(star12(.42), M @ T(math.cos(a) * 1.9, math.sin(a) * 1.9, 126.5)) for a in np.arange(4) * pi / 2 + pi / 4]
    # Virgin Mary
    M = T(-22.9, -.8, 0); mb.merge(facet_tower([(9.0, 40), (8.4, 60), (7.2, 82), (5.2, 102), (3.0, 118), (2.0, 124)], 12, 28, tw=.018), M); mb.merge(pinnacle(8.5, 2.0), M @ T(0, 0, 123)); s = star12(.62)
    for a in np.arange(12) * pi / 6: mb.merge(s, M @ T(math.cos(a) * 3.3, math.sin(a) * 3.3, 126.2)); mb.add(cyl((math.cos(a) * 1.8, math.sin(a) * 1.8, 123.6), (math.cos(a) * 3.3, math.sin(a) * 3.3, 126.0), .07, n=5), GOLD, M)
    mb.merge(star12(3.75, mt=MARY), M @ T(0, 0, 134.4)); mb.add(cyl((0, 0, 130), (0, 0, 133), .28, .2, 8), GOLD, M)
    # Jesus Christ with the four-armed cross
    M = T(.6, -.3, 0); mb.merge(facet_tower([(12.2, 42), (11.2, 60), (10.6, 90), (10.2, 110), (9.6, 120), (8.7, 130), (7.4, 140), (5.9, 149), (4.6, 154.5)], 12, 34), M); mb.add(lathe([(4.4, 154), (5.2, 155), (5.2, 155.6), (3.0, 156.2), (2.4, 157)], 24), ST_NEW, M)
    for a in np.arange(12) * pi / 6: mb.merge(pinnacle(5.5, .55), M @ T(math.cos(a) * 9.9, math.sin(a) * 9.9, 112.5)); mb.merge(star12(.34), M @ T(math.cos(a) * 5.35, math.sin(a) * 5.35, 156.5)); mb.add(cyl((math.cos(a) * 5.1, math.sin(a) * 5.1, 155.5), (math.cos(a) * 5.35, math.sin(a) * 5.35, 156.3), .05, n=5), GOLD, M)
    mb.add(tube([(math.cos(a) * 5.22, math.sin(a) * 5.22, 155.55) for a in np.arange(48) * pi / 24], .12, 6, close=True), GOLD, M, smooth=True); petal = grid(3, 6, lambda p, q: np.stack([(p - .5) * .95 * np.sin((q * .86 + .14) * pi).clip(0) ** .6, .55 * q ** 2 + .10 * (1 - np.abs(2 * p - 1)), 1.45 * q], -1))
    for a in np.arange(24) * pi / 12 + pi / 24: mb.add(petal, CROSS, M @ R('z', a - pi / 2) @ T(0, 4.95, 154.9), smooth=True); mb.add(cyl((math.cos(a) * 5.0, math.sin(a) * 5.0, 155.68), (math.cos(a) * 2.7, math.sin(a) * 2.7, 156.35), .07, n=6), CROSS, M)
    X = MB(); cross_arm(X, (0, 0, 156), (0, 0, 172.5), 1.55, 2.0, 12); [cross_arm(X, (math.cos(a) * 1.35, math.sin(a) * 1.35, 165.2), (math.cos(a) * 6.75, math.sin(a) * 6.75, 165.2), 1.45, 1.9, 4) for a in np.arange(4) * pi / 2]; mb.merge(X, M)
    return mb


def lights(C, root):
    """Architectural floodlighting: warm on the old stone, neutral on the new towers."""
    from mathutils import Vector
    light('Mary Light', 'POINT', (-22.9, -.8, 134.4), 9000, (.80, .90, 1.0), 2.2, C).parent = root      # the star on the tower of the Virgin Mary shines on its neighbours
    def spot(p, tgt, pw, k, ang=.9, size=.5):
        o = light('SF Flood', 'SPOT', p, pw, kelvin(k), size, C, (Vector(tgt) - Vector(p)).to_track_quat('-Z', 'Y').to_euler(), spot_size=ang, spot_blend=.6); o.parent = root
    for x in (-20, -7, 7, 20): spot((x, 60, 1.2), (x * .5, 36, 34), 33000, 2700, 1.15)
    for x in (-14, 0, 14): spot((x, 63, 3.2), (x * .85, 36, 5), 5600, 2600, 1.25, 1.2)            # the portals of the Nativity facade
    for x in (-26, 0, 26): spot((x, -76, 1.2), (x * .4, -38, 42), 90000, 3300, 1.1)
    for s in (-1, 1): [spot((x_, s * 47, 1.5), (x_, s * 21, 25), 30000, 3100, 1.3) for x_ in (24, 39, 54)]; spot((82, s * 14, 1.5), (52, 0, 34), 60000, 3400, 1.1); spot((-66, s * 24, 1.5), (-26, 0, 34), 60000, 3000, 1.2); spot((-60, s * 46, 1.5), (-42, s * 31, 20), 26000, 3000, 1.2)
    # roof-mounted projectors on the central towers
    for a in (pi / 4, 3 * pi / 4, 5 * pi / 4, 7 * pi / 4): spot((math.cos(a) * 34, math.sin(a) * 27, 49), (0, 0, 128), 210000, 4000, .72)
    for y in (-1, 1): spot((-46, y * 14, 34), (-22.9, 0, 98), 100000, 3900, .75)
    for x, y in ((12, 44), (-11, 44), (12, -52), (-11, -52)): spot((x, y, 33), (x * .9, y * .78, 88), 52000, 2900, .7)


def build():
    C = coll('SAGRADA'); root = empty('SAGRADA_ROOT', (*fp.SF, 0), fp.SF_ANGLE, C); M = materials(); parts = dict(Towers=towers(), Body=body(), Passion=passion()); nv = nativity(); parts['Nativity'] = MB().merge(nv, T(.5, 35.2, 0) @ S(-1, 1, 1))
    for k, mb in parts.items(): o = mb.obj('SF ' + k, M, C); o.parent = root; print('sagrada', k, mb.faces, flush=True)
    lights(C, root); return C


if __name__ == '__main__':
    reset(); build(); import city; city.sky(bpy.context.scene); mb = MB(); mb.add((np.array([[-900, 300, 0], [300, 300, 0], [300, 1500, 0], [-900, 1500, 0]]), np.array([[0, 1, 2, 3]]))); mb.obj('tmpground', [mat('tmpg', color=(.12, .12, .12), rough=.35)]); save(f'{CACHE}/sagrada.blend')
