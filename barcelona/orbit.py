"""The first and the last seconds of the film: the earth at night from space, the plunge towards Barcelona through a cloud, and the way back up into the sunrise behind the edge of the globe.
Real coast lines, real towns, real streets. Inside the cloud the modelled city takes over (camera.space_cuts) and everything in here is hidden."""
import hashlib, inspect, math, os
import numpy as np, bpy, shapely
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter
from kit import *
import rasters, camera, geo

R_E = 6371.0; MAPS = ((3600.0, 6144), (420.0, 6144), (110.0, 6144), (30.0, 6144)); RANGE = 3.0      # half width in km, pixels; light is stored logarithmically over RANGE decades
POWER = 12.0; GAIN = {420.0: 4.2, 110.0: 2.2, 30.0: 1.0}; FADE = {420.0: (500, 1100), 110.0: (120, 260), 30.0: (30, 70)}      # brightness of the maps; a finer map gives way to the coarser one between these distances of the eye (km)


def noise2(n, cells, seed, octaves=5):
    r = np.random.default_rng(seed); out = np.zeros((n, n), np.float32); a = 1.0
    for o in range(octaves): k = cells * 2 ** o; q = Image.fromarray(r.random((k + 3, k + 3)).astype(np.float32)).resize((n, n), Image.BICUBIC); out += a * (np.asarray(q) - .5); a *= .52
    return out


def relief(H, n):
    """hills and valleys in the moonlight, the same ones in every map, and the real ones around Barcelona"""
    r = np.random.default_rng(11); px = 2 * H / n; h = np.zeros((n, n), np.float32); m = 1.0
    for o in range(14):
        c = 260.0 / 1.9 ** o; T = r.random((512, 512)).astype(np.float32)
        if c < 2 * px: break
        i0 = math.floor(-H / c) - 2; i = np.arange(i0, i0 + math.ceil(2 * H / c) + 6) % 512; b = -H / c - i0 + .5; q = np.asarray(Image.fromarray(T[np.ix_(i, i)]).resize((n, n), Image.BICUBIC, box=(b, b, b + 2 * H / c, b + 2 * H / c)))
        if o == 0: m = np.clip((q - .35) * 3, .15, 1)
        else: h += (1 - np.abs(2 * q - 1)) * np.float32(c ** .93)
    out = np.empty_like(h)
    for k in range(0, n, 512): g = h[max(k - 1, 0):k + 513]; gy, gx = np.gradient(g, px); q = (gx * .8 + gy * .6)[(k > 0):][:min(512, n - k)]; out[k:k + 512] = np.clip(.40 + .15 * q * m[k:k + 512], 0, 1)
    if H < 120:
        with np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data/terrain.npz')) as t: x, y, z = t['x'] / 1000, t['y'] / 1000, t['zraw'][::-1]
        gy, gx = np.gradient(z, 40.0); q = np.clip(.40 + 1.1 * (gx * .8 + gy * .6) + z * .0003, 0, 1).astype(np.float32); e = np.minimum(np.minimum(np.arange(len(x)), np.arange(len(x))[::-1])[None], np.minimum(np.arange(len(y)), np.arange(len(y))[::-1])[:, None]) * .04; w = np.clip(e / 2.5, 0, 1).astype(np.float32); X, Y = int((x[0] + H) / px), int((H - y[-1]) / px); size = int((x[-1] - x[0]) / px), int((y[-1] - y[0]) / px)
        q, w = (np.asarray(Image.fromarray(v).resize(size, Image.BICUBIC)) for v in (q, w)); j = slice(Y, Y + size[1]), slice(X, X + size[0]); out[j] = out[j] * (1 - w) + q * w
    return out


