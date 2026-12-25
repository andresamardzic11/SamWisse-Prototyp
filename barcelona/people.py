"""People that look like people: bodies, faces, skin, hair and clothes from the CC0 MakeHuman data (packed by prep_people.py), dressed, posed and walking.

Char(recipe)            -> one person in the rest pose: skin, clothes, shoes, hair, bags; every point hangs on up to four bones
Char.pose(angles)       -> MB in that pose, feet on the ground; Char.points(angles) -> only the points
WALK(phase)             -> joint angles of a gait cycle
library(...)            -> collections with baked walk phases / standing / sitting people, used by the crowd in crowd.py
"""
import math, json
import numpy as np, bpy
from mathutils.bvhtree import BVHTree
from scipy.spatial import cKDTree
from kit import *

pi = math.pi; _H = np.load(f'{HERE}/data/human.npz'); BN = [str(b) for b in _H['bones']]; PAR = _H['parent']; NB = {b: i for i, b in enumerate(BN)}
PACK = json.load(open(f'{HERE}/data/people.json')); Z = np.load(f'{HERE}/data/people.npz'); ZN = set(Z.files); PIC = f'{HERE}/data/people/'
OWN = ('Bag', 'Prop', 'Phone Screen', 'Helmet', 'Shoe Sole', 'Buckle', 'Paper Bag', 'Paper Cup', 'Glasses'); BAG, PROP, SCREEN, HELM, SOLE, METAL, PAPER, CUP, GLASS = range(len(OWN)); MI = {k: len(OWN) + i for i, k in enumerate(PACK['mats'])}      # material numbers: things first, then skins, clothes and hair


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


def tree(v, F): return BVHTree.FromPolygons(np.asarray(v).tolist(), [f.tolist() for q in faces_of(F) for f in q])
def rounded(w, d, r, n=5):
    """rectangle w x d with round corners, as a closed ring of points"""
    r = min(r, w / 2 - 1e-4, d / 2 - 1e-4); return np.concatenate([np.c_[sx * (w / 2 - r) + r * np.cos(a), sy * (d / 2 - r) + r * np.sin(a)] for (sx, sy), a in zip(((1, 1), (-1, 1), (-1, -1), (1, -1)), [np.linspace(k * pi / 2, (k + 1) * pi / 2, n) for k in range(4)])])


def pillow(w, d, h, r=.03, soft=.035, n=5, taper=1.0, k=4):
    """soft box, standing on z = 0, for bags: round edges all the way around"""
    S = []
    for z, q in [(soft * (1 - math.cos(a)), 1 - soft * (1 - math.sin(a)) * 2 / min(w, d) * .9) for a in np.linspace(0, pi / 2, k)] + [(h - soft * (1 - math.cos(a)), 1 - soft * (1 - math.sin(a)) * 2 / min(w, d) * .9) for a in np.linspace(pi / 2, 0, k)]: t = 1 + (taper - 1) * z / h; p = rounded(w * t * (1 - (1 - q) * d / w), d * t * q, r * q, n); S.append(np.c_[p, np.full(len(p), z)])
    return loft(S)


def ribbon(P, N, w, t):
    """flat strap along P that lies on a surface with the normals N"""
    P, N = np.asarray(P, float), np.asarray(N, float); d = np.gradient(P, axis=0); d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9); s = np.cross(d, N); s /= np.maximum(np.linalg.norm(s, axis=1, keepdims=True), 1e-9); n = np.cross(s, d); return loft([[p + a * w / 2 * x + b * t * y for x, y in ((-1, 0), (1, 0), (1, .7), (.8, 1), (-.8, 1), (-1, .7))] for p, a, b in zip(P, s, n)])


def smooth_line(P, n):
    """evenly spaced points on a soft curve through P"""
    from scipy.interpolate import PchipInterpolator as PI; P = np.asarray(P, float); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; return PI(L, P)(np.linspace(0, L[-1], n))


