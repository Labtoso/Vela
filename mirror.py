#!/usr/bin/env python3
"""Packt die 7z-Archive aus mirror.toml in ZIPs um und lädt sie in das Release "lager"."""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tomllib
import zipfile
from pathlib import Path

from build import ROOT, BuildError, fetch
from downloader import OWNED

WORK = ROOT / "dist" / "lager"
LIMIT = 2 * 2**30 - 1   # GitHub nimmt keine größeren Dateien an
LARGE = 200 * 2**20     # ab hier bekommt eine Datei ihr eigenes ZIP


def gh(*args):
    return subprocess.run(["gh", *args], check=True, text=True, stdout=subprocess.PIPE).stdout


def newest(archive):
    page = fetch(archive["index"]).decode("utf-8", "replace")
    found = set(re.findall(archive["muster"], page))
    if not found:
        raise BuildError("keine Version auf der Downloadseite gefunden")
    return max(found, key=lambda v: [int(n) for n in re.findall(r"\d+", v)])


def check_hash(archive, path, version):
    listing = fetch(archive["hashes"].format(version=version)).decode()
    hashes = re.findall(rf"\b([0-9a-fA-F]{{32,128}})\b[^\n]*{re.escape(path.name)}", listing)
    kinds = {32: "md5", 40: "sha1", 64: "sha256", 128: "sha512"}
    usable = [h for h in hashes if len(h) in kinds]
    if not usable:
        raise BuildError(f"keine Prüfsumme für {path.name}")
    with path.open("rb") as file:
        if hashlib.file_digest(file, kinds[len(usable[0])]).hexdigest() != usable[0].lower():
            raise BuildError("Prüfsumme stimmt nicht")


def convert(archive, present):
    name, version = archive["name"], newest(archive)
    if any(a.startswith(f"{name}_{version}_") for a in present):
        print(f"{name} {version} ist schon da")
        return
    shutil.rmtree(WORK, ignore_errors=True)
    tree = WORK / "inhalt"
    tree.mkdir(parents=True)
    url = archive["url"].format(version=version)
    source = WORK / url.rsplit("/", 1)[-1]
    subprocess.run(["curl", "-fsSL", "--retry", "3", "-o", source, url], check=True)
    if "hashes" in archive:
        check_hash(archive, source, version)
    subprocess.run(["7z", "x", "-y", "-bd", f"-o{tree}", source], check=True, stdout=subprocess.DEVNULL)
    source.unlink()

    files = sorted(p for p in tree.rglob("*") if p.is_file() and not p.is_symlink())
    if "nro" in archive:
        keep = [p for p in files if p.suffix.lower() == ".nro"]
        if len(keep) != 1:
            raise BuildError(f"keine eindeutige .nro: {[p.name for p in files][:20]}")
    else:
        keep = [p for p in files if p.relative_to(tree).parts[0] in archive["ordner"] and p.relative_to(tree).as_posix() not in OWNED]
    print(f"{name} {version}: {len(keep)} Dateien, weggelassen: {[p.relative_to(tree).as_posix() for p in files if p not in set(keep)][:20]}")
    if not keep:
        raise BuildError("Archiv hat einen unbekannten Aufbau")
    small = [p for p in keep if p.stat().st_size < LARGE]
    groups = ([small] if small else []) + [[p] for p in keep if p.stat().st_size >= LARGE]
    parts = []
    for number, group in enumerate(groups, 1):
        part = WORK / f"{name}_{version}_{number}von{len(groups)}.zip"
        with zipfile.ZipFile(part, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as target:
            for path in group:
                target.write(path, archive.get("nro") or path.relative_to(tree).as_posix())
                path.unlink()
        if part.stat().st_size > LIMIT:
            raise BuildError(f"{part.name} ist zu groß für GitHub")
        parts.append(part)
        print(f"  {part.name}  {part.stat().st_size / 2**20:.0f} MiB")
    gh("release", "upload", "lager", *map(str, parts))


def main():
    wanted = set(sys.argv[1:])
    present = [a["name"] for a in json.loads(gh("release", "view", "lager", "--json", "assets"))["assets"]]
    failed = False
    for archive in tomllib.loads((ROOT / "mirror.toml").read_text(encoding="utf-8"))["archiv"]:
        if wanted and archive["name"] not in wanted:
            continue
        try:
            convert(archive, present)
        except (BuildError, subprocess.CalledProcessError, OSError, zipfile.LargeZipFile) as error:
            print(f"::error::{archive['name']}: {error}")
            failed = True
    shutil.rmtree(WORK, ignore_errors=True)
    sys.exit(failed)


if __name__ == "__main__":
    main()
