# Spot 01: "She plays at night" (draft shot list)

About 35 s. A dark room at night. On a desk, a monitor shows a DAW with Donna Medina open. The music
plays, knobs turn, notes light up, keys press down. Nobody is at the desk. The ghost of Donna Medina
plays it; we only ever half see her.

Who makes what:
- **ours**: rendered from your FL take (film tool + Blender): the plugin, the DAW screen, the keyboard
  keys, the logo. Exact and in sync with the music.
- **AI**: generated plates (Runway or another tool): the room, light, mist, the ghost. No sync needed.
- **comp**: an AI plate with our render put into its screen (corner tracking), plus the night-camera look.

Rules for every AI prompt:
- The monitor screen must stay **plain and evenly lit** (a flat soft grey-blue glow, no text, no
  interface): we put the real plugin in afterwards. Say so in the prompt; reject takes where the
  screen shows invented UI.
- No real people, no film titles or "in the style of" a named film or actor.
- Slow or locked camera; 8-10 s per generation (we trim); 16:9, highest resolution offered.
- Same room in every shot: use the first good plate (or our Blender still, when it exists) as the
  start image for the others.

| # | Length | What we see | Made by | Sync to the music |
|---|---|---|---|---|
| 1 | 4 s | The room: tall window, moonlight, a curtain stirring; far away the monitor glows | AI | none (opens before the first note) |
| 2 | 5 s | The desk: empty chair turned slightly away, monitor on, a MIDI keyboard; slow push-in | comp | screen: the DAW and plugin playing |
| 3 | 4 s | Close on the keyboard: keys go down by themselves, cold mist drifts over them | ours (keys), AI (mist) | every key = a real note |
| 4 | 6 s | Into the screen: the plugin fills the frame, knobs turning, envelopes moving | ours | everything |
| 5 | 3 s | The screen glass: for a moment a pale figure stands behind the chair, then gone | comp (AI figure as a reflection) | on a strong downbeat |
| 6 | 8 s | Quick close-ups cut on the bar: scope, envelope dots, a knob, the step lights | ours | cuts on bars, moves on beats |
| 7 | 5 s | End: the chair has turned a little more toward the desk; the screen glows; logo | comp + our logo | last note rings out |

## Prompts (image-to-video; text-to-video works for a first test)

1. **Room.** "A dark, old room at night, tall window with pale cold moonlight, a thin curtain moving
   slightly in a draft, dust in the moonbeam. At the far end a computer monitor on a wooden desk glows
   soft blue-grey, its screen plain and evenly lit with nothing on it. Very slow push-in. Quiet, eerie,
   cinematic, shallow depth of field, film grain."
2. **Desk.** "Close to a wooden desk at night: a computer monitor with a plain, evenly lit blue-grey
   screen showing nothing, a small black music keyboard in front of it, an empty office chair turned
   slightly away from the desk. The monitor is the only light, cold moonlight from the side. Locked
   camera with a very slow push toward the screen. Still, uneasy atmosphere, faint mist near the floor."
3. **Mist (for the keyboard close-up).** "Thin cold mist drifting slowly from left to right over a dark
   surface, lit by a blue screen glow from above, black background, nothing else in frame. Locked camera."
   (We lay it over our keyboard render.)
5. **Figure.** "Against a pure black background, the faint pale figure of a woman in a long dark
   dress, standing still, face in shadow, slightly translucent like a reflection in glass, she slowly
   turns her head and fades away. Locked camera, low contrast, ghostly, no other objects." (We put it
   into the screen glass as a reflection.)
7. **End.** Same as 2, from the same start image: "...the empty chair has turned a little toward the
   desk, as if someone just sat down and left. The screen glows a little brighter. Locked camera."

## Look

Night-camera / VHS on the AI plates (grain, slight colour bleed, washed blacks, a little tape wobble,
stronger in shot 5); our plugin stays readable through a lighter pass of the same. Applied in
compositing at the end, so it can be tuned once for the whole spot.

## Still to do (ours)

- Blender layout of the room for start frames: desk, monitor showing the real plugin, keyboard, chair,
  window light.
- ~~The made-up DAW around the plugin~~: done, `film.exe ... --screen daw` (docs/08-video.md); soft
  focus comes from the camera in Blender. The plugin window can start anywhere, slide, and open by
  itself on a bar (`--window`, `--window-move`, `--window-open`): e.g. shot 2 could open on the first
  note, as if the ghost double-clicked the track.
- The keyboard driven by the note data (shot 3).
- Screen replacement: track the AI monitor's corners, insert our render (shots 2, 5, 7).
- Shot recipes for 4 and 6, cut list on bars from `song.quarters`.
