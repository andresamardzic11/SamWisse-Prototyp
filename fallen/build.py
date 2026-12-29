"""Baut die Szene "Fallen": Moebiusband aus Beton, Figur mit Koffer, Zerfall im Takt.  python build.py -> cache/fallen.blend"""
import bpy, bmesh, math, os, sys
import numpy as np
from mathutils import Matrix, Vector, Quaternion
from scipy.spatial import Voronoi
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D)
import plan as P
rng = np.random.default_rng(11); TAU = math.tau; F1, F2 = -1, P.FRAMES + 4
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.render.fps = P.FPS; sc.frame_start, sc.frame_end = 1, P.FRAMES; coll = sc.collection
frame_of = P.bild; ZB = P.FPS / 24


# ---------- Knoten ----------
class X:
    def __init__(s, t, o): s.t, s.o = t, o
    def m(s, op, *a, clamp=False):
        n = s.t.nodes.new('ShaderNodeMath'); n.operation = op; n.use_clamp = clamp
        for i, v in enumerate((s,) + a): put(s.t, v, n.inputs[i])
        return X(s.t, n.outputs[0])
    def __add__(s, b): return s.m('ADD', b)
    __radd__ = __add__
    def __mul__(s, b): return s.m('MULTIPLY', b)
    __rmul__ = __mul__
    def __sub__(s, b): return s.m('SUBTRACT', b)
    def __rsub__(s, b): return s * -1 + b
    def __truediv__(s, b): return s.m('DIVIDE', b)
    def __lt__(s, b): return s.m('LESS_THAN', b)
    def __gt__(s, b): return s.m('GREATER_THAN', b)
    def sat(s): return s.m('ADD', 0., clamp=True)
def put(t, v, i):
    if isinstance(v, X): t.links.new(v.o, i)
    else: i.default_value = v
def node(t, typ, props=None, **inp):
    n = t.nodes.new(typ)
    for k, v in (props or {}).items(): setattr(n, k, v)
    for k, v in inp.items(): put(t, v, n.inputs[k.replace('_', ' ')])
    return n
def mix(t, f, a, b): n = t.nodes.new('ShaderNodeMix'); n.data_type = 'RGBA'; put(t, f, n.inputs[0]); put(t, a, n.inputs[6]); put(t, b, n.inputs[7]); return X(t, n.outputs[2])
def xyz(t, v): n = node(t, 'ShaderNodeSeparateXYZ', Vector=v); return [X(t, o) for o in n.outputs]
def grey(v): return (v, v, v, 1)
def attr(t, name, out='Vector', kind='GEOMETRY'): return X(t, node(t, 'ShaderNodeAttribute', dict(attribute_name=name, attribute_type=kind)).outputs[out])
def noise(t, vec, scale, detail=4., out='Fac', **k): n = node(t, 'ShaderNodeTexNoise', Scale=scale, Detail=detail, **k); t.links.new(vec.o, n.inputs['Vector']); return X(t, n.outputs[out])


WOLKE, MITTEL = .80, .215   # mittlere Helligkeit der Wolken und des Betons fuer indirektes Licht
def sky(t, z, vec=None):
    """Helligkeit der Leere je Blickrichtung: unten dunkel, oben bedeckter Himmel"""
    v = .075 + .20 * ((z + .55) * 1.1).sat() + .52 * ((z + .02) * 1.5).sat()
    if vec is not None:
        a = noise(t, vec, 1.7, 7., Distortion=.35); b = noise(t, vec, 4.6, 6.); v = v * (.26 + 1.22 * ((a * .68 + b * .32 - .35) * 3.0).sat())
    return v
w = bpy.data.worlds.new('Leere'); sc.world = w; w.use_nodes = True; t = w.node_tree; t.nodes.clear(); tc = X(t, t.nodes.new('ShaderNodeTexCoord').outputs['Generated']); sx, sy, sz = xyz(t, tc); sq = node(t, 'ShaderNodeCombineXYZ', X=sx, Y=sy, Z=sz * 2.1); col = node(t, 'ShaderNodeCombineColor'); val = sky(t, sz, X(t, sq.outputs[0]))
for i in range(3): put(t, val, col.inputs[i])
bg = node(t, 'ShaderNodeBackground', Strength=1.); t.links.new(col.outputs[0], bg.inputs['Color'])
# Wolken nur dort, wo die Kamera sie sieht. Als Lichtquelle reicht der glatte Verlauf, das halbiert die Rechenzeit
c2 = node(t, 'ShaderNodeCombineColor'); glatt_ = sky(t, sz) * WOLKE; bg2 = node(t, 'ShaderNodeBackground', Strength=.52); wm = t.nodes.new('ShaderNodeMixShader')
for i in range(3): put(t, glatt_, c2.inputs[i])
t.links.new(c2.outputs[0], bg2.inputs['Color']); put(t, X(t, t.nodes.new('ShaderNodeLightPath').outputs['Is Camera Ray']), wm.inputs[0]); t.links.new(bg2.outputs[0], wm.inputs[1]); t.links.new(bg.outputs[0], wm.inputs[2]); t.links.new(wm.outputs[0], t.nodes.new('ShaderNodeOutputWorld').inputs[0])


FOG = 105.
def material(name): m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); m.cycles.emission_sampling = 'NONE'; return m, t
def finish(t, shader, alpha=None):
    """Luftperspektive nur fuer Kamerastrahlen: weit weg wird alles zur Leere dahinter"""
    d = X(t, t.nodes.new('ShaderNodeCameraData').outputs['View Distance']); g = X(t, t.nodes.new('ShaderNodeNewGeometry').outputs['Incoming']); iz = xyz(t, g)[2] * -1; f = 1 - ((d / FOG).m('POWER', 1.7) * -1).m('EXPONENT'); cam = X(t, t.nodes.new('ShaderNodeLightPath').outputs['Is Camera Ray']); v = sky(t, iz); e = node(t, 'ShaderNodeEmission', Strength=1.); cc = node(t, 'ShaderNodeCombineColor')
    for i in range(3): put(t, v, cc.inputs[i])
    t.links.new(cc.outputs[0], e.inputs['Color']); mx = t.nodes.new('ShaderNodeMixShader'); put(t, f * cam, mx.inputs[0]); t.links.new(shader, mx.inputs[1]); t.links.new(e.outputs[0], mx.inputs[2]); out = mx.outputs[0]
    if alpha is not None: tr = t.nodes.new('ShaderNodeBsdfTransparent'); m2 = t.nodes.new('ShaderNodeMixShader'); put(t, alpha, m2.inputs[0]); t.links.new(tr.outputs[0], m2.inputs[1]); t.links.new(out, m2.inputs[2]); out = m2.outputs[0]
    t.links.new(out, t.nodes.new('ShaderNodeOutputMaterial').inputs[0])
