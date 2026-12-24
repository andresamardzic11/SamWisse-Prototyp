"""Modelled Eixample facades along the flight path: real openings with furnished rooms behind them, iron balconies, shops, cornices."""
import math
import numpy as np, bpy
from kit import *
import mats, hero, flightplan as fp

pi = math.pi
rng = np.random.default_rng(1859)
SHOPS = ['FARMÀCIA', 'FORN DE PA', 'CAFÈ', 'BAR TAPES', 'LLIBRERIA', 'PERRUQUERIA', 'FRUITERIA', 'RESTAURANT', 'GELATS', 'BODEGA', 'FLORS', 'ÒPTICA', 'QUEVIURES', 'SABATERIA', 'PASTISSERIA', 'VINS I CAVES', 'MODA', 'BICICLETES', 'PIZZERIA', 'JOGUINES']


def text_mesh(s, size=.45, depth=.03):
    c = bpy.data.curves.new('txt', 'FONT'); c.body = s; c.size = size; c.extrude = depth; c.align_x = 'CENTER'; c.align_y = 'CENTER'; c.resolution_u = 2; o = bpy.data.objects.new('txt', c); bpy.context.scene.collection.objects.link(o)
    dg = bpy.context.evaluated_depsgraph_get(); me = o.evaluated_get(dg).to_mesh(); v = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', v); v = v.reshape(-1, 3); by = {}
    for p in me.polygons: by.setdefault(len(p.vertices), []).append(list(p.vertices))
    f = [np.array(q) for q in by.values()]; o.evaluated_get(dg).to_mesh_clear(); bpy.data.objects.remove(o); bpy.data.curves.remove(c); return v[:, [0, 2, 1]] * (1, -1, 1), f   # text faces -y .. flipped by caller


# ---------------------------------------------------------------------------------------------------- materials
def m_room(name, wall, light, gain):
    """Room interior with a painted-in lamp falloff, so thousands of rooms cost no light samples."""
    def f(nt):
        p = nt.node('ShaderNodeTexCoord').outputs['Object']; s = nt.sep(p); d = nt.vmath('DISTANCE', p, (.2, -1.7, 2.45)); fall = nt.div(1.0, nt.add(nt.mul(nt.mul(d, d), .55), .35)); n = nt.noise(p, 2.2, 2); c = nt.mix(.35, wall, nt.mix(n, (.5, .5, .5), (1.3, 1.3, 1.3)), 'MULTIPLY', False)
        r = nt.white(None, dims='1D', w=nt.mul(nt.attr('rnd', 'Fac', 'INSTANCER'), 517.0)); return nt.emission(nt.mix(1.0, c, light, 'MULTIPLY', False), nt.mul(nt.mul(fall, gain), nt.add(nt.mul(r, 1.0), .45)))
    m = mat(name, f); m.cycles.emission_sampling = 'NONE'; return m


def glass_mat(name='Pane', tint=(1, 1, 1), rough=.02):
    """Thin glass: straight-through transparency plus a Fresnel reflection. No refraction, no noise."""
    def f(nt):
        fr = nt.node('ShaderNodeFresnel'); fr.inputs['IOR'].default_value = 1.5; tr = nt.node('ShaderNodeBsdfTransparent'); nt.put(tr.inputs[0], tint); gl = nt.node('ShaderNodeBsdfAnisotropic'); nt.put(gl.inputs['Roughness'], rough); lp = nt.node('ShaderNodeLightPath').outputs['Is Shadow Ray']
        return nt.mixsh(nt.mul(nt.math('MINIMUM', nt.mul(fr.outputs[0], 1.5), 1.0), nt.inv(lp)), tr.outputs[0], gl.outputs[0])
    return mat(name, f)


def m_wall():
    def f(nt):
        bid = nt.attr('bid'); uv = nt.sep(nt.node('ShaderNodeUVMap', uv_map='UVMap').outputs[0]); pos = nt.node('ShaderNodeNewGeometry').outputs['Position']; q = nt.sep(nt.white(None, 'Color', '1D', w=nt.mul(bid, 433.1))); z = uv[1]
        c = mats.facade_ramp(nt, q[0]); n1 = nt.noise(pos, .7, 5, .65); streak = nt.noise(nt.xyz(nt.mul(uv[0], 3.2), nt.mul(z, .16), nt.mul(bid, 60.0)), 1.6, 4, .6); c = nt.mix(.75, c, nt.mix(nt.maprange(nt.add(nt.mul(n1, .55), nt.mul(streak, .45)), .32, .62), (.52, .47, .42), (1.22, 1.18, 1.12)), 'MULTIPLY', False)
        # sgraffito ornament on roughly every sixth house
        a = nt.mul(uv[0], 2 * pi / .62); b = nt.mul(z, 2 * pi / .62); orn = nt.gt(nt.add(nt.math('SINE', nt.add(a, nt.mul(nt.math('COSINE', b), 1.7))), nt.math('SINE', nt.sub(b, nt.mul(nt.math('COSINE', a), 1.7)))), .55); c = nt.mix(nt.mul(nt.mul(orn, nt.gt(q[1], .84)), .55), c, nt.mix(.5, c, (.86, .78, .62)))
        br = nt.node('ShaderNodeTexBrick'); nt.put(br.inputs['Vector'], nt.xyz(uv[0], z, 0)); br.inputs['Scale'].default_value = 1.0; br.inputs['Brick Width'].default_value = 1.25; br.inputs['Row Height'].default_value = .46; br.inputs['Mortar Size'].default_value = .022; br.inputs['Mortar Smooth'].default_value = .3
        gf = nt.lt(z, 4.5); c = nt.mix(nt.mul(gf, .7), c, nt.mix(n1, (.24, .21, .18), (.46, .42, .36))); c = nt.mix(nt.maprange(z, 0, 1.3, .45, 0), c, (.05, .045, .04)); h = nt.add(nt.mul(nt.noise(pos, 26, 3, .6), .25), nt.mul(nt.mul(br.outputs['Fac'], gf), -1.6)); return nt.bsdf(c, .88, spec=.22, normal=nt.bump(h, .45, .02))
    return mat('Hero Wall', f)


