#!/usr/bin/env bash
# Baut Vela Repair nach dist/Vela-Repair.bin. Grundlage ist RepairNX 0.4.0 (GPL-2.0),
# vela.patch ändert Name, Texte und Farben.
set -euo pipefail
commit=a850baae06ba39ff42074e74b1a4200c9bfa880a
root=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d)
for pause in 10 30 60 0; do
    git clone --quiet https://git.niklascfw.de/OmniNX/RepairNX "$work/repair" && break
    rm -rf "$work/repair"
    sleep "$pause"
done
git -C "$work/repair" checkout --quiet "$commit"
git -C "$work/repair" apply --verbose "$root/repair/vela.patch"
# Docker Hub antwortet manchmal kurz nicht.
for pause in 10 30 60 0; do
    docker pull --quiet devkitpro/devkitarm && break
    sleep "$pause"
done
docker run --rm -v "$work/repair:/repair" -w /repair devkitpro/devkitarm make -j4
mkdir -p "$root/dist"
cp "$work/repair/output/Vela-Repair.bin" "$root/dist/Vela-Repair.bin"
ls -l "$root/dist/Vela-Repair.bin"
