#!/usr/bin/env bash
# Turn a screen recording into a README-sized animated GIF.
#
#   make_gif.sh INPUT OUTPUT [--width N] [--fps N] [--max-bytes N]
#                          [--start SS] [--duration SS] [--crop W:H:X:Y]
#                          [--palette fixed|dynamic] [--colors N] [--only-changed]
#                          [--fps-ladder "12 10 8 6"] [--width-ladder "1200 1000 860 720"]
#
# Walks a quality ladder until the file fits --max-bytes, then stops. It never
# silently exceeds the budget: if the ladder runs out it exits 4, which means
# "cut frames from the reel", not "raise the cap".
#
# Exit codes: 0 ok · 1 input/ffmpeg problem · 2 usage · 4 cannot fit budget
set -euo pipefail

INPUT=""
OUTPUT=""
WIDTH=1200
WIDTH_EXPLICIT=0
FPS=10
FPS_EXPLICIT=0
MAX_BYTES=2000000
START=""
DURATION=""
CROP=""
PALETTE=dynamic
COLORS=256
ONLY_CHANGED=0
FPS_LADDER="12 10 8 6"
FPS_LADDER_SET=""
WIDTH_LADDER=""   # empty = derive from --width

die() { echo "error: $1" >&2; exit "${2:-1}"; }

usage() { sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'; }

# --help anywhere, before argument arity is enforced, so an agent can introspect
# the tool without guessing at required positional arguments.
for arg in "$@"; do
  case $arg in
    -h|--help) usage; exit 0 ;;
  esac
done

[ $# -ge 2 ] || { usage; echo "error: INPUT and OUTPUT are required" >&2; exit 2; }
INPUT=$1; shift
OUTPUT=$1; shift

while [ $# -gt 0 ]; do
  case $1 in
    --width)      WIDTH=$2; WIDTH_EXPLICIT=1; shift 2 ;;
    --fps)        FPS=$2; FPS_EXPLICIT=1; shift 2 ;;
    --max-bytes)  MAX_BYTES=$2; shift 2 ;;
    --start)      START=$2; shift 2 ;;
    --duration)   DURATION=$2; shift 2 ;;
    --crop)       CROP=$2; shift 2 ;;
    --palette)    PALETTE=$2; shift 2 ;;
    --colors)     COLORS=$2; shift 2 ;;
    --only-changed) ONLY_CHANGED=1; shift ;;
    --fps-ladder) FPS_LADDER=$2; FPS_LADDER_SET=1; shift 2 ;;
    --width-ladder) WIDTH_LADDER=$2; shift 2 ;;
    -h|--help)    sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *)            die "unknown flag $1" 2 ;;
  esac
done

command -v ffmpeg >/dev/null || die "ffmpeg not on PATH (Debian/Ubuntu: apt-get install -y ffmpeg)" 1
[ -f "$INPUT" ] || die "input not found: $INPUT" 1
case $OUTPUT in *.gif) ;; *) die "output must end in .gif (got $OUTPUT)" 2 ;; esac
case $PALETTE in fixed|dynamic) ;; *) die "--palette must be fixed or dynamic" 2 ;; esac

mkdir -p "$(dirname "$OUTPUT")"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

# Even widths/heights only: the GIF encoder needs even, and ffmpeg's scale
# filters refuse to accept fractional results for the palette gen.
even() { local n=${1%.*}; echo $(( (n / 2) * 2 )); }

probe() { ffprobe -v error -show_entries "$1" -of default=nw=1:nk=1 "$2" 2>/dev/null | head -1; }

SRC_DURATION=$(probe format=duration "$INPUT")
SRC_W=$(probe "stream=width" "$INPUT")
SRC_H=$(probe "stream=height" "$INPUT")
SRC_FPS=$(probe "stream=r_frame_rate" "$INPUT")

bytes() { wc -c < "$1" | tr -d ' '; }
human() { awk -v b="$1" 'BEGIN{s="B KB MB GB"; split(s,u," "); i=1; while(b>=1024&&i<4){b/=1024;i++} printf "%.1f%s", b, u[i]}'; }

echo "input : $(basename "$INPUT") ${SRC_W}x${SRC_H} @${SRC_FPS} ${SRC_DURATION:-?}s → $(human "$(bytes "$INPUT")")"

build_filters() { # $1 width, $2 fps -> sets VF (ffmpeg filter_complex)
  local w=$1 f=$2
  # -2 keeps the height even, which the GIF muxer requires.
  VF="fps=${f},${CROP:+crop=${CROP},}scale=${w}:-2:flags=lanczos,split=2[a][b]"
  if [ "$PALETTE" = dynamic ]; then
    # A regenerated palette per frame wins on text antialiasing; costs CPU only.
    VF="${VF};[a]palettegen=stats_mode=full:max_colors=${COLORS}[p];[b][p]paletteuse=dither=sierra2_4a"
  else
    VF="${VF};[a]palettegen=stats_mode=diff:max_colors=${COLORS}[p];[b][p]paletteuse=dither=bayer:bayer_scale=5"
  fi
}

# transdiff makes each frame carry only the pixels that changed — the single
# biggest win on UIs where a sidebar or header is static for the whole reel.
if [ "$ONLY_CHANGED" = 1 ]; then GIF_OPTS=(-gifflags "+transdiff"); else GIF_OPTS=(-gifflags "-transdiff"); fi