class Char:
    def __init__(s, r):
        r = dict(id=r) if isinstance(r, str) else dict(r); s.r = r; i = r['id']; q = PACK['people'][i]; s.id = i; s.N = NB; s.J, s.Jt = Z[i + '_J'].astype(float), Z[i + '_Jt'].astype(float); s.palm = {S_: Z[f'{i}_palm{S_}'].astype(float) for S_ in 'LR'}; s.rest = []; s.tag = []; s.slot = {}; s._all = None; ac = r.get('acc', ()); grip = r.get('grip', any(a in ac for a in ('phone', 'cup', 'shopping')))
        for k, (slot, key) in enumerate(q['parts']):
            v = Z[f'{i}_{k}_v'] / 16000.0; v = v + Z[f'{i}_{k}_g'] / 16000.0 if grip and f'{i}_{k}_g' in ZN else v; bw = Z[f'{i}_{k}_bw'].astype(float); s.rest.append((v, Z[f'{i}_{k}_f'].astype(np.int64), (Z[f'{i}_{k}_bi'].astype(int), bw / bw.sum(1, keepdims=True)), MI[key], True, Z[f'{i}_{k}_u'] / 65535.0)); s.tag.append(slot); s.slot.setdefault(slot, MI[key])
        hb = [v[np.isin(np.take_along_axis(w[0], w[1].argmax(1)[:, None], 1)[:, 0], [NB['Head']])] for (v, F, w, *_x), t in zip(s.rest, s.tag) if t == 'skin']; hv = np.concatenate(hb); s.crown = hv[:, 2].max(); s.head = np.array([0, hv[hv[:, 2] > s.crown - .12, 1].mean(), s.crown - .105]); s.face = hv[:, 1].min()
        for a in ac: getattr(s, 'put_' + a)()

    # ---- building
    def add(s, vf, w, m, sm=False, uv=None, tag='thing'):
        """more geometry in the rest pose; w = name of a bone, or dense weights (points, bones)"""
        v, F = np.asarray(vf[0], float), quads(vf[1])
        if isinstance(w, str): w = (np.full((len(v), 1), NB[w]), np.ones((len(v), 1)))
        elif not isinstance(w, tuple): bi = np.argsort(-w, 1)[:, :4]; bw = np.take_along_axis(w, bi, 1); w = (bi, bw / bw.sum(1, keepdims=True))
        if not sm:      # sharp edges: every face gets its own points, so that the whole person is one smooth mesh (saves the normals of every corner)
            q = np.arange(F.size).reshape(-1, 4); q[F[:, 2] == F[:, 3], 3] = q[F[:, 2] == F[:, 3], 2]; i, k = np.unique(q, return_inverse=True); j = F.ravel()[i]; v, w, F = v[j], (w[0][j], w[1][j]), k.reshape(-1, 4)
        s.rest.append((v, F, w, m, True, uv)); s.tag.append(tag); s._all = None

    def torso(s):
        """clothes and skin without the arms: what straps lie on -> tree, points and weights of the points"""
        if hasattr(s, '_torso'): return s._torso
        V, Q, Bi, Bw, n = [], [], [], [], 0; arm = [i for i, b in enumerate(BN) if any(x in b for x in ('Arm', 'Hand', 'Finger', 'Thumb'))]
        for (v, F, (bi, bw), *_x), t in zip(s.rest, s.tag):
            if t not in ('top', 'inner', 'bottom', 'skin'): continue
            a = (bw * np.isin(bi, arm)).sum(1) > .55; Q.append(F[~a[F].any(1)] + n); V.append(v); Bi.append(bi); Bw.append(bw); n += len(v)
        V, Q = np.concatenate(V), np.concatenate(Q); u = np.unique(Q); s._torso = (tree(V, Q), cKDTree(V[u]), np.concatenate(Bi)[u], np.concatenate(Bw)[u]); return s._torso

    def hit(s, o, d, far=2.0):
        """point and outward normal where a ray meets the body"""
        h, n, _i, _d = s.torso()[0].ray_cast(tuple(map(float, o)), tuple(map(float, d)), far); d = np.asarray(d, float) / np.linalg.norm(d)
        if h is None: return None, None
        n = np.array(n); return np.array(h), n if n @ d < 0 else -n

    def lay(s, vf, m, sm=True): v = np.asarray(vf[0], float); _t, k, bi, bw = s.torso(); i = k.query(v)[1]; s.add((v, vf[1]), (bi[i], bw[i]), m, sm)      # moves with the clothes under it

    def strap(s, P, m, w=.03, t=.006, gap=.004, n=34):
        """P = list of (point, direction of the ray that finds the body there, or None for free points)"""
        Q, N = [], []
        for p, d in P:
            p = np.asarray(p, float); h, k = s.hit(p, d) if d is not None else (None, None)
            if d is not None and h is None: continue
            Q.append(h + k * gap if h is not None else p); N.append(k if h is not None else (0, 0, 0))
        Q, N = np.array(Q), np.array(N, float); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]; ok = np.linalg.norm(N, axis=1) > 0; N = np.stack([np.interp(L, L[ok], N[ok, k]) for k in range(3)], 1); q = smooth_line(Q, n); l2 = np.linspace(0, L[-1], n); N = np.stack([np.interp(l2, L, N[:, k]) for k in range(3)], 1); N /= np.linalg.norm(N, axis=1, keepdims=True); T_ = s.torso()[0]
        for i in range(n):      # never under the cloth
            h = T_.ray_cast(tuple(q[i] + N[i] * .08), tuple(-N[i]), .12)
            if h[0] is not None and h[3] < .08 + 0 * gap and l2[i] > .02 and l2[i] < L[-1] - .02: q[i] = np.array(h[0]) + N[i] * gap
        s.lay(ribbon(q, N, w, t), m, False)

    def put_backpack(s):
        c = s.J[NB['Spine1']]; z0 = c[2] + .02; back = max(s.hit((x, 1.0, z0 + z), (0, -1, 0), 2.0)[0][1] for x in (-.06, .06) for z in (-.1, 0, .1)); M = T(0, back + .072, z0 - .235); b = pillow(.29, .145, .45, .05, .045, 6, .90); s.add((xf(b[0], M), b[1]), 'Spine1', BAG, True); p = pillow(.225, .06, .21, .028, .022, 5, .94); s.add((xf(p[0], M @ T(0, .085, .045)), p[1]), 'Spine1', BAG, True)
        a = np.linspace(-.105, .105, 9); s.add(xf_(tube(np.c_[a, np.full(9, .1175), .222 + .010 * np.cos(a * 14)], .0032, 5), M), 'Spine1', PROP, True); a = np.linspace(0, pi, 11); s.add(xf_(tube(np.c_[np.cos(a) * .115, .02 + 0 * a, .30 + np.sin(a) * .135], .0032, 5), M @ T(0, .045, 0)), 'Spine1', PROP, True); s.add(xf_(tube(np.c_[np.cos(a) * .035, -.045 + 0 * a, .435 + np.sin(a) * .035], .006, 6), M), 'Spine1', PROP, True); sh = s.J[NB['LeftArm']]; nk = s.J[NB['Neck']]
        for k in (-1, 1): x = k * (sh[0] * .56); s.strap([((x * .8, back + .03, sh[2] - .015), None), ((x * .92, 1, sh[2] - .02), (0, -1, 0)), ((x, nk[1] + .03, sh[2] + .3), (0, 0, -1)), ((x, nk[1] - .03, sh[2] + .3), (0, 0, -1)), ((x * 1.02, -1, sh[2] - .06), (0, 1, 0)), ((x * 1.08, -1, sh[2] - .13), (0, 1, 0)), ((x * 1.22, -1, sh[2] - .20), (0, 1, 0)), ((k * 1, nk[1] - .02, sh[2] - .285), (-k, 0, 0)), ((k * .125, back + .02, z0 - .19), None)], BAG, .046, .009)

    def put_handbag(s):
        h = s.J[NB['LeftUpLeg']]; sh = s.J[NB['LeftArm']]; nk = s.J[NB['Neck']]; a = math.radians(38); d = np.array([math.sin(a), -math.cos(a), 0]); o = np.array([0, h[1], h[2] + .055]); p, n = s.hit(o + d * 1.0, -d, 1.2); c = p + d * .042; M = T(*(c - (0, 0, .105))) @ R('z', a); b = pillow(.235, .072, .165, .022, .020, 5, .95); s.add((xf(b[0], M), b[1]), 'Hips', BAG, True); f = pillow(.238, .012, .105, .005, .005, 3); s.add((xf(f[0], M @ T(0, -.036, .062)), f[1]), 'Hips', BAG, True); s.add(xf_(box(.030, .006, .018, (0, -.045, .078)), M), 'Hips', METAL)
        x = -sh[0] * .55; e0, e1 = (M @ np.r_[-.112, 0, .155, 1])[:3], (M @ np.r_[.112, 0, .155, 1])[:3]; zt = sh[2] + .3; L = lambda k: (e0[0] + (x - e0[0]) * k, e0[2] + (sh[2] - .03 - e0[2]) * k); B_ = lambda k: (.10 + (x - .10) * k, e1[2] + .02 + (sh[2] - .03 - e1[2]) * k)
        s.strap([(e0, None)] + [((L(k)[0], -1, L(k)[1]), (0, 1, 0)) for k in (.12, .3, .5, .7, .86)] + [((x, nk[1] - .025, zt), (0, 0, -1)), ((x, nk[1] + .03, zt), (0, 0, -1))] + [((B_(k)[0], 1, B_(k)[1]), (0, -1, 0)) for k in (.92, .72, .5, .3, .12)] + [((1, h[1] + .02, e1[2] + .035), (-1, 0, 0)), (e1, None)], BAG, .016, .004, .003, 60)

    def hand(s, side, x=0.0, y=0.0, z=0.0):
        """frame of a hand: x out of the palm, y from the index to the little finger, z against the fingers; origin in the middle of the palm"""
        m, d, a, n = s.palm[side]; M = np.eye(4); M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = n, a, -d, m; return M @ T(x, y, z)

    def put_phone(s, side='R'):
        M = s.hand(side, .026, -.012, -.030) @ R('x', math.radians(-32)); f = loft([np.c_[np.full(20, z), rounded(.074, .152, .010)] for z in (-.004, -.0032, .0032, .004)]); s.add(xf_(f, M), ('Left' if side == 'L' else 'Right') + 'Hand', PROP, False); s.add(xf_(box(.0006, .068, .144, (.0044, 0, 0)), M), ('Left' if side == 'L' else 'Right') + 'Hand', SCREEN)

    def put_shopping(s):
        s.carry = True; M = s.hand('R', .018, .0, -.045); w, t, h, d = .27, .12, .31, .15; sec = [np.c_[rounded(t * k, w, .004, 2), np.full(8, z)] for z, k in ((-d - h, 1), (-d - h * .5, 1.04), (-d, .92))]; v, f = loft(sec, caps=False); s.add(xf_((v, f), M), 'RightHand', PAPER); s.add(xf_(box(t, w, .003, (0, 0, -d - h)), M), 'RightHand', PAPER); a = np.linspace(-1, 1, 11)
        for k in (-1, 1): s.add(xf_(tube(np.c_[np.full(11, k * .03) * (.3 + .7 * np.abs(a) ** 2), a * .055, -d * np.abs(a) ** 2.2 + 0 * a], .0028, 5), M), 'RightHand', PAPER, True)

    def put_cup(s): M = s.hand('R', .045, 0, -.022) @ R('x', pi / 2); s.add(xf_(lathe([(0, -.055), (.028, -.055), (.038, .045), (.040, .047), (.038, .052), (.034, .056), (0, .056)], 20), M), 'RightHand', CUP, True)

    def put_glasses(s):
        E = np.concatenate([v for (v, *_x), t in zip(s.rest, s.tag) if t == 'eye']); hx = max(abs(s.J[NB['Head']][0]) + .076, .074); a = np.linspace(0, 2 * pi, 25)[:-1]
        for k in (-1, 1):
            e = E[E[:, 0] * k > 0]; c = np.array([e[:, 0].mean() * 1.03, e[:, 1].min() - .0135, e[:, 2].mean() - .003]); P = np.c_[np.sign(np.cos(a)) * np.abs(np.cos(a)) ** .72 * .0245, .0035 * np.cos(a) ** 2, np.sign(np.sin(a)) * np.abs(np.sin(a)) ** .72 * .0185]; s.add((tube(P + c, .0013, 6, close=True)), 'Head', GLASS, True); o = c + (k * .0245, .003, .006); s.add(tube([o, (k * hx * .93, o[1] + .018, o[2]), (k * hx, o[1] + .06, o[2]), (k * hx * .99, o[1] + .098, o[2] - .002), (k * hx * .97, o[1] + .118, o[2] - .022)], .0014, 5), 'Head', GLASS, True)
        i = np.linspace(-1, 1, 7); c = [np.array([E[E[:, 0] * k > 0][:, 0].mean() * 1.03, E[E[:, 0] * k > 0][:, 1].min() - .0135, E[:, 2].mean() + .003]) for k in (-1, 1)]; s.add(tube([(c[0] * (1 - q) + c[1] * q) * (1, 1, 1) for q in ((c[1][0] - .0245 + c[1][0] * 0 - c[0][0]) / (c[1][0] - c[0][0]) * (1 - w) + (c[0][0] + .0245 - c[0][0]) / (c[1][0] - c[0][0]) * w for w in np.linspace(0, 1, 5))], .0013, 5), 'Head', GLASS, True)

    def shave(s, z):
        """no hair above this height: something sits on the head"""
        for k, t in enumerate(s.tag):
            if t != 'hair': continue
            v, F, w, m, sm, U = s.rest[k]; ok = (v[F][..., 2] < z).all(1)
            if ok.any(): i, f = np.unique(F[ok], return_inverse=True); s.rest[k] = (v[i], f.reshape(-1, 4), (w[0][i], w[1][i]), m, sm, U[ok])
            else: s.tag[k] = 'gone'
        q = [t != 'gone' for t in s.tag]; s.rest = [r for r, a in zip(s.rest, q) if a]; s.tag = [t for t in s.tag if t != 'gone']; s._all = None

    def put_helmet(s):
        """open scooter helmet with edge trim, chin strap and a tinted visor pushed up"""
        c = s.head + (0, .004, .006); s.shave(c[2] - .035); na, ne = 40, 12; az = np.linspace(-pi, pi, na + 1)[:-1]; lo = np.radians(np.interp(np.abs(np.degrees(az)), (0, 32, 52, 75, 120, 180), (24, 20, -12, -40, -46, -40)))       # az = 0 is the face
        def shell(k, g=0.0): return [np.c_[np.sin(az) * .121 * k * np.cos(lo + (pi / 2 - lo) * t), -np.cos(az) * .143 * k * np.cos(lo + (pi / 2 - lo) * t), .136 * k * np.sin(lo + (pi / 2 - lo) * t)] + c for t in np.linspace(g, .985, ne)]
        O, I = shell(1.0), shell(.90); s.add(loft(O[::1] + I[::-1], caps=False), 'Head', HELM, True); s.add(tube((O[0] + I[0]) / 2, .0085, 6, close=True), 'Head', PROP, True); a = np.linspace(-1.05, 1.05, 15); V = [np.c_[np.sin(a) * .130 * math.cos(e), -np.cos(a) * .156 * math.cos(e), np.full(15, .145 * math.sin(e))] + c for e in np.radians((26, 34, 42, 50))]; g = np.concatenate(V); i = (np.arange(3)[:, None] * 15 + np.arange(14)).ravel(); s.add((g, np.stack([i, i + 1, i + 16, i + 15], 1)), 'Head', GLASS, True); e = np.array([.083, c[1] - .012, c[2] - .075]); z = min(v[:, 2].min() for (v, *_x), t in zip(s.rest, s.tag) if t == 'eye'); q = np.linspace(-1, 1, 13); s.add(tube(np.c_[q * .080, e[1] - .030 * (1 - q * q), z - .112 + .070 * np.abs(q) ** 2.4], .0035, 5), 'Head', PROP, True)

    # ---- posing
    def mats(s, ang):
        G = [None] * len(BN); legs = {}; feet = ang.get('_feet')
        for i, b in enumerate(BN):
            a = ang.get(b); M = np.eye(4)
            if b in legs: G[i] = legs[b]; continue
            if a is not None and a[0] == 'dir':   # absolute direction in the frame of the chest
                d0 = s.Jt[i] - s.J[i]; d0 /= np.linalg.norm(d0); d1 = G[NB['Spine1']][:3, :3] @ np.array(a[1]); d1 = G[PAR[i]][:3, :3].T @ d1; d1 /= np.linalg.norm(d1); v = np.cross(d0, d1); c = float(d0 @ d1); K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]]); Q = np.eye(4); Q[:3, :3] = np.eye(3) + K + K @ K / (1 + c + 1e-9); M = T(*s.J[i]) @ Q @ T(*-s.J[i])
            elif a is not None: q = [math.radians(x) for x in a]; M = T(*s.J[i]) @ R('z', q[2]) @ R('y', q[1]) @ R('x', q[0]) @ T(*-s.J[i])
            G[i] = M if PAR[i] < 0 else G[PAR[i]] @ M
            if b == 'Hips' and feet is not None: G[i], legs = s.stand(M, feet, ang.get('_shift', (0, 0)))
        return G

    def stand(s, H, feet, shift):
        """both feet stay flat on the ground at feet = ((x, y, turn) left, right); the hips move freely and as high as the straighter leg allows, the knees follow"""
        H = T(shift[0], shift[1], 0) @ H; q = []; up = []
        for n, (x, y, turn) in zip(('Left', 'Right'), feet):
            hip, knee, ank = (s.J[NB[n + k]] for k in ('UpLeg', 'Leg', 'Foot')); h = (H @ np.r_[hip, 1])[:3]; g = np.array([x, y, ank[2]]); lt, ls = np.linalg.norm(knee - hip), np.linalg.norm(ank - knee); D = .9965 * (lt + ls); up.append(g[2] + math.sqrt(max(D * D - (h[0] - x) ** 2 - (h[1] - y) ** 2, .01)) - h[2]); q.append((n, hip, knee, ank, h, g, lt, ls, math.radians(turn)))
        z = min(up); out = {}; unit = lambda v: v / np.linalg.norm(v)
        def frame(d, p): d = unit(d); p = unit(p - (p @ d) * d); return np.stack([d, p, np.cross(d, p)], 1)
        for n, hip, knee, ank, h, g, lt, ls, a in q:
            h = h + (0, 0, z); d = g - h; L = min(np.linalg.norm(d), lt + ls - 1e-5); d = unit(d); fwd = np.array([math.sin(a * .6), -math.cos(a * .6), 0]); p = unit(fwd - (fwd @ d) * d); c = (lt * lt + L * L - ls * ls) / (2 * lt * L); k = h + d * lt * c + p * lt * math.sqrt(max(1 - c * c, 0)); f0 = np.array([0, -1.0, 0])
            for b, a0, a1, b0, b1 in (('UpLeg', hip, knee, h, k), ('Leg', knee, ank, k, g)): Q = frame(b1 - b0, fwd) @ frame(a1 - a0, f0).T; M = np.eye(4); M[:3, :3] = Q; M[:3, 3] = b0 - Q @ a0; out[n + b] = M
            M = T(*g) @ R('z', a) @ T(*-ank); out[n + 'Foot'] = out[n + 'ToeBase'] = M
        return T(0, 0, z) @ H, out

    def all(s):
        """all points in one table: positions, four bones, four weights, which of them stand on the ground"""
        if s._all is None or s._all[4] != len(s.rest):
            wide = lambda a, n: np.pad(a, ((0, 0), (0, 4 - a.shape[1]))) if a.shape[1] < 4 else a; foot = np.concatenate([np.full(len(r[0]), t in ('shoe', 'skin', 'bottom')) for r, t in zip(s.rest, s.tag + ['thing'] * 99)]); W = [r[2] if isinstance(r[2], tuple) else (lambda i: (i, np.take_along_axis(r[2], i, 1)))(np.argsort(-r[2], 1)[:, :4]) for r in s.rest]; s._all = (np.concatenate([r[0] for r in s.rest]), np.concatenate([wide(a, 4) for a, b in W]), np.concatenate([wide(b, 4) for a, b in W]), foot, len(s.rest))
        return s._all

    def points(s, ang, ground=True, root=(0, 0, 0)):
        V, bi, bw, foot, _n = s.all(); s.G = s.mats(ang); A = np.array(s.G)[:, :3]; M = np.einsum('vk,vkij->vij', bw, A[bi]); p = np.einsum('vij,vj->vi', M[:, :, :3], V) + M[:, :, 3]; s.off = np.array([0, 0, -p[foot, 2].min() if ground else 0]) + root; return p + s.off

    def pose(s, ang, ground=True, root=(0, 0, 0), turn=0.0):
        p = s.points(ang, ground, root); mb = MB(); k = 0; M = R('z', turn) if turn else None
        for r in s.rest:
            v, F, w, m, sm = r[:5]; U = r[5] if len(r) > 5 else None; t = F[:, 2] == F[:, 3]; fs = [x for x in (F[~t], F[t][:, :3]) if len(x)]; mb.add((p[k:k + len(v)], fs), m, M, None if U is None else [x for x in (U[~t], U[t][:, :3]) if len(x)], sm); k += len(v)
        return mb

    def joint(s, b, tail=False): i = NB[b]; q = np.r_[(s.Jt if tail else s.J)[i], 1]; return (s.G[i] @ q)[:3] + s.off


