"""Shared materials."""
import math
import numpy as np
import bpy
from kit import *
import rasters

WIN = {'inner': rasters.INNER, 'outer': rasters.OUTER}


def img(name, cs='sRGB'):
    im = bpy.data.images.get(name) or bpy.data.images.load(f'{CACHE}/{name}'); im.colorspace_settings.name = cs; return im


def map_sample(nt, kind, pos):
    """Sample the top-down map (ground/light) at world position `pos`; the sharp inner map wins inside its window."""
    p = nt.sep(pos); cols = []
    for w in ('outer', 'inner'):
        x0, y0, x1, y1, _ = WIN[w]
        uv = nt.xyz(nt.div(nt.sub(p[0], x0), x1 - x0), nt.div(nt.sub(p[1], y0), y1 - y0))
        cols.append((nt.image(img(f'{kind}_{w}.png'), uv).outputs[0], (x0, y0, x1, y1)))
    x0, y0, x1, y1 = cols[1][1]; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    dx = nt.math('ABSOLUTE', nt.sub(p[0], cx)); dy = nt.math('ABSOLUTE', nt.sub(p[1], cy))
    f = nt.mul(nt.maprange(dx, (x1 - x0) / 2 - 60, (x1 - x0) / 2 - 5, 1, 0), nt.maprange(dy, (y1 - y0) / 2 - 60, (y1 - y0) / 2 - 5, 1, 0))
    return nt.mix(f, cols[0][0], cols[1][0])


def fog_group():
    """Cheap aerial perspective: camera rays fade into city haze with distance. Costs no samples, unlike a volume."""
    g = bpy.data.node_groups.get('BCN Fog')
    if g: return g
    g = bpy.data.node_groups.new('BCN Fog', 'ShaderNodeTree')
    g.interface.new_socket('Shader', in_out='INPUT', socket_type='NodeSocketShader')
    d = g.interface.new_socket('Density', in_out='INPUT', socket_type='NodeSocketFloat'); d.default_value = 1.0
    g.interface.new_socket('Shader', in_out='OUTPUT', socket_type='NodeSocketShader')
    nt = NT(g); gi = nt.node('NodeGroupInput'); go = nt.node('NodeGroupOutput')
    lp = nt.node('ShaderNodeLightPath'); cam = nt.node('ShaderNodeCameraData'); geo = nt.node('ShaderNodeNewGeometry')
    z = nt.math('MAXIMUM', nt.sep(geo.outputs['Position'])[2], 0.0); D = cam.outputs['View Distance']; dz = nt.mul(nt.sep(geo.outputs['Incoming'])[2], D)     # height of the camera above the point
    # haze is thicker near the ground: exact mean density along the line of sight for two layers, so the city stays clear when it is seen from high above
    dz = nt.mixf(nt.lt(nt.math('ABSOLUTE', dz), 2.0), dz, 2.0); zc = nt.math('MAXIMUM', nt.add(z, dz), 0.0); dz = nt.sub(zc, z); dz = nt.mixf(nt.lt(nt.math('ABSOLUTE', dz), 1.0), dz, 1.0); zc = nt.add(z, dz)
    mean = lambda H: nt.mul(nt.div(nt.sub(nt.math('EXPONENT', nt.mul(z, -1 / H)), nt.math('EXPONENT', nt.mul(zc, -1 / H))), dz), H)
    dens = nt.mul(nt.mul(mean(260.0), 0.00020), gi.outputs[1]); high = nt.maprange(zc, 250.0, 1500.0, 1.0, .28, 'SMOOTHSTEP')      # from high up the air must not hide the streets
    f = nt.inv(nt.math('EXPONENT', nt.mul(nt.mul(nt.mul(D, high), nt.add(dens, nt.mul(mean(2200.0), 0.000035))), -1.0)))
    f = nt.mul(f, lp.outputs['Is Camera Ray'])
    hc = nt.mix(nt.maprange(z, 0, 420), (0.060, 0.042, 0.034), (0.016, 0.019, 0.034))
    nt.L.new(nt.mixsh(f, gi.outputs[0], nt.emission(hc, 1.0)), go.inputs[0])
    return g


