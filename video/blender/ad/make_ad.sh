#!/bin/bash
# Donna Medina advert: film frames -> Blender scene -> time echo -> captions -> mp4.
# Run from the project root in Git Bash:
#   bash video/blender/ad/make_ad.sh film|import|logo|render|echo|captions|encode|all
#   bash video/blender/ad/make_ad.sh still F1,F2,..        (test stills in video/out/film/NAME_stills)
# Order the first time: film, import, then all. A caption change only needs captions + encode.
# Env (takes, fonts and Blender live outside the repo):
#   TAKE     the FL Studio take the film is made of (.rsrec, the film stage only)
#   TAKE7    the take whose note-ons pulse the logo after the drop (.rsrec)
#   DEJAVU   folder with DejaVuSansMono.ttf and DejaVuSansMono-Bold.ttf (DejaVu Fonts 2.37, a download)
#   FONT     logo-screen font (default HarmonyOS Sans SC from the Windows fonts)
#   BLENDER  blender.exe (default Blender 5.2's)   SAMPLES  EEVEE samples (32)   NAME  output name (ad)
# Outputs: video/out/film/NAME_render, NAME_echo, NAME_cap, NAME.mp4 (each frame folder is a few GB).
set -e
STAGE=$1; NAME=${NAME:-ad}
P=$(cygpath -m "$PWD"); A="$P/video/blender/ad"; FO="$P/video/out/film"; SRC="$P/video/sourcestuff"
BL=${BLENDER:-"/c/Program Files/Blender Foundation/Blender 5.2/blender.exe"}
[ "$STAGE" = film ] && : "${TAKE:?set TAKE to the .rsrec take}"
case $STAGE in still|render|all) : "${TAKE7:?set TAKE7 to the .rsrec take}";; esac
case $STAGE in captions|all) : "${DEJAVU:?set DEJAVU to the DejaVu Sans Mono folder}";; esac
export FONT=${FONT:-C:/Windows/Fonts/HarmonyOS_Sans_SC_Regular.ttf} SAMPLES=${SAMPLES:-32} TAKE7
export FLAT_DIR="$FO/ad2_flat/all" DAW_DIR="$FO/ad2_daw/screen" LOGO_DIR="$FO/ad_logo" SVG="$P/dmlogo_large.svg"
export RS_OPEN="$P/rs_logos/rslogo_vector_tm_caption.png" RS_END="$P/rs_logos/rslogo_vector_long_tm_caption.png"
export AMBIENCE="$A/ambience.py"
export PROJ_IMAGES="$SRC/Agent Image - Gothic crypt corridor on a 1960s horror studio soundstage_ painted-backdrop theatrical.png;$SRC/Agent Video - Extremely slow_ steady lateral drift to the right across the abandoned gothic throne r.mp4;$SRC/Agent Video - Extremely slow_ steady push-in and slight drift to the left toward the harpsichord in.mp4"
export GLIMPSE="$SRC/Agent Video - Extremely slow_ steady push-in and slight drift to the left toward the harpsichord in.mp4"
N=1688; ECHO0=1146; ECHO1=1227          # song length in frames; time echo from bar 15 to the bar-16 downbeat
R="$FO/${NAME}_render"; E="$FO/${NAME}_echo"; C="$FO/${NAME}_cap"
FILM=./video/film/bin/film.exe

film() {     # ~25 min: flat layers, the DAW screen, and the separate layers the 3D scene is built from
  # --logo: the logo from dmlogo_big.png (1656 px wide), sharp in the bar-13 close-up
  $FILM --record "$TAKE" --fps 30 --scale 3 --logo "$P/dmlogo_big.png" --layers all --out video/out/film/ad2_flat
  $FILM --record "$TAKE" --fps 30 --scale 2 --logo "$P/dmlogo_big.png" --screen daw --window off-right --out video/out/film/ad2_daw
  $FILM --record "$TAKE" --fps 30 --scale 3 --logo "$P/dmlogo_big.png" --out video/out/film/ad2_layers
}
import_() { "$BL" -b --factory-startup -P video/blender/import_film.py -- video/out/film/ad2_layers --gap 0.001 \
              --save video/out/film/ad2_layers/import.blend; }
logo() {     # the logo SVG's embedded bitmaps as _ImageN.png
  python - "$P/dmlogo_large.svg" "$LOGO_DIR" <<'EOF'
import sys, re, base64, os
svg, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True)
for iid, b64 in re.findall(r'<image id="(_Image\d+)"[^>]*xlink:href="data:image/png;base64,([^"]+)"', open(svg, encoding='utf-8').read()):
    open(os.path.join(out, iid + '.png'), 'wb').write(base64.b64decode(b64))
EOF
}
scene() { "$BL" -b "$FO/ad2_layers/import.blend" -P "$A/ad2.py" -- "$@"; }
render() { scene anim "$R"; }
echo_() { "$BL" -b --factory-startup -P "$A/echo.py" -- "$R" "$E" $ECHO0 $ECHO1; }
captions() {
  rm -rf "$FO/${NAME}_capall" "$C"
  FONT_B="$DEJAVU/DejaVuSansMono-Bold.ttf" FONT_R="$DEJAVU/DejaVuSansMono.ttf" \
    "$BL" -b --factory-startup -P "$A/captions.py" -- "$FO/${NAME}_capall" all
  "$BL" -b --factory-startup -P "$A/capcomp.py" -- "$FO/${NAME}_capall" "$C" "$E|$ECHO0|$ECHO1;$R|1|$N"
}
encode() {   # each frame from the caption, echo or render folder, as runs
  SPEC=$(python - "$R" "$E" "$C" $N $ECHO0 $ECHO1 <<'EOF'
import os, sys
r, e, c, n, e0, e1 = sys.argv[1:4] + [int(x) for x in sys.argv[4:]]
cap = set(int(x[:5]) for x in os.listdir(c)) if os.path.isdir(c) else set()
runs = []
for f in range(1, n + 1):
    s = c if f in cap else (e if e0 <= f <= e1 else r)
    if runs and runs[-1][0] == s: runs[-1][1] += 1
    else: runs.append([s, 1, f])
print(';'.join('%s|%d|%d' % t for t in map(tuple, runs)))
EOF
)
  "$BL" -b --factory-startup -P "$A/encode.py" -- "$P/video/dm_video_1/soundtrack.mp3" "$SPEC" "$FO/$NAME.mp4" $N
}
case $STAGE in
  film) film;; import) import_;; logo) logo;; still) scene still "$2" "$FO/${NAME}_stills";;
  render) render;; echo) echo_;; captions) captions;; encode) encode;;
  all) logo; render; echo_; captions; encode;;
  *) sed -n 2,13p "$0"; exit 1;;
esac