def lights(town, pop, a, b, L):
    """every street lamp within 440 km as (x, y, strength, white): the real streets of Barcelona, a street grid for every other town, the roads in between, harbour, airport and ships"""
    rng = np.random.default_rng(3); r = rasters.load('roads'); cn = [str(x) for x in r['classes']]; W = dict(motorway=3.2, trunk=3.0, primary=2.4, secondary=1.8, tertiary=1.2, residential=.55, living_street=.35, unclassified=.4, pedestrian=.6); out = []
    c = r['co'].astype(float) / 1000; own = np.repeat(np.arange(len(r['cls'])), np.diff(r['off'])); w = np.array([W.get(x, 0) for x in cn])[r['cls']]; k = np.where((own[1:] == own[:-1]) & (w[own[1:]] > 0))[0]; l = np.hypot(*(c[k + 1] - c[k]).T); k = np.repeat(k, (l / .028 + rng.random(len(l))).astype(int)); p = c[k] + (c[k + 1] - c[k]) * rng.random(len(k))[:, None] + rng.normal(0, .003, (len(k), 2)); w = w[own[k + 1]]
    # the street data ends at a straight line; there both kinds of streets melt into each other
    def share(q): x, y = q.T; e = np.minimum(np.minimum(x + 9.4, y + 5.6), 7.0 - y) + .8 * np.sin(1.7 * x + .9 * np.sin(1.3 * y)) * np.cos(1.9 * y + .7 * x); e = np.clip((e - .2) / 2.2, 0, 1); return e * e * (3 - 2 * e)
    f = rng.random(len(p)) < share(p); L = L[rng.random(len(L)) < share(L[:, :2] / 1000)]; led = lambda q, hi: rng.random(len(q)) < np.where(np.sin(2.3 * q[:, 0] + 1.7 * np.sin(1.1 * q[:, 1])) * np.cos(1.9 * q[:, 1] - 1.2 * np.sin(1.4 * q[:, 0])) > hi, .80, .05); out.append(np.c_[p, w * 1.3 * rng.uniform(.5, 1.5, len(k)), led(p, np.where(w > 2, -.05, .55))][f]); out.append(np.c_[L[:, :2] / 1000, .42 * L[:, 3], led(L[:, :2] / 1000, .45)])
    real = np.clip(gaussian_filter(np.histogram2d(*p.T, bins=256, range=[[-32, 32]] * 2)[0], 1.6) / 8, 0, 1); inside = lambda q: rng.random(len(q)) < real[tuple(np.clip((q.T + 32) * 4, 0, 255).astype(int))] * (np.abs(q) < 32).all(1) * share(q)
    # towns: every light snaps to its own turned grid of streets, every fifth street is a bright avenue
    f = (np.abs(town) < 440).all(1); f[f] = (share(town[f]) < .6) | (np.abs(town[f]) > 11).any(1); t, q_ = town[f], pop[f]; q = q_; A = q / np.interp(q, [2e3, 2e4, 1e5], [2600, 5200, 9000]); sg = np.sqrt(A / 6.28) * 1.15; k = np.repeat(np.arange(len(t)), np.clip(A * 560, 12, 60000).astype(int)); n = len(k); g = rng.normal(0, 1, (n, 2)); g *= (np.hypot(*g.T) ** .25)[:, None] * sg[k][:, None]
    gr = rng.uniform(.10, .17, len(t))[k]; av = rng.random(n) < .34; j = (rng.random(n) < .5).astype(int); step = gr * np.where(av, 5, 1); i = np.arange(n); g[i, j] = np.round(g[i, j] / step) * step + rng.normal(0, .004, n); ph, an = rng.uniform(0, 6.28, (2, len(t))); g += (.10 * sg[k] * np.sin(1.9 * g[:, ::-1].T / sg[k] + ph[k])).T; ca, sa = np.cos(an)[k], np.sin(an)[k]; p = t[k] + np.c_[ca * g[:, 0] - sa * g[:, 1], sa * g[:, 0] + ca * g[:, 1]]
    with np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data/terrain.npz')) as d: x0, y0, z = d['x'][0], d['y'][0], d['z']
    u = ((p * 1000 - (x0, y0)) / 40).round().astype(int); m = (u >= 0).all(1) & (u[:, 0] < z.shape[1]) & (u[:, 1] < z.shape[0]); high = np.zeros(n); q = u[m]; e = np.minimum(np.minimum(q[:, 0], z.shape[1] - 1 - q[:, 0]), np.minimum(q[:, 1], z.shape[0] - 1 - q[:, 1])) / 62; high[m] = np.clip((z[q[:, 1], q[:, 0]] - 90) / 90, 0, .98) * np.clip(e, 0, 1); f = ~inside(p) & (rng.random(n) > high); out.append(np.c_[p, np.where(av, 2.0, .60) * np.interp(q_[k], [2e3, 3e4, 1e5], [1.0, 1.35, 1.9]) * rng.uniform(.4, 1.6, n), rng.random(n) < np.where(rng.random(len(t)) < .24, .85, .05)[k]][f])
    f = (np.abs(town[a]) < 440).all(1); a, b = a[f], b[f]; s = np.minimum(pop[a], pop[b]); ln = np.hypot(*(town[b] - town[a]).T); k = np.repeat(np.arange(len(a)), (ln / .035).astype(int) + 1); u = rng.random(len(k)); d = (town[b] - town[a])[k]; bend = np.sin(u * math.pi) * (rng.random(len(a))[k] - .5) * .22 + .012 * np.sin(u * 23 + k); p = town[a[k]] + d * u[:, None] + np.c_[-d[:, 1], d[:, 0]] * bend[:, None]; f = ~inside(p); out.append(np.c_[p, rng.exponential(1, len(k)) * np.interp(np.log10(np.maximum(s, 10)), [2.5, 3.5, 4.5, 5.2], [.10, .28, 1.0, 1.7])[k], rng.random(len(k)) < np.where(rng.random(len(a)) < .25, .8, .04)[k]][f])
    line = lambda q0, q1, m, w, white=1.0: out.append(np.c_[np.linspace(geo.P(*q0), geo.P(*q1), m) / 1000, np.full(m, w), np.full(m, white)]); blob = lambda q, s_, m, w, white=1.0: out.append(np.c_[np.asarray(geo.P(*q)) / 1000 + rng.normal(0, s_, (m, 2)), rng.uniform(.4, 1.6, m) * w, rng.random(m) < white])
    for q0, q1 in (((41.2931, 2.0653), (41.3056, 2.1033)), ((41.2822, 2.0741), (41.2918, 2.1033)), ((41.2877, 2.0847), (41.3098, 2.0947))): line(q0, q1, 90, 3.0)
    blob((41.2890, 2.0720), .30, 500, 2.0, .8); blob((41.3440, 2.1480), .55, 900, 1.8, .7); blob((41.3300, 2.1560), .45, 700, 2.0, .8); blob((41.3560, 2.1680), .30, 400, 1.6, .6); blob((41.3809, 2.1228), .10, 260, 4.0, 1.0)
    p = np.r_[np.asarray(geo.P(41.345, 2.215)) / 1000 + rng.normal(0, 1, (46, 2)) * (3.0, 3.6), rng.uniform(-430, 430, (2600, 2))]; ships = np.c_[p, rng.uniform(3, 9, len(p)), rng.random(len(p)) < .7]; return np.concatenate(out).astype(np.float32), ships.astype(np.float32)