def m_stone():
    return mat('Hero Stone', lambda nt: nt.bsdf(nt.mix(nt.noise(nt.node('ShaderNodeNewGeometry').outputs['Position'], 1.3, 5, .65), (.36, .31, .25), (.62, .55, .45)), .85, spec=.25, normal=nt.bump(nt.noise(nt.node('ShaderNodeNewGeometry').outputs['Position'], 14, 4, .6), .3, .012)))


STONE, WOOD, IRON, PANE, R0, R1, R2, R3, CURT, LAMP, DARK, FURN, SHUT, GREEN, ALU, CLOTH, TV, BULB = range(18)


def module_mats():
    return [m_stone(), mat('Joinery', lambda nt: nt.bsdf(nt.ramp(nt.attr('rnd', 'Fac', 'INSTANCER'), [(0, (.10, .055, .03)), (.4, (.30, .27, .22)), (.65, (.045, .09, .06)), (.85, (.16, .07, .04))], 'CONSTANT'), .45, spec=.4)), mat('Iron', color=(.018, .019, .02), rough=.42, metal=.5), glass_mat(),
            m_room('Room Warm', (.72, .55, .36), (1.0, .56, .22), 1.9), m_room('Room Neutral', (.70, .66, .60), (1.0, .76, .50), 1.8), m_room('Room Cool', (.62, .66, .70), (.80, .92, 1.0), 1.5), m_room('Room Dim', (.60, .42, .30), (1.0, .42, .14), .62),
            mat('Curtain', lambda nt: nt.addsh(nt.bsdf((.62, .56, .46), .9), nt.emission((1.0, .62, .30), nt.mul(nt.maprange(nt.sep(nt.node('ShaderNodeTexCoord').outputs['Object'])[2], 0, 2.4, .10, .42), 1.0)))), emat('Room Lamp', (1.0, .80, .52), 9.0, False), mat('Window Dark', color=(.012, .013, .016), rough=.5),
            mat('Furniture', lambda nt: nt.emission(nt.ramp(nt.node('ShaderNodeNewGeometry').outputs['Random Per Island'], [(0, (.10, .035, .012)), (.25, (.025, .05, .05)), (.45, (.22, .13, .05)), (.65, (.12, .02, .015)), (.85, (.05, .075, .02))], 'CONSTANT'), .85)),
            mat('Shutter', lambda nt: nt.bsdf(nt.ramp(nt.attr('rnd', 'Fac', 'INSTANCER'), [(0, (.38, .35, .30)), (.4, (.10, .15, .11)), (.62, (.24, .13, .07)), (.82, (.46, .44, .41))], 'CONSTANT'), .6, normal=nt.bump(nt.math('SINE', nt.mul(nt.sep(nt.node('ShaderNodeTexCoord').outputs['Object'])[2], 118.0)), .7, .01))),
            mat('Balcony Plants', lambda nt: nt.bsdf(nt.mix(nt.node('ShaderNodeNewGeometry').outputs['Random Per Island'], (.02, .055, .012), (.085, .14, .03)), .6, spec=.3)), mat('Aluminium', color=(.52, .52, .50), rough=.4, metal=.6),
            mat('Laundry', lambda nt: nt.bsdf(nt.ramp(nt.node('ShaderNodeNewGeometry').outputs['Random Per Island'], [(0, (.75, .74, .70)), (.3, (.10, .16, .36)), (.5, (.50, .08, .06)), (.7, (.72, .60, .22)), (.85, (.12, .12, .13))], 'CONSTANT'), .9)), emat('TV Glow', (.22, .42, 1.0), 2.2, False), emat('Fairy Bulb', (1.0, .66, .28), 26.0, False)]


