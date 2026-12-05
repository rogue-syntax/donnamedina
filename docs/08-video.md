# Video material (film tool)

Started 2026-11-21. Everything here is for making promo video; none of it is in the installer or the
release package, and the plugin behaves the same with or without it.

## What there is

| Part | Where | Status |
|---|---|---|
| Film tool: MIDI in; editor layers, WAV and per-frame data out | `video/film/` (`film.cpp`, `midiFile.h`, `build.bat`) | step 1, working |
| Demo MIDI (4 bars, 120 BPM, bass, chords, melody, mod wheel) | `video/film/demo.mid` (from `make_demo_mid.py`) | |
| Blender test shot (UI capture on a plane, camera push-in) | `video/test01/pushin.py` | test only |
| Blender importer (layers on planes, data as keyframes, audio) | `video/blender/import_film.py` | step 2, working |
| Record-for-video (log a DAW export, replay it in the film tool) | `source/videoRecord.*` behind a commented-out `#define`, `film.exe --record` | step 3, working (FL Studio takes 2026-11-24) |
| The advert (3D scene, light blasts, ambience, time echo, captions, encode) | `video/blender/ad/` (`make_ad.sh`) | ad11 cut, 2026-12-05 |

Renders go to `video/out/` (ignored by git).

## Plugin touchpoints (always compiled, no change in normal use)

- `source/uiClock.h`: every time-based editor animation reads `uiClock::now()`; it is `steady_clock`
  unless the film tool sets a manual time (`setManualSeconds`).
- `NVGView::advanceFrame()` / `drawScene(layers)`: `drawOpenGL` split in two. `advanceFrame` moves the
  frame-based animations on once per frame; `drawScene` draws the chosen layers (`kLayerBase`,
  `kLayerDisplays`, `kLayerArt`, `kLayerControls`, `kLayerOverlays`, `kLayerWindows`) and moves
  nothing on while the clock stands still. The editor calls both with all layers.
- `NVGView::makeGLCurrent()`: the film tool draws with the editor's GL context into its own framebuffer.
- `source/videoRecord.h/.cpp` and three `#ifdef RS_VIDEO_RECORD` spots (`BaseProcessor::process`,
  `setActive`, `terminate`; the light in `NVGView::drawScene`): compiled to nothing unless the
  recording build is switched on (below).

## Using the film tool

1. Build the plugin (Release|x64, as usual), then `video\film\build.bat`. Rebuild the tool after every
   plugin change: it links the plugin's object files.
2. `video\film\bin\film.exe song.mid --preset "Teardrop-1" --fps 30 --scale 3` (options: `film.exe --help`).
   It needs the licence installed on the machine (the same check the plugin makes; no bypass).
