"""Nobody walks, rides or drives through anybody else near the camera. build.py runs fix() at the end: whoever is in the way stays at home for this film.
python tidy.py [metres]   lists what is left in the finished scene."""
import sys, math
import numpy as np, bpy
import camera

NAMES = ['taxi', 'sedan', 'hatch', 'suv', 'taxi2', 'van', 'bus12', 'bus18', 'moto0', 'moto1', 'moto2', 'moto3']; LEN = [4.66, 4.55, 4.02, 4.45, 4.62, 5.3, 12.3, 18.3, 2, 2, 2, 2]; WID = [1.85] * 5 + [2.0, 2.55, 2.55] + [.75] * 4
MOVING = {'Traffic Table': 'car', 'Ring Table': 'ring', 'Bike Table': 'bike', 'Walker Table': 'walker', 'Plaza Table': 'plaza walker', 'Chase Walker Table': 'chase walker'}; STILL = ['Standing People', 'Plaza People', 'Street Furniture', 'Plaza Furniture', 'Hero Trees', 'Light Trees', 'Street Lamps', 'Parked', 'Diagonal Standing', 'Market Stalls']; PEOPLE = ('Standing People', 'Plaza People', 'Diagonal Standing')


def get(m, k):
    a = m.attributes[k]; v = 3 if a.data_type == 'FLOAT_VECTOR' else 1; b = np.empty(len(a.data) * v, np.int32 if a.data_type == 'INT' else np.float32); a.data.foreach_get('vector' if v == 3 else 'value', b); return b.reshape(-1, 3) if v == 3 else b


def table(m, s): return np.c_[get(m, 'position')[:, :2], get(m, 'yaw'), get(m, 'vis')].reshape(-1, s, 4)


def at(T, dt, t): f = min(max((t - 1 / 24) / dt, 0), T.shape[1] - 1.001); k = int(f); f -= k; return T[:, k] * (1 - f) + T[:, k + 1] * f


def conflicts(ME, T, R=60., near=25.):
    """-> {(a, b): (gap, time, distance to the camera)}   a, b = (what, number)"""
    cam = camera.T_(); hit = {}; ix = {'car': get(ME['Hero Traffic'], 'idx'), 'ring': get(ME['Ring Traffic'], 'idx')}; ST = [(get(ME[n], 'position')[:, :2], n) for n in STILL if n in ME]
    def note(a, b, g, t, d): k = (a, b); hit[k] = min(hit.get(k, (9., 0., 0.)), (float(g), float(t), float(d)))
    for t in np.arange(12.5, 78, .125):
        if camera.T_GATE + .6 < t < 45.2 or 48.2 < t < 59.4: continue
        c = cam['pos'][int(t * 24)][:2]; veh, pts = [], []
        for w, (A, dt) in T.items():
            q = at(A, dt, t); d = np.hypot(*(q[:, :2] - c).T)
            for i in np.where((q[:, 3] > .5) & (d < R + 5))[0]:
                if 'walker' in w: pts.append((*q[i, :2], (w, int(i))))
                else: k = ix[w][i] if w in ix else 0; veh.append((*q[i, :3], *((1.7, .5) if w == 'bike' else (LEN[k], WID[k])), (w, int(i))))
        if 64 < t < 78: import details; veh += [q for q in details.tram_at(t) if math.hypot(q[0] - c[0], q[1] - c[1]) < R + 40]
        for P, n in ST: pts += [(*P[i], (n, int(i))) for i in np.where(np.hypot(*(P - c).T) < R + 5)[0]]
        P = np.array([p[:2] for p in pts]).reshape(-1, 2)
        for x, y, a, L, W, nm in veh:
            d = P - (x, y); g = np.maximum(np.abs(d @ (math.cos(a), math.sin(a))) - L / 2, np.abs(d @ (-math.sin(a), math.cos(a))) - W / 2)
            for k in np.where(g < .15)[0]: note(nm, pts[k][2], g[k], t, np.hypot(*(P[k] - c)))
        for i, A in enumerate(veh):
            for B in veh[:i]:
                d = math.hypot(A[0] - B[0], A[1] - B[1])
                if d > (A[3] + B[3]) / 2: continue
                e = np.array([[u * B[3] / 2, w * B[4] / 2] for u in (-1, 0, 1) for w in (-1, 1)]) @ np.array([[math.cos(B[2]), math.sin(B[2])], [-math.sin(B[2]), math.cos(B[2])]]) + (B[0] - A[0], B[1] - A[1]); g = np.maximum(np.abs(e @ (math.cos(A[2]), math.sin(A[2]))) - A[3] / 2, np.abs(e @ (-math.sin(A[2]), math.cos(A[2]))) - A[4] / 2).min()
                if g < -.12: note(A[5], B[5], g, t, math.hypot(A[0] - c[0], A[1] - c[1]))
        h = [k for k, p in enumerate(pts) if ('walker' in p[2][0] or p[2][0] in PEOPLE) and math.hypot(p[0] - c[0], p[1] - c[1]) < near]
        if h: Q = P[h]; D = np.hypot(*(Q[:, None] - Q[None]).transpose(2, 0, 1)); [note(pts[h[i]][2], pts[h[j]][2], D[i, j] - .36, t, np.hypot(*(Q[i] - c))) for i, j in zip(*np.where(np.triu(D < .36, 1))) if 'walker' in pts[h[i]][2][0] or 'walker' in pts[h[j]][2][0]]
    return hit


