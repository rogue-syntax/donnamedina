# Add the caption layer (captions.py) over finished frames: a soft dark shadow under the letters (so they
# read over the bright panel), then the captions' light added on top.
#   blender -b --factory-startup -P capcomp.py -- CAP_DIR OUT_DIR "dir|first|last;dir|first|last"
# The base frame for frame f comes from the first source whose range holds f.
import bpy, numpy as np, sys, os, glob

a = sys.argv[sys.argv.index('--') + 1:]
cap_dir, out_dir, spec = a[0], a[1], a[2]
os.makedirs(out_dir, exist_ok=True)
srcs = [(d, int(f0), int(f1)) for d, f0, f1 in (s.split('|') for s in spec.split(';'))]
SHADOW, R = 0.6, 14

def load(p):
    im = bpy.data.images.load(p); w, h = im.size
    px = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(px); bpy.data.images.remove(im)
    return px.reshape(h, w, 4)
def box(x, r):
    for ax in (0, 1):
        c = np.cumsum(np.pad(x, [(r + 1, r) if i == ax else (0, 0) for i in range(2)], mode='edge'), axis=ax)
        x = (np.take(c, range(2 * r + 1, c.shape[ax]), axis=ax) - np.take(c, range(0, c.shape[ax] - 2 * r - 1), axis=ax)) / (2 * r + 1)
    return x
n = 0
for p in sorted(glob.glob(os.path.join(cap_dir, '*.png'))):
    f = int(os.path.basename(p)[:5])
    src = next(d for d, f0, f1 in srcs if f0 <= f <= f1)
    base = load(os.path.join(src, '%05d.png' % f)); cap = load(p)
    cover = np.clip(cap[..., :3].max(axis=2) * 1.5, 0, 1)
    sh = box(box(cover, R), R) * SHADOW
    out = base.copy()
    out[..., :3] = np.clip(base[..., :3] * (1 - sh[..., None]) + cap[..., :3], 0, 1)
    h, w = out.shape[:2]
    o = bpy.data.images.new('o', w, h); o.pixels.foreach_set(out.ravel())
    o.filepath_raw = os.path.join(out_dir, '%05d.png' % f); o.file_format = 'PNG'; o.save(); bpy.data.images.remove(o)
    n += 1
print('CAPCOMP', n)