def m_beton(name='Beton', base=.30):
    """Sichtbeton: Schaltafeln, Ankerloecher, Bretterabdruck, Wasserlaeufer. "ort" = Lage im heilen Band, "kante" = 1 auf Bruchflaechen"""
    m, t = material(name); o = attr(t, 'ort'); k = attr(t, 'kante', 'Fac'); s, wq, h = xyz(t, o); big = noise(t, o, .32, 5.); mid = noise(t, o, 2.3, 6.); fine = noise(t, o, 21., 5.)
    st = node(t, 'ShaderNodeCombineXYZ', X=s * 1.1, Y=wq * 1.1, Z=h * .16); lauf = noise(t, X(t, st.outputs[0]), 1.5, 4.)
    tu, tv, _ = xyz(t, attr(t, 'tafel')); u = (tu / 2.4).m('FRACT'); v = (tv / 1.2).m('FRACT'); edge = lambda q, br: ((q - .5).m('ABSOLUTE') - (.5 - br)).m('MULTIPLY', 1 / br).sat()
    fuge = edge(u, .005).m('MAXIMUM', edge(v, .010)); hof = edge(u, .05).m('MAXIMUM', edge(v, .10)); lu = ((tu / 1.2).m('FRACT') - .5) * 1.2; lv = (v - .5) * 1.2; ld = (lu * lu + lv * lv).m('SQRT'); loch = (1 - (ld - .022) * 90.).sat(); lochhof = (1 - ld * 7.).sat(); brett = (v * 8.).m('FRACT'); brettk = edge(brett, .05); bz = node(t, 'ShaderNodeTexWhiteNoise', dict(noise_dimensions='2D')); bc = node(t, 'ShaderNodeCombineXYZ', X=(tv * 8 / 1.2).m('FLOOR'), Y=(tu / 2.4).m('FLOOR')); t.links.new(bc.outputs[0], bz.inputs['Vector']); brettz = X(t, bz.outputs['Value'])
    zuf = node(t, 'ShaderNodeTexWhiteNoise', dict(noise_dimensions='2D')); cb = node(t, 'ShaderNodeCombineXYZ', X=(tu / 2.4).m('FLOOR'), Y=(tv / 1.2).m('FLOOR')); t.links.new(cb.outputs[0], zuf.inputs['Vector']); tafel = X(t, zuf.outputs['Value'])
    fleck = ((noise(t, o, .85, 8., Distortion=.6) - .47) * 5.).sat(); pv = node(t, 'ShaderNodeTexVoronoi', Scale=9.); t.links.new(o.o, pv.inputs['Vector']); pore = ((.13 - X(t, pv.outputs['Distance'])) * 14.).sat() * (mid > .46); riss = node(t, 'ShaderNodeTexVoronoi', dict(feature='DISTANCE_TO_EDGE'), Scale=.75); rw = node(t, 'ShaderNodeVectorMath', dict(operation='MULTIPLY_ADD')); t.links.new(noise(t, o, 2.6, 4., 'Color').o, rw.inputs[0]); rw.inputs[1].default_value = (.55,) * 3; t.links.new(o.o, rw.inputs[2]); t.links.new(rw.outputs[0], riss.inputs['Vector']); haar = (1 - X(t, riss.outputs['Distance']) * 130.).sat() * (big > .5)
    glatt = base * (.34 + .62 * big + .80 * mid + .26 * tafel + .16 * brettz) * (.50 + .85 * lauf) * (1 - .42 * fleck) * (1 - .62 * fuge) * (1 - .16 * hof) * (1 - .92 * loch) * (1 - .25 * lochhof) * (1 - .16 * brettk) * (1 - .6 * pore) * (1 - .65 * haar)
    vo = node(t, 'ShaderNodeTexVoronoi', Scale=17.); t.links.new(o.o, vo.inputs['Vector']); korn = X(t, vo.outputs['Distance']); rau = base * (.50 + 1.05 * mid) * (.60 + .90 * korn)
    c = glatt * (1 - k) + rau * k; cc = node(t, 'ShaderNodeCombineColor')
    for i, q in enumerate((1.0, .995, .985)): put(t, c * q, cc.inputs[i])
    m2, f2 = noise(t, o, 2.3, 2.), noise(t, o, 21., 2.); hoch = (f2 * .17 + m2 * .18 - fuge * .35 - loch * .9 - brettk * .08) * (1 - k) + (korn * .6 + m2 * 1.2 + f2 * .37) * k; bp = node(t, 'ShaderNodeBump', Strength=.7, Distance=.035, Height=hoch); b = node(t, 'ShaderNodeBsdfPrincipled', Roughness=.58 + .3 * mid - .18 * fleck, Specular_IOR_Level=.35); t.links.new(cc.outputs[0], b.inputs['Base Color']); t.links.new(bp.outputs[0], b.inputs['Normal'])
    ein = node(t, 'ShaderNodeBsdfDiffuse', Color=grey(MITTEL)); mb = t.nodes.new('ShaderNodeMixShader'); put(t, X(t, t.nodes.new('ShaderNodeLightPath').outputs['Is Camera Ray']), mb.inputs[0]); t.links.new(ein.outputs[0], mb.inputs[1]); t.links.new(b.outputs[0], mb.inputs[2]); finish(t, mb.outputs[0]); return m   # Maserung nur fuer Kamerastrahlen
def m_plain(name, col, rough=.5, metal=0., glow=0., spec=.5, bump=0.):
    m, t = material(name); b = node(t, 'ShaderNodeBsdfPrincipled', Base_Color=(*col, 1), Roughness=rough, Metallic=metal, Specular_IOR_Level=spec, Emission_Color=(*col, 1), Emission_Strength=glow)
    if bump: o = X(t, t.nodes.new('ShaderNodeTexCoord').outputs['Object']); q = node(t, 'ShaderNodeBump', Strength=.5, Distance=.02, Height=noise(t, o, bump, 5.)); t.links.new(q.outputs[0], b.inputs['Normal'])
    finish(t, b.outputs[0]); return m
BETON, FARBE, STAHL = m_beton(), m_plain('Markierung', (.74, .74, .72), .7), m_plain('Bewehrung', (.10, .085, .075), .7, .6)
STOFF, HOSE, SCHUH, DUNKEL, GELB, GUMMI = m_plain('Stoff', (.018, .018, .020), .82, bump=9.), m_plain('Hose', (.030, .030, .033), .85, bump=8.), m_plain('Schuh', (.55, .55, .54), .5), m_plain('Dunkel', (0, 0, 0), 1., spec=0.), m_plain('Gelb', (1., .74, .0), .38, glow=.10), m_plain('Gummi', (.02, .02, .02), .5)
HOLZ, LEUCHTE = m_plain('Holz', (.030, .028, .026), .9, bump=14.), m_plain('Leuchte', (1., 1., .97), .3, glow=2.2)
PASPEL = m_plain('Paspel', (.70, .70, .69), .55)


# ---------- Stuecke ----------
def vn(p, s=1.):
    """billiges, stetiges Rauschen (Vektor) fuer Bruchkanten"""
    x, y, z = p * s if isinstance(p, np.ndarray) else (p[0] * s, p[1] * s, p[2] * s); return np.array([math.sin(3.1 * x + 1.7 * math.sin(2.3 * y) + .9 * z) + .5 * math.sin(7.3 * y + 2.1 * x), math.sin(2.7 * y + 1.9 * math.sin(2.9 * x) + 1.3 * z) + .5 * math.sin(6.1 * x - 3.3 * y), math.sin(3.7 * z + 2.2 * x) + .5 * math.sin(5.3 * y + 4.1 * z)]) * .6
class Piece:
    """Ein Bruchstueck in Bandkoordinaten (Laufmeter, quer, Hoehe)"""
    def __init__(s, t0, kind='platte'): s.v, s.f, s.k, s.mt, s.t0, s.kind = [], [], [], [], t0, kind
    def face(s, idx, kante=0., mt=0): s.f.append(idx); s.k.append(kante); s.mt.append(mt)
    def prism(s, poly, h0, h1, jag=.05, free=None, mt=0, cham=.022):
        """poly: Punkte (s, w) gegen den Uhrzeigersinn; oben und unten Fase, dazwischen rauer Bruch. free: True = Bruchkante, False = Aussenkante"""
        poly = np.array(poly); c = poly.mean(0); n = len(poly); i0 = len(s.v); free = free or [True] * n; lay = [(h0, cham), (h0 + cham, 0), (h0 + (h1 - h0) * .35, None), (h0 + (h1 - h0) * .7, None), (h1 - cham, 0), (h1, cham)]
        for h, ins in lay:
            for j, q in enumerate(poly):
                d = c - q; d /= np.linalg.norm(d) + 1e-9; a = ins if ins is not None else 0.; q2 = q + d * a
                if ins is None and free[j] and free[j - 1]: q2 = q + d * (jag * (1 + vn((q[0], q[1], h), 2.2)[0])) + vn((q[0], q[1], h), 1.9)[:2] * jag * .5
                s.v.append((q2[0], q2[1], h))
        for l in range(5):
            for j in range(n): a, b = i0 + l * n + j, i0 + l * n + (j + 1) % n; s.face((a, b, b + n, a + n), 1. if free[j] and 0 < l < 4 else 0., mt)
        s.face(tuple(i0 + 5 * n + j for j in range(n)), 0., mt); s.face(tuple(i0 + j for j in reversed(range(n))), 0., mt)
    def box(s, s0, s1, w0, w1, h0, h1, jag=0., mt=0, cham=.02, seg=1): S = np.linspace(s0, s1, seg + 1); p = [(q, w0) for q in S] + [(q, w1) for q in S[::-1]]; s.prism(p, h0, h1, jag, [jag > 0] * len(p), mt, cham)
    def rod(s, a, b, r=.011, mt=2, r2=None):
        a, b = np.array(a, float), np.array(b, float); d = b - a; d /= np.linalg.norm(d); x = np.cross(d, (.31, .52, .79)); x /= np.linalg.norm(x); y = np.cross(d, x); i = len(s.v)
        for p, rr in ((a, r), (b, r if r2 is None else r2)): s.v += [tuple(p + (x * math.cos(q * TAU / 5) + y * math.sin(q * TAU / 5)) * rr) for q in range(5)]
        for q in range(5): s.face((i + q, i + (q + 1) % 5, i + 5 + (q + 1) % 5, i + 5 + q), 0., mt)
PIECES = []


# Platten: Voronoi-Zellen auf dem abgewickelten Band, am Stoss mit Moebius-Drehung aneinandergesetzt
def cells():
    pts = []; tries = 0
    while tries < 26000:
        q = np.array([rng.uniform(0, P.L), rng.uniform(-P.HW + .25, P.HW - .25)]); tries += 1; dmin = .95 + .75 * (.5 + .5 * math.sin(q[0] * .9 + 2 * math.sin(q[1])))
        if all((abs(q[0] - p[0]) > dmin or np.hypot(*(q - p)) > dmin) for p in pts): pts.append(q)
    pts = np.array(pts); n = len(pts); ext = [pts]
    for a in (-1, 1): e = pts.copy(); e[:, 0] += a * P.L; e[:, 1] *= -1; ext.append(e)
    ext = np.concatenate(ext); allp = np.concatenate([ext, ext * (1, -1) + (0, 2 * P.HW), ext * (1, -1) - (0, 2 * P.HW)]); vo = Voronoi(allp); out = []
    for i in range(n):
        poly = vo.vertices[vo.regions[vo.point_region[i]]]; c = poly.mean(0); poly = poly[np.argsort(np.arctan2(*(poly - c).T[::-1]))]; q, fr = [], []
        for a, b in zip(poly, np.roll(poly, -1, 0)):
            rim = abs(abs(a[1]) - P.HW) < 1e-4 and abs(abs(b[1]) - P.HW) < 1e-4; k = max(1, round(np.hypot(*(b - a)) / .30))
            for j in range(k): q.append(a + (b - a) * j / k); fr.append(not rim)
        w2 = []
        for p in q:
            y = p[0] % P.L; flip = -1 if (p[0] < 0) != (p[0] >= P.L) and (p[0] < 0 or p[0] >= P.L) else 1; o = vn((y * 1.7, p[1] * flip * 1.7, 0.), 1.)[:2] * .085; edge_ = min(1., (P.HW - abs(p[1])) / .3); w2.append(p + np.array([o[0], o[1] * flip]) * edge_)
        out.append((pts[i], w2, fr))
    return out
