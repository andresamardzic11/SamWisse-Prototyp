"""Nobody in the film is a statue: whoever stands or sits talks, takes pictures, looks around, drinks, waves or dances in an endless loop.

A loop is KEYS poses of one person, stored as points in a table mesh. Geometry nodes blend them smoothly for the current time, so motion blur is right too.
python alive.py   renders nothing, it saves a test scene with all loops in a row (cache/alive.blend)."""
import math
import numpy as np, bpy
from kit import *
import people as P

pi = math.pi; T_LOOP = 8.0; KEYS = 24
s_ = lambda ph, k=1, f=0.0: math.sin(2 * pi * (k * ph + f))                     # k whole swings per loop
mixv = lambda a, b, w: a + (b - a) * w


def bump(ph, a, b, r=.07):
    """0 -> 1 -> 0, up at phase a, down at phase b, soft edges, works across the end of the loop"""
    d = (ph - a) % 1.0; L = (b - a) % 1.0; e = lambda x: (lambda q: q * q * (3 - 2 * q))(min(max(x / r, 0), 1)); return e(d) if d < L else 1 - e(d - L)


FEET = ((.105, -.030, 9), (-.105, .035, -14))      # where the feet of somebody who stands are: (x, y, turned out by)


def body(ph, sway=1.0, look=(0, 25), nod=0.0, f=0.0, base=P.LEGS, feet=FEET):
    """weight goes from one leg to the other while the feet stay on the ground, chest breathes, head looks around"""
    a = {k: v for k, v in base.items() if 'Leg' not in k and 'Foot' not in k}; q = s_(ph, 1, f); w = s_(ph, 2, f + .2); h = a.get('Hips', (0, 0, 0)); sp = a.get('Spine', (0, 0, 0)); a['_feet'] = feet; a['_shift'] = (-.036 * q * sway, .006 * w)
    a['Hips'] = (h[0], 3.4 * q * sway, h[2] + 5 * w * sway); a['Spine'] = (sp[0] + .8 * w, -3.9 * q * sway, sp[2] - 3 * w * sway); a['Spine1'] = (1.0 * s_(ph, 2, f), 0, 4 * q * sway)
    a['Neck'] = (0, 0, .3 * (look[0] + look[1] * s_(ph, 1, f + .1))); a['Head'] = (-2 + nod * s_(ph, 5, f), 1.5 * q, .7 * (look[0] + look[1] * s_(ph, 1, f + .13) + 6 * w)); return a


def gest(sg, ph, on, up=(16, 10), fore=(82, -8), k=5, f=0.0, big=1.0):
    """a hand that talks: hangs down while on = 0, swings to the rhythm of the words while on = 1"""
    b, c = s_(ph, k, f), s_(ph, k - 2, f + .3); u = (mixv(0, up[0] + 9 * b * big, on), mixv(7, up[1] + 5 * c * big, on)); return P.arm(sg, u, (mixv(16, fore[0] + 22 * b * big, on), mixv(-4, fore[1] + 20 * c * big, on)))


def hang(sg, ph, f=0.0): return P.arm(sg, (2.5 * s_(ph, 2, f), 7), (17 + 4 * s_(ph, 2, f - .08), -5))
def pocket(sg, ph): return P.arm(sg, (-14 + 2 * s_(ph, 2), 20), (26, -16 + 2 * s_(ph, 3)))


# ---------------------------------------------------------------------------------------------------- standing
def idle(ph):      # looks at the watch now and then
    a = body(ph, 1.2, (0, 38)); w = bump(ph, .56, .80); a.update(hang(-1, ph)); a.update(P.arm(1, (mixv(0, 24, w), 8), (mixv(17, 104, w), mixv(-5, -48, w)))); h = a['Head']; a['Head'] = (mixv(h[0], 20, w), h[1], mixv(h[2], 14, w)); return a


def talk(ph, f=0.0, big=1.0, side=14):
    a = body(ph, 1.0, (side, 12), 5, f); a.update(gest(-1, ph, .25 + .75 * bump(ph, .02, .62), f=f, big=big)); a.update(gest(1, ph, bump(ph, .30, .86), k=4, f=f + .4, big=big)); return a


