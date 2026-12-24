"""Small modelling toolkit on top of bpy/numpy: mesh builder, node helpers, instancing, collections."""
import math, os
import numpy as np
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, 'data')
CACHE = os.environ.get('BCN_CACHE', os.path.join(os.path.dirname(HERE), 'cache'))
os.makedirs(CACHE, exist_ok=True)


# ------------------------------------------------------------------------------------------------ transforms
def T(x=0, y=0, z=0):
    m = np.eye(4); m[:3, 3] = (x, y, z); return m


def R(axis, a):
    c, s = math.cos(a), math.sin(a); m = np.eye(4)
    if axis == 'x': m[1:3, 1:3] = [[c, -s], [s, c]]
    elif axis == 'y': m[0, 0] = c; m[0, 2] = s; m[2, 0] = -s; m[2, 2] = c
    else: m[:2, :2] = [[c, -s], [s, c]]
    return m


def S(x=1, y=None, z=None):
    y = x if y is None else y; z = x if z is None else z
    return np.diag([x, y, z, 1.0])


def xf(v, m):
    v = np.asarray(v, float)
    return v if m is None else v @ m[:3, :3].T + m[:3, 3]


# ------------------------------------------------------------------------------------------------ primitives: return (verts, faces[list of arrays])
def box(sx=1, sy=1, sz=1, c=(0, 0, 0)):
    x, y, z = sx / 2, sy / 2, sz / 2
    v = np.array([[-x, -y, -z], [x, -y, -z], [x, y, -z], [-x, y, -z], [-x, -y, z], [x, -y, z], [x, y, z], [-x, y, z]]) + np.asarray(c, float)
    f = np.array([[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]])
    return v, f


def box2(x0, y0, z0, x1, y1, z1):
    return box(x1 - x0, y1 - y0, z1 - z0, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))


def grid(nu, nv, fn, close_u=False, close_v=False):
    """Surface from fn(u,v) -> (...,3) with u,v in 0..1; quads."""
    uu = np.linspace(0, 1, nu + 1)[:nu if close_u else nu + 1]; vv = np.linspace(0, 1, nv + 1)[:nv if close_v else nv + 1]
    g = np.stack(np.meshgrid(uu, vv, indexing='ij'), -1)
    v = np.asarray(fn(g[..., 0], g[..., 1]), float); a, b = v.shape[:2]
    i = np.arange(nu)[:, None]; j = np.arange(nv)[None, :]
    i2 = (i + 1) % a; j2 = (j + 1) % b
    f = np.stack(np.broadcast_arrays(i * b + j, i2 * b + j, i2 * b + j2, i * b + j2), -1).reshape(-1, 4)
    return v.reshape(-1, 3), f


def lathe(prof, n=24, a0=0.0, a1=2 * math.pi, caps=False):
    """Revolve [(r,z),...] around z (outward normals for increasing z)."""
    p = np.asarray(prof, float); k = len(p); full = abs(a1 - a0 - 2 * math.pi) < 1e-6
    a = np.linspace(a0, a1, n + 1)[:n if full else n + 1]
    v = np.stack([np.outer(np.cos(a), p[:, 0]), np.outer(np.sin(a), p[:, 0]), np.broadcast_to(p[:, 1], (len(a), k))], -1)
    i = np.arange(n)[:, None]; j = np.arange(k - 1)[None, :]; i2 = (i + 1) % len(a)
    f = np.stack(np.broadcast_arrays(i * k + j, i2 * k + j, i2 * k + j + 1, i * k + j + 1), -1).reshape(-1, 4)
    v = v.reshape(-1, 3)
    if caps and full:
        return v, [f, np.arange(n)[::-1][None, :] * k, np.arange(n)[None, :] * k + k - 1]
    return v, f


