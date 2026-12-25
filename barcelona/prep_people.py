"""Packs ready-dressed people for people.py into data/people.npz, data/people.json and data/people/*.jpg
Source: the CC0 MakeHuman data in the npm package ara3d-data 1.4.0 (body shapes, skins, hair, clothes, shoes); the skeleton and its weights are in data/human.npz.
python prep_people.py <package>/assets [id,id,...]     (only needed to rebuild the files, the packed result is part of the repo)"""
import sys, os, json, gzip, struct, functools, math
import numpy as np, bpy, cv2
from scipy import sparse
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from mathutils.bvhtree import BVHTree

B = sys.argv[1].rstrip('/') + '/'; HERE = os.path.dirname(os.path.abspath(__file__)); OUT = f'{HERE}/data/people'; os.makedirs(OUT, exist_ok=True)
D = np.load(f'{HERE}/data/human.npz'); BN = [str(b) for b in D['bones']]; W0 = np.zeros((len(D['V']), len(BN)), np.float32); np.put_along_axis(W0, D['bi'].astype(int), D['bw'], 1)
conv = lambda a: np.stack([a[..., 0], -a[..., 2], a[..., 1]], -1) * .1          # MakeHuman: decimetres, y up -> metres, z up, face towards -y

# ---------------------------------------------------------------------------------------------------- who
# race = shares of (caucasian, african, asian); hc = possible hair colours; every copy in the film gets its own colours for hair and clothes
_ = dict
CH = {
    'm00': _(sex='male', race=(.84, .06, .10), weight=-.05, muscle=.30, height=.0, skin='young_caucasian_male', hair='short02', hc='black dark brown', outfit='male_casualsuit04', shoes='shoes05', eye='brown', brow=2, smile=.35, seed=1),
    'f01': _(sex='female', race=(.88, .04, .08), weight=-.10, ideal=.5, height=.05, skin='young_caucasian_female', hair='long01', hc='dark brown light auburn', outfit='toigo_dress_with_tiered_skirt', shoes='shoes03', eye='brownlight', brow=10, smile=.55, seed=2),
    'm02': _(sex='male', race=(.95, 0, .05), muscle=.15, height=.14, skin='young_caucasian_male2', hair='short01', hc='dark brown light', outfit='male_casualsuit05', shoes='shoes04', eye='green', brow=1, smile=.1, seed=3),
    'f03': _(sex='female', race=(.90, .05, .05), ideal=.4, height=.15, skin='young_caucasian_female2', hair='ponytail01', hc='dark brown blond', outfit='female_elegantsuit01', shoes='shoes03', eye='blue', brow=6, smile=.35, seed=4),
    'm04': _(sex='male', race=(1, 0, 0), age=.78, weight=.45, height=-.05, skin='old_caucasian_male', hair='short04', hc='grey white', outfit='male_casualsuit03', shoes='shoes01', eye='grey', brow=8, smile=.25, seed=5),
    'f05': _(sex='female', race=(.25, 0, .75), weight=-.25, ideal=.4, height=.12, skin='young_asian_female', hair='toigo_blunt_bob_with_bangs', hc='black black dark', outfit='female_casualsuit01', shoes='shoes05', eye='darkbrown', brow=6, smile=.45, seed=6),
    'm06': _(sex='male', race=(.10, .90, 0), muscle=.40, height=.02, skin='young_african_male', hair='afro01', hc='black', outfit='male_casualsuit02', shoes='shoes02', eye='darkbrown', brow=2, smile=.5, seed=7),
    'f07': _(sex='female', race=(1, 0, 0), age=.22, weight=.08, ideal=.2, skin='middleage_caucasian_female', hair='toigo_curled_under_bob', hc='brown light blond auburn', outfit='toigo_female_suit', shoes='shoes03', eye='bluegreen', brow=10, smile=.3, seed=8),
    'f08': _(sex='female', race=(1, 0, 0), age=.80, weight=.30, height=-.25, skin='old_caucasian_female', hair='bob02', hc='grey white white', outfit='toigo_female_double-breasted_suit', shoes='shoes04', eye='blue', brow=6, smile=.4, seed=9),
    'm09': _(sex='male', race=(.92, .03, .05), age=.25, weight=.38, muscle=.05, skin='middleage_caucasian_male', hair='short02', hc='dark brown grey', outfit='male_casualsuit01', shoes='shoes01', eye='brown', brow=1, smile=.15, seed=10),
    'f10': _(sex='female', race=(.12, .88, 0), ideal=.4, muscle=.2, height=.12, skin='young_african_female', hair='afro01', hc='black dark', outfit='female_casualsuit02', shoes='shoes05', eye='darkbrown', brow=10, smile=.6, seed=11),
    'm11': _(sex='male', race=(.10, 0, .90), age=.18, weight=-.05, height=.16, skin='middleage_asian_male', hair='short01', hc='black', outfit='male_elegantsuit01', shoes='shoes04', eye='blackbrown', brow=4, smile=.05, seed=12),
    'm12': _(sex='male', race=(.15, 0, .85), weight=-.35, height=.12, skin='young_asian_male', hair='culturalibre_hair_02', hc='black dark', outfit='male_casualsuit06', shoes='shoes02', eye='darkbrown', brow=1, smile=.3, seed=13),
    'm13': _(sex='male', race=(.70, .20, .10), weight=-.15, muscle=.35, height=.02, skin='young_caucasian_male', hair='culturalibre_hair_05', hc='', outfit='male_casualsuit03', shoes='shoes02', eye='brownlight', brow=2, smile=.45, seed=14),
    'f14': _(sex='female', race=(.80, .10, .10), ideal=.5, height=.25, skin='young_caucasian_female2', hair='culturalibre_hair_01', hc='black dark', outfit='toigo_halter_dress_midi', shoes='shoes03', eye='green', brow=10, smile=.35, seed=15),
    'f15': _(sex='female', race=(.55, .35, .10), weight=.22, ideal=.2, height=-.10, skin='middleage_african_female', hair='toigo_blunt_bob', hc='black dark auburn', outfit='female_casualsuit01', shoes='shoes02', eye='brown', brow=10, smile=.5, seed=16),
    # the night shift: work jacket and trousers get their colours and reflective tape in worksite.py
    'w0': _(sex='male', race=(.95, .05, 0), weight=.05, muscle=.45, skin='young_caucasian_male2', hair='short04', hc='dark', outfit='male_casualsuit05', shoes='shoes02', eye='brown', brow=2, smile=0, seed=31, worker=True, grip=True),
    'w1': _(sex='male', race=(.15, .85, 0), weight=.20, muscle=.5, skin='middleage_african_male', hair='short04', hc='black', outfit='male_casualsuit05', shoes='shoes02', eye='darkbrown', brow=2, smile=.15, seed=32, worker=True, grip=True),
    'w2': _(sex='male', race=(1, 0, 0), age=.15, height=.2, muscle=.35, skin='middleage_caucasian_male', hair='short02', hc='brown', outfit='male_casualsuit05', shoes='shoes02', eye='green', brow=4, smile=.2, seed=33, worker=True, grip=True),
    'w3': _(sex='female', race=(.85, .05, .10), muscle=.3, height=.15, skin='young_caucasian_female', hair='ponytail01', hc='brown', outfit='male_casualsuit05', shoes='shoes02', eye='brown', brow=10, smile=.35, seed=34, worker=True, grip=True),
    'w4': _(sex='male', race=(.95, 0, .05), age=.40, weight=.50, skin='old_caucasian_male', hair='short04', hc='grey', outfit='male_casualsuit05', shoes='shoes02', eye='blue', brow=1, smile=.15, seed=35, worker=True)}
