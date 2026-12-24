"""Other landmarks: Arc de Triomf (flown through), Torre Glories, W Hotel, twin towers, the Fish, Tibidabo, Collserola tower, MNAC with its beams, cathedral, Columbus."""
import math, sys
import numpy as np, bpy, shapely, mapbox_earcut as ec
from kit import *
import flightplan as fp, terrain, mats
from geo import P
from sagrada import statue, pinnacle, noise2

pi = math.pi
rng = np.random.default_rng(1888)


def prism_holes(outer, holes, y0, y1):
    """Extrude a polygon with holes; polygon lives in (x, z), extrusion runs along y."""
    rings = [np.asarray(outer, float)] + [np.asarray(h, float) for h in holes]; V, F, k = [], [], 0
    for i, r in enumerate(rings):
        if shapely.LinearRing(r).is_ccw != (i == 0): r = r[::-1]
        rings[i] = r; n = len(r); a = np.arange(n); b = (a + 1) % n; V += [np.c_[r[:, 0], np.full(n, y0), r[:, 1]], np.c_[r[:, 0], np.full(n, y1), r[:, 1]]]; F.append(np.stack([a, b, b + n, a + n], -1) + k); k += 2 * n
    p = np.concatenate(rings); t = ec.triangulate_float64(p, np.cumsum([len(r) for r in rings]).astype(np.uint32)).reshape(-1, 3).astype(int); e1 = p[t[:, 1]] - p[t[:, 0]]; e2 = p[t[:, 2]] - p[t[:, 0]]; f = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0] < 0; t[f] = t[f][:, ::-1]
    V += [np.c_[p[:, 0], np.full(len(p), y0), p[:, 1]], np.c_[p[:, 0], np.full(len(p), y1), p[:, 1]]]; tri = [t + k, t[:, ::-1] + k + len(p)]; return np.concatenate(V), [np.concatenate(F)] + [np.concatenate(tri)]


def brick(c1, c2, scale=1.0, mortar=(.45, .38, .30)):
    def f(nt):
        geo = nt.node('ShaderNodeNewGeometry'); tc = nt.sep(nt.node('ShaderNodeTexCoord').outputs['Object']); N = nt.sep(nt.vmath('ABSOLUTE', nt.node('ShaderNodeTexCoord').outputs['Normal'])); h = nt.mixf(nt.gt(N[0], N[1]), tc[0], tc[1])
        b = nt.node('ShaderNodeTexBrick'); nt.put(b.inputs['Vector'], nt.xyz(h, tc[2], 0)); [nt.put(b.inputs[k], v) for k, v in dict(Scale=1.0 / scale, Color1=c1, Color2=c2, Mortar=mortar).items()]; b.inputs['Brick Width'].default_value = .29; b.inputs['Row Height'].default_value = .075; b.inputs['Mortar Size'].default_value = .009
        n = nt.noise(geo.outputs['Position'], .9, 4, .6); c = nt.mix(.6, b.outputs[0], nt.mix(n, (.45, .42, .40), (1.3, 1.2, 1.1)), 'MULTIPLY', False); return nt.bsdf(c, .85, spec=.25, normal=nt.bump(b.outputs['Fac'], -.35, .012))
    return f


