"""Vehicles: Barcelona taxis, cars, vans, TMB buses, scooters, bikes and trams. Forward is +x, wheels touch z = 0."""
import math
import numpy as np, bpy
from kit import *
import people as P
from facades import text_mesh

pi = math.pi
PAINT, GLASS, TRIM, TYRE, RIM, HEAD, TAIL, YEL, WHITE, RED, LED, CAB, SEAT, PLATE, CHROME, GREENL, BLACK, IND, BGL = range(19)
NM = 19   # people materials follow after the vehicle materials in rider meshes


def mats():
    car = [(.62, .62, .60), (.018, .018, .020), (.30, .31, .32), (.13, .135, .14), (.045, .075, .16), (.36, .030, .025), (.70, .69, .66), (.055, .06, .065), (.20, .17, .13)]
    def paint(nt): c = nt.ramp(nt.fract(nt.mul(nt.attr('rnd', 'Fac', 'INSTANCER'), 3.37)), [(i / len(car), x) for i, x in enumerate(car)], 'CONSTANT'); return nt.bsdf(c, .32, metal=.35, coat=.9)
    def glass(nt): g = nt.bsdf((.012, .014, .016), .04, spec=.9); t = nt.node('ShaderNodeBsdfTransparent'); t.inputs[0].default_value = (.42, .46, .46, 1); return nt.mixsh(nt.add(.22, nt.mul(nt.math('POWER', nt.node('ShaderNodeLayerWeight').outputs['Facing'], 3.0), .65)), t.outputs[0], g)
    def busglass(nt): g = nt.bsdf((.02, .022, .024), .03, spec=.8); t = nt.node('ShaderNodeBsdfTransparent'); t.inputs[0].default_value = (.80, .84, .84, 1); return nt.mixsh(nt.add(.04, nt.mul(nt.math('POWER', nt.node('ShaderNodeLayerWeight').outputs['Facing'], 4.0), .6)), t.outputs[0], g)
    return [mat('Car Paint', paint), mat('Car Glass', glass), mat('Car Trim', color=(.016, .016, .017), rough=.55), mat('Tyre', color=(.014, .014, .014), rough=.85), mat('Rim', color=(.40, .41, .42), rough=.3, metal=.9), emat('Headlight', (1.0, .93, .82), 110), emat('Taillight', (1.0, .018, .008), 16), mat('Taxi Yellow', color=(.72, .44, .010), rough=.32, coat=.9), mat('Bus White', color=(.64, .64, .62), rough=.32, coat=.6), mat('Bus Red', color=(.50, .018, .018), rough=.32, coat=.6), emat('LED Sign', (1.0, .50, .06), 9, False), emat('Cabin Light', (.93, .95, 1.0), 34.0), mat('Seat', color=(.10, .035, .035), rough=.8), mat('Plate', color=(.62, .62, .60), rough=.4), mat('Chrome', color=(.6, .6, .6), rough=.15, metal=1), emat('Taxi Free', (.05, 1.0, .22), 14, False), mat('Taxi Black', color=(.008, .008, .009), rough=.3, coat=1.0), emat('Indicator', (1.0, .35, .02), 6, False), mat('Bus Glass', busglass)]


def wheel(r=.32, w=.21, spokes=5):
    m = MB(); a = [(r * .62, -w / 2), (r * .93, -w / 2), (r, -w * .36), (r, w * .36), (r * .93, w / 2), (r * .62, w / 2)]; m.add(lathe(a, 26), TYRE, R('x', pi / 2), smooth=True)
    for s in (1, -1):
        m.add(lathe([(r * .66, 0), (r * .62, -.035), (r * .14, -.02), (r * .10, .005), (0.001, .006)], 26), RIM, T(0, s * w * .46, 0) @ R('x', -s * pi / 2), smooth=True)
        for k in range(spokes): m.add(box(r * .34, .012, r * .12, (r * .40, 0, 0)), BLACK, T(0, s * (w * .46 - .004), 0) @ R('y', 2 * pi * (k + .5) / spokes) @ T(0, s * .012, 0))
    return m