def xf_(vf, M): return xf(vf[0], M), vf[1]
def slim(me):
    """keeps only the materials that this mesh really uses"""
    n = len(me.polygons); mi = np.zeros(n, np.int32); me.polygons.foreach_get('material_index', mi); u, k = np.unique(mi, return_inverse=True); ms = [me.materials[int(i)] for i in u]; me.materials.clear(); [me.materials.append(m) for m in ms]; me.polygons.foreach_set('material_index', k.astype(np.int32)); me.update(); return me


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
HAIR = dict(black=(.012, .010, .010), dark=(.034, .019, .012), brown=(.082, .042, .022), light=(.17, .098, .050), blond=(.40, .27, .135), auburn=(.17, .052, .022), grey=(.33, .32, .31), white=(.60, .58, .56))
PAL = dict(tee=[(.60, .58, .54), (.018, .020, .026), (.44, .050, .042), (.042, .080, .19), (.35, .28, .18), (.022, .11, .075), (.13, .13, .14), (.62, .34, .055), (.38, .12, .20), (.16, .28, .40), (.013, .013, .015), (.55, .45, .36), (.20, .055, .035), (.66, .65, .62)], shirt=[(.24, .045, .050), (.075, .13, .28), (.32, .32, .33), (.050, .13, .085), (.36, .25, .15), (.045, .048, .060), (.42, .40, .37)],
           parka=[(.050, .062, .038), (.014, .015, .018), (.024, .034, .068), (.22, .155, .085), (.085, .087, .095), (.14, .030, .028)], blouse=[(.30, .055, .070), (.48, .46, .43), (.060, .10, .22), (.030, .031, .036), (.42, .28, .10), (.09, .20, .17)], skirt=[(.040, .046, .036), (.018, .018, .022), (.12, .030, .036), (.030, .046, .10), (.25, .19, .12)], dress=[(.24, .012, .020), (.012, .012, .016), (.015, .032, .11), (.012, .090, .062), (.40, .22, .035), (.12, .022, .090), (.48, .44, .40)])