def win(kind, w=1.2, h=2.45, seed=0, style='old'):
    """Balcony door (or wide modern window). Local frame: x along wall, y outwards, z up from the sill."""
    r = np.random.default_rng(seed); mb = MB(); fr = STONE if style == 'old' else ALU; d = .26; hw = w / 2; q = lambda x0, x1, z0, z1, y, m, back=False: mb.add((np.array([[x1, y, z0], [x0, y, z0], [x0, y, z1], [x1, y, z1]]), np.array([[0, 1, 2, 3]])), m)
    for a, b in (((-hw, 0), (-hw, h)), ((-hw, h), (hw, h)), ((hw, h), (hw, 0)), ((hw, 0), (-hw, 0))): mb.add((np.array([[a[0], 0, a[1]], [a[0], -d, a[1]], [b[0], -d, b[1]], [b[0], 0, b[1]]]), np.array([[0, 1, 2, 3]])), STONE)
    if style == 'old':
        for s in (-1, 1): mb.add(box2(s * (hw + .09) - .09, 0, 0, s * (hw + .09) + .09, .07, h + .02), STONE)
        mb.add(box2(-hw - .24, 0, h, hw + .24, .11, h + .20), STONE); mb.add(box2(-hw - .30, 0, h + .20, hw + .30, .20, h + .27), STONE); mb.add(box2(-.13, .05, h - .06, .13, .19, h + .24), STONE)
    else: mb.add(box2(-hw - .05, 0, -.06, hw + .05, .09, 0), STONE)
    y = -d + .05; J = WOOD if style == 'old' else ALU
    if kind == 'shut':
        dz = 0 if r.random() < .6 else h * r.uniform(.25, .6); q(-hw, hw, dz, h, y + .03, SHUT); mb.add(box2(-hw, y, dz - .04, hw, y + .06, dz), J)
        if dz: q(-hw, hw, 0, dz, y - .06, DARK)
        return mb
    n = 2 if w < 1.6 else 3; sw = w / n
    for i in range(n):
        x0 = -hw + i * sw; x1 = x0 + sw
        for a in (x0 + .035, x1 - .035): mb.add(box2(a - .035, y - .03, 0, a + .035, y + .03, h), J)
        for z in ((.035, h * .30, h - .035) if style == 'old' else (.035, h - .035)): mb.add(box2(x0, y - .03, z - .035, x1, y + .03, z + .035), J)
        if style == 'old': mb.add(box2(x0 + .07, y - .015, .07, x1 - .07, y + .015, h * .30 - .03), J)
    q(-hw, hw, h * .30 if style == 'old' else 0, h, y, PANE)
    if style == 'old' and r.random() < .55:   # louvred shutters folded against the wall
        for s in (-1, 1): mb.add(box2(s * (hw + .33) - .27, .05, .03, s * (hw + .33) + .27, .10, h - .05), SHUT)
    if kind == 'dark':
        q(-hw - .1, hw + .1, -.1, h + .1, -d - .30, DARK)
        for s in (-1, 1):
            if r.random() < .6: t = np.linspace(0, 1, 9); x = s * hw - s * t * w * r.uniform(.25, .5); yy = -d - .10 + .035 * np.sin(t * 24); mb.add((np.r_[np.c_[x, yy, np.full(9, .02)], np.c_[x, yy, np.full(9, h)]], np.array([[i, i + 1, i + 10, i + 9] for i in range(8)])), DARK)
        return mb
    RM = {'warm': R0, 'neutral': R1, 'cool': R2, 'dim': R3, 'tv': R3}[kind]; X, Y0, Y1, Z = 1.62, -d - .02, -3.6, 2.75
    V = np.array([[-X, Y0, -.02], [X, Y0, -.02], [X, Y1, -.02], [-X, Y1, -.02], [-X, Y0, Z], [X, Y0, Z], [X, Y1, Z], [-X, Y1, Z]]); mb.add((V, np.array([[0, 1, 2, 3], [4, 7, 6, 5], [0, 3, 7, 4], [1, 5, 6, 2], [3, 2, 6, 7]])), RM)
    mb.add(cyl((.2, -1.7, Z), (.2, -1.7, 2.35), .01, n=4), DARK); mb.add(sphere(.17, 10, 7, (.2, -1.7, 2.25), .8), LAMP, smooth=True)
    for k in range(r.integers(4, 8)):   # shelves, pictures, sofa
        t = r.integers(4)
        if t == 0: x = r.uniform(-1.2, 1.2); mb.add(box2(x - .35, Y1, .05, x + .35, Y1 + .35, r.uniform(1.2, 2.2)), FURN); [mb.add(box(.05, .24, .24, (x - .28 + .08 * j, Y1 + .38, .9)), FURN) for j in range(7)]
        elif t == 1: x = r.uniform(-1.1, 1.1); mb.add(box(r.uniform(.4, .9), .04, r.uniform(.4, .7), (x, Y1 + .03, 1.65)), FURN)
        elif t == 2: x = r.uniform(-.8, .8); mb.add(box2(x - .8, -2.9, 0, x + .8, -2.2, .45), FURN); mb.add(box2(x - .8, -2.9, .45, x + .8, -2.7, .85), FURN)
        else: s = r.choice((-1, 1)); mb.add(box2(s * 1.6 - .02, -2.6, .7, s * 1.35, -1.4, r.uniform(1.3, 2.1)), FURN)
    if kind == 'tv': mb.add(box(1.1, .05, .62, (-.5, Y1 + .1, 1.25)), TV); mb.add(box(1.1, .7, .5, (.5, -2.3, .3)), FURN)
    if r.random() < .75:
        for s in (-1, 1):
            t = np.linspace(0, 1, 13); x = s * (hw + .12) - s * t * w * r.uniform(.18, .46); yy = -d - .12 + .045 * np.sin(t * 30 + s); mb.add((np.r_[np.c_[x, yy, np.full(13, .02)], np.c_[x, yy, np.full(13, h + .1)]], np.array([[i, i + 1, i + 14, i + 13] for i in range(12)])), CURT, smooth=True)
    return mb


