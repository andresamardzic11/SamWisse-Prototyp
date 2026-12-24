"""Street level along the flight path: paving, kerbs, markings, trees, lamps with real light, furniture, terraces, the pond."""
import math, os
import numpy as np, bpy, shapely, shapely.ops, mapbox_earcut as ec
from PIL import Image
from kit import *
import mats, hero, rasters, flightplan as fp
from facades import text_mesh, glass_mat

pi = math.pi
rng = np.random.default_rng(1992)
UVW = lambda u, v, z=0.0: np.array([*fp.uv(u, v), z])
YAW_U = math.atan2(fp.U[1], fp.U[0]); YAW_V = math.atan2(fp.V[1], fp.V[0])
KERB = .14; LAMP_SHIFT = 3.4


# ---------------------------------------------------------------------------------------------------- paving
def panot_image():
    """The Barcelona flower: 20 x 20 cm cement tile by Puig i Cadafalch, as a height map (4 px per mm of relief is plenty at night)."""
    fn = f'{CACHE}/panot.png'
    if not os.path.exists(fn):
        n = 256; y, x = np.mgrid[0:n, 0:n] / n - .5 + .5 / n; r = np.hypot(x, y); a = np.arctan2(y, x); pet = .40 * np.abs(np.cos(2 * a)) ** .55 + .055; line = lambda d, w: np.clip(1 - np.abs(d) / w, 0, 1); g = np.maximum.reduce([line(r - pet, .020), line(r - pet * .62, .016) * (r > .12), line(r - .085, .018), line(r - .040, .015), line(np.minimum(abs(x - y), abs(x + y)), .012) * (r > .12) * (r < pet), line(.5 - np.maximum(abs(x), abs(y)), .022) * 1.0])
        Image.fromarray((255 * (1 - .85 * np.clip(g, 0, 1))).astype(np.uint8)).save(fn)
    im = bpy.data.images.get('panot.png') or bpy.data.images.load(fn); im.colorspace_settings.name = 'Non-Color'; return im


def uvpos(nt):
    p = nt.node('ShaderNodeNewGeometry').outputs['Position']; d = nt.vmath('SUBTRACT', p, (*fp.ARC, 0)); return p, nt.vmath('DOT_PRODUCT', d, (*fp.U, 0)), nt.vmath('DOT_PRODUCT', d, (*fp.V, 0))


def wet(nt, p, lo, hi):
    """Patchy dampness after an evening shower: mirrors the lights without turning the street into a lake."""
    n = nt.noise(p, .16, 4, .55); f = nt.noise(p, 1.3, 3, .6); return nt.maprange(nt.add(nt.mul(n, .75), nt.mul(f, .25)), .40, .58, lo, hi, 'SMOOTHSTEP')


def ground_mats():
    def asphalt(nt):
        p, u, v = uvpos(nt); w = wet(nt, p, 0, 1); g = nt.noise(p, 55, 2, .7); pt = nt.noise(p, .35, 4, .6); c = nt.mix(pt, (.022, .022, .024), (.050, .049, .049)); crack = nt.lt(nt.voronoi(p, .16, 'DISTANCE_TO_EDGE'), .0028); c = nt.mix(nt.mul(crack, .8), c, (.012, .012, .012)); c = nt.mix(nt.mul(w, .45), c, nt.mix(.5, c, (.01, .01, .011)))
        return nt.bsdf(c, nt.mixf(w, .60, .13), spec=.5, normal=nt.bump(g, nt.mixf(w, .40, .05), .008))
    def panot(nt):
        p, u, v = uvpos(nt); t = nt.xyz(nt.div(u, .2), nt.div(v, .2), 0); h = nt.image(panot_image(), t, ext='REPEAT').outputs[0]; r = nt.white(nt.vmath('FLOOR', t)); w = wet(nt, p, 0, 1); d = nt.noise(p, .5, 5, .65); c = nt.mix(d, (.17, .165, .155), (.33, .32, .30)); c = nt.mix(.30, c, nt.xyz(r, r, r), 'OVERLAY'); c = nt.mix(nt.mul(nt.inv(h), .65), c, (.05, .048, .045)); gum = nt.lt(nt.voronoi(p, 1.9), .045); c = nt.mix(nt.mul(gum, .5), c, (.06, .06, .06))
        return nt.bsdf(c, nt.mixf(w, .72, .24), spec=.4, normal=nt.bump(h, .55, .006))
    def slabs(nt):
        p, u, v = uvpos(nt); b = nt.node('ShaderNodeTexBrick'); nt.put(b.inputs['Vector'], nt.xyz(u, v, 0)); [nt.put(b.inputs[k], x) for k, x in dict(Scale=1.0, Color1=(.30, .26, .21), Color2=(.42, .37, .31), Mortar=(.09, .08, .07)).items()]; b.inputs['Brick Width'].default_value = .9; b.inputs['Row Height'].default_value = .6; b.inputs['Mortar Size'].default_value = .008; w = wet(nt, p, 0, 1); c = nt.mix(.5, b.outputs[0], nt.mix(nt.noise(p, .4, 5, .6), (.5, .5, .5), (1.3, 1.3, 1.3)), 'MULTIPLY', False)
        return nt.bsdf(c, nt.mixf(w, .62, .16), spec=.45, normal=nt.bump(nt.mul(b.outputs['Fac'], -1.0), .3, .006))
    def sauló(nt):
        p, u, v = uvpos(nt); n = nt.noise(p, .45, 5, .65); return nt.bsdf(nt.mix(n, (.22, .16, .10), (.42, .32, .21)), nt.mixf(wet(nt, p, 0, 1), .92, .42), spec=.3, normal=nt.bump(nt.noise(p, 34, 3, .7), .35, .01))
    def grass(nt):
        p, u, v = uvpos(nt); n = nt.noise(p, .7, 4); return nt.bsdf(nt.mix(n, (.018, .040, .010), (.060, .095, .028)), .85, spec=.2, normal=nt.bump(nt.noise(p, 40, 3, .8), .9, .04))
    def bike(nt):
        p, u, v = uvpos(nt); w = wet(nt, p, 0, 1); return nt.bsdf(nt.mix(nt.noise(p, .6, 4), (.17, .060, .040), (.26, .105, .075)), nt.mixf(w, .65, .18), spec=.45, normal=nt.bump(nt.noise(p, 60, 2), .3, .005))
    return [mat('Asphalt', asphalt), mat('Panot', panot), mat('Slabs', slabs), mat('Saulo', sauló), mat('Park Ground', grass), mat('Bike Lane', bike), mat('Granite Kerb', lambda nt: nt.bsdf(nt.mix(nt.noise(nt.node('ShaderNodeNewGeometry').outputs['Position'], 30, 3, .7), (.26, .25, .24), (.42, .41, .39)), .6)),
            mat('Road Paint', lambda nt: nt.bsdf(nt.mix(nt.maprange(nt.noise(nt.node('ShaderNodeNewGeometry').outputs['Position'], 7, 4, .7), .30, .48), (.10, .10, .10), (.70, .70, .67)), .5, spec=.4)), mat('Pond Water', lambda nt: nt.bsdf((.006, .012, .012), .035, spec=.5, ior=1.33, normal=nt.bump(nt.noise(nt.node('ShaderNodeNewGeometry').outputs['Position'], 1.7, 3, .55), .10, .05)))]


ASPH, PANOT, SLAB, SAULO, GRASS, BIKE, KERBM, PAINT, POND = range(9)
CROSS_U = (187, 321, 455)
TERR = [(1, 92, 122), (1, 214, 246), (1, 346, 372), (1, 404, 432), (-1, 138, 166), (-1, 252, 292), (-1, 384, 412), (-1, 484, 512)]   # cafe terraces (side, u from, u to)