def cyl(p0, p1, r0, r1=None, n=8, caps=True):
    r1 = r0 if r1 is None else r1
    p0 = np.asarray(p0, float); p1 = np.asarray(p1, float); d = p1 - p0; L = np.linalg.norm(d); w = d / max(L, 1e-9)
    t = np.array([1.0, 0, 0]) if abs(w[0]) < 0.9 else np.array([0, 1.0, 0])
    a = np.cross(w, t); a /= np.linalg.norm(a); b = np.cross(w, a)
    an = np.arange(n) * 2 * math.pi / n; c = np.outer(np.cos(an), a) + np.outer(np.sin(an), b)
    v = np.concatenate([p0 + c * r0, p1 + c * r1]); i = np.arange(n); j = (i + 1) % n
    f = [np.stack([i, j, j + n, i + n], -1)]
    if caps: f += [i[::-1][None, :], (i + n)[None, :]]
    return v, f


def tube(pts, r, n=6, caps=True, close=False):
    """Sweep a circle (radius scalar or per point) along a polyline with parallel transport."""
    p = np.asarray(pts, float); m = len(p); r = np.broadcast_to(np.asarray(r, float), (m,))
    t = np.gradient(p, axis=0)
    if close: t = np.roll(p, -1, 0) - np.roll(p, 1, 0)
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
    a = np.cross(t[0], [0, 0, 1.0]); a = a if np.linalg.norm(a) > 1e-3 else np.cross(t[0], [1.0, 0, 0]); a /= np.linalg.norm(a)
    V = []; an = np.arange(n) * 2 * math.pi / n
    for i in range(m):
        a = a - t[i] * (a @ t[i]); a /= max(np.linalg.norm(a), 1e-9); b = np.cross(t[i], a)
        V.append(p[i] + r[i] * (np.outer(np.cos(an), a) + np.outer(np.sin(an), b)))
    V = np.concatenate(V); i = np.arange(m if close else m - 1)[:, None]; j = np.arange(n)[None, :]; i2 = (i + 1) % m; j2 = (j + 1) % n
    f = [np.stack(np.broadcast_arrays(i * n + j, i * n + j2, i2 * n + j2, i2 * n + j), -1).reshape(-1, 4)]
    if caps and not close: f += [np.arange(n)[::-1][None, :], (np.arange(n) + (m - 1) * n)[None, :]]
    return V, f


def sphere(r=1, nu=12, nv=8, c=(0, 0, 0), sz=1.0):
    a = np.linspace(-math.pi / 2, math.pi / 2, nv + 1); a[0] += 1e-3; a[-1] -= 1e-3
    v, f = lathe(np.c_[np.cos(a) * r, np.sin(a) * r * sz], nu)
    return v + np.asarray(c, float), f


def prism(poly, z0, z1, top=True, bottom=False):
    """Extrude a simple CCW polygon."""
    import mapbox_earcut as ec
    p = np.asarray(poly, float); n = len(p)
    v = np.concatenate([np.c_[p, np.full(n, z0)], np.c_[p, np.full(n, z1)]]); i = np.arange(n); j = (i + 1) % n
    f = [np.stack([i, j, j + n, i + n], -1)]
    t = ec.triangulate_float64(p, np.array([n], np.uint32)).reshape(-1, 3).astype(int)
    if len(t):
        e1 = p[t[:, 1]] - p[t[:, 0]]; e2 = p[t[:, 2]] - p[t[:, 0]]; flip = (e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]) < 0
        t[flip] = t[flip][:, ::-1]
    if top: f.append(t + n)
    if bottom: f.append(t[:, ::-1])
    return v, f


def loft(sections, close=True, caps=True):
    """Skin equal-length 3D sections (m, n, 3)."""
    s = np.asarray(sections, float); m, n = s.shape[:2]; v = s.reshape(-1, 3)
    i = np.arange(m - 1)[:, None]; j = np.arange(n if close else n - 1)[None, :]; j2 = (j + 1) % n
    f = [np.stack(np.broadcast_arrays(i * n + j, i * n + j2, (i + 1) * n + j2, (i + 1) * n + j), -1).reshape(-1, 4)]
    if caps and close: f += [np.arange(n)[::-1][None, :], (np.arange(n) + (m - 1) * n)[None, :]]
    return v, f