def balcony(w, dep=.70, deco=0, seed=0, modern=False):
    r = np.random.default_rng(seed); mb = MB(); hw = w / 2; mb.add(box2(-hw, 0, -.16, hw, dep, -.04), STONE); mb.add(box2(-hw - .04, 0, -.05, hw + .04, dep + .05, 0), STONE)
    if modern: mb.add(box2(-hw, dep - .06, 0, hw, dep - .02, .95), SHUT if seed % 2 else PANE); [mb.add(box2(s * hw - .03, 0, 0, s * hw + .03, dep, .95), SHUT if seed % 2 else PANE) for s in (-1, 1)]; mb.add(box2(-hw, dep - .08, .95, hw, dep, 1.0), ALU)
    else:
        for s in (-1, 1): mb.add(loft([[(s * hw * .72 - .08, 0, -.62), (s * hw * .72 + .08, 0, -.62), (s * hw * .72 + .08, .06, -.62), (s * hw * .72 - .08, .06, -.62)], [(s * hw * .72 - .08, 0, -.16), (s * hw * .72 + .08, 0, -.16), (s * hw * .72 + .08, dep * .8, -.16), (s * hw * .72 - .08, dep * .8, -.16)]]), STONE)
        prof = [(.0, .0), (.10, .055), (.24, .05), (.42, .0), (1.0, .0)]; xs = np.arange(-hw + .03, hw, .115); M = [(x, dep - .04, 0, 1) for x in xs]; pos = [(np.array([x, dep - .04]), np.array([0, 1.0])) for x in xs] + [(np.array([s * (hw - .03), y]), np.array([s, 0.0])) for s in (-1, 1) for y in np.arange(.06, dep - .06, .115)]
        k = .008; B = np.array([[-k, -k], [k, -k], [k, k], [-k, k]]); sec = [np.array([[*(p + n * o + b), z] for b in B]) for p, n in pos for z, o in prof]
        for i in range(len(pos)): mb.add(loft(np.array(sec[i * 5:i * 5 + 5]), caps=False), IRON)
        for z in (.05, 1.0): mb.add(box2(-hw, dep - .06, z - .015, hw, dep - .02, z + .015), IRON); [mb.add(box2(s * (hw - .03) - .02, 0, z - .015, s * (hw - .03) + .02, dep, z + .015), IRON) for s in (-1, 1)]
    if deco == 1:   # potted plants
        for x in np.arange(-hw + .2, hw - .1, .34):
            if r.random() < .75: mb.add(cyl((x, dep - .22, 0), (x, dep - .22, .22), .09, .12, 7), WOOD); [mb.add((np.array([[0, 0, 0], [.05, .02, .1], [0, 0, .24], [-.05, -.02, .1]]) @ R('x', r.uniform(-1.1, 1.1))[:3, :3].T @ R('z', r.uniform(0, 6.3))[:3, :3].T * r.uniform(.8, 1.6) + (x + r.normal(0, .06), dep - .22 + r.normal(0, .06), .2), np.array([[0, 1, 2, 3]])), GREEN) for _ in range(26)]
    elif deco == 2:   # laundry
        mb.add(cyl((-hw, dep + .1, .95), (hw, dep + .1, .95), .006, n=4), IRON); x = -hw + .1
        while x < hw - .3: a = r.uniform(.22, .5); mb.add(box2(x, dep + .09, .95 - r.uniform(.4, .85), x + a, dep + .105, .95), CLOTH); x += a + .05
    elif deco == 3:   # hanging greenery
        for _ in range(130): x = r.uniform(-hw, hw); z = r.uniform(-.65, 1.05) * abs(math.sin(x * 3 + 1)) + .1; mb.add((np.array([[0, 0, 0], [.05, .02, .06], [0, .01, .16], [-.05, .02, .06]]) @ R('z', r.uniform(-1, 1))[:3, :3].T @ R('x', r.uniform(-.6, .6))[:3, :3].T + (x, dep + r.uniform(0, .1), z), np.array([[0, 1, 2, 3]])), GREEN)
    elif deco == 4:   # fairy lights
        t = np.linspace(0, 1, 22); [mb.add(sphere(.018, 5, 3, (-hw + w * a, dep + .01, .95 - .16 * abs(math.sin(a * 12))))), ] if False else [mb.add(sphere(.02, 5, 3, (-hw + w * a, dep + .01, .95 - .16 * abs(math.sin(a * 12)))), BULB) for a in t]
    return mb


