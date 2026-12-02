# Encode frame segments plus the soundtrack to an H.264 mp4 (Blender VSE).
#   blender -b --factory-startup -P encode.py -- SOUNDTRACK.mp3 "dir|count|first;..." OUT.mp4 FRAMES
# Paths inside the segment string must be Windows style (C:/...): Git Bash /c/... paths crash Blender.
# AUDIO_START (env, seconds) shifts the audio.
import bpy, aud, sys, os
mp3, frames, out, n = sys.argv[-4], sys.argv[-3], sys.argv[-2], int(sys.argv[-1])
trimmed = os.path.join(os.path.dirname(out), 'mix_trimmed.wav')
snd = aud.Sound(mp3).resample(48000, False).limit(0.027 + float(os.environ.get('AUDIO_START', '0')), 0.027 + float(os.environ.get('AUDIO_START', '0')) + n / 30.0)
snd.write(trimmed, rate=48000, channels=aud.CHANNELS_STEREO, format=aud.FORMAT_S16, container=aud.CONTAINER_WAV)
sc = bpy.context.scene
sc.render.fps = 30; sc.render.fps_base = 1
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1920, 1080, 100
sc.frame_start, sc.frame_end = 1, n
se = sc.sequence_editor_create()
strips = se.strips if hasattr(se, 'strips') else se.sequences
at = 1
for k, part in enumerate(frames.split(';')):
    bits = part.split('|'); d, c = bits[0], int(bits[1]); first = int(bits[2]) if len(bits) > 2 else 0
    img = strips.new_image('shot%d' % k, os.path.join(d, '%05d.png' % first), 1, at)
    for i in range(first + 1, first + c): img.elements.append('%05d.png' % i)
    at += c
assert at - 1 == n, (at, n)
snd_strip = strips.new_sound('mix', trimmed, 2, 1)
fade = int(os.environ.get('FADE_OUT', '0'))
if fade:
    try:
        blk = strips.new_effect(name='black', type='COLOR', channel=3, frame_start=n - fade + 1, length=fade)
    except TypeError:
        blk = strips.new_effect(name='black', type='COLOR', channel=3, frame_start=n - fade + 1, frame_end=n + 1)
    blk.color = (0, 0, 0); blk.blend_type = 'ALPHA_OVER'
    blk.blend_alpha = 0.0; blk.keyframe_insert('blend_alpha', frame=n - fade + 1)
    blk.blend_alpha = 1.0; blk.keyframe_insert('blend_alpha', frame=n)
    snd_strip.volume = 1.0; snd_strip.keyframe_insert('volume', frame=n - fade + 1)
    snd_strip.volume = 0.0; snd_strip.keyframe_insert('volume', frame=n)
ims = sc.render.image_settings
if hasattr(ims, 'media_type'): ims.media_type = 'VIDEO'
ims.file_format = 'FFMPEG'
ff = sc.render.ffmpeg
ff.format = 'MPEG4'; ff.codec = 'H264'; ff.constant_rate_factor = 'HIGH'; ff.ffmpeg_preset = 'GOOD'
ff.audio_codec = 'AAC'; ff.audio_bitrate = 256; ff.audio_mixrate = 48000; ff.audio_channels = 'STEREO'
sc.render.use_sequencer = True
sc.render.filepath = out
bpy.ops.render.render(animation=True)
print('ENCODED', out)
