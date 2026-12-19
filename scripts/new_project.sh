#!/bin/bash
# Set up a pixel-MV work dir next to the song.
#   new_project.sh <audio file> [work dir]
# Default work dir: <song dir>/<song name>_MV/制作 (the MP4 and covers land one level up).
# Copies the pipeline scripts (never overwrites edited ones), writes project.json, fetches the
# Fusion Pixel font (OFL). FONT_SRC=<dir with the .ttf files> copies fonts instead of downloading.
set -euo pipefail
SK="$(cd "$(dirname "$0")" && pwd)"
AUDIO="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
NAME="$(basename "${AUDIO%.*}")"
WORK="${2:-$(dirname "$AUDIO")/${NAME}_MV/制作}"
mkdir -p "$WORK/_lyrics" "$WORK/_work" "$WORK/fonts"
WORK="$(cd "$WORK" && pwd)"

for f in "$SK"/*.py; do
  [ -e "$WORK/$(basename "$f")" ] || cp "$f" "$WORK/"
done

if [ ! -f "$WORK/project.json" ]; then
  REL=$(python3 -c "import os,sys; print(os.path.relpath(sys.argv[1], sys.argv[2]))" "$AUDIO" "$WORK")
  python3 - "$WORK/project.json" "$REL" <<'EOF'
import json, sys
json.dump({"audio": sys.argv[2], "title": "歌名", "artist": "歌手",
           "highlight": "", "out": "../歌名_像素MV.mp4"},
          open(sys.argv[1], "w"), ensure_ascii=False, indent=1)
EOF
fi

if [ ! -f "$WORK/fonts/fusion-pixel-12px-proportional-zh_hans.ttf" ]; then
  if [ -n "${FONT_SRC:-}" ]; then
    cp "$FONT_SRC"/fusion-pixel-{8,12}px-proportional-zh_hans.ttf "$FONT_SRC"/OFL.txt "$WORK/fonts/"
  else
    TAG=$(curl -fsSL https://api.github.com/repos/TakWolf/fusion-pixel-font/releases/latest \
          | python3 -c "import json,sys; print(json.load(sys.stdin)['tag_name'])")
    for s in 8 12; do
      Z="$WORK/_work/fp$s.zip"
      curl -fL -C - --retry 3 -o "$Z" \
        "https://github.com/TakWolf/fusion-pixel-font/releases/download/$TAG/fusion-pixel-font-${s}px-proportional-ttf-v$TAG.zip"
      unzip -o -q "$Z" "fusion-pixel-${s}px-proportional-zh_hans.ttf" OFL.txt -d "$WORK/fonts"
      rm -f "$Z"
    done
  fi
fi

echo "work dir: $WORK"
echo "next: edit $WORK/project.json (title, artist, highlight, out), then: cd \"$WORK\" && python3 analyze.py"