def tribune(w=2.5, h=3.05, seed=0):
    """Glazed bay window of the main floor, a trademark of the Eixample."""
    mb = MB(); d = 1.15; hw = w / 2; mb.add(box2(-hw - .08, 0, -.25, hw + .08, d + .08, 0), STONE); mb.add(box2(-hw - .1, 0, h, hw + .1, d + .1, h + .28), STONE); mb.add(box2(-hw, 0, 0, hw, d, .75), STONE); n = 4
    for i in range(n + 1): x = -hw + w * i / n; mb.add(box2(x - .05, d - .1, .75, x + .05, d, h), WOOD)
    for s in (-1, 1): mb.add(box2(s * hw - .05, .4, .75, s * hw + .05, .5, h), WOOD)
    for z in (.78, h * .72, h - .04): mb.add(box2(-hw, d - .09, z - .04, hw, d - .01, z + .04), WOOD)
    mb.add((np.array([[-hw, d - .05, .75], [hw, d - .05, .75], [hw, d - .05, h], [-hw, d - .05, h]]), np.array([[1, 0, 3, 2]])), PANE); [mb.add((np.array([[s * hw, 0, .75], [s * hw, d, .75], [s * hw, d, h], [s * hw, 0, h]]), np.array([[0, 1, 2, 3]])), PANE) for s in (-1, 1)]
    X, Z = hw - .02, h - .01; V = np.array([[-X, d - .12, .76], [X, d - .12, .76], [X, -2.6, .02], [-X, -2.6, .02], [-X, d - .12, Z], [X, d - .12, Z], [X, -2.6, Z], [-X, -2.6, Z]]); mb.add((V, np.array([[4, 7, 6, 5], [3, 2, 6, 7]])), (R0, R1, R3)[seed % 3]); mb.add(sphere(.2, 10, 7, (0, -.5, h - .55)), LAMP, smooth=True)
    for s in (-.35, .1, .4): mb.add(box(.3, .2, .5, (s * w, -.4, 1.0)), FURN)
    return mb


SGLASS, SWALL, SPANEL, SGOODS, SSIGN, SFRAME, SSHUT, SAWN, STXT, SNEON, SFLOOR = range(11)


def shop_mats():
    def goods(nt): return nt.emission(nt.ramp(nt.node('ShaderNodeNewGeometry').outputs['Random Per Island'], [(i / 9, c) for i, c in enumerate([(.65, .08, .04), (.75, .50, .08), (.10, .32, .10), (.70, .66, .58), (.06, .16, .42), (.42, .18, .06), (.75, .30, .30), (.20, .42, .45), (.55, .42, .22)])], 'CONSTANT'), .62)
    def graf(nt):
        p = nt.node('ShaderNodeTexCoord').outputs['Object']; r = nt.attr('rnd', 'Fac', 'INSTANCER'); v = nt.vmath('ADD', p, nt.xyz(nt.mul(r, 91.0), 0, nt.mul(r, 37.0))); n = nt.noise(v, .85, 2, .5, out='Color'); d = nt.noise(nt.vmath('ADD', v, nt.vmath('SCALE', n, scale=1.6)), 1.15, 1); line = nt.lt(nt.math('ABSOLUTE', nt.sub(d, .5)), .035); fill = nt.gt(d, .56)
        hue = nt.node('ShaderNodeCombineColor', mode='HSV'); nt.put(hue.inputs[0], nt.fract(nt.mul(r, 7.7))); hue.inputs[1].default_value = .8; hue.inputs[2].default_value = .5; c = nt.mix(nt.mul(fill, .85), (.30, .30, .31), hue.outputs[0]); c = nt.mix(line, c, (.02, .02, .02)); c = nt.mix(nt.lt(r, .35), c, (.27, .27, .28)); return nt.bsdf(c, .5, metal=.2, normal=nt.bump(nt.math('SINE', nt.mul(nt.sep(p)[2], 62.0)), .8, .02))
    def sign(nt):
        r = nt.attr('rnd', 'Fac', 'INSTANCER'); hue = nt.node('ShaderNodeCombineColor', mode='HSV'); nt.put(hue.inputs[0], nt.fract(nt.mul(r, 5.3))); nt.put(hue.inputs[1], .75); hue.inputs[2].default_value = .22; return nt.bsdf(hue.outputs[0], .5)
    def awn(nt):
        r = nt.attr('rnd', 'Fac', 'INSTANCER'); hue = nt.node('ShaderNodeCombineColor', mode='HSV'); nt.put(hue.inputs[0], nt.fract(nt.mul(r, 11.3))); hue.inputs[1].default_value = .7; hue.inputs[2].default_value = .32; x = nt.sep(nt.node('ShaderNodeTexCoord').outputs['Object'])[0]; return nt.bsdf(nt.mix(nt.gt(nt.fract(nt.mul(x, 2.2)), .5), hue.outputs[0], (.62, .58, .50)), .85)
    return [glass_mat('Shop Pane'), mat('Shop Wall', lambda nt: nt.emission(nt.ramp(nt.attr('rnd', 'Fac', 'INSTANCER'), [(0, (.85, .62, .36)), (.3, (.80, .78, .72)), (.6, (.60, .36, .20)), (.8, (.72, .80, .82))], 'CONSTANT'), nt.maprange(nt.sep(nt.node('ShaderNodeTexCoord').outputs['Object'])[2], 0, 3.2, .42, 1.15))),
            emat('Shop Panel', (1.0, .84, .62), 11.0), mat('Shop Goods', goods), mat('Shop Fascia', sign), mat('Shop Frame', color=(.035, .033, .032), rough=.4, metal=.4), mat('Shop Shutter', graf), mat('Awning', awn), emat('Shop Letters', (1.0, .90, .74), 5.5), emat('Neon Green', (.05, 1.0, .22), 9.0), mat('Shop Floor', color=(.35, .28, .2), rough=.35)]