for ct, poly, fr in cells():
    t0 = P.breaks(ct[0], rng.random()); p = Piece(t0); p.prism(poly, -P.TH, 0., .06, fr); p.c = ct
    pl = np.array(poly) - ct
    for _ in range(rng.integers(1, 5)):                       # Bewehrung ragt aus der Bruchflaeche
        a = rng.choice([0, math.pi / 2, math.pi, -math.pi / 2]) + rng.normal() * .10; di = np.array([math.cos(a), math.sin(a)]); r0 = max(q @ di for q in pl if abs(q @ (-di[1], di[0])) < .45) if any(abs(q @ (-di[1], di[0])) < .45 for q in pl) else .6; h = rng.choice([-.16, -.70]) + rng.uniform(-.05, .05); q0 = np.array(ct) + np.array([-di[1], di[0]]) * rng.uniform(-.3, .3); e = q0 + di * (r0 + rng.uniform(.10, .42))
        if abs(e[1]) < P.HW - .06: m1 = q0 + di * r0 * .8; p.rod((*q0, h), (*m1, h), .013); p.rod((*m1, h), (*e, h + rng.normal() * .05), .013)
    PIECES.append(p)
print('Platten', len(PIECES))
# Mittelstreifen wie auf einem Parkdeck, abgenutzt
s = 1.2
while s < P.L - 1:
    if not P.GAP[0] - 1.6 < s < P.GAP[1]: q = Piece(P.breaks(s + .6, .5), 'strich'); q.box(s, s + 1.5, -.055, .055, .002, .010, mt=1, cham=.002, seg=3); PIECES.append(q)
    s += 3.1
def frei(s, r=0.): return not (P.GAP[0] - r < s < P.GAP[1] + r) and 5. < s < P.L - P.ISLE - r
def tor(s, art):
    """Durchlass, den die Figur genau auf einer Snare passiert"""
    ob = lambda *a, **k: (lambda q: (q.box(*a, **k), PIECES.append(q)))(Piece(P.breaks(s, rng.random()) + rng.choice([0, .25, .5]), 'tor')); hi = P.HW - .02
    if art == 0:
        for x in (-1, 1):
            for z0, z1 in ((0, 1.5), (1.52, 3.1), (3.12, 4.5)): ob(s - .42, s + .42, min(x * (hi - .62), x * hi), max(x * (hi - .62), x * hi), z0, z1)
        for a, b in ((-hi - .5, -1.3), (-1.28, .9), (.92, hi + .5)): ob(s - .5, s + .5, a, b, 4.52, 5.35)
    elif art == 1:                                              # Lamellen, vier duenne Rahmen dicht hintereinander
        for d in (-1.35, -.45, .45, 1.35):
            for x in (-1, 1): ob(s + d - .11, s + d + .11, min(x * (hi - .34), x * hi), max(x * (hi - .34), x * hi), 0, 3.7)
            ob(s + d - .13, s + d + .13, -hi - .2, .3, 3.72, 4.15); ob(s + d - .13, s + d + .13, .32, hi + .2, 3.72, 4.15)
    elif art == 2:                                              # Bogen aus Keilsteinen
        n = 11
        for i in range(n):
            q = Piece(P.breaks(s, rng.random()) + rng.choice([0, .25, .5]), 'tor'); a0, a1 = math.pi * i / n + .004, math.pi * (i + 1) / n - .004; r0, r1 = 2.85, 3.62; i0 = len(q.v)
            for ss in (s - .55, s + .55):
                for a, r in ((a0, r0), (a1, r0), (a1, r1), (a0, r1)): q.v.append((ss, r * math.cos(a), .9 + r * math.sin(a)))
            for fc in ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)): q.face(tuple(i0 + j for j in fc))
            PIECES.append(q)
        for x in (-1, 1): ob(s - .55, s + .55, min(x * 2.85, x * 3.62), max(x * 2.85, x * 3.62), 0, .89)
    else:                                                       # schwerer Riegel auf einer Seite, auskragend
        for z0, z1 in ((0, 1.9), (1.92, 3.9)): ob(s - 1.1, s + 1.1, hi - .8, hi, z0, z1)
        ob(s - 1.25, s + 1.25, -1.4, hi + .3, 3.92, 4.75); ob(s - 1.25, s + 1.25, -hi - .9, -1.42, 3.92, 4.75)
for i, b in enumerate(q for q in P.TORE if 5 < q < 23.6):
    s = P.run(b)
    if frei(s, 1.4): tor(s, (0, 2, 1, 3)[i % 4])
# Bruestungen, Pfeiler, Bloecke
for x in (-1, 1):
    s = 5.6 + (x > 0) * .8
    while s < P.L - P.ISLE - 1.5:
        ln = rng.uniform(1.5, 2.3)
        if frei(s, .6) and frei(s + ln, .6) and rng.random() < .62: q = Piece(P.breaks(s + ln / 2, rng.random()) - rng.choice([0, .25]), 'mauer'); a, b = sorted((x * (P.HW - .24), x * (P.HW - .01))); q.box(s, s + ln - .03, a, b, 0, rng.choice([.95, .95, 1.25]), seg=2); PIECES.append(q)
        s += ln
for _ in range(46):
    s = rng.uniform(8, P.L - P.ISLE - 1); x = rng.choice([-1, 1]); a = rng.uniform(.18, .42); wq = x * rng.uniform(2.75, 3.05); hh = rng.choice([.5, .8, 1.4, 2.2, 3.4], p=[.25, .25, .2, .2, .1])
    if frei(s, 1): q = Piece(P.breaks(s, rng.random()), 'block'); q.box(s - a, s + a, wq - a, wq + a * .8, 0, hh); PIECES.append(q)
# Kahle Baeume und Laternen: das Erkennbare an dieser Welt
def baum(s, wq, hoehe):
    q = Piece(P.breaks(s, rng.random()) + .25, 'baum')
    def ast(p, d, ln, r, tiefe):
        n = 3 if tiefe < 2 else 2
        for i in range(n):
            d2 = d + rng.normal(size=3) * .16 + np.array([0, 0, .05]); d2 /= np.linalg.norm(d2); e = p + d2 * ln / n; q.rod(p, e, r * (1 - i * .22 / n), 3, r * (1 - (i + 1) * .22 / n)); p, d = e, d2
            if tiefe < 5 and (tiefe > 0 or i > 0):
                for _ in range(rng.integers(1, 3)): c = rng.normal(size=3); c -= d * (c @ d); c /= np.linalg.norm(c); z_ = d * rng.uniform(.5, .9) + c * rng.uniform(.6, 1.); ast(p, z_ / np.linalg.norm(z_), ln * rng.uniform(.50, .72), r * .52, tiefe + 1)
    ast(np.array([s, wq, -.05]), np.array([0, -.08 * np.sign(wq), 1.]), hoehe * .5, hoehe * .021, 0)
    for _ in range(9): a = rng.uniform(0, TAU); q.rod((s, wq, -.05), (s + math.cos(a) * rng.uniform(.3, .7), wq + math.sin(a) * rng.uniform(.2, .4), -rng.uniform(.3, .75)), hoehe * .010, 3, .004)
    PIECES.append(q)
def laterne(s, x):
    q = Piece(P.breaks(s, rng.random()) + .25, 'baum'); w0 = x * (P.HW - .32); q.box(s - .13, s + .13, w0 - .13, w0 + .13, 0, .22); q.rod((s, w0, .2), (s, w0, 4.5), .055, 2, .038); pr = (s, w0, 4.5)
    for i in range(1, 6): a = i / 5 * math.pi / 2; p2 = (s, w0 - x * .95 * math.sin(a) * i / 5 ** .5 / 2.3, 4.5 + .42 * math.sin(a)); q.rod(pr, p2, .034, 2); pr = p2
    a, b = sorted((pr[1] + x * .05, pr[1] - x * .62)); q.box(s - .11, s + .11, a, b, pr[2] - .03, pr[2] + .07, mt=2); q.box(s - .08, s + .08, a + .06, b - .06, pr[2] - .05, pr[2] - .032, mt=4, cham=.003); PIECES.append(q)