def tri_poly(mb, g, z, m, **k):
    for q in (g.geoms if hasattr(g, 'geoms') else [g]):
        if q.geom_type != 'Polygon' or q.area < .02: continue
        rings = [np.asarray(r.coords)[:-1] for r in [q.exterior] + list(q.interiors)]; p = np.concatenate(rings); t = ec.triangulate_float64(p, np.cumsum([len(r) for r in rings]).astype(np.uint32)).reshape(-1, 3).astype(int)
        if len(t) == 0: continue
        e1 = p[t[:, 1]] - p[t[:, 0]]; e2 = p[t[:, 2]] - p[t[:, 0]]; f = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0] < 0; t[f] = t[f][:, ::-1]; mb.add((np.c_[p, np.full(len(p), z)], t), m, **k)


def skirt(mb, g, z0, z1, m):
    for q in (g.geoms if hasattr(g, 'geoms') else [g]):
        if q.geom_type != 'Polygon': continue
        for r in [q.exterior] + list(q.interiors): c = np.asarray(r.coords); n = len(c); i = np.arange(n - 1); mb.add((np.r_[np.c_[c, np.full(n, z0)], np.c_[c, np.full(n, z1)]], np.stack([i, i + 1, i + 1 + n, i + n], -1)), m)


def road_polys():
    r = rasters.load('roads'); cn = list(r['classes']); Z = shapely.unary_union(hero.ZONES).buffer(25); car, bike, lines = [], [], []
    for i in range(len(r['cls'])):
        c = cn[r['cls'][i]]; nm = str(r['names'][i])
        if c in ('footway', 'steps', 'path', 'pedestrian', 'track', 'tram', 'standard_gauge'): continue
        g = shapely.LineString(r['co'][r['off'][i]:r['off'][i + 1]].astype(float))
        if not g.intersects(Z) or (r['lev'][i] > 0 and not (c == 'cycleway' and 'Sant Joan' in nm)): continue
        w = dict(primary=13., secondary=10.5, tertiary=8.6, residential=9.4, living_street=5.5, unclassified=8., service=4., cycleway=2.9, trunk=13., motorway=13.)[c]
        if 'Sant Joan' in nm and c == 'tertiary': w = 6.4
        if 'Llu' in nm and 'Companys' in nm and c in ('tertiary', 'secondary'): w = 7.2
        if c == 'cycleway': bike.append(g.buffer(w / 2 * (1.25 if 'Sant Joan' in nm else 1), cap_style='flat')); continue
        car.append(g.buffer(w / 2, cap_style='round', quad_segs=6))
        if c != 'service': lines.append((g, w, c, bool(r['oneway'][i]), nm))
    return shapely.unary_union(car), shapely.unary_union(bike), lines


def gate_polys():
    """Placa de Tetuan: the paved landing around the metro stairs (the road is narrower there) and the last metres of the bike lane, straight ahead"""
    P = lambda q: shapely.Polygon([fp.uv(*x) for x in q]); land = P([(549.8, -5.4), (549.8, 5.0), (552.4, 7.2), (558.4, 10.5), (563, 10.5), (563, -11.5), (558.6, -11.5), (552.4, -7.6)]).buffer(-.9).buffer(.9).buffer(.6).buffer(-.6); mid = lambda u: -.5 - 1.6 * (u - 41) / 518
    return land, P([(514, mid(514) - 1.8), (514, mid(514) + 1.8), (552, mid(552) + 1.8), (552, mid(552) - 1.8)]), P([(514, -30), (514, 30), (563, 30), (563, -30)])