TIME_ARGS=()
[ -n "$START" ]    && TIME_ARGS+=(-ss "$START")
[ -n "$DURATION" ] && TIME_ARGS+=(-t "$DURATION")

try() { # $1 width, $2 fps -> echo bytes, 0 on success
  local w=$1 f=$2 vf
  build_filters "$w" "$f"
  ffmpeg -v error -y "${TIME_ARGS[@]}" -i "$INPUT" -filter_complex "$VF" "${GIF_OPTS[@]}" -loop 0 "$OUTPUT" 2>"$TMP/err" || {
    echo "ffmpeg failed: $(tail -2 "$TMP/err" | head -1)" >&2; return 1; }
  bytes "$OUTPUT"
}

# Ladder order: keep the picture readable first, smoothness second. For a UI
# demo a 860px-wide 6fps reel is watchable; a blur is not. Width is the outer
# loop, fps the inner one, and the first combination that fits the budget wins.
#
# Encoding every combination is slow, so the first encode calibrates a size
# model (GIF bytes ~ width^2 * frame_count) and later candidates are skipped
# unless the model says they might fit.
# Same rule as --width: an explicit --fps is a ceiling, and "6 fps" must never
# produce a 12 fps file. Default ladder stays free to walk down from 12.
if [ "$FPS_EXPLICIT" = 1 ] && [ -z "${FPS_LADDER_SET:-}" ]; then
  FPS_LADDER="$FPS"
fi

if [ -z "$WIDTH_LADDER" ]; then
  # Derive the ladder from --width so an explicit --width is always the ceiling.
  if [ "$WIDTH_EXPLICIT" = 1 ]; then
    W=$WIDTH; WIDTH_LADDER=""
    # bash arithmetic is integer-only, so the ratio ladder is computed in awk and
    # rounded to an even height-friendly width.
    for cand in $(awk -v w="$W" 'BEGIN{for (i=1;i<=4;i++){r=(i==1?1:(i==2?0.85:(i==3?0.72:0.6))); printf "%d\n", w*r}}'); do
      WIDTH_LADDER="${WIDTH_LADDER}${WIDTH_LADDER:+ }$(even "$cand")"
    done
  else
    WIDTH_LADDER="1200 1000 860 720"
  fi
fi

ANCHOR_W="" ; ANCHOR_F="" ; ANCHOR_BYTES="" ; SMALLEST="" ; ATTEMPTS=0

model_bytes() { # $1 width $2 fps
  [ -n "$ANCHOR_BYTES" ] || { echo 0; return; }
  awk -v b="$ANCHOR_BYTES" -v w="$1" -v pw="$ANCHOR_W" -v f="$2" -v pf="$ANCHOR_F" \
      'BEGIN{printf "%d", b * (w/pw)^2 * (f/pf)}'
}

for w in $WIDTH_LADDER; do
  [ "$((w))" -gt "$((SRC_W))" ] && continue   # never upscale
  for f in $FPS_LADDER; do
    EST=$(model_bytes "$w" "$f")
    if [ "$EST" -gt $((MAX_BYTES * 4 / 3)) ]; then
      echo "  fps=${f} width=${w} -> modelled $(human "$EST"), skipping encode"
      continue
    fi
    if SIZE=$(try "$w" "$f"); then
      ATTEMPTS=$((ATTEMPTS + 1))
      ANCHOR_W=$w; ANCHOR_F=$f; ANCHOR_BYTES=$SIZE
      [ -z "$SMALLEST" ] || [ "$SIZE" -lt "$SMALLEST" ] && SMALLEST=$SIZE
      if [ "$SIZE" -le "$MAX_BYTES" ]; then
        OUT_BYTES=$(bytes "$OUTPUT")
        OUT_H=$(probe "stream=height" "$OUTPUT")
        FRAMES=$(ffprobe -v error -count_frames -select_streams v:0 -show_entries stream=nb_read_frames -of default=nw=1:nk=1 "$OUTPUT" 2>/dev/null || echo "?")
        echo "gif   : ${w}x${OUT_H} @${f}fps, ${FRAMES} frames, $(human "$OUT_BYTES") (budget $(human "$MAX_BYTES"), ${ATTEMPTS} encode(s))"
        echo "ladder: width=${w} fps=${f} palette=${PALETTE} colors=${COLORS}$( [ "$ONLY_CHANGED" = 1 ] && echo " only-changed")"
        if [ "${FRAMES:-0}" -le 1 ]; then
          echo "warning: only ${FRAMES} frame(s) - nothing will animate. Check that each step changes pixels." >&2
        fi
        exit 0
      fi
      echo "  fps=${f} width=${w} -> $(human "$SIZE") over budget"
    fi
  done
done

echo "smallest achievable was $(human "${SMALLEST:-0}") against a $(human "$MAX_BYTES") budget" >&2
if [ -n "$SMALLEST" ] && [ "$SMALLEST" -le $((MAX_BYTES * 5 / 4)) ]; then
  echo "hint: that is within 25% of budget - try --palette fixed or --colors 128" >&2
fi
echo "next step is not more compression: cut steps out of the reel, or ship the" >&2
echo "WebM/MP4 and link a poster image instead of embedding a GIF." >&2
exit 4
