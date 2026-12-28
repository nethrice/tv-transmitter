#!/bin/bash
# Renders every test card to a PNG, without touching the display.
# Usage: tests/render-cards.sh [OUTPUT_DIR]
set -euo pipefail
tv=$(realpath "$(dirname "$0")/../bin/tv")
out=$(realpath -m "${1:-$(mktemp -d)}"); mkdir -p "$out"
export tv out
render() {
  local name=${1//:/_} graph
  export XDG_CACHE_HOME=$out/cache-$name
  graph=$("$tv" test --dry-run --clock -c "$1" "100%: it's a [test], ok;\nline two") &&
    timeout 40 ffmpeg -v error -y -f lavfi -i "$graph" -frames:v 3 -update 1 "$out/$name.png" &&
    [ -s "$out/$name.png" ] && echo "ok   $1" || { echo "FAIL $1"; return 1; }
}
export -f render
rc=0
printf '%s\n' bars smpte pal grid ramp color:navy classic motion zone plasma noise life fractal bounce sync |
  xargs -P 3 -I{} bash -c 'render "$1"' _ {} || rc=1
rm -rf "$out"/cache-*
echo "images in $out"
exit $rc