# clothes: which connected piece becomes which slot (lowest, highest point in MakeHuman units), how it is coloured. grey = neutral cloth that is dyed, rgb = keeps its own colours
JEANS = [('bottom', lambda lo, hi: lo < -6.5, 'rgb', 'denim')]
FIT = {
    'male_casualsuit01': [('top', lambda lo, hi: True, 'rgb', 'casual')],
    'male_casualsuit02': JEANS + [('top', lambda lo, hi: lo > 0, 'grey', 'tee')], 'male_casualsuit04': JEANS + [('top', lambda lo, hi: lo > 0, 'grey', 'tee')], 'male_casualsuit06': JEANS + [('top', lambda lo, hi: lo > 0, 'grey', 'tee')],
    'male_casualsuit03': JEANS + [('top', lambda lo, hi: lo > 0, 'grey', 'shirt')],
    'male_casualsuit05': JEANS + [('inner', lambda lo, hi: .9 < lo < 1.05, 'grey', 'shirt'), ('top', lambda lo, hi: lo > 0, 'grey', 'parka')],
    'male_elegantsuit01': [('top', lambda lo, hi: True, 'rgb', 'suit')],
    'female_casualsuit01': JEANS + [('top', lambda lo, hi: lo > 0, 'grey', 'tee')],
    'female_casualsuit02': [('bottom', lambda lo, hi: lo < 0, 'rgb', 'denim'), ('top', lambda lo, hi: lo > 0, 'grey', 'tee')],
    'female_elegantsuit01': [('bottom', lambda lo, hi: lo < 0, 'grey', 'skirt'), ('top', lambda lo, hi: lo > 0, 'grey', 'blouse')],
    'toigo_dress_with_tiered_skirt': [('top', lambda lo, hi: True, 'rgb', 'print')], 'toigo_halter_dress_midi': [('top', lambda lo, hi: True, 'grey', 'dress')],
    'toigo_female_suit': [('top', lambda lo, hi: True, 'rgb', 'suit')], 'toigo_female_double-breasted_suit': [('top', lambda lo, hi: True, 'rgb', 'suit')]}
LOGO = {'female_casualsuit01': (.690, .050, .945, .470), 'female_casualsuit02': (.690, .050, .945, .470), 'male_casualsuit04': (.465, .022, .660, .275), 'male_casualsuit02': (.465, .070, .660, .320), 'male_casualsuit06': 'plain'}      # printed emblem: the window x0, y0, x1, y1 of the picture that becomes plain cloth
BUDGET = dict(head=5200, hands=1500, limbs=900, cloth=5600, shoes=1500, hair=8800)      # triangles


