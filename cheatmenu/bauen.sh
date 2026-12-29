#!/usr/bin/env bash
# Baut das Cheat-Menü nach dist/Vela-Cheats.ovl. Aufruf: cheatmenu/bauen.sh <Version von Ultrahand>
set -euo pipefail
tag=$1
libnx=cd824f90c48e4210827df7c09dd0f7302f0dc051     # derselbe Stand wie in ultrahand/bauen.sh
root=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d)
cp -r "$root/cheatmenu/source" "$root/cheatmenu/Makefile" "$work/"
git clone --quiet --depth 1 --branch "$tag" --recurse-submodules --shallow-submodules \
    https://github.com/ppkantorski/Ultrahand-Overlay "$work/ultrahand"
cp -r "$work/ultrahand/lib/libultrahand" "$work/libultrahand"
git clone --quiet https://github.com/switchbrew/libnx "$work/libnx"
git -C "$work/libnx" checkout --quiet "$libnx"
docker image inspect devkitpro/devkita64 >/dev/null 2>&1 || docker pull --quiet devkitpro/devkita64
docker run --rm -v "$work:/work" devkitpro/devkita64 bash -ec '
    make -C /work/libnx -j"$(nproc)" >/dev/null
    make -C /work/libnx install >/dev/null
    make -C /work -j"$(nproc)"'
mkdir -p "$root/dist"
cp "$work/Vela-Cheats.ovl" "$root/dist/Vela-Cheats.ovl"
ls -l "$root/dist/Vela-Cheats.ovl"