def arc():
    """30 m Neo-Mudejar brick arch. Local x = across the boulevard (v), y = along it (-u .. u)."""
    BR, STN, CER, GLD, DK, LT = range(6); M = [mat('Arc Brick', brick((.36, .115, .055), (.46, .17, .08))), mat('Arc Stone', lambda nt: nt.bsdf(nt.mix(nt.noise(nt.node('ShaderNodeNewGeometry').outputs['Position'], 1.4, 5, .62), (.42, .34, .25), (.66, .58, .46)), .85, normal=nt.bump(nt.noise(nt.node('ShaderNodeNewGeometry').outputs['Position'], 9, 4, .6), .35, .03))),
        mat('Arc Ceramic', lambda nt: nt.bsdf(nt.ramp(nt.node('ShaderNodeNewGeometry').outputs['Random Per Island'], [(0, (.05, .16, .30)), (.3, (.45, .06, .04)), (.55, (.55, .40, .10)), (.8, (.08, .24, .12))], 'CONSTANT'), .2, coat=.8)), mat('Arc Gold', color=(.75, .50, .16), rough=.32, metal=1.0), mat('Arc Dark', color=(.02, .018, .016), rough=.8), emat('Arc Lamp', (1.0, .74, .42), 14.0)]
    mb = MB(); R0 = 6.6; zs = 9.0; a = np.linspace(0, pi, 33); hole = np.r_[[[R0, -.1]], np.c_[np.cos(a) * R0, zs + np.sin(a) * R0], [[-R0, -.1]]]; body = np.array([[-13.2, -.1], [-R0, -.1]]); outer = np.r_[[[-13.0, -.1]], hole[::-1], [[13.0, -.1], [13.0, 26.0], [-13.0, 26.0]]]
    v, f = prism_holes(outer, [], -4.7, 4.7); mb.add((v, f), BR)
    # stone base, impost bands, piers
    for s in (-1, 1):
        for w0, w1, z0, z1, m, g in ((6.75, 13.3, 0, 2.3, STN, 1.35), (6.9, 13.1, 2.3, 17.2, BR, 1.0), (6.7, 13.4, 8.4, 9.1, STN, 1.25), (6.9, 13.1, 17.2, 26.0, BR, .55)):
            x0, x1 = (w0, w1) if s > 0 else (-w1, -w0); mb.add(box2(x0, -4.7 - g, z0, x1, 4.7 + g, z1), m)
        for zz in np.arange(3.6, 17, 1.55): x0, x1 = (6.86, 13.14) if s > 0 else (-13.14, -6.86); mb.add(box2(x0, -5.74, zz, x1, 5.74, zz + .16), STN)
        for y in (-1, 1):   # sunk panels with ceramic lozenges
            for x in (8.55, 11.45): mb.add(box2(s * x - .72, y * 5.72 - .05, 10.2, s * x + .72, y * 5.72 + .05, 15.8), STN); mb.add(box2(s * x - .52, y * 5.78 - .05, 10.5, s * x + .52, y * 5.78 + .05, 15.5), CER); [mb.add(box(.30, .08, .30), GLD, T(s * x, y * 5.83, z) @ R('y', pi / 4)) for z in np.arange(11, 15.6, .8)]
    # archivolt with the 49 shields, on both faces
    b = np.linspace(0, pi, 41)
    for y in (-1, 1):
        for r0, r1, d, m in ((R0 - .02, R0 + .42, .55, STN), (R0 + .42, R0 + 1.45, .30, BR), (R0 + 1.45, R0 + 1.85, .55, STN)):
            o = np.c_[np.cos(b) * r1, zs + np.sin(b) * r1]; i = np.c_[np.cos(b) * r0, zs + np.sin(b) * r0]; ys = sorted((y * 4.65, y * (4.7 + d))); v, f = prism_holes(np.r_[o, i[::-1]], [], *ys); mb.add((v, f), m)
        for q in np.linspace(.04, pi - .04, 25): r = R0 + .93; mb.add(sphere(.36, 10, 6, (0, 0, 0), 1.25), CER, T(math.cos(q) * r, y * 5.02, zs + math.sin(q) * r) @ R('y', pi / 2 - q) @ S(1, .32, 1), smooth=True); mb.add(sphere(.42, 10, 4), STN, T(math.cos(q) * r, y * 4.98, zs + math.sin(q) * r) @ S(1.05, .22, 1.2), smooth=True)
    for y_ in np.linspace(-4.2, 4.2, 7):   # coffered vault
        o = np.c_[np.cos(b) * (R0 + .05), zs + np.sin(b) * (R0 + .05)]; i = np.c_[np.cos(b) * (R0 - .22), zs + np.sin(b) * (R0 - .22)]; v, f = prism_holes(np.r_[o, i[::-1]], [], y_ - .16, y_ + .16); mb.add((v, f), STN)
    for q in np.linspace(.25, pi - .25, 11): mb.add(box(.3, 8.6, .2), STN, T(math.cos(q) * (R0 - .08), 0, zs + math.sin(q) * (R0 - .08)) @ R('y', pi / 2 - q)); [mb.add(sphere(.16, 8, 5), GLD, T(math.cos(q + .12) * (R0 - .12), yy, zs + math.sin(q + .12) * (R0 - .12))) for yy in np.linspace(-3.5, 3.5, 6)]
    # great frieze: nations welcomed by Barcelona
    mb.add(box2(-13.5, -5.9, 17.0, 13.5, 5.9, 17.5), STN); mb.add(box2(-13.3, -5.55, 17.5, 13.3, 5.55, 20.3), STN); mb.add(box2(-13.7, -6.1, 20.3, 13.7, 6.1, 20.9), STN); st = [statue(2.35, k % 4 == 0, 60 + k) for k in range(8)]
    for y in (-1, 1): [mb.merge(o, T(x, y * 5.75, 17.6) @ R('z', 0 if y > 0 else pi) @ S(1, .55, 1), 0) for x, o in ((x, st[k % 8]) for k, x in enumerate(np.linspace(-12.6, 12.6, 30)))]
    for x in (-1, 1): [mb.merge(st[k % 8], T(x * 13.45, y, 17.6) @ R('z', -x * pi / 2) @ S(1, .55, 1)) for k, y in enumerate(np.linspace(-4.8, 4.8, 9))]
    # attic gallery
    for y in (-1, 1):
        for x in np.linspace(-11.4, 11.4, 13): k = np.linspace(0, pi, 11); g = np.r_[[[-.62, 21.6], [.62, 21.6]], np.c_[np.cos(k) * .62, 24.0 + np.sin(k) * .62]]; v, f = prism_holes(g, [], *sorted((y * 5.22, y * 5.42))); mb.add((v + (x, 0, 0), f), DK); mb.add(tube(np.c_[np.cos(k) * .70 + x, np.full(11, y * 5.42), 24.0 + np.sin(k) * .70], .10, 5), STN); [mb.add(cyl((x + s * .76, y * 5.42, 21.5), (x + s * .76, y * 5.42, 24.05), .12, n=8), STN, smooth=True) for s in (-1, 1)]
        for x in np.linspace(-11.4, 11.4, 25): mb.add(box(.34, .3, .34), CER, T(x, y * 5.3, 25.4) @ R('y', pi / 4))
    mb.add(box2(-13.7, -5.9, 26.0, 13.7, 5.9, 26.6), STN)
    for y in (-1, 1): [mb.add(box(.62, .5, .95, (x, y * 5.55, 27.05)), BR if k % 2 else STN) for k, x in enumerate(np.linspace(-13.0, 13.0, 29))]
    for x in (-1, 1): [mb.add(box(.5, .62, .95, (x * 13.3, y, 27.05)), BR) for y in np.linspace(-4.6, 4.6, 9)]
    # engaged corner columns with crowns
    for sx in (-1, 1):
        for x in (7.75, 12.35):
            for y in (-1, 1):
                c = T(sx * x, y * 6.25, 0); mb.add(lathe([(1.05, 0), (1.05, .5), (.86, .7), (.80, 1.4), (.74, 2.3)], 20), STN, c, smooth=True); mb.add(lathe([(.70, 2.3), (.70, 25.6)], 20), BR, c, smooth=True); [mb.add(lathe([(.72, z), (.84, z + .1), (.84, z + .26), (.72, z + .36)], 20), STN, c, smooth=True) for z in (5.4, 9.0, 13.0, 17.0, 20.6, 23.4)]
                for k in range(3): z = np.linspace(9.6 + k * 0, 12.8, 24); mb.add(tube(np.c_[np.cos(z * 2.2 + k * 2.09) * .73, np.sin(z * 2.2 + k * 2.09) * .73, z], .07, 5), CER, c, smooth=True)
                mb.add(lathe([(.72, 25.4), (1.12, 26.0), (1.16, 26.5), (.95, 26.6), (.80, 27.3), (.98, 27.6), (.98, 27.9), (.5, 28.0)], 20), STN, c, smooth=True); mb.add(lathe([(.62, 27.9), (.92, 28.5), (.98, 29.0), (.72, 29.05), (.60, 28.6)], 20), GLD, c, smooth=True); [mb.add(cyl((math.cos(q) * .93, math.sin(q) * .93, 29.0), (math.cos(q) * 1.02, math.sin(q) * 1.02, 29.65), .13, .02, 5), GLD, c) for q in np.arange(8) * pi / 4]
    mb.add(box2(-12.8, -4.6, 26.4, 12.8, 4.6, 26.7), BR)
    C = coll('ARC'); root = empty('ARC_ROOT', (*fp.ARC, 0), math.atan2(fp.V[1], fp.V[0]), C); o = mb.obj('Arc de Triomf', M, C); o.parent = root
    from mathutils import Vector
    for sx in (-1, 1):
        for y in (-1, 1):
            for x, tg, pw in ((10.2, (10.0, 5.6, 15), 9000), (4.4, (3, 5, 21), 6500)):
                p = Vector((sx * x, y * 12.5, .4)); t = Vector((sx * tg[0], y * tg[1], tg[2])); l = light('Arc Flood', 'SPOT', p, pw, kelvin(2700), .25, C, (t - p).to_track_quat('-Z', 'Y').to_euler(), spot_size=1.25, spot_blend=.7); l.parent = root
        l = light('Arc Vault', 'POINT', (sx * 5.6, 0, 8.6), 700, kelvin(2500), .3, C); l.parent = root
    print('arc', mb.faces); return C