# ---------------------------------------------------------------------------------------------------- reading the packs
def pack(f):
    d = gzip.decompress(open(B + f, 'rb').read()); assert d[:4] == b'MHP1'; n = struct.unpack('<I', d[4:8])[0]; h = json.loads(d[8:8 + n]); T = dict(Uint32Array=np.uint32, Float32Array=np.float32, Uint8Array=np.uint8, Uint16Array=np.uint16)
    return h['meta'], {a['name']: np.frombuffer(d, T[a['type']], a['length'], 8 + n + a['offset']) for a in h['arrays']}


CAT = json.load(open(B + 'catalog.json')); BM, BA = pack('base.pack'); TM, TA = pack('targets.pack'); TX = B + 'textures/'
BF = BA['faceVerts'].reshape(-1, 4).astype(int); BU = BA['uvs'].reshape(-1, 2)[BA['faceUVs'].astype(int).reshape(-1, 4)]


def shape(V, n, w):
    """adds a body shape; indices and offsets are stored as differences to the one before"""
    if abs(w) < 1e-6: return
    o, c, s = TM['targets'][n]
    if c: q = lambda k: (TA[k + 'lo'][o:o + c].astype(np.uint16) | (TA[k + 'hi'][o:o + c].astype(np.uint16) << 8)).astype(np.int16).astype(int).cumsum().astype(np.int16) * float(s); np.add.at(V, np.cumsum(TA['idx'][o:o + c].astype(int)), np.stack([q('x'), q('y'), q('z')], 1) * w)


def human(r):
    V = BA['positions'].reshape(-1, 3).astype(float).copy(); sex, age = r['sex'], r.get('age', 0.0); three = lambda x: (('min', max(-x, 0)), ('average', 1 - abs(x)), ('max', max(x, 0))); h, idl = r.get('height', 0.0), r.get('ideal', .15); race = dict(zip(('caucasian', 'african', 'asian'), r['race']))
    for ag, wa in (('young', 1 - age), ('old', age)):
        for k, w in race.items(): shape(V, f'macrodetails/{k}-{sex}-{ag}', w * wa)
        for mu, wm in three(r.get('muscle', 0.0)):
            for we, ww in three(r.get('weight', 0.0)): k = f'{sex}-{ag}-{mu}muscle-{we}weight'; w = wa * wm * ww; shape(V, f'macrodetails/universal-{k}', w); shape(V, f'macrodetails/height/{k}-{"max" if h > 0 else "min"}height', w * abs(h)); shape(V, f'macrodetails/proportions/{k}-idealproportions', w * idl)
    # a face of its own: a few small, always symmetric changes
    g = np.random.default_rng(r['seed']); T = TM['targets']; two = lambda n, a, b, x: [shape(V, f'{p}-{b if x > 0 else a}', abs(x)) for p in ([n] if '/l-' not in n else [n, n.replace('/l-', '/r-')])]; k = 1.0 if sex == 'male' else .7
    for n, a, b, s in (('nose/nose-scale-horiz', 'decr', 'incr', .30), ('nose/nose-scale-vert', 'decr', 'incr', .28), ('nose/nose-hump', 'decr', 'incr', .35), ('nose/nose-point', 'down', 'up', .30), ('nose/nose-point-width', 'decr', 'incr', .30), ('chin/chin-width', 'decr', 'incr', .35), ('chin/chin-prominent', 'decr', 'incr', .30), ('chin/chin-height', 'decr', 'incr', .30), ('mouth/mouth-scale-horiz', 'decr', 'incr', .30), ('mouth/mouth-upperlip-volume', 'decr', 'incr', .35), ('mouth/mouth-lowerlip-volume', 'decr', 'incr', .35), ('cheek/l-cheek-bones', 'decr', 'incr', .35), ('cheek/l-cheek-volume', 'decr', 'incr', .35), ('eyes/l-eye-scale', 'decr', 'incr', .22), ('head/head-scale-horiz', 'decr', 'incr', .20), ('ears/l-ear-scale', 'decr', 'incr', .30), ('ears/l-ear-wing', 'decr', 'incr', .35), ('forehead/forehead-scale-vert', 'decr', 'incr', .25)): two(n, a, b, k * float(np.clip(g.normal(0, s), -.6, .6)))
    shape(V, 'head/head-' + str(g.choice(['oval', 'round', 'square', 'rectangular', 'diamond', 'triangular', 'invertedtriangular'])), .30 * k); rc = max(race, key=race.get); e = f'expression/units/{rc}/'
    shape(V, e + 'mouth-corner-puller', r.get('smile', 0) * .8); [shape(V, f'{e}eye-{q}-closure', .13 + .10 * r.get('smile', 0)) for q in ('left', 'right')]; b = float(g.uniform(.25, .55)); [shape(V, f'{e}eyebrows-{q}-inner-up', b) for q in ('left', 'right')]
    return V