def picture(nt, f, data=False, vec=None):
    im = bpy.data.images.load(PIC + f, check_existing=True); im.colorspace_settings.name = 'Non-Color' if data else 'sRGB'; return nt.image(im, vec, ext='EXTEND').outputs[0]


def code(nt, f):
    """brightness relative to the mean, stored as sqrt(x / 3) in the red channel -> (value, second channel)"""
    p = nt.sep(picture(nt, f, True)); return nt.mul(nt.mul(p[0], p[0]), 3.0), p[1]


rnd = lambda nt, k: nt.fract(nt.mul(nt.attr('rnd', 'Fac', 'INSTANCER'), k)); obj = lambda nt: nt.node('ShaderNodeTexCoord').outputs['Object']
pick = lambda nt, r, cols: nt.ramp(r, [(i / len(cols), c) for i, c in enumerate(cols)], 'CONSTANT') if len(cols) > 1 else cols[0]
def weave(nt, x, p, scale=900, k=.10): return nt.add(x, nt.mul(nt.noise(p, scale, 1), k))


def make(name, q):
    """one shader per picture; what varies from copy to copy hangs on the random number of the instance"""
    kind, f = q['kind'], q['tex']; clear = lambda nt: nt.node('ShaderNodeBsdfTransparent').outputs[0]
    def skin(nt):
        c = picture(nt, f); r = rnd(nt, 7.31); c = nt.mix(1.0, c, nt.ramp(r, [(0, (.96, .95, .94)), (.45, (.84, .80, .77)), (.75, (.70, .64, .60)), (1, (.92, .87, .82))]), 'MULTIPLY'); l = nt.vmath('DOT_PRODUCT', c, (.3, .6, .1)); p = obj(nt); n = nt.noise(p, 420, 2)
        o = nt.node('ShaderNodeBsdfPrincipled'); i = o.inputs; nt.put(i['Base Color'], c); nt.put(i['Roughness'], nt.maprange(nt.noise(p, 38, 2), .3, .7, .40, .54)); nt.put(i['Specular IOR Level'], .42); nt.put(i['Normal'], nt.bump(nt.add(nt.mul(l, 1.4), nt.mul(n, .16)), .32, .0022)); nt.put(i['Subsurface Weight'], .10); nt.put(i['Subsurface Radius'], (1.0, .32, .16)); nt.put(i['Subsurface Scale'], .007); return o.outputs[0]
    def cloth(nt): x, _a = code(nt, f); p = obj(nt); c = nt.vmath('SCALE', pick(nt, rnd(nt, 17.13 if q['slot'] != 'bottom' else 29.77), PAL[q['pal']]), scale=nt.math('POWER', x, .85)); return nt.bsdf(nt.mix(nt.mul(nt.noise(p, 7, 3), .30), c, nt.vmath('SCALE', c, scale=.55)), .84, spec=.22, normal=nt.bump(weave(nt, x, p), .42, .0035), sheen=.22)
    def denim(nt):
        c = picture(nt, f); r = rnd(nt, 29.77); l = nt.vmath('DOT_PRODUCT', c, (.22, .66, .12)); g = nt.vmath('SCALE', pick(nt, r, [(1, 1, 1), (.42, .47, .62), (.10, .10, .11), (1, 1, 1), (.62, .62, .64), (2.1, 1.62, 1.08), (.055, .055, .06), (.50, .58, .80), (1.25, 1.02, .74)]), scale=l); keep = pick(nt, r, [(.9,) * 3, (.35,) * 3, (0,) * 3, (.75,) * 3, (0,) * 3, (0,) * 3, (0,) * 3, (.45,) * 3, (0,) * 3]); return nt.bsdf(nt.mix(nt.sep(keep)[0], g, c), .82, spec=.25, normal=nt.bump(weave(nt, nt.mul(l, 3.0), obj(nt), 700, .12), .45, .0035), sheen=.12)
    def hue(nt, c, r, hs, ss, vs): h = nt.node('ShaderNodeHueSaturation'); nt.put(h.inputs['Color'], c); [nt.put(h.inputs[k], nt.sep(pick(nt, r, [(x,) * 3 for x in v]))[0]) for k, v in (('Hue', hs), ('Saturation', ss), ('Value', vs))]; return h.outputs[0]
    def casual(nt): c = picture(nt, f); l = nt.vmath('DOT_PRODUCT', c, (.22, .66, .12)); return nt.bsdf(hue(nt, c, rnd(nt, 17.13), (.5, .5, .38, .97, .5, .56), (.95, .25, .7, .55, .05, 1.0), (1.35, 2.3, 1.1, 1.3, .55, .8)), .84, spec=.25, normal=nt.bump(weave(nt, nt.mul(l, 9.0), obj(nt)), .5, .004), sheen=.2)
    def suit(nt): c = picture(nt, f); l = nt.vmath('DOT_PRODUCT', c, (.22, .66, .12)); dark = nt.maprange(l, .10, .22, 1, 0); return nt.bsdf(nt.mix(dark, c, nt.mix(1.0, nt.vmath('SCALE', c, scale=1.15), pick(nt, rnd(nt, 17.13), [(1, 1, 1), (.72, .95, 1.9), (2.4, 2.35, 2.3), (.55, .55, .58), (3.0, 2.2, 1.5), (1.1, 1.25, 1.7)]), 'MULTIPLY', True)), .74, spec=.28, normal=nt.bump(weave(nt, nt.mul(l, 8.0), obj(nt), 1200, .10), .35, .003), sheen=.18)
    def printed(nt): c = picture(nt, f); return nt.bsdf(nt.vmath('SCALE', hue(nt, c, rnd(nt, 17.13), (.5, .60, .36, .5, .78, .5), (.95, .8, .85, .10, .8, 1.35), (1, .85, .8, .95, .75, .6)), scale=.80), .82, spec=.25, normal=nt.bump(weave(nt, 0.0, obj(nt)), .4, .003), sheen=.2)
    def shoe(nt): c = picture(nt, f); return nt.bsdf(nt.mix(1.0, c, pick(nt, rnd(nt, 41.3), [(1, 1, 1), (.62, .60, .58), (1.25, 1.2, 1.15), (.35, .35, .37)]), 'MULTIPLY'), .42, spec=.45, normal=nt.bump(nt.vmath('DOT_PRODUCT', c, (.3, .6, .1)), .4, .003))
    def eye(nt): return nt.bsdf(nt.vmath('SCALE', picture(nt, f), scale=.82), .10, spec=.6, coat=1.0)
    def strands(nt, x, c): return nt.bsdf(nt.vmath('SCALE', c, scale=nt.maprange(nt.math('POWER', x, 1.7), 0, 3.2, .10, 3.2)), .52, spec=.20, normal=nt.bump(x, .9, .006))
    def hair(nt): x, a = code(nt, f); return nt.mixsh(nt.maprange(a, .28, .72), clear(nt), strands(nt, x, pick(nt, rnd(nt, 13.7), [HAIR[k] for k in q['pal']])))
    def hair_full(nt): return strands(nt, code(nt, f)[0], pick(nt, rnd(nt, 13.7), [HAIR[k] for k in q['pal']]))
    def hair_own(nt): p = obj(nt); x = nt.maprange(nt.noise(nt.vmath('MULTIPLY', p, (1, 1, .16)), 420, 3), .3, .7, .35, 1.75); return strands(nt, x, pick(nt, rnd(nt, 13.7), [HAIR[k] for k in ('dark', 'brown', 'black', 'light')]))
    def brow(nt): x, a = code(nt, f); return nt.mixsh(nt.maprange(a, .18, .80, 0, .92), clear(nt), nt.bsdf((.20, .19, .18) if q.get('old') else (.020, .013, .010), .6, spec=.2))
    def work(nt): x, _a = code(nt, f); return nt.bsdf(nt.vmath('SCALE', (.10, .11, .13), scale=x), .85)
    m = mat('Person ' + name, dict(skin=skin, cloth=cloth, denim=denim, casual=casual, suit=suit, print=printed, shoe=shoe, eye=eye, hair=hair, hair_full=hair_full, hair_own=hair_own, brow=brow, work=work)[kind]); return m