def car_body(L=4.55, W=1.80, H=1.46, kind='sedan', body=PAINT, door=None, taxi=False):
    """Loft of rounded cross sections; the material is chosen per face from the side silhouette (paint, glass, trim)."""
    m = MB(); prof = dict(sedan=[(0, .55, .55), (.02, .70, .70), (.10, .80, .80), (.24, .92, .92), (.27, .95, .97), (.40, .97, 1.40), (.47, .97, H), (.66, .98, H - .01), (.80, 1.0, 1.24), (.86, 1.02, 1.08), (.965, 1.0, 1.03), (.99, .85, .85), (1, .62, .62)],
        hatch=[(0, .52, .52), (.02, .68, .68), (.09, .80, .80), (.22, .94, .94), (.25, .97, 1.0), (.38, .99, 1.42), (.46, 1.0, H), (.74, 1.02, H), (.90, 1.05, H - .09), (.975, 1.05, 1.08), (.992, .8, .8), (1, .6, .6)],
        suv=[(0, .62, .62), (.015, .85, .85), (.09, .98, .98), (.23, 1.06, 1.06), (.26, 1.08, 1.12), (.37, 1.10, 1.52), (.45, 1.10, H), (.78, 1.12, H), (.92, 1.14, H - .10), (.98, 1.12, 1.16), (.994, .9, .9), (1, .62, .62)],
        van=[(0, .62, .62), (.012, .95, .95), (.07, 1.08, 1.08), (.15, 1.16, 1.22), (.26, 1.18, H - .14), (.31, 1.18, H), (.96, 1.18, H), (.99, 1.18, H - .06), (1, 1.1, 1.2)])[kind]
    xs = np.array([p[0] for p in prof]); q = np.unique(np.r_[xs, np.linspace(0, 1, 46)]); belt = np.interp(q, xs, [p[1] for p in prof]); top = np.interp(q, xs, [p[2] for p in prof]); n = 26; rows = []
    for x, b, t in zip(q, belt, top):
        e = min(1, (min(x, 1 - x) / .10 + .05)) ** .42; w = W / 2 * (.80 + .20 * e); tw = w * (.98 - .27 * np.clip((t - b) / .5, 0, 1)) if kind != 'van' else w * .97; z0 = .20 + .06 * (1 - e); hb = [(-w * .90, z0), (-w * .985, z0 + .10), (-w, (z0 + b) * .5), (-w * .985, b - .03), (-w * .955, b)]; hh = t - b
        up = [(-(w * .955 + (tw - w * .955) * f), b + hh * f) for f in (.18, .82)] + [(-tw * .95, b + hh * .955), (-tw * .72, t), (-tw * .35, t + .012 * (hh > .1)), (0, t + .016 * (hh > .1))]; half = hb + up; full = half + [(-a, z) for a, z in half[-2::-1]]; rows.append([((.5 - x) * L, a, z) for a, z in full])
    v = np.array(rows); nr, nc = v.shape[:2]; V = v.reshape(-1, 3); i, j = np.meshgrid(np.arange(nr - 1), np.arange(nc - 1), indexing='ij'); F = np.stack([i * nc + j, i * nc + j + 1, (i + 1) * nc + j + 1, (i + 1) * nc + j], -1); hh = top - belt; hf = np.minimum(hh[:-1], hh[1:]); xm = (q[:-1] + q[1:]) / 2; ax = (.185, .80) if kind != 'van' else (.165, .80); wx = [(.5 - a) * L for a in ax]; mt = np.full(F.shape[:2], body); jm = np.arange(nc - 1); side = (jm == 5) | (jm == nc - 7); topf = (jm >= 6) & (jm <= nc - 8)
    slope = np.abs(np.diff(top)) / np.maximum(np.diff(q) * L, 1e-6); H_ = max(top)
    for a in range(nr - 1):
        cab = hf[a] > .13; x = xm[a]; pil = {'sedan': (.585, .775), 'hatch': (.565, .80), 'suv': (.56, .78), 'van': (.40,)}[kind]
        if cab: mt[a, side] = GLASS if not any(abs(x - p) < .013 for p in pil) and (kind != 'van' or x < .38) else TRIM if kind != 'van' else body
        ws = slope[a] > .18 and hh[a:a + 2].max() > .06 and max(top[a], top[a + 1]) > belt[a] + .05
        if ws and (kind != 'van' or x < .4): mt[a, topf] = GLASS
        mt[a, [0, nc - 2]] = TRIM
        if door is not None and .31 < x < .765: mt[a, [1, 2, 3, nc - 5, nc - 4, nc - 3]] = door
    for k in np.unique(mt): m.add((V, F[mt == k]), int(k), smooth=True)
    m.add((V, np.stack([np.zeros(nr - 1, int), np.arange(nr - 1), np.arange(1, nr)], 1) * nc + [[0, 0, 0]]), TRIM) if False else None; m.add(box(L * .94, W * .84, .06, (0, 0, .22)), TRIM); zc = belt[2]
    for x in wx:   # wheel arches
        for s in (1, -1): a = np.linspace(-.15, pi + .15, 17); r1, r0 = .385, .33; m.add((np.r_[np.c_[x + np.cos(a) * r1, np.full(17, s * W * .503), .33 + np.sin(a) * r1], np.c_[np.full(1, x), [s * W * .503], [.30]]], np.array([[k, k + 1, 17] for k in range(16)])), TRIM)
    f = L / 2; y = W * .34; hz = belt[3] - .14 if kind != 'van' else .86
    for s in (1, -1):
        m.add(loft([[(f - .115, s * (y + .16), hz + .05), (f - .115, s * (y + .16), hz - .05), (f - .045, s * (y - .12), hz - .055), (f - .045, s * (y - .12), hz + .035)], [(f - .09, s * (y + .16), hz + .05), (f - .09, s * (y + .16), hz - .05), (f - .018, s * (y - .12), hz - .055), (f - .018, s * (y - .12), hz + .035)]]), HEAD); rz = belt[-4] - .10 if kind != 'van' else 1.0; th = .13 if kind != 'van' else .34
        m.add(box(.05, .36 if kind != 'van' else .10, th, (-f + .045, s * (W * .5 - .23 if kind != 'van' else W * .47), rz)), TAIL); m.add(box(.10, .20, .13, (f - L * .305, s * (W * .5 + .10), belt[5] + .06)), body if not taxi else BLACK); m.add(cyl((f - L * .30, s * W * .46, belt[5] + .02), (f - L * .30, s * (W * .5 + .06), belt[5] + .05), .02, n=5), TRIM)
    m.add(box(.02, W * .62, .13, (f + .002, 0, .40)), TRIM); m.add(box(.02, .52, .11, (f + .012, 0, .44)), PLATE); m.add(box(.02, .52, .11, (-f - .004, 0, .62 if kind != 'van' else .55)), PLATE); m.add(box(.02, W * .7, .12, (-f + .02, 0, .36)), TRIM); m.add(box(L * .30, W * .74, .5, (-.05 * L, 0, .55)), SEAT); [m.add(box(.14, .44, .55, (dx, s * .38, .98)), SEAT) for dx in (-.12 * L + .1, .06 * L) for s in (1, -1)] if kind != 'van' else None
    if taxi: m.add(box(.20, .74, .16, (.02 * L, 0, H + .10)), WHITE); v_, f_ = text_mesh('TAXI', .14, 0); [m.add((np.c_[np.full(len(v_), 0.0), v_[:, 0] * k, v_[:, 2] + .07 - .04], [q_]), BLACK, T(.02 * L + k * .104, 0, H + .03)) for k in (1, -1) for q_ in f_]; m.add(box(.10, .16, .09, (.02 * L, .28, H + .22)), GREENL)
    return m, wx