@functools.lru_cache(None)
def neutral(sex): V = BA['positions'].reshape(-1, 3).astype(float).copy(); shape(V, f'macrodetails/caucasian-{sex}-young', 1); return V


def curl(V, grip):
    """relaxed hands with bent fingers instead of the stretched ones of the model; grip = a fist that can hold a phone or a tool"""
    n = [b['name'] for b in BM['bones']]; J = BM['joints']; pt = lambda k, e: V0[J[f'{k}____{e}']].mean(0); wo, wb, wv = BA['wOff'], BA['wBone'], BA['wVal']; vi = np.repeat(np.arange(len(wo) - 1), np.diff(wo.astype(int))); V0 = V.copy()
    for S in 'LR':
        ac = pt(f'finger5-1.{S}', 'head') - pt(f'finger2-1.{S}', 'head'); ac /= np.linalg.norm(ac)
        for f in range(2, 6):
            h = [pt(f'finger{f}-{j}.{S}', 'head') for j in (1, 2, 3)]; t = pt(f'finger{f}-3.{S}', 'tail'); d = t - h[0]; d /= np.linalg.norm(d); ax = ac - (ac @ d) * d; ax /= np.linalg.norm(ax); bow = (h[1] + h[2]) / 2 - (h[0] + t) / 2; sg = 1 if np.cross(ax, d) @ -bow > 0 else -1; G = np.eye(4)
            for j, a in enumerate((46, 52, 30) if grip and S == 'R' else (3 + 2 * f, 7 + f, 5)):
                a = math.radians(a) * sg; K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]]); R = np.eye(3) + math.sin(a) * K + (1 - math.cos(a)) * K @ K; M = np.eye(4); M[:3, :3] = R; M[:3, 3] = h[j] - R @ h[j]; G = G @ M; m = wb == n.index(f'finger{f}-{j + 1}.{S}'); i, w = vi[m], wv[m][:, None]; V[i] += w * (V0[i] @ G[:3, :3].T + G[:3, 3] - V0[i])
    return V


def proxy(f, V):
    """clothes and hair hang on three body points per vertex -> vertices, faces (n, 4), corner uv (n, 4, 2), bone weights, body points to leave out"""
    m, a = pack(f); r = a['refs'].reshape(-1, 3).astype(int); w = a['weights'].reshape(-1, 3); s = np.array([abs(V[e[0], k] - V[e[1], k]) / e[2] if e else 1.0 for k, e in enumerate(m['scale'])]); v = (V[r] * w[..., None]).sum(1) + a['offsets'].reshape(-1, 3) * s; fs, fv, fu = a['faceSizes'].astype(int), a['faceVerts'].astype(int), a['faceUVs'].astype(int)
    if len(fv) == 4 * len(fs): F, X = fv.reshape(-1, 4).copy(), fu.reshape(-1, 4).copy(); t = fs == 3; F[t, 3] = F[t, 2]; X[t, 3] = X[t, 2]
    else: j = np.array([(o, o + k, o + k + 1, o + min(k + 2, n - 1)) for o, n in zip(np.r_[0, np.cumsum(fs)[:-1]], fs) for k in range(1, n - 1, 2)]); F, X = fv[j], fu[j]
    wb = np.einsum('vk,vkb->vb', np.clip(w, 0, None), W0[r]); return v, F, a['uvs'].reshape(-1, 2)[X], wb / np.maximum(wb.sum(1, keepdims=True), 1e-6), a['deleteVerts'].astype(int), m


# ---------------------------------------------------------------------------------------------------- pictures
def load(f):
    a = cv2.imread(TX + f, cv2.IMREAD_UNCHANGED)
    if a is None or a.ndim == 2 and f.endswith('.png'): from PIL import Image; a = cv2.cvtColor(np.array(Image.open(TX + f).convert('RGBA')), cv2.COLOR_RGBA2BGRA)
    return cv2.cvtColor(a, cv2.COLOR_GRAY2BGR) if a.ndim == 2 else a


lin = lambda a: np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)
def cover(U, F, w, h, grow):
    """mask of the picture that these faces use"""
    m = np.zeros((h, w), np.uint8); p = np.round(np.stack([U[..., 0] * w, (1 - U[..., 1]) * h], -1) * 16).astype(np.int32); [cv2.fillConvexPoly(m, q, 255, cv2.LINE_8, 4) for q in p]; return cv2.dilate(m, np.ones((grow * 2 + 1,) * 2, np.uint8)) if grow else m


def spread(a, m):
    """fills everything outside the mask with the nearest used colour, so nothing else is stored and no dark seams appear"""
    from scipy.ndimage import distance_transform_edt as edt; i = edt(m == 0, return_distances=False, return_indices=True); b = a[i[0], i[1]]; s = cv2.blur(b, (31, 31)); return np.where((m > 0)[..., None] if a.ndim == 3 else m > 0, a, s)


