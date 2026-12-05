# Donna Medina advert v2: the whole song (56.26 s, 88 BPM), Rogue Syntax open and end, the Donna Medina
# logo assembled from the SVG's own layers on the drop (bar 17).
# Run on the importer's .blend of the layer film:
#   blender -b ad2/import.blend -P ad2.py -- still F1,F2,.. OUTDIR | anim OUTDIR
# Env: FLAT_DIR (film --layers all frames), DAW_DIR (--screen daw --window off-right frames),
#      LOGO_DIR (the SVG's extracted _ImageN.png), SVG, RS_OPEN, RS_END (png), FONT, TAKE7 (.rsrec), SAMPLES
import bpy, sys, os, math, re, struct, mathutils

args = sys.argv[sys.argv.index('--') + 1:]
mode = args[0]
env = os.environ
sc = bpy.context.scene
for n in ('Cube', 'Light'):
    if n in bpy.data.objects: bpy.data.objects.remove(bpy.data.objects[n])
N = sc.frame_end
BAR = 30 * 4 * 60 / 88.0
BEAT = BAR / 4
def B(k): return 1 + round(k * BAR)       # scene frame of the downbeat k bars after the song start
def T(t): return 1 + round(t * 30)        # scene frame at song time t
V = mathutils.Vector
PW, PH = 2.0, 2.0 * 542 / 1248            # the plugin plane, m
def px(ex, ey): return (ex / 1248.0 * PW - PW / 2, (0.5 - ey / 542.0) * PH)

w = sc.world or bpy.data.worlds.new('W'); sc.world = w
w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (0, 0, 0, 1)

def plane(name, wdt, hgt, loc, mat, uvr=(0, 0, 1, 1)):
    me = bpy.data.meshes.new(name)
    me.from_pydata([(-wdt/2, 0, -hgt/2), (wdt/2, 0, -hgt/2), (wdt/2, 0, hgt/2), (-wdt/2, 0, hgt/2)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new(name='UVMap')
    u0, v0, u1, v1 = uvr
    for i, c in enumerate([(u0, v0), (u1, v0), (u1, v1), (u0, v1)]): uv.data[i].uv = c
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob); ob.location = loc
    return ob

def emission_mat(name, image, alpha=False, opacity=1.0, seq_frames=0, strength=1.0):
    """image (or None for flat black) -> emission; returns (material, emission node)"""
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    em = nt.nodes.new('ShaderNodeEmission'); em.inputs['Strength'].default_value = strength
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    if image is None:
        em.inputs['Color'].default_value = (0, 0, 0, 1)
        nt.links.new(em.outputs[0], out.inputs['Surface']); return m, em
    tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = image; tex.extension = 'CLIP'
    if seq_frames:
        tex.image_user.frame_duration = seq_frames; tex.image_user.frame_start = 1
        tex.image_user.frame_offset = -1; tex.image_user.use_auto_refresh = True
    nt.links.new(tex.outputs['Color'], em.inputs['Color'])
    if not alpha:
        nt.links.new(em.outputs[0], out.inputs['Surface']); return m, em
    m.surface_render_method = 'BLENDED'
    tr = nt.nodes.new('ShaderNodeBsdfTransparent'); mix = nt.nodes.new('ShaderNodeMixShader')
    mul = nt.nodes.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = opacity
    nt.links.new(tex.outputs['Alpha'], mul.inputs[0]); nt.links.new(mul.outputs[0], mix.inputs['Fac'])
    nt.links.new(tr.outputs[0], mix.inputs[1]); nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs['Surface'])
    return m, em

def key_strength(em, f, v):
    em.inputs['Strength'].default_value = v
    em.inputs['Strength'].keyframe_insert('default_value', frame=f)

def seq(dirname):
    im = bpy.data.images.load(os.path.join(dirname, '00000.png')); im.source = 'SEQUENCE'; return im

