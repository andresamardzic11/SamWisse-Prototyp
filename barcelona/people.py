"""People: bodies from the CC0 MakeHuman base mesh, dressed, posed and walking. All geometry is generated here, nothing is downloaded.

make(recipe)            -> Char with rest-pose parts (skin, clothes, shoes, hair, bags) and skin weights
Char.pose(angles)       -> MB in that pose, feet on the ground
WALK(phase)             -> joint angles of a gait cycle
library(...)            -> collections with baked walk phases / standing / sitting people, used by the crowd in crowd.py
"""
import math, functools
import numpy as np, bpy
from scipy import sparse
from scipy.spatial import cKDTree
from kit import *

pi = math.pi; D = np.load(f'{HERE}/data/human.npz'); D = {k: D[k] for k in D.files}; BN = [str(b) for b in D['bones']]; PAR = D['parent']
SKIN, TOP, BOT, SHOE, HAIR, EYE, IRIS, BAG, PROP, SCREEN, LIP, HELM, SOLE = range(13)


def smooth_op(F, n, it, lock=None, lam=.55):
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 3]], F[:, [3, 0]]]); e = e[e[:, 0] != e[:, 1]]; e = np.r_[e, e[:, ::-1]]; A = sparse.csr_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (n, n)); A.data[:] = 1; d = np.maximum(np.asarray(A.sum(1)).ravel(), 1); P = sparse.diags(1 / d) @ A
    def f(v):
        v = v.copy(); k = np.ones(len(v), bool) if lock is None else ~lock
        for _ in range(it): w = P @ v; v[k] += lam * (w[k] - v[k])
        return v
    return f


def normals(V, F):
    n = np.zeros_like(V); a, b, c, d = (V[F[:, i]] for i in range(4)); fn = np.cross(c - a, d - b); [np.add.at(n, F[:, i], fn) for i in range(4)]; return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)


def boundary(F, n):
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 3]], F[:, [3, 0]]]); e = e[e[:, 0] != e[:, 1]]; s = np.sort(e, 1); u, c = np.unique(s, axis=0, return_counts=True); b = np.zeros(n, bool); b[u[c == 1].ravel()] = True; return b


def rims(F, n):
    """which open edge of the shell a vertex lies on (0, 1, ...), -1 for all others"""
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 3]], F[:, [3, 0]]]); e = e[e[:, 0] != e[:, 1]]; u, c = np.unique(np.sort(e, 1), axis=0, return_counts=True); u = u[c == 1]; l = sparse.csgraph.connected_components(sparse.csr_matrix((np.ones(len(u)), (u[:, 0], u[:, 1])), (n, n)), directed=False)[1]; o = np.full(n, -1); q = np.unique(u); o[q] = np.unique(l[q], return_inverse=True)[1]; return o


def below(p, n, F, shells, gap=.005, deep=.022, far=.04, only=None):
    """a surface (p, F) with outward normals n that would show through the cloth above it is pulled to just below it; shells = [(V, F), ...]. Looks at corners, edges and middles of the faces"""
    from mathutils.bvhtree import BVHTree; p = p.copy(); e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 3]], F[:, [3, 0]]]); e = np.unique(np.sort(e[e[:, 0] != e[:, 1]], 1), axis=0)
    if only is not None: e = e[only[e].any(1)]; F = F[only[F].any(1)]
    i_ = np.unique(e); C = np.concatenate([np.stack([i_] * 4, 1), np.c_[e, e], F])       # every sample is the mean of four corners
    for v, G in shells:
        u = np.unique(G); k = normals(v, G); out = 1 if ((v - v[u].mean(0)) * k)[u].sum(1).mean() > 0 else -1; t = BVHTree.FromPolygons(v.tolist(), [f.tolist() for q in faces_of(G) for f in q]); C_ = C
        for _ in range(4):
            q = p[C_].mean(1); m = n[C_].mean(1); m /= np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9); need = np.zeros(len(C_))
            for i in range(len(C_)):
                o = q[i] - m[i] * deep; went = 0.0
                for _k in range(3):
                    h, hn, _i, dist = t.ray_cast(o.tolist(), m[i].tolist(), deep + far - went)
                    if h is None: break
                    went += dist
                    if out * float(np.dot(hn, m[i])) > .15: need[i] = max(0.0, deep + gap - went); break      # the cloth that covers this point, not the far side of the sleeve
                    o = np.array(h) + m[i] * 1e-4; went += 1e-4
            if not (need > 2e-4).any(): break
            w = np.zeros(len(p)); [np.maximum.at(w, C_[:, a], need) for a in range(4)]; p -= n * w[:, None]; C_ = C_[(w[C_] > 0).any(1)]
    return p


def drape(g, shells, axis, gap=.012):
    """long hair ends on the shoulders and hangs down behind the back: points inside the clothes move up onto them, at the back a little outwards"""
    from mathutils.bvhtree import BVHTree; g = g.copy(); ts = [BVHTree.FromPolygons(v.tolist(), [f.tolist() for q in faces_of(F) for f in q]) for v, F in shells]
    for i, p in enumerate(g):
        c = np.array([axis[0], axis[1], p[2]]); d = p - c; L = np.linalg.norm(d); d /= max(L, 1e-6); side = [h[3] for h in (t.ray_cast(c.tolist(), d.tolist(), .30) for t in ts) if h[0] is not None]; top = [h[0][2] for h in (t.ray_cast((p[0], p[1], p[2] + .30), (0, 0, -1), .31) for t in ts) if h[0] is not None]
        a = max(side) + gap - L if side else 0.0
        if a > 0 and d[1] > .55 and a < .045: g[i] = p + d * a
        elif top: g[i, 2] = max(p[2], max(top) + gap)
    return g


def strap(v, F, body, a, b, gap=.009, n=10):
    """path of a bag strap: from the bag at b up the chest, over the shoulder at a and down the back, lying on the clothes (body: the faces without the sleeves)"""
    from mathutils.bvhtree import BVHTree; t, u = [BVHTree.FromPolygons(v.tolist(), [f.tolist() for q in faces_of(x) for f in q]) for x in (F, F[body])]; a, b = np.array(a, float), np.array(b, float); z = a[2] + .05; sides = []
    for dx in (0, .015, .03, .045, .06):      # next to a wide neckline, not into it
        h = t.ray_cast((a[0] + dx, a[1], a[2] + .3), (0, 0, -1), .36)[0]
        if h is not None: a[0] += dx; z = h[2]; break
    top = np.array([a[0], a[1], z + gap])
    for sg in (-1, 1):
        p = []
        for k in np.linspace(.08, 1, n):
            q = np.array([top[0], a[1], top[2]]) * (1 - k) + b * k; hs = [w.ray_cast((q[0], a[1], q[2]), (0, sg, 0), .30)[0] for w in ((t, u) if k < .5 else (u,))]; y = [h[1] for h in hs if h is not None]
            p.append((q[0], sg * max(sg * x for x in y) + sg * gap if y and k < .9 else b[1] + sg * .05, q[2]))
        sides.append(p)
    return [*sides[0][::-1], tuple(top), *sides[1]]