def paving(C):
    G = ground_mats(); Z = shapely.unary_union(hero.ZONES); car, bike, lines = road_polys(); a = rasters.load('areas'); ar = {k: [] for k in range(1, 9)}
    for i, rr in rasters.polys(a):
        if (rr[0].min(0) < (900, 1200)).all() and (rr[0].max(0) > (-600, -1000)).all():
            g = shapely.Polygon(rr[0].astype(float)).buffer(0)
            if g.intersects(Z): ar[int(a['kind'][i])].append(g)
    U_ = {k: shapely.unary_union(v) if v else shapely.Polygon() for k, v in ar.items()}; water = U_[7]; car = car.intersection(Z.buffer(8)); bike = bike.intersection(Z).difference(car.buffer(.25)); mb = MB(); holes = shapely.unary_union(__import__('camera').openings()); car, bike = car.difference(holes), bike.difference(holes); raised = Z.difference(car).difference(bike).difference(water).difference(holes).simplify(.02); keep_ = car, bike, raised
    land, lane, sq = gate_polys(); isle = raised.union(bike).buffer(.01).intersection(sq).difference(car); car = car.difference(land); lane = lane.intersection(isle); bike = bike.difference(sq).union(lane); raised = raised.union(isle).union(land).difference(lane).difference(holes).buffer(0)
    prom = shapely.Polygon([fp.uv(-318, -25.5), fp.uv(-318, 27), fp.uv(34, 27), fp.uv(34, -25.5)]); sau = prom.difference(shapely.Polygon([fp.uv(-330, -9), fp.uv(-330, 9), fp.uv(40, 9), fp.uv(40, -9)])).intersection(raised); core = prom.intersection(raised).difference(sau)
    park = shapely.unary_union([U_[1], U_[2]]).difference(prom).intersection(raised); play = U_[4].intersection(raised).difference(prom); park = park.difference(play); plz = U_[3].difference(prom).intersection(raised).difference(park).difference(play)
    beds = []   # planted strips under the trees of Passeig de Sant Joan
    for s, v0, v1 in ((1, 10.2, 15.4), (-1, -18.6, -13.2)):
        for u0 in np.arange(84, 520, 23.0):
            if not any(abs(u0 + 7 - c) < 24 for c in CROSS_U) and not any(s == q[0] and u0 < q[2] + 2 and u0 + 13 > q[1] - 2 for q in TERR) and rng.random() < .75: beds.append(shapely.Polygon([fp.uv(u0, v0), fp.uv(u0, v1), fp.uv(u0 + 13, v1), fp.uv(u0 + 13, v0)]).buffer(-.5).buffer(.5))
    beds = shapely.unary_union(beds).intersection(raised); rest = raised.difference(shapely.unary_union([park, play, plz, sau, core, beds]))
    k = .32; kerb = raised.intersection(car.buffer(k)); tri_poly(mb, car, .02, ASPH); tri_poly(mb, bike, .03, BIKE)
    for g, m, z in ((rest, PANOT, KERB), (core, SLAB, KERB), (sau, SAULO, KERB - .01), (plz, SLAB, KERB), (play, SAULO, KERB), (park, GRASS, KERB), (beds, GRASS, KERB + .05)): tri_poly(mb, g.difference(kerb), z, m)
    tri_poly(mb, kerb, KERB + .012, KERBM); skirt(mb, raised, -.02, KERB + .012, KERBM); rim = water.buffer(.7).difference(water).intersection(Z); tri_poly(mb, rim, KERB + .20, KERBM); skirt(mb, rim, -1.4, KERB + .20, KERBM); tri_poly(mb, water.intersection(Z), -.16, POND)
    # painted markings
    pm = MB(); st = lambda c, d, l, w: shapely.Polygon([c + d * l / 2 + np.array([-d[1], d[0]]) * w / 2, c - d * l / 2 + np.array([-d[1], d[0]]) * w / 2, c - d * l / 2 - np.array([-d[1], d[0]]) * w / 2, c + d * l / 2 - np.array([-d[1], d[0]]) * w / 2]); P = []; cross = rasters.load('points')['crossing'].astype(float); cross = cross[shapely.contains_xy(Z.buffer(5), cross[:, 0], cross[:, 1])]; L = shapely.STRtree([g for g, *_ in lines]); done = []
    for c in cross:
        j = L.query_nearest(shapely.Point(c))[0]; g, w, cl, ow, nm = lines[j]
        if g.distance(shapely.Point(c)) > 3 or any(np.hypot(*(c - q)) < 5 for q in done): continue
        done.append(c); s = g.project(shapely.Point(c)); q0 = np.array(g.interpolate(max(s - 1, 0)).coords[0]); q1 = np.array(g.interpolate(min(s + 1, g.length)).coords[0]); d = (q1 - q0) / max(np.hypot(*(q1 - q0)), 1e-6); n = np.array([-d[1], d[0]])
        if np.hypot(*(c - fp.uv(550, 0))) < 5:   # in front of the metro stairs: one wide zebra, the stop line well before it
            P += [st(fp.uv(u, .1), fp.V, 9.0, .5) for u in np.arange(544.4, 549.7, 1.0)] + [st(fp.uv(547.2, -7.0), fp.U, 6.6, .4)]; continue
        for o in np.arange(-w / 2 + .5, w / 2 - .2, 1.0): P.append(st(c + n * o, d, 4.0, .5))
        for s_ in ((-1,) if ow else (-1, 1)): P.append(st(c + d * s_ * 3.7 + (n * 0 if ow else -n * s_ * w / 4), n, w * (.94 if ow else .46), .4))
    zeb = [np.array(c) for c in done]
    for g, w, cl, ow, nm in lines:
        n_ = 2 if w < 8 else 3 if w < 10 else 4
        for k_ in range(1, n_):
            o = -w / 2 + w * k_ / n_
            for s in np.arange(2, g.length - 2, 5.5):
                q0 = np.array(g.interpolate(s).coords[0]); q1 = np.array(g.interpolate(s + 1.8).coords[0]); d = (q1 - q0) / 1.8; c = (q0 + q1) / 2 + np.array([-d[1], d[0]]) * o
                if all(np.hypot(*(c - z)) > 6.5 for z in zeb): P.append(st(c, d, 1.9, .12))
    for u in np.arange(46, 543, 3.0): P.append(st(fp.uv(u, -.5 - 1.6 * (u - 41) / 518), fp.U, 1.3, .10))
    mk = shapely.unary_union([q for q in P if Z.contains(q.centroid)]); tri_poly(pm, mk.intersection(shapely.unary_union([car.buffer(-.15), bike])), .036, PAINT)
    # speed limit 30 and bicycle symbols on the lanes
    v_, f_ = text_mesh('30', 2.6, 0); [pm.add((v_[:, [0, 2, 1]] * (1, 1, 0) + (0, 0, .037), [q]), PAINT, T(*fp.uv(u, v), 0) @ R('z', a)) for u, v, a in ((100, 2.3, YAW_U - pi / 2), (232, 2.3, YAW_U - pi / 2), (232, 5.4, YAW_U - pi / 2), (300, -8.4, YAW_U + pi / 2), (420, -5.4, YAW_U + pi / 2)) for q in f_]
    for u in np.arange(70, 540, 58):
        for r_, x in ((.42, -.62), (.42, .62)): t = np.linspace(0, 2 * pi, 17)[:-1]; o = np.c_[np.cos(t) * r_, np.sin(t) * r_ * 1.5]; i = o * .72; M = T(*fp.uv(u, -.2), .038) @ R('z', YAW_U); k_ = np.arange(16); pm.add((np.c_[np.r_[o, i] + (x * 1.5, .8), np.zeros(32)], np.stack([k_, (k_ + 1) % 16, (k_ + 1) % 16 + 16, k_ + 16], -1)), PAINT, M)
    for s in (-3.25, .75):   # granite separators of the bike lane
        for u in np.arange(50, 540, 2.4):
            if all(abs(u - c) > 11 for c in CROSS_U): pm.add(box(1.5, .24, .13, (0, 0, .09)), KERBM, T(*fp.uv(u, s - .75 * (u - 41) / 518), 0) @ R('z', YAW_U))
    mb.obj('Hero Paving', G, C); pm.obj('Road Markings', G, C); print('paving faces', mb.faces, pm.faces, 'crossings', len(done)); np.save(f'{CACHE}/crossings.npy', np.array(done)); car, bike, raised = keep_; return car, bike, raised, lines, done, water


# ---------------------------------------------------------------------------------------------------- trees
def plane_tree(seed, H=12.0, leaves=11000, leaf=1.0, limbs=None):
    r = np.random.default_rng(seed); mb = MB(); tips = []
    def grow(p, d, L, rad, lev):
        n = 5; pts = [p]; dd = d.copy()
        for i in range(n): dd = dd + r.normal(0, .13 + .05 * lev, 3) + (0, 0, .05 * lev); dd /= np.linalg.norm(dd); pts.append(pts[-1] + dd * L / n)
        rr = np.linspace(rad, rad * .62, n + 1); limbs.append((lev, np.array(pts), rr)) if limbs is not None else None; mb.add(tube(pts, rr, 8 if lev < 2 else 5 if lev < 3 else 4, caps=False), 0, smooth=True)
        if lev >= 2: tips.extend(pts[2:])
        if lev == 4: return
        for k in range((4, 3, 3, 2)[lev] + (r.random() < .4)):
            a = r.uniform(0, 2 * pi); t = np.cross(dd, [math.cos(a), math.sin(a), .3]); t /= np.linalg.norm(t); s = r.uniform(.5, 1.0) if lev else 1.0; q = pts[max(1, int(round(n * s)))]; w = (.62, .72, .8, .9)[lev]; nd = dd * (1 - w * .6) + t * w; nd /= np.linalg.norm(nd); grow(q, nd, L * r.uniform(.56, .80), rad * (.60 if lev else .55), lev + 1)
    grow(np.zeros(3) - (0, 0, .2), np.array([r.normal(0, .05), r.normal(0, .05), 1.0]), H * .33, .19, 0); tp = np.array(tips); n = leaves; c = tp[r.integers(0, len(tp), n)] + r.normal(0, .42, (n, 3)) * (1, 1, .8); c = c[c[:, 2] > H * .26]; n = len(c)
    a = r.uniform(0, 2 * pi, n); b = r.normal(0, .8, n); s = r.uniform(.075, .15, n) * leaf; lx = np.c_[np.cos(a), np.sin(a), np.zeros(n)]; ly = np.c_[-np.sin(a) * np.cos(b), np.cos(a) * np.cos(b), np.sin(b)]; V = np.stack([c - ly * s[:, None], c + lx * s[:, None] * .85 + ly * s[:, None] * .1, c + ly * s[:, None] * 1.15, c - lx * s[:, None] * .85 + ly * s[:, None] * .1], 1).reshape(-1, 3); mb.add((V, np.arange(4 * n).reshape(-1, 4)), 1); return mb


