# Ambience for ad2.py (exec'd from it, uses its globals): a projector that throws a still onto the panel
# and the DAW backdrop (mostly where they are dark), procedural fog in front of the camera, and glimpse
# flashes of a still at a light blast's peak.
# Env: PROJ_IMAGES = "crypt;hall;sea" paths, GLIMPSE = image path
import random

def load_media(p):
    im = bpy.data.images.load(p)
    if p.lower().endswith(('.mp4', '.mov')): im.source = 'MOVIE'
    return im
MOVIE_SPEED = float(env.get('MOVIE_SPEED', '0.5'))   # clip frames per scene frame (24 fps clips: 0.8 is real time)
def drive_movie(user, im, f0, f1, speed=MOVIE_SPEED, d=1.0):
    """play a clip over scene frames f0..f1, forward then backward (ping-pong), linear keys on frame_offset"""
    n = im.frame_duration
    user.frame_duration = n; user.frame_start = 1; user.use_auto_refresh = True; user.use_cyclic = False
    edit = bpy.context.preferences.edit; i0 = edit.keyframe_new_interpolation_type
    edit.keyframe_new_interpolation_type = 'LINEAR'
    f, step = float(f0), 1
    while True:
        user.frame_offset = int(round(d - f)); user.keyframe_insert('frame_offset', frame=f)
        if f >= f1: break
        target = n if step > 0 else 1
        df = abs(target - d) / speed
        if f + df >= f1:
            d += step * (f1 - f) * speed; f = f1
        else:
            d, f, step = target, f + df, -step
    edit.keyframe_new_interpolation_type = i0

proj_paths = env['PROJ_IMAGES'].split(';')
proj_imgs = [load_media(p) for p in proj_paths]
projector = bpy.data.objects.new('Projector', None); sc.collection.objects.link(projector)
PF = 1.2            # projection focal factor: image half-width = distance / (2 * PF) * 2 ... ~2.5 m at 3 m
ASPECT = 16 / 9

# shared values (keyed): projection level, flicker, image mix
ctl = bpy.data.node_groups.new('Projection', 'ShaderNodeTree')
ctl.interface.new_socket('Color', in_out='INPUT', socket_type='NodeSocketColor')
ctl.interface.new_socket('Level', in_out='INPUT', socket_type='NodeSocketFloat')
ctl.interface.new_socket('Color', in_out='OUTPUT', socket_type='NodeSocketColor')
gi = ctl.nodes.new('NodeGroupInput'); go_ = ctl.nodes.new('NodeGroupOutput')
L = ctl.links.new
tc = ctl.nodes.new('ShaderNodeTexCoord'); tc.object = projector
sep = ctl.nodes.new('ShaderNodeSeparateXYZ'); L(tc.outputs['Object'], sep.inputs[0])
def mth(op, a, b=None, v=None):
    n = ctl.nodes.new('ShaderNodeMath'); n.operation = op
    for i, x in enumerate((a, b)):
        if x is None: continue
        if isinstance(x, (int, float)): n.inputs[i].default_value = x
        else: L(x, n.inputs[i])
    return n.outputs[0]
u = mth('ADD', mth('MULTIPLY', mth('DIVIDE', sep.outputs['X'], sep.outputs['Y']), PF), 0.5)
v = mth('ADD', mth('MULTIPLY', mth('DIVIDE', sep.outputs['Z'], sep.outputs['Y']), PF * ASPECT), 0.5)
comb = ctl.nodes.new('ShaderNodeCombineXYZ'); L(u, comb.inputs['X']); L(v, comb.inputs['Y'])
# soft round edge of the beam
du, dv = mth('SUBTRACT', u, 0.5), mth('SUBTRACT', v, 0.5)
r2 = mth('ADD', mth('MULTIPLY', du, du), mth('MULTIPLY', dv, dv))
vign = mth('POWER', mth('MAXIMUM', mth('SUBTRACT', 1.0, mth('MULTIPLY', r2, 3.0)), 0.0), 1.5)
# the stills, crossfaded by two keyed mixes
texs = []
for im in proj_imgs:
    t = ctl.nodes.new('ShaderNodeTexImage'); t.image = im; t.extension = 'CLIP'; L(comb.outputs[0], t.inputs[0]); texs.append(t)
    if im.source == 'MOVIE': drive_movie(t.image_user, im, 1, N)