# ---- the plugin: one opaque plane of the whole editor (no grain, the rings stay on their knobs) ----
flat_mat, flat_em = emission_mat('Plugin flat', seq(env['FLAT_DIR']), seq_frames=N)
flat = plane('Plugin flat', PW, PH, (0, 0, 0), flat_mat)
bpy.data.objects['UI base'].hide_render = True

# the upper layers, only for the quick "whoomp": they burst off the panel and slam back
UPPER = ['UI displays', 'UI art', 'UI controls', 'UI overlays']
for name in UPPER: bpy.data.objects[name].hide_render = True
BLASTS = []   # (whoomp frame, size): a light blast that peaks as the layers land, hiding the swap to the flat plane
def whoomp(f, blast=1.0):
    BLASTS.append((f, blast))
    for i, name in enumerate(UPPER, 1):
        ob = bpy.data.objects[name]
        # fast out (3 frames), a short hold, then back about 3x slower (18 frames)
        for fr, hide in ((f - 1, True), (f, False), (f + 25, True)):
            ob.hide_render = hide; ob.keyframe_insert('hide_render', frame=fr)
        for fr, g in ((f, 0.0), (f + 3, 0.075 * i), (f + 6, 0.07 * i), (f + 24, 0.0)):
            ob.location.y = -0.001 * i - g; ob.keyframe_insert('location', index=1, frame=fr)

# ---- DAW backdrop ----
daw_mat, daw_em = emission_mat('DAW backdrop', seq(env['DAW_DIR']), seq_frames=N, strength=0.0)
plane('DAW backdrop', 6.4, 3.6, (0.3, 2.0, 0.15), daw_mat)
def daw_glow(f, v): key_strength(daw_em, f, v)
def plugin_level(f, v): key_strength(flat_em, f, v)

# ---- logo stages (away from the plugin; a black card behind each gives depth of field a surface) ----
black, _ = emission_mat('Black card', None)
RSX, DMX = -30.0, 30.0
plane('RS card', 12, 6, (RSX, 0.05, 0), black)
plane('DM card', 12, 6, (DMX, 0.05, 0), black)

def png_plane(name, path, width, loc, strength=0.0):
    im = bpy.data.images.load(path)
    m, em = emission_mat(name, im, alpha=True, strength=strength)
    ob = plane(name, width, width * im.size[1] / im.size[0], loc, m)
    return ob, em

rs_open, rs_open_em = png_plane('RS open', env['RS_OPEN'], 0.62, (RSX, 0, 0))
key_strength(rs_open_em, 1, 0.0); key_strength(rs_open_em, 12, 0.0); key_strength(rs_open_em, 36, 1.0)
key_strength(rs_open_em, 118, 1.0); key_strength(rs_open_em, 146, 0.0)

