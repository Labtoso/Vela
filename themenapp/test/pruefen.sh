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
check() {
    "$work/klang" "$work/alt.bfsar" "$root/dist/klaenge/$1" "$work/$1.bfsar" "$work/$1.txt"
    python3 "$here/archiv.py" vergleichen "$work/alt.bfsar" "$work/$1.bfsar" "$root/dist/klaenge/$1" | tail -n 1
}
jobs=()
for theme in vela pulsar fjell iris mosaik zwei krokus samt flut vinyl mobile; do
    check "$theme" &
    jobs+=($!)
done
for job in "${jobs[@]}"; do wait "$job"; done
cat "$work/zwei.txt"
python3 "$here/beschaedigt.py" "$work/klang" "$work/alt.bfsar" "$root/dist/klaenge/vela" "$work"