mixA = ctl.nodes.new('ShaderNodeMix'); mixA.data_type = 'RGBA'; mixA.name = 'mixA'
L(texs[0].outputs['Color'], mixA.inputs['A']); L(texs[1].outputs['Color'], mixA.inputs['B'])
mixB = ctl.nodes.new('ShaderNodeMix'); mixB.data_type = 'RGBA'; mixB.name = 'mixB'
L(mixA.outputs['Result'], mixB.inputs['A']); L(texs[2 % len(texs)].outputs['Color'], mixB.inputs['B'])
flick = ctl.nodes.new('ShaderNodeValue'); flick.name = 'flicker'; flick.outputs[0].default_value = 1.0
# where the surface is dark the light shows; bright controls stay clean
bw = ctl.nodes.new('ShaderNodeRGBToBW'); L(gi.outputs['Color'], bw.inputs[0])
dark = mth('POWER', mth('SUBTRACT', 1.0, bw.outputs[0]), 2.0)
amt = mth('MULTIPLY', mth('MULTIPLY', mth('MULTIPLY', dark, vign), gi.outputs['Level']), flick.outputs[0])
scale = ctl.nodes.new('ShaderNodeMix'); scale.data_type = 'RGBA'; scale.blend_type = 'MULTIPLY'
scale.inputs['Factor'].default_value = 1.0
L(mixB.outputs['Result'], scale.inputs['A'])
amtc = ctl.nodes.new('ShaderNodeCombineColor'); L(amt, amtc.inputs[0]); L(amt, amtc.inputs[1]); L(amt, amtc.inputs[2])
L(amtc.outputs[0], scale.inputs['B'])
add = ctl.nodes.new('ShaderNodeMix'); add.data_type = 'RGBA'; add.blend_type = 'ADD'; add.inputs['Factor'].default_value = 1.0
L(gi.outputs['Color'], add.inputs['A']); L(scale.outputs['Result'], add.inputs['B'])
L(add.outputs['Result'], go_.inputs['Color'])

def add_projection(mat, level0):
    nt = mat.node_tree
    tex = [n for n in nt.nodes if n.type == 'TEX_IMAGE'][0]
    em = [n for n in nt.nodes if n.type == 'EMISSION'][0]
    g = nt.nodes.new('ShaderNodeGroup'); g.node_tree = ctl
    nt.links.new(tex.outputs['Color'], g.inputs['Color']); nt.links.new(g.outputs['Color'], em.inputs['Color'])
    g.inputs['Level'].default_value = level0
    return g.inputs['Level']
lvl_panel = add_projection(flat_mat, 0.0)
lvl_daw = add_projection(daw_mat, 0.0)
def key_level(f, panel, daw):
    for s, val in ((lvl_panel, panel), (lvl_daw, daw)):
        s.default_value = val; s.keyframe_insert('default_value', frame=f)
def key_mix(f, a, b):
    for name, val in (('mixA', a), ('mixB', b)):
        n = ctl.nodes[name]; n.inputs['Factor'].default_value = val; n.inputs['Factor'].keyframe_insert('default_value', frame=f)
def key_proj(f, loc):
    projector.location = loc; projector.keyframe_insert('location', frame=f)

PL = float(env.get('PROJ_LEVEL', '1.0'))
# The DAW backdrop carries the projection from bar 5 to the drop. The panel only gets two quick, gentle
# touches: the candlelight after the 28 s glimpse flash, and the bar-15 burst into the time echo.
panel_keys = {1: 0.0}
for f0, a in ((B(10) + 24, 0.55), (B(14), 0.45)):
    panel_keys.update({f0 - 1: 0.0, f0 + 4: a * PL, f0 + 16: a * PL, f0 + 38: 0.0})
