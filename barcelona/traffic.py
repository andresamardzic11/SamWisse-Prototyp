"""Street traffic in the zones where the camera is close: car following model (IDM), traffic lights with a green wave for the camera, queues in the side streets."""
import math
import numpy as np, bpy, shapely, shapely.ops
from kit import *
import hero, rasters, flightplan as fp, camera, vehicles as V, people as P, movers

pi = math.pi; DT = .25; T1 = 121.0; NAMES = ['taxi', 'sedan', 'hatch', 'suv', 'taxi2', 'van', 'bus12', 'bus18', 'moto0', 'moto1', 'moto2', 'moto3']; LEN = dict(taxi=4.66, sedan=4.55, hatch=4.02, suv=4.45, taxi2=4.62, van=5.3, bus12=12.3, bus18=18.3, moto0=2.0, moto1=2.0, moto2=2.0, moto3=2.0); CROSS = (82, 187, 321, 454); LEAD, HOLD = 9.0, 13.0


def windows(): return {c: (camera.t_at_u(c) - LEAD, camera.t_at_u(c) + HOLD) for c in CROSS}


def street_lines():
    """merged centre lines -> list of (name, class, oneway, LineString)"""
    r = rasters.load('roads'); cn = [str(c) for c in r['classes']]; Z = shapely.unary_union(hero.ZONES); g = {}
    for i in range(len(r['cls'])):
        c = cn[r['cls'][i]]
        if c not in ('primary', 'secondary', 'tertiary', 'residential', 'living_street', 'unclassified'): continue
        l = shapely.LineString(r['co'][r['off'][i]:r['off'][i + 1]].astype(float))
        if l.distance(Z) < 40: g.setdefault((str(r['names'][i]), c, bool(r['oneway'][i])), []).append(l)
    out = []
    for (nm, c, ow), v in g.items():
        m = shapely.line_merge(shapely.MultiLineString(v), directed=True) if len(v) > 1 else v[0]; out += [(nm, c, ow, q) for q in (m.geoms if hasattr(m, 'geoms') else [m]) if q.length > 45]
    return out


def lanes():
    """-> list of dicts: path (LineString), v0, rate, stops [(s, t_green, t_red, inverted)], kind"""
    SL = street_lines(); find = lambda n, a, b: min((q for nm, c, ow, q in SL if nm == n), key=lambda q: np.hypot(*(np.array(q.coords[0]) - fp.uv(*a))) + np.hypot(*(np.array(q.coords[-1]) - fp.uv(*b)))); W = windows(); out = []; cr = np.load(f'{CACHE}/crossings.npy'); cu, cv = fp.to_uv(cr); co = lambda q: list(q.coords)
    up = shapely.LineString(co(find('Passeig de Lluís Companys', (-337, 47), (49, 37))) + co(find('Passeig de Sant Joan', (74, 9), (561, 32))) + co(find('Gran Via de les Corts Catalanes', (576, 46), (597, 99)))[:4]); down = shapely.LineString(co(find('Gran Via de les Corts Catalanes', (599, -106), (579, -52)))[-3:] + co(find('Passeig de Sant Joan', (558, -30), (76, -8))) + co(find('Passeig de Lluís Companys', (64, -15), (-337, -44)))); used = {'Passeig de Sant Joan', 'Passeig de Lluís Companys'}
    def stops(path, inv):
        r = []
        for c in CROSS:
            k = [path.project(shapely.Point(q)) for q, u in zip(cr, cu) if abs(u - c) < 27 and path.distance(shapely.Point(q)) < 3.4]
            if k: r.append((min(k) - 4.4, *W[c], inv))
        return r
    sm = lambda q, o: (lambda s: s if s.geom_type == 'LineString' else max(s.geoms, key=lambda g: g.length))(q.offset_curve(-o, join_style='round'))   # positive = to the right
    for path, k in ((up, 'up'), (down, 'down')):
        for o, right in ((-1.55, False), (1.55, True)): p = sm(path, o); out.append(dict(path=p, v0=11.0 if not right else 10.0, gap=26, stops=stops(p, False), kind=k, right=right))
    for nm, c, ow, q in SL:
        if nm in used: continue
        q = shapely.intersection(q, shapely.unary_union(hero.ZONES).buffer(38))
        for part in (q.geoms if hasattr(q, 'geoms') else [q]):
            if part.length < 40: continue
            n = dict(primary=3, secondary=2, tertiary=2, residential=2, living_street=1, unclassified=1)[c]
            for i in range(n):
                back = (not ow) and i < n // 2; p = sm(part, (i - (n - 1) / 2) * 3.0); p = p.reverse() if back else p; st = stops(p, True); out.append(dict(path=p, v0=dict(living_street=4.5).get(c, 9.0), gap=dict(primary=24, secondary=34, living_street=140).get(c, 52), stops=st, kind='cross' if st else 'side', right=i == n - 1, ring=(i if nm == 'Plaça de Tetuan' and p.distance(shapely.Point(fp.uv(550, -2))) < 4 and part.length > 150 else None)))
    return out