def mats():
    bags = [(.02, .02, .022), (.23, .10, .04), (.32, .04, .035), (.05, .09, .16), (.42, .35, .22), (.10, .13, .08)]
    own = [mat('Bag', lambda nt: (lambda p, c: nt.bsdf(nt.mix(nt.mul(nt.noise(p, 14, 3), .35), c, nt.vmath('SCALE', c, scale=.5)), .52, spec=.4, normal=nt.bump(nt.add(nt.noise(p, 26, 3), nt.mul(nt.noise(p, 700, 1), .25)), .35, .006)))(obj(nt), pick(nt, rnd(nt, 53.9), bags))), mat('Prop', color=(.022, .022, .025), rough=.32), emat('Phone Screen', (.75, .86, 1.0), 5.0, False), mat('Helmet', lambda nt: nt.bsdf(pick(nt, rnd(nt, 61.7), [(.02, .02, .022), (.60, .59, .57), (.42, .03, .025), (.05, .10, .28), (.10, .10, .11)]), .18, coat=.6)), mat('Shoe Sole', color=(.03, .03, .03), rough=.6), mat('Buckle', color=(.72, .60, .38), rough=.25, metal=1.0), mat('Paper Bag', lambda nt: nt.bsdf(pick(nt, rnd(nt, 71.3), [(.55, .38, .22), (.62, .60, .56), (.05, .05, .055), (.42, .06, .06), (.10, .22, .20)]), .7, normal=nt.bump(nt.noise(obj(nt), 18, 3), .3, .01))), mat('Paper Cup', lambda nt: nt.bsdf(pick(nt, rnd(nt, 71.3), [(.62, .60, .56), (.40, .24, .13), (.10, .22, .16)]), .5)), mat('Glasses', color=(.018, .016, .016), rough=.16, spec=.6)]
    return own + [make(k, q) for k, q in PACK['mats'].items()]