3. Output, in `video\out\film\<midi name>\` (or `--out`):
   - `base/ displays/ art/ controls/ overlays/` with `00000.png` ...: one folder per layer, PNG with
     straight alpha, bottom to top in that order. `--layers all` gives one folder with the whole editor.
   - `audio.wav`: the synth part, float32 stereo, from `--start`.
   - `data.json`: per frame: `time`, `song.*` (seconds, quarters, BPM), `audio.peak` / `audio.rms`,
     `midi.notesHeld`, `note.<pitch>.on/velocity`, `voice.<pitch>.level/held`, `playhead.<0..3>.*`
     (the four newest voices: pitch, age, level and their env1..3 / lfo1..3 levels), and
     `param.<id>.<name>` for every parameter. Channels that never change are under `constant`.

`--screen daw` (2026-11-22, `video/film/dawScreen.h`): instead of the layers, one opaque folder `screen/`
with a whole monitor picture, 1920 x 1080 times `--scale` (2 = 4K): a made-up DAW (no real DAW's look
or name) with the editor in a floating window. Transport (play lit, bar.beat.tick, time, tempo,
signature), seven tracks with clips and meters, a ruler and a playhead that scrolls, and a piano roll.
The Donna Medina track's clips and the piano roll show the real notes (sounding notes light up), its
meter the real level; the other tracks are invented and their meters pulse on the beat. Text is
Segoe UI from the Windows fonts folder (mono if missing). Works with MIDI and `--record`. About 4
frames per second at 4K.

The plugin window (`--screen daw` only):
- `--window WHERE`: where it starts (default `lower-right`). WHERE is `X,Y`, the window's top-left
  corner (title bar) on the 1920 x 1080 screen, or a name: `lower-right`, `lower-left`, `upper-right`,
  `upper-left`, `center`, or just off the screen `off-right`, `off-left`, `off-bottom`, `off-top`.
- `--window-move WHEN:WHERE[:LONG]`, repeatable: slide to WHERE, starting at WHEN and taking LONG
  (default 1 s), eased in and out, from wherever the window is then. Parts of it may leave the screen.
- `--window-open WHEN`: no window until WHEN; then the empty window fades in growing from 94 % (0.18 s),
  stays black a moment and the editor fades up from black (0.30-0.55 s after WHEN), as a plugin window
  opens in a host. The editor keeps running underneath, so it opens on the music.
- WHEN and LONG: seconds on the `--start` / `--end` timeline, or `bN` for bar N (`b5`, `b5.5` =
  halfway through bar 5; as a length, N bars) in the file's time signature.
- E.g. `--window center --window-open b2 --window-move b5:lower-right:b1`.

`data.json`: per frame `screen.plugin.x/y/w/h` (the editor's rectangle in pixels, with the opening's
scale), `screen.plugin.visible` (0 closed, 1 fully shown) and `screen.window.alpha`; in the header
`plugin_rect`, where the editor ends up. Checked (2026-11-22): the default place is unchanged; opening,
moves (bars and seconds), off-screen and `X,Y` at scale 1 and 2 look right in the frames and match the
data; bad places and times are refused with a message.

Frame N is at `start_seconds + N / fps`. Line the WAV (or the full mix from the DAW, exported from the
same start) up at frame 0.

- One track's MIDI: `--track N` / `--channel N`. The tempo map and time signature come from the file.
- `--start` / `--end`: the part to film; the tool pre-rolls from 0 so held notes and controllers are in place.
- Knob automation that a MIDI file doesn't carry: `--automate ID:T0:V0:T1:V1` (normalized value ramp,
  song seconds; IDs in `source/constants.h`, e.g. 42 = FILTER). Mod wheel, pitch bend and aftertouch in
  the MIDI file go through the plugin's MIDI mapping, as in a host.

## How it works

Per frame: render audio in blocks of up to 256 samples to the frame's sample position (with tempo and
song position), call `BaseProcessor::onTimer` once (scope, voices, playheads and peak reach the editor),
seed `rand()`, set `uiClock` to the frame time, `advanceFrame()`, then each layer: bind the framebuffer,
`nvgBeginFrame(vg, 1248, 542, scale)`, `drawScene(layer)`, read back, un-premultiply, save PNG (WIC).
The window's message loop does not run while frames are made, so nothing draws on wall-clock time.

Things found while building it:
- The (modded) `Win32OpenGLView::swapBuffers` releases the GL context (`wglMakeCurrent(dc, 0)`); the
  tool makes it current again after the one `drawOpenGL` it calls.
- The oscillators' reset reseeds `rand()` from the clock on every note (`srand(time(NULL))`,
  `Oscillator.cpp`, `LFOscillator.cpp`, `CLFOscillator.cpp`). In a host that is the audio thread
  (per-thread `rand()`); in the tool audio and editor share a thread, so the tool seeds `rand()` per
  frame for the readout's random letters. Anything in the engine that uses those `rand()` values for
  sound is time-seeded and won't repeat exactly between runs (not seen with the demo).
- The CONTROL readout reveals and fades a step per drawn frame; the tool starts it empty.

Checked (2026-11-21, demo.mid, 2 s, 30 fps, scale 2, FILTER automated 0.1 -> 0.9):
- two runs give byte-identical files (302: PNGs, WAV, data);
- the five layers stacked (straight-alpha over) equal the one-pass `--layers all` frames within 2/255;
- the WAV has 96000 samples (2 s at 48 kHz); the FILTER knob turns in the controls layer and
  `param.42.FILTER__1` ramps in the data;
- at scale 3 (3744 x 1626) NanoVG text and shapes are sharp; bitmaps (logo, panel art) are soft.

Speed: about 16 PNGs per second at scale 2 (5 layers x 30 fps: about 10 s per second of video), about
7 per second at scale 3.

## Record-for-video (recording build)

For filming a real song: the notes, knob automation and tempo as the DAW plays them, not a MIDI file.

1. In `source/videoRecord.h` uncomment `// #define RS_VIDEO_RECORD`, build Release|x64 (it deploys as
   usual). The editor shows a small light after the GENERATOR CONTROL title: dim red = recording build,
   bright red = recording now.
