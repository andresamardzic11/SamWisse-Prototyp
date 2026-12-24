"""The whole city as seen from the air: buildings, roofs, ground, hills, sea, street lamps, moving traffic, trees, sky."""
import sys, time
import numpy as np, shapely, mapbox_earcut as ec
import bpy
from kit import *
import mats, rasters, terrain, hero, flightplan as fp


def buildings(C):
    b = rasters.load('buildings'); co, ro, po, top, base, typ, bid, dist = [b[k] for k in ('co', 'ro', 'po', 'top', 'base', 'typ', 'bid', 'dist')]
    co = co.astype(np.float64); n = len(top); L = mats.lib()
    rs = np.random.default_rng(11).random(bid.max() + 2); npt = ro[po[1:]] - ro[po[:-1]]; own = np.repeat(np.arange(n), npt)
    ringown = np.repeat(np.arange(len(ro) - 1), np.diff(ro)); nxt = np.arange(len(co)) + 1; ends = ro[1:] - 1; nxt[ends] = ro[:-1]
    cx = np.bincount(own, co[:, 0]) / npt; cy = np.bincount(own, co[:, 1]) / npt; gz = terrain.zeff(cx, cy)
    # walls that street.py models in detail
    E = hero.edges(); hm = {(round(a[0], 1), round(a[1], 1)): 1 for a in E['p0']}; hrec = set(E['rec'].tolist()); hv = np.zeros(len(co), bool)
    hr = np.isin(own, list(hrec)); segs = {}
    for a, c, r in zip(E['p0'], E['p1'], E['rec']): segs.setdefault(int(r), []).append((a, c))
    for k in np.where(hr)[0]:
        m = (co[k] + co[nxt[k]]) / 2
        for a, c in segs[own[k]]:
            d = c - a; l2 = d @ d; t = (m - a) @ d / l2
            if -.02 < t < 1.02 and np.hypot(*(a + d * np.clip(t, 0, 1) - m)) < .4: hv[k] = True; break
    # shops only on streets with enough traffic
    r = rasters.load('roads'); cn = list(r['classes']); use = [i for i in range(len(r['cls'])) if cn[r['cls'][i]] in ('primary', 'secondary', 'tertiary', 'pedestrian', 'living_street', 'residential')]
    rt = shapely.STRtree([shapely.LineString(r['co'][r['off'][i]:r['off'][i + 1]]) for i in use]); mid = (co + co[nxt]) / 2; d = co[nxt] - co; ln = np.hypot(*d.T); nr = np.c_[d[:, 1], -d[:, 0]] / np.maximum(ln, 1e-6)[:, None]
    cand = np.where((dist[own] < 2600) & (ln > 3))[0]; hit = rt.query(shapely.points(mid[cand] + nr[cand] * 6), 'dwithin', 8.0)[0]; shop = np.zeros(len(co), np.float32); shop[cand[np.unique(hit)]] = 1
    cum = np.cumsum(ln) - ln; u0 = cum - cum[ro[ringown]]
    for tag, sel in (('Near', dist < 900), ('Mid', (dist >= 900) & (dist < 2600)), ('Far', dist >= 2600)):
        t0 = time.time(); vk = np.where(sel[own] & (ln > .02) & ~hv)[0]; o = own[vk]; z0 = base[o] + gz[o]; z1 = top[o] + gz[o]; low = np.where(base[o] > 1, z0, z0 - 6 * (gz[o] > .5) - .3)
        a, c = co[vk], co[nxt[vk]]; m = len(vk)
        V = np.stack([np.c_[a, low], np.c_[c, low], np.c_[c, z1], np.c_[a, z1]], 1).reshape(-1, 3); F = np.arange(4 * m).reshape(-1, 4)
        uv = np.stack([np.c_[u0[vk], low - z0], np.c_[u0[vk] + ln[vk], low - z0], np.c_[u0[vk] + ln[vk], z1 - z0], np.c_[u0[vk], z1 - z0]], 1)
        mb = MB(); mb.add((V, F), 0, uv=uv, bid=rs[bid[o]], bh=(top - base)[o], typ=typ[o].astype(np.float32), shop=shop[vk])
        # roofs: recessed below the parapet
        rv, rf, rb, k0 = [], [], [], 0
        for i in np.where(sel)[0]:
            s, e = ro[po[i]], ro[po[i + 1]]; p = co[s:e]; h = (ro[po[i] + 1:po[i + 1] + 1] - s).astype(np.uint32); t = ec.triangulate_float64(p, h).reshape(-1, 3).astype(np.int64)
            if len(t) == 0: continue
            z = top[i] + gz[i] - (.95 if top[i] - base[i] > 6 and dist[i] < 2600 else 0.0); rv.append(np.c_[p, np.full(len(p), z)]); rf.append(t + k0); rb.append(np.full(len(t), rs[bid[i]])); k0 += len(p)
        rv = np.concatenate(rv); rf = np.concatenate(rf); e1 = rv[rf[:, 1]] - rv[rf[:, 0]]; e2 = rv[rf[:, 2]] - rv[rf[:, 0]]; fl = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0] < 0; rf[fl] = rf[fl][:, ::-1]
        mb.add((rv, rf), 1, bid=np.concatenate(rb)); mb.obj('City ' + tag, [L['wall'], L['roof']], C); print('city', tag, sel.sum(), 'faces', mb.faces, round(time.time() - t0, 1), 's', flush=True)
    roof_clutter(C, b, gz, rs)


