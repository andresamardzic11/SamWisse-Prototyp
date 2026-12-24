"""Render settings, colour management and the glow/grade compositor, shared by previews and final renders."""
import bpy
from kit import NT


def cycles(scene, spp=64, res=(1920, 1080), device='CPU', denoise=True, mblur=False, bounces=6):
    r = scene.render; c = scene.cycles; r.engine = 'CYCLES'; r.resolution_x, r.resolution_y = res; r.resolution_percentage = 100; r.fps = 24
    c.device = device; c.samples = spp; c.use_adaptive_sampling = True; c.adaptive_threshold = 0.02; c.adaptive_min_samples = min(16, spp); c.use_denoising = denoise
    if denoise: c.denoiser = 'OPENIMAGEDENOISE'; c.denoising_input_passes = 'RGB_ALBEDO_NORMAL'; c.denoising_prefilter = 'FAST'
    c.use_light_tree = True; c.max_bounces = bounces; c.diffuse_bounces = 2; c.glossy_bounces = 3; c.transmission_bounces = 6; c.transparent_max_bounces = 40; c.volume_bounces = 0
    c.caustics_reflective = c.caustics_refractive = False; c.sample_clamp_indirect = 2.5; c.sample_clamp_direct = 0; c.blur_glossy = 0.6
    r.use_motion_blur = mblur; r.motion_blur_shutter = 0.5; r.use_persistent_data = True; r.compositor_device = 'CPU'; r.film_transparent = False; r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGB'
    scene.view_settings.view_transform = 'AgX'
    try: scene.view_settings.look = 'AgX - Medium High Contrast'
    except TypeError: pass
    scene.view_settings.exposure = 0.55; scene.view_settings.gamma = 1.0


def compositor(scene, glow=1.0):
    """Lens glow around lamps plus a touch of vignette. Works on the linear image before tone mapping."""
    g = bpy.data.node_groups.get('BCN Post')
    if g is None:
        g = bpy.data.node_groups.new('BCN Post', 'CompositorNodeTree'); g.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
        n = g.nodes; l = g.links; rl = n.new('CompositorNodeRLayers'); out = n.new('NodeGroupOutput'); prev = rl.outputs['Image']
        for typ, thr, st, sz in (('Fog Glow', 1.4, .30, .55), ('Bloom', .9, .22, .30)):
            gl = n.new('CompositorNodeGlare'); i = gl.inputs
            i['Type'].default_value = typ; i['Quality'].default_value = 'High'; i['Threshold'].default_value = thr; i['Strength'].default_value = st * glow; i['Size'].default_value = sz
            if 'Maximum' in i: i['Clamp'].default_value = True; i['Maximum'].default_value = 40.0
            l.new(prev, i['Image']); prev = gl.outputs['Image']
        l.new(prev, out.inputs[0])
    scene.compositing_node_group = g; scene.render.use_compositing = True
    return g