for s, x, hh in ((7.4, -1, 4.6), (18.5, 1, 5.4), (29.5, -1, 4.2), (42, 1, 5.), (52.0, 1, 4.4), (66.5, 1, 5.2), (79.5, -1, 4.8), (91.5, -1, 4.6)): baum(s, x * 3.02, hh)
for s, x in ((13.2, 1), (24., -1), (35.6, 1), (47., -1), (71.8, -1), (85.2, 1), (96.5, -1)): laterne(s, x)
# Rueckseite: Kassettenrippen
s = 1.
while s < P.L - 10: [(lambda q: (q.box(s - .16, s + .16, a_, b_, -P.TH - .5, -P.TH - .01), PIECES.append(q)))(Piece(P.breaks(s, rng.random()) if s < P.L - P.ISLE else P.DROP, 'rippe')) for a_, b_ in ((-P.HW + .1, -1.2), (-1.18, 1.3), (1.32, P.HW - .1))]; s += 2.05
# Was dem Kameraweg zu nahe steht, wird gar nicht erst gebaut
KAMWEG = []
for b_ in np.arange(6.3, 24.5, 1 / 24): v_ = P.CAM(b_); KAMWEG.append((b_, P.run(b_) + v_[0], v_[1], v_[2] + P.hop(b_) * .55))
KAMWEG = np.array(KAMWEG)
def im_weg(p):
    if p.kind not in ('block', 'mauer', 'baum'): return False
    q = np.array(p.v, float); w = KAMWEG[(KAMWEG[:, 0] < p.t0 + .4) & (abs(KAMWEG[:, 1] - q[:, 0].mean()) < 6), 1:]
    if not len(w): return False
    if p.kind == 'baum': return min(np.linalg.norm(q - c, axis=1).min() for c in w) < .45
    return np.linalg.norm(np.maximum(0, np.maximum(q.min(0) - w, w - q.max(0))), axis=1).min() < .62
WEG = [p for p in PIECES if im_weg(p)]; print('Im Weg der Kamera', [(p.kind, round(float(np.mean([q[0] for q in p.v])), 1)) for p in WEG]); PIECES = [p for p in PIECES if p not in WEG]
print('Stuecke', len(PIECES))


# ---------- Geometrie in die Welt ----------
def world_verts(p): return np.array([P.band(*v) for v in p.v])
def mesh_from(name, V, faces, kante, mts, ort):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in V], [], faces); me.polygons.foreach_set('material_index', np.array(mts, np.int32)); a = me.attributes.new('ort', 'FLOAT_VECTOR', 'POINT'); a.data.foreach_set('vector', np.array(ort, np.float32).ravel()); a = me.attributes.new('kante', 'FLOAT', 'FACE'); a.data.foreach_set('value', np.array(kante, np.float32))
    for m in (BETON, FARBE, STAHL, HOLZ, LEUCHTE): me.materials.append(m)
    # Schaltafel-Koordinaten je Flaeche: laengs und quer oder laengs und hoch, nie schraeg
    ort = np.asarray(ort, float); T_ = []
    for f in faces:
        q = ort[list(f)]; n = np.cross(q[1] - q[0], q[2] - q[0]) if len(f) < 6 else np.array([0, 0, 1.]); a = int(np.argmax(np.abs(n))); T_ += [(p[0], p[1], 0) if a == 2 else (p[0], p[2], 0) if a == 1 else (p[1], p[2], 0) for p in q]
    a = me.attributes.new('tafel', 'FLOAT_VECTOR', 'CORNER'); a.data.foreach_set('vector', np.array(T_, np.float32).ravel())
    me.update(); return me
def add(name, data, parent=None): o = bpy.data.objects.new(name, data); coll.objects.link(o); o.parent = parent; return o
AV, AF, AK, AM, AO = [], [], [], [], []; off = 0
for i, p in enumerate(PIECES):
    V = world_verts(p); p.V = V; p.mid = (V.min(0) + V.max(0)) / 2; p.sm = float(np.mean([q[0] for q in p.v])); p.size = float(np.linalg.norm(V.max(0) - V.min(0)))
    AV.append(V); AF += [tuple(j + off for j in f) for f in p.f]; AK += p.k; AM += p.mt; AO += p.v; off += len(V)
heil = mesh_from('Band heil', np.concatenate(AV), AF, AK, AM, AO)
for k in (1, 2, 3): o = add(f'Band {k}', heil); o.location.z = -P.H * k


def bake(o, frames, loc, rot, scale=None):
    """Schluesselbilder schnell und linear setzen"""
    if o.animation_data is None: o.animation_data_create()
    act = bpy.data.actions.new(o.name); o.animation_data.action = act; o.rotation_mode = 'QUATERNION'; ch = [('location', 3, loc), ('rotation_quaternion', 4, rot)] + ([('scale', 3, scale)] if scale is not None else [])
    for path, n, arr in ch:
        o.keyframe_insert(path, frame=0)
    bag = act.layers[0].strips[0].channelbags[0]; fr = np.asarray(frames, float)
    for path, n, arr in ch:
        for i in range(n):
            fc = next(c for c in bag.fcurves if c.data_path == path and c.array_index == i); kp = fc.keyframe_points; kp.clear(); kp.add(len(fr)); co = np.empty(2 * len(fr)); co[0::2] = fr; co[1::2] = np.asarray(arr)[:, i]; kp.foreach_set('co', co); kp.foreach_set('interpolation', np.ones(len(fr), np.int32)); fc.update()
def show(o, f_on, f_off):
    """nur zwischen diesen Bildern sichtbar"""
    for f, v in ((F1 - 1, not f_on <= F1), (f_on, False), (f_off, True)):
        if f <= F2 and f >= F1 - 1: o.hide_render = v; o.keyframe_insert('hide_render', frame=f)
def tumble(n, axis, rate): return [Quaternion(axis, rate * t) for t in n]


# Einzelne Bruchstuecke des ersten Bandes. Sie fallen immer nach unten, egal wie die Figur gerade steht.
GR = 9.81; DT = 1 / P.FPS; CH = []; nkey = 0
for i, p in enumerate(PIECES):
    me = mesh_from(f'Stueck {i}', p.V - p.mid, p.f, p.k, p.mt, p.v); o = add(f'Stueck {i}', me); o.location = p.mid; f0 = frame_of(p.t0); fr, rt, n = P.axes(p.sm / P.R, p.sm / P.R / 2); p.n = n
    if p.t0 >= P.DROP: show(o, F1, round(frame_of(P.DROP)) + 1); continue   # bis die fallenden Stuecke uebernehmen
    sg = 1 if p.kind in ('tor', 'block', 'mauer', 'baum') else -1; kick = n * sg * rng.uniform(.4, 1.9) + rt * rng.normal(0, .8) - fr * rng.uniform(-.6, 1.2); kick[2] += rng.uniform(0, .8) if p.kind == 'platte' else rng.uniform(0, 1.6); ax = rng.normal(size=3); ax /= np.linalg.norm(ax); rate = rng.uniform(.5, 2.2) * (1 if p.kind == 'platte' else 1.4) / max(.6, p.size * .5)
    K = np.arange(math.floor(f0), min(F2, f0 + 3.4 * P.FPS) + 1); tt = np.maximum(0, (K - f0) * DT); loc = p.mid + kick * tt[:, None] + np.array([0, 0, -GR / 2]) * (tt ** 2)[:, None]; bake(o, K, loc, np.array([tuple(q) for q in tumble(tt, ax, rate)])); nkey += len(K); show(o, F1, int(K[-1]))
    if p.kind != 'strich': CH.append((p, f0, kick))
print("Schluessel", nkey)


# ---------- Mitfallende Truemmer: gehoeren zur Insel, die auf dem letzten Kick bricht ----------
AF_ = 2 * (P.H - 0.) / ((P.LAND - P.DROP + P.BEATS) * .5) ** 2; fall_f = [f for f in range(F1, F2 + 1)]
SICHT = []
for e_ in np.arange(-4.45, 4.5, .12): b_ = e_ if e_ >= 0 else e_ + P.BEATS; dz = np.array([0, 0, P.H if e_ < 0 else 0.]); SICHT.append((e_, P.camera(b_)[0] + dz, P.body(b_)[0] + P.body(b_)[3] * .9 + dz))
def frei_flug(p0, v, r, ab=-4.45):
    for e_, c_, f_ in SICHT:
        if e_ < ab: continue
        tau = (e_ - (P.DROP - P.BEATS)) * .5; q = p0 + v * tau + np.array([0, 0, P.H - AF_ / 2 * tau ** 2]); d = f_ - c_; t_ = min(1., max(0., (q - c_) @ d / (d @ d)))
        if np.linalg.norm(q - c_ - d * t_) < r + .35 or np.linalg.norm(q - c_) < r + 1.5: return False
    return True
def flug(p0, r, zieh):
    for k_ in range(120):
        v = zieh(1 + (k_ % 60) * .035)
        if frei_flug(p0, v, r, -4.45 if k_ < 60 else -3.8): return v
    return None
def duck(name, b):
    """Ein grosses Stueck der letzten Platte zog sonst genau zwischen Kamera und Figur durch. Es weicht nach unten aus (die Szene steht hier kopf, also +z) und kehrt ausserhalb des Bildes auf seine Bahn zurueck"""
    return np.array([0, 0, 1.7 * P.ramp(b, 27., 27.75) * (1 - P.ramp(b, 28.35, 29.7))]) if name == 'Fall 43' else 0.