def shop(i, closed=False, awning=False):
    """5.4 m wide storefront, scaled to the bay group it fills."""
    r = np.random.default_rng(500 + i); mb = MB(); w, h = 5.0, 3.05; hw = w / 2; d = .22; name = SHOPS[i % len(SHOPS)]
    for a, b in (((-hw, 0), (-hw, h)), ((-hw, h), (hw, h)), ((hw, h), (hw, 0))): mb.add((np.array([[a[0], 0, a[1]], [a[0], -d - .1, a[1]], [b[0], -d - .1, b[1]], [b[0], 0, b[1]]]), np.array([[0, 1, 2, 3]])), SFRAME)
    mb.add(box2(-hw - .1, 0, h + .05, hw + .1, .10, h + .72), SSIGN)
    if closed: mb.add((np.array([[-hw, -d, 0], [hw, -d, 0], [hw, -d, h], [-hw, -d, h]]), np.array([[1, 0, 3, 2]])), SSHUT)
    else:
        v, f = text_mesh(name, .46); [mb.add((v * (-1, -1, 1) + (0, .13, h + .37), [q]), STXT) for q in f]
        D = 4.6; X = hw + .25; Z = 3.0; V = np.array([[-X, -d - .02, 0], [X, -d - .02, 0], [X, -D, 0], [-X, -D, 0], [-X, -d - .02, Z], [X, -d - .02, Z], [X, -D, Z], [-X, -D, Z]]); mb.add((V, np.array([[0, 3, 7, 4], [1, 5, 6, 2], [3, 2, 6, 7]])), SWALL); mb.add((V, np.array([[4, 7, 6, 5]])), SWALL); mb.add((V, np.array([[0, 1, 2, 3]])), SFLOOR)
        for x in (-1.4, 1.4): mb.add(box(1.0, 2.6, .05, (x, -2.2, Z - .04)), SPANEL)
        for z in np.arange(.35, 2.5, .42):   # stocked shelves on the back and side walls
            mb.add(box2(-X + .1, -D + .02, z - .03, X - .1, -D + .38, z), SFRAME); x = -X + .15
            while x < X - .2: a = r.uniform(.07, .26); hh = r.uniform(.12, .34); mb.add(box2(x, -D + .06, z, x + a, -D + .32, z + hh), SGOODS); x += a + r.uniform(.01, .09)
        for k in range(9): x = r.uniform(-hw + .3, hw - .3); mb.add(box2(x - .22, -.95, 0, x + .22, -.55, r.uniform(.5, 1.05)), SGOODS); [mb.add(box(.14, .14, r.uniform(.12, .34), (x + r.uniform(-.14, .14), -.75 + r.uniform(-.1, .1), 1.05)), SGOODS) for _ in range(3)]
        mb.add(box2(-.4, -3.1, 0, 1.7, -2.5, 1.0), SGOODS); mb.add((np.array([[-hw, -d, .25], [hw, -d, .25], [hw, -d, h], [-hw, -d, h]]), np.array([[1, 0, 3, 2]])), SGLASS)
        for x in (-hw + .04, -hw / 2.4, hw / 2.4, hw - .04): mb.add(box2(x - .04, -d - .04, 0, x + .04, -d + .04, h), SFRAME)
        for z in (.13, 2.35, h - .04): mb.add(box2(-hw, -d - .04, z - .05, hw, -d + .04, z + .05), SFRAME)
        if name == 'FARMÀCIA':
            M = T(hw + .25, .75, h + .55); [mb.add(b_, SNEON, M) for b_ in (box(.10, .30, .98), box(.10, .98, .30))]; mb.add(box2(hw + .2, 0, h + .5, hw + .3, .3, h + .6), SFRAME)
        elif i % 3 == 0: mb.add(cyl((hw + .1, .55, h + .4), (hw + .2, .55, h + .4), .36, n=18), STXT); mb.add(cyl((hw + .08, .55, h + .4), (hw + .22, .55, h + .4), .30, n=18), SSIGN)
    if awning: a = np.linspace(-hw, hw, 24); mb.add((np.r_[np.c_[a, np.full(24, .12), np.full(24, h + .04)], np.c_[a, np.full(24, 1.5), np.full(24, h - .62)], np.c_[a, np.full(24, 1.52), h - .85 + .05 * np.sin(a * 13)]], np.array([[i_ + 24 * k, i_ + 1 + 24 * k, i_ + 25 + 24 * k, i_ + 24 + 24 * k] for k in range(2) for i_ in range(23)])), SAWN)
    return mb


def door(seed=0):
    mb = MB(); w, h = 1.9, 3.35; hw = w / 2; a = np.linspace(0, pi, 13); o = np.r_[[[hw, 0]], np.c_[np.cos(a) * hw, h - .75 + np.sin(a) * .75], [[-hw, 0]]]; n = len(o)
    mb.add((np.r_[np.c_[o[:, 0], np.zeros(n), o[:, 1]], np.c_[o[:, 0], np.full(n, -.4), o[:, 1]]], np.array([[i, i + n, i + n + 1, i + 1] for i in range(n - 1)])), STONE); k = 1.18; mb.add((np.r_[np.c_[o[:, 0], np.full(n, .08), o[:, 1]], np.c_[o[:, 0] * k, np.full(n, .08), o[:, 1] * 1.07]], np.array([[i, i + 1, i + n + 1, i + n] for i in range(n - 1)])), STONE)
    mb.add((np.c_[o[:, 0], np.full(n, -.38), o[:, 1]], np.arange(n)[None]), WOOD); mb.add(box2(-.7, -.37, 1.1, -.08, -.34, 2.3), R0); mb.add(box2(.08, -.37, 1.1, .7, -.34, 2.3), R0); mb.add(box2(-.03, -.38, 0, .03, -.3, h - .7), WOOD); mb.add(sphere(.12, 8, 6, (0, -.1, h - .12)), LAMP, smooth=True); mb.add(box2(-.8, -.37, 2.5, .8, -.33, 2.95), R1); return mb