# Donna Medina logo: the SVG's layers in their order, each a plane; SVG units -> m
svg = open(env['SVG'], encoding='utf-8').read()
VBW, VBH = 5175.0, 1157.0
LS = 2.0 / VBW
MOS = 0.55   # the mosaic panels' level (blending in linear light brightens them)
def svg_xy(x, y): return (DMX + (x - VBW / 2) * LS, -(y - VBH / 2) * LS + 0.12)
layers = []   # (object, emission node, kind)
order = re.findall(r'<use xlink:href="#(_Image\d+)"([^>]*)/>|<text x="([\d.]+)px" y="([\d.]+)px"[^>]*font-size:([\d.]+)px[^>]*>(.)<tspan x="([^"]+)"[^>]*>([^<]+)</tspan>', svg)
gtrans = re.findall(r'<g transform="matrix\(1,0,0,([\d.]+),[-\de.]+,([\d.]+)\)">', svg)  # the two text groups
font = bpy.data.fonts.load(env['FONT'])
text_i = 0
for m in order:
    if m[0]:
        iid, attrs = m[0], m[1]
        num = lambda k: float(re.search(k + r'="([-\d.]+)', attrs).group(1))
        x, y, wd, ht = num('x'), num('y'), num('width'), num('height')
        a = d = 1.0; e = f = 0.0
        t = re.search(r'matrix\(([-\d.e]+),0,0,([-\d.e]+),([-\d.e]+),([-\d.e]+)\)', attrs)
        if t: a, d, e, f = map(float, t.groups())
        op = re.search(r'opacity="([\d.]+)"', attrs)
        opacity = float(op.group(1)) if op else (0.06 if iid == '_Image11' else 1.0)
        x0, y0, W_, H_ = a * x + e, d * y + f, a * wd, d * ht
        # the SVG's viewBox crops the layers (the mosaics are scaled far past the frame)
        cx0, cy0 = max(x0, 0.0), max(y0, 0.0)
        cx1, cy1 = min(x0 + W_, VBW), min(y0 + H_, VBH)
        uvr = ((cx0 - x0) / W_, 1 - (cy1 - y0) / H_, (cx1 - x0) / W_, 1 - (cy0 - y0) / H_)
        cx, cz = svg_xy((cx0 + cx1) / 2, (cy0 + cy1) / 2)
        im = bpy.data.images.load(os.path.join(env['LOGO_DIR'], iid + '.png'))
        mat, em = emission_mat('DM ' + iid, im, alpha=True, opacity=opacity * (0.4 if iid == '_Image11' else 1.0), strength=MOS if iid in ('_Image2', '_Image5', '_Image6') else 1.0)
        ob = plane('DM ' + iid, (cx1 - cx0) * LS, (cy1 - cy0) * LS, (cx, 0, cz), mat, uvr)
        layers.append((ob, em, iid))
    else:
        x0, base, size, first, xs, rest = float(m[2]), float(m[3]), float(m[4]), m[5], m[6], m[7]
        sy, oy = map(float, gtrans[text_i]); text_i += 1
        xs = [x0] + [float(v.replace('px', '')) for v in xs.split()]
        chars = first + rest
        letters = []
        for ch, xx in zip(chars, xs):
            if ch == ' ': continue
            cu = bpy.data.curves.new('DM ' + ch, 'FONT'); cu.body = ch; cu.font = font; cu.size = size * LS * float(env.get('TEXT_SCALE', '1.3'))
            mat, em = emission_mat('DM text %s %d' % (ch, len(layers)), None)
            em.inputs['Color'].default_value = (1, 1, 1, 1); em.inputs['Strength'].default_value = 1.0
            cu.materials.append(mat)
            ob = bpy.data.objects.new('DM text ' + ch, cu); sc.collection.objects.link(ob)
            lx, lz = svg_xy(xx, base * sy + oy)
            ob.location = (lx, -0.035 if text_i == 2 else 0, lz); ob.rotation_euler = (math.pi / 2, 0, 0); ob.scale = (1, sy, 1)
            letters.append((ob, em))
        layers.append((letters, None, 'title' if text_i == 1 else 'subtitle'))
print('DM layers', [k for _, _, k in layers])

D = B(16)                      # the drop: bar 17 downbeat
def objs(entry): return [o for o, _ in entry[0]] if isinstance(entry[0], list) else [entry[0]]
for i, entry in enumerate(layers):
    if entry[2] == 'subtitle': continue
    for ob in objs(entry):
        fy = -0.002 * i; ob.location.y = fy
        start_y = fy - (0.9 + 0.11 * i)
        s0 = ob.scale.copy()
        ob.location.y = start_y; ob.keyframe_insert('location', index=1, frame=D)
        ob.location.y = fy + (start_y - fy) * 0.12; ob.keyframe_insert('location', index=1, frame=D + 4)
        ob.location.y = fy; ob.keyframe_insert('location', index=1, frame=D + 8)
        ob.scale = s0 * 1.18; ob.keyframe_insert('scale', frame=D)
        ob.scale = s0; ob.keyframe_insert('scale', frame=D + 8)