def wallmesh(rings, name, C, M, typ=1.0, bid=.37, loc=(0, 0, 0), rot=0.0, roof=True):
    """Glass tower from stacked plan rings [(z, Nx2)], textured with the city window shader."""
    mb = MB(); z = [r[0] for r in rings]; A = np.array([r[1] for r in rings], float); n = A.shape[1]; H = z[-1] - z[0]; s = np.r_[0, np.cumsum(np.hypot(*(np.roll(A[0], -1, 0) - A[0]).T))]
    for i in range(len(rings) - 1):
        a, b = A[i], A[i + 1]; V = np.r_[np.c_[a, np.full(n, z[i])], np.c_[b, np.full(n, z[i + 1])]]; k = np.arange(n); j = (k + 1) % n; uv = np.stack([np.c_[s[:-1], np.full(n, z[i])], np.c_[s[1:], np.full(n, z[i])], np.c_[s[1:], np.full(n, z[i + 1])], np.c_[s[:-1], np.full(n, z[i + 1])]], 1); mb.add((V, np.stack([k, j, j + n, k + n], -1)), 0, uv=uv, bid=bid, bh=H + 5, typ=typ, shop=0.0)
    if roof: mb.add((np.c_[A[-1], np.full(n, z[-1])], np.arange(n)[None]), 1, bid=bid)
    o = mb.obj(name, M, C); o.location = loc; o.rotation_euler = (0, 0, rot); return o