def compact(V, F, W):
    u, inv = np.unique(F, return_inverse=True); return V[u], inv.reshape(F.shape), W[u]


def faces_of(F):
    """quads with a repeated last vertex are triangles"""
    t = F[:, 2] == F[:, 3]; return [x for x in (F[~t], F[t][:, :3]) if len(x)]


def quads(F):
    """any mix of polygons -> (n, 4) with triangles stored as quads with a repeated last vertex"""
    o = []
    for x in (F if isinstance(F, (list, tuple)) else [F]):
        x = np.asarray(x)
        if x.ndim == 1: x = x[None]
        if x.shape[1] == 4: o.append(x)
        else: o += [np.stack([x[:, 0], x[:, k], x[:, k + 1], x[:, k + 1]], 1) for k in range(1, x.shape[1] - 1)]
    return np.concatenate(o)


def decimate(V, F, ratio):
    me = bpy.data.meshes.new('tmp'); fs = faces_of(F); me.from_pydata(V.tolist(), [], [f.tolist() for q in fs for f in q]); o = bpy.data.objects.new('tmp', me); bpy.context.scene.collection.objects.link(o); m = o.modifiers.new('d', 'DECIMATE'); m.ratio = ratio; dg = bpy.context.evaluated_depsgraph_get(); ev = o.evaluated_get(dg).to_mesh(); v = np.zeros(len(ev.vertices) * 3, np.float32); ev.vertices.foreach_get('co', v); f = [list(p.vertices) for p in ev.polygons]; o.evaluated_get(dg).to_mesh_clear(); bpy.data.objects.remove(o); bpy.data.meshes.remove(me); f = np.array([q[:4] if len(q) >= 4 else q + [q[-1]] for q in f]); return v.reshape(-1, 3).astype(float), f


@functools.lru_cache(None)
def dense():
    W = np.zeros((len(D['V']), len(BN)), np.float32); np.put_along_axis(W, D['bi'].astype(int), D['bw'], 1); return W


def body(r):
    s, age = r['sex'], r['age']; V = D['V'].astype(float).copy(); g = lambda k, w: D[k].astype(float) * w if k in D and w else 0; w = r.get('weight', 0.0); V += g(f'T_{s}_{age}_ave', 1 - abs(w)) + g(f'T_{s}_{age}_max', max(w, 0)) + g(f'T_{s}_{age}_min', max(-w, 0)) + g(f"R_{r.get('race', 'caucasian')}_{s}_{age}", 1.0); h = r.get('height', 0.0); V += g(f'H_{s}_{age}_max', max(h, 0)) + g(f'H_{s}_{age}_min', max(-h, 0)); return V


