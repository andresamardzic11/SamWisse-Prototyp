"""The first and the last seconds of the film: the earth at night from space, the plunge towards Barcelona through a cloud, and the way back up into the sunrise behind the edge of the globe.
Real coast lines, real towns, real streets. Inside the cloud the modelled city takes over (camera.space_cuts) and everything in here is hidden."""
import math, os
import numpy as np, bpy, shapely
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter
from kit import *
import rasters, camera, geo

R_E = 6371.0; MAPS = ((3600.0, 6144), (420.0, 6144), (30.0, 6144)); RANGE = 3.0      # half width in km, pixels; light is stored logarithmically over RANGE decades


def noise2(n, cells, seed, octaves=5):
    r = np.random.default_rng(seed); out = np.zeros((n, n), np.float32); a = 1.0
    for o in range(octaves): k = cells * 2 ** o; q = Image.fromarray(r.random((k + 3, k + 3)).astype(np.float32)).resize((n, n), Image.BICUBIC); out += a * (np.asarray(q) - .5); a *= .52
    return out


def earth_maps():
    fn = [f'{CACHE}/earth{i}.png' for i in range(len(MAPS))]; src = 'data/earth.npz'
    if all(os.path.exists(f) and os.path.getmtime(f) > os.path.getmtime(__file__) for f in fn): return fn
    D = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), src)); rng = np.random.default_rng(3); town, pop = D['town'].astype(float), D['pop'].astype(float); rad = .022 * np.maximum(pop, 500) ** .42
    # roads between neighbouring towns
    from scipy.spatial import cKDTree
    tr = cKDTree(town); dd, ii = tr.query(town, k=9); big = pop[ii] > pop[:, None] * .8; E = []
    for j in range(1, 9): m = (dd[:, j] < 45) & (dd[:, j] > .8) & (big[:, j] | (j < 3)) & (big[:, 1:j].sum(1) < 3); E.append(np.c_[np.where(m)[0], ii[m, j], dd[m, j]])
    E = np.concatenate(E); a, b = E[:, 0].astype(int), E[:, 1].astype(int); L = np.load(f'{CACHE}/lamps.npy') if os.path.exists(f'{CACHE}/lamps.npy') else np.zeros((0, 6)); r = rasters.load('roads')
    for (H, n), f in zip(MAPS, fn):
        px = 2 * H / n; to = lambda p: ((p[:, 0] + H) / px, (H - p[:, 1]) / px); img = Image.new('L', (n, n), 0); dr = ImageDraw.Draw(img)
        for i in range(len(D['hole'])): p = D['co'][D['off'][i]:D['off'][i + 1]]; x, y = to(p.astype(float)); x, y = np.clip(x, -9e3, n + 9e3), np.clip(y, -9e3, n + 9e3); dr.polygon(list(zip(x, y)), fill=0 if D['hole'][i] else 255)
        if H < 100:      # the exact coast of the city model replaces the coarse one
            sea = shapely.unary_union([shapely.Polygon(q[0], q[1:]) for _, q in rasters.polys(rasters.load('sea'))]).buffer(0); box = shapely.box(-16000, -13000, 15000, 14000); q = lambda g, c: [dr.polygon(list(zip(*to(np.asarray(e.exterior.coords) / 1000))), fill=c) for e in (g.geoms if hasattr(g, 'geoms') else [g]) if e.geom_type == 'Polygon']; q(box, 255); q(sea.intersection(box), 0)
        land = gaussian_filter(np.asarray(img, np.float32) / 255, .7); I = np.zeros((n, n), np.float32)
        def splat(p, w):
            x, y = to(p); x, y = x.astype(int), y.astype(int); k = (x >= 0) & (x < n) & (y >= 0) & (y < n); np.add.at(I, (y[k], x[k]), np.broadcast_to(w, k.shape)[k])
        near = (np.abs(town) < H + 20).all(1) & ((np.abs(town).max(1) > 8.5) if H < 100 else True); t, p, q = town[near], pop[near], rad[near]; m = np.clip(p / (420 if H > 1000 else 28 if H > 100 else 2.2), 4, 60000).astype(int); k = np.repeat(np.arange(len(t)), m); g = rng.normal(0, 1, (len(k), 2)); g *= (np.hypot(*g.T) ** .35)[:, None]
        # streets of a town: every light snaps to its own turned grid
        an = rng.uniform(0, 1.57, len(t))[k]; ca, sa = np.cos(an), np.sin(an); s = g * q[k][:, None] * .62; gr = .13 + .05 * (k % 3)
        if px < .5: j = rng.random(len(k)) < .5; s[j, 0] = np.round(s[j, 0] / gr[j]) * gr[j]; s[~j, 1] = np.round(s[~j, 1] / gr[~j]) * gr[~j]
        splat(t[k] + np.c_[ca * s[:, 0] - sa * s[:, 1], sa * s[:, 0] + ca * s[:, 1]], (p[k] / m[k]) * rng.uniform(.3, 1.7, len(k)) / px ** 2 * (.0011 if H > 1000 else .0013 if H > 100 else .0020))
        e = (np.abs(town[a]) < H + 30).all(1) & (np.abs(town[a]).max(1) > (9 if H < 100 else 0)) & ((np.minimum(pop[a], pop[b]) > 6000) | (H < 1000)); aa, bb, ln = a[e], b[e], E[e, 2]; c = np.maximum(ln / max(px * .8, .03), 2).astype(int); k = np.repeat(np.arange(len(aa)), c); u = rng.random(len(k)); d = town[bb[k]] - town[aa[k]]; bend = np.sin(u * math.pi) * (rng.random(len(aa))[k] - .5) * .22 + .012 * np.sin(u * 23 + k); splat(town[aa[k]] + d * u[:, None] + np.c_[-d[:, 1], d[:, 0]] * bend[:, None], rng.exponential(1, len(k)) * np.log10(np.maximum(np.minimum(pop[aa], pop[bb]), 10))[k] * (.085 if H > 1000 else .10 if H > 100 else .07))
        if H < 100:      # the real streets and street lamps
            W = dict(motorway=3.2, trunk=3.0, primary=2.4, secondary=1.8, tertiary=1.2, residential=.55, living_street=.35, unclassified=.4, pedestrian=.6); cn = [str(x) for x in r['classes']]
            for i in range(len(r['cls'])):
                w = W.get(cn[r['cls'][i]])
                if w is None: continue
                c = r['co'][r['off'][i]:r['off'][i + 1]].astype(float) / 1000; l = np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))]; k = max(int(l[-1] / .028), 1); q_ = np.linspace(0, l[-1], k) + rng.normal(0, .003, k); splat(np.c_[np.interp(q_, l, c[:, 0]), np.interp(q_, l, c[:, 1])], w * 1.5 * rng.uniform(.5, 1.5, k))
            splat(L[:, :2] / 1000, .5 * L[:, 3])
        I = I * np.clip(land * 1.4, .02, 1); g1, g2 = (.55, .22) if H > 1000 else (.22, .05) if H > 100 else (.20, .035); I = gaussian_filter(I, .55) * 1.6 + gaussian_filter(I, 3.0) * g1 + gaussian_filter(I, 12) * g2; v = np.clip(np.log10(1 + I * (10 ** RANGE - 1) / 60) / RANGE, 0, 1); rel = np.clip(.5 + .55 * noise2(n, 9, 5, 7), 0, 1)
        Image.fromarray((np.stack([v, land, rel], -1) * 255).astype(np.uint8)).save(f, compress_level=3); print('earth map', H, 'km', 'mean light %.4f' % I.mean(), flush=True)
    return fn