DONE = {}
def part_picture(name, src, U, F, mode, px, logo=None):
    """cuts the used rectangle out of the clothes picture -> new uv; mode grey: brightness relative to the mean, coded as sqrt(x / 3)"""
    a = load(src)[..., :3]; H, W = a.shape[:2]
    if logo == 'plain': a = np.full_like(a, 128)
    elif logo:      # cloth from the plain back of the shirt goes over the emblem
        x0, y0, x1, y1 = [int(q * k) for q, k in zip(logo, (W, H, W, H))]; m = cover(U, F, W, H, 0) > 0; med = np.median(a[m], 0); w, h = x1 - x0, y1 - y0; best = min(((np.abs(a[yy:yy + h, xx:xx + w].astype(float) - med).mean(), yy, xx) for yy in range(0, H - h, 24) for xx in range(0, W - w, 24) if m[yy:yy + h, xx:xx + w].all() and (xx + w < x0 or xx > x1 or yy > y1)), default=None); f = np.zeros((h, w)); g = int(min(w, h) * .10); f[g:-g, g:-g] = 1; f = cv2.GaussianBlur(f, (0, 0), g * .45)[..., None]; c = a[best[1]:best[1] + h, best[2]:best[2] + w].astype(float) if best else np.broadcast_to(med, (h, w, 3)); print('   emblem', src, best); a = a.copy(); a[y0:y1, x0:x1] = np.clip(a[y0:y1, x0:x1] * (1 - f) + c * f, 0, 255).astype(np.uint8)
    lo, hi = U.reshape(-1, 2).min(0), U.reshape(-1, 2).max(0); pad = .012; lo, hi = np.maximum(lo - pad, 0), np.minimum(hi + pad, 1); x0, x1, y0, y1 = int(lo[0] * W), int(math.ceil(hi[0] * W)), int((1 - hi[1]) * H), int(math.ceil((1 - lo[1]) * H)); U2 = np.stack([(U[..., 0] * W - x0) / (x1 - x0), 1 - ((1 - U[..., 1]) * H - y0) / (y1 - y0)], -1); f = f'{name}.jpg'
    if f not in DONE:
        m = cover(U, F, W, H, 5); a = spread(a, m)[y0:y1, x0:x1]; mm = m[y0:y1, x0:x1] > 0; k = min(1.0, px / max(a.shape[:2])); size = (max(8, int(a.shape[1] * k)), max(8, int(a.shape[0] * k)))
        if mode == 'grey': g = lin(a / 255.0) @ (.0722, .7152, .2126); g /= g[mm].mean(); a = (np.sqrt(np.clip(g / 3, 0, 1)) * 255).astype(np.uint8)
        a = cv2.resize(a, size, interpolation=cv2.INTER_AREA); cv2.imwrite(f'{OUT}/{f}', a, [cv2.IMWRITE_JPEG_QUALITY, 88]); DONE[f] = size
    return U2, f


def hair_picture(name, src, px=1024, dark=False):
    """red = brightness of the strands relative to their mean (sqrt(x / 3)), green = opacity"""
    f = f'{name}.jpg'
    a = load(src); A = a[..., 3] if a.shape[2] == 4 else np.full(a.shape[:2], 255, np.uint8)
    if f not in DONE:
        g = lin(a[..., :3] / 255.0) @ (.0722, .7152, .2126); g = np.ones_like(g) if dark else g / max(g[A > 128].mean(), 1e-6); r = (np.sqrt(np.clip(g / 3, 0, 1)) * 255); r = spread(r.astype(np.uint8), (A > 60).astype(np.uint8)); q = np.stack([np.zeros_like(A), A, r], -1); q = cv2.resize(q, (px, px), interpolation=cv2.INTER_AREA) if max(q.shape) > px else q; cv2.imwrite(f'{OUT}/{f}', q, [cv2.IMWRITE_JPEG_QUALITY, 90, cv2.IMWRITE_JPEG_SAMPLING_FACTOR, cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444]); DONE[f] = q.shape[:2]
    return f, A


# ---------------------------------------------------------------------------------------------------- meshes
tris = lambda F: int((F[:, 2] != F[:, 3]).sum() + len(F))
def fewer(v, F, U, W, most):
    """collapses edges until about `most` triangles are left; keeps the uv, takes the weights from the old points"""
    if tris(F) <= most * 1.08: return v, F, U, W
    me = bpy.data.meshes.new('t'); q = F[:, 2] != F[:, 3]; me.from_pydata(v.tolist(), [], [f.tolist() for f in F[q]] + [f[:3].tolist() for f in F[~q]]); me.uv_layers.new(name='u').uv.foreach_set('vector', np.concatenate([U[q].ravel(), U[~q][:, :3].ravel()]).astype(np.float32)); o = bpy.data.objects.new('t', me); bpy.context.scene.collection.objects.link(o); md = o.modifiers.new('d', 'DECIMATE'); md.ratio = most / tris(F); md.use_collapse_triangulate = True; e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); m = e.to_mesh(); v2 = np.zeros(len(m.vertices) * 3, np.float32); m.vertices.foreach_get('co', v2); v2 = v2.reshape(-1, 3).astype(float); n = len(m.polygons); T = np.zeros(n * 3, np.int32); m.loops.foreach_get('vertex_index', T); u = np.zeros(n * 6, np.float32); m.uv_layers[0].uv.foreach_get('vector', u); T = T.reshape(-1, 3); u = u.reshape(-1, 3, 2); e.to_mesh_clear(); bpy.data.objects.remove(o); bpy.data.meshes.remove(me); di, ii = cKDTree(v).query(v2, k=3); k = 1 / (di + 1e-6); W2 = (W[ii] * k[..., None]).sum(1)
    return v2, T[:, [0, 1, 2, 2]], u[:, [0, 1, 2, 2]], W2 / W2.sum(1, keepdims=True)


