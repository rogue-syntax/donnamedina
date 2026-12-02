# Caption cards for the advert, rendered as their own layer (1920x1080 on black, with bloom) and added
# over the finished frames by capcomp.py. Text types in scrambled like the plugin's CONTROL readout,
# then glitches out from the end.
#   blender -b --factory-startup -P captions.py -- OUTDIR all|F1,F2,...
# Env: FONT_B, FONT_R (DejaVu Sans Mono Bold / Book)
import bpy, sys, os, random

args = sys.argv[sys.argv.index('--') + 1:]
out, which = args[0], args[1]
os.makedirs(out, exist_ok=True)
BAR = 30 * 4 * 60 / 88.0
def B(k): return 1 + round(k * BAR)

CYAN, PEACH = (0.1, 0.8, 1.0, 1), (1.0, 0.8, 0.6, 1)
# a card: lines of (text, x, y, size, colour, strength, bold, start frame); end frame; lines go out together
CARDS = [
    ([('LONG, RICH PLUCKS', -7.2, -2.55, 0.62, CYAN, 2.0, True, B(4.25)),
      ('PUNCTUATING BASS', -7.2, -3.3, 0.62, CYAN, 2.0, True, B(4.5)),
      ('FM MAYHEM', -7.2, -4.05, 0.62, CYAN, 2.0, True, B(4.75))], B(5.75)),
    ([('64-VOICE POLYPHONY', -7.2, -2.9, 0.6, CYAN, 2.0, True, B(6.25)),
      ('every note rings true', -7.2, -3.6, 0.3, PEACH, 1.3, False, B(6.5))], B(7.75)),
    ([('3 ENVELOPES · 3 LFOs', -7.2, -2.9, 0.6, CYAN, 2.0, True, B(8.5)),
      ('from modulation depth to stereo panning', -7.2, -3.6, 0.3, PEACH, 1.3, False, B(8.75))], B(9.75)),
    ([('DUAL-OSCILLATOR FM', -7.2, -2.9, 0.6, CYAN, 2.0, True, B(10.5)),
      ('BEAT-SYNCED DETUNE', -7.2, -3.6, 0.42, PEACH, 1.5, True, B(10.75))], B(11.75)),
]
# bar 14: one word per beat cut, each replacing the last
words = ['MAKE.', 'SOMETHING.', 'HAUNTINGLY.', 'BEAUTIFUL.']
for i, w in enumerate(words):
    CARDS.append(([(w, -7.2, -3.3, 1.0, CYAN, 2.2, True, B(13 + 0.25 * i))], B(13 + 0.25 * (i + 1)) - 1))

TYPE, SCRAMBLE, OUTF = 1.0, 4, 8      # frames per letter, frames a letter scrambles, glitch-out length
GLYPHS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789#@%&*+=/<>'

FAST = (0.5, 3, 5)   # for the one-beat words
def line_text(text, start, end, f, TYPE=TYPE, SCRAMBLE=SCRAMBLE, OUTF=OUTF):
    """the line as shown at frame f, or None"""
    if f < start or f > end: return None
    rnd = random.Random(f * 7919 + start)
    chars = []
    for i, ch in enumerate(text):
        t_in = start + i * TYPE
        if f < t_in: chars.append(' '); continue
        if ch == ' ': chars.append(' '); continue
        # going out: letters scramble and vanish from the end
        t_out = end - OUTF + (len(text) - 1 - i) * OUTF / max(len(text), 1)
        if f >= end - OUTF and f >= t_out:
            chars.append(rnd.choice(GLYPHS) if f < t_out + 2 else ' '); continue
        chars.append(rnd.choice(GLYPHS) if f < t_in + SCRAMBLE else ch)
    s = ''.join(chars).rstrip()
    return s or None

sc = bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
cam_data = bpy.data.cameras.new('C'); cam_data.type = 'ORTHO'; cam_data.ortho_scale = 16
cam = bpy.data.objects.new('C', cam_data); sc.collection.objects.link(cam); cam.location = (0, 0, 10); sc.camera = cam
w = bpy.data.worlds.new('W'); sc.world = w; w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (0, 0, 0, 1)
fonts = {True: bpy.data.fonts.load(os.environ['FONT_B']), False: bpy.data.fonts.load(os.environ['FONT_R'])}

objs = []   # (object, text, start, end)
for lines, end in CARDS:
    for text, x, y, size, col, strength, bold, start in lines:
        cu = bpy.data.curves.new('t', 'FONT'); cu.font = fonts[bold]; cu.size = size; cu.body = ' '
        m = bpy.data.materials.new('t'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
        em = nt.nodes.new('ShaderNodeEmission'); em.inputs['Color'].default_value = col; em.inputs['Strength'].default_value = strength
        o_ = nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(em.outputs[0], o_.inputs['Surface'])
        cu.materials.append(m)
        ob = bpy.data.objects.new('t', cu); sc.collection.objects.link(ob); ob.location = (x, y, 0)
        objs.append((ob, text, start, end, FAST if end - start < 25 else (TYPE, SCRAMBLE, OUTF)))

sc.render.engine = 'BLENDER_EEVEE'
sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
sc.view_settings.view_transform = 'Standard'
sc.eevee.taa_render_samples = 16
ng = bpy.data.node_groups.new('Cap comp', 'CompositorNodeTree'); sc.compositing_node_group = ng
rl = ng.nodes.new('CompositorNodeRLayers'); gl = ng.nodes.new('CompositorNodeGlare'); go = ng.nodes.new('NodeGroupOutput')
ng.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
gl.inputs['Type'].default_value = 'Bloom'; gl.inputs['Quality'].default_value = 'High'
gl.inputs['Threshold'].default_value = 0.6; gl.inputs['Strength'].default_value = 0.5; gl.inputs['Size'].default_value = 0.5
ng.links.new(rl.outputs['Image'], gl.inputs['Image']); ng.links.new(gl.outputs['Image'], go.inputs[0])
sc.render.use_compositing = True
sc.render.image_settings.file_format = 'PNG'

frames = sorted({f for _, _, s, e, _ in objs for f in range(s, e + 1)}) if which == 'all' else [int(x) for x in which.split(',')]
for f in frames:
    any_ = False
    for ob, text, start, end, tm in objs:
        t = line_text(text, start, end, f, *tm)
        ob.hide_render = t is None
        if t: ob.data.body = t; any_ = True
    if not any_: continue
    sc.render.filepath = os.path.join(out, '%05d.png' % f)
    bpy.ops.render.render(write_still=True)
print('CAPTIONS', len(frames))
