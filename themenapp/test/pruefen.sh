#!/usr/bin/env bash
# Prüft Klang.cpp am Rechner: baut ein eigenes Klangarchiv, setzt die Töne jedes Themes ein und vergleicht.
# Danach bekommt es absichtlich beschädigte Archive. Es darf dabei nie abstürzen.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
root=$here/../..
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
g++ -std=c++20 -Wall -Wextra -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all \
    "$here/klang.cpp" "$here/../quelle/Klang.cpp" -o "$work/klang"
python3 "$root/klaenge.py"
python3 "$here/archiv.py" bauen "$work/alt.bfsar"
for theme in vela pulsar fjell iris mosaik; do
    "$work/klang" "$work/alt.bfsar" "$root/dist/klaenge/$theme" "$work/neu.bfsar" "$work/klang.txt"
    python3 "$here/archiv.py" vergleichen "$work/alt.bfsar" "$work/neu.bfsar" "$root/dist/klaenge/$theme" | tail -n 1
done
cat "$work/klang.txt"
python3 "$here/beschaedigt.py" "$work/klang" "$work/alt.bfsar" "$root/dist/klaenge/vela" "$work"
