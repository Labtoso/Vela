#!/usr/bin/env bash
# Prüft das Cheat-Menü am Rechner gegen dist/cheats.vdb, aufgeteilt auf alle Kerne.
# engine.cpp lässt jeden Cheat durch die Cheat-Engine von Atmosphère laufen, test.cpp prüft Menü und Dateien.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); work=$(mktemp -d); n=$(nproc); share=${1:-1}
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/vm"
vm=https://raw.githubusercontent.com/Atmosphere-NX/Atmosphere/${ATMOSPHERE:-1.12.3}/stratosphere/dmnt/source/cheat/impl
for file in dmnt_cheat_vm.cpp dmnt_cheat_vm.hpp; do curl -fsSL --retry 3 "$vm/$file" -o "$work/vm/$file"; done
flags=(-std=c++23 -O2 -w -I"$here" -I"$here/../source" '-DSD="."')
g++ "${flags[@]}" "$here/test.cpp" -lz -o "$work/test" & a=$!
g++ "${flags[@]}" -I"$here/ams" -I"$work/vm" "$here/engine.cpp" "$work/vm/dmnt_cheat_vm.cpp" -lz -o "$work/engine" & b=$!
wait $a; wait $b
bad=0
for program in engine test; do
    pids=()
    for ((i = 0; i < n; i++)); do
        dir="$work/$program$i"; mkdir -p "$dir/config/vela"
        cp "$here/../../dist/cheats.vdb" "$dir/config/vela/"
        (cd "$dir" && "$work/$program" "$i" $((n * share))) & pids+=($!)
    done
    for p in "${pids[@]}"; do wait "$p" || bad=1; done
done
exit $bad