def earth_maps():
    """four square maps around Barcelona, each with light, land, relief and the share of white light"""
    fn = [f'{CACHE}/earth{i}.png' for i in range(len(MAPS))]
    key = hashlib.sha1(repr((MAPS, POWER, GAIN, os.path.exists(f'{CACHE}/lamps.npy'), [inspect.getsource(f) for f in (noise2, relief, lights, earth_maps)])).encode()).hexdigest(); kf = f'{CACHE}/earth.key'
    if all(map(os.path.exists, fn)) and os.path.exists(kf) and open(kf).read() == key: return fn
    D = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data/earth.npz')); rng = np.random.default_rng(3); town, pop = D['town'].astype(float), D['pop'].astype(float); rad = .022 * np.maximum(pop, 500) ** .42
    # roads between neighbouring towns
    from scipy.spatial import cKDTree
    tr = cKDTree(town); dd, ii = tr.query(town, k=9); big = pop[ii] > pop[:, None] * .8; E = []
    for j in range(1, 9): m = (dd[:, j] < 45) & (dd[:, j] > .8) & (big[:, j] | (j < 3)) & (big[:, 1:j].sum(1) < 3); E.append(np.c_[np.where(m)[0], ii[m, j], dd[m, j]])
    E = np.concatenate(E); a, b = E[:, 0].astype(int), E[:, 1].astype(int); L = np.load(f'{CACHE}/lamps.npy') if os.path.exists(f'{CACHE}/lamps.npy') else np.zeros((0, 6)); near, ships = lights(town, pop, a, b, L); sea = shapely.unary_union([shapely.Polygon(q[0], q[1:]) for _, q in rasters.polys(rasters.load('sea'))]).buffer(0)
    for (H, n), f in zip(MAPS, fn):
        px = 2 * H / n; to = lambda p: ((p[:, 0] + H) / px, (H - p[:, 1]) / px); img = Image.new('L', (n, n), 0); dr = ImageDraw.Draw(img)
        for i in range(len(D['hole'])): p = D['co'][D['off'][i]:D['off'][i + 1]]; x, y = to(p.astype(float)); x, y = np.clip(x, -9e3, n + 9e3), np.clip(y, -9e3, n + 9e3); dr.polygon(list(zip(x, y)), fill=0 if D['hole'][i] else 255)
        if H < 120:      # the exact coast of the city model replaces the coarse one
            box = shapely.box(-16000, -13000, 15000, 14000); q = lambda g, c: [dr.polygon(list(zip(*to(np.asarray(e.exterior.coords) / 1000))), fill=c) for e in (g.geoms if hasattr(g, 'geoms') else [g]) if e.geom_type == 'Polygon']; q(box, 255); q(sea.intersection(box), 0)
        land = gaussian_filter(np.asarray(img, np.float32) / 255, .7); I = np.zeros((n, n), np.float32); C = np.zeros((n, n), np.float32)
        def splat(p, w, to_=None):
            x, y = to(p); x, y = np.floor(x).astype(int), np.floor(y).astype(int); k = (x >= 0) & (x < n) & (y >= 0) & (y < n); np.add.at(I if to_ is None else to_, (y[k], x[k]), np.broadcast_to(w, k.shape)[k])
        if H > 1000:
            m = np.clip(pop / 420, 4, 60000).astype(int); k = np.repeat(np.arange(len(town)), m); g = rng.normal(0, 1, (len(k), 2)); g *= (np.hypot(*g.T) ** .35 * rad[k] * .62)[:, None]; splat(town[k] + g, (pop[k] / m[k]) * rng.uniform(.3, 1.7, len(k)) / px ** 2 * .0011)
            e = np.minimum(pop[a], pop[b]) > 6000; aa, bb, ln = a[e], b[e], E[e, 2]; k = np.repeat(np.arange(len(aa)), np.maximum(ln / (px * .8), 2).astype(int)); u = rng.random(len(k)); d = town[bb[k]] - town[aa[k]]; bend = np.sin(u * math.pi) * (rng.random(len(aa))[k] - .5) * .22 + .012 * np.sin(u * 23 + k); splat(town[aa[k]] + d * u[:, None] + np.c_[-d[:, 1], d[:, 0]] * bend[:, None], rng.exponential(1, len(k)) * np.log10(np.maximum(np.minimum(pop[aa], pop[bb]), 10))[k] * .085); C = I * np.clip(.22 + 1.2 * noise2(n, 400, 8, 2), 0, .8); g1, g2 = .55, .22
        else:
            k = POWER * GAIN[H] * (30.0 / H * n / 6144) ** 2; splat(near[:, :2], near[:, 2] * k); j = near[:, 3] > .5; splat(near[j, :2], near[j, 2] * k, C); g1, g2 = .14, .045
        q = np.clip(land * 1.4, .02, 1); I *= q; C *= q
        if H < 1000: x = ships; u, v = to(x); ok = (u >= 0) & (u < n) & (v >= 0) & (v < n); x = x[ok]; u, v = to(x); x = x[land[v.astype(int), u.astype(int)] < .3]; splat(x[:, :2], x[:, 2] * k * 4); j = x[:, 3] > .5; splat(x[j, :2], x[j, 2] * k * 4, C)
        glow = lambda I: gaussian_filter(I, .55) * 1.6 + gaussian_filter(I, 3.0) * g1 + gaussian_filter(I, 12) * g2; I = glow(I); C = glow(C) / np.maximum(I, 1e-4); v = np.clip(np.log10(1 + I * (10 ** RANGE - 1) / 60) / RANGE, 0, 1)
        Image.fromarray((np.stack([v, land, relief(H, n), np.clip(C, 0, 1)], -1) * 255).astype(np.uint8)).save(f, compress_level=3); print('earth map', H, 'km', 'mean light %.4f' % I.mean(), 'in the city %.2f' % I[int((H - 2) / px):int((H + 2) / px) + 1, int((H - 2) / px):int((H + 2) / px) + 1].mean(), flush=True)
    open(kf, 'w').write(key); return fn