def listen(ph): a = body(ph, 1.3, (-14, 10), 6); a.update(pocket(1, ph)); a.update(pocket(-1, ph)); a['Head'] = (a['Head'][0] - 7 * bump(ph, .4, .62), a['Head'][1] + 5 * bump(ph, .4, .62), a['Head'][2]); return a


def phone(ph, f=0.0):
    w = bump(ph, .60 + f, .84 + f); a = body(ph, 1.0, (0, 6)); a.update(hang(1, ph)); a.update(P.arm(-1, (18 - 6 * w, 8), (116 - 22 * w + 2.5 * s_(ph, 7), -26 + 3 * s_(ph, 4)))); a['Neck'] = (12 * (1 - w), 0, 14 * w * s_(ph, 2)); a['Head'] = (18 * (1 - w) - 3 * w, 0, 4 + 34 * w * s_(ph, 2, .1)); return a


def photo(ph, f=0.0, twist=0.0):
    w = bump(ph, .08 + f, .66 + f, .09); a = body(ph, .8, (0, 10 * (1 - w))); a['Hips'] = (a['Hips'][0], a['Hips'][1], a['Hips'][2] + twist * s_(ph, 1))
    for sg in (1, -1): a.update(P.arm(sg, (mixv(20, 66 + 3 * s_(ph, 3), w), mixv(12, 6, w)), (mixv(88, 121 + 2 * s_(ph, 4), w), mixv(-34, -16, w))))
    a['Neck'] = (mixv(11, -6, w), 0, 0); a['Head'] = (mixv(19 + 3 * s_(ph, 4), -12 + 2 * s_(ph, 3), w), 0, 4 * s_(ph, 2) * w); return a


def wide(ph):      # hands on the hips, turns to look at everything
    a = body(ph, 1.2, (0, 44), base={}, feet=((.185, -.01, 14), (-.185, .02, -16))); a['Spine1'] = (0, 0, 14 * s_(ph, 1, .06)); on = bump(ph, .70, .92); a.update(P.arm(1, (-8, 46), (18, -46))); a.update(P.arm(-1, (mixv(-8, 70, on), mixv(46, 24, on)), (mixv(18, 84 + 6 * s_(ph, 6), on), mixv(-46, 14, on)))); return a


def call(ph):      # telephone at the ear, the free hand explains
    a = body(ph, 1.5, (0, 26), 3); a.update(P.arm(-1, (34, 26), (152, -40))); a.update(gest(1, ph, bump(ph, .12, .74), big=1.2)); a['Head'] = (a['Head'][0], -7, a['Head'][2]); return a


def point(ph):
    w = bump(ph, .06, .50, .06); a = body(ph, 1.0, (0, 10)); a.update(hang(1, ph)); a.update(P.arm(-1, (mixv(10, 84 + 3 * s_(ph, 5), w), mixv(8, 18, w)), (mixv(60 + 16 * s_(ph, 5), 92, w), mixv(-10, 12, w)))); a['Head'] = (mixv(0, -14, w), 0, mixv(30 + 8 * s_(ph, 3), -18, w)); return a


def up(ph, f=0.0):  # looks up at the facade, shades the eyes from the floodlights
    w = bump(ph, .58 + f, .88 + f); a = body(ph, 1.0, (0, 30)); a.update(hang(1, ph)); a.update(P.arm(-1, (mixv(2, 74, w), mixv(7, 30, w)), (mixv(18, 150, w), mixv(-4, -52, w)))); a['Neck'] = (-12, 0, a['Neck'][2]); a['Head'] = (-22 + 7 * s_(ph, 2), 0, a['Head'][2]); a['Spine1'] = (-5, 0, 6 * s_(ph, 1)); return a


def hold(ph):      # one hand on the rail of the train, sways with the car
    a = body(ph, 1.6, (0, 24)); a.update(P.arm(1, (128 + 3 * s_(ph, 2), 12), (172, 4))); a.update(hang(-1, ph)); a['Head'] = (6 + 4 * s_(ph, 2), 0, a['Head'][2]); return a


def wave(ph):
    w = bump(ph, .05, .60, .06); a = body(ph, 1.3, (0, 10)); a.update(hang(1, ph)); q = s_(ph, 7); a.update(P.arm(-1, (mixv(0, 60, w), mixv(7, 66, w)), (mixv(17, 160, w), mixv(-4, 16 + 30 * q, w)))); a['Hips'] = (a['Hips'][0], a['Hips'][1] + 2 * q * w, a['Hips'][2]); return a