def palm(seed, H=9.0):
    r = np.random.default_rng(seed); mb = MB(); b = r.normal(0, .35, 2); z = np.linspace(-.2, H, 12); P = np.c_[b[0] * (z / H) ** 2, b[1] * (z / H) ** 2, z]; rad = np.interp(z, [-.2, .6, 1.5, H], [.34, .24, .19, .15]); mb.add(tube(P, rad, 10), 0, smooth=True); top = P[-1]
    for k in range(int(H * 6)): z_ = 1.0 + k / 6; q = np.array([np.interp(z_, z, P[:, 0]), np.interp(z_, z, P[:, 1]), z_]); mb.add(lathe([(np.interp(z_, z, rad) * 1.0, 0), (np.interp(z_, z, rad) * 1.12, .05), (np.interp(z_, z, rad), .09)], 9), 0, T(*q)) if z_ < H else None
    for k in range(38):
        a = k * 2.399; el = np.interp(k / 38, [0, .5, 1], [1.25, .45, -.75]) + r.normal(0, .08); L = r.uniform(2.1, 2.9); t = np.linspace(0, 1, 13); rr = L * t * np.cos(el) + .02; zz = L * t * np.sin(el) - 1.05 * t ** 2.2 * (1.15 + .3 * math.cos(el)); e = np.array([math.cos(a), math.sin(a), 0]); c = top + np.outer(rr, e) + np.c_[np.zeros(13), np.zeros(13), zz]; mb.add(tube(c, np.linspace(.028, .006, 13), 4, caps=False), 0); sd = np.array([-math.sin(a), math.cos(a), 0]); tt = np.linspace(.12, 1, 34)
        cc = np.c_[[np.interp(tt, t, c[:, j]) for j in range(3)]].T; ll = .62 * np.sin(np.clip(tt * 1.02, 0, 1) * pi) ** .55 + .10
        for s in (-1, 1): d = sd * s * .86 + e * .42 + np.array([0, 0, -.28]); tipv = cc + ll[:, None] * d - np.c_[np.zeros(34), np.zeros(34), .22 * ll]; w = e * .022; V = np.stack([cc - w, cc + w, tipv + w * .2, tipv - w * .2], 1).reshape(-1, 3); mb.add((V, np.arange(136).reshape(-1, 4)), 1 if k < 31 else 2)
    return mb


def leaf_mat(name, c1, c2, c3):
    def f(nt):
        r = nt.node('ShaderNodeNewGeometry').outputs['Random Per Island']; o = nt.attr('rnd', 'Fac', 'INSTANCER'); c = nt.ramp(nt.fract(nt.add(nt.mul(r, .85), nt.mul(o, .3))), [(0, c1), (.6, c2), (1, c3)]); d = nt.node('ShaderNodeBsdfDiffuse'); nt.put(d.inputs[0], c); t = nt.node('ShaderNodeBsdfTranslucent'); nt.put(t.inputs[0], nt.mix(.5, c, (.10, .14, .02))); g = nt.node('ShaderNodeBsdfAnisotropic'); g.inputs['Roughness'].default_value = .35; return nt.mixsh(.05, nt.mixsh(.42, d.outputs[0], t.outputs[0]), g.outputs[0])
    return mat(name, f)


def bark():
    def f(nt): p = nt.node('ShaderNodeTexCoord').outputs['Object']; v = nt.voronoi(nt.vmath('MULTIPLY', p, (1, 1, .45)), 7.0, out='Color'); c = nt.ramp(nt.sep(v)[0], [(0, (.20, .175, .13)), (.35, (.34, .32, .24)), (.6, (.12, .105, .08)), (.85, (.27, .27, .19))], 'CONSTANT'); return nt.bsdf(c, .9, normal=nt.bump(nt.noise(p, 9, 4, .7), .5, .02))
    return mat('Plane Bark', f)


def trees(C, car, water):
    lib = lib_coll('LIB trees'); bk = bark(); lf = leaf_mat('Plane Leaves', (.045, .085, .016), (.10, .13, .025), (.24, .17, .03)); pf = leaf_mat('Palm Leaves', (.022, .060, .012), (.05, .10, .02), (.08, .12, .03)); dead = mat('Palm Dead', color=(.22, .14, .07), rough=.9); pb = mat('Palm Bark', lambda nt: nt.bsdf(nt.mix(nt.noise(nt.node('ShaderNodeTexCoord').outputs['Object'], 8, 4), (.11, .085, .06), (.26, .20, .14)), .95))
    for k in range(5): lib_obj(lib, f't{k}plane', plane_tree(20 + k, (11.5, 12.5, 10.5, 13.0, 9.0)[k], (12000, 13000, 10500, 13500, 8500)[k]), [bk, lf])
    for k in range(3): lib_obj(lib, f't{5 + k}palm', palm(40 + k, (8.2, 9.6, 7.2)[k]), [pb, pf, dead])
    p = rasters.load('points')['trees'].astype(float); Z = shapely.unary_union(hero.ZONES); p = p[shapely.contains_xy(Z, p[:, 0], p[:, 1])]; bl = shapely.unary_union([car.buffer(.4), water.buffer(.8)]); p = p[~shapely.contains_xy(bl, p[:, 0], p[:, 1])]; u, v = fp.to_uv(p); keep = ~((np.abs(v) < 8.5) & (u < 40) & (u > -345)) & ~((u > 540) & (u < 590) & (np.abs(v + 2) < 7))
    # keep the sight line across the pond towards the Nativity facade open
    ax = fp.SF - np.array([-160., 972.]); L = np.hypot(*ax); ax /= L; q = p - np.array([-160., 972.]); al = q @ ax; pe = np.abs(q @ np.array([-ax[1], ax[0]])); keep &= ~((al > -10) & (al < 108) & (pe < 7 + .10 * np.clip(al, 0, 200))); p, u, v = p[keep], u[keep], v[keep]; n = len(p)
    pal = (u < -15) & (u > -345) & (np.abs(np.abs(v) - 19) < 7.5); idx = np.where(pal, 5 + rng.integers(0, 3, n), rng.integers(0, 5, n)); scatter('Hero Trees', lib, np.c_[p, np.full(n, KERB)], idx, rng.uniform(0, 6.28, n), rng.uniform(.80, 1.10, n), C, rnd=rng.random(n)); print('hero trees', n, 'palms', pal.sum()); return p