def earth_material(fn):
    def sh(nt):
        ae = nt.attr('ae', 'Vector'); s = nt.sep(ae); d = nt.vmath('LENGTH', ae); v = land = rel = None
        for (H, n), f in zip(MAPS, fn):
            im = bpy.data.images.load(f, check_existing=True); im.colorspace_settings.name = 'Non-Color'; tx = nt.node('ShaderNodeTexImage', image=im, extension='EXTEND', interpolation='Linear'); nt.put(tx.inputs[0], nt.xyz(nt.add(nt.div(s[0], 2 * H), .5), nt.add(nt.div(s[1], 2 * H), .5), 0)); q = nt.node('ShaderNodeSeparateColor'); nt.L.new(tx.outputs[0], q.inputs[0]); w = nt.maprange(d, H * .72, H * .97, 1, 0, 'SMOOTHSTEP')
            v, land, rel = (q.outputs[0], q.outputs[1], q.outputs[2]) if v is None else (nt.mixf(w, a, b) for a, b in zip((v, land, rel), q.outputs[:3]))
        I = nt.mul(nt.sub(nt.math('POWER', 10.0, nt.mul(v, RANGE)), 1.0), 60 / (10 ** RANGE - 1)); lit = nt.vmath('SCALE', nt.mix(nt.math('MINIMUM', nt.mul(I, .10), 1.0), (1.0, .42, .13), (1.0, .74, .46)), scale=nt.mul(nt.mul(I, .24), nt.maprange(nt.math('LOGARITHM', nt.math('MAXIMUM', nt.node('ShaderNodeCameraData').outputs['View Distance'], 1.0), 10.0), 4.2, 6.1, .20, 1.0)))
        cl = nt.mul(nt.maprange(nt.noise(nt.vmath('SCALE', ae, scale=.0021), 1.0, 9, .60), .50, .74, 0, 1, 'SMOOTHSTEP'), nt.maprange(d, 60, 330, 0, 1, 'SMOOTHSTEP')); base = nt.mix(land, nt.mix(rel, (.0016, .0036, .0085), (.0030, .0062, .0135)), nt.mix(rel, (.0052, .0066, .0090), (.0175, .0195, .0230))); c = nt.mix(1.0, base, lit, 'ADD', False); return nt.emission(nt.mix(nt.mul(cl, .80), c, nt.mix(.13, nt.mix(rel, (.022, .027, .036), (.050, .057, .070)), lit)), 1.0)
    m = mat('Earth Night', sh); m['nofog'] = 1; return m