def ring_lanes(LN):
    """Placa de Tetuan in front of the metro stairs: two lanes instead of three, red light while people (and the camera) cross"""
    out = []
    for L in LN:
        if not L.get('ring'): continue
        s = L['path'].project(shapely.Point(fp.uv(547.5, -7.0))); out.append(dict(L, path=shapely.ops.substring(L['path'], s - 18.5, L['path'].length), stops=[(18.2, camera.T_GATE - 23.3, camera.T_GATE + 4.7, True)], kind='ring', gap=17))
    return out


def near_camera(p, r):
    """-> function of time: is the camera at street level closer than r to the point p?"""
    tr = camera.T_(); d = np.hypot(*(tr['pos'][:, :2] - np.asarray(p)).T); on = (d < r) & (tr['pos'][:, 2] < 25) & ((tr['t'] < camera.at(58.8)) | (tr['t'] > camera.at(74.5))); return lambda t: bool(on[int(np.clip(t * camera.FPS, 0, len(on) - 1))]) if t > 0 else False


def give_way(LN):
    """side streets stop where they meet the boulevard while the camera is around"""
    B = shapely.unary_union([L['path'] for L in LN if L['kind'] in ('up', 'down')]).buffer(3.0)
    for L in LN:
        if L['kind'] in ('up', 'down') or L['stops']: continue
        q = L['path']; s = next((x for x in np.arange(0, q.length, .5) if B.contains(q.interpolate(x))), None)
        if s is not None and s > 9: p = np.array(q.interpolate(s).coords[0]); L['yield_'] = (s - 1.2, near_camera(p, 120))


def simulate(LN, rng):
    t0, h = -70.0, .125; nst = int((T1 - t0) / h); tout = np.arange(0, T1, DT); veh = []
    for L in LN:
        ln = L['path'].length; xy = np.asarray(L['path'].coords); cs = np.r_[0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))]; at = lambda s: np.c_[np.interp(s, cs, xy[:, 0]), np.interp(s, cs, xy[:, 1])]; pick = lambda: str(rng.choice(NAMES, p=[.20, .15, .17, .12, .06, .06, .0, .0, .07, .06, .06, .05])); act = []; done = []; nxt = t0; cnt = rng.integers(0, 6); shy = near_camera(xy[0], 105) if L['kind'] in ('cross', 'side') else lambda t: False; yl = L.get('yield_')
        def new(s):
            nonlocal cnt
            cnt += 1; n = pick()
            if L['right'] and L['kind'] in ('up', 'down') and cnt % 9 == 4: n = 'bus18' if cnt % 18 == 4 else 'bus12'
            return dict(n=n, s=s, v=L['v0'] * .8, v0=L['v0'] * rng.uniform(.85, 1.12) * (.85 if n.startswith('bus') else 1), L=LEN[n], hist=[], lat=rng.uniform(-.55, .55) if n.startswith('moto') else rng.normal(0, .08))
        s = ln
        while s > 0: s -= L['gap'] * rng.uniform(.45, 1.6); act.append(new(max(s, 0))) if s > 0 else None
        for k in range(nst):
            t = t0 + k * h; stop = [q for q, tg, tr, inv in L['stops'] if ((tg - 4 < t < tr + 3) if inv else not (tg < t < tr))]; stop += [yl[0]] if yl and yl[1](t) else []
            if act:
                S_ = np.array([a['s'] for a in act]); v = np.array([a['v'] for a in act]); l = np.array([a['L'] for a in act]); v0 = np.array([a['v0'] for a in act]); gap = np.full(len(act), 1e3); dv = np.zeros(len(act)); gap[1:] = S_[:-1] - S_[1:] - (l[:-1] + l[1:]) / 2; dv[1:] = v[1:] - v[:-1]
                for q in stop:
                    d = q - (S_ + l / 2); m = (d > -1.0) & (d < gap) & (d > v * v / 9.0 - 1.5); gap[m] = np.maximum(d[m], .05); dv[m] = v[m]
                ss = 1.9 + np.maximum(0, v * 1.1 + v * dv / (2 * math.sqrt(2.1 * 2.6))); a = np.clip(2.1 * (1 - (v / v0) ** 4 - (ss / np.maximum(gap, .1)) ** 2), -7, 2.1); v = np.maximum(v + a * h, 0); S_ = S_ + v * h
                for i, q in enumerate(act): q['s'], q['v'] = S_[i], v[i]
            if t >= nxt and (not act or act[-1]['s'] - act[-1]['L'] / 2 > 9) and not shy(t): act.append(new(0.0)); nxt = t + rng.exponential(L['gap'] / L['v0']) + .8
            if t >= -1e-6 and abs((t / DT) - round(t / DT)) < 1e-6: j = int(round(t / DT)); [q['hist'].append((j, q['s'])) for q in act]
            while act and act[0]['s'] > ln - 1: done.append(act.pop(0))
        for q in act + done:
            if not q['hist']: continue
            j = np.array([x[0] for x in q['hist']]); s = np.array([x[1] for x in q['hist']]); full = np.interp(np.arange(len(tout)), j, s); vis = np.zeros(len(tout)); vis[j[j < len(tout)]] = 1; w = q['L'] * .29; f, r = at(np.minimum(full + w, ln)), at(np.maximum(full - w, 0)); d = f - r; yaw = np.unwrap(np.arctan2(d[:, 1], d[:, 0])); c = (f + r) / 2 + np.c_[np.sin(yaw), -np.cos(yaw)] * q['lat']; veh.append((q['n'], L['kind'], np.c_[c, np.full(len(c), .02), yaw, full, vis], L.get('ring')))
    return veh


