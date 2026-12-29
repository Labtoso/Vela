#!/usr/bin/env bash
# Baut Nyx, das Menü von hekate, mit dem zusätzlichen Knopf Tools nach dist/nyx.bin.
# Aufruf: nyx/bauen.sh v6.5.6
set -euo pipefail
tag=$1
root=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d)
git clone --quiet --depth 1 --branch "$tag" https://github.com/CTCaer/hekate "$work/hekate"
git -C "$work/hekate" apply --verbose "$root/nyx/startseite.patch"
# Docker Hub antwortet manchmal kurz nicht.
for pause in 10 30 60 0; do
    docker pull --quiet devkitpro/devkitarm && break
    sleep "$pause"
done
docker run --rm -v "$work/hekate:/hekate" -w /hekate devkitpro/devkitarm make -C nyx -j4
mkdir -p "$root/dist"
cp "$work/hekate/output/nyx.bin" "$root/dist/nyx.bin"
ls -l "$root/dist/nyx.bin"