class Char:
    def __init__(s, r):
        s.r = r; V = body(r); W = dense(); dom = W.argmax(1); s.J = V[D['head']].mean(1); s.Jt = V[D['tail']].mean(1); N = {b: i for i, b in enumerate(BN)}; isb = lambda *n: np.isin(dom, [N[k] for k in n]); s.parts = []; add = lambda v, f, w, m, sm=True: s.parts.append((v, f, w, m, sm)); rng = np.random.default_rng(r.get('seed', 0))
        side = lambda k: (f'Left{k}', f'Right{k}'); hipz = s.J[N['LeftUpLeg'], 2]; kneez = s.J[N['LeftLeg'], 2]; waist = s.J[N['LowerBack'], 2]; ankz = s.J[N['LeftFoot'], 2]; neck = s.J[N['Neck']]; head = s.J[N['Head']]; elb = s.J[N['LeftForeArm']]; sh = s.J[N['LeftArm']]; wr = s.J[N['LeftHand']]
        arm_t = np.zeros(len(V)); al = [isb('LeftArm', 'LeftForeArm', 'LeftHand', 'LeftFingerBase', 'LeftHandFinger1', 'LThumb'), isb('RightArm', 'RightForeArm', 'RightHand', 'RightFingerBase', 'RightHandFinger1', 'RThumb')]
        for k, sg in enumerate((1, -1)): a = sh * (sg, 1, 1); b = wr * (sg, 1, 1); d = b - a; arm_t = np.where(al[k], ((V - a) @ d) / (d @ d), arm_t)   # 0 shoulder .. 1 wrist
        isarm = al[0] | al[1]; top, bot = r['top'], r['bottom']; sleeve = dict(tee=.36, shirt=.97, jacket=1.02, coat=1.03, hoodie=1.0, tank=.05, dress=.30)[top]; legz = dict(jeans=ankz + .035, trousers=ankz + .02, shorts=kneez + .07, skirt=99, leggings=ankz + .05, wide=ankz + .01)[bot]; f = D['F_body']; fv = lambda q: q[f].all(1)
        hb = isb('Head', 'Neck1'); hv = V[hb]; c = np.array([0, hv[:, 1].mean() * .5 + head[1] * .5, hv[:, 2].max() - .105]); hc = c; q = V - c; rr = np.linalg.norm(q, axis=1); u = q / np.maximum(rr, 1e-6)[:, None]; hs = r.get('hair', 'short'); line = .13 + .42 * np.clip(-u[:, 1], 0, 1) - .82 * np.clip(u[:, 1], 0, 1) + .10 * (np.abs(u[:, 0]) > .80); scalp = hb & (u[:, 2] > line); deep = scalp & (u[:, 2] > line + .16) if hs != 'bald' else scalp & False
        # ---- skin: head and neck in detail, hands, bare arms and legs
        nk = isb('Head', 'Neck', 'Neck1') | (isb('Spine', 'Spine1', *side('Shoulder')) & (V[:, 2] > neck[2] - (.20 if top in ('tee', 'tank', 'dress') else .10)) & (np.abs(V[:, 0]) < (.24 if top in ('tee', 'tank', 'dress') else .15))); hands = isarm & (arm_t > (min(sleeve, .96) - .14 if top != 'tank' else -9)); legs = isb(*side('Leg'), *side('UpLeg'), *side('Foot')) & (V[:, 2] < (legz + .10 if legz < 50 else hipz - .10)) & (V[:, 2] > ankz - .02) if legz > ankz + .08 else np.zeros(len(V), bool)
        bn = normals(V, f); bn = bn if ((V - V.mean(0)) * bn)[np.unique(f)].sum(1).mean() > 0 else -bn; skins = []
        for sel, ra in (((nk | hands, .28),) if top == 'tank' else ((nk, .30), (hands, .22))) + ((legs, .45),):
            F = f[fv(sel) & ~deep[f].any(1)]
            if not len(F): continue
            v, F_, w = compact(V, F, W); v2, F2 = decimate(v, F_, ra); di, ii = cKDTree(v).query(v2, k=3); q = 1 / (di + 1e-5); w2 = (w[ii] * q[..., None]).sum(1); w2 /= w2.sum(1, keepdims=True); nv = (bn[np.unique(F)][ii] * q[..., None]).sum(1); nv /= np.maximum(np.linalg.norm(nv, axis=1, keepdims=True), 1e-9); skins.append((len(s.parts), nv)); add(v2, F2, w2, SKIN)
        for n in ('F_eyel', 'F_eyer'):
            v, F_, w = compact(V, D[n], W); c = v.mean(0); v = c + (v - c) * 1.02; fc = v[F_].mean(1) - c; fr = (-fc[:, 1]) / np.linalg.norm(fc, axis=1) > .925; add(v, F_[~fr], w, EYE); add(v, F_[fr], w, IRIS) if fr.any() else None
        for sg, n in ((1, 'F_eyel'), (-1, 'F_eyer')):   # eyebrows, laid onto the skin above each eye
            e = V[np.unique(D[n])].mean(0); hd = V[isb('Head')]; pt = []
            for k in np.linspace(-1, 1, 6): x = e[0] + .021 * k + sg * .002; zz = e[2] + .0235 + .004 * (1 - (k * sg - .35) ** 2); m = (np.abs(hd[:, 0] - x) < .007) & (np.abs(hd[:, 2] - zz) < .008); pt.append((x, hd[m, 1].min() - .0008 if m.any() else e[1] - .02, zz))
            vv, ff = tube(pt, [.0012, .0026, .0030, .0028, .0024, .0010], 5); w = np.zeros((len(vv), len(BN))); w[:, N['Head']] = 1; add(np.asarray(vv, float), quads(ff), w, HAIR)
        # ---- clothes from the body-hugging shell, smoothed so that no anatomy shows, then blown up to cloth thickness
        t = D['F_tights']; tv, tf, tw = compact(V, t, W); td = tw.argmax(1); lk = boundary(tf, len(tv)); sm = smooth_op(tf, len(tv), dict(tee=5, shirt=8, jacket=14, coat=16, hoodie=14, tank=3, dress=5)[top], lk); tvs = sm(tv); n = normals(tvs, tf); n = n if ((tvs - tvs.mean(0)) * n).sum(1).mean() > 0 else -n; tarm = np.isin(td, [N[k] for k in BN if any(x in k for x in ('Arm', 'Hand', 'Thumb', 'Finger'))]); at = np.zeros(len(tv))
        for sg in (1, -1): a = sh * (sg, 1, 1); d = wr * (sg, 1, 1) - a; m = tarm & (np.sign(tv[:, 0]) == sg); at[m] = ((tv[m] - a) @ d) / (d @ d)
        hem = dict(tee=hipz - .02, shirt=hipz - .05, jacket=hipz - .06, coat=kneez + .12, hoodie=hipz - .03, tank=hipz + .02, dress=waist - .09)[top]; off = dict(tee=.014, shirt=.017, jacket=.032, coat=.038, hoodie=.030, tank=.008, dress=.009)[top]; ot = np.where(tarm, off * .72, off * (1 + .35 * np.clip((waist + .22 - tv[:, 2]) / .3, 0, 1))); wr_ = .0035 * np.sin(tv[:, 2] * 95 + 3 * np.sin(tv[:, 0] * 40)) * (off > .012); v = tvs + n * (ot + wr_)[:, None]; ncut = dict(tee=.045, shirt=.012, tank=.085, dress=.075).get(top, -9); istop = ((tarm & (at < sleeve)) | (~tarm & (tv[:, 2] > hem - .02))) & ~((np.abs(tv[:, 0]) < .098) & (tv[:, 2] > neck[2] - ncut + .35 * np.abs(tv[:, 0]) + np.where(tv[:, 1] > neck[1], .035, 0))); F = tf[istop[tf].all(1)]; nb = boundary(F, len(tv)) & ~lk
        m = nb & ~tarm & (tv[:, 2] < waist + .05); v[m, 2] = hem
        for sg in (1, -1): a_ = sh * (sg, 1, 1); d = wr * (sg, 1, 1) - a_; m = nb & tarm & (np.sign(tv[:, 0]) == sg) & (at > .12); v[m] += np.outer(min(sleeve, 1.0) - ((v[m] - a_) @ d) / (d @ d), d)
        hole = np.zeros(len(tv), bool)
        if top == 'tank':
            rm = rims(F, len(tv))
            for k in range(rm.max() + 1):
                q = rm == k; x = tv[q, 0].mean()
                if abs(x) > .10 and q.sum() > 6: a_ = sh * (np.sign(x), 1, 1); d = wr * (np.sign(x), 1, 1) - a_; v[q] += np.outer(sleeve - ((v[q] - a_) @ d) / (d @ d), d); hole |= q
        # neckline: pull the ragged edge of the shell onto a smooth curve and finish it with a collar
        nb2 = boundary(F, len(tv)) & ~tarm & ~hole & (tv[:, 2] > neck[2] - .22) & (np.abs(tv[:, 0]) < .20) & (tv[:, 2] > waist + .15); cy = neck[1]; ql = v[nb2]
        if nb2.sum() > 12:
            fou = lambda q_: np.c_[np.ones(len(q_)), np.cos(q_), np.sin(q_), np.cos(2 * q_), np.sin(2 * q_)]; th_ = np.arctan2(ql[:, 1] - cy, ql[:, 0]); rr_ = np.hypot(ql[:, 0], ql[:, 1] - cy); A_ = fou(th_); cr = np.linalg.lstsq(A_, rr_, rcond=None)[0]; cz = np.linalg.lstsq(A_, ql[:, 2], rcond=None)[0]; cv = lambda q_: np.c_[np.cos(q_) * (fou(q_) @ cr), cy + np.sin(q_) * (fou(q_) @ cr), fou(q_) @ cz]
            v[nb2] = cv(th_); qa = np.linspace(-math.pi, math.pi, 33)[:-1]; vv, ff = tube(cv(qa) + (0, 0, .001), dict(tee=.006, shirt=.011, jacket=.013, coat=.017, hoodie=.022, tank=.005, dress=.004)[top], 6, close=True); vv = np.asarray(vv, float); add(vv, quads(ff), tw[cKDTree(tv).query(vv)[1]], TOP)
        add(*compact(v, F, tw), TOP); shells = [(v, F)]; hairon = shells + ([(vv, quads(ff))] if nb2.sum() > 12 else [])
        if bot != 'skirt' and top != 'dress':
            it = dict(jeans=5, trousers=8, shorts=8, leggings=2, wide=12)[bot]; sv = smooth_op(tf, len(tv), it, lk)(tv); n2 = normals(sv, tf); n2 = n2 if ((sv - sv.mean(0)) * n2).sum(1).mean() > 0 else -n2; low = np.clip((kneez + .1 - tv[:, 2]) / .4, 0, 1); o2 = dict(jeans=.010, trousers=.014, shorts=.018, leggings=.004, wide=.016)[bot] + low * dict(jeans=.010, trousers=.016, shorts=0, leggings=0, wide=.040)[bot] + .003 * np.sin(tv[:, 2] * 120 + tv[:, 0] * 30) * (bot != 'leggings'); v = sv + n2 * o2[:, None]; isb_ = ~tarm & (tv[:, 2] < waist + .03) & (tv[:, 2] > legz - .015); F = tf[isb_[tf].all(1)]; m = boundary(F, len(tv)) & ~lk & (tv[:, 2] < hipz - .08); v[m, 2] = legz; v = below(v, n2, F, shells, .006, .035, only=v[:, 2] > hem - .03); add(*compact(v, F, tw), BOT); shells.append((v, F))
        if bot == 'skirt' or top in ('dress', 'coat'):   # skirt shell, used for skirts, dresses and the lower half of coats
            v, F_, w = compact(V, D['F_skirt'], W); zt = v[:, 2].max(); zl = dict(short=kneez + .10, midi=kneez - .16, long=ankz + .10)[r.get('len', 'short')] if top != 'coat' else kneez + .10; q = np.clip((zt - v[:, 2]) / (zt - v[:, 2].min()), 0, 1); c = np.array([0, v[:, 1].mean(), 0]); fl = 1.03 + (.10 if top != 'coat' else .05) * q; v = np.c_[(v[:, 0] - c[0]) * fl, (v[:, 1] - c[1]) * fl + c[1], zt + .02 - q * (zt + .02 - zl)]; a = np.arctan2(v[:, 1] - c[1], v[:, 0]); rad = 1 + .035 * q * np.sin(a * 11 + 1); v[:, 0] *= rad; v[:, 1] = (v[:, 1] - c[1]) * rad + c[1]; add(v, F_, w, BOT if top not in ('coat', 'dress') else TOP)
        for i, nv in skins: s.parts[i] = (below(s.parts[i][0], nv, s.parts[i][1], shells), *s.parts[i][1:])
        # ---- shoes: lofted around the measured foot, sole included
        for sg, sd in ((1, 'Left'), (-1, 'Right')):
            q = V[isb(sd + 'Foot', sd + 'ToeBase')]; hl = q[q[:, 1] > np.quantile(q[:, 1], .9)].mean(0); to = q[q[:, 1] < np.quantile(q[:, 1], .06)].mean(0); z0 = q[:, 2].min(); ax = (to - hl) * (1, 1, 0); L = np.linalg.norm(ax) + .055; ax /= np.linalg.norm(ax); sx = np.array([-ax[1], ax[0], 0]); o = hl * (1, 1, 0) - ax * .028 + (0, 0, z0 - .012); an = ankz - z0 + .035; bz = r.get('boot', 0)
            st = [(.00, .020, .055), (.03, .032, .080), (.12, .038, an * .92), (.30, .038, an * .98), (.42, .041, .088), (.60, .048, .070), (.78, .050, .056), (.91, .041, .046), (.985, .022, .034), (1.0, .008, .024)]; prof = []; sole = []
            for t, w_, h_ in st: a = np.linspace(-.15 * pi, 1.15 * pi, 11); prof.append(o + ax * L * t + np.outer(np.cos(a) * w_ * 1.04, sx) + np.outer(np.maximum(np.sin(a), 0) ** .8 * (h_ - .014) + .014, (0, 0, 1)))
            for t, w_, h_ in st: sole.append(o + ax * (L * t * 1.02 - .003) + np.array([sx * k * w_ * 1.10 + (0, 0, zz) for k, zz in ((-1, 0), (1, 0), (1, .022), (-1, .022))]))
            wt = lambda P: np.concatenate([[[1 - np.clip((t - .66) / .1, 0, 1), np.clip((t - .66) / .1, 0, 1)]] * len(p) for (t, *_), p in zip(st, P)]); ww = lambda P: (lambda q_: (lambda w: (w.__setitem__((slice(None), N[sd + 'Foot']), q_[:, 0]), w.__setitem__((slice(None), N[sd + 'ToeBase']), q_[:, 1]), w)[2])(np.zeros((len(q_), len(BN)))))(wt(P))
            for P, m_, sm_ in ((prof, SHOE, True), (sole, SOLE, False)): vv, ff = loft(P); add(np.asarray(vv, float), quads(ff), ww(P), m_, sm_)
        # ---- hair
        c = hc
        wHead = np.zeros((1, len(BN))); wHead[0, N['Head']] = 1
        def rigid(vf, m, bone='Head', sm=False): v, F = vf; F = quads(F); w = np.zeros((len(v), len(BN))); w[:, N[bone]] = 1; add(np.asarray(v, float), F, w, m, sm)
        if hs != 'bald':
            v, F_, w = compact(V, f[fv(scalp)], W); th = dict(short=.014, long=.018, bun=.012, pony=.012, curly=.040, beanie=.020, cap=.014, crop=.009)[hs]; n = normals(v, F_); n = n if (n * (v - c)).sum() > 0 else -n; bd = boundary(F_, len(v)); v = smooth_op(F_, len(v), 6, bd)(v); k = np.where(bd, .35, 1.0); jit = np.sin(v[:, 0] * 170 + 5 * np.sin(v[:, 1] * 60)) * np.sin(v[:, 2] * 140) * (.0035 if hs != 'curly' else .012) * (hs not in ('beanie', 'cap')); v = v + n * ((th * k + jit * k))[:, None]; v2, F2 = decimate(v, F_, .38); di, ii = cKDTree(v).query(v2); add(v2, F2, w[ii], HAIR if hs not in ('beanie', 'cap') else BAG)
            if hs not in ('beanie', 'cap'):     # loose strands break up the silhouette and the hairline
                rg = np.random.default_rng(r.get('seed', 0) + 50); T3 = np.concatenate([np.stack([F_[:, 0], F_[:, i], F_[:, i + 1]], 1) for i in range(1, F_.shape[1] - 1)]); ar = np.linalg.norm(np.cross(v[T3[:, 1]] - v[T3[:, 0]], v[T3[:, 2]] - v[T3[:, 0]]), axis=1); ns = dict(crop=1300, curly=1700).get(hs, 1500); ti = rg.choice(len(T3), ns, p=ar / ar.sum()); b1, b2 = rg.random((2, ns)); fl = b1 + b2 > 1; b1[fl], b2[fl] = 1 - b1[fl], 1 - b2[fl]
                p0 = v[T3[ti, 0]] * (1 - b1 - b2)[:, None] + v[T3[ti, 1]] * b1[:, None] + v[T3[ti, 2]] * b2[:, None]; nn = n[T3[ti, 0]]; crown = c + (0, .045, .085); part = np.where(rg.random(ns)[:, None] < .5, 0, 1) * (0.0, -.6, 0.0); d = p0 - crown + part * .05 + rg.normal(0, .012, (ns, 3)); d -= nn * (d * nn).sum(1)[:, None]; d /= np.maximum(np.linalg.norm(d, axis=1), 1e-6)[:, None]; sd_ = np.cross(nn, d); L_ = dict(crop=.017, short=.034, curly=.030, long=.055, bun=.045, pony=.045).get(hs, .034) * rg.uniform(.6, 1.35, ns); wd = rg.uniform(.0011, .0026, ns); up = rg.uniform(.001, .007, ns) * (2.2 if hs == 'curly' else 1); cu = rg.normal(0, .5 if hs == 'curly' else .16, ns)
                p0 = p0 - nn * .002; pm = p0 + d * (L_ * .5)[:, None] + nn * up[:, None] + sd_ * (cu * L_ * .25)[:, None]; pe = p0 + d * L_[:, None] + nn * (up * .35)[:, None] + sd_ * (cu * L_)[:, None]; G = np.concatenate([p0 - sd_ * wd[:, None], p0 + sd_ * wd[:, None], pm - sd_ * wd[:, None], pm + sd_ * wd[:, None], pe - sd_ * (wd * .25)[:, None], pe + sd_ * (wd * .25)[:, None]]); i_ = np.arange(ns); rigid((G, np.concatenate([np.stack([i_, i_ + ns, i_ + 3 * ns, i_ + 2 * ns], 1), np.stack([i_ + 2 * ns, i_ + 3 * ns, i_ + 5 * ns, i_ + 4 * ns], 1)])), HAIR)
            if hs == 'long':
                na, nz = 44, 15; a = np.linspace(-2.2, 2.2, na); fr = np.clip((np.abs(a) - 1.25) / .55, 0, 1); fr = fr * fr * (3 - 2 * fr); cz_ = hairon[1][0] if len(hairon) > 1 else np.array([[0, 1, -9.0]]); Lh = (c[2] - max(neck[2] + .030, cz_[cz_[:, 1] > neck[1] + .02, 2].max() + .012)) * (1 - fr) + r.get('hairlen', .24) * fr + .008 * np.sin(a * 23) + .006 * np.sin(a * 41); G = []      # cut above the collar at the back, longer strands in front
                for t in np.linspace(0, 1, nz):   # a cap that falls over ears and neck, open towards the face
                    el = max(0, 1 - t / .42) * 1.45; dn = max(0, (t - .42) / .58); k = (1 + .05 * np.sin(a * 21 + 4 * t) * (.3 + dn)) * (1 - .10 * np.clip((np.abs(a) - 1.7) / .5, 0, 1)); rx, ry = .094 + .018 * dn, .108 + .010 * dn; G.append(np.c_[np.sin(a) * rx * math.cos(el) * k, np.cos(a) * ry * math.cos(el) * k, .128 * math.sin(el) - dn * Lh])
                g = np.concatenate(G) + c + (0, .006, 0); m_ = g[:, 2] < neck[2] + .06; g[m_] = drape(g[m_], hairon, (0, neck[1] + .01)); i_ = (np.arange(nz - 1)[:, None] * na + np.arange(na - 1)).ravel(); F_ = np.stack([i_, i_ + 1, i_ + na + 1, i_ + na], 1); low = np.clip((neck[2] + .05 - g[:, 2]) / .14, 0, 1)[:, None]; w2 = np.zeros((1, len(BN))); w2[:, N['Spine1']] = .7; w2[:, N['Head']] = .3; add(g, F_, wHead * (1 - low) + w2 * low, HAIR)
            if hs in ('bun', 'pony'): bc = c + (0, .095, .045); rigid(sphere(.045, 10, 8, tuple(bc)), HAIR, sm=True)
            if hs == 'pony': p = [bc + (0, .01 + .035 * math.sin(k * .5), -.045 * k) for k in range(6)]; rigid(tube(p, [.022, .030, .028, .024, .018, .004], 8), HAIR, sm=True)
            if hs == 'cap': a = np.linspace(-1.1, 1.1, 11); p0 = np.c_[np.sin(a) * .082, -np.cos(a) * .088, np.zeros(11)]; p1 = np.c_[np.sin(a) * .080, -np.cos(a) * .150 - .02, -.022 * np.cos(a)]; g = np.r_[p0, p1] + c + (0, .0, .045); i = np.arange(10); rigid((g, np.stack([i, i + 1, i + 12, i + 11], 1)), BAG)
        # ---- bags and props
        sp = s.J[N['Spine1']]; ac = r.get('acc', ())
        if 'backpack' in ac: b = loft([[(x * .15 * k, y, z) for x, z in ((-1, -.16), (1, -.16), (1.0, .18), (-1.0, .18))] for y, k in ((.0, 1.0), (.07, 1.0), (.15, .82), (.17, .5))]); rigid((b[0] + (0, sp[1] + .155, sp[2] + .02), b[1]), BAG, 'Spine1'); [rigid(tube([(x, sp[1] + .15, sp[2] + .17), (x * 1.02, sp[1] + .02, sp[2] + .205), (x, sp[1] - .125, sp[2] + .10), (x * 1.15, sp[1] - .10, sp[2] - .08), (x * 1.3, sp[1] + .10, sp[2] - .13)], .016, 5), BAG, 'Spine1') for x in (-.095, .095)]
        if 'handbag' in ac: hx = s.J[N['LeftUpLeg']]; b = box(.10, .30, .22, (hx[0] + .16, .02, hx[2] + .02)); rigid(b, BAG, 'Hips'); vv, ff = tube(strap(*shells[0], ~tarm[shells[0][1]].any(1), (sh[0] - .050, neck[1] + .01, sh[2]), (hx[0] + .135, .02, hx[2] + .125)), .008, 5); vv = np.asarray(vv, float); add(vv, quads(ff), tw[~tarm][cKDTree(tv[~tarm]).query(vv)[1]], BAG)
        if 'shopping' in ac: p = s.J[N['RightHand']] * .3 + s.Jt[N['RightFingerBase']] * .7; s.carry = True; b = box(.12, .30, .34, (0, 0, -.27)); rigid((b[0] + p, b[1]), PROP, 'RightHand')
        if 'phone' in ac: p = s.Jt[N['RightFingerBase']]; d = s.Jt[N['RightHand']] - s.J[N['RightHand']]; d /= np.linalg.norm(d); M = np.eye(3); rigid((box(.076, .010, .156)[0] @ R('z', -.5)[:3, :3].T + p + d * .02 + (0, -.030, 0), box(.076, .010, .156)[1]), PROP, 'RightHand'); s.phone = True
        if 'helmet' in ac: rigid((sphere(.150, 18, 12)[0] * (.92, 1.12, 1.0) + c + (0, .005, .018), sphere(.150, 18, 12)[1]), HELM, sm=True)
        s.rest = [(np.asarray(v, float), F, np.asarray(w, np.float32), m, q) for v, F, w, m, q in s.parts]; s.N = N

    def mats(s, ang):
        """ang: bone -> (rx, ry, rz) in degrees about world axes of the rest pose (x to the person's left, facing -y, z up)"""
        G = np.zeros((len(BN), 4, 4))
        for i, b in enumerate(BN):
            a = ang.get(b); M = np.eye(4)
            if a is not None and a[0] == 'dir':   # absolute direction in the frame of the chest
                d0 = s.Jt[i] - s.J[i]; d0 /= np.linalg.norm(d0); d1 = G[BN.index('Spine1')][:3, :3] @ np.array(a[1]); d1 = G[PAR[i]][:3, :3].T @ d1; d1 /= np.linalg.norm(d1); v = np.cross(d0, d1); c = float(d0 @ d1); K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]]); Q = np.eye(4); Q[:3, :3] = np.eye(3) + K + K @ K / (1 + c + 1e-9); M = T(*s.J[i]) @ Q @ T(*-s.J[i])
            elif a is not None: q = [math.radians(x) for x in a]; M = T(*s.J[i]) @ R('z', q[2]) @ R('y', q[1]) @ R('x', q[0]) @ T(*-s.J[i])
            G[i] = M if PAR[i] < 0 else G[PAR[i]] @ M
        return G

    def pose(s, ang, ground=True, root=(0, 0, 0), turn=0.0):
        G = s.mats(ang); mb = MB(); out = []; zmin = 1e9
        for v, F, w, m, sm in s.rest:
            M = np.einsum('vb,bij->vij', w, G); p = np.einsum('vij,vj->vi', M[:, :3, :3], v) + M[:, :3, 3]; out.append(p); zmin = min(zmin, p[:, 2].min()) if m in (SHOE, SKIN, BOT, SOLE) else zmin
        o = np.array([-(s.J[0] * 0)[0], 0, -zmin if ground else 0]) + root
        for p, (v, F, w, m, sm) in zip(out, s.rest):
            for f in faces_of(F): mb.add((p + o, f), m, R('z', turn), smooth=sm)
        s.off = o; s.G = G; return mb

    def joint(s, b, tail=False): i = s.N[b]; q = np.r_[(s.Jt if tail else s.J)[i], 1]; return (s.G[i] @ q)[:3] + s.off