def loser(a, b, kind):
    """who has to go: walkers before bikes before cars from the side streets"""
    rank = lambda w: 9 if w[0] == 'walker' else 8 if w[0] in ('plaza walker', 'chase walker') else 7 if w[0] == 'bike' else 2.5 if w[0] == 'ring' else kind[w[1]] if w[0] == 'car' else -1
    r = sorted((a, b), key=lambda w: (rank(w), w[1])); return r[1] if rank(r[1]) >= 0 else None


def fix(rounds=5):
    ME = {m.name: m for m in bpy.data.meshes}; steps = {n: bpy.data.objects[n]['steps'] for n in MOVING}; T = {w: [table(ME[n], steps[n]), .25 if steps[n] > 2 else 121.0] for n, w in MOVING.items()}; kind = get(ME['Hero Traffic'], 'kind'); gone = set()
    for r in range(rounds):
        out = {loser(a, b, kind) for a, b in conflicts(ME, T)} - {None} - gone
        if not out: break
        gone |= out
        for w, i in out: T[w][0][i, :, 3] = 0
    for n, w in MOVING.items(): ME[n].attributes['vis'].data.foreach_set('value', T[w][0][:, :, 3].astype(np.float32).ravel()); ME[n].update()
    print('tidy: sent home', {w: sum(g[0] == w for g in gone) for w in MOVING.values()})


if __name__ == '__main__':
    from kit import CACHE
    with bpy.data.libraries.load(f'{CACHE}/master.blend') as (src, dst): dst.meshes = [n for n in src.meshes if n in list(MOVING) + STILL + ['Hero Traffic', 'Ring Traffic']]
    ME = {m.name: m for m in dst.meshes}; s = len(np.arange(0, 121.0, .25)); T = {w: (table(ME[n], s if w in ('car', 'ring', 'bike') else 2), .25 if w in ('car', 'ring', 'bike') else 121.0) for n, w in MOVING.items()}; h = conflicts(ME, T, float(sys.argv[1]) if len(sys.argv) > 1 else 60.)
    for (a, b), v in sorted(h.items(), key=lambda e: e[1][1]): print(f't={v[1]:6.2f} frame {int(v[1] * 24):5d}  overlap {-v[0]:5.2f} m  {v[2]:4.0f} m from the camera   {a[0]} {a[1]}  x  {b[0]} {b[1]}')
    print('conflicts', len(h))
