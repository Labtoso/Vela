#!/usr/bin/env bash
# Baut die App Vela Themes nach dist/Vela-Themes.nro. Sie setzt auf dem NXThemes Installer auf (GPLv2):
# Dessen Code erzeugt die Dateien für das HOME-Menü auf der Konsole, die Oberfläche kommt aus themenapp/quelle.
# Aus demselben Code entsteht dist/vela-home.nsp, der Dienst aus themenapp/dienst. Er macht das ohne App.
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
# Fehlt eine Schrift, stürzt die App schon beim Start ab.
grep -o 'ASSET("[^"]*\.ttf")' "$app/source/UI/UIManagement.cpp" | cut -d'"' -f2 | sort -u | while read -r font; do
    [ -f "$app/romfs/$font" ] || { echo "Schrift fehlt in der App: $font" >&2; exit 1; }
done
python3 "$root/themen.py" --app "$app/romfs/vela"
mv "$app/romfs/vela/symbol.jpg" "$app/SwitchThemesNX.jpg"

# Docker Hub antwortet manchmal kurz nicht.
for pause in 10 30 60 0; do
    docker image inspect devkitpro/devkita64 >/dev/null 2>&1 || docker pull --quiet devkitpro/devkita64 && break
    sleep "$pause"
done
docker run --rm -v "$work/app:/app" -w /app/SwitchThemesNX devkitpro/devkita64 make -j"$(nproc)" all GITVER=vela

# Der Dienst ist die App ohne Oberfläche: gleiche Quellen, anderes main.cpp.
service=$work/app/Dienst
mkdir "$service"
cp -r "$app/Makefile" "$app/Libs" "$app/source" "$service/"
cp "$root/themenapp/dienst/main.cpp" "$service/source/"
cp "$root/themenapp/dienst/vela-home.json" "$service/"
docker run --rm -v "$work/app:/app" -w /app/Dienst devkitpro/devkita64 make -j"$(nproc)" all GITVER=vela CONFIG_JSON=vela-home.json

mkdir -p "$root/dist"
cp "$app/SwitchThemesNX.nro" "$root/dist/Vela-Themes.nro"
cp "$service/Dienst.nsp" "$root/dist/vela-home.nsp"
ls -l "$root/dist/Vela-Themes.nro" "$root/dist/vela-home.nsp"