def cyc(ph, k): x, y = zip(*k); x = np.array(x) / 100; y = np.array(y, float); t = np.r_[x[:-1] - 1, x[:-1], x[:-1] + 1]; q = np.r_[y[:-1], y[:-1], y[:-1]]; from scipy.interpolate import PchipInterpolator as PI; return float(PI(t, q)(ph % 1))


HIP = [(0, 26), (10, 22), (30, 4), (50, -13), (60, -6), (75, 19), (87, 29), (100, 26)]; KNEE = [(0, 4), (12, 17), (30, 7), (40, 6), (50, 13), (60, 38), (71, 62), (85, 30), (95, 4), (100, 4)]; ANK = [(0, 1), (8, -6), (30, 6), (45, 11), (62, -18), (76, -2), (88, 3), (100, 1)]
def dirv(fwd, side, sg):
    """unit vector: hanging arm raised `fwd` degrees to the front and `side` degrees outwards"""
    f, q = math.radians(fwd), math.radians(side); return (sg * math.sin(q), -math.sin(f) * math.cos(q), -math.cos(f) * math.cos(q))


def arm(sg, up=(0, 6), fore=(18, -4)):
    n = 'Left' if sg > 0 else 'Right'; return {n + 'Arm': ('dir', dirv(*up, sg)), n + 'ForeArm': ('dir', dirv(*fore, sg)), n + 'Hand': ('dir', dirv(fore[0] * .9, fore[1] * .8, sg))}