def parked(rng):
    """parked cars and rows of scooters along the side streets"""
    out = []; Z = shapely.unary_union(hero.ZONES).buffer(10); cr = np.load(f'{CACHE}/crossings.npy'); core = shapely.LineString([fp.uv(40, -1.5), fp.uv(560, -1.5)]).buffer(17); ot = [q for *_, q in street_lines()]
    for nm, c, ow, q in street_lines():
        if c != 'residential' and nm not in ('Carrer de Sardenya',): continue
        q = q.intersection(Z)
        for p in (q.geoms if hasattr(q, 'geoms') else [q]):
            if p.length < 25: continue
            for sd in (-1, 1):
                s = 4.0
                while s < p.length - 4:
                    a, b = (np.array(p.interpolate(x).coords[0]) for x in (s - 1.5, s + 1.5)); d = (b - a) / 3; n = np.array([d[1], -d[0]]) * sd; c0 = (a + b) / 2; pos = c0 + n * 3.9; yaw = math.atan2(d[1], d[0]); bad = core.contains(shapely.Point(pos)) or (len(cr) and np.hypot(*(cr - c0).T).min() < 8) or sum(o.distance(shapely.Point(pos)) < 3.2 for o in ot) > 0
                    if bad or rng.random() < .12: s += 2.5; continue
                    if rng.random() < .30: [out.append((f'moto{rng.integers(0, 4)}', c0 + d * (k * .78) + n * 3.75, yaw + sd * pi / 2 + rng.normal(0, .06))) for k in range(7)]; s += 6.3
                    else: nme = str(rng.choice(['sedan', 'hatch', 'suv', 'van'], p=[.3, .38, .22, .10])); out.append((nme, pos, yaw)); s += LEN[nme] + 1.0 + rng.uniform(0, .5)
    return out


SITE = (202.0, 306.0)      # the night works on the middle strip of Passeig de Sant Joan (worksite.py), metres up the boulevard