daw_keys = {1: 0.0, B(4): 0.0, B(4) + 40: 0.9 * PL, D - 1: 0.9 * PL, D: 0.0}
for f in sorted(set(panel_keys) | set(daw_keys)):
    pk = sorted(panel_keys); dk = sorted(daw_keys)
    def at(keys, sk, f):
        lo = max([k for k in sk if k <= f]); hi = min([k for k in sk if k >= f] or [lo])
        return keys[lo] if hi == lo else keys[lo] + (keys[hi] - keys[lo]) * (f - lo) / (hi - lo)
    key_level(f, at(panel_keys, pk, f), at(daw_keys, dk, f))
key_mix(1, 0, 0); key_mix(B(4) - 10, 0, 0); key_mix(B(4) + 30, 1, 0); key_mix(B(10) - 20, 1, 0); key_mix(B(10) + 30, 1, 1)
# the projector drifts slowly (from the lower left to the upper right and back), a little nearer and further
for f, loc in ((1, (-0.7, -3.0, -0.2)), (B(4), (0.5, -2.6, 0.15)), (B(8), (-0.4, -3.2, 0.25)),
               (B(10), (0.6, -2.8, -0.1)), (B(13), (-0.3, -3.0, 0.1)), (D, (0.4, -2.5, 0.0))):
    key_proj(f, loc)
# projector flicker: a slight unsteady level, a new value every 3 frames
rnd = random.Random(7)
fl = ctl.nodes['flicker'].outputs[0]
for f in range(1, N + 1, 3):
    fl.default_value = 0.82 + 0.18 * rnd.random(); fl.keyframe_insert('default_value', frame=f)

# ---- veils: translucent sheets hanging between the plugin and the DAW, each showing a clip or still with
# soft edges; light only (adds). Behind the opaque plugin, so they never cover a control; at different depths,
# so they slide past each other as the camera moves. Each fades in and out on its own slow cycle.
VL = float(env.get('VEIL_LEVEL', '1.0'))
def veil(name, im, loc, width, drift, level_keys):
    m = bpy.data.materials.new(name); m.use_nodes = True; m.surface_render_method = 'BLENDED'
    nt = m.node_tree; nt.nodes.clear(); Ln = nt.links.new
    tcn = nt.nodes.new('ShaderNodeTexCoord')
    tx = nt.nodes.new('ShaderNodeTexImage'); tx.image = im; tx.extension = 'CLIP'
    Ln(tcn.outputs['UV'], tx.inputs[0])
    if im.source == 'MOVIE': drive_movie(tx.image_user, im, 1, N)
    # soft oval edge from the UVs
    sp = nt.nodes.new('ShaderNodeSeparateXYZ'); Ln(tcn.outputs['UV'], sp.inputs[0])
    def m_(op, a, b):
        n = nt.nodes.new('ShaderNodeMath'); n.operation = op
        for i, x in enumerate((a, b)):
            if isinstance(x, (int, float)): n.inputs[i].default_value = x
            else: Ln(x, n.inputs[i])
        return n.outputs[0]
    du_ = m_('MULTIPLY', m_('SUBTRACT', sp.outputs['X'], 0.5), 2.0); dv_ = m_('MULTIPLY', m_('SUBTRACT', sp.outputs['Y'], 0.5), 2.0)
    r = m_('ADD', m_('MULTIPLY', du_, du_), m_('MULTIPLY', dv_, dv_))
    edge = m_('POWER', m_('MAXIMUM', m_('SUBTRACT', 1.0, r), 0.0), 1.8)
    lvl = nt.nodes.new('ShaderNodeValue'); lvl.outputs[0].default_value = 0.0
    em = nt.nodes.new('ShaderNodeEmission'); Ln(tx.outputs['Color'], em.inputs['Color'])
    Ln(m_('MULTIPLY', edge, lvl.outputs[0]), em.inputs['Strength'])
    tr = nt.nodes.new('ShaderNodeBsdfTransparent'); ad = nt.nodes.new('ShaderNodeAddShader'); out = nt.nodes.new('ShaderNodeOutputMaterial')
    Ln(tr.outputs[0], ad.inputs[0]); Ln(em.outputs[0], ad.inputs[1]); Ln(ad.outputs[0], out.inputs['Surface'])
    for f, v in level_keys:
        lvl.outputs[0].default_value = v * VL; lvl.outputs[0].keyframe_insert('default_value', frame=f)
    ob = plane(name, width, width * 9 / 16, loc, m)   # all the sources are 16:9 (a movie's size is unknown until read)
    x0 = loc[0]
    ob.location.x = x0 - drift; ob.keyframe_insert('location', index=0, frame=1)
    ob.location.x = x0 + drift; ob.keyframe_insert('location', index=0, frame=N)
    return ob