def faller(name, me, p0, v, ax, rate):
    """p0: Lage beim Bruch (Band 1). Sichtbar ab DROP bis zum Loop-Ende und, ein Band hoeher, am Anfang bis nach dem Aufprall"""
    o = add(name, me); hit = None
    def at(e): tau = (e - (P.DROP - P.BEATS)) * .5; q = p0 + v * tau; return q + np.array([0, 0, P.H - AF_ / 2 * tau ** 2])
    for e in np.arange(3., 7., .02):
        q = at(e); r = math.hypot(q[0], q[1])
        if abs(r - P.R) < P.HW - .2 and q[2] < .3: hit = e; break
    end = round(frame_of(hit or 6.8)); K1 = np.arange(F1, end + 1); K2 = np.arange(math.floor(frame_of(P.DROP)), F2 + 1); loc, rot, fr = [], [], []
    for K, z0, sh in ((K1, 0., 0.), (K2, -P.H, P.BEATS)):
        for f in K: e = P.beat(f) - sh; loc.append(at(e) + np.array([0, 0, z0]) + duck(name, P.beat(f))); rot.append(tuple(Quaternion(ax, rate * max(0, (e - (P.DROP - P.BEATS)) * .5)))); fr.append(f)
    bake(o, fr, np.array(loc), np.array(rot)); a, b = int(end), int(K2[0])
    for f, h in ((F1 - 1, False), (a, True), (b + 1, False)): o.hide_render = h; o.keyframe_insert('hide_render', frame=f)
    for fc in o.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
        if fc.data_path == 'hide_render':
            for kp in fc.keyframe_points: kp.interpolation = 'CONSTANT'
    return (hit, at(hit)) if hit else None
HITS = []; mitte = P.band(P.S_END); nf = 0
for i, p in enumerate(PIECES):
    if p.t0 < P.DROP or p.kind == 'strich': continue
    d = p.mid - mitte; d[2] = 0; far = np.linalg.norm(d); d = d / (far + 1e-6); v = flug(p.mid, p.size * .5, lambda g_: d * rng.uniform(.6, 1.7) * g_ + np.array([rng.normal() * .4 * g_, rng.normal() * .4 * g_, rng.uniform(-1.1, .7) * g_])); ax = Vector(rng.normal(size=3)).normalized()
    if v is None: continue
    h = faller(f'Fall {i}', bpy.data.objects[f'Stueck {i}'].data, p.mid, v, ax, rng.uniform(.3, 1.1)); nf += 1
    if h: HITS.append(h)
def rock(name, r, seed):
    g = np.random.default_rng(seed); bm = bmesh.new(); pts = g.normal(size=(16, 3)); pts /= np.linalg.norm(pts, axis=1)[:, None]; pts *= g.uniform(.6, 1.05, (16, 1)) * np.array([1., .8, .6]) * r
    for q in pts: bm.verts.new(q)
    bmesh.ops.convex_hull(bm, input=bm.verts); bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS'); me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(BETON); n = len(me.vertices); a = me.attributes.new('ort', 'FLOAT_VECTOR', 'POINT'); a.data.foreach_set('vector', np.array([tuple(v.co + Vector((seed * 3.1, .3, 0))) for v in me.vertices], np.float32).ravel()); a = me.attributes.new('kante', 'FLOAT', 'FACE'); a.data.foreach_set('value', np.ones(len(me.polygons), np.float32)); me.attributes.new('tafel', 'FLOAT_VECTOR', 'CORNER'); return me
for i in range(64):
    r = float(rng.choice([.08, .14, .24, .4], p=[.35, .3, .22, .13])); a = rng.uniform(0, TAU); q = mitte + np.array([math.cos(a) * rng.uniform(.6, 2.6), math.sin(a) * rng.uniform(.6, 2.4), rng.uniform(0, .8)]); d = q - mitte; d[2] = 0; d /= np.linalg.norm(d); v = flug(q, r, lambda g_: d * rng.uniform(.25, 2.6) * g_ + np.array([0, 0, rng.uniform(-1.6, 1.1) * g_]))
    if v is None: continue
    h = faller(f'Brocken {i}', rock(f'Fels {i}', r, 100 + i), q, v, Vector(rng.normal(size=3)).normalized(), rng.uniform(.5, 3.)); nf += 1
    if h: HITS.append(h)
print('Mitfallend', nf, 'Treffer', len(HITS))


# ---------- Splitter und Staub als Punktwolken mit Geometrieknoten ----------
def cloud(name, P0, Vv, W, T0, S):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(q) for q in P0], [], [])
    for nm, ty, key, d in (('v', 'FLOAT_VECTOR', 'vector', Vv), ('w', 'FLOAT_VECTOR', 'vector', W), ('t0', 'FLOAT', 'value', T0), ('sz', 'FLOAT', 'value', S)): a = me.attributes.new(nm, ty, 'POINT'); a.data.foreach_set(key, np.array(d, np.float32).ravel())
    return add(name, me)
class GN:
    def __init__(s, name): s.g = bpy.data.node_groups.new(name, 'GeometryNodeTree'); s.g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry'); s.g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry'); s.i = s.g.nodes.new('NodeGroupInput'); s.o = s.g.nodes.new('NodeGroupOutput')
    def n(s, typ, props=None, links=None):
        q = s.g.nodes.new(typ)
        for k, v in (props or {}).items(): setattr(q, k, v)
        for k, v in (links or {}).items():
            i = q.inputs[k]
            if hasattr(v, 'node'): s.g.links.new(v, i)
            else: i.default_value = v
        return q
    def math(s, op, a, b=0.): return s.n('ShaderNodeMath', dict(operation=op), {0: a, 1: b}).outputs[0]
    def vm(s, op, a, b=None, sc=None):
        l = {0: a}
        if b is not None: l[1] = b
        if sc is not None: l['Scale'] = sc
        return s.n('ShaderNodeVectorMath', dict(operation=op), l).outputs[0]
    def at(s, name, ty='FLOAT'): return s.n('GeometryNodeInputNamedAttribute', dict(data_type=ty), {'Name': name}).outputs['Attribute']
def age(g): fr = g.n('GeometryNodeInputSceneTime').outputs['Frame']; return g.math('MAXIMUM', g.math('DIVIDE', g.math('SUBTRACT', fr, g.at('t0')), float(P.FPS)), 0.)
rocks = bpy.data.collections.new('Splitterformen')
for i in range(5): rocks.objects.link(bpy.data.objects.new(f'Splitter {i}', rock(f'Splitter {i}', 1., 50 + i)))
g = GN('Splitter'); tt = age(g); t2 = g.math('MULTIPLY', tt, tt); offv = g.vm('ADD', g.vm('SCALE', g.at('v', 'FLOAT_VECTOR'), sc=tt), g.vm('SCALE', (0., 0., -GR / 2), sc=t2)); pos = g.n('GeometryNodeSetPosition', None, {'Geometry': g.i.outputs[0], 'Offset': offv}); ci = g.n('GeometryNodeCollectionInfo', None, {'Collection': rocks, 'Separate Children': True, 'Reset Children': True}); alive = g.math('MULTIPLY', g.math('GREATER_THAN', tt, 1e-4), g.math('LESS_THAN', tt, 2.3)); sz = g.math('MULTIPLY', g.at('sz'), alive); rot = g.n('FunctionNodeEulerToRotation', None, {0: g.vm('SCALE', g.at('w', 'FLOAT_VECTOR'), sc=g.math('ADD', tt, .3))}).outputs[0]
ins = g.n('GeometryNodeInstanceOnPoints', None, {'Points': pos.outputs[0], 'Instance': ci.outputs[0], 'Pick Instance': True, 'Rotation': rot}); g.g.links.new(g.n('ShaderNodeCombineXYZ', None, {0: sz, 1: sz, 2: sz}).outputs[0], ins.inputs['Scale']); g.g.links.new(ins.outputs[0], g.o.inputs[0]); SPLIT = g.g
C = [[], [], [], [], []]; Q = [[], [], [], [], []]
def chip(p, v, t0, s): C[0].append(p); C[1].append(v); C[2].append(rng.normal(size=3) * 6); C[3].append(t0); C[4].append(s)
def puff(p, v, t0, s): Q[0].append(p); Q[1].append(v); Q[2].append(rng.uniform(0, 1, 3)); Q[3].append(t0); Q[4].append(s)
for p, f0, kick in CH:
    for _ in range(int(rng.integers(5, 12)) if p.kind != 'platte' else int(rng.integers(7, 15))): q = p.V[rng.integers(len(p.V))]; chip(q, kick * .6 + rng.normal(size=3) * 1.5 + p.n * rng.uniform(0, 2.4), f0 + ZB * rng.uniform(-1.5, 3), float(rng.choice([.018, .03, .055, .09], p=[.4, .3, .2, .1])))
    if rng.random() < .62: puff(p.mid + rng.normal(size=3) * .3, kick * .5 + p.n * rng.uniform(-.3, .9), f0 + ZB * rng.uniform(0, 2), rng.uniform(.8, 1.7))