def used(v, F, U, W): i, k = np.unique(F, return_inverse=True); return v[i], k.reshape(F.shape), U, W[i]
def sphere_dirs(n): i = np.arange(n) + .5; z = 1 - 2 * i / n; a = math.pi * (1 + 5 ** .5) * i; r = np.sqrt(1 - z * z); return np.c_[r * np.cos(a), r * np.sin(a), z]


def seen(P, blockers, two_sided):
    """faces of P that can be seen from anywhere outside (32 rays each); everything else inside clothes and mouth is dropped"""
    v, F = P; T = BVHTree.FromPolygons(np.concatenate([b[0] for b in blockers]).tolist(), [f for f in np.concatenate([b[1][:, :3] + o for b, o in zip(blockers, np.cumsum([0] + [len(b[0]) for b in blockers]))]).tolist()] + [f for f in np.concatenate([b[1][b[1][:, 2] != b[1][:, 3]][:, [0, 2, 3]] + o for b, o in zip(blockers, np.cumsum([0] + [len(b[0]) for b in blockers]))]).tolist()]); c = v[F].mean(1); n = np.cross(v[F[:, 2]] - v[F[:, 0]], v[F[:, 3]] - v[F[:, 1]]); s = np.linalg.norm(n, axis=1) < 1e-12; n[s] = np.cross(v[F[s, 1]] - v[F[s, 0]], v[F[s, 2]] - v[F[s, 0]]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12); DR = sphere_dirs(48); ok = np.zeros(len(F), bool)
    for i in range(len(F)):
        for d in DR:
            q = d @ n[i]
            if abs(q) < .08 or q < 0 and not two_sided: continue
            if T.ray_cast((c[i] + n[i] * math.copysign(.0012, q)).tolist(), d.tolist(), .45)[0] is None: ok[i] = True; break
    return ok


def grow(F, n, ok, rings=1):
    for _i in range(rings): p = np.zeros(n, bool); p[F[ok]] = True; ok = p[F].any(1)
    return ok


def near_shift(v, V, d):
    """the difference between two shapes of the body, carried over to a thinned mesh"""
    if np.abs(d).max() < 1e-5: return None
    i = np.unique(BF); di, ii = cKDTree(V[i]).query(v, k=3); k = 1 / (di + 1e-6); g = (d[i][ii] * k[..., None]).sum(1) / k.sum(1, keepdims=True); return g if np.abs(g).max() > 1e-3 else None


