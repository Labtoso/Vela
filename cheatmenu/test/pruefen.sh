#!/usr/bin/env bash
# Prüft das Cheat-Menü am Rechner gegen dist/cheats.vdb, aufgeteilt auf alle Kerne.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); work=$(mktemp -d); n=$(nproc)
trap 'rm -rf "$work"' EXIT
mkdir -p "$work"
pids=()
for ((i = 0; i < n; i++)); do
    mkdir -p "$work/$i/config/vela"; ln "$here/../../dist/cheats.vdb" "$work/$i/config/vela/" 2>/dev/null || cp "$here/../../dist/cheats.vdb" "$work/$i/config/vela/"
done
g++ -std=c++23 -O2 -I"$here" -I"$here/../source" '-DSD="."' "$here/test.cpp" -lz -o "$work/test"
for ((i = 0; i < n; i++)); do (cd "$work/$i" && "$work/test" "$i" "$n") & pids+=($!); done
bad=0
for p in "${pids[@]}"; do wait "$p" || bad=1; done
exit $bad