# ------------------------------------------------------------------------------------------------ mesh builder
class MB:
    def __init__(s):
        s.v = []; s.n = 0; s.ch = []        # chunks: faces, mat, uv, smooth, attrs

    def add(s, vf, mat=0, m=None, uv=None, smooth=False, **attrs):
        v, f = vf; v = xf(v, m)
        flip = m is not None and np.linalg.det(m[:3, :3]) < 0
        fl = f if isinstance(f, list) else [f]
        for k, q in enumerate(fl):
            q = np.asarray(q, np.int64)
            if q.size == 0: continue
            if flip: q = q[:, ::-1]
            u = uv[k] if isinstance(uv, list) else uv
            s.ch.append((q + s.n, mat, u, smooth, attrs))
        s.v.append(v); s.n += len(v)
        return s

    def many(s, vf, mats, mat=0, smooth=False, uv=None, **attrs):
        """Many transformed copies: mats is (N,4,4); attrs may be per-copy arrays."""
        v, f = vf; mats = np.asarray(mats, float); N = len(mats)
        if N == 0: return s
        v = np.asarray(v, float); V = np.einsum('nij,kj->nki', mats[:, :3, :3], v) + mats[:, None, :3, 3]
        fl = f if isinstance(f, list) else [f]
        for q in fl:
            q = np.asarray(q, np.int64)
            if q.size == 0: continue
            Q = (q[None] + (np.arange(N) * len(v))[:, None, None]).reshape(-1, q.shape[1]) + s.n
            at = {k: (np.repeat(a, len(q)) if np.ndim(a) else a) for k, a in attrs.items()}
            s.ch.append((Q, mat, None, smooth, at))
        s.v.append(V.reshape(-1, 3)); s.n += N * len(v)
        return s

    def merge(s, o, m=None, mat_offset=0):
        flip = m is not None and np.linalg.det(m[:3, :3]) < 0
        for q, mt, uv, sm, at in o.ch:
            if flip: q = q[:, ::-1]
            s.ch.append((q + s.n, (mt + mat_offset) if mat_offset else mt, uv, sm, at))
        for v in o.v: s.v.append(xf(v, m))
        s.n += o.n
        return s

    def mesh(s, name, mats):
        me = bpy.data.meshes.new(name)
        if not s.ch: return me
        v = np.concatenate(s.v).astype(np.float32); nf = sum(len(c[0]) for c in s.ch)
        li = np.concatenate([c[0].ravel() for c in s.ch]).astype(np.int32)
        tot = np.concatenate([np.full(len(c[0]), c[0].shape[1], np.int32) for c in s.ch]); st = np.concatenate([[0], np.cumsum(tot)[:-1]]).astype(np.int32)
        me.vertices.add(len(v)); me.vertices.foreach_set('co', v.ravel())
        me.loops.add(len(li)); me.loops.foreach_set('vertex_index', li)
        me.polygons.add(nf); me.polygons.foreach_set('loop_start', st)
        for m in mats: me.materials.append(m)
        mi = np.concatenate([np.broadcast_to(np.asarray(c[1], np.int32), (len(c[0]),)) for c in s.ch]).astype(np.int32)
        me.polygons.foreach_set('material_index', mi)
        sm = np.concatenate([np.full(len(c[0]), bool(c[3])) for c in s.ch]); me.polygons.foreach_set('use_smooth', sm)
        if any(c[2] is not None for c in s.ch):
            U = np.concatenate([np.asarray(c[2], np.float32).reshape(-1, 2) if c[2] is not None else np.zeros((c[0].size, 2), np.float32) for c in s.ch])
            me.uv_layers.new(name='UVMap').uv.foreach_set('vector', U.ravel())
        keys = sorted({k for c in s.ch for k in c[4]})
        for k in keys:
            vals = [np.asarray(c[4].get(k, 0.0), np.float32) for c in s.ch]; vec = any(a.ndim and a.shape[-1] == 3 and a.ndim in (1, 2) and k.startswith('c_') for a in vals)
            if vec:
                A = np.concatenate([np.broadcast_to(a if a.ndim else np.zeros(3), (len(c[0]), 3)) for a, c in zip(vals, s.ch)])
                A = np.c_[A, np.ones(len(A))].astype(np.float32); me.attributes.new(k, 'FLOAT_COLOR', 'CORNER' if False else 'POINT') if False else None
                at = me.attributes.new(k, 'FLOAT_VECTOR', 'FACE'); at.data.foreach_set('vector', A[:, :3].ravel())
            else:
                A = np.concatenate([np.broadcast_to(a, (len(c[0]),)) for a, c in zip(vals, s.ch)]).astype(np.float32)
                at = me.attributes.new(k, 'FLOAT', 'FACE'); at.data.foreach_set('value', A)
        me.update(calc_edges=True)
        return me

    def obj(s, name, mats, coll=None, loc=None):
        ob = bpy.data.objects.new(name, s.mesh(name, mats))
        (coll or bpy.context.scene.collection).objects.link(ob)
        if loc is not None: ob.location = loc
        return ob

    @property
    def faces(s): return sum(len(c[0]) for c in s.ch)