# ---------------------------------------------------------------------------------------------------- everything together
MATS, ARR, META, SKINS = {}, {}, {}, {}
def person(id, r):
    VS = human(r); V = curl(VS, False); VG = curl(VS, True); P = []; gone = np.zeros(len(V), bool); add = lambda slot, key, v, F, U, W, solid=True, most=None: P.append([slot, key, *used(conv(v) if solid is not None else v, F, U, W), solid, most]); fit = r['outfit']; src = next(c for c in CAT['outfits'] if c['id'] == fit)['material']['diffuse']
    v, F, U, W, dl, m = proxy(f'proxies/outfit_{fit}.pack', V); gone[dl] = True; e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 3]]]); lab = connected_components(sparse.csr_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (len(v),) * 2), directed=False)[1][F[:, 0]]; zz = proxy(f'proxies/outfit_{fit}.pack', neutral('female' if 'female' in fit or 'dress' in fit else 'male'))[0][:, 1]; slot = np.full(len(F), -1); rules = FIT[fit]
    big = {}
    for k in np.unique(lab): q = lab == k; y = zz[np.unique(F[q])]; big[k] = (y.min(), y.max(), q.sum())
    for k, (lo, hi, n) in big.items():
        for j, (nm, rule, mode, pal) in enumerate(rules):
            if rule(lo, hi): slot[lab == k] = j; break
    for j, (nm, rule, mode, pal) in enumerate(rules):
        q = slot == j
        if not q.any(): print('   no piece for', nm, {k: (round(float(a), 2), round(float(b), 2), int(n)) for k, (a, b, n) in big.items()}); continue
        jeans = nm == 'bottom' and mode == 'rgb' and fit != 'female_casualsuit02'; tn = ('jeans_' + r['sex'] if jeans and r['sex'] == 'female' or jeans and r['outfit'].startswith('female') else 'jeans') if jeans else f'{fit}_{nm}'; work = r.get('worker') and nm in ('top', 'bottom')
        if work and nm == 'bottom': mode = 'grey'; tn = 'jeans_grey'
        U2, f = part_picture(tn, src, U[q], F[q], mode, 1100, LOGO.get(fit) if nm == 'top' else None); key = f'{tn}:{"work" if work else pal}'; MATS[key] = dict(kind='work' if work else ('cloth' if mode == 'grey' else pal), tex=f, pal=pal, slot=nm); add(nm, key, v, F[q], U2, W, True, int(BUDGET['cloth'] * q.sum() / len(F)) + 350)
    c = next(c for c in CAT['shoes'] if c['id'] == r['shoes']); v, F, U, W, dl, m = proxy(c['file'], V); U2, f = part_picture(r['shoes'], c['material']['diffuse'], U, F, 'rgb', 640); e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 3]]]); lab = connected_components(sparse.csr_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (len(v),) * 2), directed=False)[1][F[:, 0]]; sock = np.isin(lab, [k for k in np.unique(lab) if (lab == k).sum() == 126]); rim = v[np.unique(F[~sock]), 1].max(); ym = v[F][..., 1].mean(1)
    if 'dress' in fit or 'elegantsuit01' in fit and r['sex'] == 'female' or fit == 'toigo_female_suit': dl = dl[V[dl, 1] < rim - .22]; keep = ~sock                    # bare ankles
    elif fit == 'female_casualsuit02': keep = np.ones(len(F), bool)                                                                                           # short socks
    else: keep = ~sock | (ym < rim + .18)                                                                                                                     # hidden by the trousers
    gone[dl] = True; F, U, U2 = F[keep], U[keep], U2[keep]; MATS[r['shoes']] = dict(kind='shoe', tex=f, slot='shoe'); add('shoe', r['shoes'], v, F, U2, W, True, BUDGET['shoes'])
    # skin: only what the clothes leave free
    keep = ~gone[BF].any(1); sk = r['skin']; dom = W0.argmax(1); hd = np.isin(dom, [BN.index(b) for b in ('Head', 'Neck1', 'Neck')])[BF].any(1); hn = np.isin(dom, [i for i, b in enumerate(BN) if 'Finger' in b or 'Thumb' in b or b.endswith('Hand')])[BF].any(1) & ~hd; MATS['skin_' + sk] = dict(kind='skin', tex=f'skin_{sk}.jpg', slot='skin')
    for q, b in ((hd, 'head'), (hn, 'hands'), (~hd & ~hn, 'limbs')):
        if (keep & q).any(): add('skin', 'skin_' + sk, V, BF[keep & q], BU[keep & q], W0, True, BUDGET[b] if b != 'limbs' else int(min(3600, tris(BF[keep & q]) * .75)))
    v, F, U, W, dl, m = proxy('proxies/eyes_low-poly.pack', V); e = f'eyes_{r["eye"]}'; f = e + '.jpg'
    if f not in DONE: a = load(e + '.png'); cv2.imwrite(f'{OUT}/{f}', cv2.resize(a[..., :3], (512, 512), interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 90]); DONE[f] = 1
    MATS[e] = dict(kind='eye', tex=f, slot='eye'); add('eye', e, v, F, U, W)
    old = 'grey' in r['hc'] or 'white' in r['hc']; pic = {}
    for kind, n, src in (('brow', f'eyebrows_eyebrow{r["brow"]:03d}', None), ('lash', 'eyelashes_eyelashes01', None)):
        v, F, U, W, dl, m = proxy(f'proxies/{n}.pack', V); f, A = hair_picture(n.split('_')[1], n + '.png', 512, True); MATS[f'{kind}:{f[:-4]}{":old" if old else ""}'] = dict(kind='brow', tex=f, slot='brow', old=old); add('brow', f'{kind}:{f[:-4]}{":old" if old else ""}', v, F, U, W, False)
    hs = r['hair']; c = next(c for c in CAT['hair'] if c['id'] == hs); v, F, U, W, dl, m = proxy(c['file'], V); own = hs == 'culturalibre_hair_05'
    if own: U2, f = part_picture('hair_' + hs, c['material']['diffuse'], U, F, 'rgb', 1024); MATS['hair:' + hs] = dict(kind='hair_own', tex=f, slot='hair'); add('hair', 'hair:' + hs, v, F, U2, W, False, BUDGET['hair'])
    else:
        f, A = hair_picture('hair_' + hs, c['material'].get('dye', c['material']['diffuse'])); H_, W_ = A.shape; g = np.linspace(.06, .94, 7); a, b = [x.ravel() for x in np.meshgrid(g, g)]; bw = np.stack([(1 - a) * (1 - b), a * (1 - b), a * b, (1 - a) * b], 1); p = np.einsum('sk,fkc->fsc', bw, U); al = A[np.clip(((1 - p[..., 1]) % 1 * H_).astype(int), 0, H_ - 1), np.clip((p[..., 0] % 1 * W_).astype(int), 0, W_ - 1)] / 255.0; full = al.min(1) > .80; none = al.max(1) < .12; pal = '-'.join(dict.fromkeys(r['hc'].split()))
        for q, nm in ((full, 'hair_full'), (~full & ~none, 'hair')):
            if q.any(): key = f'{nm}:{hs}:{pal}'; MATS[key] = dict(kind=nm, tex=f, pal=r['hc'].split(), slot='hair'); add('hair', key, v, F[q], U[q], W, False, None)
        print('   hair', hs, 'faces', len(F), 'solid', int(full.sum()), 'empty', int(none.sum()), end='')
    # drop what nobody can see, then thin out
    bl = [(p[2], p[3]) for p in P if p[6]]; n0 = sum(tris(p[3]) for p in P); Q = []
    for slot, key, v, F, U, W, solid, most in P:
        if solid and slot != 'eye': ok = grow(F, len(v), seen((v, F), bl, slot in ('top', 'bottom', 'inner')), 2 if slot != 'skin' else 1); F, U = F[ok], U[ok]
        if not len(F): continue
        v, F, U, W = used(v, F, U, W)
        if slot == 'skin': SKINS.setdefault(r['skin'], []).append(U)
        if most: v, F, U, W = used(*fewer(v, F, U, W, most))
        Q.append((slot, key, v, F, U, W))
    vm = conv(V); JM = BM['joints']; vs = conv(VS); pj = lambda k: vs[JM[k]].mean(0)
    for S_ in 'LR':      # palm: middle of the hand, finger direction, index to little finger, outward normal of the palm
        a, b, c = pj(f'finger2-1.{S_}____head'), pj(f'finger5-1.{S_}____head'), pj(f'wrist.{S_}____head'); m = pj(f'finger3-1.{S_}____head') * .5 + pj(f'finger4-1.{S_}____head') * .5; d = m - c; d /= np.linalg.norm(d); x = b - a; x -= (x @ d) * d; x /= np.linalg.norm(x); n = np.cross(d, x) * (1 if S_ == 'R' else -1); tip = conv(V)[JM[f'finger3-3.{S_}____tail']].mean(0); n = n if (tip - pj(f'finger3-1.{S_}____head')) @ n > 0 else -n; ARR[f'{id}_palm{S_}'] = np.array([m, d, x, n], np.float32)
    J, Jt = vm[D['head']].mean(1), vm[D['tail']].mean(1); META[id] = dict(sex=r['sex'], hair=hs, grip=bool(r.get('grip')), parts=[(s, k) for s, k, *_x in Q]); ARR[id + '_J'], ARR[id + '_Jt'] = J.astype(np.float32), Jt.astype(np.float32)
    for i, (s, k, v, F, U, W) in enumerate(Q):
        bi = np.argsort(-W, 1)[:, :4]; bw = np.take_along_axis(W, bi, 1); bw = np.round(bw / bw.sum(1, keepdims=True) * 255).astype(np.uint8); assert np.abs(v).max() < 2.0 and len(v) < 65535; U = U - np.floor(U.min((1, 2), keepdims=True)) if U.min() < -.001 or U.max() > 1.001 else U; U = np.clip(U, 0, 1); ARR[f'{id}_{i}_v'] = np.round(v * 16000).astype(np.int16); ARR[f'{id}_{i}_f'] = F.astype(np.uint16); ARR[f'{id}_{i}_u'] = np.round(U * 65535).astype(np.uint16); ARR[f'{id}_{i}_bi'] = bi.astype(np.uint8)
        if s == 'skin' and (gd := near_shift(v, vm, conv(VG) - vm)) is not None: ARR[f'{id}_{i}_g'] = np.round(gd * 16000).astype(np.int16)
        ARR[f'{id}_{i}_bw'] = bw
    cnt = {}
    for s, k, v, F, *_x in Q: cnt[s] = cnt.get(s, 0) + tris(F)
    print(' |', id, 'height', round(float(vm[:13380, 2].max() - vm[:13380, 2].min()), 2), 'triangles', n0, '->', sum(cnt.values()), cnt, flush=True)


if __name__ == '__main__':
    bpy.ops.wm.read_factory_settings(use_empty=True); ids = sys.argv[2].split(',') if len(sys.argv) > 2 else list(CH)
    for i in ids: person(i, CH[i])
    for sk, us in SKINS.items():       # skin pictures: only the parts of face, neck, hands, arms and legs that somebody in the film shows
        a = load(f'skin_{sk}.jpg')[..., :3]; U = np.concatenate(us); m = cover(U, None, a.shape[1], a.shape[0], 9); cv2.imwrite(f'{OUT}/skin_{sk}.jpg', spread(a, m), [cv2.IMWRITE_JPEG_QUALITY, 87])
    np.savez_compressed(f'{HERE}/data/people.npz', **ARR); json.dump(dict(mats=MATS, people=META), open(f'{HERE}/data/people.json', 'w'), indent=0); print('pictures', len(os.listdir(OUT)), round(sum(os.path.getsize(f'{OUT}/{f}') for f in os.listdir(OUT)) / 1e6, 1), 'MB, meshes', round(os.path.getsize(f'{HERE}/data/people.npz') / 1e6, 1), 'MB')