def glories(C):
    """142 m bullet of glass louvres with its LED skin: colour drifts slowly over the facade."""
    def led(nt):
        tc = nt.sep(nt.node('ShaderNodeTexCoord').outputs['Object']); t = nt.node('ShaderNodeValue'); t.outputs[0].driver_add('default_value').driver.expression = 'frame/24'; a = nt.math('ARCTAN2', tc[1], tc[0]); u = nt.mul(a, 62 / pi); v = nt.div(tc[2], 1.55); cu, cv = nt.floor(u), nt.floor(v)
        cell = nt.white(nt.xyz(cu, cv, 0)); h = nt.add(nt.div(tc[2], 142.0), nt.mul(nt.sub(nt.noise(nt.xyz(nt.mul(nt.math('COSINE', a), 2.0), nt.mul(nt.math('SINE', a), 2.0), nt.add(nt.mul(tc[2], .02), nt.mul(t, .06))), 1.2, 3), .5), .75))
        c = nt.ramp(h, [(.0, (1.0, .015, .02)), (.26, (1.0, .03, .10)), (.45, (.62, .02, .65)), (.62, (.05, .08, 1.0)), (.82, (.0, .28, 1.0)), (1.0, (.02, .75, 1.0))]); g = nt.mul(nt.gt(nt.fract(u), .10), nt.gt(nt.fract(v), .16)); on = nt.maprange(cell, .0, .35, .18, 1.0); return nt.bsdf((.02, .02, .025), .25, emit=c, estr=nt.mul(nt.mul(g, on), 1.55))
    p = P(41.40350, 2.18945); z = np.linspace(0, 1, 60); r = 19.5 * np.where(z < .52, 1.0 - .02 * z, (1 - np.clip((z - .52) / .48, 0, 1) ** 2.15) ** .56); r[-1] = .4; mb = MB(); mb.add(lathe(np.c_[r, z * 142.0], 124), 0, smooth=True); o = mb.obj('Torre Glories', [mat('Glories LED', led)], C, (*p, 0))
    l = light('Glories Spill', 'POINT', (*p, 60), 60000, (.5, .1, .8), 8, C); l.hide_render = True


