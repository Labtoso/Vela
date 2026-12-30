#!/bin/sh
# Baut OFW.bin mit den Registern von hekate. Läuft im Ordner von hekate.
# Aufruf: bauen.sh ofw.c OFW.bin
set -eu
tool=${DEVKITARM:+$DEVKITARM/bin/}arm-none-eabi
"$tool-gcc" -march=armv4t -mtune=arm7tdmi -marm -Os -std=gnu11 -Wall -Werror -ffreestanding -nostdlib -Ibdk \
    -Wl,-Ttext=0x40010000,--build-id=none,-e,_start -o "$2.elf" "$1"
"$tool-objcopy" -O binary -j .text "$2.elf" "$2"
rm "$2.elf"
