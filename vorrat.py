"""Merkt sich lange Rechnungen in dist/vorrat/. Ändern sich Quellcode oder Bilder, wird neu gerechnet."""
import functools
import hashlib
import pickle
from pathlib import Path

import numpy
import PIL

ROOT = Path(__file__).resolve().parent
FOLDER = ROOT / "dist/vorrat"
SOURCES = ("bewegung.py", "design.py", "klaenge.py", "leben.py", "leinwand.py", "menue.py", "themen.py", "vorrat.py")


@functools.cache
def _state():
    """Kennung von allem, woraus Bilder und Bewegungen entstehen."""
    total = hashlib.sha256(f"{numpy.__version__} {PIL.__version__}".encode())
    for path in [*(ROOT / name for name in SOURCES), *sorted(p for p in (ROOT / "assets").rglob("*") if p.is_file())]:
        total.update(f"{path.relative_to(ROOT).as_posix()} {hashlib.sha256(path.read_bytes()).hexdigest()}\n".encode())
    return total.hexdigest()[:32]


def remembered(name, work):
    """Ergebnis von work(), beim zweiten Mal aus dem Vorrat."""
    path = FOLDER / f"{name}.{_state()}"
    if path.exists():
        return pickle.loads(path.read_bytes())
    result = work()
    FOLDER.mkdir(parents=True, exist_ok=True)
    for old in FOLDER.glob(f"{name}.*"):
        old.unlink()
    part = FOLDER / f"halb-{name}"
    part.write_bytes(pickle.dumps(result))
    part.replace(path)
    return result
