#!/usr/bin/env bash
# Baut Nyx, das Menü von hekate, mit dem Knopf Tools und der Verwaltung der Boot-Einträge nach dist/nyx.bin,
# dazu dist/OFW.bin für den Eintrag OFW.
# Aufruf: nyx/bauen.sh v6.5.6
set -euo pipefail
tag=$1
root=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d)
git clone --quiet --depth 1 --branch "$tag" https://github.com/CTCaer/hekate "$work/hekate"
git -C "$work/hekate" apply --verbose "$root/nyx/startseite.patch"
git -C "$work/hekate" apply --verbose "$root/nyx/eintraege.patch"
cp "$root"/nyx/quelle/* "$work/hekate/nyx/nyx_gui/frontend/"
# Aussehen, Bewegung, Steuerung mit Joy-Con und der Notausgang für das HOME-Menü. Setzt auf den beiden anderen auf.
git -C "$work/hekate" apply --verbose "$root/nyx/themen.patch"
cp -r "$root/nyx/ofw" "$work/hekate/ofw"
# Docker Hub antwortet manchmal kurz nicht.
for pause in 10 30 60 0; do
    docker pull --quiet devkitpro/devkitarm && break
    sleep "$pause"
done
docker run --rm -v "$work/hekate:/hekate" -w /hekate devkitpro/devkitarm sh -c "make -C nyx -j4 && sh ofw/bauen.sh ofw/ofw.c output/OFW.bin"
mkdir -p "$root/dist"
cp "$work/hekate/output/nyx.bin" "$root/dist/nyx.bin"
cp "$work/hekate/output/OFW.bin" "$root/dist/OFW.bin"
ls -l "$root/dist/nyx.bin" "$root/dist/OFW.bin"
