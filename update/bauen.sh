#!/usr/bin/env bash
# Baut das Programm, das nach einem Update die gesperrten Dateien austauscht, nach dist/update.bin.
# Grundlage ist der Payload des AIO-Switch-Updaters, bildschirm.patch ersetzt Ablauf und Anzeige.
set -euo pipefail
commit=26f992d
root=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d)
git clone --quiet https://github.com/HamletDuFromage/TegraExplorer "$work/payload"
git -C "$work/payload" checkout --quiet "$commit"
git -C "$work/payload" apply --verbose "$root/update/bildschirm.patch"
# Docker Hub antwortet manchmal kurz nicht.
for pause in 10 30 60 0; do
    docker pull --quiet devkitpro/devkitarm && break
    sleep "$pause"
done
docker run --rm -v "$work/payload:/payload" -w /payload devkitpro/devkitarm make
mkdir -p "$root/dist"
cp "$work/payload/output/TegraExplorer.bin" "$root/dist/update.bin"
ls -l "$root/dist/update.bin"