def coast(C):
    L = mats.lib(); WM = [L['wall'], L['roof']]; steel = mat('White Steel', color=(.75, .76, .78), rough=.4, metal=.2)
    # W Hotel: the sail
    p = P(41.36845, 2.19005); A = []
    for z in np.linspace(0, 98, 26): q = math.sqrt(max(1 - (z / 104) ** 2.3, 0)); x1 = 6 + 60 * q; t = np.linspace(0, 1, 9); y = 8.5 * np.sin(np.clip(t * .82 + .09, 0, 1) * pi) ** .5; A.append((z, np.r_[np.c_[t * x1, -y], np.c_[t[::-1] * x1, y[::-1]]] - (30, 0)))
    wallmesh(A, 'W Hotel', C, WM, 1.0, .613, (*p, 0), math.radians(-62)); W = MB(); W.add(box(1.6, 3.4, 6.0, (-22, 0, 101))); W.obj('W Sign', [emat('W Sign', (1.0, 1.0, 1.0), 6)], C, (*p, 0))
    # Hotel Arts with its exoskeleton, Torre Mapfre
    for nm, ll, s, bid in (('Hotel Arts', (41.38690, 2.19655), 16.0, .213), ('Torre Mapfre', (41.38780, 2.19740), 17.5, .871)):
        q = P(*ll); sq = np.array([[-s, -s], [s, -s], [s, s], [-s, s]]); wallmesh([(0, sq), (147, sq)], nm, C, WM, 1.0, bid, (*q, 0), math.radians(44)); mb = MB(); k = s + 1.8
        if nm == 'Hotel Arts':
            for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)): mb.add(cyl((a * k, b * k, 0), (a * k, b * k, 153), .55, n=6))
            n = 11; h = 150 / n
            for i in range(n):
                for a, b in (((-k, -k), (k, -k)), ((k, -k), (k, k)), ((k, k), (-k, k)), ((-k, k), (-k, -k))): z0, z1 = i * h, (i + 1) * h; mb.add(cyl((*a, z0), (*b, z1), .28, n=5, caps=False)); mb.add(cyl((*b, z0), (*a, z1), .28, n=5, caps=False)); mb.add(cyl((*a, z1), (*b, z1), .34, n=5, caps=False))
        else: [mb.add(box(2 * k, 2 * k, .9, (0, 0, z))) for z in np.arange(7, 150, 7.0)]
        mb.add(cyl((0, 0, 147), (0, 0, 166), .3, .08, 6)); o = mb.obj(nm + ' Frame', [steel], C, (*q, 0)); o.rotation_euler = (0, 0, math.radians(44)); rl = MB(); rl.add(sphere(.8, 8, 6, (0, 0, 166.5))); [rl.add(sphere(.5, 6, 4, (a * s, b * s, 150))) for a in (-1, 1) for b in (-1, 1)]; rl.obj(nm + ' Beacon', [emat('Beacon Red', (1.0, .03, .02), 60)], C, (*q, 0))
    # Gehry's golden fish
    q = P(41.38590, 2.19700); t = np.linspace(0, 1, 40); g = grid(70, 28, lambda u, v: np.stack([(u - .5) * 54, np.cos(v * 2 * pi) * 9 * np.sin(np.clip(u * .97 + .03, 0, 1) * pi) ** .75 * (1 - .25 * u), 17 + 9 * np.sin(u * 2.6) + np.sin(v * 2 * pi) * 10.5 * np.sin(np.clip(u * .97 + .03, 0, 1) * pi) ** .7 * (1 - .2 * u)], -1), close_v=True); mb = MB()
    mb.add(g, 0, smooth=True); mb.add(grid(10, 6, lambda u, v: np.stack([26 + 9 * u, (v - .5) * .8, 22 + (v - .5) * 16 * u], -1)), 0); mb.obj('El Peix', [mat('Fish Gold', lambda nt: nt.bsdf((.80, .42, .12), .32, 1.0, emit=(1.0, .50, .14), estr=nt.mul(nt.maprange(nt.math('ABSOLUTE', nt.math('SINE', nt.mul(nt.sep(nt.node('ShaderNodeTexCoord').outputs['Object'])[0], 2.4))), .2, .9), .75)))], C, (*q, 0)).rotation_euler = (0, 0, math.radians(40))