def add_fog(skip=()):
    """Insert the haze group in front of every material output."""
    g = fog_group()
    for m in bpy.data.materials:
        if not m.node_tree or m.name in skip or m.get('nofog'): continue
        for o in [n for n in m.node_tree.nodes if n.type == 'OUTPUT_MATERIAL']:
            l = o.inputs['Surface'].links
            if not l or (l[0].from_node.type == 'GROUP' and l[0].from_node.node_tree == g): continue
            s = l[0].from_socket; n = m.node_tree.nodes.new('ShaderNodeGroup'); n.node_tree = g; n.inputs['Density'].default_value = 1.0
            m.node_tree.links.new(s, n.inputs[0]); m.node_tree.links.new(n.outputs[0], o.inputs['Surface'])


FACADE = [(0.52, 0.40, 0.25), (0.60, 0.50, 0.36), (0.48, 0.34, 0.24), (0.62, 0.56, 0.46), (0.42, 0.30, 0.22), (0.55, 0.42, 0.33), (0.50, 0.46, 0.40), (0.64, 0.52, 0.34), (0.40, 0.36, 0.32), (0.58, 0.44, 0.38)]


def facade_ramp(nt, f):
    return nt.ramp(f, [(i / len(FACADE), c) for i, c in enumerate(FACADE)], 'CONSTANT')


def city_wall(nt):
    """Every generic building: rows of windows from UVs in metres, individually lit; street light from the baked map."""
    uv = nt.sep(nt.node('ShaderNodeUVMap', uv_map='UVMap').outputs[0]); u, v = uv[0], uv[1]
    bid = nt.attr('bid'); bh = nt.attr('bh'); typ = nt.attr('typ')
    r = nt.sep(nt.white(None, 'Color', '1D', w=nt.mul(bid, 971.3))); q = nt.sep(nt.white(None, 'Color', '1D', w=nt.add(nt.mul(bid, 1313.7), 5.1)))
    office = nt.math('COMPARE', typ, 1.0, 0.1); indus = nt.gt(typ, 1.5)
    bw = nt.add(nt.mul(r[0], 1.2), 2.5); fh = 3.15; gf = 4.3
    ub = nt.div(u, bw); y = nt.div(nt.sub(v, gf), fh); cx = nt.floor(ub); fx = nt.fract(ub); cy = nt.floor(y); fy = nt.fract(y)
    ww = nt.mixf(office, nt.add(nt.mul(r[1], .07), .17), .43)
    inx = nt.lt(nt.math('ABSOLUTE', nt.sub(fx, .5)), ww); iny = nt.mul(nt.gt(fy, nt.mixf(office, .05, .22)), nt.lt(fy, nt.mixf(office, .76, .9)))
    up = nt.mul(nt.gt(y, 0.0), nt.lt(v, nt.sub(bh, 1.5))); win = nt.mul(nt.mul(inx, iny), up)
    cr = nt.sep(nt.white(nt.xyz(nt.add(cx, nt.mul(bid, 713.0)), cy, nt.mul(bid, 391.0)), 'Color'))
    lp = nt.mul(nt.add(nt.mul(r[2], .26), .13), nt.sub(1.0, nt.mul(indus, .7))); lit = nt.lt(cr[0], lp)
    warm = nt.mix(nt.maprange(cr[1], .0, .8), (1.0, .46, .15), (1.0, .72, .40)); wc = nt.mix(nt.gt(cr[1], .80), warm, (.86, .93, 1.0)); wc = nt.mix(nt.gt(cr[1], .955), wc, (.25, .45, 1.0))
    curt = nt.add(nt.mul(nt.math('SINE', nt.mul(u, 41.0)), .16), .84); grad = nt.add(nt.mul(fy, .7), .45)
    wb = nt.mul(nt.mul(nt.add(nt.mul(nt.math('POWER', cr[2], 2.2), 1.9), .28), grad), curt)
    wem = nt.mul(nt.mul(win, lit), wb)
    # shops on the ground floor
    sc = nt.div(u, 5.4); scx = nt.floor(sc); sfx = nt.fract(sc); sr = nt.sep(nt.white(nt.xyz(scx, nt.mul(bid, 577.0), 3.0), 'Color'))
    shop = nt.mul(nt.mul(nt.lt(nt.math('ABSOLUTE', nt.sub(sfx, .5)), .42), nt.mul(nt.gt(v, .35), nt.lt(v, 3.1))), nt.mul(nt.lt(sr[0], .34), nt.attr('shop')))
    sign = nt.mul(nt.mul(nt.lt(nt.math('ABSOLUTE', nt.sub(sfx, .5)), .42), nt.mul(nt.gt(v, 3.25), nt.lt(v, 3.8))), nt.mul(nt.lt(sr[0], .26), nt.attr('shop')))
    hue = nt.node('ShaderNodeCombineColor', mode='HSV'); nt.put(hue.inputs[0], sr[1]); nt.put(hue.inputs[1], .75); nt.put(hue.inputs[2], 1.0)
    shc = nt.mix(sr[1], (1.0, .70, .40), (.95, .97, 1.0)); shb = nt.add(nt.mul(sr[2], 2.6), .8)
    # wall
    geo = nt.node('ShaderNodeNewGeometry'); pos = geo.outputs['Position']; N = geo.outputs['True Normal']
    base = nt.mix(nt.noise(pos, .35, 3), facade_ramp(nt, q[0]), (.30, .26, .22), 'MULTIPLY'); base = nt.mix(.55, base, facade_ramp(nt, q[0]))
    slab = nt.mul(nt.lt(fy, .045), up); base = nt.mix(nt.mul(slab, .6), base, (.12, .10, .09)); base = nt.mix(office, base, (.10, .12, .14)); base = nt.mix(nt.mul(win, .92), base, (.012, .014, .018))
    E = map_sample(nt, 'light', nt.vmath('ADD', pos, nt.vmath('SCALE', N, scale=4.5)))
    fall = nt.mul(nt.add(nt.mul(nt.math('EXPONENT', nt.mul(nt.math('MAXIMUM', nt.sub(v, 7.0), 0.0), -.12)), .85), .04), rasters.LIGHT_MAX / math.pi)
    wl = nt.mix(1.0, base, nt.vmath('SCALE', E, scale=fall), 'MULTIPLY', False)
    e = nt.mix(1.0, wl, nt.vmath('SCALE', wc, scale=nt.mul(wem, 1.7)), 'ADD', False); e = nt.mix(1.0, e, nt.vmath('SCALE', shc, scale=nt.mul(shop, shb)), 'ADD', False)
    e = nt.mix(1.0, e, nt.vmath('SCALE', hue.outputs[0], scale=nt.mul(sign, 1.6)), 'ADD', False)
    e = nt.vmath('SCALE', e, scale=nt.inv(nt.node('ShaderNodeNewGeometry').outputs['Backfacing']))
    return nt.bsdf(base, nt.mixf(win, .85, .12), emit=e, estr=1.0, spec=nt.mixf(win, .15, .6))