2. In the DAW, export (render) the song. While the host renders offline (`processMode == kOffline`)
   each instance logs the processor's state at the start, then every block's transport (tempo, song
   position, time signature), parameter changes and note events with their sample offsets. Playing
   in real time records nothing. The take is written when the export ends (the host switches back
   to real time, deactivates or closes the plugin): `Documents\Donna Medina video\take-<date>-<time>-<n>.rsrec`
   (`%DONNA_VIDEO_DIR%` instead, if set), one per instance and export.
3. `video\film\bin\film.exe --record take.rsrec --fps 30 --scale 3`: the state is restored as a host
   restores a project, then the host's blocks are replayed in order (a block that a frame falls inside
   is cut there: events keep their sample positions, the block's parameter changes go to its first
   piece), and each change also goes to the controller, as the host sends it. `--start` / `--end` are
   take seconds; `song.*` in the data is the DAW's song position, tempo and quarters.
4. Comment the `#define` out again and rebuild. `installer\release.ps1` refuses a release while the
   line is uncommented, or when the built plugin contains the recording build's marker text
   (`DONNA-MEDINA-VIDEO-RECORD-BUILD`, written into every take).

With the line commented out none of it is compiled (the light, the recorder, the hook in
`BaseProcessor::process`). An offline render has no real-time deadline, so a take is collected in
memory on the audio thread and written on a thread of its own.

The film tool's WAV of a take is the synth alone; line the DAW's full mix up with it at frame 0 (the
take starts where the export started). The time-seeded `rand()` in the oscillators (above) applies.

Checked (2026-11-22; the film tool stands in for the host: `--offline` makes a recording build record
the MIDI render as a take):
- demo.mid, 2 s, FILTER automated, 256-sample blocks: the replay of the take (no MIDI, no
  `--automate`) gives the same WAV byte for byte and the same PNG in all five layers for all 60
  frames; the data are equal (the MIDI run also lists pitches it plays after the 2 s);
- recorded with 1000-sample blocks at 7 fps, replayed at 30 fps (blocks cut at new places): the WAV
  is identical sample for sample (384000), the held-note count equal at every recorded frame;
- the replay itself records nothing (it runs in real-time mode);
- the light (recording build, no take): dim red dot at (863, 20) after the title; the film tool's
  frames don't show it;
- `release.ps1` stops with the line uncommented, and with it commented out but the recording DLL
  still built; the normal build has no marker.
FL Studio's export does render offline: the advert's takes (2026-11-24) were recorded that way.

## Blender importer

`blender -P video/blender/import_film.py -- video/out/film/NAME` opens Blender with the film in the
scene (`-b ... --save shot.blend` does it without a window; from the Text editor set `FILM_DIR` and run).
It adds, in a collection named after the folder:
- `UI`: an empty with one plane per layer, each an image sequence (straight alpha, emission, so the UI
  shines like a screen). 2 m wide (`--width`), standing up facing -Y, `--gap` metres apart (default
  2 mm), base at the back. Move or animate the planes to pull the layers apart.
- `Film data`: an empty with every data channel as a custom property keyed on every frame
  (`["audio.rms"]`, `["note.60.on"]`, `["playhead.0.env1"]`, `["param.42.FILTER__1"]`; on/held/pitch/
  velocity channels hold their value between frames, the rest are linear). Constants are plain
  properties. Use them through drivers: right-click a value > Add Driver, variable type Single Property,
  ID the `Film data` object, path `["audio.rms"]`.