def hills(C):
    wh = mat('Hill White', lambda nt: nt.bsdf((.7, .66, .6), .8, emit=(1.0, .86, .66), estr=nt.maprange(nt.sep(nt.node('ShaderNodeTexCoord').outputs['Object'])[2], 0, 60, 1.5, .8))); red = emat('Beacon Red', (1.0, .03, .02), 60); gold = emat('Hill Gold', (1.0, .62, .22), 3.0)
    # Sagrat Cor on Tibidabo
    q = P(41.42215, 2.11875); z = terrain.zeff(*q); mb = MB(); mb.add(box(46, 34, 20, (0, 0, 10))); mb.add(box(30, 30, 16, (0, 0, 28))); [mb.add(lathe([(3.2, 0), (3.0, 14), (.2, 26)], 8), 0, T(a * 13, b * 13, 34)) for a in (-1, 1) for b in (-1, 1)]; mb.add(lathe([(7.5, 0), (6.8, 14), (4.5, 24), (1.0, 34)], 8), 0, T(0, 0, 34)); mb.merge(statue(8.5, False, 3), T(0, 0, 68)); mb.obj('Tibidabo', [wh], C, (*q, z - 3)).rotation_euler = (0, 0, math.radians(35))
    r = 11; w = MB(); [w.add(sphere(.75, 6, 4, (math.cos(a) * r, 0, 14 + math.sin(a) * r)), k % 2) for k, a in enumerate(np.arange(24) * pi / 12)]; w.obj('Tibidabo Wheel', [gold, emat('Wheel Blue', (.15, .4, 1.0), 6)], C, (q[0] + 60, q[1] - 34, z - 2)).rotation_euler = (0, 0, math.radians(-40))
    # Torre de Collserola
    q = P(41.41725, 2.11425); z = terrain.zeff(*q); mb = MB(); mb.add(cyl((0, 0, 0), (0, 0, 205), 2.6, 2.0, 12)); mb.add(cyl((0, 0, 205), (0, 0, 288), 1.0, .3, 8)); [mb.add(lathe([(2, 0), (14, .5), (15, 2), (14, 3.5), (2, 4)], 3), 0, T(0, 0, 84 + 5.6 * k)) for k in range(10)]; [mb.add(cyl((math.cos(a) * 60, math.sin(a) * 60, 0), (math.cos(a) * 13, math.sin(a) * 13, 84), .35, n=4)) for a in np.arange(3) * 2 * pi / 3 + .5]; mb.obj('Torre de Collserola', [wh], C, (*q, z - 2)); b = MB(); [b.add(sphere(1.5, 6, 4, (0, 0, h)), 0) for h in (142, 205, 246, 288)]; b.obj('Collserola Beacons', [red], C, (*q, z - 2))
    # Palau Nacional with the fan of searchlights
    q = P(41.36840, 2.15335); z = terrain.zeff(*q); rt = math.radians(27); mb = MB(); mb.add(box(150, 46, 22, (0, 0, 11))); mb.add(box(56, 56, 32, (0, 0, 16))); mb.add(lathe([(17, 32), (17, 40), (15.5, 48), (11, 56), (4, 62), (1.5, 70)], 24)); [mb.add(lathe([(5, 0), (5, 38), (3.6, 46), (.5, 56)], 10), 0, T(a, b, 0)) for a in (-68, 68, -32, 32) for b in (-18, 18)]; o = mb.obj('Palau Nacional', [wh], C, (*q, z)); o.rotation_euler = (0, 0, rt)
    beam = mat('Search Beam', lambda nt: nt.addsh(nt.node('ShaderNodeBsdfTransparent').outputs[0], nt.emission((.62, .76, 1.0), nt.mul(nt.mul(nt.math('EXPONENT', nt.mul(nt.sep(nt.node('ShaderNodeTexCoord').outputs['Object'])[2], -.0021)), nt.math('POWER', nt.math('ABSOLUTE', nt.vmath('DOT_PRODUCT', nt.node('ShaderNodeNewGeometry').outputs['Normal'], nt.node('ShaderNodeNewGeometry').outputs['Incoming'])), 1.6)), .040)))); beam.cycles.emission_sampling = 'NONE'; beam['nofog'] = 1
    bm = MB()
    for a in np.linspace(-.62, .62, 9): bm.add(cyl((0, 0, 0), (math.sin(a) * 1700, 0, math.cos(a) * 1700), 2.2, 19, 14, False), 0, smooth=True)
    o = bm.obj('MNAC Beams', [beam], C, (q[0], q[1], z + 30)); o.rotation_euler = (0, 0, rt); o.visible_shadow = False
    # Cathedral and Columbus
    q = P(41.38395, 2.17625); mb = MB(); mb.add(box(24, 76, 24, (0, -10, 12))); mb.merge(pinnacle(46, 5.5, 0, 0, 8), T(0, 26, 24)); [mb.merge(pinnacle(24, 2.4, 0, 0, 8), T(a * 11, 28, 24)) for a in (-1, 1)]; [mb.merge(pinnacle(26, 4.0, 0, 0, 8), T(a * 13, -8, 24)) for a in (-1, 1)]; mb.obj('Catedral', [mat('Cathedral Stone', lambda nt: nt.bsdf((.5, .42, .32), .9, emit=(1.0, .66, .33), estr=nt.maprange(nt.noise(nt.node('ShaderNodeTexCoord').outputs['Object'], .5, 4), .3, .7, .15, .75)))], C, (*q, 0)).rotation_euler = (0, 0, math.radians(43))
    q = P(41.37585, 2.17775); mb = MB(); mb.add(lathe([(9, 0), (9, 3), (5, 4), (4.4, 10), (2.4, 12), (1.5, 14), (1.3, 48), (2.8, 50), (2.8, 52), (1.4, 53)], 16)); mb.merge(statue(7.2, False, 5), T(0, 0, 53)); mb.obj('Colom', [mat('Colom Lit', lambda nt: nt.bsdf((.35, .3, .22), .6, emit=(1.0, .7, .36), estr=.55))], C, (*q, 0))


def build():
    arc(); C = coll('LANDMARKS'); glories(C); coast(C); hills(C); return C


if __name__ == '__main__':
    reset(); build(); import city; city.sky(bpy.context.scene); mb = MB(); c = fp.ARC; mb.add((np.array([[c[0] - 300, c[1] - 300, 0], [c[0] + 300, c[1] - 300, 0], [c[0] + 300, c[1] + 300, 0], [c[0] - 300, c[1] + 300, 0]]), np.array([[0, 1, 2, 3]]))); mb.obj('tmpground', [mat('tmpg', color=(.2, .19, .18), rough=.45)]); save(f'{CACHE}/landmarks.blend')