def clap(ph):
    q = .5 + .5 * s_(ph, 8, .25 * 0); a = body(ph, 1.6, (0, 14), 4)
    for sg in (1, -1): a.update(P.arm(sg, (30, 16), (96, -58 + 26 * q)))
    return a


def cheers(ph):    # a drink in the hand, a sip, a laugh
    w = bump(ph, .16, .34, .07); l = bump(ph, .52, .78); a = body(ph, 1.3, (10, 14), 3); a.update(gest(1, ph, l * .9, k=6)); a.update(P.arm(-1, (mixv(16, 38, w), mixv(9, 20, w)), (mixv(94 + 4 * s_(ph, 3), 146, w), mixv(-12, -52, w)))); a['Head'] = (mixv(a['Head'][0], -14, w) - 9 * l, a['Head'][1] + 4 * l, a['Head'][2] * (1 - w)); a['Spine1'] = (-4 * w - 4 * l, 0, 0); return a


def dance(ph, f=0.0, arms=1.0):
    """steps from side to side on the beat (120 per minute)"""
    q, r = s_(ph, 8, f), s_(ph, 4, f); a = {'Hips': (3, 7 * r, 11 * q), 'Spine': (2, -9 * r, -8 * q), 'Spine1': (0, 4 * r, 12 * r), 'Neck': (2 * q, 0, -5 * r), 'Head': (4 + 7 * q, 4 * r, 16 * s_(ph, 1, f))}
    for n, sg in (('Left', 1), ('Right', -1)): lift = max(0, sg * r); a[n + 'UpLeg'] = (-10 - 26 * lift, -sg * 7, 0); a[n + 'Leg'] = (16 + 46 * lift, 0, 0); a[n + 'Foot'] = (-6 + 10 * lift, 0, sg * 8)
    u = bump(ph, .35, .85, .08) * arms
    for sg in (1, -1): a.update(P.arm(sg, (mixv(26 + 16 * sg * r, 60, u), mixv(24 + 10 * q, 76 + 8 * r, u)), (mixv(96 + 26 * sg * r, 164, u), mixv(-14 + 12 * q, 14 * sg * q, u))))
    return a


# ---------------------------------------------------------------------------------------------------- sitting (the hips stay on the chair)
def chair(name, ph, look, nod=2.0, lean=2.0):
    a = dict(P.POSES[name]); sp = a.get('Spine', (0, 0, 0)); h = a.get('Head', (0, 0, 0)); a['Spine'] = (sp[0] + lean * s_(ph, 1), sp[1] + 1.8 * s_(ph, 1, .2), sp[2] + 4 * s_(ph, 1, .3)); a['Head'] = (h[0] + nod * s_(ph, 5), h[1] + 2 * s_(ph, 2), look[0] + look[1] * s_(ph, 1, .1)); return a


def sit(ph): a = chair('sit', ph, (6, 34)); a.update(gest(-1, ph, bump(ph, .55, .82), up=(24, 10), fore=(92, -10))) if bump(ph, .55, .82) > 0 else None; return a
def sittalk(ph, f=0.0): a = chair('sittalk', ph, (18, 10), 5, 4); a.update(P.arm(-1, (32 + 9 * s_(ph, 4, f), 16 + 5 * s_(ph, 3)), (104 + 22 * s_(ph, 5, f), 14 + 22 * s_(ph, 3, f)))); a.update(P.arm(1, (26 + 7 * s_(ph, 5, f + .4), 9), (80 + 18 * s_(ph, 4, f + .5), -18 + 14 * s_(ph, 3, .2)))); return a


def sitdrink(ph):
    w = bump(ph, .22, .42, .07); a = chair('sitback', ph, (-18, 14), 3, 2); a.update(P.arm(-1, (mixv(30, 40, w), mixv(10, 20, w)), (mixv(92 + 6 * s_(ph, 3), 148, w), mixv(-14, -50, w)))); h = a['Head']; a['Head'] = (mixv(h[0], -14, w), h[1], mixv(h[2], 0, w)); l = bump(ph, .58, .84); a['Spine1'] = (-7 * l, 0, -8 * (1 - l)); return a