# ------------------------------------------------------------------------------------------------ scene helpers
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def coll(name, parent=None, exclude=False):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name); (parent or bpy.context.scene.collection).children.link(c)
    return c


def lib_coll(name):
    """Collection that is not linked to the scene: only used as an instancing source."""
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    c.use_fake_user = True
    return c


def empty(name, loc=(0, 0, 0), rotz=0.0, coll_=None):
    o = bpy.data.objects.new(name, None); (coll_ or bpy.context.scene.collection).objects.link(o)
    o.location = loc; o.rotation_euler = (0, 0, rotz); return o


def light(name, kind, loc, power, color=(1, 1, 1), size=0.1, coll_=None, rot=None, **kw):
    l = bpy.data.lights.new(name, kind); l.energy = power; l.color = color
    if kind in ('POINT', 'SPOT'): l.shadow_soft_size = size
    if kind == 'AREA': l.size = size
    for k, v in kw.items(): setattr(l, k, v)
    o = bpy.data.objects.new(name, l); (coll_ or bpy.context.scene.collection).objects.link(o); o.location = loc
    if rot is not None: o.rotation_euler = rot
    return o


def kelvin(t):
    """Approximate linear RGB of a black body, normalised to luminance 1."""
    t = t / 100.0
    r = 255 if t <= 66 else 329.698727446 * (t - 60) ** -0.1332047592
    g = 99.4708025861 * math.log(t) - 161.1195681661 if t <= 66 else 288.1221695283 * (t - 60) ** -0.0755148492
    b = 255 if t >= 66 else (0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307)
    c = np.clip(np.array([r, g, b]) / 255.0, 0, 1) ** 2.2
    return tuple((c / (c @ [0.2126, 0.7152, 0.0722])).tolist())


