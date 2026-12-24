"""Everything that moves by simulation: positions are stored as a table (one row per mover, one column per time step) in a mesh,
geometry nodes look them up for the current time. No keyframes, correct motion blur, thousands of movers are cheap."""
import numpy as np, bpy
from kit import *


def table(name, trj, C):
    """trj: (movers, steps, 6) = x, y, z, yaw, odometer, visible"""
    n, s, _ = trj.shape; q = trj.reshape(-1, 6); o = bpy.data.objects.new(name, points_mesh(name, q[:, :3], yaw=q[:, 3], odo=q[:, 4], vis=q[:, 5])); C.objects.link(o); o.hide_render = True; o.hide_viewport = False; o['steps'] = s; return o


def mover(name, lib, tab, dt, vid, C, idx=0, offs=None, roll=0.0, rot0=None, stride=None, ph0=0.0, phases=0, scale=1.0, **attrs):
    """instances of children of `lib` that follow table rows `vid`. offs: offset in the mover frame, roll: 1/radius for wheels,
    phases/stride/ph0: walk cycle, the child index becomes idx * phases + current phase"""
    n = len(vid); bc = lambda a, w=None: np.broadcast_to(np.asarray(a, float), (n,) if w is None else (n, w)); P = dict(vid=np.asarray(vid, np.int32), idx=np.broadcast_to(np.asarray(idx, np.int32), (n,)), offs=bc((0, 0, 0) if offs is None else offs, 3), rr=bc(roll), rot0=bc((0, 0, 0) if rot0 is None else rot0, 3), stride=bc(1.0 if stride is None else stride), ph0=bc(ph0), scl=bc(scale), **attrs)
    me = points_mesh(name, np.zeros((n, 3)), **P); o = bpy.data.objects.new(name, me); C.objects.link(o); g = bpy.data.node_groups.new('Mover ' + name, 'GeometryNodeTree')
    for io in ('INPUT', 'OUTPUT'): g.interface.new_socket('Geometry', in_out=io, socket_type='NodeSocketGeometry')
    nt = NT(g); L = nt.L; gi = nt.node('NodeGroupInput'); go = nt.node('NodeGroupOutput'); oi = nt.node('GeometryNodeObjectInfo'); oi.inputs[0].default_value = tab; geo = oi.outputs['Geometry']; steps = tab['steps']; A = lambda k, ty='FLOAT': gn_named(nt, k, ty)
    clock = nt.node('GeometryNodeInputSceneTime')
    def row(sec): f = nt.math('MINIMUM', nt.math('MAXIMUM', nt.div(nt.sub(sec, 1 / 24), dt), 0.0), steps - 1.001); k = nt.math('FLOOR', f); i = nt.add(nt.mul(A('vid', 'INT'), float(steps)), k); return i, nt.add(i, 1.0), nt.sub(f, k)
    i0, i1, fr = row(clock.outputs['Seconds'])
    def smp(ty, val, i): s = nt.node('GeometryNodeSampleIndex', data_type=ty, domain='POINT'); L.new(geo, s.inputs['Geometry']); L.new(val, s.inputs['Value']); L.new(i, s.inputs['Index']); return s.outputs[0]
    pos = nt.node('GeometryNodeInputPosition').outputs[0]; p0, p1 = smp('FLOAT_VECTOR', pos, i0), smp('FLOAT_VECTOR', pos, i1); p = nt.vmath('ADD', p0, nt.vmath('SCALE', nt.vmath('SUBTRACT', p1, p0), scale=fr)); lerp = lambda q: (lambda a, b: nt.add(a, nt.mul(nt.sub(b, a), fr)))(smp('FLOAT', A(q), i0), smp('FLOAT', A(q), i1))
    yaw, odo = lerp('yaw'), lerp('odo'); vis = nt.mul(smp('FLOAT', A('vis'), i0), smp('FLOAT', A('vis'), i1)); rv = nt.node('ShaderNodeVectorRotate', rotation_type='Z_AXIS'); nt.put(rv.inputs['Vector'], A('offs', 'FLOAT_VECTOR')); nt.put(rv.inputs['Angle'], yaw); p = nt.vmath('ADD', p, rv.outputs[0]); r0 = nt.sep(A('rot0', 'FLOAT_VECTOR')); eul = nt.xyz(r0[0], nt.add(r0[1], nt.math('FLOORED_MODULO', nt.mul(odo, A('rr')), 6.2831853)), nt.add(r0[2], yaw))
    sp = nt.node('GeometryNodeSetPosition'); ip = nt.node('GeometryNodeInstanceOnPoints'); ci = nt.node('GeometryNodeCollectionInfo', transform_space='ORIGINAL'); ci.inputs['Collection'].default_value = lib; ci.inputs['Separate Children'].default_value = True; ci.inputs['Reset Children'].default_value = True; er = nt.node('FunctionNodeEulerToRotation'); L.new(eul, er.inputs[0]); ix = A('idx', 'INT')
    if phases:
        # The pose is chosen at the middle of the frame. If it changed while the shutter is open, Cycles would not find the same body again
        # and reuse a position from the picture it rendered before: people turn into ghosts.
        j0, j1, jf = row(nt.div(nt.math('ROUND', clock.outputs['Frame']), 24.0)); a, b = smp('FLOAT', A('odo'), j0), smp('FLOAT', A('odo'), j1); mid = nt.add(a, nt.mul(nt.sub(b, a), jf))
        ph = nt.math('FLOOR', nt.mul(nt.fract(nt.add(nt.div(mid, A('stride')), A('ph0'))), phases - 1e-3)); ix = nt.add(nt.mul(ix, float(phases)), ph)
    # attributes that depend on the point position are resolved before moving, therefore capture everything on the instances' points
    cap = nt.node('GeometryNodeStoreNamedAttribute', data_type='FLOAT_VECTOR', domain='POINT'); L.new(gi.outputs[0], cap.inputs['Geometry']); cap.inputs['Name'].default_value = '_p'; L.new(p, cap.inputs['Value']); cv = nt.node('GeometryNodeStoreNamedAttribute', data_type='FLOAT', domain='POINT'); L.new(cap.outputs[0], cv.inputs['Geometry']); cv.inputs['Name'].default_value = '_v'; L.new(vis, cv.inputs['Value']); L.new(cv.outputs[0], sp.inputs['Geometry']); L.new(A('_p', 'FLOAT_VECTOR'), sp.inputs['Position']); dl = nt.node('GeometryNodeDeleteGeometry', domain='POINT'); L.new(sp.outputs[0], dl.inputs['Geometry']); L.new(nt.lt(A('_v'), .5), dl.inputs['Selection']); L.new(dl.outputs[0], ip.inputs['Points']); L.new(ci.outputs[0], ip.inputs['Instance']); ip.inputs['Pick Instance'].default_value = True; L.new(ix, ip.inputs['Instance Index']); L.new(er.outputs[0], ip.inputs['Rotation']); sc = A('scl'); L.new(nt.xyz(sc, sc, sc), ip.inputs['Scale']); L.new(ip.outputs[0], go.inputs[0]); o.modifiers.new('move', 'NODES').node_group = g; return o


def straight(p0, yaw, speed, T, t_ref=0.0, odo0=0.0):
    """two-column table for movers on straight lines: at p0 when t = t_ref"""
    p0 = np.asarray(p0, float); n = len(p0); d = np.c_[np.cos(yaw), np.sin(yaw), np.zeros(n)] * np.asarray(speed)[:, None]; tr = np.broadcast_to(np.asarray(t_ref, float), (n,))[:, None]; q = np.zeros((n, 2, 6)); q[:, 0, :3] = p0 - d * tr; q[:, 1, :3] = p0 + d * (T - tr); q[:, :, 3] = np.asarray(yaw)[:, None]; q[:, 0, 4] = 0; q[:, 1, 4] = np.asarray(speed) * T; q[:, :, 5] = 1; return q