def em_of(iid): return [em for ob, em, k in layers if k == iid][0]
# flash of the glows as it locks, then they settle; the orange title glow breathes
for iid in ('_Image9', '_Image10', '_Image12'):
    key_strength(em_of(iid), D, 0.5); key_strength(em_of(iid), D + 8, 5.0); key_strength(em_of(iid), D + 32, 0.7 if iid == '_Image10' else 1.0)
f, hi = D + 32 + int(2 * BEAT), True
while f < N:
    key_strength(em_of('_Image10'), f, 1.0 if hi else 0.7); hi = not hi; f += int(2 * BEAT)
# the mosaic panels flicker on the last notes (take 7, the only part still playing after the drop)
def note_ons(path):
    d = open(path, 'rb').read()
    _, _, sr, _, ss = struct.unpack_from('<8sIdiI', d, 0); p = 28 + 32 + ss; pos = 0; ons = []
    while p < len(d):
        h = struct.unpack_from('<qiIdddiiii', d, p); p += 56
        p += 16 * h[8]
        for k in range(h[9]):
            ty, off = struct.unpack_from('<ii', d, p); p += 28
            if ty == 0: ons.append((pos + off) / sr)
        pos += h[1]
    return ons
last = -99
for t in note_ons(env['TAKE7']):
    fr = T(t)
    if fr <= D + 10 or fr - last < 4: continue
    last = fr
    for iid in ('_Image5', '_Image6', '_Image2'):
        em = em_of(iid); key_strength(em, fr - 1, MOS); key_strength(em, fr + 1, MOS * 2); key_strength(em, fr + 9, MOS)
# the subtitle settles in letter by letter as the sound dies (~49.5 s)
sub = [e for e in layers if e[2] == 'subtitle'][0][0]
S0 = D + round(2 * BEAT)   # half a bar after the logo locks
for k, (ob, em) in enumerate(sub):
    f0 = S0 + 2 * k
    key_strength(em, 1, 0.0); key_strength(em, f0, 0.0); key_strength(em, f0 + 8, 1.0)
    for fr, hide in ((1, True), (f0, False)):  # zero emission renders black, not invisible
        ob.hide_render = hide; ob.keyframe_insert('hide_render', frame=fr)
    z = ob.location.z
    ob.location.z = z + 0.012; ob.keyframe_insert('location', index=2, frame=f0)
    ob.location.z = z; ob.keyframe_insert('location', index=2, frame=f0 + 8)
# the company signs it: Rogue Syntax small under the logo (~50.5 s)
rs_end, rs_end_em = png_plane('RS end', env['RS_END'], 0.5, (DMX, 0, -0.42))
key_strength(rs_end_em, 1, 0.0); key_strength(rs_end_em, T(50.5), 0.0); key_strength(rs_end_em, T(51.4), 1.0)

# ---- camera ----
aim = bpy.data.objects.new('Aim', None); sc.collection.objects.link(aim)
cam = bpy.data.objects['Camera']; sc.camera = cam
cam.data.type = 'PERSP'; cam.data.dof.use_dof = True
tc = cam.constraints.new('TRACK_TO'); tc.target = aim; tc.track_axis = 'TRACK_NEGATIVE_Z'; tc.up_axis = 'UP_Y'
def cam_key(f, c, a, lens, fstop):
    cam.location = c; cam.keyframe_insert('location', frame=f)
    aim.location = a; aim.keyframe_insert('location', frame=f)
    cam.data.lens = lens; cam.data.keyframe_insert('lens', frame=f)
    cam.data.dof.aperture_fstop = fstop; cam.data.dof.keyframe_insert('aperture_fstop', frame=f)
    cam.data.dof.focus_distance = (V(c) - V(a)).length; cam.data.dof.keyframe_insert('focus_distance', frame=f)
def shot(f0, f1, c0, c1, a0, a1, lens=35, fstop=1.4):
    cam_key(f0, c0, a0, lens, fstop); cam_key(f1, c1, a1, lens, fstop)
