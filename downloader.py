#!/usr/bin/env python3
"""Erzeugt die Listen für den Vela-Downloader (Ordner downloader/).

Lässt sich eine Quelle nicht auflösen, bleibt ihr letzter bekannter Stand erhalten.
"""
import io
import json
import re
import sys
import tomllib
import zipfile
from pathlib import Path

from build import ROOT, BuildError, api, fetch, latest_release

OUT = ROOT / "downloader"
REPO = "Labtoso/Vela"
TEMP = "/config/vela/laden.zip"
STAGE = "/config/vela/entpackt/"
ROOTS = {"switch", "atmosphere", "config", "retroarch", "bootloader", "switchroot", "lakka", "SaltySD", "themes", "emuiibo"}
# Diese Dateien gehören dem Pack und dürfen von keiner App ersetzt werden.
OWNED = {"payload.bin", "hbmenu.nro", "atmosphere/package3", "atmosphere/stratosphere.romfs", "atmosphere/reboot_payload.bin",
         "atmosphere/config/exosphere.ini", "atmosphere/config/system_settings.ini", "atmosphere/hosts/emummc.txt",
         "bootloader/update.bin", "bootloader/hekate_ipl.ini", "bootloader/nyx.ini", "exosphere.ini",
         "switch/.overlays/ovlmenu.ovl"}
ANDROID = {
    "switchroot/install/": ("boot.img", "recovery.img", "nx-plat.dtimg"),
    "switchroot/android/": ("bl31.bin", "bl33.bin", "boot.scr"),
}
ANDROID_BILDER = "https://wiki.lineageos.org/images/device_specific/nx/"


def quote(text):
    if "'" in text or "\n" in text:
        raise BuildError(f"Unzulässiges Zeichen in {text}")
    return f"'{text}'"


def lay_out(names, nro, folder=None):
    """Prüft den Inhalt eines ZIPs und liefert die Schritte nach dem Herunterladen."""
    files = [n for n in names if not n.endswith("/")]
    if any(n.startswith("/") or ".." in n.split("/") or "\\" in n for n in files):
        raise BuildError("unzulässiger Pfad im Archiv")
    if nro:
        hits = [n for n in files if n.lower().endswith(".nro")]
        if len(hits) != 1:
            raise BuildError(f"keine eindeutige .nro im Archiv: {files[:20]}")
        return [f"unzip {TEMP} {STAGE}", f"move {quote(STAGE + hits[0])} {quote('/' + nro)}"]

    if folder:
        top = files[0].split("/")[0] + "/"
        return [f"unzip {TEMP} {STAGE}", f"move {quote(STAGE + (top if all(n.startswith(top) for n in files) else ''))} {quote(f'/{folder}/')}"]

    tops = {n.split("/")[0] for n in files if "/" in n}
    base = ""
    if len(tops) == 1 and not tops & ROOTS:
        base = tops.pop() + "/"
        files = [n[len(base):] for n in files if n.startswith(base)]
        tops = {n.split("/")[0] for n in files if "/" in n}
    taken = [n for n in files if n in OWNED]
    if taken or not tops or tops - ROOTS:
        raise BuildError(f"Archiv passt nicht auf die SD-Karte: {taken or files[:20]}")
    # Lose Dateien wie LICENSE oder README bleiben im Zwischenordner und werden gelöscht.
    return [f"unzip {TEMP} {STAGE}"] + [f"move {quote(f'{STAGE}{base}{t}/')} /{t}/" for t in sorted(tops)]


def from_github(entry):
    release = latest_release({"repo": entry["repo"]})
    hits = [a for a in release["assets"] if re.search(entry["asset"], a["name"])]
    if len(hits) != 1:
        raise BuildError(f"{len(hits)} Treffer: {[a['name'] for a in release['assets']]}")
    url, nro = hits[0]["browser_download_url"], entry.get("nro")
    # Rollende Releases heißen immer gleich, dort zählt das Datum.
    version = release["tag_name"] if re.search(r"\d", release["tag_name"]) else hits[0]["updated_at"][:10]
    if url.lower().endswith(".nro"):
        return version, [f"download {quote(url)} {quote('/' + nro)}"]
    names = zipfile.ZipFile(io.BytesIO(fetch(url))).namelist()
    return version, [f"delete {STAGE}", f"download {quote(url)} {TEMP}", *lay_out(names, nro, entry.get("ordner"))]