# ---------------------------------------------------------------------------------------------------- lamps
def street_lights(C, car):
    lib = lib_coll('LIB lamps'); ir = mat('Lamp Iron', color=(.045, .055, .05), rough=.45, metal=.6); led = emat('Lamp LED', (1.0, .80, .56), 160.0, False); opal = emat('Lamp Opal', (1.0, .74, .45), 26.0, False); stn = mat('Hero Stone')
    a = MB(); a.add(lathe([(.16, 0), (.16, .9), (.10, 1.0), (.085, 5), (.06, 9.6)], 12), 0, smooth=True)   # boulevard mast with two arms
    for s, z, r in ((1, 9.3, 2.0), (-1, 5.2, 1.1)): a.add(tube([(0, 0, z - .5), (s * r * .5, 0, z - .06), (s * r, 0, z)], .035, 6), 0, smooth=True); a.add(box(.78, .30, .10, (s * (r + .28), 0, z + .01)), 0); a.add(box(.62, .22, .02, (s * (r + .28), 0, z - .055)), 1)
    lib_obj(lib, 'l0mast', a, [ir, led]); b = MB()   # ornate Modernista lamp of Passeig de Lluis Companys
    b.add(lathe([(.62, 0), (.62, .25), (.48, .32), (.44, 1.15), (.56, 1.3), (.56, 1.42), (.30, 1.5)], 8), 2); b.add(lathe([(.17, 1.45), (.13, 1.7), (.19, 1.85), (.09, 2.1), (.075, 5.6), (.15, 5.75), (.06, 5.95), (.05, 6.7), (.10, 6.8), (.01, 7.1)], 14), 0, smooth=True)
    for k in range(4):
        q = k * pi / 2; e = np.array([math.cos(q), math.sin(q), 0]); t = np.linspace(0, 1, 14); c = np.outer(.08 + 1.0 * t, e) + np.c_[np.zeros(14), np.zeros(14), 5.0 + .85 * np.sin(t * pi * .8)]; b.add(tube(c, .028, 6), 0, smooth=True); s = np.linspace(0, 4.4 * pi / 2, 18); b.add(tube(np.outer(.52 + .20 * np.cos(s) * (1 - s / 9), e) + np.c_[np.zeros(18), np.zeros(18), 5.25 + .20 * np.sin(s) * (1 - s / 9)], .014, 5), 0, smooth=True); m = T(*(c[-1])); b.add(sphere(.19, 14, 10, (0, 0, -.20), 1.15), 1, m, smooth=True); b.add(lathe([(.02, .06), (.17, -.02), (.16, -.07)], 12), 0, m)
    b.add(sphere(.20, 14, 10, (0, 0, 7.05), 1.15), 1, smooth=True); lib_obj(lib, 'l1falques', b, [ir, opal, stn]); c = MB(); c.add(lathe([(.14, 0), (.14, .4), (.06, .5), (.05, 3.7), (.10, 3.8)], 10), 0, smooth=True); c.add(lathe([(.11, 3.8), (.19, 4.3)], 6), 1); c.add(lathe([(.24, 4.3), (.10, 4.5), (.02, 4.62)], 6), 0); lib_obj(lib, 'l2lantern', c, [ir, opal])
    pos, idx, yaw, tr = [], [], [], rasters.load('points')['trees'].astype(float); LK = []
    def spot(p, pw, k, ang=2.5): LK.append((p, pw, k, ang))
    def glow(p, pw, k): LK.append((p, pw, k, 0))
    for u in np.arange(62, 540, 27.0):   # Passeig de Sant Joan
        for v, s, du in ((8.05, 1, 0), (-11.0, -1, 13.5)):
            u_ = u + du
            if any(abs(u_ - c) < 7.5 for c in CROSS_U) or u_ > 541: continue
            if s < 0 and u_ < 80: v = v - LAMP_SHIFT     # the lane bends to the left here
            P = UVW(u_, v, KERB); pos.append(P); idx.append(0); yaw.append(YAW_V + (pi if s > 0 else 0)); spot(UVW(u_, v - s * 2.25, 9.3), 2500, 3600); glow(UVW(u_, v + s * 1.35, 4.95), 800, 3000)
    for u in np.arange(-312, 24, 24.0):  # promenade
        for v in (-11.2, 11.8): P = UVW(u + (0 if v < 0 else 12), v, KERB); pos.append(P); idx.append(1); yaw.append(YAW_U + pi / 4); glow(P + (0, 0, 5.35), 1100, 2750)
        for v, s in ((-34.4, -1), (36.4, 1)): pos.append(UVW(u + 6, v, KERB)); idx.append(0); yaw.append(YAW_V + (0 if s > 0 else pi)); spot(UVW(u + 6, v + s * 2.2, 9.3), 1700, 3000)
    # everything else inside the hero zones uses the generic lamp positions
    L = np.load(f'{CACHE}/lamps.npy'); Z = shapely.unary_union(hero.ZONES).buffer(-14); L = L[shapely.contains_xy(Z, L[:, 0], L[:, 1])]; u, v = fp.to_uv(L[:, :2]); L = L[~((u > 40) & (u < 548) & (np.abs(v + 1.5) < 17)) & ~((u > -345) & (u < 40) & (v > -50) & (v < 50))]; kept = []
    for q in L:
        if any(np.hypot(q[0] - k[0], q[1] - k[1]) < 13 for k in kept) or np.hypot(*(q[:2] - fp.SF)) < 44: continue
        if shapely.contains_xy(car, q[0], q[1]): continue
        kept.append(q); low = q[2] < 7; pos.append((q[0], q[1], KERB)); idx.append(2 if low else 0); g = np.array([q[0], q[1]]); near = shapely.ops.nearest_points(car, shapely.Point(g))[0]; d = np.array([near.x, near.y]) - g; a_ = math.atan2(d[1], d[0]); yaw.append(a_); e = np.array([math.cos(a_), math.sin(a_)])
        if low: glow(np.array([q[0], q[1], 4.05]), 480, 2850)
        else: spot(np.array([*(g + e * 2.25), 9.3]), 2000, 3200 if q[4] > 2600 else 2700); glow(np.array([*(g - e * 1.35), 4.95]), 520, 3000)
    # lanterns around the pond of Placa de Gaudi and along the way from the metro
    w = max((shapely.Polygon(q[0]).buffer(0) for i, q in rasters.polys(rasters.load('areas')) if rasters.load('areas')['kind'][i] == 7 and np.hypot(q[0][0][0] - fp.POND[0], q[0][0][1] - fp.POND[1]) < 60), key=lambda g: g.area); ring = w.buffer(5.2).simplify(.5).exterior; import camera; tr = camera.T_(); lowp = tr['pos'][(tr['t'] > camera.at(74.2)) & (tr['t'] < camera.at(84)), :2]
    for d in np.arange(6, ring.length, 15.5):
        p = np.array(ring.interpolate(d).coords[0]); mv = np.hypot(*(lowp - p).T).min()
        if mv < 2.0 or any(np.hypot(p[0] - k[0], p[1] - k[1]) < 7 for k in kept) or shapely.contains_xy(car, *p): continue
        kept.append((p[0], p[1])); pos.append((p[0], p[1], KERB)); idx.append(2); yaw.append(0.0); glow(np.array([p[0], p[1], 4.05]), 620, 2750)
    q = tr['pos'][(tr['t'] > 12) & (tr['t'] < 101)]; q = q[q[:, 2] > 0]; H, R_ = np.array([10.2, 7.8, 5.2]), np.array([1.5, 1.9, 1.1]); near = [np.hypot(*(q[q[:, 2] < H[i], :2] - p[:2]).T).min() < R_[i] for p, i in zip(pos, idx)]     # nothing may stand in the flight path
    gone = np.array([p[:2] for p, n in zip(pos, near) if n]).reshape(-1, 2); LK = [l for l in LK if not len(gone) or np.hypot(*(gone - np.asarray(l[0])[:2]).T).min() > 2.6]; pos, idx, yaw = [[x for x, n in zip(L_, near) if not n] for L_ in (pos, idx, yaw)]; print('lamps in the way of the flight', len(gone))
    scatter('Street Lamps', lib, pos, np.array(idx), np.array(yaw), 1.0, C)
    for k, (p, pw, kv, ang) in enumerate(LK): light(f'Lamp Light {k:03d}', 'SPOT', p, pw, kelvin(kv), .16, C, (0, 0, 0), spot_size=ang, spot_blend=.55) if ang else light(f'Lamp Glow {k:03d}', 'POINT', p, pw, kelvin(kv), .22, C)
    print('street lamps', len(pos), 'lights', len(LK)); return np.array([p[:2] for p in pos])


# ---------------------------------------------------------------------------------------------------- furniture
FM, FW, FG, FL, FR, FY, FB, FGR, FBR, FCL, FSC, FAD, RED, AMB, GRN, FST, FPL, FBU, FLV, FBL = range(20)