def close(f0, f1, ex, ey, d=1, dist=0.9, fstop=1.2):
    x, z = px(ex, ey)
    shot(f0, f1, (x - 0.05 * d, -dist, z + 0.10), (x + 0.05 * d, -dist + 0.06, z + 0.07),
         (x - 0.02 * d, 0, z), (x + 0.02 * d, 0, z), lens=50, fstop=fstop)

# 0. Rogue Syntax on black over the quiet intro (0-5 s)
shot(1, 150, (RSX, -3.5, 0.02), (RSX, -3.2, 0.0), (RSX, 0, 0), (RSX, 0, 0), lens=50, fstop=4)
# 1. The plugin emerges from the dark: two slow close-ups lit by its own displays (5-10.9 s)
plugin_level(1, 0.0); plugin_level(151, 0.0); plugin_level(232, 1.0)
daw_glow(1, 0.0); daw_glow(B(4), 0.0); daw_glow(B(4) + 70, 0.45)
close(151, 245, 678, 329, 1, dist=1.0)
close(246, B(4) - 1, 88, 334, -1, dist=1.0)
# 2. Bar 5: whoomp, pull back to the whole plugin over the DAW (bars 5-6)
whoomp(B(4), 0.75)
shot(B(4), B(6) - 1, (0.1, -1.5, 0.1), (0.15, -2.6, 0.05), (0.05, 0, 0.02), (0.05, 0, 0.0))
# 3. Glide (bars 7-8)
shot(B(6), B(8) - 1, (-1.0, -2.35, -0.38), (0.8, -2.3, 0.3), (-0.25, 0, -0.05), (0.25, 0, 0.0))
# 4. Close-ups, a cut every half bar: FILTER, LFOs, scope, DELAY MIX (bars 9-10)
for i, (ex, ey) in enumerate([(842, 194), (528, 329), (1078, 264), (1183, 502)]):
    close(B(8 + 0.5 * i), B(8 + 0.5 * (i + 1)) - 1, ex, ey, 1 if i % 2 == 0 else -1)
# 5. Orbit, whoomp on the bar-11 downbeat (bars 11-12)
R = 2.5
def orbit(deg, h): return (R * math.sin(math.radians(deg)), -R * math.cos(math.radians(deg)), h)
whoomp(B(10))
shot(B(10), B(12) - 1, orbit(38, 0.05), orbit(-14, 0.4), (0.05, 0, 0.0), (-0.05, 0, 0.0))
# 6. The plugin's own logo, to plant the name (bar 13)
lx, lz = px(1078, 39)
shot(B(12), B(13) - 1, (lx - 0.12, -1.05, lz - 0.05), (lx + 0.08, -0.95, lz), (lx - 0.04, 0, lz), (lx + 0.03, 0, lz), lens=50, fstop=1.4)
# 7. Faster: a cut on every beat (bar 14): envelopes, step buttons, master, mod osc
for i, (ex, ey) in enumerate([(88, 334), (308, 484), (1038, 359), (498, 114)]):
    close(B(13 + 0.25 * i), B(13 + 0.25 * (i + 1)) - 1, ex, ey, 1 if i % 2 == 0 else -1, dist=0.8)
# 8. The climax: whoomp on bar 15, then a push in that speeds up into the drop (bars 15-16)
whoomp(B(14), 0.8)
whoomp(B(15), 0.9)   # closes the time echo (bars 15-16, added in post)
cam_key(B(14), (-0.35, -3.2, 0.35), (0.0, 0, 0.0), 35, 1.4)
cam_key(B(15), (-0.2, -2.4, 0.22), (0.0, 0, 0.0), 35, 1.4)
cam_key(B(16) - 1, (0.05, -1.1, 0.06), (0.05, 0, 0.0), 35, 1.4)
# 9. The drop: cut to black, the Donna Medina logo slams together and hovers to the end
shot(D, N, (DMX - 0.05, -4.3, 0.02), (DMX + 0.05, -3.7, -0.04), (DMX, 0, -0.08), (DMX, 0, -0.1), lens=50, fstop=4)