def from_lineage(entry):
    device = entry["lineage"]
    builds = json.loads(fetch(f"https://download.lineageos.org/api/v2/devices/{device}/builds"))
    newest = max(builds, key=lambda b: b["date"])
    files = {f["filename"]: f["url"] for f in newest["files"]}
    steps = []
    for folder, names in ANDROID.items():
        for name in names:
            if name not in files:
                raise BuildError(f"{name} fehlt im Build {newest['date']}: {sorted(files)}")
            steps.append(f"download {quote(files[name])} /{folder}{name}")
    for name in ("bootlogo_android.bmp", "icon_android_hue.bmp"):
        steps.append(f"download {ANDROID_BILDER}{name} /switchroot/android/{name}")
    system = [n for n in files if n.startswith("lineage-") and n.endswith(".zip")]
    if len(system) != 1:
        raise BuildError(f"System-ZIP nicht eindeutig: {sorted(files)}")
    steps.append(f"download {quote(files[system[0]])} /switchroot/install/{system[0]}")
    steps.append("copy ../dateien/android.ini /bootloader/ini/android.ini")
    return f"{newest['version']} vom {newest['date']}", steps


def from_store(entry):
    release = api("github.com", f"{REPO}/releases/tags/lager")
    parts = {}
    for asset in release["assets"]:
        match = re.fullmatch(rf"{entry['lager']}_(.+)_(\d+)von(\d+)\.zip", asset["name"])
        if match:
            parts.setdefault((match[1], int(match[3])), {})[int(match[2])] = asset
    done = {key: found for key, found in parts.items() if len(found) == key[1]}
    if not done:
        raise BuildError("liegt noch nicht vollständig im Lager")
    version, _ = key = max(done, key=lambda k: max(a["updated_at"] for a in done[k].values()))
    steps = []
    for number in sorted(done[key]):
        steps += [f"download {done[key][number]['browser_download_url']} {TEMP}", f"unzip {TEMP} /", f"delete {TEMP}"]
    return version, steps


def item(entry, version, steps):
    name = entry["name"]
    done = f"{name} ist installiert." + (" Aktiv nach einem Neustart." if entry.get("neustart") else "")
    clean = [f"delete {TEMP}", f"delete {STAGE}"]
    return "\n".join([
        f"[{name} - {re.sub(r'[^\w.+ -]', '', version).replace(' - ', ' ')}]", "try:", *steps, *clean, f"notify {quote(done)}",
        "try:", *clean, f"notify {quote(name + ' wurde nicht installiert. Bitte WLAN und Speicherplatz prüfen.')}", "force_failure", "",
    ])


def main():
    config = tomllib.loads((ROOT / "downloader.toml").read_text(encoding="utf-8"))
    OUT.mkdir(exist_ok=True)
    cache_file = OUT / "katalog.json"
    cache = json.loads(cache_file.read_text(encoding="utf-8")) if cache_file.exists() else {}
    fresh = {}
    for title, entries in config.items():
        text, group, page = [f";title={title.capitalize()}", ""], None, None
        paged = any("seite" in entry for entry in entries)
        for entry in entries:
            source = from_github if "repo" in entry else from_lineage if "lineage" in entry else from_store
            try:
                version, steps = source(entry)
                print(f"  {entry['name']:<18} {version}")
            except (BuildError, KeyError, ValueError, zipfile.BadZipFile) as error:
                kept = cache.get(entry["name"])
                print(f"::warning::{entry['name']}: {error} ({'alter Stand bleibt' if kept else 'ausgelassen'})")
                if not kept:
                    continue
                version, steps = kept
            fresh[entry["name"]] = [version, steps]
            if paged and entry.get("seite", title.capitalize()) != page:
                page, group = entry.get("seite", title.capitalize()), None
                text += [f"[@{page}]", ""]
            if entry["gruppe"] != group:
                group = entry["gruppe"]
                text += [f"[{group}]", ""]
            text.append(item(entry, version, steps))
        if title == "apps":
            text += ["[Gut zu wissen]", ";mode=table", ";alignment=left", ";spacing=4", ";section_text_color=text",
                     "'Module starten mit der Konsole.' = ''", "'Bleibt der Start danach hängen: den neuen' = ''",
                     "'Ordner in atmosphere/contents löschen.' = ''", ""]
        if title == "systeme":
            text += ["[Danach in hekate]", ";mode=table", ";alignment=left", ";spacing=4", ";section_text_color=text",
                     "'Android und Ubuntu brauchen eine eigene' = ''", "'Partition: Tools, Partition SD Card.' = ''",
                     "'Das löscht die Karte. Erst sichern!' = ''", "'Ablauf: docs/DOWNLOADER.md im Repo.' = ''", ""]
        (OUT / f"{title}.ini").write_text("\n".join(text), encoding="utf-8")
    cache_file.write_text(json.dumps(fresh, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    try:
        version = api("github.com", f"{REPO}/releases/latest")["tag_name"]
        (OUT / "stand.ini").write_text(f"[vela]\nversion={version}\n", encoding="utf-8")
    except BuildError as error:
        print(f"::warning::Pack-Version: {error}")
    if not fresh:
        sys.exit("Keine Quelle erreichbar.")


if __name__ == "__main__":
    main()
