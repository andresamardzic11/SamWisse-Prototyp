"""Packs the CC0 MakeHuman/MPFB2 base points, skeleton and skin weights into data/human.npz; shapes, faces and clothes come from prep_people.py.
python prep_human.py <path to mpfb2 data folder>   (only needed to rebuild the file, the packed result is part of the repo)"""
import sys, json, os
import numpy as np

B = sys.argv[1]; V, F, g = [], {}, None
for l in open(f'{B}/3dobjs/base.obj'):
    t = l.split()
    if not t: continue
    if t[0] == 'v': V.append([float(x) for x in t[1:4]])
    elif t[0] == 'g': g = t[1]
    elif t[0] == 'f': q = [int(x.split('/')[0]) - 1 for x in t[1:]]; F.setdefault(g, []).append(q if len(q) == 4 else q + [q[-1]])
V = np.array(V); conv = lambda a: np.stack([a[:, 0], -a[:, 2], a[:, 1]], 1) * .1; out = dict(V=conv(V).astype(np.float32))
vg = json.load(open(f'{B}/mesh_metadata/basemesh_vertex_groups.json')); idx = lambda n: np.concatenate([np.arange(a, b + 1) for a, b in vg[n]])
rig = json.load(open(f'{B}/rigs/standard/rig.cmu_mb.json')); rig = rig.get('bones', rig); order = []
while len(order) < len(rig): [order.append(k) for k in sorted(rig) if k not in order and (not rig[k]['parent'] or rig[k]['parent'] in order)]
def jv(d): v = idx(d['cube_name']) if d['strategy'] == 'CUBE' else np.array(d['vertex_indices']); return np.resize(v, 8)
out['bones'] = np.array(order); out['parent'] = np.array([order.index(rig[k]['parent']) if rig[k]['parent'] else -1 for k in order]); out['head'] = np.array([jv(rig[k]['head']) for k in order]); out['tail'] = np.array([jv(rig[k]['tail']) for k in order])
w = json.load(open(f'{B}/rigs/standard/weights.cmu_mb.json'))['weights']; W = np.zeros((len(V), len(order)), np.float32)
for k, l in w.items():
    a = np.array(l); W[a[:, 0].astype(int), order.index(k)] = a[:, 1]
W /= np.maximum(W.sum(1, keepdims=True), 1e-6); bi = np.argsort(-W, 1)[:, :4]; bw = np.take_along_axis(W, bi, 1); out['bi'] = bi.astype(np.uint8); out['bw'] = (bw / np.maximum(bw.sum(1, keepdims=True), 1e-6)).astype(np.float32)
np.savez_compressed('data/human.npz', **out); print({k: v.shape for k, v in out.items()}); print(os.path.getsize('data/human.npz') / 1e6, 'MB')