if 'AMBIENCE' in env:   # projections, fog, glimpse flashes (ambience.py)
    exec(open(env['AMBIENCE'], encoding='utf-8').read())

# ---- render settings, glow ----
sc.render.engine = 'BLENDER_EEVEE'
sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
sc.view_settings.view_transform = 'Standard'
sc.eevee.taa_render_samples = int(env.get('SAMPLES', '32'))
ng = bpy.data.node_groups.new('Ad comp', 'CompositorNodeTree'); sc.compositing_node_group = ng
rl = ng.nodes.new('CompositorNodeRLayers'); gl = ng.nodes.new('CompositorNodeGlare'); go = ng.nodes.new('NodeGroupOutput')
ng.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
gl.inputs['Type'].default_value = 'Bloom'; gl.inputs['Quality'].default_value = 'High'
gl.inputs['Threshold'].default_value = 0.85; gl.inputs['Strength'].default_value = 0.3; gl.inputs['Size'].default_value = 0.5
ex = ng.nodes.new('CompositorNodeExposure')
lift = ng.nodes.new('ShaderNodeMix'); lift.data_type = 'RGBA'; lift.blend_type = 'ADD'
lift.inputs['B'].default_value = (0.35, 0.75, 1.0, 1.0)   # A/B sockets of the RGBA variant
ng.links.new(rl.outputs['Image'], gl.inputs['Image']); ng.links.new(gl.outputs['Image'], ex.inputs['Image'])
ng.links.new(ex.outputs['Image'], lift.inputs['A'])
# from the drop on, a gamma on the whole frame: the logo's see-through layers blend in linear light,
# which lifts its darks and thins its colours against the art (END_GAMMA 1.35 matches dmlogo_big.png)
gam = ng.nodes.new('ShaderNodeGamma')   # Blender 5's compositor gamma
ng.links.new(lift.outputs['Result'], gam.inputs['Color']); ng.links.new(gam.outputs['Color'], go.inputs[0])
def keyin(sock, fr, v): sock.default_value = v; sock.keyframe_insert('default_value', frame=fr)
keyin(gam.inputs['Gamma'], 1, 1.0); keyin(gam.inputs['Gamma'], D - 1, 1.0); keyin(gam.inputs['Gamma'], D, float(env.get('END_GAMMA', '1.35')))
# light blasts: build through the whoomp's return, peak for 2 frames as the layers land (f+24, the swap
# to the flat plane at f+25), then fall away fast
for f, a in BLASTS:
    p = f + 24
    for fr, e, s, t, k in ((f + 8, 0.0, 0.3, 0.85, 0.0), (p - 7, 0.4 * a, 0.45, 0.75, 0.0),
                           (p - 1, 2.0 * a, 2.4, 0.25, 0.06 * a), (p + 1, 2.0 * a, 2.4, 0.25, 0.06 * a),
                           (p + 5, 0.6 * a, 1.0, 0.55, 0.0), (p + 16, 0.0, 0.3, 0.85, 0.0)):
        keyin(ex.inputs['Exposure'], fr, e); keyin(gl.inputs['Strength'], fr, s)
        keyin(gl.inputs['Threshold'], fr, t); keyin(lift.inputs['Factor'], fr, k)
if not BLASTS: keyin(lift.inputs['Factor'], 1, 0.0)
sc.render.use_compositing = True; sc.render.use_sequencer = False
sc.render.image_settings.file_format = 'PNG'
if mode == 'still':
    for fr in args[1].split(','):
        sc.frame_set(int(fr)); sc.render.filepath = os.path.join(args[2], 'still_%04d.png' % int(fr))
        bpy.ops.render.render(write_still=True)
else:
    sc.render.filepath = args[1].rstrip('/') + '/#####'
    if 'FRAMES' in env: sc.frame_start, sc.frame_end = map(int, env['FRAMES'].split('-'))
    bpy.ops.render.render(animation=True)
print('RENDERED')