def sun_dir():
    """the sun has just set in Barcelona; from space it comes up again behind the edge of the earth: seen from the last camera position it stands a little above the horizon"""
    p = camera.T_()['pos'][-1] + (0, 0, R_E * 1000); r = np.linalg.norm(p); up = p / r; g = np.array([camera.fp.GLORIES[0], camera.fp.GLORIES[1], R_E * 1000]) - p; h = g - up * (g @ up); h /= np.linalg.norm(h); s = np.cross(h, up); a = math.radians(SUN_SIDE); h = h * math.cos(a) + s * math.sin(a); dip = math.acos(R_E * 1000 / r) - math.radians(SUN_UP); return h * math.cos(dip) - up * math.sin(dip)


SUN_SIDE, SUN_UP = 13.0, 1.15      # degrees to the right of the picture centre, above the edge of the earth in the last frame


def air_material():
    """glowing rim of the atmosphere, computed from how close each line of sight passes the ground; it burns where the sun comes up"""
    def sh(nt):
        g = nt.node('ShaderNodeNewGeometry'); c = nt.vmath('DOT_PRODUCT', g.outputs['Normal'], g.outputs['Incoming']); b = nt.mul(nt.math('SQRT', nt.math('MAXIMUM', nt.inv(nt.mul(c, c)), 0.0)), R_E + 130.0); h = nt.sub(b, R_E); up = nt.math('EXPONENT', nt.mul(nt.math('MAXIMUM', h, 0.0), -1 / 15.0)); dn = nt.math('EXPONENT', nt.mul(nt.math('MINIMUM', h, 0.0), 1 / 150.0)); band = nt.sub(h, 88.0); gl = nt.math('EXPONENT', nt.mul(nt.mul(band, band), -1 / 110.0))
        q = nt.vmath('DOT_PRODUCT', nt.vmath('SCALE', g.outputs['Incoming'], scale=-1.0), tuple(sun_dir())); on = nt.node('ShaderNodeValue'); on.name = 'Dawn'; w1 = nt.mul(nt.math('EXPONENT', nt.mul(nt.inv(q), -9.0)), on.outputs[0]); w2 = nt.mul(nt.math('EXPONENT', nt.mul(nt.inv(q), -150.0)), on.outputs[0]); w3 = nt.mul(nt.math('EXPONENT', nt.mul(nt.inv(q), -1500.0)), on.outputs[0]); core = nt.mul(up, dn)
        col = nt.vmath('SCALE', nt.mix(nt.math('POWER', up, 3.0), (.05, .17, .52), (.32, .58, .85)), scale=nt.mul(core, nt.add(.34, nt.mul(w1, 2.4)))); low = nt.math('EXPONENT', nt.mul(nt.math('ABSOLUTE', nt.sub(h, 4.0)), -1 / 9.0)); col = nt.mix(1.0, col, nt.vmath('SCALE', (1.0, .36, .08), scale=nt.mul(low, nt.add(nt.mul(w2, 5.0), nt.mul(w3, 26.0)))), 'ADD', False); col = nt.mix(1.0, col, nt.vmath('SCALE', (.30, .42, .12), scale=nt.mul(gl, .070)), 'ADD', False)
        tr = nt.node('ShaderNodeBsdfTransparent').outputs[0]; return nt.mixsh(g.outputs['Backfacing'], nt.addsh(tr, nt.emission(col, 1.0)), tr)
    m = mat('Air Glow', sh); m['nofog'] = 1; t = camera.T_CLIMB; f = np.arange(1, camera.FRAMES + 1, 12, dtype=np.float32); x = (f / camera.FPS - t - 9) / 6; camera.key(m.node_tree, 'nodes["Dawn"].outputs[0].default_value', np.clip(x, 0, 1)[:, None] ** 2 * (3 - 2 * np.clip(x, 0, 1)[:, None]), f, single=True); return m


