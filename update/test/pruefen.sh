#!/usr/bin/env bash
# Baut den Installer für den Rechner und lässt ihn an nachgebauten SD-Karten laufen.
# Aufruf: pruefen.sh [fat32|exfat], ohne Angabe beide. Braucht dosfstools und exfatprogs.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d)
commit=$(sed -n 's/^commit=//p' "$here/../bauen.sh")
git clone --quiet https://github.com/HamletDuFromage/TegraExplorer "$work/payload"
git -C "$work/payload" checkout --quiet "$commit"
cd "$work"
cp -r payload/bdk payload/source/libs/fatfs/ffconf.h "$here"/../quelle/* "$here/test.c" .
rm takt.c  # Zeitgeber und Unterbrechungen gibt es nur auf der Konsole.
for file in miniz_common.h miniz_tinfl.c miniz_tinfl.h; do
    curl -sSfLO --retry 4 "https://raw.githubusercontent.com/richgel999/miniz/3.0.2/$file"
done
# Speicher und Zeit kommen vom Rechner, long hat hier 64 Bit.
sed -i 's/typedef unsigned long DWORD/typedef unsigned int DWORD/' bdk/utils/types.h
printf '#pragma once\n#include <stdlib.h>\n' > bdk/mem/heap.h
printf '#pragma once\n#include <utils/types.h>\nu32 get_tmr_ms();\nu32 get_tmr_us();\n' > bdk/utils/util.h
# Die Quellen sind älter als C23, dort ist bool schon vergeben.
flags=(-std=gnu17 -fpermissive -w -I. -Ibdk '-DFFCFG_INC="ffconf.h"')
gcc -c -O2 "${flags[@]}" bdk/libs/fatfs/ff.c bdk/libs/fatfs/ffunicode.c miniz_tinfl.c
gcc -g -O1 -fsanitize=address,undefined "${flags[@]}" -o test test.c paket.c modus.c installer.c oberflaeche.c ff.o ffunicode.o miniz_tinfl.o
python3 "$here/pruefen.py" "$work/test" "$work/karten" "$@"