def breathe(f0, f1, period, hi, lo=0.0, phase=0.0):
    """fade in at f0, then swell and sink every `period` frames, fade out by f1"""
    keys = [(1, 0.0), (f0, 0.0)]
    f = f0 + period * (0.5 + phase); up = True
    while f < f1 - period * 0.25:
        keys.append((int(f), hi if up else lo)); up = not up; f += period / 2
    keys += [(f1, 0.0)]
    return keys
crypt, throne, harp = proj_imgs[0], proj_imgs[1], proj_imgs[2 % len(proj_imgs)]
P2 = 2 * BAR   # one swell every two bars
veil('Veil crypt', crypt, (-0.4, 1.45, 0.2), 4.2, 0.25, breathe(B(4), B(10), P2, 0.55, 0.1, 0.25))
veil('Veil throne', throne, (0.5, 0.9, 0.05), 3.4, 0.35, breathe(B(4) + 20, B(12), P2, 0.6, 0.0))
veil('Veil harpsichord', harp, (-0.2, 0.55, -0.05), 3.0, 0.3, breathe(B(9), D, P2, 0.65, 0.05, 0.5))

# ---- fog: two sheets in front of the lens, drifting opposite ways; light only (adds) ----
prefs = bpy.context.preferences.edit; interp0 = prefs.keyframe_new_interpolation_type
FOG = float(env.get('FOG_LEVEL', '1.0'))
fog_levels = []
def fog_sheet(name, dist, scale, drift, wspeed, color, seed):
    m = bpy.data.materials.new(name); m.use_nodes = True; m.surface_render_method = 'BLENDED'
    nt = m.node_tree; nt.nodes.clear(); Ln = nt.links.new
    tcn = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping')
    Ln(tcn.outputs['Object'], mp.inputs['Vector'])
    mp.inputs['Location'].default_value = (seed, seed * 0.7, 0); mp.inputs['Location'].keyframe_insert('default_value', frame=1)
    mp.inputs['Location'].default_value = (seed + drift * N / 30, seed * 0.7 + 0.05 * N / 30, 0); mp.inputs['Location'].keyframe_insert('default_value', frame=N)
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.noise_dimensions = '4D'
    nz.inputs['Scale'].default_value = scale; nz.inputs['Detail'].default_value = 5; nz.inputs['Roughness'].default_value = 0.6
    nz.inputs['W'].default_value = 0; nz.inputs['W'].keyframe_insert('default_value', frame=1)
    nz.inputs['W'].default_value = wspeed * N / 30; nz.inputs['W'].keyframe_insert('default_value', frame=N)
    Ln(mp.outputs['Vector'], nz.inputs['Vector'])
    ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.color_ramp.elements[0].position = 0.52; ramp.color_ramp.elements[1].position = 0.85
    Ln(nz.outputs['Fac'], ramp.inputs['Fac'])
    em = nt.nodes.new('ShaderNodeEmission'); em.inputs['Color'].default_value = color
    mul = nt.nodes.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = 0.0
    Ln(ramp.outputs['Color'], mul.inputs[0]); Ln(mul.outputs[0], em.inputs['Strength'])
    tr = nt.nodes.new('ShaderNodeBsdfTransparent'); ad = nt.nodes.new('ShaderNodeAddShader')
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    Ln(tr.outputs[0], ad.inputs[0]); Ln(em.outputs[0], ad.inputs[1]); Ln(ad.outputs[0], out.inputs['Surface'])
    fog_levels.append(mul.inputs[1])
    w_ = dist * 36 / 30 * 1.3; h_ = w_ * 9 / 16 * 1.3
    me = bpy.data.meshes.new(name)
    me.from_pydata([(-w_/2, -h_/2, 0), (w_/2, -h_/2, 0), (w_/2, h_/2, 0), (-w_/2, h_/2, 0)], [], [(0, 1, 2, 3)])
    me.materials.append(m)
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob)
    ob.parent = cam; ob.location = (0, 0, -dist)
    return ob