# ---------------------------------------------------------------------------------------------------- assembly
def build(C):
    MM = module_mats(); SM = shop_mats(); L = lib_coll('LIB facade'); names = []
    def reg(nm, mb, M): lib_obj(L, f'f{len(names):03d}_{nm}', mb, M); names.append(nm); return len(names) - 1
    W = dict(old={}, new={}); kinds = (('warm', 5), ('neutral', 4), ('cool', 2), ('dim', 3), ('tv', 1), ('dark', 3), ('shut', 3))
    for st, (w, h) in dict(old=(1.2, 2.45), new=(1.9, 1.55)).items():
        for k, n in kinds: W[st][k] = [reg(f'win_{st}_{k}{i}', win(k, w, h, 31 * i + len(names), st), MM) for i in range(n)]
    BAL = [reg(f'balc{i}', balcony(1.95, .68, d, i), MM) for i, d in enumerate((0, 0, 1, 1, 2, 3, 4, 0))]; BALN = [reg(f'baln{i}', balcony(2.9, 1.05, d, i, True), MM) for i, d in enumerate((0, 1, 2, 0))]; TRI = [reg(f'trib{i}', tribune(seed=i), MM) for i in range(3)]; DOOR = reg('door', door(), MM)
    SO = [reg(f'shop{i:02d}', shop(i, False, i % 3 == 1), SM) for i in range(len(SHOPS))]; SC = [reg(f'shut{i}', shop(i, True, i == 1), SM) for i in range(3)]
    E = hero.edges(); pos, idx, yaw, scl, rnd = [], [], [], [], []; wall = MB(); trim = MB(); rs = np.random.default_rng(11).random(E['bid'].max() + 2); R4 = []; nw = 0
    def put(P, i, a, s=(1, 1, 1)): pos.append(P); idx.append(i); yaw.append(a); scl.append(s); rnd.append(rng.random())
    order = {}
    for k in range(len(E['bid'])): order.setdefault(int(E['bid'][k]), []).append(k)
    for b, ks in order.items():
        r = np.random.default_rng(b); main = max(ks, key=lambda k: np.hypot(*(E['p1'][k] - E['p0'][k]))); st = 'old' if r.random() < .74 else 'new'; litp = r.uniform(.34, .62); trib = st == 'old' and r.random() < .35; opensh = r.uniform(.55, .9); doorput = False; bw0 = r.uniform(2.9, 3.5) if st == 'old' else r.uniform(3.4, 4.2); balw = r.random() < .85
        for k in ks:
            p0, p1, z1 = E['p0'][k], E['p1'][k], float(E['z1'][k]); d = p1 - p0; Lw = np.hypot(*d); d = d / Lw; n = np.array([d[1], -d[0]]); a = math.atan2(n[1], n[0]) - pi / 2; lowb = z1 < 8.0
            # module x axis runs opposite to the wall direction because +y has to point outwards
            at = lambda x, z, o=0.0: (*(p0 + d * x + n * o), z); GF = 4.55 if z1 > 8 else z1 - .6; nf = max(int(round((z1 - GF - .9) / 3.15)), 0); fh = (z1 - GF - .9) / nf if nf else 0; nb = max(int(round(Lw / bw0)), 1); bw = Lw / nb; rect = []
            ow, oh, oz = (1.2, 2.45, .06) if st == 'old' else (1.9, 1.55, .85); narrow = bw < ow + .7
            for f in range(nf):
                z = GF + f * fh; sc = min((fh - .35) / (oh + oz), 1.0)
                for i in range(nb):
                    x0, x1 = i * bw, (i + 1) * bw; c = (x0 + x1) / 2
                    if narrow: rect.append((x0, x1, z, z + fh)); continue
                    hw = ow / 2; zb = z + oz * sc; zt = zb + oh * sc; rect += [(x0, c - hw, z, z + fh), (c + hw, x1, z, z + fh), (c - hw, c + hw, zt, z + fh), (c - hw, c + hw, z, zb)]
                    if trib and f == 0 and k == main and i % 3 == 1 and bw > 2.75: rect.append((c - hw, c + hw, zb, zt)); put(at(c, z), TRI[r.integers(3)], a, (min(bw / 2.75, 1.15), 1, min((fh - .1) / 3.35, 1))); continue
                    q = r.random(); kd = ('warm', 'neutral', 'cool', 'dim', 'tv')[r.choice(5, p=(.40, .24, .08, .20, .08))] if q < litp else ('dark' if q < litp + (1 - litp) * .55 else 'shut'); put(at(c, zb), int(r.choice(W[st][kd])), a, (1, 1, sc)); nw += 1
                    if st == 'old' and balw and not (f == nf - 1 and r.random() < .3): put(at(c, zb - .02), int(r.choice(BAL)), a, (min(1, (bw - .15) / 1.95), 1, 1))
                    elif st == 'new' and i % 2 == b % 2: put(at(c, z + .05), int(r.choice(BALN)), a, (min(1, (bw - .1) / 2.9), 1, 1))
            # ground floor
            if z1 > 3.5:
                i = 0
                while i < nb:
                    x0 = i * bw
                    if not doorput and k == main and i == nb // 2 and bw > 2.5: c = x0 + bw / 2; hw = .95; ht = 3.35; rect += [(x0, c - hw, 0, GF), (c + hw, x0 + bw, 0, GF), (c - hw, c + hw, ht, GF)]; put(at(c, .0), DOOR, a); doorput = True; i += 1; continue
                    g = 2 if (i + 1 < nb and bw < 4.4 and not (not doorput and k == main and i + 1 == nb // 2)) else 1; w = g * bw
                    if w < 3.0 or GF < 3.9: rect.append((x0, x0 + w, 0, GF)); i += g; continue
                    c = x0 + w / 2; s = (w - .7) / 5.0; hw = 2.5 * s; rect += [(x0, c - hw, 0, GF), (c + hw, x0 + w, 0, GF), (c - hw, c + hw, 3.05, GF)]; put(at(c, .0), int(r.choice(SO)) if r.random() < opensh else int(r.choice(SC)), a, (s, 1, 1)); i += g
            else: rect.append((0, Lw, 0, GF))
            rect.append((0, Lw, GF + nf * fh, z1)); q = np.array([t for t in rect if t[1] - t[0] > .004 and t[3] - t[2] > .004]); m = len(q); A = p0 + np.outer(q[:, 0], d); B = p0 + np.outer(q[:, 1], d); V = np.stack([np.c_[A, q[:, 2]], np.c_[B, q[:, 2]], np.c_[B, q[:, 3]], np.c_[A, q[:, 3]]], 1).reshape(-1, 3); uv = np.stack([q[:, [0, 2]], q[:, [1, 2]], q[:, [1, 3]], q[:, [0, 3]]], 1); wall.add((V, np.arange(4 * m).reshape(-1, 4)), 0, uv=uv, bid=rs[b])
            # mouldings swept along the wall: (z, projection) profiles
            def mould(prof, x0=0.0, x1=None, m_=0): x1 = Lw if x1 is None else x1; pr = np.array(prof, float); aa = p0 + d * x0; bb = p0 + d * x1; V_ = np.r_[np.c_[aa + np.outer(pr[:, 1], n), pr[:, 0]], np.c_[bb + np.outer(pr[:, 1], n), pr[:, 0]]]; k_ = len(pr); trim.add((V_, [np.array([[j, j + k_, j + k_ + 1, j + 1] for j in range(k_ - 1)]), np.arange(k_)[None], np.arange(k_)[::-1][None] + k_]), m_)
            mould([(GF - .30, 0), (GF - .28, .16), (GF - .10, .24), (GF - .04, .30), (GF + .04, .30), (GF + .05, 0)])
            if st == 'old':
                [mould([(GF + f * fh - .08, 0), (GF + f * fh - .07, .07), (GF + f * fh + .05, .07), (GF + f * fh + .06, 0)]) for f in range(1, nf)]; z = z1 - .95; mould([(z - .75, 0), (z - .72, .10), (z - .45, .13), (z - .30, .34), (z - .10, .52), (z + .02, .62), (z + .12, .62), (z + .14, 0)])
                for x in np.arange(.4, Lw - .2, .62): trim.add(box(.16, .34, .30), 0, T(*(p0 + d * x + n * .22), z - .50) @ R('z', a))
                mould([(z1 - .02, -.06), (z1 - .02, .10), (z1 + .10, .10), (z1 + .10, -.16)])
                for x0 in (0.0, Lw - .5): mould([(0, .0), (0, .09), (z - .72, .09), (z - .72, 0)], x0, x0 + .5)
            else: mould([(z1 - .1, 0), (z1 - .1, .12), (z1 + .06, .12), (z1 + .06, -.2)])
    wall.obj('Hero Walls', [m_wall()], C); trim.obj('Hero Trim', [m_stone()], C); scatter('Facade Modules', L, pos, np.array(idx), rot=np.c_[np.zeros(len(yaw)), np.zeros(len(yaw)), yaw], scale=np.array(scl), coll_=C, rnd=np.array(rnd)); print('facades: walls', wall.faces, 'trim', trim.faces, 'instances', len(pos), 'windows', nw, 'library', len(names), flush=True)


if __name__ == '__main__':
    reset(); C = coll('FACADES'); build(C); import city; city.sky(bpy.context.scene)
    p = fp.uv(150, -2); g = MB(); g.add((np.array([[*fp.uv(-400, -100), 0], [*fp.uv(700, -100), 0], [*fp.uv(700, 100), 0], [*fp.uv(-400, 100), 0]])[::-1], np.array([[0, 1, 2, 3]]))); g.obj('tmpground', [mat('tmpg', color=(.09, .09, .09), rough=.25)])
    for u in np.arange(60, 560, 24):
        for v in (-12, 9): light('L', 'POINT', (*fp.uv(u, v), 8.5), 2600, kelvin(2700), .25, C)
    save(f'{CACHE}/facades.blend')