def roof_clutter(C, b, gz, rs):
    """Stair huts, chimneys, AC units, antennas and tanks on the flat roofs near the flight path."""
    rng = np.random.default_rng(5); co, ro, po = b['co'].astype(float), b['ro'], b['po']; H = MB(); L = mats.lib(); hut, ac, chim, ant, tank = [], [], [], [], []
    for i in np.where((b['dist'] < 1100) & (b['top'] > 9))[0]:
        p = co[ro[po[i]]:ro[po[i] + 1]]; pg = shapely.Polygon(p, [co[ro[k]:ro[k + 1]] for k in range(po[i] + 1, po[i + 1])]); A = pg.area
        if A < 45 or A > 900 and any(pg.contains(shapely.Point(fp.gran(*w))) for w in fp.ROOFS): continue
        inn = pg.buffer(-1.6)
        if inn.is_empty: continue
        x0, y0, x1, y1 = inn.bounds; z = b['top'][i] + gz[i] - .95; e = p[1] - p[0]; yaw = np.arctan2(e[1], e[0]); k = int(min(A / 70, 6) + min(max(A - 900, 0) / 110, 34)) + 1; q = rng.uniform((x0, y0), (x1, y1), (k * 5, 2)); q = q[shapely.contains_xy(inn, q[:, 0], q[:, 1])][:k + 2]
        for j, (x, y) in enumerate(q):
            m = T(x, y, z) @ R('z', yaw)
            if j == 0 and A > 90: hut.append(m @ T(0, 0, 1.35) @ S(rng.uniform(2.4, 3.6), rng.uniform(3, 5), 2.7))
            elif j % 4 == 1: chim.append(m @ T(0, 0, .8) @ S(.6, .9, 1.6))
            elif j % 4 == 2: ac.append(m @ T(0, 0, .55) @ S(1.1, .6, 1.1))
            elif j % 4 == 3: ant.append(m)
            else: tank.append(m @ T(0, 0, 1.0) @ S(.8, .8, 1.2))
    u = box(); H.many(u, hut, 0, bid=rng.random(len(hut))); H.many(u, chim, 0, bid=rng.random(len(chim))); H.many(u, ac, 1)
    a = MB(); a.add(cyl((0, 0, 0), (0, 0, 3.6), .035, n=4)); [a.add(box(1.3 - .12 * i, .03, .03, (0, 0, 3.4 - .28 * i))) for i in range(4)]
    for q, mt, uv, sm, at in a.ch: pass
    av = np.concatenate(a.v); [H.many((av, c[0]), ant, 2) for c in a.ch[:1]]; [H.many(box(1.3 - .12 * i, .03, .03, (0, 0, 3.4 - .28 * i)), ant, 2) for i in range(4)]
    H.many(cyl((0, 0, -.8), (0, 0, .8), 1.0, n=12), tank, 1)
    H.obj('Roof Clutter', [mat('Roof Hut', lambda nt: nt.bsdf(nt.ramp(nt.white(None, dims='1D', w=nt.mul(nt.attr('bid'), 99.0)), [(0, (.42, .30, .2)), (.4, (.5, .45, .38)), (.7, (.34, .16, .1))], 'CONSTANT'), .9)), mat('Metal Grey', color=(.4, .41, .42), rough=.55, metal=.3), mat('Metal Dark', color=(.05, .05, .055), rough=.5, metal=.6)], C)
    print('roof clutter', len(hut), len(chim), len(ac), len(ant), len(tank))