def earth_material(fn):
    def sh(nt):
        ae = nt.attr('ae', 'Vector'); s = nt.sep(ae); d = nt.vmath('LENGTH', ae); D = nt.mul(nt.node('ShaderNodeCameraData').outputs['View Distance'], .001); v = land = rel = tint = None
        for (H, n), f in zip(MAPS, fn):
            im = bpy.data.images.load(f, check_existing=True); im.colorspace_settings.name = 'Non-Color'; im.alpha_mode = 'CHANNEL_PACKED'; tx = nt.node('ShaderNodeTexImage', image=im, extension='EXTEND', interpolation='Linear'); nt.put(tx.inputs[0], nt.xyz(nt.add(nt.div(s[0], 2 * H), .5), nt.add(nt.div(s[1], 2 * H), .5), 0)); q = nt.node('ShaderNodeSeparateColor'); nt.L.new(tx.outputs[0], q.inputs[0]); c = (*q.outputs[:3], tx.outputs[1])
            if v is None: v, land, rel, tint = c; continue
            w = nt.mul(nt.maprange(d, H * .72, H * .97, 1, 0, 'SMOOTHSTEP'), nt.maprange(D, *FADE[H], 1, 0, 'SMOOTHSTEP')); v, land, rel, tint = (nt.mixf(w, a, b) for a, b in zip((v, land, rel, tint), c))
        I = nt.mul(nt.sub(nt.math('POWER', 10.0, nt.mul(v, RANGE)), 1.0), 60 / (10 ** RANGE - 1)); lit = nt.mix(nt.maprange(tint, .10, .70, 0, 1), nt.mix(nt.math('MINIMUM', nt.mul(I, .035), 1.0), (1.0, .34, .060), (1.0, .60, .26)), (.66, .82, 1.0)); lit = nt.vmath('SCALE', lit, scale=nt.mul(nt.mul(I, .24), nt.maprange(nt.math('LOGARITHM', nt.math('MAXIMUM', D, .001), 10.0), 1.2, 3.1, .55, 1.0)))
        cl = nt.mul(nt.maprange(nt.noise(nt.vmath('SCALE', ae, scale=.0021), 1.0, 9, .60), .50, .74, 0, 1, 'SMOOTHSTEP'), nt.maprange(d, 60, 330, 0, 1, 'SMOOTHSTEP')); base = nt.mix(land, nt.mix(rel, (.0016, .0036, .0085), (.0030, .0062, .0135)), nt.mix(rel, (.0030, .0040, .0062), (.0230, .0255, .0310)))
        # the moon on the sea, and the first sun
        g = nt.node('ShaderNodeNewGeometry'); r = nt.vmath('REFLECT', nt.vmath('SCALE', g.outputs['Incoming'], scale=-1.0), g.outputs['Normal']); wave = nt.maprange(nt.noise(nt.vmath('MULTIPLY', ae, (.012, .040, 1.0)), 1.0, 8, .68), .30, .70, .62, 1.35); m = nt.math('MAXIMUM', nt.vmath('DOT_PRODUCT', r, tuple(moon_dir())), 0.0); shine = nt.vmath('SCALE', (.50, .64, .90), scale=nt.add(nt.mul(nt.math('POWER', m, 90.0), .026), nt.mul(nt.math('POWER', m, 14.0), .013)))
        on = nt.node('ShaderNodeValue'); on.name = 'Dawn'; m = nt.math('MAXIMUM', nt.vmath('DOT_PRODUCT', r, tuple(sun_dir())), 0.0); shine = nt.mix(1.0, shine, nt.vmath('SCALE', (1.0, .46, .16), scale=nt.mul(on.outputs[0], nt.add(nt.mul(nt.math('POWER', m, 900.0), .9), nt.mul(nt.math('POWER', m, 90.0), .10)))), 'ADD', False); base = nt.mix(1.0, base, nt.vmath('SCALE', shine, scale=nt.mul(wave, nt.inv(land))), 'ADD', False)
        c = nt.mix(1.0, base, lit, 'ADD', False); return nt.emission(nt.mix(nt.mul(cl, .80), c, nt.mix(.13, nt.mix(rel, (.022, .027, .036), (.050, .057, .070)), lit)), 1.0)
    m = mat('Earth Night', sh); m['nofog'] = 1; dawn_key(m); return m