def cars():
    """name -> (body MB, axle positions, wheel radius)"""
    return dict(taxi=(*car_body(4.66, 1.81, 1.47, 'sedan', BLACK, YEL, True), .32), sedan=(*car_body(4.55, 1.80, 1.44, 'sedan'), .32), hatch=(*car_body(4.02, 1.74, 1.47, 'hatch'), .31), suv=(*car_body(4.45, 1.84, 1.66, 'suv'), .345), taxi2=(*car_body(4.62, 1.84, 1.64, 'suv', BLACK, YEL, True), .345), van=(*car_body(5.3, 1.98, 2.25, 'van', WHITE), .34))


def bus(L=12.0, line='H12', dest='Gornal', art=False):
    m = MB(); W, H = 2.55, 3.05
    def shell(x0, x1, front, rear):
        n = 24; y = W / 2; sec = [(-y, .32), (-y, 1.02), (-y * .995, 2.62), (-y * .95, 2.92), (-y * .80, H), (y * .80, H), (y * .95, 2.92), (y * .995, 2.62), (y, 1.02), (y, .32)]
        def ring(x, k=1.0, zc=0): return [(x, a * k, z) for a, z in sec]
        V = [ring(x0), ring(x1)]
        # sides: red skirt, white band, big windows with black pillars
        for s in (1, -1):
            m.add(box(x1 - x0, .04, .55, ((x0 + x1) / 2, s * (y - .02), .62)), RED); m.add(box(x1 - x0, .04, .20, ((x0 + x1) / 2, s * (y - .02), .98)), WHITE); m.add(box(x1 - x0, .04, .34, ((x0 + x1) / 2, s * (y - .03), 2.62)), RED); nw = int((x1 - x0) / 1.42); dx = (x1 - x0) / nw
            doors = [i for i in range(nw) if s < 0 and (i == nw - 1 and front or i in (nw // 2, nw // 2 - 1) or (rear and i == 1))]
            for i in range(nw): xa = x0 + dx * i; m.add(box(.09, .05, 1.42, (xa, s * (y - .025), 1.76)), BLACK); m.add(box(dx - .09, .015, 1.42 if i not in doors else 1.98, (xa + dx / 2, s * (y - .02), 1.76 if i not in doors else 1.47)), BGL); (m.add(box(.04, .05, 2.0, (xa + dx / 2, s * (y - .015), 1.45)), BLACK)) if i in doors else None
        m.add((np.array([(x0, -y * .97, 2.76), (x0, -y * .88, H - .03), (x0, y * .88, H - .03), (x0, y * .97, 2.76), (x1, -y * .97, 2.76), (x1, -y * .88, H - .03), (x1, y * .88, H - .03), (x1, y * .97, 2.76)]), np.array([(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6)])), WHITE); m.add(box(x1 - x0, W - .1, .06, ((x0 + x1) / 2, 0, .36)), TRIM); m.add(box((x1 - x0) * .5, 1.5, .28, ((x0 + x1) / 2, 0, H + .12)), WHITE)
        m.add(box(x1 - x0 - .4, .10, .03, ((x0 + x1) / 2, .55, 2.70)), CAB); m.add(box(x1 - x0 - .4, .10, .03, ((x0 + x1) / 2, -.55, 2.70)), CAB); m.add(box(x1 - x0, W - .1, .02, ((x0 + x1) / 2, 0, 2.74)), WHITE); [m.add(box(.09, .44, .62, (xx, yy, 1.12)), SEAT) or m.add(box(.42, .44, .08, (xx + .22, yy, .82)), SEAT) for xx in np.arange(x0 + 1.0, x1 - 2.4, .82) for yy in (-.98, -.52, .52, .98)]; [m.add(cyl((xx, yy, .4), (xx, yy, 2.7), .017, n=6), YEL) for xx in np.arange(x0 + 1.4, x1 - 1.2, 1.64) for yy in (-.30, .30)]
        if front:
            m.add(box(.05, W - .06, .72, (x1 + .0, 0, .70)), RED); m.add(loft([[(x1, -y * .96, 1.05), (x1, y * .96, 1.05), (x1, y * .94, 2.46), (x1, -y * .94, 2.46)], [(x1 + .10, -y * .86, 1.10), (x1 + .10, y * .86, 1.10), (x1 + .06, y * .86, 2.42), (x1 + .06, -y * .86, 2.42)]]), BGL); m.add(box(.10, W * .93, .50, (x1 + .01, 0, 2.70)), BLACK); [m.add(box(.05, .36, .16, (x1 + .03, s * .92, .66)), HEAD) for s in (1, -1)]; [m.add(box(.12, .22, .42, (x1 + .22, s * (y + .14), 2.05)), BLACK) or m.add(cyl((x1 + .02, s * y * .9, 2.5), (x1 + .22, s * (y + .14), 2.2), .02, n=5), BLACK) for s in (1, -1)]; v_, f_ = text_mesh(f'{line}  {dest}', .30, 0); w = np.ptp(v_[:, 0]); k = min(1, 2.1 / w); [m.add((np.c_[np.zeros(len(v_)), v_[:, 0] * k, v_[:, 2] * k], [q]), LED, T(x1 + .068, 0, 2.60)) for q in f_]
            v2, f2 = text_mesh(line, .30, 0); [m.add((np.c_[v2[:, 0] * -1, np.zeros(len(v2)), v2[:, 2]], [q]), LED, T(x1 - 1.9, -(y + .012), 2.52)) for q in f2]
        if rear: m.add(box(.05, W - .06, 2.5, (x0, 0, 1.6)), RED); m.add(box(.03, W * .8, .7, (x0 - .03, 0, 2.2)), BGL); [m.add(box(.05, .16, .42, (x0 - .03, s * 1.08, 1.0)), TAIL) for s in (1, -1)]; v3, f3 = text_mesh(line, .30, 0); [m.add((np.c_[np.zeros(len(v3)), v3[:, 0] * -1, v3[:, 2]], [q]), LED, T(x0 - .06, 0, 2.62)) for q in f3]
        for s in (1, -1): v4, f4 = text_mesh('TMB', .26, 0); [m.add((np.c_[v4[:, 0] * s * -1, np.zeros(len(v4)), v4[:, 2]], [q]), WHITE, T((x0 + x1) / 2, s * (y + .006), .50)) for q in f4]
    if art: shell(-9.0, .1, False, True); shell(1.1, 9.0, True, False); m.add(box(1.0, 2.35, 2.5, (.6, 0, 1.65)), BLACK); ax = [6.3, -.9, -6.3]
    else: shell(-L / 2, L / 2, True, True); ax = [L / 2 - 2.7, -L / 2 + 3.2]
    for x in ax:
        for s in (1, -1): a = np.linspace(-.1, pi + .1, 17); m.add((np.r_[np.c_[x + np.cos(a) * .60, np.full(17, s * 1.282), .48 + np.sin(a) * .60], [[x, s * 1.282, .4]]], np.array([[k, k + 1, 17] for k in range(16)])), BLACK)
    return m, ax, .48


def moped(body=PAINT):
    """Typical 125 cc scooter, 1.9 m long"""
    m = MB(); [m.add(lathe([(.14, -.05), (.24, -.055), (.262, 0), (.24, .055), (.14, .05), (.12, 0)], 20), TYRE, T(x, 0, .262) @ R('x', pi / 2), smooth=True) or m.add(lathe([(.145, -.03), (.145, .03), (.02, .04)], 14), RIM, T(x, 0, .262) @ R('x', pi / 2)) for x in (.66, -.62)]
    m.add(loft([[(x, y * w, z) for y, z in ((-1, zb), (1, zb), (1.0, (zb + zt) / 2), (.7, zt), (-.7, zt), (-1.0, (zb + zt) / 2))] for x, w, zb, zt in ((-.92, .06, .62, .74), (-.80, .13, .50, .80), (-.45, .17, .34, .80), (-.12, .16, .28, .72), (-.02, .13, .27, .46))]), body, smooth=True); m.add(box(.44, .30, .06, (.18, 0, .29)), body); m.add(loft([[(.40, -.19, .30), (.40, .19, .30), (.46, .19, .30), (.46, -.19, .30)], [(.44, -.20, .62), (.44, .20, .62), (.52, .17, .62), (.52, -.17, .62)], [(.36, -.13, .98), (.36, .13, .98), (.42, .11, 1.0), (.42, -.11, 1.0)]]), body, smooth=True)
    m.add(loft([[(-.72, -.13, .80), (-.72, .13, .80), (-.72, .11, .89), (-.72, -.11, .89)], [(-.40, -.15, .77), (-.40, .15, .77), (-.40, .13, .86), (-.40, -.13, .86)], [(.02, -.11, .74), (.02, .11, .74), (.02, .09, .81), (.02, -.09, .81)]]), BLACK, smooth=True); m.add(cyl((.36, -.34, 1.04), (.36, .34, 1.04), .018, n=7), BLACK); [m.add(cyl((.36, s * .24, 1.04), (.33, s * .32, 1.24), .006, n=4), CHROME) or m.add(box(.03, .12, .08, (.33, s * .32, 1.26)), BLACK) for s in (1, -1)]; m.add(sphere(.075, 12, 8, (.485, 0, .80), .8), HEAD); m.add(box(.05, .16, .07, (-.93, 0, .69)), TAIL); m.add(box(.015, .18, .14, (-.95, 0, .52)), PLATE); m.add(cyl((.56, .07, .62), (.66, .07, .26), .02, n=6), CHROME); m.add(cyl((.56, -.07, .62), (.66, -.07, .26), .02, n=6), CHROME); m.add(cyl((-.25, -.17, .28), (-.80, -.19, .34), .045, n=8), CHROME); m.add(box(.34, .34, .28, (-.86, 0, 1.0)), BLACK); return m


def bicycle(frame=RED, bicing=True):
    m = MB()
    for x in (-.54, .54): t = np.linspace(0, 2 * pi, 29)[:-1]; m.add(tube(np.c_[np.cos(t) * .335 + x, 0 * t, np.sin(t) * .335 + .345], .021, 6, close=True), TYRE, smooth=True); [m.add(cyl((x, 0, .345), (x + math.cos(q) * .325, 0, .345 + math.sin(q) * .325), .0025, n=3, caps=False), CHROME) for q in np.arange(14) * pi / 7]; m.add(cyl((x, -.05, .345), (x, .05, .345), .03, n=8), CHROME); a = np.linspace(.35, 2.75, 12); m.add((np.r_[np.c_[x + np.cos(a) * .37, np.full(12, -.03), .345 + np.sin(a) * .37], np.c_[x + np.cos(a) * .37, np.full(12, .03), .345 + np.sin(a) * .37]], np.stack([np.arange(11), np.arange(1, 12), np.arange(13, 24), np.arange(12, 23)], 1)), frame)
    for a, b, r in (((-.54, 0, .345), (-.06, 0, .30), .018), ((-.06, 0, .30), (.36, 0, .66), .030), ((-.06, 0, .30), (-.22, 0, .86), .022), ((-.54, 0, .345), (-.17, 0, .72), .013), ((.54, 0, .345), (.33, 0, .98), .020), ((.33, 0, .98), (.36, 0, 1.10), .016)): m.add(cyl(a, b, r, n=8), frame, smooth=True)
    m.add(loft([[(-.36, -.09, .90), (-.36, .09, .90), (-.36, .07, .94), (-.36, -.07, .94)], [(-.10, -.025, .91), (-.10, .025, .91), (-.10, .02, .94), (-.10, -.02, .94)]]), BLACK); m.add(tube([(.26, -.29, 1.12), (.36, -.12, 1.11), (.36, .12, 1.11), (.26, .29, 1.12)], .013, 6), BLACK); m.add(box(.24, .32, .20, (.55, 0, .98)), BLACK) if bicing else None; m.add(sphere(.028, 8, 6, (.70, 0, .86)), HEAD); m.add(box(.02, .05, .04, (-.80, 0, .62)), TAIL); return m


def riders(chars):
    """scooter riders, cyclists (12 pedal phases) and kick scooters as single meshes; vehicle materials first, then people materials"""
    out = {}; shift = lambda mb, M: M
    def join(veh, per, M): m = MB(); m.merge(veh); m.merge(per, M, NM) ; return m
    R90 = R('z', pi / 2)   # people face -y, vehicles +x
    for n, (c, b) in enumerate(((0, PAINT), (3, PAINT), (6, BLACK), (2, WHITE))):
        ch = chars[c]; p = ch.pose(P.POSES['scooter']); h = ch.joint('Hips'); out[f'moto{n}'] = join(moped(b), p, T(-.30, 0, .93 - h[2]) @ R90 @ T(-h[0], -h[1], 0))
    for n, (c, f) in enumerate(((5, RED), (9, RED), (11, BLACK))):
        ch = chars[c]
        for k in range(12):
            p = ch.pose(P.PEDAL(k / 12)); h = ch.joint('Hips'); M = T(-.24, 0, 1.03 - h[2]) @ R90 @ T(-h[0], -h[1], 0); m = join(bicycle(f, f == RED), p, M); a = 2 * pi * k / 12
            for s, q in ((1, a), (-1, a + pi)): e = np.array([-.06 + .17 * math.sin(q), s * .11, .30 + .17 * math.cos(q)]); m.add(cyl((-.06, s * .06, .30), tuple(e), .011, n=5), CHROME); m.add(box(.09, .09, .02, tuple(e + (0, s * .05, 0))), BLACK)
            out[f'bike{n}_{k:02d}'] = m
    for n, c in enumerate((3, 0)):   # kick scooters: left foot on the deck, right foot just behind it, hands on the bar
        ch = chars[c]; p = ch.pose({**P.POSES['kick'], 'RightUpLeg': (4, 0, 0), 'RightLeg': (12, 0, 0), 'RightFoot': (-14, 0, -8), 'Hips': (2, 0, 6)}); f = ch.joint('LeftFoot'); h = ch.joint('RightHand') * .5 + ch.joint('LeftHand') * .5; M = T(-.10, 0, .16) @ R90 @ T(-f[0] * .55, -f[1], 0); hw = (M @ np.r_[h, 1])[:3]; bx, bz = hw[0] + .05, hw[2]; m = MB(); m.add(box(.56, .17, .05, (-.02, 0, .135)), BLACK); [m.add(lathe([(.02, -.03), (.10, -.03), (.115, 0), (.10, .03), (.02, .03)], 14), TYRE, T(x, 0, .115) @ R('x', pi / 2)) for x in (bx + .16, -.40)]; m.add(cyl((bx + .16, 0, .12), (bx, 0, bz), .022, n=8), BLACK); m.add(cyl((bx, -.25, bz), (bx, .25, bz), .015, n=6), BLACK); m.add(box(bx + .16 - .24, .06, .04, ((bx + .16 + .24) / 2, 0, .15)), BLACK); m.add(sphere(.03, 8, 6, (bx + .04, 0, bz - .10)), HEAD); m.add(box(.02, .08, .03, (-.52, 0, .20)), TAIL); out[f'kick{n}'] = join(m, p, M)
    return out


if __name__ == '__main__':
    import time, city; reset(); t = time.time(); VM = mats(); C = coll('TEST'); chars = [P.Char(r) for r in P.WALKERS]; PM = P.mats(); x = -13
    for n, (b, ax, r) in cars().items():
        o = b.obj(n, VM, C, (x, 0, 0)); o.rotation_euler = (0, 0, -2.2); o['rnd'] = np.random.default_rng(len(n)).random(); w = wheel(r)
        for a in ax:
            for s in (1, -1): q = w.obj(f'{n}w{a:.1f}{s}', VM, C); q.parent = o; q.location = (a, s * .78, r)
        x += 3.6
    b, ax, r = bus(); o = b.obj('bus', VM, C, (-9, 9.5, 0)); o.rotation_euler = (0, 0, -.45 + pi); b, ax, r = bus(18, 'V19', 'Pl. Alfons Comín', True); o = b.obj('bus18', VM, C, (6, 11, 0)); o.rotation_euler = (0, 0, -.35 + pi)
    for i, (n, m) in enumerate((k, v) for k, v in riders(chars).items() if k[-3:-1] != '_0' or k.endswith('_00')):
        if '_' in n and not n.endswith('_00'): continue
        o = m.obj(n, VM + PM, C, (-10 + (i % 12) * 1.9, -4.2, 0)); o.rotation_euler = (0, 0, -2.2)
    g = MB(); g.add(box(90, 90, .1, (0, 0, -.05)), 0); g.obj('g', [mat('Test Ground', color=(.05, .05, .05), rough=.3)], C); light('k', 'AREA', (-8, -12, 9), 1800, (1, .82, .62), 3, C); light('f', 'AREA', (12, -10, 7), 900, (.6, .75, 1), 4, C); [setattr(bpy.data.objects[q], 'rotation_euler', e) for q, e in (('k', (.85, 0, -.5)), ('f', (.95, 0, .95)))]; city.sky(bpy.context.scene); save(f'{CACHE}/vehicles.blend'); print('vehicles', round(time.time() - t, 1), 's')
