#!/usr/bin/env bash
# Baut den Installer nach dist/update.bin. hekate startet ihn über den Eintrag Update/Install.
# Nach einem Update mit dem AIO-Switch-Updater tauscht er die gesperrten Dateien aus.
# Grundlage ist der Payload des AIO-Switch-Updaters, dazu kommen quelle/ und der Entpacker von miniz.
set -euo pipefail
commit=26f992d
root=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d)
git clone --quiet https://github.com/HamletDuFromage/TegraExplorer "$work/payload"
git -C "$work/payload" checkout --quiet "$commit"
git -C "$work/payload" apply --verbose "$root/update/bildschirm.patch"
mkdir "$work/payload/source/installer"
cp "$root"/update/quelle/* "$work/payload/source/installer/"
(
    cd "$work/payload/source/installer"
    for file in miniz_common.h miniz_tinfl.c miniz_tinfl.h; do
        curl -sSfLO --retry 4 "https://raw.githubusercontent.com/richgel999/miniz/3.0.2/$file"
    done
    sha256sum --check --quiet <<'SUMMEN'
8b60e76e726dfcf41a338c3a4c54c70038041a21e6314aa54fd3b7f729ea3412  miniz_common.h
9b7edc1fab708166e10f5e90a618a91c95a91496c4692e38160fdae810c1149a  miniz_tinfl.c
040aad2d9ca23c487652c150277d950be12e72c5453ae1f7c6713ed2efd16b4e  miniz_tinfl.h
SUMMEN
)
# Kopieren, Entpacken und Zeichnen sollen schnell sein, der Rest klein.
cat >> "$work/payload/Makefile" <<'REGEL'
$(BUILDDIR)/$(TARGET)/installer/%.o: CFLAGS += -O2
# Siehe takt.c.
LDFLAGS += -Wl,--wrap=bpmp_mmu_maintenance,--wrap=irq_handler
REGEL
# Docker Hub antwortet manchmal kurz nicht.
for pause in 10 30 60 0; do
    docker pull --quiet devkitpro/devkitarm && break
    sleep "$pause"
done
docker run --rm -v "$work/payload:/payload" -w /payload devkitpro/devkitarm make
mkdir -p "$root/dist"
cp "$work/payload/output/TegraExplorer.bin" "$root/dist/update.bin"
ls -l "$root/dist/update.bin"
