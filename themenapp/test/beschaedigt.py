"""Verändert ein Klangarchiv zufällig. Klang.cpp muss jedes davon ablehnen oder heil überstehen."""
import random
import subprocess
import sys
from pathlib import Path

program, source, tones, work = sys.argv[1:]
data = Path(source).read_bytes()
bad, out = Path(work) / "kaputt.bfsar", Path(work) / "aus.bfsar"
random.seed(7)
# Tabellen und Köpfe treffen, reine Klangdaten sind harmlos.
marks = [at for magic in (b"FSAR", b"STRG", b"INFO", b"FWAR", b"FWSD", b"FBNK", b"FSEQ", b"FGRP", b"FWAV", b"DATA")
         for at in range(len(data)) if data.startswith(magic, at)]
result = {0: 0, 1: 0}
for number in range(400):
    copy = bytearray(data)
    if number % 10 == 0:
        del copy[random.randrange(len(copy)):]
    for _ in range(random.randint(1, 6)):
        at = random.choice(marks) + random.randrange(220)
        if at < len(copy):
            copy[at] = random.choice((0, 1, 0x7F, 0xFF, random.randrange(256)))
    bad.write_bytes(copy)
    out.unlink(missing_ok=True)
    run = subprocess.run([program, bad, tones, out, "/dev/null"], capture_output=True, timeout=30)
    if run.returncode not in result:
        sys.exit(f"Absturz bei Nummer {number}:\n{run.stderr.decode()[:3000]}")
    if out.exists() != (run.returncode == 0) or (out.exists() and out.stat().st_size != len(copy)):
        sys.exit(f"Falsche Datei bei Nummer {number}")
    result[run.returncode] += 1
print(f"Beschädigte Archive: {result[0]} heil überstanden, {result[1]} abgelehnt, kein Absturz")