def bikes(rng):
    """cyclists and e-scooters on the central bike lane, both directions, plus the promenade lanes"""
    rows = []; cu = np.array([-40, 41, 94, 200, 322, 454, 505, 559.]); cv = np.array([-2.0, -1.0, -1.2, -1.2, -1.5, -1.9, -2.1, -2.2]); tt = np.arange(0, T1, DT); path = lambda u, o: fp.uv(u, 0) + np.multiply.outer(np.interp(u, cu, cv) + o, fp.V)
    for d, o in ((1, .85), (-1, -.85)):
        for u in np.arange(70, 545, 21.0):
            sp = rng.uniform(4.2, 6.6); t = camera.t_at_u(u) + rng.uniform(-.6, .6); ut = u + d * sp * (tt - t); ut = np.clip(ut, 44, 556); xy = path(ut, o + rng.normal(0, .12)); yaw = camera.A_ANG + (0 if d > 0 else pi); seen = d < 0 and camera.at(45) < t - (540 - u) / sp < camera.at(58)   # would pop up in front of the camera
            seen = seen or np.any((ut > SITE[0] - 12) & (ut < SITE[1] + 14) & (tt > 17) & (tt < 32.5))      # the night works close the middle lane
            rows.append(np.c_[xy, np.full(len(tt), .035), np.full(len(tt), yaw), sp * tt, ((ut > 44.5) & (ut < 540) & (not seen)).astype(float)])
    for side, o0, d in ((7.4, 0, 1), (5.4, 0, -1), (-7.0, 0, 1)):
        for u in np.arange(-300, -10, 48.0): sp = rng.uniform(3.6, 5.2); t = camera.t_at_u(u) + rng.uniform(-2, 1); ut = u + d * sp * (tt - t); xy = fp.uv(ut, np.full(len(tt), side)); rows.append(np.c_[xy, np.full(len(tt), .15), np.full(len(tt), camera.A_ANG + (0 if d > 0 else pi)), sp * tt, ((ut > -330) & (ut < 30)).astype(float)])
    return np.array(rows)


def save_fly_bys(trj, nm):
    """(time, signed distance to the camera, kind) of every vehicle that passes close by: used by soundtrack.py"""
    tr = camera.T_(); out = []; ts = np.arange(trj.shape[1]) * DT; c = np.stack([np.interp(ts, tr['t'], tr['pos'][:, i]) for i in range(3)], 1); yaw = np.interp(ts, tr['t'], np.unwrap(tr['yaw'])); right = np.c_[np.sin(yaw), -np.cos(yaw)]; ok = ((ts > camera.T_ARC - .5) & (ts < camera.T_GATE)) | ((ts > camera.at(75)) & (ts < camera.at(84))) | ((ts > 59.8) & (ts < 77.5))
    for k in range(len(nm)):
        d = trj[k, :, :2] - c[:, :2]; r = np.sqrt((d ** 2).sum(1) + (c[:, 2] - 1.2) ** 2) + 1e3 * (~ok | (trj[k, :, 5] < .5)); i = int(r.argmin())
        if r[i] < 13 and 0 < i < len(ts) - 1: out.append((ts[i], math.copysign(r[i], d[i] @ right[i]), {'m': 1, 'b': 2}.get(nm[k][0], 0)))
    np.save(f'{CACHE}/flybys.npy', np.array(sorted(out))); return out


def fly_bys(): return [(t, s, ('car', 'moto', 'bus')[int(k)]) for t, s, k in np.load(f'{CACHE}/flybys.npy')]


def wheels(nm, ax):
    wv, wo, wi, wr = [], [], [], []
    for i, x in enumerate(nm):
        if x in ax:
            a, r = ax[x]; k = 2 if r > .4 else 1 if r > .33 else 0; y = 1.12 if r > .4 else .78
            for xx in a: [(wv.append(i), wo.append((xx, s * y, r)), wi.append(k), wr.append(1 / r)) for s in (1, -1)]
    return wv, np.array(wo), wi, wr


def ring(C, LN, LB, LW, LH, ax):
    r = np.random.default_rng(5505); veh = simulate(ring_lanes(LN), r); nm = [v[0] for v in veh]; n = len(nm); tab = movers.table('Ring Table', np.array([v[2] for v in veh]), C); movers.mover('Ring Traffic', LB, tab, DT, np.arange(n), C, idx=[NAMES.index(x) for x in nm], rnd=r.random(n)); wv, wo, wi, wr = wheels(nm, ax); movers.mover('Ring Wheels', LW, tab, DT, wv, C, idx=wi, offs=wo, roll=wr)
    movers.mover('Ring Headlights', LH, tab, DT, np.arange(n), C, offs=[(LEN[x] / 2 + .12, 0, .68 if not x.startswith('moto') else .82) for x in nm], rot0=(0, -math.radians(84), 0)); print('ring traffic', n)