def furn_mats():
    import metro; ad = metro.poster(lambda nt: nt.xyz(nt.attr('rnd', 'Fac', 'INSTANCER'), nt.math('FLOOR', nt.sep(nt.node('ShaderNodeTexCoord').outputs['Object'])[0]), 0), 2.6)
    def sig(ph, col):   # traffic lights: 60 s cycle shared with traffic.py; group 0 = boulevard, 1 = cross streets
        def f(nt):
            v = nt.node('ShaderNodeValue'); d = v.outputs[0].driver_add('default_value').driver; d.type = 'SCRIPTED'; d.expression = 'frame'; t = nt.div(nt.sub(v.outputs[0], 1.0), 24.0); go = nt.mul(nt.gt(t, nt.attr('tg', 'Fac', 'INSTANCER')), nt.lt(t, nt.attr('tr', 'Fac', 'INSTANCER'))); inv = nt.attr('inv', 'Fac', 'INSTANCER'); g_ = nt.math('ABSOLUTE', nt.sub(go, inv)); on = dict(red=nt.inv(g_), green=g_, amber=0.0)[ph];             return nt.emission(nt.mix(on, (.012, .012, .012), col), nt.add(nt.mul(on, 34.0), .4))
        return mat(f'Signal {ph}', f)
    can = lambda nt: nt.bsdf(nt.ramp(nt.attr('rnd', 'Fac', 'INSTANCER'), [(0, (.62, .56, .44)), (.4, (.50, .09, .05)), (.6, (.10, .20, .14)), (.8, (.70, .66, .58))], 'CONSTANT'), .85)
    return [mat('Furn Metal', color=(.06, .065, .07), rough=.42, metal=.6), mat('Furn Wood', lambda nt: nt.bsdf(nt.mix(nt.noise(nt.vmath('MULTIPLY', nt.node('ShaderNodeTexCoord').outputs['Object'], (3, 40, 40)), 1, 3), (.13, .065, .03), (.30, .17, .08)), .5)), glass_mat(), emat('Candle', (1.0, .56, .18), 14, False), mat('Paint Red', color=(.42, .025, .02), rough=.35, coat=.4), mat('Paint Yellow', color=(.62, .42, .02), rough=.45), mat('Paint Blue', color=(.03, .10, .36), rough=.45), mat('Paint Green', color=(.03, .20, .07), rough=.45), mat('Paint Brown', color=(.20, .11, .05), rough=.5), mat('Cloth White', color=(.70, .68, .62), rough=.9), mat('Terrace Canopy', can), mat('Ad Panel', ad), sig('red', (1.0, .02, .01)), sig('amber', (1.0, .35, .01)), sig('green', (.03, 1.0, .32)), mat('Furn Steel', color=(.55, .55, .55), rough=.35, metal=.8), mat('Furn Plastic', color=(.10, .10, .11), rough=.5), emat('String Bulb', (1.0, .62, .26), 30, False), mat('Planter Leaves', lambda nt: nt.bsdf(nt.mix(nt.node('ShaderNodeNewGeometry').outputs['Random Per Island'], (.020, .050, .014), (.075, .115, .030)), .55, spec=.3)), mat('Blossoms', lambda nt: nt.bsdf(nt.ramp(nt.fract(nt.add(nt.attr('rnd', 'Fac', 'INSTANCER'), nt.mul(nt.node('ShaderNodeNewGeometry').outputs['Random Per Island'], .22))), [(0, (.62, .02, .03)), (.35, (.70, .10, .28)), (.65, (.72, .66, .58)), (.85, (.66, .28, .03))], 'CONSTANT'), .6))]


def furniture_lib():
    lib = lib_coll('LIB furniture'); M = furn_mats(); names = []
    def reg(n, mb): lib_obj(lib, f'g{len(names):02d}_{n}', mb, M); names.append(n)
    m = MB(); [m.add(box(1.8, .10, .035, (0, -.20 + .13 * i, .44)), FW) for i in range(4)]; [m.add(box(1.8, .035, .10, (0, -.30 - .04 * i, .58 + .14 * i)), FW) for i in range(3)]; [m.add(tube([(x, .26, 0), (x, .20, .40), (x, -.24, .42), (x, -.40, .92)], .024, 5), FM) or m.add(cyl((x, -.22, .42), (x, -.34, 0), .022, n=5), FM) for x in (-.7, .7)]; reg('bench', m)
    m = MB(); m.add(lathe([(.17, .28), (.21, .92), (.22, .95)], 14), FPL, smooth=True); m.add(cyl((0, 0, .28), (0, 0, .29), .17, n=14), FPL); [m.add(cyl((s * .24, 0, 0), (s * .24, 0, .98), .02, n=6), FM) for s in (-1, 1)]; reg('bin', m)
    # signal head with visor, facing +x (towards oncoming drivers)
    def head(m, z, x=0.0): m.add(box(.22, .30, .92, (x, 0, z)), FPL); [m.add(cyl((x + .11, 0, z + dz), (x + .125, 0, z + dz), .095, n=14), c) for dz, c in ((.29, RED), (0, AMB), (-.29, GRN))]; [m.add(lathe([(.11, 0), (.11, .16)], 10, pi * .0, pi), FPL, T(x + .11, 0, z + dz) @ R('y', pi / 2) @ R('z', 0)) for dz in (.29, 0, -.29)]
    m = MB(); m.add(cyl((0, 0, 0), (0, 0, 3.6), .06, .05, 10), FM); head(m, 3.0, .12); head(m, 1.9, .10); m.add(box(.16, .24, .5, (0, .16, 2.4)), FPL); m.add(cyl((-.02, .285, 2.52), (-.02, .29, 2.52), .07, n=10), RED); reg('signal', m)
    # bus shelter 4.2 m with lit poster
    m = MB(); [m.add(box(.08, .08, 2.5, (x, y, 1.25)), FST) for x in (-2, 2) for y in (-.6, .1)]; m.add(box(4.4, 1.7, .10, (0, 0, 2.55)), FM); m.add(box(4.2, .02, 1.8, (0, -.62, 1.25)), FG); m.add(box(2.2, .36, .05, (-.4, -.35, .46)), FW); m.add(box(.16, 1.25, 1.95, (2.05, -.02, 1.2)), FM); [m.add(box(.01, 1.08, 1.72, (2.05 + s * .087, -.02, 1.22)), FAD) for s in (-1, 1)]; m.add(box(3.8, .10, .03, (0, -.1, 2.485)), FBU); m.add(box(.05, .05, 3.0, (-2.4, .5, 1.5)), FM); m.add(box(.5, .06, .5, (-2.4, .5, 2.75)), FR); reg('shelter', m)
    # Bicing dock with bike
    def bike(m, body=FR, M_=None):
        for x in (-.52, .52): t = np.linspace(0, 2 * pi, 21)[:-1]; m.add(tube(np.c_[np.cos(t) * .33 + x, np.zeros(20), np.sin(t) * .33 + .34], .022, 5, close=True), FPL, M_, smooth=True); [m.add(cyl((x, 0, .34), (x + math.cos(q) * .32, 0, .34 + math.sin(q) * .32), .004, n=3, caps=False), FST, M_) for q in np.arange(10) * pi / 5]; m.add(lathe([(.36, -.03), (.375, 0), (.36, .03)], 14, .5, 2.4), body, M_ if False else (np.eye(4) if M_ is None else M_) @ T(x, 0, .34) @ R('x', pi / 2))
        for a, b, r_ in (((-.52, 0, .34), (-.05, 0, .30), .025), ((-.05, 0, .30), (.36, 0, .72), .035), ((-.05, 0, .30), (-.20, 0, .82), .025), ((-.52, 0, .34), (-.18, 0, .74), .016), ((.52, 0, .34), (.32, 0, 1.0), .024)): m.add(cyl(a, b, r_, n=7), body, M_, smooth=True)
        m.add(box(.26, .16, .06, (-.21, 0, .87)), FPL, M_); m.add(cyl((.30, -.28, 1.05), (.30, .28, 1.05), .014, n=6), FPL, M_); m.add(box(.26, .30, .20, (.52, 0, .90)), FPL, M_)
    m = MB(); bike(m); m.add(box(.34, .20, .85, (.86, 0, .42)), FST); reg('bicing', m); m = MB(); bike(m, FPL); reg('bicycle', m)
    for c, n in ((FY, 'yellow'), (FB, 'blue'), (FGR, 'green'), (FBR, 'brown'), (FPL, 'grey')):   # recycling containers
        m = MB(); m.add(loft([[(-.9, -.62, .1), (.9, -.62, .1), (.9, .62, .1), (-.9, .62, .1)], [(-.95, -.7, 1.1), (.95, -.7, 1.1), (.95, .7, 1.1), (-.95, .7, 1.1)], [(-.93, -.55, 1.55), (.93, -.55, 1.55), (.93, .55, 1.55), (-.93, .55, 1.55)]]), FPL if c != FPL else FST); m.add(box(1.86, 1.05, .10, (0, 0, 1.58)), c); m.add(box(1.0, .06, .7, (0, .68, .75)), c); reg('cont_' + n, m)
    # terrace set: table, candle, four chairs
    m = MB(); m.add(cyl((0, 0, .72), (0, 0, .745), .36, n=20), FST); m.add(cyl((0, 0, 0), (0, 0, .72), .03, n=8), FM); m.add(lathe([(.24, 0), (.20, .03)], 14), FM); m.add(cyl((.05, .06, .745), (.05, .06, .83), .035, n=8), FL); [m.add(lathe([(.03, 0), (.035, .10), (.028, .12)], 8), FG, T(x, y, .745)) for x, y in ((-.16, .1), (.14, -.14), (-.05, -.18))]; m.add(cyl((-.12, -.02, .745), (-.12, -.02, .76), .10, n=12), FCL)
    for k in range(4): M_ = R('z', k * pi / 2 + pi / 4) @ T(.72, 0, 0); m.add(box(.40, .40, .03, (0, 0, .45)), FPL if k % 2 else FM, M_); m.add(box(.03, .40, .40, (.20, 0, .68)), FPL if k % 2 else FM, M_); [m.add(cyl((x, y, 0), (x * .9, y * .9, .45), .012, n=5), FM, M_) for x in (-.18, .18) for y in (-.18, .18)]
    reg('table', m); m = MB(); m.add(cyl((0, 0, 0), (0, 0, 2.75), .03, n=8), FM); a = np.arange(9) * pi / 4; m.add((np.r_[[[0, 0, 2.95]], np.c_[np.cos(a[:8]) * 1.7, np.sin(a[:8]) * 1.7, np.full(8, 2.35)], np.c_[np.cos(a[:8]) * 1.7, np.sin(a[:8]) * 1.7, np.full(8, 2.15)]], [np.array([[0, i + 1, (i + 1) % 8 + 1] for i in range(8)]), np.array([[i + 1, i + 9, (i + 1) % 8 + 9, (i + 1) % 8 + 1] for i in range(8)])]), FSC); m.add(box(.55, .55, .10, (0, 0, .05)), FST); [m.add(sphere(.03, 6, 4, (math.cos(q) * r_, math.sin(q) * r_, 2.88 - r_ * .33)), FBU) for q in np.arange(8) * pi / 4 for r_ in (.5, .95, 1.4)]; reg('umbrella', m)
    m = MB(); m.add(box(1.5, .5, .55, (0, 0, .27)), FPL); r = np.random.default_rng(5); leaf = np.array([[0, 0, 0], [.055, .02, .12], [0, 0, .27], [-.055, -.02, .12]]); put_ = lambda q, k, i: m.add((q @ R('x', r.uniform(-1.1, 1.1))[:3, :3].T @ R('z', r.uniform(0, 6.3))[:3, :3].T * k + (r.uniform(-.70, .70), r.uniform(-.21, .21), r.uniform(.50, .66)), np.array([[0, 1, 2, 3]])), i); [put_(leaf, r.uniform(.7, 1.5), FLV) for _ in range(520)]
    [m.add(sphere(.026, 5, 3, (r.uniform(-.7, .7), r.uniform(-.24, .24), r.uniform(.72, .96))), FBL) for _ in range(46)]; reg('planter', m)
    m = MB(); m.add(cyl((0, 0, 0), (0, 0, .85), .06, .05, 10), FM); m.add(sphere(.07, 10, 6, (0, 0, .88)), FM); reg('bollard', m)
    # newsstand
    m = MB(); m.add(box(3.4, 2.2, 2.6, (0, 0, 1.3)), FGR); m.add(box(3.9, 2.8, .18, (0, 0, 2.7)), FM); m.add(box(3.0, .02, 1.5, (0, 1.12, 1.5)), FAD); [m.add(box(.28, .03, .36, (-1.3 + .36 * i, 1.18, .55 + .42 * j)), (FR, FY, FB, FCL, FGR)[(i * 3 + j) % 5]) for i in range(8) for j in range(4)]; m.add(box(3.2, .3, .04, (0, 1.2, 2.5)), FBU); reg('kiosk', m)
    m = MB(); m.add(lathe([(.42, 0), (.42, .3), (.26, .45), (.22, 1.0), (.34, 1.15), (.30, 1.3), (.08, 1.5)], 12), FM, smooth=True); m.add(cyl((0, .2, .85), (0, .34, .82), .025, n=6), FST); reg('fountain', m)
    # string light catenary, 6 m
    m = MB(); t = np.linspace(-3, 3, 25); z = 3.1 - .38 * (1 - (t / 3) ** 2); m.add(tube(np.c_[t, 0 * t, z], .006, 4), FPL); [m.add(sphere(.035, 6, 4, (x, 0, zz - .05)), FBU) for x, zz in zip(t[1::2], z[1::2])]; reg('string', m); return lib, names