- `audio.wav` as a sound strip at the first frame; the scene's fps and frame range (film frame N is
  scene frame `--frame-start` + N, default 1); an orthographic `Flat camera` if the scene has none.

Colour: the default (sRGB textures, Standard view) blends the layers' soft edges and glows in linear
light, a little brighter than the plugin, where NanoVG blends sRGB numbers. `--raw` (Non-Color textures,
Raw view) blends as the plugin does, but then lights and other objects in the scene work on sRGB numbers
too. A one-pass film (`--layers all`) is exact either way.

Checked (2026-11-22, Blender 5.2, the 2 s film above, flat camera at the film's size, pixel filter off):
- frame 31 matches film frame 30 best (frame mapping); flat colours exact, no pixel offset;
- default: mean 7/255 brighter than the plugin's stack, 0.2/255 from the same stack blended in linear
  light; `--raw`: every pixel within 1/255;
- all 3780 keyed values equal the data within 1e-7, the 190 constants are there, the sound strip runs
  frames 1-60, and a driver on `["audio.rms"]` reads the frame's value. The import takes about 2 s.

Not covered yet: the about/registration windows (`kLayerWindows`) are never filmed; the scope and preset
bar are in the art layer; hover effects (no mouse in the tool).

## The advert

The 56 s spot to the whole song (88 BPM, 30 fps, 1688 frames; bar k starts at frame `1 + round(k * 81.818)`),
rebuilt by `video/blender/ad/make_ad.sh` from the project root in Git Bash. Takes, fonts and Blender are
outside the repo and set in the environment (`TAKE`, `TAKE7`, `DEJAVU`, `FONT`, `BLENDER`; the script's
header lists them). The first time: `film` (~25 min), `import`, then `all` (EEVEE render ~1-2 h).

| Stage | Script | What it does |
|---|---|---|
| film, import | `film.exe --record`, `import_film.py` | flat frames, the DAW screen, and the separate layers the 3D scene stands on; `--logo dmlogo_big.png` (1656 x 370, same art) replaces the editor's 322 x 72 logo, which was soft in the bar-13 close-up (since ad11) |
| logo | (in `make_ad.sh`) | the logo SVG's (`dmlogo_large.svg`) embedded bitmaps as `_ImageN.png` |
| render | `ad2.py` + `ambience.py` | Rogue Syntax open, the plugin in a DAW, camera moves, quick layer "whoomps" with a light blast (bloom + exposure) at each one's peak to hide the 3D-to-flat switch, the Donna Medina logo assembled on the drop (bar 16) and pulsed by the take's notes, Rogue Syntax end. Ambience: stills/clips from `video/sourcestuff` projected on the DAW backdrop and on translucent veils between DAW and plugin (the panel only twice, briefly), camera fog, one glimpse flash. From the drop on, a compositor gamma (`END_GAMMA`, 1.35): the logo's see-through layers blend in linear light and came out washed out (blacks about twice as light as `dmlogo_big.png`); 1.35 matches the art's brightness and black level (since ad11). Rogue Syntax logos: `rs_logos/rslogo_vector_tm_caption.png` (open) and `rslogo_vector_long_tm_caption.png` (end), since ad10 |
| echo | `echo.py` | time echo (fading, growing ghosts of earlier frames), bar 15 to the bar-16 downbeat |
| captions | `captions.py`, `capcomp.py` | the feature cards as their own layer (DejaVu Sans Mono, scrambled type-in, glitch-out), added over the frames with a soft shadow; no 3D re-render |
| encode | `encode.py` | frames (caption, echo or render folder per frame) + `video/dm_video_1/soundtrack.mp3` to `NAME.mp4` |

Caption texts and timing are the `CARDS` list in `captions.py`; a text change is `captions` + `encode`
(~15 min). The voice count on the cards is the plugin's real maximum (`POLY_MAX` = 64).