# ------------------------------------------------------------------------------------------------ node helper
class NT:
    """Terse node-tree builder; sockets or constants can be passed anywhere."""

    def __init__(s, tree):
        s.t = tree; s.N = tree.nodes; s.L = tree.links; s.x = 0

    def node(s, typ, **kw):
        n = s.N.new(typ); s.x += 1; n.location = (s.x * 40, -(s.x % 12) * 60)
        for k, v in kw.items(): setattr(n, k, v)
        return n

    def put(s, sock, v):
        if v is None: return
        if isinstance(v, bpy.types.NodeSocket): s.L.new(v, sock)
        elif isinstance(v, bpy.types.Node): s.L.new(v.outputs[0], sock)
        else:
            if hasattr(sock, 'default_value'):
                dv = sock.default_value
                if hasattr(dv, '__len__') and not isinstance(dv, str):
                    if not hasattr(v, '__len__'): v = [v] * len(dv)
                    v = list(v)
                    if len(dv) == 4 and len(v) == 3: v = v + [1.0]
                    sock.default_value = v[:len(dv)]
                else: sock.default_value = v

    def math(s, op, a, b=None, c=None, clamp=False):
        n = s.node('ShaderNodeMath', operation=op, use_clamp=clamp)
        s.put(n.inputs[0], a); s.put(n.inputs[1], b); s.put(n.inputs[2], c)
        return n.outputs[0]

    def add(s, a, b): return s.math('ADD', a, b)
    def sub(s, a, b): return s.math('SUBTRACT', a, b)
    def mul(s, a, b): return s.math('MULTIPLY', a, b)
    def div(s, a, b): return s.math('DIVIDE', a, b)
    def lt(s, a, b): return s.math('LESS_THAN', a, b)
    def gt(s, a, b): return s.math('GREATER_THAN', a, b)
    def floor(s, a): return s.math('FLOOR', a)
    def fract(s, a): return s.math('FRACT', a)
    def inv(s, a): return s.math('SUBTRACT', 1.0, a)

    def vmath(s, op, a, b=None, scale=None):
        n = s.node('ShaderNodeVectorMath', operation=op)
        s.put(n.inputs[0], a); s.put(n.inputs[1], b)
        if scale is not None: s.put(n.inputs['Scale'], scale)
        return n.outputs['Value'] if op in ('LENGTH', 'DOT_PRODUCT', 'DISTANCE') else n.outputs[0]

    def xyz(s, x=0.0, y=0.0, z=0.0):
        n = s.node('ShaderNodeCombineXYZ'); s.put(n.inputs[0], x); s.put(n.inputs[1], y); s.put(n.inputs[2], z); return n.outputs[0]

    def sep(s, v):
        n = s.node('ShaderNodeSeparateXYZ'); s.put(n.inputs[0], v); return n.outputs

    def mix(s, f, a, b, blend='MIX', clamp=True):
        n = s.node('ShaderNodeMix', data_type='RGBA', blend_type=blend, clamp_factor=clamp)
        s.put(n.inputs[0], f); s.put(n.inputs[6], a); s.put(n.inputs[7], b); return n.outputs[2]

    def mixf(s, f, a, b):
        n = s.node('ShaderNodeMix', data_type='FLOAT', clamp_factor=True)
        s.put(n.inputs[0], f); s.put(n.inputs[2], a); s.put(n.inputs[3], b); return n.outputs[0]

    def maprange(s, v, a, b, c=0.0, d=1.0, interp='LINEAR'):
        n = s.node('ShaderNodeMapRange', interpolation_type=interp, clamp=True)
        for i, q in enumerate((v, a, b, c, d)): s.put(n.inputs[i], q)
        return n.outputs[0]

    def noise(s, vec=None, scale=5.0, detail=2.0, rough=0.5, dims='3D', w=None, out='Fac'):
        n = s.node('ShaderNodeTexNoise', noise_dimensions=dims); s.put(n.inputs['Vector'], vec) if vec is not None and dims != '1D' else None
        s.put(n.inputs['Scale'], scale); s.put(n.inputs['Detail'], detail); s.put(n.inputs['Roughness'], rough)
        if w is not None: s.put(n.inputs['W'], w)
        return n.outputs[0] if out == 'Fac' else n.outputs['Color']

    def white(s, vec, out='Value', dims='3D', w=None):
        n = s.node('ShaderNodeTexWhiteNoise', noise_dimensions=dims)
        if vec is not None: s.put(n.inputs['Vector'], vec)
        if w is not None: s.put(n.inputs['W'], w)
        return n.outputs[out]

    def voronoi(s, vec, scale=5.0, feature='F1', out='Distance', rnd=1.0, dims='3D'):
        n = s.node('ShaderNodeTexVoronoi', feature=feature, voronoi_dimensions=dims); s.put(n.inputs['Vector'], vec); s.put(n.inputs['Scale'], scale)
        s.put(n.inputs['Randomness'], rnd); return n.outputs[out]

    def ramp(s, f, stops, interp='LINEAR'):
        n = s.node('ShaderNodeValToRGB'); n.color_ramp.interpolation = interp; e = n.color_ramp.elements
        while len(e) > 1: e.remove(e[-1])
        e[0].position = stops[0][0]; e[0].color = tuple(stops[0][1]) + (1.0,)
        for p, c in stops[1:]:
            k = e.new(p); k.color = tuple(c) + (1.0,)
        s.put(n.inputs[0], f); return n.outputs[0]

    def attr(s, name, out='Fac', kind='GEOMETRY'):
        return s.node('ShaderNodeAttribute', attribute_name=name, attribute_type=kind).outputs[out]

    def bump(s, h, strength=0.3, dist=0.02, normal=None):
        n = s.node('ShaderNodeBump'); s.put(n.inputs['Strength'], strength); s.put(n.inputs['Distance'], dist); s.put(n.inputs['Height'], h)
        if normal is not None: s.put(n.inputs['Normal'], normal)
        return n.outputs[0]

    def image(s, img, vec=None, interp='Linear', ext='EXTEND'):
        n = s.node('ShaderNodeTexImage', interpolation=interp, extension=ext); n.image = img
        if vec is not None: s.put(n.inputs[0], vec)
        return n

    def bsdf(s, color=(0.5, 0.5, 0.5), rough=0.6, metal=0.0, normal=None, emit=None, estr=1.0, spec=0.5, coat=0.0, trans=0.0, alpha=None, ior=None, sheen=0.0):
        n = s.node('ShaderNodeBsdfPrincipled'); i = n.inputs
        s.put(i['Base Color'], color); s.put(i['Roughness'], rough); s.put(i['Metallic'], metal); s.put(i['Specular IOR Level'], spec)
        if normal is not None: s.put(i['Normal'], normal)
        if emit is not None: s.put(i['Emission Color'], emit); s.put(i['Emission Strength'], estr)
        if coat: s.put(i['Coat Weight'], coat); s.put(i['Coat Roughness'], 0.05)
        if trans: s.put(i['Transmission Weight'], trans)
        if alpha is not None: s.put(i['Alpha'], alpha)
        if ior is not None: s.put(i['IOR'], ior)
        if sheen: s.put(i['Sheen Weight'], sheen)
        return n.outputs[0]

    def emission(s, color, strength=1.0):
        n = s.node('ShaderNodeEmission'); s.put(n.inputs[0], color); s.put(n.inputs[1], strength); return n.outputs[0]

    def mixsh(s, f, a, b):
        n = s.node('ShaderNodeMixShader'); s.put(n.inputs[0], f); s.L.new(a, n.inputs[1]); s.L.new(b, n.inputs[2]); return n.outputs[0]

    def addsh(s, a, b):
        n = s.node('ShaderNodeAddShader'); s.L.new(a, n.inputs[0]); s.L.new(b, n.inputs[1]); return n.outputs[0]

    def out(s, surf):
        n = s.node('ShaderNodeOutputMaterial'); s.L.new(surf, n.inputs['Surface']); return n