lf = frame_of(P.LAND); z = np.array([0, 0, 1.])
for i in range(260): a = rng.uniform(0, TAU); d = np.array([math.cos(a), math.sin(a), 0]); chip(P.band(0) + d * rng.uniform(.2, .8), d * rng.uniform(1., 6.) + z * rng.uniform(1.5, 6.5), lf + ZB * rng.uniform(0, 1), float(rng.choice([.015, .03, .05, .08], p=[.4, .3, .2, .1])))
for i in range(26): a = TAU * i / 26 + rng.uniform(-.1, .1); d = np.array([math.cos(a), math.sin(a), 0]); puff(P.band(0) + d * .5 + z * .2, d * rng.uniform(3.2, 5.4) + z * rng.uniform(.1, .9), lf + ZB * rng.uniform(0, 1.2), rng.uniform(.7, 1.3))
for e, q in HITS:
    for _ in range(8): chip(q, rng.normal(size=3) * 1.6 + z * rng.uniform(1, 4), frame_of(e), rng.uniform(.02, .06))
    puff(q, z * .6, frame_of(e), rng.uniform(.6, 1.1))
s1 = P.run(P.JUMP1)                                             # zweite Landung nach dem Sprung
f_, r_, n_ = P.axes(s1 / P.R, s1 / P.R / 2)
for i in range(90): a = rng.uniform(0, TAU); d = f_ * math.cos(a) + r_ * math.sin(a); chip(P.band(s1) + d * .3, d * rng.uniform(.6, 3.4) + n_ * rng.uniform(.8, 3.6), frame_of(P.JUMP1), rng.uniform(.012, .05))
for i in range(12): a = TAU * i / 12; d = f_ * math.cos(a) + r_ * math.sin(a); puff(P.band(s1) + d * .3 + n_ * .15, d * rng.uniform(1.8, 3.2) + n_ * .3, frame_of(P.JUMP1), rng.uniform(.5, .9))
for i in range(120): q = P.band(P.S_END + rng.uniform(-2.7, 2.5), rng.uniform(-3.4, 3.4), rng.choice([0, -P.TH])); chip(q, rng.normal(size=3) * 1.4, frame_of(P.DROP) + ZB * rng.uniform(0, 3), rng.uniform(.02, .08))
for i in range(12): puff(P.band(P.S_END + rng.uniform(-2.7, 2.5), rng.uniform(-3.4, 3.4), -.4), rng.normal(size=3) * .8, frame_of(P.DROP) + ZB * rng.uniform(0, 2), rng.uniform(1.0, 1.8))
# Truemmer des oberen Bandes: am Anfang rieselt es noch herab, wie am Ende
o = cloud('Splitter', *C); o.modifiers.new('Splitter', 'NODES').node_group = SPLIT; print('Splitter', len(C[0]), 'Staub', len(Q[0]))


m, t = material('Staub'); uv = X(t, t.nodes.new('ShaderNodeTexCoord').outputs['Object']); ux, uy, _ = xyz(t, uv); al = attr(t, 'alter', 'Fac', 'INSTANCER'); zf = attr(t, 'zf', 'Vector', 'INSTANCER'); va = node(t, 'ShaderNodeVectorMath', dict(operation='MULTIPLY_ADD')); t.links.new(zf.o, va.inputs[0]); va.inputs[1].default_value = (31., 17., 23.); t.links.new(uv.o, va.inputs[2]); nz = noise(t, X(t, va.outputs[0]), 1.5, 6., Distortion=.5); rr = (ux * ux + uy * uy).m('SQRT'); a = ((1 - rr - (1 - nz) * .55) * 2.0).sat(); a = a * (1 - al / 2.4).sat().m('POWER', 1.6) * (al * 14.).sat() * .50; em = node(t, 'ShaderNodeEmission', Color=grey(1.), Strength=.20 + nz * .42); finish(t, em.outputs[0], a); STAUB = m
bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=1.); me = bpy.data.meshes.new('Staubbild'); bm.to_mesh(me); bm.free(); me.materials.append(STAUB); quad = bpy.data.objects.new('Staubbild', me)
cam = add('Kamera', bpy.data.cameras.new('Kamera')); sc.camera = cam
g = GN('Staub'); tt = age(g); ex = g.math('SUBTRACT', 1., g.math('EXPONENT', g.math('MULTIPLY', tt, -2.2))); offv = g.vm('ADD', g.vm('SCALE', g.at('v', 'FLOAT_VECTOR'), sc=g.math('MULTIPLY', ex, .46)), g.vm('SCALE', (0., 0., -1.5), sc=g.math('MULTIPLY', tt, tt))); pos = g.n('GeometryNodeSetPosition', None, {'Geometry': g.i.outputs[0], 'Offset': offv}); alive = g.math('MULTIPLY', g.math('GREATER_THAN', tt, 1e-4), g.math('LESS_THAN', tt, 2.4)); sz = g.math('MULTIPLY', g.math('MULTIPLY', g.at('sz'), alive), g.math('ADD', .35, g.math('MULTIPLY', ex, 1.35)))
ci = g.n('GeometryNodeObjectInfo', dict(transform_space='RELATIVE'), {'Object': cam}); look = g.vm('SUBTRACT', ci.outputs['Location'], g.n('GeometryNodeInputPosition').outputs[0]); rot = g.n('FunctionNodeAlignRotationToVector', dict(axis='Z'), {'Vector': look}).outputs[0]; oi = g.n('GeometryNodeObjectInfo', None, {'Object': quad}); ins = g.n('GeometryNodeInstanceOnPoints', None, {'Points': pos.outputs[0], 'Instance': oi.outputs['Geometry'], 'Rotation': rot}); g.g.links.new(g.n('ShaderNodeCombineXYZ', None, {0: sz, 1: sz, 2: sz}).outputs[0], ins.inputs['Scale'])
def store(geo, name, val, ty='FLOAT'): q = g.n('GeometryNodeStoreNamedAttribute', dict(data_type=ty, domain='INSTANCE'), {'Geometry': geo, 'Name': name}); g.g.links.new(val, q.inputs['Value']); return q.outputs[0]
# Alter wird vor dem Instanzieren am Punkt gemerkt und wandert mit auf die Instanz
q = g.n('GeometryNodeStoreNamedAttribute', dict(data_type='FLOAT', domain='POINT'), {'Geometry': pos.outputs[0], 'Name': 'alter'}); g.g.links.new(tt, q.inputs['Value']); q2 = g.n('GeometryNodeStoreNamedAttribute', dict(data_type='FLOAT_VECTOR', domain='POINT'), {'Geometry': q.outputs[0], 'Name': 'zf'}); g.g.links.new(g.at('w', 'FLOAT_VECTOR'), q2.inputs['Value']); g.g.links.new(q2.outputs[0], ins.inputs['Points']); g.g.links.new(ins.outputs[0], g.o.inputs[0])
o = cloud('Staub', *Q); o.modifiers.new('Staub', 'NODES').node_group = g.g; o.visible_shadow = False; o.visible_diffuse = False; o.visible_glossy = False


# ---------- Figur: Kapuzenjacke ohne Gesicht, gelber Koffer ----------
A45 = math.sqrt(.5); J = dict(huefte=(0, 0, .96), brust=(0, -.01, 1.14), kopf=(0, -.015, 1.50)); BONES = [('huefte', None, (0, 0, .96), (0, -.01, 1.14)), ('brust', 'huefte', (0, -.01, 1.14), (0, -.015, 1.50)), ('kopf', 'brust', (0, -.015, 1.50), (0, .01, 1.82))]
for sd, x in (('R', 1), ('L', -1)):
    sh = np.array([x * .185, -.01, 1.44]); d = np.array([x * A45, 0, -A45]); el = sh + d * .29; ha = el + d * .27; BONES += [('oa' + sd, 'brust', tuple(sh), tuple(el)), ('ua' + sd, 'oa' + sd, tuple(el), tuple(ha + d * .09))]; hp, kn, an = (x * .095, 0, .93), (x * .10, .012, .50), (x * .10, -.02, .085); BONES += [('os' + sd, 'huefte', hp, kn), ('us' + sd, 'os' + sd, kn, an), ('f' + sd, 'us' + sd, an, (x * .105, .15, .03))]
def tube(bm, rings, n=20):
    """rings: Mitte, Achse, Halbmesser quer, Halbmesser vorn/hinten"""
    R_ = []
    for c, ax, ra, rb in rings:
        ax = np.array(ax, float); ax /= np.linalg.norm(ax); u = np.cross((0, 1, 0), ax) if abs(ax[1]) < .9 else np.array([1., 0, 0]); u /= np.linalg.norm(u); v = np.cross(ax, u); R_.append([bm.verts.new(np.array(c) + u * ra * math.cos(TAU * i / n) + v * rb * math.sin(TAU * i / n)) for i in range(n)])
    for a, b in zip(R_, R_[1:]):
        for i in range(n): bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(R_[0][::-1]); bm.faces.new(R_[-1])
def union(name, build_, voxel, smooth, mat, wrinkle=0.):
    bm = bmesh.new(); build_(bm); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); me = bpy.data.meshes.new(name + '0'); bm.to_mesh(me); bm.free(); o = add(name + '0', me); r = o.modifiers.new('r', 'REMESH'); r.mode = 'VOXEL'; r.voxel_size = voxel; r.use_smooth_shade = True; s = o.modifiers.new('s', 'SMOOTH'); s.iterations = smooth; s.factor = .5; dg = bpy.context.evaluated_depsgraph_get(); m2 = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); m2.name = name; bpy.data.objects.remove(o); m2.materials.clear(); m2.materials.append(mat)
    if wrinkle:
        co = np.array([tuple(v.co) for v in m2.vertices]); no = np.array([tuple(v.normal) for v in m2.vertices]); co = co + no * (falten(co, name) * wrinkle)[:, None]; m2.vertices.foreach_set('co', co.ravel()); m2.update()
        bm = bmesh.new(); bm.from_mesh(m2); [bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=.4, use_axis_x=True, use_axis_y=True, use_axis_z=True) for _ in range(2)]; bm.to_mesh(m2); bm.free()
    m2.polygons.foreach_set('use_smooth', np.ones(len(m2.polygons), bool)); m2.update(); return m2