def arms(l=(0, 6), r=(0, 6), el=18, er=18, inn=6): return {**arm(1, l, (l[0] + el, -inn)), **arm(-1, r, (r[0] + er, -inn))}


def WALK(ph, amp=1.0, armswing=1.0, carry=False, phone=False, bag=False):
    a = {}; s = math.sin(2 * pi * ph); c = math.cos(2 * pi * ph)
    for side, p in (('Left', ph), ('Right', ph + .5)): h, k, an = cyc(p, HIP) * amp, cyc(p, KNEE), cyc(p, ANK); a[side + 'UpLeg'] = (-h, 0, 0); a[side + 'Leg'] = (k, 0, 0); a[side + 'Foot'] = (-an, 0, 4 if side == 'Left' else -4); a[side + 'ToeBase'] = (-max(0, cyc(p, [(0, 0), (38, 0), (55, 24), (64, 8), (72, 0), (100, 0)])), 0, 0)
    sl, sr = -20 * armswing * c, 20 * armswing * c; a.update(arms((sl, 7), (sr, 7), 14 + 14 * max(0, sl / 20), 14 + 14 * max(0, sr / 20))); a['Hips'] = (3, 2.5 * s, -5 * c * amp); a['Spine'] = (0, -1.5 * s, 4 * c); a['Spine1'] = (2, -1.0 * s, 6 * c); a['Neck'] = (0, 0, -3 * c); a['Head'] = (-3, 0, -2 * c)
    if phone: a.update(PHONE_ARM); a['Neck'] = (12, 0, 0); a['Head'] = (16, 0, 0)
    if carry: a.update(arm(-1, (2, 9), (6, 2)))
    return a