_CACHE = {}


def mat(name, fn=None, **kw):
    """Get or create a material. fn(nt) must return a surface shader socket; otherwise Principled kwargs."""
    m = bpy.data.materials.get(name)
    if m is not None and m.get('bcn'): return m
    m = bpy.data.materials.new(name); m['bcn'] = 1
    m.node_tree.nodes.clear(); nt = NT(m.node_tree)
    nt.out(fn(nt) if fn else nt.bsdf(**kw))
    return m


def emat(name, color, strength, sample=True):
    m = mat(name, lambda nt: nt.emission(color, strength))
    if not sample:
        try: m.cycles.emission_sampling = 'NONE'
        except Exception: pass
    return m


# ------------------------------------------------------------------------------------------------ geometry-nodes instancing
def points_mesh(name, pos, **attrs):
    """Vertices carrying attributes: ints -> INT, (N,3) -> vector, else FLOAT."""
    pos = np.asarray(pos, np.float32).reshape(-1, 3); me = bpy.data.meshes.new(name); me.vertices.add(len(pos)); me.vertices.foreach_set('co', pos.ravel())
    if 'id' not in attrs: attrs['id'] = np.arange(len(pos))      # stable identity of every instance, needed for motion blur
    for k, a in attrs.items():
        a = np.asarray(a)
        if a.ndim == 0: a = np.full(len(pos), a)
        if a.ndim == 2: at = me.attributes.new(k, 'FLOAT_VECTOR', 'POINT'); at.data.foreach_set('vector', a.astype(np.float32).ravel())
        elif a.dtype.kind in 'iub': at = me.attributes.new(k, 'INT', 'POINT'); at.data.foreach_set('value', a.astype(np.int32))
        else: at = me.attributes.new(k, 'FLOAT', 'POINT'); at.data.foreach_set('value', a.astype(np.float32))
    me.update()
    return me