def falten(co, name):
    """Stofffalten: scharfe Grate quer zum Glied, dicht an Gelenken und Buendchen, ruhig dazwischen"""
    x, y, z = co.T; ax = np.abs(x); arm_ = (ax + z > 1.60) & (ax > .17) if name == 'Jacke' else np.zeros(len(co), bool); t_ = np.where(arm_, ((ax - .185) - (z - 1.44)) * A45, z); quer = np.where(arm_, (ax - .185 + z - 1.44) * A45, x); ph = np.arctan2(y + .01, np.where(arm_, quer, np.where(name == 'Hosenbeine', ax - .098, x)))
    n1 = np.sin(3.1 * ph + 21 * t_) + .6 * np.sin(5 * ph - 34 * t_ + 1.3) + .8 * np.sin(9 * x + 7 * z + 2 * np.sin(8 * y)); grat = lambda fr, sh: 1 - np.abs(np.sin(fr * t_ + 1.15 * n1 + sh)) * 1.7; f = .65 * grat(44, 0) + .45 * grat(71, 1.7); g = lambda m, w_: np.exp(-((t_ - m) / w_) ** 2)
    if name == 'Jacke': a = np.where(arm_, .35 + 1.0 * g(.29, .07) + 1.1 * g(.50, .07) + .5 * g(.05, .06), .30 + 1.2 * np.exp(-((z - .99) / .07) ** 2) + .4 * np.exp(-((z - 1.18) / .08) ** 2)); a = a * np.where(~arm_ & (z < .925), .1, 1)
    else: a = .30 + 1.1 * g(.49, .08) + 1.5 * g(.17, .08) + .8 * g(.86, .06)
    return f * a
def jacke(bm):
    U = (0, 0, 1); tube(bm, [((0, 0, .86), U, .175, .125), ((0, 0, .90), U, .195, .145), ((0, 0, .97), U, .188, .142), ((0, -.005, 1.10), U, .185, .140), ((0, -.01, 1.26), U, .205, .150), ((0, -.012, 1.38), U, .212, .145), ((0, -.015, 1.46), U, .175, .118), ((0, -.012, 1.53), U, .095, .085)], 32)
    for x in (-1, 1): sh = np.array([x * .15, -.01, 1.44]); d = np.array([x * A45, 0, -A45]); tube(bm, [(sh - d * .03, d, .085, .090), (sh + d * .08, d, .088, .090), (sh + d * .20, d, .074, .077), (sh + d * .33, d, .074, .076), (sh + d * .44, d, .072, .073), (sh + d * .525, d, .068, .066), (sh + d * .553, d, .050, .048), (sh + d * .592, d, .046, .043)])
def hose(bm):
    U = (0, 0, 1); tube(bm, [((0, 0, .84), U, .150, .115), ((0, 0, .93), U, .165, .125), ((0, 0, 1.0), U, .155, .115)], 28)
    for x in (-1, 1): tube(bm, [((x * .085, 0, .93), U, .088, .105), ((x * .095, 0, .78), U, .092, .100), ((x * .098, .008, .60), U, .086, .092), ((x * .10, .010, .48), U, .079, .086), ((x * .10, -.004, .32), U, .076, .084), ((x * .10, -.012, .18), U, .073, .082), ((x * .10, -.010, .125), U, .076, .088), ((x * .10, -.014, .085), U, .060, .070)][::-1])
def schuhe(bm):
    for x in (-1, 1): tube(bm, [((x * .103, -.085, .050), (0, 1, 0), .034, .040), ((x * .103, -.06, .054), (0, 1, 0), .043, .052), ((x * .104, .0, .056), (0, 1, 0), .044, .056), ((x * .106, .08, .044), (0, 1, 0), .049, .043), ((x * .108, .145, .034), (0, 1, 0), .046, .032), ((x * .108, .185, .030), (0, 1, 0), .032, .022)], 18)
def haende(bm):
    for x in (-1, 1): sh = np.array([x * .185, -.01, 1.44]); d = np.array([x * A45, 0, -A45]); tube(bm, [(sh + d * .54, d, .026, .030), (sh + d * .58, d, .024, .040), (sh + d * .62, d, .026, .044), (sh + d * .66, d, .028, .038), (sh + d * .685, d, .020, .026)], 14)
arm = bpy.data.armatures.new('Gelenke'); rig = add('Figur', arm); bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT')
for n, pa, h, tl in BONES: b = arm.edit_bones.new(n); b.head, b.tail = h, tl; b.parent = arm.edit_bones[pa] if pa else None
bpy.ops.object.mode_set(mode='OBJECT'); FIG = 1.08; rig.hide_render = False
def segd(co, a, b): a, b = np.array(a), np.array(b); t_ = np.clip(((co - a) @ (b - a)) / ((b - a) @ (b - a)), 0, 1); return np.linalg.norm(co - a - t_[:, None] * (b - a), axis=1)
def skin(me, names, pw=5.):
    o = add(me.name, me, rig); co = np.array([tuple(v.co) for v in me.vertices]); a = me.attributes.new('ruhe', 'FLOAT_VECTOR', 'POINT'); a.data.foreach_set('vector', co.astype(np.float32).ravel()); W = np.array([(segd(co, h, tl) + .02) ** -pw for n, _, h, tl in BONES if n in names]); W /= W.sum(0)
    for n, w_ in zip([n for n, *_ in BONES if n in names], W):
        vg = o.vertex_groups.new(name=n)
        for i in np.nonzero(w_ > .01)[0]: vg.add([int(i)], float(w_[i]), 'REPLACE')
    md = o.modifiers.new('Gelenke', 'ARMATURE'); md.object = rig; return o
def paspel(mat, arme):
    """heller Streifen an Aermel und Hosenbein, aus der Ruhelage gerechnet"""
    t = mat.node_tree; b = next(n for n in t.nodes if n.type == 'BSDF_PRINCIPLED'); x, y, z = xyz(t, attr(t, 'ruhe')); ax = x.m('ABSOLUTE'); st = ((y + (.010 if arme else .0)).m('ABSOLUTE') < .0085) * ((ax + z > 1.66) * (ax > .15) if arme else (ax > .135) * (z > .12)); put(t, mix(t, st, tuple(b.inputs['Base Color'].default_value), grey(.75)), b.inputs['Base Color'])
paspel(STOFF, True); paspel(HOSE, False)
skin(union('Jacke', jacke, .0090, 5, STOFF, .0125), ('huefte', 'brust', 'oaR', 'uaR', 'oaL', 'uaL')); skin(union('Hosenbeine', hose, .0090, 5, HOSE, .0120), ('huefte', 'osR', 'usR', 'osL', 'usL')); skin(union('Schuhe', schuhe, .008, 3, SCHUH), ('fR', 'fL')); skin(union('Haende', haende, .007, 3, GUMMI), ('uaR', 'uaL'))
def kapuze():
    bm = bmesh.new(); nu, nv = 40, 26; c = np.array([0, -.005, 1.665]); G = []
    for j in range(nv + 1):
        ph = math.pi * j / nv; row = []
        for i in range(nu): a = TAU * i / nu; d = np.array([math.sin(ph) * math.sin(a), math.sin(ph) * math.cos(a), math.cos(ph)]); q = d * np.array([.128, .150, .172]); q[1] -= .035 * max(0, d[2]) * (1 if d[1] < 0 else .2); q[2] += .02 * max(0, d[2]) ** 3; q *= 1 + .02 * vn(d, 2.6)[0]; row.append(bm.verts.new(c + q))
        G.append(row)
    for j in range(nv):
        for i in range(nu):
            f_ = [G[j][i], G[j + 1][i], G[j + 1][(i + 1) % nu], G[j][(i + 1) % nu]]; m_ = sum((np.array(v.co) for v in f_), np.zeros(3)) / 4 - c; d = m_ / (.128, .150, .172); d /= np.linalg.norm(d)
            if d @ np.array([0, .985, -.17]) < .70 and d[2] > -.93: bm.faces.new(f_)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4); bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS'); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); me = bpy.data.meshes.new('Kapuze'); bm.to_mesh(me); bm.free(); me.materials.append(STOFF); me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool)); o = skin(me, ('kopf',)); s = o.modifiers.new('dick', 'SOLIDIFY'); s.thickness = .022; s.offset = 0; o.modifiers.move(1, 0); sb = o.modifiers.new('glatt', 'SUBSURF'); sb.levels = sb.render_levels = 1
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=1., matrix=Matrix.Translation((0, .012, 1.655)) @ Matrix.Diagonal((.100, .108, .138, 1))); me = bpy.data.meshes.new('Leere im Gesicht'); bm.to_mesh(me); bm.free(); me.materials.append(DUNKEL); skin(me, ('kopf',))
kapuze()
def kordeln(bm):
    for x in (-1, 1): tube(bm, [((x * .040, .108, 1.545), (0, .2, -1), .005, .005), ((x * .046, .137, 1.48), (0, .15, -1), .005, .005), ((x * .050, .152, 1.40), (0, .05, -1), .005, .005), ((x * .051, .156, 1.325), (0, 0, -1), .005, .005), ((x * .051, .156, 1.32), (0, 0, -1), .008, .008), ((x * .051, .156, 1.29), (0, 0, -1), .008, .008)], 8)
    tube(bm, [((0, .118, .93), (0, 0, 1), .10, .035), ((0, .126, 1.0), (0, 0, 1), .125, .036), ((0, .122, 1.09), (0, 0, 1), .085, .034)], 20) if False else None