PHONE_ARM = arm(-1, (18, 8), (118, -26)); LEGS = {'Hips': (0, 3, 0), 'LeftUpLeg': (-2, -5, 0), 'RightUpLeg': (-9, 4, -8), 'RightLeg': (14, 0, 0), 'RightFoot': (-4, 0, -12), 'LeftFoot': (0, 0, 10), 'Spine': (0, -3, 0)}
stand = lambda *a, **k: {**LEGS, **arms(), **{q: v for d in a for q, v in d.items()}, **k}; SEAT = {'LeftUpLeg': (-82, -5, 0), 'RightUpLeg': (-84, 5, 0), 'LeftLeg': (84, 0, 0), 'RightLeg': (80, 0, 0)}; lap = arms((20, 6), (20, 6), 48, 48, 14)
POSES = dict(
    idle=stand(), wide={**arms((-6, 22), (-6, 22), 34, 34, 14), 'LeftUpLeg': (0, -9, 0), 'RightUpLeg': (0, 9, 0), 'LeftFoot': (0, 9, 14), 'RightFoot': (0, -9, -14), 'Head': (-8, 0, 10)},
    phone=stand(PHONE_ARM, Neck=(12, 0, 0), Head=(18, 0, 4)), talk=stand(arm(-1, (24, 14), (98, 14)), Head=(2, 0, 14), Spine1=(0, 0, 8)), point=stand(arm(-1, (84, 18), (92, 12)), Head=(-14, 0, -18)),
    photo=stand(arm(-1, (66, 6), (122, -16)), arm(1, (66, 6), (122, -16)), Head=(-12, 0, 0), Neck=(-6, 0, 0)), pocket=stand(arms((-14, 20), (-14, 20), 40, 40, 16), Head=(0, 0, -16)), up=stand(Head=(-24, 0, 6), Neck=(-12, 0, 0), Spine1=(-4, 0, 0)), hold=stand(arm(1, (128, 12), (172, 4)), Head=(6, 0, 8)),
    sit={**SEAT, **lap, 'Hips': (-6, 0, 0), 'Spine': (6, 0, 0), 'Head': (4, 0, 12)}, sitback={**SEAT, **arm(1, (6, 16), (42, -14)), **arm(-1, (30, 10), (124, -14)), 'Hips': (-14, 0, 0), 'LeftUpLeg': (-76, -6, 0), 'RightUpLeg': (-88, -8, 0), 'LeftLeg': (72, 0, 0), 'RightLeg': (62, 0, 0), 'Spine': (4, 0, 0), 'Head': (6, 0, -22), 'Spine1': (0, 0, -8)},
    sitphone={**SEAT, **lap, **arm(-1, (24, 8), (104, -24)), 'Hips': (-4, 0, 0), 'Spine': (8, 0, 0), 'Neck': (14, 0, 0), 'Head': (18, 0, 0)}, sittalk={**SEAT, **arm(1, (26, 8), (80, -20)), **arm(-1, (34, 16), (108, 22)), 'Hips': (-2, 0, 6), 'LeftUpLeg': (-84, -8, 0), 'RightUpLeg': (-82, 8, 0), 'Spine': (14, 0, 0), 'Head': (-4, 0, 18)},
    scooter={**arms((38, 8), (38, 8), 34, 34, -8), 'Hips': (4, 0, 0), 'LeftUpLeg': (-80, -9, 0), 'RightUpLeg': (-80, 9, 0), 'LeftLeg': (76, 0, 0), 'RightLeg': (76, 0, 0), 'Spine': (8, 0, 0), 'Neck': (-4, 0, 0), 'Head': (-8, 0, 0)},
    kick={**arms((34, 10), (34, 10), 48, 48, -2), 'Hips': (3, 0, 14), 'LeftUpLeg': (-8, 0, 0), 'LeftLeg': (12, 0, 0), 'LeftFoot': (-4, 0, 0), 'RightUpLeg': (16, 0, 0), 'RightLeg': (10, 0, 0), 'RightFoot': (-24, 0, -20), 'Head': (-2, 0, -12)})


