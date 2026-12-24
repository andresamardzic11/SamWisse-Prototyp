"""The shooting star the camera hunts: a burning core, a glow, a tail and glitter that hangs in the air, and a real light that falls on people, cars and walls.
Its way is computed in camera.py (star_at); it follows the camera path, so a new flight needs no work here."""
import math
import numpy as np, bpy
from kit import *
import camera

T0, T1 = .30, camera.T_SUNRISE + .5; TAIL, GLITTER = .62, 1.7        # seconds the tail and the glitter glow
ICE, GOLD = (.62, .84, 1.0), (1.0, .60, .20)


def clock(nt):
    """film time in seconds inside a material"""
    v = nt.node('ShaderNodeValue'); v.name = 'Now'; return v.outputs[0]


def tick(m): camera.key(m.node_tree, 'nodes["Now"].outputs[0].default_value', np.array([[0.0], [(camera.FRAMES - 1) / camera.FPS]]), np.array([1, camera.FRAMES], np.float32), single=True); m['nofog'] = 1; m.cycles.emission_sampling = 'NONE'; return m


def near_fade(nt, a, b): return nt.maprange(nt.node('ShaderNodeCameraData').outputs['View Distance'], a, b, 0, 1, 'SMOOTHSTEP')


def tail_material():
    def sh(nt):
        age = nt.sub(clock(nt), nt.attr('tau')); q = nt.math('MAXIMUM', nt.div(age, TAIL), 0.0); on = nt.mul(nt.gt(age, 0.0), nt.maprange(q, .35, 1.0, 1, 0, 'SMOOTHSTEP')); f = nt.math('POWER', nt.inv(nt.node('ShaderNodeLayerWeight', ).outputs['Facing']), 1.7); e = nt.mul(nt.mul(nt.mul(on, f), nt.math('EXPONENT', nt.mul(q, -3.4))), nt.mul(near_fade(nt, 4.5, 15.0), 17.0)); col = nt.ramp(q, [(0, (.86, .94, 1.0)), (.08, ICE), (.30, (.80, .78, .80)), (.55, (1.0, .66, .30)), (1.0, GOLD)]); return nt.addsh(nt.node('ShaderNodeBsdfTransparent').outputs[0], nt.emission(col, e))
    return tick(mat('Star Tail', sh))


def glitter_material():
    def sh(nt):
        age = nt.sub(clock(nt), nt.attr('tau')); r = nt.attr('rnd'); life = nt.mixf(r, .5 * GLITTER, GLITTER); q = nt.math('MAXIMUM', nt.div(age, life), 0.0); tw = nt.add(.52, nt.mul(.48, nt.math('SINE', nt.add(nt.mul(age, nt.mixf(nt.fract(nt.mul(r, 17.0)), 14, 34)), nt.mul(r, 90.0))))); e = nt.mul(nt.mul(nt.gt(age, 0.0), nt.maprange(q, .25, 1.0, 1, 0, 'SMOOTHSTEP')), nt.mul(tw, nt.mul(near_fade(nt, .6, 3.5), 105.0))); col = nt.mix(nt.maprange(nt.add(q, nt.mul(nt.fract(nt.mul(r, 5.3)), .8)), .2, .9), ICE, GOLD); return nt.addsh(nt.node('ShaderNodeBsdfTransparent').outputs[0], nt.emission(col, e))
    return tick(mat('Star Glitter', sh))


def halo_material():
    """a soft glow with fine rays, drawn on a small disc that always faces the camera"""
    def sh(nt):
        p = nt.sep(nt.node('ShaderNodeTexCoord').outputs['Object']); x, y = p[0], p[1]; r = nt.vmath('LENGTH', nt.xyz(x, y, 0.0)); ab = lambda v: nt.math('ABSOLUTE', v); ex = lambda v, k: nt.math('EXPONENT', nt.mul(v, -k)); d1, d2 = ab(nt.mul(nt.add(x, y), .7071)), ab(nt.mul(nt.sub(x, y), .7071)); ray = nt.add(nt.mul(ex(ab(y), 85), ex(ab(x), 5.5)), nt.mul(ex(ab(x), 85), ex(ab(y), 6.5))); ray2 = nt.add(nt.mul(ex(d1, 110), ex(d2, 11)), nt.mul(ex(d2, 110), ex(d1, 11))); g = nt.add(nt.add(nt.mul(ex(r, 30), 26.0), nt.mul(ex(r, 8.5), 1.15)), nt.add(nt.mul(ray, 2.4), nt.mul(ray2, 1.1))); e = nt.mul(g, nt.maprange(r, .55, 1.0, 1, 0, 'SMOOTHSTEP')); e = nt.mul(e, near_fade(nt, .5, 2.5)); col = nt.mix(ex(r, 16), ICE, (1.0, .97, .92)); return nt.addsh(nt.node('ShaderNodeBsdfTransparent').outputs[0], nt.emission(col, e))
    m = mat('Star Glow', sh); m['nofog'] = 1; m.cycles.emission_sampling = 'NONE'; return m