prefs.keyframe_new_interpolation_type = 'LINEAR'
fog_sheet('Fog near', 0.45, 1.6, 0.06, 0.05, (0.35, 0.75, 0.85, 1), 3.1)
fog_sheet('Fog far', 1.1, 2.8, -0.04, 0.07, (0.3, 0.6, 0.8, 1), 8.7)
prefs.keyframe_new_interpolation_type = interp0
def key_fog(f, a):
    for s, k in zip(fog_levels, (0.28, 0.2)):
        s.default_value = a * k * FOG; s.keyframe_insert('default_value', frame=f)
key_fog(1, 0.0); key_fog(150, 0.0); key_fog(230, 1.0); key_fog(D - 1, 1.0); key_fog(D, 0.35); key_fog(N, 0.35)

# ---- glimpse flashes: a still on a sheet just in front of the lens, for a few frames at a blast's peak ----
gim = load_media(env['GLIMPSE'])
gm = bpy.data.materials.new('Glimpse'); gm.use_nodes = True; gm.surface_render_method = 'BLENDED'
nt = gm.node_tree; nt.nodes.clear()
gt = nt.nodes.new('ShaderNodeTexImage'); gt.image = gim
gem = nt.nodes.new('ShaderNodeEmission'); gem.inputs['Strength'].default_value = 0.0
gtr = nt.nodes.new('ShaderNodeBsdfTransparent'); gad = nt.nodes.new('ShaderNodeAddShader'); gout = nt.nodes.new('ShaderNodeOutputMaterial')
nt.links.new(gt.outputs['Color'], gem.inputs['Color']); nt.links.new(gtr.outputs[0], gad.inputs[0])
nt.links.new(gem.outputs[0], gad.inputs[1]); nt.links.new(gad.outputs[0], gout.inputs['Surface'])
gd = 0.3; gw = gd * 36 / 30 * 1.15; gh = gw * 9 / 16
me = bpy.data.meshes.new('Glimpse')
me.from_pydata([(-gw/2, -gh/2, 0), (gw/2, -gh/2, 0), (gw/2, gh/2, 0), (-gw/2, gh/2, 0)], [], [(0, 1, 2, 3)])
uvl = me.uv_layers.new(name='UVMap')
for i, c in enumerate([(0, 0), (1, 0), (1, 1), (0, 1)]): uvl.data[i].uv = c
me.materials.append(gm)
glimpse = bpy.data.objects.new('Glimpse', me); sc.collection.objects.link(glimpse)
glimpse.parent = cam; glimpse.location = (0, 0, -gd)
glimpse.hide_render = True; glimpse.keyframe_insert('hide_render', frame=1)
def flash(p, a=1.0):
    """a glimpse peaking at frame p: 2 frames up, 2 down, zooming in"""
    for fr, hide in ((p - 3, True), (p - 2, False), (p + 3, True)):
        glimpse.hide_render = hide; glimpse.keyframe_insert('hide_render', frame=fr)
    for fr, s in ((p - 2, 0.0), (p, 0.55 * a), (p + 1, 0.45 * a), (p + 3, 0.0)):
        gem.inputs['Strength'].default_value = s; gem.inputs['Strength'].keyframe_insert('default_value', frame=fr)
    for fr, sc_ in ((p - 2, 1.0), (p + 3, 1.12)):
        glimpse.scale = (sc_, sc_, 1); glimpse.keyframe_insert('scale', frame=fr)
GLIMPSE_AT = B(10) + 24
if gim.source == 'MOVIE':   # a short real-time run from late in the clip (the push-in is near the candles)
    drive_movie(gt.image_user, gim, GLIMPSE_AT - 4, GLIMPSE_AT + 4, speed=0.8, d=gim.frame_duration * 0.7)
flash(GLIMPSE_AT)
print('AMBIENCE ok')