def build(C, chars=None):
    rng = np.random.default_rng(77); VM = V.mats(); PM = P.mats(); LB = lib_coll('LIB vehicles'); LW = lib_coll('LIB wheels'); LH = lib_coll('LIB headlights'); ax = {}; bodies = dict(V.cars()); bodies['bus12'] = V.bus(12.0, 'H12', 'Gornal'); bodies['bus18'] = V.bus(18, 'V19', 'Pl. Alfons Comín', True); ch = [P.Char({**P.WALKERS[i], 'hair': 'short' if P.WALKERS[i]['hair'] != 'long' else 'long', 'acc': ('helmet',)}) for i in range(len(P.WALKERS))]; rd = V.riders(ch)
    for i, n in enumerate(NAMES):
        if n in bodies: b, a, r = bodies[n]; ax[n] = (a, r)
        else: b = rd[n]
        lib_obj(LB, f'v{i:02d}_{n}', b, VM + PM)
    park = [V.moped(c) for c in (V.PAINT, V.WHITE, V.BLACK, V.RED)]; [lib_obj(LB, f'v{12 + i:02d}_parked', m, VM) for i, m in enumerate(park)]; [lib_obj(LW, f'w{i}', V.wheel(r, w, s), VM) for i, (r, w, s) in enumerate(((.32, .21, 5), (.345, .23, 6), (.48, .28, 8)))]
    hl = bpy.data.lights.new('Headlight Beam', 'SPOT'); hl.energy = 260; hl.color = kelvin(5000); hl.spot_size = 1.05; hl.spot_blend = .8; hl.shadow_soft_size = .08; ho = bpy.data.objects.new('Headlight Beam', hl); LH.objects.link(ho)
    LN = lanes(); give_way(LN); veh = simulate(LN, rng); trj = np.array([v[2] for v in veh]); trj[[v[3] is not None for v in veh], :, 5] = 0; nm = [v[0] for v in veh]; ring(C, LN, LB, LW, LH, ax); beam = np.where([v[1] != 'side' for v in veh])[0]; tab = movers.table('Traffic Table', trj, C); n = len(nm); movers.mover('Hero Traffic', LB, tab, DT, np.arange(n), C, idx=[NAMES.index(x) for x in nm], rnd=rng.random(n), kind=np.array([('up', 'down', 'cross', 'side').index(v[1]) for v in veh], np.int32)); wv, wo, wi, wr = wheels(nm, ax)
    movers.mover('Hero Wheels', LW, tab, DT, wv, C, idx=wi, offs=wo, roll=wr); movers.mover('Hero Headlights', LH, tab, DT, beam, C, offs=[(LEN[nm[i]] / 2 + .12, 0, .68 if not nm[i].startswith('moto') else .82) for i in beam], rot0=(0, -math.radians(84), 0))
    pk = parked(rng); m = len(pk); scatter('Parked', LB, [(*p, .02) for _, p, _ in pk], [NAMES.index(x) if not x.startswith('moto') else 12 + int(x[-1]) for x, *_ in pk], [y for *_, y in pk], 1.0, C, rnd=rng.random(m)); pw = [(p, y, x) for x, p, y in pk if x in ax]; R2 = lambda y: np.array([[math.cos(y), -math.sin(y)], [math.sin(y), math.cos(y)]]); q = [(*(p + R2(y) @ (xx, s * .78)), .02 + ax[x][1]) for p, y, x in pw for xx in ax[x][0] for s in (1, -1)]; scatter('Parked Wheels', LW, q, [1 if ax[x][1] > .33 else 0 for p, y, x in pw for _ in range(4)], [y for p, y, x in pw for _ in range(4)], 1.0, C)
    LC = lib_coll('LIB cyclists'); ks = [k for k in rd if k.startswith('bike')]; [lib_obj(LC, 'a_' + k, rd[k], VM + PM) for k in ks]; LK = lib_coll('LIB kick'); [lib_obj(LK, k, rd[k], VM + PM) for k in rd if k.startswith('kick')]; bt = bikes(rng); tb = movers.table('Bike Table', bt, C); nb = len(bt); kick = rng.random(nb) < .28; ib = np.where(~kick)[0]; ik = np.where(kick)[0]; movers.mover('Cyclists', LC, tb, DT, ib, C, idx=rng.integers(0, 3, len(ib)), stride=5.2, ph0=rng.random(len(ib)), phases=12, rnd=rng.random(len(ib))); movers.mover('Kick Scooters', LK, tb, DT, ik, C, idx=rng.integers(0, 2, len(ik)), rnd=rng.random(len(ik)))
    from collections import Counter; print('hero traffic', n, dict(Counter(nm)), 'lanes', len(LN), 'parked', m, 'cyclists', nb); print('fly-bys', len(save_fly_bys(trj, nm))); return trj, nm


if __name__ == '__main__':
    import street, facades, city, time; reset(); t = time.time(); street.build(); build(coll('TRAFFIC')); facades.build(coll('FACADES')); city.sky(bpy.context.scene); camera.bake(bpy.context.scene, coll('CAM')); save(f'{CACHE}/traffic.blend'); print(round(time.time() - t, 1), 's')