def scatter(name, src, pos, idx=0, yaw=0.0, scale=1.0, coll_=None, rot=None, **attrs):
    """Instance children of collection `src` (sorted by name) on points, choosing child idx. Extra attrs reach the shader (INSTANCER)."""
    pos = np.asarray(pos, float).reshape(-1, 3); n = len(pos)
    if n == 0: return None
    rt = np.asarray(rot, float) if rot is not None else np.c_[np.zeros(n), np.zeros(n), np.broadcast_to(np.asarray(yaw, float), (n,))]
    sc = np.asarray(scale, float); sc = np.repeat(np.broadcast_to(sc, (n,))[:, None], 3, 1) if sc.ndim < 2 else sc
    me = points_mesh(name, pos, idx=np.broadcast_to(np.asarray(idx, np.int32), (n,)), rot=rt, scl=sc, **attrs)
    ob = bpy.data.objects.new(name, me); (coll_ or bpy.context.scene.collection).objects.link(ob)
    md = ob.modifiers.new('inst', 'NODES'); md.node_group = scatter_group(src)
    return ob


def gn_named(nt, name, typ='FLOAT'):
    n = nt.node('GeometryNodeInputNamedAttribute', data_type=typ); n.inputs[0].default_value = name; return n.outputs[0]


def scatter_group(src):
    gname = 'Scatter ' + src.name
    g = bpy.data.node_groups.get(gname)
    if g: return g
    g = bpy.data.node_groups.new(gname, 'GeometryNodeTree')
    g.interface.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry'); g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    nt = NT(g); gi = nt.node('NodeGroupInput'); go = nt.node('NodeGroupOutput')
    ci = nt.node('GeometryNodeCollectionInfo', transform_space='ORIGINAL'); ci.inputs['Collection'].default_value = src
    ci.inputs['Separate Children'].default_value = True; ci.inputs['Reset Children'].default_value = True
    ip = nt.node('GeometryNodeInstanceOnPoints'); nt.L.new(gi.outputs[0], ip.inputs['Points']); nt.L.new(ci.outputs[0], ip.inputs['Instance'])
    ip.inputs['Pick Instance'].default_value = True
    nt.L.new(gn_named(nt, 'idx', 'INT'), ip.inputs['Instance Index'])
    er = nt.node('FunctionNodeEulerToRotation'); nt.L.new(gn_named(nt, 'rot', 'FLOAT_VECTOR'), er.inputs[0]); nt.L.new(er.outputs[0], ip.inputs['Rotation'])
    nt.L.new(gn_named(nt, 'scl', 'FLOAT_VECTOR'), ip.inputs['Scale'])
    nt.L.new(ip.outputs[0], go.inputs[0])
    return g


def lib_obj(lib, name, mb, mats):
    """Add a mesh object to an instancing library collection."""
    ob = bpy.data.objects.new(name, mb.mesh(name, mats)); lib.objects.link(ob); return ob


def save(path):
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
