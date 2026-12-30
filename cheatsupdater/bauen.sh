#!/usr/bin/env bash
# Baut den Cheats Updater nach dist/Cheats-Updater.nro. Der Patch passt ihn an das heutige libnx an,
# holt die Nummer der Sammlung aus deren Datei VERSION und entpackt auch Archive ohne Ordnereinträge.
set -euo pipefail
commit=e6bc70c7b0f6c0abc2aab3b32a51e997ea240f60
root=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d)
git clone --quiet https://github.com/HamletDuFromage/switch-cheats-updater "$work/cheats-updater"
git -C "$work/cheats-updater" checkout --quiet "$commit"
git -C "$work/cheats-updater" apply "$root/cheatsupdater/aktuell.patch"
docker image inspect devkitpro/devkita64 >/dev/null 2>&1 || docker pull --quiet devkitpro/devkita64
docker run --rm -v "$work/cheats-updater:/cheats-updater" devkitpro/devkita64 make -C /cheats-updater -j4
mkdir -p "$root/dist"
cp "$work/cheats-updater/cheats-updater.nro" "$root/dist/Cheats-Updater.nro"
ls -l "$root/dist/Cheats-Updater.nro"
