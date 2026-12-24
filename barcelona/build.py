"""Builds the complete film scene from code:   python build.py [out.blend]      (about one minute, no downloads)"""
import sys, time, math, os
import numpy as np, bpy
from kit import *
import alive
import worksite, details, trench, station, orbit, city, landmarks, sagrada, street, facades, traffic, crowd, metro, camera, look, mats, extras, keep, plaza, tidy


def visibility(colls, on, skip=()):
    """key hide_render of every object of the collections: visible while on(t) is true"""
    F = camera.FPS; t = np.arange(camera.FRAMES) / F; v = np.array([on(x) for x in t]); ch = np.r_[0, np.where(np.diff(v.astype(int)) != 0)[0] + 1]
    for c in colls:
        for o in c.all_objects:
            if o.hide_render or o.name in skip: continue
            camera.key(o, 'hide_render', (~v[ch]).astype(float), (ch + 1).astype(np.float32), single=True, interp='CONSTANT')


def build(out=f'{CACHE}/master.blend', res=(1920, 1080), spp=64):
    t0 = time.time(); step = lambda n: print(f'[{time.time() - t0:6.1f} s] {n}', flush=True); reset(); s = bpy.context.scene
    C1 = city.build(); step('city'); C2 = landmarks.build(); step('landmarks'); C3 = sagrada.build(); step('sagrada'); ctx = street.build(); step('street'); CF = coll('FACADES'); facades.build(CF); step('facades'); CT = coll('TRAFFIC'); traffic.build(CT); step('traffic'); CP = coll('PEOPLE'); lib = crowd.build(CP, ctx); step('people'); CW = coll('WORKSITE'); worksite.build(CW, alive.P_MATS[0]); step('worksite'); details.build(coll('DETAILS'), lib); step('details'); CG_ = coll('TRENCH'); trench.build(CG_, lib); step('trench'); CM = coll('METRO'); st = metro.build(CM); metro.passengers(CM, st, lib); step('metro'); CX = coll('EXTRAS'); extras.build(CX, ctx); plaza.build(CX, ctx, lib); CG = coll('GAUDI'); plaza.gaudi(CG, ctx); step('extras'); tidy.fix(); step('tidy')
    city.sky(s); mats.add_fog(); mats.limit_light_sampling(); camera.bake(s, coll('CAMERA')); surface = [bpy.data.collections[n] for n in ('CITY', 'ARC', 'LANDMARKS', 'SAGRADA', 'STREET', 'FACADES', 'TRAFFIC', 'PEOPLE', 'EXTRAS', 'DETAILS') if n in bpy.data.collections]
    CO = coll('ORBIT'); orbit.build(CO); station.build(CO); orbit.space_sky(s.world); step('space'); at, up = camera.at, camera.in_city; one = lambda n: [type('one', (), dict(all_objects=[bpy.data.objects[n]]))]
    visibility([CM], lambda t: at(55.0) <= t < at(76.6)); far = ('City Trees Far', 'City Traffic Far'); visibility(surface, lambda t: up(t) and not at(58.7) <= t < at(70.4), far)
    visibility([CW], lambda t: up(t) and t < camera.T_GATE + .5); visibility([CG_], lambda t: 80.0 <= t and up(t))
    for n in far: visibility(one(n), lambda t: up(t) and not at(56.6) <= t < at(74.4))
    for n, on in {**orbit.shown(), **station.shown()}.items(): visibility(one(n), on)
    visibility([CG], lambda t: up(t) and at(70.4) <= t < 62.4)       # the lights in front of the basilica are out of sight before the metro and after the dive, leaving them out saves a fifth of the time
    keep.keep_loaded(); s.frame_start, s.frame_end = 1, camera.FRAMES; s.frame_set(1); look.cycles(s, spp, res, mblur=True); look.compositor(s); camera.key(s, 'view_settings.exposure', camera.T_()['exposure'][:, None], np.arange(1, camera.FRAMES + 1, dtype=np.float32), single=True)
    bpy.ops.file.pack_all(); save(out); step('saved ' + out); print('objects', len(bpy.data.objects), 'meshes', len(bpy.data.meshes), 'lights', len(bpy.data.lights), 'size %.0f MB' % (os.path.getsize(out) / 1e6))


if __name__ == '__main__': build(*(sys.argv[1:2] or []))