def build(C):
    s = camera.star(); n = camera.FRAMES; fr = np.arange(1, n + 1, dtype=np.float32); jump = int(np.argmax(camera.T_()['after'])); ice = emat('Star Core', (.90, .96, 1.0), 900.0, False); ice['nofog'] = 1
    m = MB(); m.add(sphere(.075, 14, 10), 0, smooth=True); core = m.obj('Star', [ice], C); q = np.array([[-1.0, -1, 0], [1, -1, 0], [1, 1, 0], [-1, 1, 0]]); m = MB(); m.add((q, np.array([[0, 1, 2, 3]])), 0); halo = m.obj('Star Glow', [halo_material()], C); k = halo.constraints.new('COPY_ROTATION'); k.target = bpy.data.objects['One Take']
    for o, z in ((core, 1.0), (halo, 1.55)): camera.key(o, 'location', s['pos'], fr, jump); camera.key(o, 'scale', np.repeat(s['size'][:, None] * z, 3, 1), fr)
    l = light('Star Light', 'POINT', (0, 0, 0), 1000, (.66, .85, 1.0), .11, C); camera.key(l, 'location', s['pos'], fr, jump); t = s['t']; camera.key(l.data, 'energy', np.interp(t, [0, 10.0, 11.5, 21, 27, 39, 41.0, 51.5, 53, 57, 64, 68, 98, 103], [0, 0, 1500, 1500, 1100, 1300, 130, 130, 900, 1500, 1700, 1500, 1800, 0])[:, None], fr, single=True)
    m = bpy.data.materials.get('SF Mary Star')      # the star on the tower of the Virgin Mary is dark until the shooting star touches it
    if m:
        e = next(q for q in m.node_tree.nodes if q.type == 'EMISSION'); u = t - camera.T_MARY; on = (u >= 0) * (9.0 + 60.0 * np.exp(-np.maximum(u, 0) / .16) + 14.0 * np.exp(-np.maximum(u, 0) / .9)); camera.key(m.node_tree, f'nodes["{e.name}"].inputs[1].default_value', (.35 + on)[:, None], fr, single=True); l = light('Mary Light', 'POINT', camera.from_B(camera.SL(-22.9, -.8, 134.4)[None])[0], 0, (.80, .90, 1.0), 2.2, C); camera.key(l.data, 'energy', ((u >= 0) * (1.0e4 + 1.2e5 * np.exp(-np.maximum(u, 0) / .22)))[:, None], fr, single=True)
    # the tail and the glitter are fixed things in the air, the material decides what glows; cut into short pieces that only exist while they are needed
    tm, gm = tail_material(), glitter_material(); f = s['fine']; rng = np.random.default_rng(24); out = {}; octa = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1.0]]); of = np.array([[0, 2, 4], [2, 1, 4], [1, 3, 4], [3, 0, 4], [2, 0, 5], [1, 2, 5], [3, 1, 5], [0, 3, 5]])
    for a in np.arange(0, T1, 1.5):
        for after in (False, True):
            lo, hi = (a, min(a + 1.5, camera.T_JUMP)) if not after else (max(a, camera.T_JUMP - GLITTER), a + 1.5)     # around the hidden jump in the tunnel both versions exist
            lo, hi = max(lo, T0), min(hi, T1); w = camera.from_B if after else camera.from_A
            if hi - lo < .02: continue
            i = np.where((f >= lo - 1 / 96) & (f <= hi + 1 / 96))[0]; p = w(s['local'][i]); rad = .115 * s['fsize'][i]; v, F = tube(p - p[0], rad, 10, caps=False); m = MB(); m.add((v, F), 0, smooth=True, tau=np.repeat(f[i][:-1], 10)); o = m.obj(f'Star Tail {a:05.1f}{"b" if after else ""}', [tm], C); o.location = p[0]; end = camera.T_JUMP if not after else 999; beg = camera.T_JUMP if after else -1; out[o.name] = (lambda b, e: lambda t: b <= t < e)(max(lo - .05, beg), min(hi + TAIL + .05, end))
            if lo < 12.2 or hi > 101.5: continue
            c = int((hi - lo) * 230); x = np.sort(rng.uniform(lo, hi, c)); p = w(np.stack([np.interp(x, f, s['local'][:, j]) for j in range(3)], 1)); d = rng.normal(0, 1, (c, 3)); d /= np.linalg.norm(d, axis=1)[:, None]; p = p + d * (rng.random(c) ** .7 * .85)[:, None]; o0 = p[0].copy(); M = np.tile(np.eye(4), (c, 1, 1)); z = rng.uniform(.004, .012, c); M[:, 0, 0] = M[:, 1, 1] = M[:, 2, 2] = z; M[:, :3, 3] = p - o0; m = MB(); m.many((octa, of), M, 0, tau=x, rnd=rng.random(c)); o = m.obj(f'Star Glitter {a:05.1f}{"b" if after else ""}', [gm], C); o.location = o0; out[o.name] = (lambda b, e: lambda t: b <= t < e)(max(lo - .05, beg), min(hi + GLITTER + .05, end))
    for o in C.all_objects:
        o['nokeep'] = 1
        if o.type == 'MESH': o.visible_shadow = False; o.visible_diffuse = False
    for nme in ('Star', 'Star Glow', 'Star Light'): out[nme] = lambda t: T0 <= t < camera.T_SUNRISE
    print('star pieces', len(out)); return out