LAYERS, THICK = 21, 1500.0


def cloud_material():
    """a soft cloud made of thin sheets, the camera falls (and climbs) right through it"""
    def sh(nt):
        p = nt.node('ShaderNodeNewGeometry').outputs['Position']; s = nt.sep(nt.node('ShaderNodeTexCoord').outputs['Object']); d = nt.vmath('LENGTH', nt.xyz(s[0], s[1], 0.0)); D = nt.node('ShaderNodeCameraData').outputs['View Distance']; patch = nt.maprange(d, 500, 3600, .46, 0, 'SMOOTHSTEP'); n = nt.noise(nt.vmath('MULTIPLY', p, (1 / 2300., 1 / 2300., 1 / 1500.)), 1.0, 9, .62); lay = nt.mul(nt.math('ABSOLUTE', s[2]), 1 / THICK); a = nt.maprange(nt.sub(nt.add(n, patch), nt.mul(lay, .20)), .60, .92, 0, .50, 'SMOOTHSTEP'); a = nt.mul(nt.mul(a, nt.maprange(d, 6000, 15000, 1, 0, 'SMOOTHSTEP')), nt.maprange(D, 26000, 70000, 1, 0, 'SMOOTHSTEP'))
        up = nt.maprange(s[2], -THICK, THICK * .7, 0, 1); col = nt.mix(up, (.150, .082, .044), (.050, .058, .082)); col = nt.vmath('SCALE', col, scale=nt.maprange(n, .35, .75, .50, 1.7)); return nt.mixsh(a, nt.node('ShaderNodeBsdfTransparent').outputs[0], nt.emission(col, 1.0))
    m = mat('Cloud Layer', sh); m['nofog'] = 1; return m


def cap(rings, seg, radius, z0):
    """part of a sphere around the city; 'ae' = distance along the ground (km) to the east and north"""
    a = np.linspace(0, 2 * math.pi, seg + 1)[:-1]; s = np.asarray(rings, float); t = s / R_E; x = np.outer(np.sin(t), np.cos(a)) * radius; y = np.outer(np.sin(t), np.sin(a)) * radius; z = np.repeat((-2 * np.sin(t / 2) ** 2 * radius)[:, None], seg, 1) + z0; ae = np.stack([np.outer(s, np.cos(a)), np.outer(s, np.sin(a)), np.zeros((len(s), seg))], -1); i, j = np.meshgrid(np.arange(len(s) - 1), np.arange(seg), indexing='ij'); k = (j + 1) % seg; F = np.stack([i * seg + j, (i + 1) * seg + j, (i + 1) * seg + k, i * seg + k], -1).reshape(-1, 4); return np.stack([x, y, z], -1).reshape(-1, 3), F, ae.reshape(-1, 3)


def build(C):
    fn = earth_maps(); V, F, ae = cap(np.r_[.01, np.geomspace(1, 7000, 190)], 360, R_E * 1000, -60.0); m = MB(); m.add((V, F), 0, smooth=True); o = m.obj('Earth', [earth_material(fn)], C); at = o.data.attributes.new('ae', 'FLOAT_VECTOR', 'POINT'); at.data.foreach_set('vector', ae.astype(np.float32).ravel())
    v, f = sphere(1.0, 256, 128); m = MB(); m.add((np.asarray(v), f), 0, smooth=True); a = m.obj('Atmosphere', [air_material()], C); a.scale = ((R_E + 130) * 1000,) * 3; a.location = (0, 0, -R_E * 1000); m = MB(); s = 15500.0
    for z in np.linspace(-THICK, THICK, LAYERS): m.add((np.array([[-s, -s, z], [s, -s, z], [s, s, z], [-s, s, z]]), np.array([[0, 1, 2, 3]])), 0)
    M = [cloud_material()]
    for n, c in zip(('Clouds In', 'Clouds Out'), camera.cloud_points()): q = m.obj(n, M, C); q.location = (c[0], c[1], camera.CLOUD_Z)
    for q in C.all_objects: q['nokeep'] = 1; q.visible_diffuse = q.visible_glossy = q.visible_shadow = False
    print('earth ready')