def city_roof(nt):
    bid = nt.attr('bid'); q = nt.white(None, 'Color', '1D', w=nt.mul(bid, 777.7)); s = nt.sep(q); pos = nt.node('ShaderNodeNewGeometry').outputs['Position']
    c = nt.ramp(s[0], [(0, (.26, .115, .07)), (.30, (.33, .17, .11)), (.52, (.30, .27, .24)), (.72, (.17, .16, .155)), (.86, (.40, .37, .33))], 'CONSTANT')
    c = nt.mix(.6, c, nt.mix(nt.noise(pos, .5, 4, .6), (.35, .35, .35), (1.15, 1.1, 1.0)), 'MULTIPLY')
    # life on the roof terraces: lit skylights, a lamp beside the stair hut here and there, and the glow of the city on everything
    p = nt.sep(pos); a = math.radians(44.7); x = nt.add(nt.mul(p[0], math.cos(a)), nt.mul(p[1], math.sin(a))); y = nt.sub(nt.mul(p[1], math.cos(a)), nt.mul(p[0], math.sin(a))); v = nt.xyz(x, y, 0)
    vo = nt.node('ShaderNodeTexVoronoi', voronoi_dimensions='2D'); nt.put(vo.inputs['Vector'], v); vo.inputs['Scale'].default_value = 1 / 8.5; r = nt.sep(vo.outputs['Color']); d = nt.vmath('SUBTRACT', v, vo.outputs['Position']); o = nt.sep(d); ab = lambda k: nt.math('ABSOLUTE', o[k])
    sky = nt.mul(nt.mul(nt.lt(ab(0), nt.add(nt.mul(r[2], .8), .35)), nt.lt(ab(1), nt.add(nt.mul(r[1], .9), .35))), nt.lt(r[0], .17)); dd = nt.vmath('DOT_PRODUCT', d, d); lamp = nt.mul(nt.math('EXPONENT', nt.mul(dd, -.16)), nt.gt(r[0], .90))
    near = nt.maprange(nt.node('ShaderNodeCameraData').outputs['View Distance'], 700, 1600, 1, 0); sc = nt.mix(nt.gt(r[1], .78), nt.mix(r[2], (1.0, .50, .18), (1.0, .74, .44)), (.80, .92, 1.0))
    e = nt.vmath('SCALE', nt.mix(1.0, c, (1.0, .66, .40), 'MULTIPLY'), scale=nt.add(nt.mul(nt.mul(lamp, near), nt.add(nt.mul(r[2], 1.5), .5)), .016)); e = nt.mix(1.0, e, nt.vmath('SCALE', sc, scale=nt.mul(nt.mul(sky, near), nt.add(nt.mul(r[1], 1.3), .35))), 'ADD', False)
    return nt.bsdf(c, .9, spec=.2, emit=e, estr=1.0)


