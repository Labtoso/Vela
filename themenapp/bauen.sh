#!/usr/bin/env bash
# Baut die App Vela Themes nach dist/Vela-Themes.nro. Sie setzt auf dem NXThemes Installer auf (GPLv2):
# Dessen Code erzeugt die Dateien für das HOME-Menü auf der Konsole, die Oberfläche kommt aus themenapp/quelle.
set -euo pipefail
commit=66ccc56c6370908cbc1b09059122004cbb6ee605
patches=47c8a5d596568ceabfa552bef2e26918ef399582
root=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d)
git clone --quiet https://github.com/exelix11/SwitchThemeInjector "$work/app"
git -C "$work/app" checkout --quiet "$commit"
git -C "$work/app" submodule update --init --quiet
git -C "$work/app" apply "$root/themenapp/anpassung.patch"
git clone --quiet https://github.com/exelix11/theme-patches "$work/patches"
git -C "$work/patches" checkout --quiet "$patches"

app=$work/app/SwitchThemesNX
mkdir -p "$app/source/SwitchThemesCommon/Generated" "$app/romfs/patches"
cp "$root"/themenapp/erzeugt/* "$app/source/SwitchThemesCommon/Generated/"
cp "$root"/themenapp/quelle/* "$app/source/Pages/"
rm -rf "$app/romfs/preview"
cp "$work"/patches/systemPatches/*.ips "$app/romfs/patches/"
cp "$root/assets/themes/Voltaire.ttf" "$app/romfs/"
python3 "$root/themen.py" --app "$app/romfs/vela"
mv "$app/romfs/vela/symbol.jpg" "$app/SwitchThemesNX.jpg"

# Docker Hub antwortet manchmal kurz nicht.
for pause in 10 30 60 0; do
    docker image inspect devkitpro/devkita64 >/dev/null 2>&1 || docker pull --quiet devkitpro/devkita64 && break
    sleep "$pause"
done
docker run --rm -v "$work/app:/app" -w /app/SwitchThemesNX devkitpro/devkita64 make -j"$(nproc)" all GITVER=vela
mkdir -p "$root/dist"
cp "$app/SwitchThemesNX.nro" "$root/dist/Vela-Themes.nro"
ls -l "$root/dist/Vela-Themes.nro"