def dawn_key(m):
    f = np.arange(1, camera.FRAMES + 1, 12, dtype=np.float32); x = np.clip((f / camera.FPS - camera.T_CLIMB - 9) / 6, 0, 1)[:, None]; camera.key(m.node_tree, 'nodes["Dawn"].outputs[0].default_value', x * x * (3 - 2 * x), f, single=True)


def air_key(m):
    """the glow lives on the outside of the atmosphere: it fades in and out while the camera passes through, instead of jumping"""
    f = np.arange(1, camera.FRAMES + 1, 4); h = np.linalg.norm(camera.T_()['pos'][f - 1] + (0, 0, R_E * 1000), axis=1) / 1000 - R_E; x = np.clip((h - 135) / 420, 0, 1)[:, None]; camera.key(m.node_tree, 'nodes["Air On"].outputs[0].default_value', x * x * (3 - 2 * x), f.astype(np.float32), single=True)


def moon_dir():
    """where the moon has to stand to glitter on the sea in the first pictures"""
    T = camera.T_(); i = int(1.3 * camera.FPS); M = np.array(camera.matrix(T, i)); d = M[:3, :3] @ np.array([-.12 * 36 / T['lens'][i] / 2, -.50 * 20.25 / T['lens'][i] / 2, -1.0]); d /= np.linalg.norm(d); o = T['pos'][i] + (0, 0, R_E * 1000); b = o @ d; q = o + d * (-b - math.sqrt(b * b - o @ o + (R_E * 1000) ** 2)); n = q / np.linalg.norm(q); return d - 2 * n * (d @ n)