def PEDAL(ph):
    a = {**arms((78, 4), (78, 4), 10, 10, 2), 'Hips': (22, 0, 0), 'Spine': (10, 0, 0), 'Neck': (-12, 0, 0), 'Head': (-16, 0, 0)}
    for s, p in (('Left', ph), ('Right', ph + .5)): c = math.cos(2 * pi * p); q = math.sin(2 * pi * p); a[s + 'UpLeg'] = (-(72 + 24 * c), 3 if s == 'Right' else -3, 0); a[s + 'Leg'] = (74 + 34 * math.cos(2 * pi * p + .75), 0, 0); a[s + 'Foot'] = (-6 + 8 * q, 0, 0)
    return a


# ---------------------------------------------------------------------------------------------------- materials
def mats():
    rnd = lambda nt, k: nt.fract(nt.mul(nt.attr('rnd', 'Fac', 'INSTANCER'), k)); P = lambda nt: nt.node('ShaderNodeTexCoord').outputs['Object']
    def skin(nt): t = rnd(nt, 7.31); c = nt.ramp(t, [(0, (.60, .36, .25)), (.40, (.50, .29, .19)), (.66, (.36, .19, .115)), (.86, (.20, .098, .058)), (1, (.075, .036, .022))]); return nt.bsdf(nt.mix(nt.mul(nt.noise(P(nt), 22, 3), .35), c, (.45, .16, .11)), .48, spec=.4)
    def cloth(pal, k, rough=.85, knit=140, stripes=False):
        def f(nt):
            r = rnd(nt, k); c = nt.ramp(r, [(i / len(pal), x) for i, x in enumerate(pal)], 'CONSTANT'); p = P(nt)
            if stripes: z = nt.sep(p)[2]; st = nt.gt(nt.fract(nt.mul(z, 24.0)), .62); c = nt.mix(nt.mul(st, nt.gt(rnd(nt, 23.7), .90)), c, nt.mix(.55, c, (.62, .60, .56)))
            c = nt.mix(nt.mul(nt.noise(p, 9, 3), .45), c, nt.mix(.6, c, (.01, .01, .01))); return nt.bsdf(c, rough, spec=.25, normal=nt.bump(nt.add(nt.mul(nt.noise(nt.vmath('MULTIPLY', p, (1, 1, .45)), 11, 4, .6), 1.0), nt.mul(nt.noise(p, knit, 2), .10)), .55, .03), sheen=.25)
        return f
    tops = [(.60, .58, .54), (.018, .020, .026), (.46, .055, .045), (.045, .085, .20), (.35, .28, .18), (.022, .11, .075), (.13, .13, .14), (.62, .34, .055), (.38, .12, .20), (.16, .28, .40), (.013, .013, .015), (.55, .45, .36), (.20, .055, .035), (.70, .69, .66)]; bots = [(.035, .055, .12), (.014, .015, .019), (.075, .105, .19), (.27, .21, .14), (.09, .09, .095), (.020, .028, .055), (.42, .39, .33), (.05, .06, .045)]; bags = [(.02, .02, .022), (.23, .10, .04), (.32, .04, .035), (.05, .09, .16), (.42, .35, .22), (.10, .13, .08)]
    def hair(nt): c = nt.ramp(rnd(nt, 13.7), [(0, (.010, .007, .005)), (.40, (.026, .013, .007)), (.68, (.070, .034, .014)), (.86, (.22, .13, .055)), (.94, (.26, .25, .24)), (.98, (.14, .030, .010))], 'CONSTANT'); p = P(nt); s = nt.noise(nt.vmath('MULTIPLY', p, (60, 60, 7)), 1.0, 3); return nt.bsdf(nt.mix(s, nt.vmath('SCALE', c, scale=.55), nt.mix(.35, c, (.10, .07, .04))), .55, spec=.28, normal=nt.bump(s, .5, .01))
    return [mat('Skin', skin), mat('Cloth Top', cloth(tops, 17.13, stripes=True)), mat('Cloth Bottom', cloth(bots, 29.77, .8, 220)), mat('Shoes', lambda nt: nt.bsdf(nt.ramp(rnd(nt, 41.3), [(0, (.62, .60, .57)), (.36, (.02, .02, .022)), (.70, (.15, .070, .03)), (.86, (.28, .27, .26)), (.96, (.32, .05, .04))], 'CONSTANT'), .5)), mat('Hair', hair), mat('Eye White', color=(.62, .60, .57), rough=.15), mat('Iris', color=(.035, .02, .012), rough=.08), mat('Bag', cloth(bags, 53.9, .6)), mat('Prop', color=(.03, .03, .035), rough=.3), emat('Phone Screen', (.75, .86, 1.0), 5.0, False), mat('Lips', color=(.40, .10, .08), rough=.4), mat('Helmet', lambda nt: nt.bsdf(nt.ramp(rnd(nt, 61.7), [(0, (.02, .02, .022)), (.45, (.65, .64, .62)), (.65, (.45, .03, .025)), (.8, (.05, .10, .28))], 'CONSTANT'), .18, coat=.6)), mat('Shoe Sole', lambda nt: nt.bsdf(nt.ramp(rnd(nt, 77.7), [(0, (.55, .54, .51)), (.6, (.03, .03, .03))], 'CONSTANT'), .6))]