def ground(nt):
    pos = nt.node('ShaderNodeNewGeometry').outputs['Position']; c = map_sample(nt, 'ground', pos); E = map_sample(nt, 'light', pos)
    c = nt.mix(.5, c, nt.mix(nt.noise(pos, .8, 3), (.55, .55, .55), (1.35, 1.35, 1.35)), 'MULTIPLY', False)
    e = nt.mix(1.0, c, nt.vmath('SCALE', E, scale=rasters.LIGHT_MAX / math.pi), 'MULTIPLY', False)
    return nt.bsdf(c, nt.maprange(nt.noise(pos, .06, 3), .35, .65, .35, .75), emit=e, estr=1.0, spec=.35)


def hill(nt):
    pos = nt.node('ShaderNodeNewGeometry').outputs['Position']; E = map_sample(nt, 'light', pos); g = map_sample(nt, 'ground', pos); n = nt.noise(pos, .045, 5, .65)
    c = nt.mix(.6, nt.mix(n, (.010, .016, .008), (.045, .055, .026)), g, 'MULTIPLY'); c = nt.mix(.35, c, g)
    return nt.bsdf(c, .95, emit=nt.mix(1.0, c, nt.vmath('SCALE', E, scale=rasters.LIGHT_MAX / math.pi), 'MULTIPLY', False), spec=.1, normal=nt.bump(nt.noise(pos, .09, 4, .7), .9, 6.0))


def sea(nt):
    """Animated swell: three octaves of moving noise as bump on a dark, slightly rough mirror."""
    pos = nt.node('ShaderNodeNewGeometry').outputs['Position']; t = nt.node('ShaderNodeValue'); t.label = 'seconds'; f = t.outputs[0].driver_add('default_value').driver; f.expression = 'frame/24'
    d = nt.node('ShaderNodeCameraData').outputs['View Distance']; p = nt.sep(pos)
    a = nt.noise(nt.xyz(nt.add(p[0], nt.mul(t, 1.1)), nt.add(nt.mul(p[1], 1.7), nt.mul(t, .7)), nt.mul(t, .35)), .11, 3, .55); b = nt.noise(nt.xyz(nt.sub(p[0], nt.mul(t, .6)), nt.add(p[1], nt.mul(t, .9)), nt.mul(t, .6)), .55, 3, .6)
    h = nt.add(nt.mul(a, 1.5), nt.mul(b, .42)); fade = nt.maprange(d, 200, 3500, 1.0, .38)
    return nt.bsdf((.004, .010, .016), nt.maprange(d, 60, 2500, .06, .16), normal=nt.bump(h, nt.mul(fade, .62), 1.2), spec=.5, ior=1.33)


def lib():
    return dict(wall=mat('City Wall', city_wall), roof=mat('City Roof', city_roof), ground=mat('City Ground', ground), hill=mat('Hills', hill), sea=mat('Sea', sea))


# only these glowing surfaces are sampled as light sources; everything else that glows is simply visible (the real light comes from lamps)
SAMPLED = {'Taillight', 'Shop Panel', 'Metro Light', 'Tunnel Lamp', 'Cabin Light', 'Ad Panel', 'Metro Red', 'Neon Green'}


def limit_light_sampling():
    """The haze group contains an emission, so without this Cycles would treat every triangle of the city as a lamp."""
    for m in bpy.data.materials:
        m.cycles.emission_sampling = 'AUTO' if m.name in SAMPLED else 'NONE'