def sitphone(ph):
    w = bump(ph, .62, .86); a = chair('sitphone', ph, (0, 6), 1, 1.5); a.update(P.arm(-1, (24, 8), (104 + 2.5 * s_(ph, 7), -24 + 3 * s_(ph, 5)))); a['Neck'] = (14 * (1 - w), 0, 0); a['Head'] = (18 * (1 - w) - 2 * w, 0, 40 * w * s_(ph, 2)); return a


# who does what: (walker number, loop, thing in the hand). The first 16 keep the numbers of the poses they replace
STAND = [(0, idle), (1, talk), (2, listen), (3, phone, 'phone'), (4, lambda p: idle((p + .37) % 1)), (5, photo, 'phone'), (6, wide), (7, lambda p: talk(p, .3, 1.3, 10)), (9, call, 'phone'), (10, point), (11, up), (12, lambda p: photo(p, .3, 8), 'phone'), (13, lambda p: talk(p, .6, 1.1, 18)), (14, lambda p: up(p, .2)), (8, lambda p: body(p, 1.4, (0, 34)) | hang(1, p) | hang(-1, p, .4)), (15, hold),
         (10, wave), (5, clap), (13, cheers, 'cup'), (6, lambda p: dance(p)), (14, lambda p: dance(p, .5, .6)), (0, clap)]
SIT = [(0, sit), (1, sittalk), (2, sitdrink, 'cup'), (3, sitphone, 'phone'), (4, lambda p: sit((p + .4) % 1)), (11, sitdrink, 'cup'), (15, sitphone, 'phone'), (10, sittalk), (5, lambda p: sittalk(p, .35)), (8, sit), (14, lambda p: sitdrink((p + .5) % 1), 'cup'), (13, lambda p: sittalk(p, .7)), (12, lambda p: sitphone((p + .4) % 1), 'phone'), (7, lambda p: sit((p + .7) % 1))]
NS, NC = len(STAND), len(SIT); VAR = 3                  # each loop exists VAR times with a different start, so neighbours are never in step


def loop_group():
    g = bpy.data.node_groups.get('Loop')
    if g: return g
    g = bpy.data.node_groups.new('Loop', 'GeometryNodeTree'); I = lambda n, t: g.interface.new_socket(n, in_out='INPUT', socket_type=t); I('Geometry', 'NodeSocketGeometry'); I('Table', 'NodeSocketObject'); I('Verts', 'NodeSocketInt'); I('Start', 'NodeSocketFloat'); g.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    nt = NT(g); gi = nt.node('NodeGroupInput'); go = nt.node('NodeGroupOutput'); oi = nt.node('GeometryNodeObjectInfo'); nt.L.new(gi.outputs['Table'], oi.inputs[0]); t = nt.node('GeometryNodeInputSceneTime').outputs['Seconds']; f = nt.mul(nt.fract(nt.add(nt.div(nt.sub(t, 1 / 24), T_LOOP), gi.outputs['Start'])), float(KEYS)); k = nt.floor(f); u = nt.sub(f, k); u2 = nt.mul(u, u); u3 = nt.mul(u2, u)
    poly = lambda a, b, c, d: nt.add(nt.add(a, nt.mul(u, b)), nt.add(nt.mul(u2, c), nt.mul(u3, d))); W = [poly(0, -.5, 1.0, -.5), poly(1.0, 0, -2.5, 1.5), poly(0, .5, 2.0, -1.5), poly(0, 0, -.5, .5)]; ix = nt.node('GeometryNodeInputIndex').outputs[0]; pos = nt.node('GeometryNodeInputPosition').outputs[0]; acc = None      # smooth curve through the poses
    for j, w in enumerate(W):
        kk = nt.math('FLOORED_MODULO', nt.add(k, j - 1.0), float(KEYS)); sm = nt.node('GeometryNodeSampleIndex', data_type='FLOAT_VECTOR', domain='POINT'); nt.L.new(oi.outputs['Geometry'], sm.inputs['Geometry']); nt.L.new(pos, sm.inputs['Value']); nt.L.new(nt.add(nt.mul(kk, gi.outputs['Verts']), ix), sm.inputs['Index']); q = nt.vmath('SCALE', sm.outputs[0], scale=w); acc = q if acc is None else nt.vmath('ADD', acc, q)
    sp = nt.node('GeometryNodeSetPosition'); nt.L.new(gi.outputs['Geometry'], sp.inputs['Geometry']); nt.L.new(acc, sp.inputs['Position']); nt.L.new(sp.outputs[0], go.inputs[0]); return g