sun_dir = lambda: camera.sunrise()      # the sun has just set in Barcelona; from space it comes up again behind the edge of the earth


def air_material():
    """glowing rim of the atmosphere, computed from how close each line of sight passes the ground; it burns where the sun comes up"""
    def sh(nt):
        g = nt.node('ShaderNodeNewGeometry'); c = nt.vmath('DOT_PRODUCT', g.outputs['Normal'], g.outputs['Incoming']); b = nt.mul(nt.math('SQRT', nt.math('MAXIMUM', nt.inv(nt.mul(c, c)), 0.0)), R_E + 130.0); h = nt.sub(b, R_E); up = nt.math('EXPONENT', nt.mul(nt.math('MAXIMUM', h, 0.0), -1 / 15.0)); dn = nt.math('EXPONENT', nt.mul(nt.math('MINIMUM', h, 0.0), 1 / 150.0)); band = nt.sub(h, 88.0); gl = nt.math('EXPONENT', nt.mul(nt.mul(band, band), -1 / 110.0))
        q = nt.vmath('DOT_PRODUCT', nt.vmath('SCALE', g.outputs['Incoming'], scale=-1.0), tuple(sun_dir())); on = nt.node('ShaderNodeValue'); on.name = 'Dawn'; w1 = nt.mul(nt.math('EXPONENT', nt.mul(nt.inv(q), -9.0)), on.outputs[0]); w2 = nt.mul(nt.math('EXPONENT', nt.mul(nt.inv(q), -150.0)), on.outputs[0]); w3 = nt.mul(nt.math('EXPONENT', nt.mul(nt.inv(q), -1500.0)), on.outputs[0]); core = nt.mul(up, dn)
        col = nt.vmath('SCALE', nt.mix(nt.math('POWER', up, 3.0), (.05, .17, .52), (.32, .58, .85)), scale=nt.mul(core, nt.add(.34, nt.mul(w1, 2.4)))); low = nt.math('EXPONENT', nt.mul(nt.math('ABSOLUTE', nt.sub(h, 4.0)), -1 / 9.0)); col = nt.mix(1.0, col, nt.vmath('SCALE', (1.0, .36, .08), scale=nt.mul(low, nt.add(nt.mul(w2, 5.0), nt.mul(w3, 26.0)))), 'ADD', False); col = nt.mix(1.0, col, nt.vmath('SCALE', (.30, .42, .12), scale=nt.mul(gl, .070)), 'ADD', False); lit = nt.node('ShaderNodeValue'); lit.name = 'Air On'
        tr = nt.node('ShaderNodeBsdfTransparent').outputs[0]; return nt.mixsh(g.outputs['Backfacing'], nt.addsh(tr, nt.emission(col, lit.outputs[0])), tr)
    m = mat('Air Glow', sh); m['nofog'] = 1; dawn_key(m); air_key(m); return m