def furniture(C, car, bike_, raised, tree_xy, crossings, lamps_xy, lines):
    lib, names = furniture_lib(); I = {n: i for i, n in enumerate(names)}; pos, idx, yaw, seats, taken = [], [], [], [], [tuple(t) for t in tree_xy] + [tuple(t) for t in lamps_xy]; blocked = shapely.unary_union([car.buffer(.35), bike_.buffer(.4)])
    import camera; tr = camera.T_(); lowp = tr['pos'][(tr['pos'][:, 2] < 5) & ((tr['t'] < camera.at(57.5)) | (tr['t'] > camera.at(74.5)))][::3, :2]; exits = shapely.unary_union([o.buffer(1.6) for o in camera.openings()])
    def put(n, p, a, rad=.8, force=False):
        p = np.asarray(p, float)
        if n != 'string' and (np.hypot(*(lowp - p).T).min() < 1.3 + (rad if rad > 1 else 0) or shapely.contains_xy(exits, *p)): return False     # keep the flight path and the metro exits clear
        if not force and (shapely.contains_xy(blocked, *p) or any((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 < (rad + .35) ** 2 for q in taken)): return False
        pos.append((*p, KERB)); idx.append(I[n]); yaw.append(a); taken.append(tuple(p)) if rad else None; return True
    X = CROSS_U; free = lambda u: all(abs(u - c) > 17 for c in X)
    for s, a, b in TERR:   # terraces with umbrellas, string lights and planters
        v0 = 11.8 if s > 0 else -15.4
        for u in np.arange(a, b, 2.9):
            for w in (-1.45, 1.45):
                ang = rng.uniform(0, pi / 2); p = fp.uv(u + rng.normal(0, .12), v0 + w + rng.normal(0, .1))
                if put('table', p, ang, 1.05):
                    seats.append((*p, ang))
                    if rng.random() < .55: put('umbrella', p + (.02, .02), 0, 0, True)
        for u in np.arange(a - 1.6, b, 3.4): put('planter', fp.uv(u, v0 + s * 3.2), YAW_U, .5)
        for u in np.arange(a + 2, b, 6.0): [put('string', fp.uv(u, v0 + w), YAW_U, 0, True) for w in (-2.8, 0, 2.8)]
    for u in np.arange(66, 536, 7.4):
        if not free(u): continue
        for v, a in ((9.4, YAW_U), (-12.4, YAW_U + pi), (16.8, YAW_U + pi), (-19.8, YAW_U)):
            if rng.random() < .36: put('bench', fp.uv(u + rng.uniform(-1, 1), v), a, 1.1)
            elif rng.random() < .16: put('bin', fp.uv(u, v), a, .4)
    for u0, v, a in ((150, 9.3, YAW_V), (430, -12.2, YAW_V + pi)): [put('bicing', fp.uv(u0 + .72 * k, v), a, .1, True) for k in range(20)]
    for u0, v in ((206, -12.3), (300, 9.2), (474, 9.2)): [put('cont_' + n, fp.uv(u0 + 2.1 * k, v), YAW_U + (pi if v > 0 else 0), .3, True) for k, n in enumerate(('grey', 'yellow', 'blue', 'green', 'brown'))]
    [put('shelter', fp.uv(u, v), a, 2.2, True) for u, v, a in ((262, 9.6, YAW_U + pi), (355, -12.6, YAW_U), (118, 9.6, YAW_U + pi), (492, -12.6, YAW_U))]; [put('kiosk', fp.uv(u, v), a, 2.4) for u, v, a in ((70, 14.5, YAW_U + pi), (438, 13.6, YAW_U + pi), (-40, 22, YAW_U))]; [put('fountain', fp.uv(u, v), 0, .6) for u, v in ((172, 15.5), (336, -16.5), (-150, -14), (-60, 15))]
    for u in np.arange(-310, 20, 11.0):   # promenade benches, back to back along both sides
        for v, a in ((-13.6, YAW_U + pi), (14.3, YAW_U)): put('bench', fp.uv(u + rng.uniform(-1, 1), v), a, 1.1) if rng.random() < .8 else put('bin', fp.uv(u, v), a, .4)
    pb = rasters.load('points')['bench'].astype(float); Z = hero.SAGRADA; pb = pb[shapely.contains_xy(Z, pb[:, 0], pb[:, 1])]; pc = fp.POND; [put('bench', q, math.atan2(*(pc - q)[::-1]) - pi / 2, .9) for q in pb]
    # traffic signals at the crossings
    LT = shapely.STRtree([l[0] for l in lines]); inner = raised.buffer(-.55); phase = {}; import traffic; WN = traffic.windows()
    for c in crossings:   # heads stand at the kerb just behind the stop line and face the oncoming drivers
        g, w, cl, ow, nm = lines[LT.query_nearest(shapely.Point(c))[0]]; s = g.project(shapely.Point(c)); q0 = np.array(g.interpolate(max(s - 1, 0)).coords[0]); q1 = np.array(g.interpolate(min(s + 1, g.length)).coords[0]); d = (q1 - q0) / max(np.hypot(*(q1 - q0)), 1e-6)
        for sd in ((1, -1) if ow else (1,)):
            for e in ((d,) if ow else (d, -d)):
                p = c - e * 2.6 + sd * np.array([e[1], -e[0]]) * (w / 2 + .6)
                if not shapely.contains_xy(inner, *p): h = shapely.ops.nearest_points(inner, shapely.Point(p))[0]; p = np.array([h.x, h.y]) if h.distance(shapely.Point(p)) < 2.5 else None
                if p is not None and put('signal', p, math.atan2(-e[1], -e[0]), .3, True):
                    cc = [q for q in traffic.CROSS if abs(fp.to_uv(p)[0] - q) < 30 and abs(fp.to_uv(p)[1]) < 45]; own = 'Sant Joan' in nm or 'Companys' in nm; phase[len(pos) - 1] = (*WN[cc[0]], 0.0) if cc and own else (WN[cc[0]][0] - 4, WN[cc[0]][1] + 3, 1.0) if cc else (-99.0, 999.0, float(rng.random() < .5))
    for s, v in ((1, 7.75), (-1, -10.75)):   # rows of parked scooters are placed by vehicles.py; bollards guard the corners
        for c in X: [put('bollard', fp.uv(c + q, v), 0, .25) for q in (-9.5, -8, 8, 9.5)]
    ok = (tr['pos'][:, 2] < 5) & ((tr['t'] < camera.at(57.5)) | (tr['t'] > camera.at(74.5))); way = shapely.MultiLineString([tr['pos'][i:i + 2, :2] for i in np.where(ok[:-1] & ok[1:])[0]]); far = shapely.distance(way, shapely.points(np.array(pos)[:, :2])); keep = [i for i, d in enumerate(far) if d > .95 or names[idx[i]] == 'string']      # nothing may stand right in the way of the camera
    if len(keep) < len(pos): print('taken out of the flight path:', [(names[idx[i]], round(float(far[i]), 2)) for i in range(len(pos)) if i not in set(keep)])
    rn = rng.random(len(pos))[keep]; ph = [phase.get(i, (-99., 999., 1.)) for i in keep]; pos, idx, yaw = ([q[i] for i in keep] for q in (pos, idx, yaw)); n = len(pos); scatter('Street Furniture', lib, pos, np.array(idx), np.array(yaw), 1.0, C, rnd=rn, **{k: np.array([q[j] for q in ph]) for j, k in enumerate(('tg', 'tr', 'inv'))}); print('furniture', n, 'terrace tables', len(seats)); np.save(f'{CACHE}/seats.npy', np.array(seats)); bn = [(*p[:2], a) for p, i, a in zip(pos, idx, yaw) if i == I['bench']]; np.save(f'{CACHE}/benches.npy', np.array(bn)); rd = dict(bench=1.0, bin=.35, signal=.2, shelter=2.3, bicing=.8, bicycle=.8, table=1.15, umbrella=.1, planter=.85, bollard=.15, kiosk=2.3, fountain=.5, string=0, **{k: 1.1 for k in names if k.startswith('cont')}); return np.array([(p[0], p[1], rd[names[i]]) for p, i in zip(pos, idx) if rd[names[i]] > 0] + [(*q, .35) for q in tree_xy] + [(*q, .3) for q in lamps_xy])


def garlands(C):
    """Festa Major light strings zigzagging between the lamp masts of the boulevard"""
    m = MB(); masts = [(u, 8.05) for u in np.arange(62, 540, 27.0)] + [(u + 13.5, -11.0 - (LAMP_SHIFT if u < 63 else 0)) for u in np.arange(62, 540, 27.0)]; masts = sorted(q for q in masts if not any(abs(q[0] - c) < 7.5 for c in CROSS_U) and q[0] < 541); r = np.random.default_rng(3)
    import camera; tr = camera.T_(); fly = tr['pos'][(tr['t'] > camera.T_ARC) & (tr['t'] < camera.T_GATE)]
    for a, b in zip(masts[:-1], masts[1:]):
        if a[1] == b[1] or b[0] - a[0] > 30: continue
        p, q = UVW(*a, 8.75), UVW(*b, 8.75); t = np.linspace(0, 1, 41); c = p + np.outer(t, q - p); c[:, 2] -= 1.15 * (1 - (2 * t - 1) ** 2)
        if np.sqrt(((c[:, None] - fly[None]) ** 2).sum(2)).min() < 1.7: continue      # the camera flies through here
        m.add(tube(c, .008, 4, caps=False), FPL)
        for k in range(1, 40): d = c[k]; m.add(cyl(tuple(d), (d[0], d[1], d[2] - .06), .012, n=5), FPL); m.add(sphere(.042, 8, 6, (d[0], d[1], d[2] - .10), 1.15), FBU)
    m.obj('Garlands', furn_mats(), C)


def build():
    C = coll('STREET'); car, bike_, raised, lines, cross, water = paving(C); t = trees(C, car, water); l = street_lights(C, car); ob = furniture(C, car, bike_, raised, t, cross, l, lines); garlands(C); return dict(coll=C, car=car, bike=bike_, raised=raised, water=water, obstacles=ob)


if __name__ == '__main__':
    import facades, city; reset(); build(); facades.build(coll('FACADES')); city.sky(bpy.context.scene); save(f'{CACHE}/street.blend')