def give_input(md, name, value):
    it = next(s for s in md.node_group.interface.items_tree if s.name == name and s.in_out == 'INPUT'); getattr(md.properties.inputs, it.identifier).value = value


def loops(lib, tabs, tag, char, fn, var, hips=False):
    """one person, KEYS poses -> VAR objects in the library that move by themselves"""
    V = []; ms = bpy.data.materials; first = None
    for k in range(KEYS): V.append(char.points(fn(k / KEYS))); first = first or (char.pose(fn(0.0)), char.joint('Hips').copy())
    V = np.array(V, np.float32); n = V.shape[1]; tab = bpy.data.objects.new('Loop ' + tag, points_mesh('Loop ' + tag, V.reshape(-1, 3), id=np.zeros(1, np.int32) if False else np.arange(KEYS * n))); tab.data.attributes.remove(tab.data.attributes['id']); tabs.objects.link(tab); g = loop_group(); me = P.slim(first[0].mesh(tag, P_MATS[0]))
    for v in range(VAR):
        o = bpy.data.objects.new(f'{v}_{tag}', me); lib.objects.link(o); md = o.modifiers.new('loop', 'NODES'); md.node_group = g; give_input(md, 'Table', tab); give_input(md, 'Verts', n); give_input(md, 'Start', v / VAR + .13 * var)
        if hips: o['hip'] = [float(x) for x in first[1]]


P_MATS = [None]


def library(chars, ms):
    """-> (standing, sitting) collections. Object number = loop + variant * NS (or NC)"""
    P_MATS[0] = ms; St, Si, tabs = lib_coll('LIB standing'), lib_coll('LIB sitting'), lib_coll('LIB loops'); extra = {}
    def who(i, thing=None): r = chars[i].r; return chars[i] if thing is None and 'shopping' not in r.get('acc', ()) else P.Char({**r, 'acc': tuple(a for a in r.get('acc', ()) if a not in ('phone', 'cup', 'shopping')) + ((thing,) if thing else ())})      # hands free, or with the thing that this loop needs
    for j, (i, fn, *t) in enumerate(STAND): loops(St, tabs, f's{j:02d}', who(i, *t), fn, j)
    for j, (i, fn, *t) in enumerate(SIT): loops(Si, tabs, f'c{j:02d}', who(i, *t), fn, j, True)
    return St, Si


def pick(idx, n, seed): r = np.random.default_rng(seed); idx = np.asarray(idx, int); return idx + n * r.integers(0, VAR, len(idx))


if __name__ == '__main__':
    import time, city, sys; reset(); t = time.time(); ms = P.mats(); chars = [P.Char(r) for r in P.WALKERS]; print('characters', round(time.time() - t, 1), 's', flush=True); St, Si = library(chars, ms); print('loops', round(time.time() - t, 1), 's', flush=True); C = coll('TEST')
    scatter('Stand', St, [((i % 11) * 1.15 - 5.75, (i // 11) * 2.4, 0) for i in range(NS)], np.arange(NS), 0.0, 1.0, C, rnd=np.linspace(.03, .97, NS)); hp = [np.array(o['hip']) for o in sorted(Si.objects, key=lambda x: x.name)]; scatter('Sit', Si, [(i * 1.15 - 5.2 - hp[i][0], -2.0 - hp[i][1], .5 - hp[i][2]) for i in range(NC)], np.arange(NC), 0.0, 1.0, C, rnd=np.linspace(.01, .9, NC))
    g = MB(); g.add(box(60, 60, .1, (0, 0, -.05)), 0); g.obj('g', [mat('Test Ground', color=(.12, .12, .12), rough=.5)], C); light('k', 'AREA', (-4, -7, 6), 900, (1, .82, .62), 2.5, C, (.85, 0, -.5)); light('f', 'AREA', (7, -5, 4), 350, (.6, .75, 1), 3, C, (.95, 0, .95)); city.sky(bpy.context.scene); save(f'{CACHE}/alive.blend'); print('saved', round(time.time() - t, 1), 's')