LAYERS, THICK = 21, 1500.0


def cloud_material():
    """a soft cloud made of thin sheets, the camera falls (and climbs) right through it"""
    def sh(nt):
        p = nt.node('ShaderNodeNewGeometry').outputs['Position']; s = nt.sep(nt.node('ShaderNodeTexCoord').outputs['Object']); d = nt.vmath('LENGTH', nt.xyz(s[0], s[1], 0.0)); D = nt.node('ShaderNodeCameraData').outputs['View Distance']; rag = nt.noise(nt.vmath('SCALE', p, scale=1 / 1500.), 1.0, 5, .60); patch = nt.maprange(nt.add(d, nt.mul(nt.sub(rag, .5), 5200.0)), 300, 3900, .42, 0, 'SMOOTHSTEP'); n = nt.noise(nt.vmath('MULTIPLY', p, (1 / 2300., 1 / 2300., 1 / 1500.)), 1.0, 9, .62); lay = nt.mul(nt.math('ABSOLUTE', s[2]), 1 / THICK); a = nt.maprange(nt.sub(nt.add(n, patch), nt.mul(lay, .20)), .555, .87, 0, .50, 'SMOOTHSTEP'); a = nt.mul(nt.mul(a, nt.maprange(d, 6000, 15000, 1, 0, 'SMOOTHSTEP')), nt.maprange(D, 26000, 70000, 1, 0, 'SMOOTHSTEP'))
        up = nt.maprange(s[2], -THICK, THICK * .7, 0, 1); col = nt.mix(up, (.150, .082, .044), (.050, .058, .082)); col = nt.vmath('SCALE', col, scale=nt.maprange(n, .35, .75, .50, 1.7)); return nt.mixsh(a, nt.node('ShaderNodeBsdfTransparent').outputs[0], nt.emission(col, 1.0))
    m = mat('Cloud Layer', sh); m['nofog'] = 1; return m


def cap(rings, seg, radius, z0):
    """part of a sphere around the city; 'ae' = distance along the ground (km) to the east and north"""
    a = np.linspace(0, 2 * math.pi, seg + 1)[:-1]; s = np.asarray(rings, float); t = s / R_E; x = np.outer(np.sin(t), np.cos(a)) * radius; y = np.outer(np.sin(t), np.sin(a)) * radius; z = np.repeat((-2 * np.sin(t / 2) ** 2 * radius)[:, None], seg, 1) + z0; ae = np.stack([np.outer(s, np.cos(a)), np.outer(s, np.sin(a)), np.zeros((len(s), seg))], -1); i, j = np.meshgrid(np.arange(len(s) - 1), np.arange(seg), indexing='ij'); k = (j + 1) % seg; F = np.stack([i * seg + j, (i + 1) * seg + j, (i + 1) * seg + k, i * seg + k], -1).reshape(-1, 4); return np.stack([x, y, z], -1).reshape(-1, 3), F, ae.reshape(-1, 3)