WALKERS = [dict(id='m00'), dict(id='f01', acc=('handbag',)), dict(id='m02'), dict(id='f03', acc=('handbag',)), dict(id='m04', acc=('glasses',)), dict(id='f05', acc=('backpack',)), dict(id='m06', acc=('backpack',)), dict(id='f07', acc=('glasses',)), dict(id='f08', acc=('handbag',)), dict(id='m09', acc=('glasses', 'phone')), dict(id='f10'), dict(id='m11'), dict(id='m12', acc=('shopping',)), dict(id='m13'), dict(id='f14'), dict(id='f15', acc=('phone',))]
AMP = (1.0, .88, 1.05, .92, .74, .95, 1.0, .90, .70, .93, .98, .97, 1.0, 1.05, .86, .92); SWING = (1, .7, .9, .75, .55, .9, .9, .8, .5, .8, 1, .8, .8, 1.1, .75, .7)
NP = 24


def library():
    """-> collection with NP walk phases per walker (name order = walker * NP + phase), stride lengths, static people collection, names"""
    L = lib_coll('LIB walkers'); ms = mats(); stride = []; chars = [Char(r) for r in WALKERS]
    for i, c in enumerate(chars):
        ac = c.r.get('acc', ()); fy = []; me = None
        for k in range(NP):
            a = WALK(k / NP, AMP[i], SWING[i], carry='shopping' in ac, phone='phone' in ac)
            if me is None: me = slim(c.pose(a).mesh('walker', ms)); q = me
            else: q = me.copy(); q.vertices.foreach_set('co', c.points(a).astype(np.float32).ravel()); q.update()
            q.name = f'w{i:02d}_{k:02d}'; L.objects.link(bpy.data.objects.new(q.name, q)); fy.append(c.joint('LeftFoot')[1])
        fy = np.array(fy); s = np.diff(fy)[3:10].mean(); stride.append(abs(s) * NP)   # ground speed of the planted foot per cycle
    import alive; St, Si = alive.library(chars, ms); names = []
    return L, np.array(stride), St, names, Si, chars, ms