bm = bmesh.new(); kordeln(bm); me = bpy.data.meshes.new('Kordeln'); bm.to_mesh(me); bm.free(); me.materials.append(PASPEL); skin(me, ('brust',))
def koffer():
    me = bpy.data.meshes.new('Koffer'); bm = bmesh.new()
    def rb(cx, cy, cz, sx, sy, sz_, r, mi, sg=3): b2 = bmesh.new(); bmesh.ops.create_cube(b2, size=1., matrix=Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((sx, sy, sz_, 1))); bmesh.ops.bevel(b2, geom=b2.edges[:], offset=r, segments=sg, affect='EDGES', profile=.5); [setattr(f, 'material_index', mi) for f in b2.faces]; tmp = bpy.data.meshes.new('x'); b2.to_mesh(tmp); b2.free(); bm.from_mesh(tmp); bpy.data.meshes.remove(tmp)
    rb(0, 0, -.27, .165, .54, .37, .035, 0, 4)
    for i in range(7): rb(0, -.198 + i * .066, -.27, .186, .030, .335, .009, 0, 2)                 # Rippen der Hartschale
    rb(0, 0, -.27, .012, .552, .382, .005, 1); [rb(x, y, -.27 + zz, .05, .05, .05, .014, 1) for x in (-.066, .066) for y in (-.25, .25) for zz in (-.165, .165)]; rb(0, 0, -.018, .030, .17, .026, .010, 1); rb(0, -.075, -.045, .022, .022, .075, .006, 1); rb(0, .075, -.045, .022, .022, .075, .006, 1); [rb(0, y, -.083, .045, .05, .016, .004, 2) for y in (-.16, .16)]
    bm.to_mesh(me); bm.free(); [me.materials.append(q) for q in (GELB, GUMMI, m_plain('Beschlag', (.6, .6, .6), .3, .9))]; return add('Koffer', me)
KOF = koffer()


# Haltung je Bild: Rechnung in der Ruhelage, damit Fuesse und Koffer genau sitzen
def Rm(ax, deg): return np.array(Matrix.Rotation(math.radians(deg), 3, Vector(ax)))
HEAD = {n: np.array(h) for n, _, h, _ in BONES}; TAIL = {n: np.array(tl) for n, _, _, tl in BONES}; PAR = {n: p for n, p, _, _ in BONES}; REST = {b.name: np.array(b.matrix_local.to_3x3()) for b in arm.bones}
def local(n, v):
    if n[:2] in ('oa', 'ua'):
        x = 1 if n[-1] == 'R' else -1; hinge = (A45, 0, x * A45)
        return Rm((1, 0, 0), v[0]) @ Rm((0, 1, 0), x * v[1]) if n[:2] == 'oa' else Rm(hinge, v[0])
    if n[:2] in ('os', 'us') or n in ('fR', 'fL'): return Rm((1, 0, 0), v[0]) @ Rm((0, 1, 0), -v[1])
    return Rm((0, 0, 1), v[2]) @ Rm((1, 0, 0), v[0]) @ Rm((0, 1, 0), v[1])
def fk(q):
    G_, T_ = {}, {}
    for n, pa, h, tl in BONES:
        r = local(n, q[n]); h = np.array(h)
        if pa: G_[n] = G_[pa] @ r; T_[n] = T_[pa] + G_[pa] @ (h - HEAD[pa])
        else: G_[n], T_[n] = r, h
    return G_, T_
KB = {n: [] for n in REST}; loc, rot, kl, kr, K = [], [], [], [], [F1 + i / 4 for i in range((F2 - F1) * 4 + 1)]; last = {}   # vier Haltungen je Szenenbild, weil der gestreckte Film dazwischen liegt
for f in K:
    b = P.beat(f); q, c, st, u = P.pose(b % P.BEATS if not 0 <= b < P.BEATS else b); G_, T_ = fk(q); low = min((T_[n] + G_[n] @ (np.array(pt) - HEAD[n]))[2] for n, x in (('fR', 1), ('fL', -1)) for pt in ((x * .105, -.085, .008), (x * .105, .17, .008))); e = P.split(b)[0] if b < P.BEATS else b - P.BEATS; air = max(u, 1. if P.JUMP0 < b < P.JUMP1 else 0.) if b < P.BEATS else u; hz = -low * (1 - u) + u * (-.02)
    if b >= P.BEATS: P0, fo, ri, up, _ = P.body(b - P.BEATS); P0 = P0 + np.array([0, 0, -P.H])
    elif b < 0: e2 = b; P0, fo, ri, up, _ = P.body(b)
    else: P0, fo, ri, up, _ = P.body(b)
    M = np.stack([ri, fo, up], 1); o_ = P0 + up * hz * FIG; loc.append(o_); rot.append(Matrix(M.tolist()).to_quaternion())
    for n in REST: r = REST[n].T @ local(n, q[n]) @ REST[n]; KB[n].append(Matrix(r.tolist()).to_quaternion())
    hand = T_['uaR'] + G_['uaR'] @ (TAIL['uaR'] - HEAD['uaR']) * .93; sw = math.sin(2 * math.pi * (P.phase(b) + .30)); hang = Rm((1, 0, 0), 13 * sw * (1 - u) * (1 - st) + u * (62 + 22 * math.sin(e * 1.9))) @ Rm((0, 1, 0), -7 - u * 26); kl.append(o_ + M @ ((hand + np.array([.035 * (1 - u), 0, 0])) * FIG)); kr.append(Matrix((M @ hang).tolist()).to_quaternion())
def cont(Q):
    for a, b in zip(Q, Q[1:]):
        if a.dot(b) < 0: b.negate()
    return np.array([tuple(q) for q in Q])
bake(rig, K, np.array(loc), cont(rot)); rig.scale = (FIG,) * 3; bake(KOF, K, np.array(kl), cont(kr)); KOF.scale = (FIG,) * 3
bag = rig.animation_data.action.layers[0].strips[0].channelbags[0]
for n, Q in KB.items():
    pb = rig.pose.bones[n]; pb.rotation_mode = 'QUATERNION'; pb.keyframe_insert('rotation_quaternion', frame=0); arr = cont(Q)
    for i in range(4): fc = next(c for c in bag.fcurves if c.data_path == f'pose.bones["{n}"].rotation_quaternion' and c.array_index == i); kp = fc.keyframe_points; kp.clear(); kp.add(len(K)); co = np.empty(2 * len(K)); co[0::2] = K; co[1::2] = arr[:, i]; kp.foreach_set('co', co); kp.foreach_set('interpolation', np.ones(len(K), np.int32)); fc.update()


# ---------- Kamera, Licht ----------
cl, cq, lens, K = [], [], [], list(range(F1, F2 + 1))
for f in K:
    b = P.beat(f); z0 = 0.
    if b >= P.BEATS: b -= P.BEATS; z0 = -P.H
    if b < 0: C_, T_, up, fo, ro = P.camera(b + P.BEATS); z0 = P.H
    else: C_, T_, up, fo, ro = P.camera(b)
    o_ = np.array([0, 0, z0]); C_, T_ = C_ + o_, T_ + o_; d = T_ - C_; d /= np.linalg.norm(d); r = np.cross(d, up); r /= np.linalg.norm(r); u_ = np.cross(r, d); r, u_ = r * math.cos(ro) + u_ * math.sin(ro), u_ * math.cos(ro) - r * math.sin(ro); cl.append(C_); cq.append(Matrix(np.stack([r, u_, -d], 1).tolist()).to_quaternion()); lens.append(fo)
bake(cam, K, np.array(cl), cont(cq)); cd = cam.data; cd.clip_start, cd.clip_end, cd.sensor_width = .05, 900, 36
for f, v in zip(K, lens): cd.lens = v; cd.keyframe_insert('lens', frame=f)
for nm, dr, st, ang in (('Sonne', (-.55, -.42, .72), 4.4, .8), ('Gegenlicht', (.75, .35, .12), 1.3, 8.), ('Von unten', (.25, .6, -.75), 1.6, 10.)):
    l = bpy.data.lights.new(nm, 'SUN'); l.energy = st; l.angle = math.radians(ang); o = add(nm, l); o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = Vector(dr).to_track_quat('Z', 'Y')
    for f in K: l.energy = st * (.86 + .62 * P.flash(P.beat(f) % P.BEATS)); l.keyframe_insert('energy', frame=f)
os.makedirs(D + '/cache', exist_ok=True); bpy.ops.wm.save_as_mainfile(filepath=D + '/cache/' + os.environ.get('SZENE', 'fallen') + '.blend', compress=True); print('fertig', len(bpy.data.objects), 'Objekte')