def build(C):
    fn = earth_maps(); V, F, ae = cap(np.r_[.01, np.geomspace(1, 7000, 190)], 360, R_E * 1000, -60.0); m = MB(); m.add((V, F), 0, smooth=True); o = m.obj('Earth', [earth_material(fn)], C); at = o.data.attributes.new('ae', 'FLOAT_VECTOR', 'POINT'); at.data.foreach_set('vector', ae.astype(np.float32).ravel())
    v, f = sphere(1.0, 256, 128); m = MB(); m.add((np.asarray(v), f), 0, smooth=True); a = m.obj('Atmosphere', [air_material()], C); a.scale = ((R_E + 130) * 1000,) * 3; a.location = (0, 0, -R_E * 1000); a.rotation_euler = (math.radians(90), 0, 0); m = MB(); s = 15500.0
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
    mw = nt.mul(nt.math('EXPONENT', nt.mul(nt.math('POWER', nt.math('ABSOLUTE', nt.add(nt.vmath('DOT_PRODUCT', d, (.42, .30, .86)), -.12)), 2.0), -26.0)), nt.maprange(nt.noise(d, 5.0, 8, .62), .40, .75)); col = nt.mix(1.0, col, nt.vmath('SCALE', (.012, .0125, .0165), scale=mw), 'ADD', False)
    # the sun climbs over the edge of the earth: its direction turns slowly around the horizon
    s0 = np.array(sun_dir()); u0 = camera.T_()['pos'][-1] + (0, 0, R_E * 1000); u0 = u0 - s0 * (u0 @ s0); u0 /= np.linalg.norm(u0); al = nt.node('ShaderNodeValue'); al.name = 'Sun Height'; q = nt.add(nt.mul(nt.vmath('DOT_PRODUCT', d, tuple(s0)), nt.math('COSINE', al.outputs[0])), nt.mul(nt.vmath('DOT_PRODUCT', d, tuple(u0)), nt.math('SINE', al.outputs[0]))); tt = np.linspace(camera.T_SUNRISE - .6, camera.SECONDS, 40); camera.key(t, 'nodes["Sun Height"].outputs[0].default_value', np.radians(np.interp(tt, [camera.T_SUNRISE - .6, camera.T_SUNRISE + .3, camera.T_SUNRISE + 2.4, camera.SECONDS], [-2.2, -1.25, -.45, .55]))[:, None], (tt * camera.FPS + 1).astype(np.float32), single=True); on = nt.node('ShaderNodeValue'); on.name = 'Sun'; r = nt.math('ARCCOSINE', nt.math('MINIMUM', q, 1.0)); disc = nt.maprange(r, .0052, .0062, 1, 0, 'SMOOTHSTEP'); halo = nt.add(nt.mul(nt.math('EXPONENT', nt.mul(r, -75.0)), 1.1), nt.mul(nt.math('EXPONENT', nt.mul(r, -14.0)), .085)); col = nt.mix(1.0, col, nt.vmath('SCALE', (1.0, .80, .56), scale=nt.mul(nt.add(nt.mul(disc, 420.0), halo), on.outputs[0])), 'ADD', False); half = camera.SECONDS / 2; camera.key(t, 'nodes["Sun"].outputs[0].default_value', np.array([[0.0], [1.0]]), np.array([1, half * camera.FPS], np.float32), single=True, interp='CONSTANT')
    v = nt.node('ShaderNodeValue'); v.name = 'Space'; nt.L.new(nt.mix(v.outputs[0], old, col), bg.inputs[0]); nt.L.new(nt.mixf(v.outputs[0], st0, 1.0), bg.inputs[1]); a, b = camera.space_cuts(); camera.key(t, 'nodes["Space"].outputs[0].default_value', np.array([[1.0], [0.0], [1.0]]), np.array([1, a + 1, b + 1], np.float32), single=True, interp='CONSTANT')


if __name__ == '__main__':
    """test scene without the city: python orbit.py -> cache/orbit.blend"""
    import city, look, build as B; reset(); S = bpy.context.scene; C = coll('ORBIT'); build(C); city.sky(S); space_sky(S.world); camera.bake(S, coll('CAMERA')); [B.visibility([type('one', (), dict(all_objects=[bpy.data.objects[n]]))], on) for n, on in shown().items()]; S.frame_start, S.frame_end = 1, camera.FRAMES; look.cycles(S, 32, (960, 540), mblur=True); look.compositor(S); camera.key(S, 'view_settings.exposure', camera.T_()['exposure'][:, None], np.arange(1, camera.FRAMES + 1, dtype=np.float32), single=True); save(f'{CACHE}/orbit.blend')
