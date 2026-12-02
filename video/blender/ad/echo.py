# Time echo (post): each frame keeps a fading, slightly enlarged ghost of the frames before it (video
# feedback), building up from the first frame to the last; the frame after the range is untouched.
#   blender -b -P echo.py -- IN_DIR OUT_DIR FIRST LAST
import bpy, numpy as np, sys, os

a = sys.argv[sys.argv.index('--') + 1:]
src, dst, first, last = a[0], a[1], int(a[2]), int(a[3])
os.makedirs(dst, exist_ok=True)
ZOOM, G0, G1 = 1.018, 0.55, 0.88   # ghost growth per frame; ghost level at the start and at the end

prev = None
idx = None
n = last - first
for k, f in enumerate(range(first, last + 1)):
    im = bpy.data.images.load(os.path.join(src, '%05d.png' % f))
    w, h = im.size
    cur = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(cur); cur = cur.reshape(h, w, 4)
    bpy.data.images.remove(im)
    if idx is None:
        ys = np.clip(((np.arange(h) - h / 2) / ZOOM + h / 2).round().astype(int), 0, h - 1)
        xs = np.clip(((np.arange(w) - w / 2) / ZOOM + w / 2).round().astype(int), 0, w - 1)
        idx = (ys[:, None], xs[None, :])
    if prev is None:
        out = cur
    else:
        g = G0 + (G1 - G0) * (k / n) ** 1.5
        trail = prev[idx] * g
        out = cur.copy()
        out[..., :3] = np.maximum(cur[..., :3], trail[..., :3])
    prev = out
    o = bpy.data.images.new('o', w, h); o.pixels.foreach_set(out.ravel())
    o.filepath_raw = os.path.join(dst, '%05d.png' % f); o.file_format = 'PNG'; o.save()
    bpy.data.images.remove(o)
print('ECHO', first, last)