def ground(C):
    L = mats.lib(); s = rasters.load('sea'); sea = shapely.unary_union([shapely.Polygon(r[0], r[1:]) for _, r in rasters.polys(s)]).buffer(0)
    ext = shapely.box(-16000, -13000, 15000, 14000); land = shapely.simplify(ext.difference(sea), .5); mb = LAND = MB()

    def tri(g, z, mt, mb=None):
        mb = mb if mb is not None else LAND
        for q in (g.geoms if hasattr(g, 'geoms') else [g]):
            if q.geom_type != 'Polygon' or q.area < 20: continue
            rings = [np.asarray(r.coords)[:-1] for r in [q.exterior] + list(q.interiors)]; p = np.concatenate(rings); t = ec.triangulate_float64(p, np.cumsum([len(r) for r in rings]).astype(np.uint32)).reshape(-1, 3).astype(int)
            e1 = p[t[:, 1]] - p[t[:, 0]]; e2 = p[t[:, 2]] - p[t[:, 0]]; f = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0] < 0; t[f] = t[f][:, ::-1]; mb.add((np.c_[p, np.full(len(p), z)], t), mt)
    # docks and lakes are holes with their own water surface
    a = rasters.load('areas'); W = [shapely.Polygon(r[0]).buffer(0) for i, r in rasters.polys(a) if a['kind'][i] == 7 and terrain.zeff(*r[0].mean(0)) < .5]; W = shapely.unary_union([w for w in W if w.area > 30]); near = shapely.box(*rasters.OUTER[:4])
    import camera
    tri(land.difference(W).difference(shapely.unary_union(camera.openings() + fp.trench_holes())), 0.0, 0)
    # sloping shore so the land does not end in a knife edge
    for q in (land.geoms if hasattr(land, 'geoms') else [land]):
        for ring in [q.exterior] + list(q.interiors):
            r = np.asarray(ring.coords); r = r[(np.abs(r[:, 0]) < 14900) & (np.abs(r[:, 1]) < 12900)]
            if len(r) < 3: continue
            r = np.asarray(shapely.segmentize(shapely.LineString(r), 25.0).coords); t = np.gradient(r, axis=0); t /= np.maximum(np.hypot(*t.T), 1e-6)[:, None]; n = np.c_[t[:, 1], -t[:, 0]]
            if shapely.contains_xy(land, *(r[len(r) // 2] + n[len(r) // 2] * 3)): n = -n
            k = len(r); V = np.r_[np.c_[r, np.zeros(k)], np.c_[r + n * 9, np.full(k, -2.6)]]; i = np.arange(k - 1); mb.add((V, np.stack([i, i + 1, i + 1 + k, i + k], -1)), 0)
    mb.obj('Ground', [L['ground']], C)
    # hills
    gx, gy, z = terrain.grid_xyz(); ny, nx = z.shape; V = np.c_[gx.ravel(), gy.ravel(), z.ravel() + np.where(z.ravel() > .02, 0, -.6)]; i, j = np.meshgrid(np.arange(ny - 1), np.arange(nx - 1), indexing='ij'); F = np.stack([i * nx + j, i * nx + j + 1, (i + 1) * nx + j + 1, (i + 1) * nx + j], -1).reshape(-1, 4)
    F = F[(z.ravel()[F] > .02).any(1)]; hm = MB(); hm.add((V, F), 0, smooth=True); hm.obj('Hills', [L['hill']], C)
    wm = MB(); R_ = 45000; sq = shapely.box(-R_, -R_, R_, R_).difference(shapely.unary_union([shapely.box(-900, -500, 900, 1500), shapely.LineString([fp.gran(fp.TRENCH[0] - 90, 0), fp.gran(fp.TRENCH[1] + 90, 0)]).buffer(30, cap_style='flat')])); tri(sq, -1.3, 0, wm); wm.obj('Sea', [L['sea']], C)


FAR = 380.0      # metres from the flight path


def dist_to_path(p):
    return shapely.distance(shapely.points(p[:, 0], p[:, 1]), shapely.LineString(fp.PLAN_LINE))


def glint_group():
    """Lamps as points of light that never get smaller than about one pixel, so they glitter without flickering."""
    g = bpy.data.node_groups.new('Glints', 'GeometryNodeTree'); g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry'); g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    nt = NT(g); gi = nt.node('NodeGroupInput'); go = nt.node('NodeGroupOutput'); cam = nt.node('GeometryNodeInputActiveCamera'); oi = nt.node('GeometryNodeObjectInfo', transform_space='RELATIVE'); nt.L.new(cam.outputs[0], oi.inputs[0])
    d = nt.vmath('DISTANCE', nt.node('GeometryNodeInputPosition').outputs[0], oi.outputs['Location']); r = nt.math('MAXIMUM', nt.mul(d, .00042), gn_named(nt, 'rad'))
    sm = nt.node('GeometryNodeSetMaterial'); sm.inputs['Material'].default_value = bpy.data.materials['Lamp Glint']
    sa = nt.node('GeometryNodeStoreNamedAttribute', data_type='FLOAT', domain='POINT'); nt.L.new(gi.outputs[0], sa.inputs['Geometry']); sa.inputs['Name'].default_value = 'dim'; q = nt.div(gn_named(nt, 'rad'), r); nt.L.new(nt.mul(q, q), sa.inputs['Value'])
    mp = nt.node('GeometryNodeMeshToPoints'); nt.L.new(sa.outputs[0], mp.inputs['Mesh']); nt.L.new(r, mp.inputs['Radius']); nt.L.new(mp.outputs[0], sm.inputs[0]); nt.L.new(sm.outputs[0], go.inputs[0]); return g     # one point cloud instead of 85,000 objects


def lamps(C):
    L = np.load(f'{rasters.CACHE}/lamps.npy'); d = dist_to_path(L); hz = shapely.unary_union(hero.ZONES).buffer(-14); gs, go = fp.to_gran(L[:, :2]); keep = ~shapely.contains_xy(hz, L[:, 0], L[:, 1]) & (L[:, 5] > 0) & ~((np.abs(go) < fp.TRENCH[2] + .6) & (gs > fp.TRENCH[0] - 3) & (gs < fp.TRENCH[1] + 3)); L = L[keep]; d = d[keep]; rng = np.random.default_rng(2)
    f = (d < 4200) | (rng.random(len(d)) < .6); L = L[f]; z = terrain.zeff(L[:, 0], L[:, 1]) + L[:, 2]
    tint = nt_kelvin_vec(L[:, 4])

    def sh(nt):
        return nt.emission(nt.attr('tint', 'Vector'), nt.mul(nt.mul(nt.attr('dim'), nt.attr('pw')), 130.0))
    m = mat('Lamp Glint', sh); m.cycles.emission_sampling = 'NONE'
    me = points_mesh('Lamp Points', np.c_[L[:, :2], z], rad=np.full(len(L), .19), pw=L[:, 3], tint=tint); o = bpy.data.objects.new('City Lamps', me); C.objects.link(o); md = o.modifiers.new('g', 'NODES'); md.node_group = glint_group(); print('lamp glints', len(L))


def nt_kelvin_vec(k):
    u, i = np.unique(k, return_inverse=True); return np.array([kelvin(x) for x in u])[i]


def far_car_lib():
    lib = lib_coll('LIB far cars'); body = [(.55, .55, .57), (.03, .03, .035), (.5, .5, .5), (.16, .02, .02), (.02, .05, .14), (.62, .62, .6)]; gl = mat('Car Glass Far', color=(.01, .012, .015), rough=.1); hl = emat('Far Headlight', (1.0, .93, .80), 60, False); tl = emat('Far Taillight', (1.0, .035, .015), 26, False)
    pool = mat('Far Headlight Pool', lambda nt: nt.addsh(nt.emission((1.0, .92, .78), nt.mul(nt.mul(nt.maprange(nt.sep(nt.node('ShaderNodeTexCoord').outputs['Object'])[0], 2.2, 11.0, 1, 0, 'SMOOTHERSTEP'), nt.maprange(nt.math('ABSOLUTE', nt.sep(nt.node('ShaderNodeTexCoord').outputs['Object'])[1]), .3, 2.0, 1, 0, 'SMOOTHERSTEP')), .16)), nt.node('ShaderNodeBsdfTransparent').outputs[0])); pool.cycles.emission_sampling = 'NONE'
    for i, c in enumerate(body):
        mb = MB(); mb.add(box2(-2.15, -.88, .3, 2.15, .88, .85)); mb.add(box2(-1.6, -.75, .85, .9, .75, 1.42), 1)
        for y in (-.62, .62): mb.add(box2(2.1, y - .2, .55, 2.2, y + .2, .74), 2); mb.add(box2(-2.2, y - .2, .6, -2.1, y + .2, .78), 3)
        mb.add((np.array([[2.2, -2, .06], [11, -2, .06], [11, 2, .06], [2.2, 2, .06]]), np.array([[0, 1, 2, 3]])), 4)
        lib_obj(lib, f'farcar{i:02d}', mb, [mat(f'Far Paint {i}', color=c, rough=.3, spec=.6), gl, hl, tl, pool])
    b = MB(); b.add(box2(-6, -1.27, .35, 6, 1.27, 3.1)); b.add(box2(-5.9, -1.29, 1.3, 5.9, 1.29, 2.5), 1)
    for y in (-.9, .9): b.add(box2(5.98, y - .2, .6, 6.06, y + .2, .85), 2); b.add(box2(-6.06, y - .15, .7, -5.98, y + .15, 1.0), 3)
    lib_obj(lib, 'farcar99', b, [mat('Far Bus', color=(.5, .03, .03), rough=.4), emat('Far Bus Window', (1.0, .9, .72), 1.6, False), hl, tl])
    # low-floor tram, five short modules that follow the curved track one by one
    tm = [mat('Tram White', color=(.72, .74, .72), rough=.3, coat=.5), mat('Tram Green', color=(.02, .30, .16), rough=.35), emat('Tram Window', (1.0, .95, .84), 3.4, False), hl, tl]
    for j, (a, c) in enumerate(((-3.2, 3.9), (-3.2, 3.2), (-3.9, 3.2))):
        m = MB(); m.add(box2(a, -1.32, .30, c, 1.32, 1.05)); m.add(box2(a, -1.30, 1.05, c, 1.30, 2.55), 2); m.add(box2(a, -1.32, 2.55, c, 1.32, 3.25), 1); m.add(box2(a + .4, -.9, 3.25, c - .4, .9, 3.6))
        for x in np.arange(a + .1, c, 1.42): [m.add(box2(x, s_ * 1.31 - .02, 1.05, x + .16, s_ * 1.31 + .02, 2.55), 1) for s_ in (-1, 1)]
        if j == 0: [m.add(box2(c, y - .2, .75, c + .06, y + .2, .95), 3) for y in (-.85, .85)]; m.add(box2(c - .02, -1.0, 2.62, c + .05, 1.0, 2.95), 2)
        if j == 2: [m.add(box2(a - .06, y - .15, .75, a, y + .15, 1.0), 4) for y in (-.95, .95)]
        lib_obj(lib, f'fartram{j}', m, tm)
    return lib


def traffic(C):
    """Cars streaming along the real street network in the real one-way directions (seen from the air)."""
    r = rasters.load('roads'); cn = list(r['classes']); grp = {}
    dens = dict(motorway=20, trunk=20, primary=26, secondary=32, tertiary=44, residential=95, unclassified=120, living_street=300); spd = dict(motorway=22, trunk=20, primary=12.5, secondary=11.5, tertiary=10.5, residential=8.5, unclassified=8, living_street=4)
    for i in range(len(r['cls'])):
        c = cn[r['cls'][i]]
        if c in dens: grp.setdefault((c, bool(r['oneway'][i]), str(r['names'][i])), []).append(shapely.LineString(r['co'][r['off'][i]:r['off'][i + 1]]))
    P0 = shapely.LineString(fp.PLAN_LINE); lines = []; hz = shapely.unary_union(hero.ZONES).buffer(30)
    for (c, ow, nm), g in grp.items():
        m = shapely.line_merge(shapely.MultiLineString(g), directed=True) if len(g) > 1 else g[0]
        for q in (m.geoms if hasattr(m, 'geoms') else [m]):
            q = q.difference(hz) if q.intersects(hz) else q   # modelled traffic takes over where the camera is close
            lines += [(w, c, ow) for w in (q.geoms if hasattr(q, 'geoms') else [q]) if w.length > 70 and w.distance(P0) < 5200]
    rng = np.random.default_rng(9); cur = [np.asarray(shapely.segmentize(q, 30.0).coords) for q, _, _ in lines]; ci, s0, sp, lat, ln = [], [], [], [], []
    for k, (q, c, ow) in enumerate(lines):
        dn = dens[c] * (1.0 if q.distance(P0) < 2500 else 1.9); n = rng.poisson(q.length / dn); w = rasters.load('roads')['widths'][cn.index(c)]; lanes = 1 if w < 7.5 else 2 if w < 10 else 3
        for _ in range(n):
            back = (not ow) and rng.random() < .5; v = spd[c] * rng.uniform(.75, 1.15)
            ln_ = rng.integers(lanes); off = (ln_ - (lanes - 1) / 2) * 3.0 if ow else -(1.6 + 3.0 * (ln_ % max(1, lanes - 1))) * (-1 if back else 1)
            ci.append(k); s0.append(rng.uniform(0, q.length)); sp.append(-v if back else v); lat.append(off); ln.append(q.length)
    tram = {}; k0 = len(cur)     # tram lines T4, T5, T6 on their real tracks
    for i in np.where(r['cls'] == cn.index('tram'))[0]:
        q = r['co'][r['off'][i]:r['off'][i + 1]].astype(float); g = shapely.LineString(q)
        if g.length < 700 or g.distance(P0) > 5200: continue
        g = max(getattr(g.difference(hz), 'geoms', [g.difference(hz)]), key=lambda e: e.length); k = len(cur); cur.append(np.asarray(shapely.segmentize(g, 12.0).coords)); v = rng.uniform(8, 10.5)
        for s_ in np.arange(rng.uniform(40, 200), g.length - 60, 520.0):
            for j in range(5): ci.append(k); s0.append(s_ - 6.45 * j); sp.append(v); lat.append(0.0); ln.append(g.length); tram[len(ci) - 1] = 7 + (0 if j == 0 else 2 if j == 4 else 1)
    print('trams', len(tram) // 5, 'on', len(cur) - k0, 'tracks'); n = len(ci); hc = bpy.data.hair_curves.new('Street Curves'); hc.add_curves([len(c) for c in cur]); P = np.concatenate(cur); hc.attributes['position'].data.foreach_set('vector', np.c_[P, terrain.zeff(P[:, 0], P[:, 1]) + .05].astype(np.float32).ravel()); cob = bpy.data.objects.new('Street Curves', hc); C.objects.link(cob); cob.hide_render = True
    idx = np.where(rng.random(n) < .03, 6, rng.integers(0, 6, n)); idx[list(tram)] = list(tram.values()); far = np.array([shapely.LineString(c).distance(P0) > FAR for c in cur])[np.array(ci)]; obs = []
    for nm, m in (('City Traffic', ~far), ('City Traffic Far', far)): me = points_mesh(nm + ' Points', np.zeros((int(m.sum()), 3)), ci=np.array(ci)[m], s0=np.array(s0)[m], sp=np.array(sp)[m], lat=np.array(lat)[m], ln=np.array(ln)[m], idx=idx[m]); o = bpy.data.objects.new(nm, me); C.objects.link(o); obs.append(o)
    lib = far_car_lib(); g = bpy.data.node_groups.new('Traffic', 'GeometryNodeTree'); g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry'); g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    nt = NT(g); gi = nt.node('NodeGroupInput'); go = nt.node('NodeGroupOutput'); oi = nt.node('GeometryNodeObjectInfo'); oi.inputs[0].default_value = cob; t = nt.node('GeometryNodeInputSceneTime').outputs['Seconds']
    s = nt.math('FLOORED_MODULO', nt.add(gn_named(nt, 's0'), nt.mul(gn_named(nt, 'sp'), t)), gn_named(nt, 'ln')); sc = nt.node('GeometryNodeSampleCurve', mode='LENGTH', use_all_curves=False)
    nt.L.new(oi.outputs['Geometry'], sc.inputs['Curves']); nt.L.new(s, sc.inputs['Length']); nt.L.new(gn_named(nt, 'ci', 'INT'), sc.inputs['Curve Index']); tg = sc.outputs['Tangent']; side = nt.vmath('NORMALIZE', nt.vmath('CROSS_PRODUCT', tg, (0, 0, 1)))
    pos = nt.vmath('ADD', sc.outputs['Position'], nt.vmath('SCALE', side, scale=nt.mul(gn_named(nt, 'lat'), -1.0))); sp_ = nt.node('GeometryNodeSetPosition'); nt.L.new(gi.outputs[0], sp_.inputs['Geometry']); nt.L.new(pos, sp_.inputs['Position'])
    # a car that starts again at the beginning of its street gets a new identity, otherwise motion blur would draw it across the whole city
    sid = nt.node('GeometryNodeSetID'); lap = nt.math('FLOOR', nt.div(nt.add(gn_named(nt, 's0'), nt.mul(gn_named(nt, 'sp'), t)), gn_named(nt, 'ln'))); nt.L.new(sp_.outputs[0], sid.inputs['Geometry']); nt.L.new(nt.add(nt.node('GeometryNodeInputIndex').outputs[0], nt.mul(lap, float(n))), sid.inputs['ID'])
    al = nt.node('FunctionNodeAlignRotationToVector', axis='X'); nt.L.new(nt.vmath('SCALE', tg, scale=nt.math('SIGN', gn_named(nt, 'sp'))), al.inputs['Vector']); cinf = nt.node('GeometryNodeCollectionInfo'); cinf.inputs['Collection'].default_value = lib; cinf.inputs['Separate Children'].default_value = True; cinf.inputs['Reset Children'].default_value = True
    # rotation has to be stored before the points move, instances read it afterwards
    ip = nt.node('GeometryNodeInstanceOnPoints'); nt.L.new(sid.outputs[0], ip.inputs['Points']); nt.L.new(cinf.outputs[0], ip.inputs['Instance']); ip.inputs['Pick Instance'].default_value = True; nt.L.new(gn_named(nt, 'idx', 'INT'), ip.inputs['Instance Index']); nt.L.new(al.outputs[0], ip.inputs['Rotation']); nt.L.new(ip.outputs[0], go.inputs[0])
    for o in obs: o.modifiers.new('t', 'NODES').node_group = g
    print('traffic', n, 'cars on', len(cur), 'streets')


def far_trees(C):
    lib = lib_coll('LIB far trees'); rng = np.random.default_rng(4)

    def leaf(nt, fine=False):
        geo = nt.node('ShaderNodeNewGeometry'); oi = nt.node('ShaderNodeObjectInfo'); pos = geo.outputs['Position']; z = nt.sep(nt.node('ShaderNodeTexCoord').outputs['Object'])[2]; E = map_sample(nt, pos); c = nt.mix(nt.white(None, dims='1D', w=nt.mul(oi.outputs['Random'], 311.0)), (.030, .050, .014), (.085, .080, .022))
        n = nt.maprange(nt.noise(pos, 1.1, 3, .7), .35, .7, .25, 1.5)
        if fine: n = nt.mul(n, nt.maprange(geo.outputs['Random Per Island'], 0, 1, .45, 1.75))
        return nt.bsdf(c, .9, emit=nt.mix(1.0, c, nt.vmath('SCALE', E, scale=nt.mul(nt.mul(nt.maprange(z, 2.5, 9.5, 2.6, .25), n), rasters.LIGHT_MAX / math.pi)), 'MULTIPLY', False), spec=.1)
    map_sample = lambda nt, p: mats.map_sample(nt, 'light', p); lm = mat('Far Leaves', leaf); lf = mat('Park Leaves', lambda nt: leaf(nt, True)); tr = mat('Bark Far', color=(.07, .055, .045), rough=.95)
    for k in range(5):
        mb = MB(); mb.add(cyl((0, 0, -.5), (0, 0, 4.5), .2, .12, 5), 1)
        for j in range(5):
            v, f = sphere(1, 9, 6); q = rng.normal(0, 1, 3) * (1.1, 1.1, .8); v = v * (1 + .22 * np.sin(v[:, :1] * 7 + k) * np.cos(v[:, 1:2] * 6 + j)) + rng.normal(0, .07, v.shape); mb.add((v * rng.uniform(1.5, 2.3) + q + (0, 0, 6.2), f), 0)
        lib_obj(lib, f'fartree{k:02d}', mb, [lm, tr])
    p = rasters.load('points')['trees'].astype(float); d = dist_to_path(p); hz = shapely.unary_union(hero.ZONES); keep = ~shapely.contains_xy(hz, p[:, 0], p[:, 1]) & (d < 3300); p = p[keep]
    # fill the Ciutadella and other mapped parks where single trees are missing
    a = rasters.load('areas'); ex = []; cell = {(int(x // 9), int(y // 9)) for x, y in p}
    for i, r in rasters.polys(a):
        if a['kind'][i] not in (1, 2): continue
        g = shapely.Polygon(r[0]); c = r[0].mean(0)
        if g.area < 900 or shapely.LineString(fp.PLAN_LINE).distance(shapely.Point(c)) > 2300: continue
        x0, y0, x1, y1 = g.bounds; n = int(min((x1 - x0) * (y1 - y0) / (95 if a['kind'][i] == 2 else 210), 6000)); q = rng.uniform((x0, y0), (x1, y1), (n, 2)); q = q[shapely.contains_xy(g, q[:, 0], q[:, 1])]; ex += [w for w in q if (int(w[0] // 9), int(w[1] // 9)) not in cell]
    if ex: ex = np.array(ex); ex = ex[~shapely.contains_xy(hz, ex[:, 0], ex[:, 1])]; p = np.concatenate([p, ex])
    gs, go = fp.to_gran(p); p = p[~((np.abs(go) < fp.TRENCH[2] + 3.4) & (gs > fp.TRENCH[0] - 6) & (gs < fp.TRENCH[1] + 6))]      # none in the trench of the Gran Via
    import camera, street; from scipy.spatial import cKDTree
    T = camera.T_(); way = T['pos'][(T['t'] > 76.4) & (T['t'] < 103) & (T['pos'][:, 2] < 40)]; low = way[way[:, 2] < 19]; p = p[(cKDTree(low[:, :2]).query(p)[0] > 5.5) & (cKDTree(fp.AVENUE).query(p)[0] > 5.0)]      # and none that the camera would hit on its way to the tower
    n = len(p); far = dist_to_path(p) > FAR; ix, yw, sc = rng.integers(0, 5, n), rng.uniform(0, 6.28, n), rng.uniform(.75, 1.25, n); Q = np.c_[p, terrain.zeff(p[:, 0], p[:, 1])]
    # the camera sinks through the treetops of the Ciutadella: trees close to it get real branches and leaves
    air = ((T['t'] < camera.at(57)) | (T['t'] > camera.at(76))) & (T['pos'][:, 2] < 400); mid = cKDTree(T['pos'][air]).query(Q + (0, 0, 6))[0] < 115; L2 = lib_coll('LIB park trees')
    for k in range(5): lib_obj(L2, f"parktree{k}", street.plane_tree(60 + k, (9.4, 8.4, 10.2, 8.9, 9.8)[k], (7600, 6400, 8400, 7000, 8000)[k], 1.75), [tr, lf])
    for nm, lb, m in (('City Trees', lib, ~far & ~mid), ('City Trees Far', lib, far), ('Park Trees', L2, mid)): scatter(nm, lb, Q[m], idx=ix[m], yaw=yw[m], scale=sc[m] * (1.2 if lb is L2 else 1), coll_=C)
    print('far trees', n, 'of which far', int(far.sum()), 'close to the camera', int(mid.sum()))


def sky(scene):
    w = bpy.data.worlds.new('Night'); scene.world = w; w.use_nodes = True; w.cycles.sampling_method = 'NONE';          # the dark sky needs no light sampling, its map would cost two seconds in every frame
    t = w.node_tree; t.nodes.clear(); nt = NT(t); d = nt.node('ShaderNodeTexCoord').outputs['Generated']; s = nt.sep(d); z = nt.math('MAXIMUM', s[2], 0.0)
    g = nt.ramp(nt.math('POWER', z, .55), [(0, (.060, .040, .031)), (.20, (.034, .027, .031)), (.45, (.012, .013, .026)), (1, (.0028, .0042, .0115))])
    p = nt.vmath('DIVIDE', d, nt.xyz(nt.add(z, .09), nt.add(z, .09), 1.0)); cl = nt.maprange(nt.noise(nt.vmath('MULTIPLY', p, (1, 1, 0)), .75, 7, .56), .48, .78, 0, 1, 'SMOOTHSTEP'); g = nt.mix(nt.mul(cl, .75), g, nt.mix(nt.math('POWER', z, .5), (.075, .050, .040), (.020, .020, .028)))
    st = nt.voronoi(d, 260.0); star = nt.mul(nt.mul(nt.lt(st, .035), nt.maprange(z, .12, .5)), nt.inv(cl)); g = nt.mix(1.0, g, nt.vmath('SCALE', nt.xyz(.8, .9, 1.0), scale=nt.mul(star, nt.mul(nt.white(nt.vmath('FLOOR', nt.vmath('SCALE', d, scale=90.0))), .55))), 'ADD', False)
    lp = nt.node('ShaderNodeLightPath').outputs['Is Camera Ray']; bg = nt.node('ShaderNodeBackground'); nt.put(bg.inputs[0], g); nt.put(bg.inputs[1], nt.mixf(lp, 2.6, 1.15)); o = nt.node('ShaderNodeOutputWorld'); nt.L.new(bg.outputs[0], o.inputs[0])


def build():
    rasters.build(); C = coll('CITY'); t = time.time(); mats.lib(); ground(C); buildings(C); lamps(C); traffic(C); far_trees(C); print('city total', round(time.time() - t, 1), 's'); return C


if __name__ == '__main__':
    reset(); build(); sky(bpy.context.scene); save(f'{CACHE}/city.blend')
