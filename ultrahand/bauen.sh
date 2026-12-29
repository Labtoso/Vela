#!/usr/bin/env bash
# Baut Ultrahand mit der Seite "Weitere Pakete" nach dist/ovlmenu.ovl.
# Aufruf: ultrahand/bauen.sh v2.6.5
# Passt der Patch nicht mehr zu einer neuen Version, nimmt build.py das Original.
set -euo pipefail
tag=$1
# Stand von libnx, zu dem Ultrahand passt. Das Image bringt einen älteren mit.
libnx=cd824f90c48e4210827df7c09dd0f7302f0dc051
root=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d)
rm -f "$root/dist/ovlmenu.ovl"
git clone --quiet --depth 1 --branch "$tag" --recurse-submodules --shallow-submodules \
    https://github.com/ppkantorski/Ultrahand-Overlay "$work/ultrahand"
if ! git -C "$work/ultrahand" apply --verbose "$root/ultrahand/pakete.patch"; then
    echo "::warning::pakete.patch passt nicht zu Ultrahand $tag, das Pack enthält das Original."
    exit 0
fi
git clone --quiet https://github.com/switchbrew/libnx "$work/libnx"
git -C "$work/libnx" checkout --quiet "$libnx"
# Docker Hub antwortet manchmal kurz nicht.
for pause in 10 30 60 0; do
    docker pull --quiet devkitpro/devkita64 && break
    sleep "$pause"
done
docker run --rm -v "$work:/work" devkitpro/devkita64 bash -ec '
    make -C /work/libnx -j"$(nproc)" >/dev/null
    make -C /work/libnx install >/dev/null
    make -C /work/ultrahand -j"$(nproc)"'
mkdir -p "$root/dist"
cp "$work/ultrahand/ovlmenu.ovl" "$root/dist/ovlmenu.ovl"
ls -l "$root/dist/ovlmenu.ovl"