W_ = lambda **k: dict(sex='female', age='young', **k); M_ = lambda **k: dict(sex='male', age='young', **k)
WALKERS = [M_(top='tee', bottom='jeans', hair='short', seed=1), W_(top='dress', bottom='skirt', len='midi', hair='long', acc=('handbag',), seed=2), M_(top='jacket', bottom='trousers', hair='crop', height=.35, seed=3), W_(top='jacket', bottom='jeans', hair='pony', acc=('handbag',), seed=4), dict(sex='male', age='old', top='shirt', bottom='trousers', hair='crop', weight=.45, seed=5), W_(top='tee', bottom='leggings', hair='bun', acc=('backpack',), weight=-.3, seed=6), M_(top='hoodie', bottom='wide', hair='cap', acc=('backpack',), race='african', seed=7), W_(top='coat', bottom='jeans', hair='long', race='asian', seed=8), dict(sex='female', age='old', top='shirt', bottom='trousers', hair='curly', weight=.35, height=-.3, acc=('handbag',), seed=9), M_(top='shirt', bottom='jeans', hair='curly', weight=.25, acc=('phone',), seed=10), W_(top='tank', bottom='shorts', hair='long', race='african', seed=11), M_(top='tee', bottom='shorts', hair='beanie', weight=-.4, acc=('shopping',), seed=12)]
NP = 24


def library():
    """-> collection with NP walk phases per walker (name order = walker * NP + phase), stride lengths, static people collection, names"""
    L = lib_coll('LIB walkers'); ms = mats(); stride = []; chars = [Char(r) for r in WALKERS]
    for i, c in enumerate(chars):
        ac = c.r.get('acc', ()); amp = (1.0, .88, 1.05, .95, .78, .95, 1.0, .9, .72, .95, 1.0, 1.0)[i]; fy = []
        for k in range(NP): m = c.pose(WALK(k / NP, amp, (1, .7, .9, .8, .55, 1, .9, .8, .5, .8, 1, .7)[i], carry='shopping' in ac, phone='phone' in ac)); lib_obj(L, f'w{i:02d}_{k:02d}', m, ms); fy.append(c.joint('LeftFoot')[1])
        fy = np.array(fy); s = np.diff(fy)[3:10].mean(); stride.append(abs(s) * NP)   # ground speed of the planted foot per cycle
    import alive; St, Si = alive.library(chars, ms); names = []
    return L, np.array(stride), St, names, Si, chars, ms
