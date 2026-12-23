#!/usr/bin/env bash
# Shrink README screenshots without making text unreadable.
#
#   optimize_images.sh [DIR] [--max-width N] [--dry-run] [--in-place] [--json]
#
# Retina capture (deviceScaleFactor 2) doubles linear resolution, which is
# usually ~4x the bytes for a screenshot that renders at ~1280px anyway.
# Pipeline: resize to --max-width, then quantise the palette. Writes a
# .min.png sidecar unless --in-place, and reports before/after per file.
#
# Exit codes: 0 ok · 1 failure · 2 usage · 3 no usable tool found
set -euo pipefail

DIR=.
MAX_WIDTH=1600     # 2x a 1280px README column: sharp on retina, not absurd
DRY=0
INPLACE=0
JSON=0

die() { echo "error: $1" >&2; exit "${2:-1}"; }

while [ $# -gt 0 ]; do
  case $1 in
    --max-width) MAX_WIDTH=$2; shift 2 ;;
    --dry-run | -n) DRY=1; shift ;;
    --in-place) INPLACE=1; shift ;;
    --json) JSON=1; shift ;;
    -h | --help) sed -n '2,11p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    -*) die "unknown flag $1" 2 ;;
    *) DIR=$1; shift ;;
  esac
done

[ -d "$DIR" ] || die "no such directory: $DIR" 2
command -v python3 >/dev/null || die "python3 is required" 1

HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
have() { command -v "$1" >/dev/null 2>&1; }

RESIZER=none
if have magick; then RESIZER=magick
elif have convert; then RESIZER=convert
elif have ffmpeg; then RESIZER=ffmpeg
fi
QUANT=none
if have pngquant; then QUANT=pngquant
elif have ffmpeg; then QUANT=ffmpeg
fi
if [ "$RESIZER" = none ] && [ "$QUANT" = none ]; then
  die "nothing usable found. Install one of:
  Debian/Ubuntu  apt-get install -y pngquant imagemagick ffmpeg
  macOS          brew install pngquant imagemagick ffmpeg" 3
fi

human() { awk -v b="$1" 'BEGIN{s="B KB MB GB";split(s,u," ");i=1;while(b>=1024&&i<4){b/=1024;i++}printf "%.1f%s",b,u[i]}'; }

# One ffmpeg pass for resize+quantise: re-encoding an intermediate PNG costs
# ~2x the bytes of a fused filter chain, because the palette is rebuilt from an
# already-lossy 24-bit image.
process() { # src dst target_width
  case "${RESIZER}/${QUANT}" in
    ffmpeg/ffmpeg)
      ffmpeg -v error -y -i "$1" \
        -vf "scale=$3:-2:flags=lanczos,split[a][b];[a]palettegen=stats_mode=full:max_colors=256[p];[b][p]paletteuse=dither=none" \
        -pred mixed -compression_level 100 "$2" ;;
    */ffmpeg)
      ffmpeg -v error -y -i "$2.tmp1.png" \
        -vf "split[a][b];[a]palettegen=stats_mode=full:max_colors=256[p];[b][p]paletteuse=dither=none" \
        -pred mixed -compression_level 100 "$2" ;;
    */)
      "$RESIZER" "$1" -resize "$3x>" -strip "$2" ;;
    none/none) cp "$1" "$2" ;;
  esac
}

echo "optimiser: resize=${RESIZER} quantise=${QUANT} · max width ${MAX_WIDTH}px · dry-run ${DRY}"

total_before=0
total_after=0
count=0
shopt -s nullglob
for f in "$DIR"/*.png "$DIR"/*.jpg "$DIR"/*.jpeg; do
  [ -f "$f" ] || continue
  name=$(basename "$f")
  before=$(wc -c <"$f" | tr -d ' ')
  dims=$(python3 "$HERE/dimensions.py" "$f" 2>/dev/null || echo "0 0")
  read -r W H <<<"$dims"

  if [ "$W" = "0" ]; then
    echo "  - ${name}: header is not a readable PNG; leaving alone"
    continue
  fi
  if [ "$W" -le "$MAX_WIDTH" ] && [ "$before" -lt 400000 ]; then
    echo "  - ${name}: ${W}x${H} $(human "$before") — already lean"
    continue
  fi
  count=$((count + 1))
  target=$W
  [ "$W" -gt "$MAX_WIDTH" ] && target=$MAX_WIDTH

  if [ "$DRY" = 1 ]; then
    echo "  ~ ${name}: ${W}x${H} $(human "$before") → would resize to ${target}px and quantise"
    total_before=$((total_before + before)); total_after=$((total_after + before)); continue
  fi

  work=$(mktemp --suffix=.png)
  process "$f" "$work" "$target" || { echo "  ! ${name}: optimiser pass failed"; rm -f "$work"; continue; }
  chmod 644 "$work" 2>/dev/null || true
  after=$(wc -c <"$work" | tr -d ' ')
  if [ "$after" -ge "$before" ]; then
    echo "  - ${name}: no gain ($(human "$before") → $(human "$after")), keeping original"
    rm -f "$work"; after=$before
  elif [ "$INPLACE" = 1 ]; then
    mv "$work" "$f"
    echo "  ✓ ${name}: ${W}x${H} → ${target}px, $(human "$before") → $(human "$after"), $((100 - after * 100 / before))% smaller (in place)"
  else
    sidecar="${f%.*}.min.png"; mv "$work" "$sidecar"
    echo "  ✓ ${name}: ${W}x${H} → ${target}px, $(human "$before") → $(human "$after"), $((100 - after * 100 / before))% smaller → $(basename "$sidecar")"
  fi
  total_before=$((total_before + before)); total_after=$((total_after + after))
done

if [ "$total_before" -gt 0 ]; then
  echo "total: $(human "$total_before") → $(human "$total_after") (-$(( (total_before - total_after) * 100 / total_before ))%) across ${count} file(s)"
else
  echo "nothing to optimise under ${DIR}"
fi

if [ "$JSON" = 1 ]; then
  python3 - "$RESIZER" "$QUANT" "$MAX_WIDTH" "$DRY" "$total_before" "$total_after" "$count" <<'PY'
import json, sys
print(json.dumps({"resize": sys.argv[1], "quantise": sys.argv[2], "maxWidth": int(sys.argv[3]),
                  "dryRun": sys.argv[4] == "1", "before": int(sys.argv[5]), "after": int(sys.argv[6]),
                  "files": int(sys.argv[7])}))
PY
fi