def shown():
    """object -> function of time that says when it is in the picture"""
    a, b = (i / camera.FPS for i in camera.space_cuts()); out = lambda t: not bool(camera.in_city(t)); return {'Earth': out, 'Atmosphere': out, 'Clouds In': lambda t: a - 3.4 <= t < a + 1.0, 'Clouds Out': lambda t: b - .9 <= t < b + 3.4}


def space_sky(w):
    """black sky full of stars, and the sun, as long as the camera is above the clouds"""
    t = w.node_tree; nt = NT(t); bg = next(n for n in t.nodes if n.type == 'BACKGROUND'); old = bg.inputs[0].links[0].from_socket; st0 = bg.inputs[1].links[0].from_socket; d = nt.node('ShaderNodeTexCoord').outputs['Generated']; col = None
    for sc, th, b in ((150., .055, 2.2), (330., .060, .9), (620., .075, .35)):
        rnd = nt.white(nt.vmath('FLOOR', nt.vmath('SCALE', d, scale=sc * .31))); q = nt.mul(nt.maprange(nt.voronoi(d, sc), th * .4, th, 1, 0), nt.mul(nt.math('POWER', rnd, 5.0), b)); c = nt.vmath('SCALE', nt.mix(nt.white(nt.vmath('FLOOR', nt.vmath('SCALE', d, scale=sc * .22))), (1.0, .82, .62), (.66, .80, 1.0)), scale=q); col = c if col is None else nt.mix(1.0, col, c, 'ADD', False)
    mw = nt.mul(nt.math('EXPONENT', nt.mul(nt.math('POWER', nt.math('ABSOLUTE', nt.add(nt.vmath('DOT_PRODUCT', d, (.42, .30, .86)), -.12)), 2.0), -26.0)), nt.maprange(nt.noise(d, 5.0, 8, .62), .40, .75)); col = nt.mix(1.0, col, nt.vmath('SCALE', (.030, .031, .040), scale=mw), 'ADD', False)
    q = nt.vmath('DOT_PRODUCT', d, tuple(sun_dir())); on = nt.node('ShaderNodeValue'); on.name = 'Sun'; r = nt.math('ARCCOSINE', nt.math('MINIMUM', q, 1.0)); disc = nt.maprange(r, .0052, .0062, 1, 0, 'SMOOTHSTEP'); halo = nt.add(nt.mul(nt.math('EXPONENT', nt.mul(r, -75.0)), 1.1), nt.mul(nt.math('EXPONENT', nt.mul(r, -14.0)), .085)); col = nt.mix(1.0, col, nt.vmath('SCALE', (1.0, .80, .56), scale=nt.mul(nt.add(nt.mul(disc, 420.0), halo), on.outputs[0])), 'ADD', False); half = camera.SECONDS / 2; camera.key(t, 'nodes["Sun"].outputs[0].default_value', np.array([[0.0], [1.0]]), np.array([1, half * camera.FPS], np.float32), single=True, interp='CONSTANT')
    v = nt.node('ShaderNodeValue'); v.name = 'Space'; nt.L.new(nt.mix(v.outputs[0], old, col), bg.inputs[0]); nt.L.new(nt.mixf(v.outputs[0], st0, 1.0), bg.inputs[1]); a, b = camera.space_cuts(); camera.key(t, 'nodes["Space"].outputs[0].default_value', np.array([[1.0], [0.0], [1.0]]), np.array([1, a + 1, b + 1], np.float32), single=True, interp='CONSTANT')


if __name__ == '__main__':
    """test scene without the city: python orbit.py -> cache/orbit.blend"""
    import city, look, build as B; reset(); S = bpy.context.scene; C = coll('ORBIT'); build(C); city.sky(S); space_sky(S.world); camera.bake(S, coll('CAMERA')); [B.visibility([type('one', (), dict(all_objects=[bpy.data.objects[n]]))], on) for n, on in shown().items()]; S.frame_start, S.frame_end = 1, camera.FRAMES; look.cycles(S, 32, (960, 540), mblur=True); look.compositor(S); camera.key(S, 'view_settings.exposure', camera.T_()['exposure'][:, None], np.arange(1, camera.FRAMES + 1, dtype=np.float32), single=True); save(f'{CACHE}/orbit.blend')
