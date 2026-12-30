"""Verändert ein Klangarchiv zufällig. Klang.cpp muss jedes davon ablehnen oder heil überstehen."""
from random import Random
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

program, source, tones, work = sys.argv[1:]
data = Path(source).read_bytes()
# Tabellen und Köpfe treffen, reine Klangdaten sind harmlos.
marks = [at for magic in (b"FSAR", b"STRG", b"INFO", b"FWAR", b"FWSD", b"FBNK", b"FSEQ", b"FGRP", b"FWAV", b"DATA")
         for at in range(len(data)) if data.startswith(magic, at)]


def damaged(number):
    random = Random(number)
    copy = bytearray(data)
    if number % 10 == 0:
        del copy[random.randrange(len(copy)):]
    for _ in range(random.randint(1, 6)):
        at = random.choice(marks) + random.randrange(220)
        if at < len(copy):
            copy[at] = random.choice((0, 1, 0x7F, 0xFF, random.randrange(256)))
    return copy


def check(number):
    copy = damaged(number)
    bad, out = (Path(work) / f"{name}{number}.bfsar" for name in ("kaputt", "aus"))
    bad.write_bytes(copy)
    run = subprocess.run([program, bad, tones, out, "/dev/null"], capture_output=True, timeout=60)
    if run.returncode not in (0, 1):
        raise SystemExit(f"Absturz bei Nummer {number}:\n{run.stderr.decode()[:3000]}")
    if out.exists() != (run.returncode == 0) or (out.exists() and out.stat().st_size != len(copy)):
        raise SystemExit(f"Falsche Datei bei Nummer {number}")
    bad.unlink()
    out.unlink(missing_ok=True)
    return run.returncode


with ThreadPoolExecutor() as pool:
    results = list(pool.map(check, range(400)))
print(f"Beschädigte Archive: {results.count(0)} heil überstanden, {results.count(1)} abgelehnt, kein Absturz")
