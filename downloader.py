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

from build import DIST, HOC_VERSION, ROOT, BuildError, api, fetch, latest_release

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
FIRMWARE_REPO = "THZoria/NX_Firmware"
FIRMWARE = "/Vela-Firmware/"
AMS_TARGET = ("https://raw.githubusercontent.com/Atmosphere-NX/Atmosphere/{}/libraries/libvapours/include/vapours/ams/"
              "ams_target_firmware.h")
ANDROID = {
    "switchroot/install/": ("boot.img", "recovery.img", "nx-plat.dtimg"),
    "switchroot/android/": ("bl31.bin", "bl33.bin", "boot.scr"),
}
ANDROID_BILDER = "https://wiki.lineageos.org/images/device_specific/nx/"


def short(version):
    """Kurze Angabe für den rechten Rand, damit links der ganze Name Platz hat."""
    if day := re.fullmatch(r"20\d\d-(\d\d)-(\d\d)", version):
        return f"{day[2]}.{day[1]}."
    number = re.search(r"\d+(?:\.\d+){0,2}", version)
    return number[0] if number and len(number[0]) <= 8 else version[:8].strip(" -_.")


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
        hits = [n for n in files if n.lower().endswith(Path(nro).suffix.lower())]
        if len(hits) != 1:
            raise BuildError(f"keine eindeutige {Path(nro).suffix} im Archiv: {files[:20]}")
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
    release = latest_release(entry)
    hits = [a for a in release["assets"] if re.search(entry["asset"], a["name"])]
    if len(hits) != 1:
        raise BuildError(f"{len(hits)} Treffer: {[a['name'] for a in release['assets']]}")
    url, nro = hits[0]["browser_download_url"], entry.get("nro")
    # Rollende Releases heißen immer gleich, dort zählt das Datum.
    version = release["tag_name"] if re.search(r"\d", release["tag_name"]) else hits[0]["updated_at"][:10]
    if nro and not url.lower().endswith(".zip"):
        return version, [f"download {quote(url)} {quote('/' + nro)}"]
    names = zipfile.ZipFile(io.BytesIO(fetch(url))).namelist()
    names = [n for n in names if not any(re.search(rule, n) for rule in entry.get("exclude", ()))]
    if "pick" in entry:
        names = [n for n in names if re.search(entry["pick"], n.split("/")[-1])]
    return version, [f"delete {STAGE}", f"download {quote(url)} {TEMP}", *lay_out(names, nro, entry.get("ordner"))]


def from_pack(entry):
    """Teil des Packs, mit derselben Quelle wie in pack.toml."""
    sources = {s["name"]: s for s in tomllib.loads((ROOT / "pack.toml").read_text(encoding="utf-8"))["source"]}
    version, steps = None, []
    for name in entry["teile"]:
        found, more = from_github({**sources[name], "nro": sources[name].get("copy")})
        version, steps = version or found, steps + more
    return version, steps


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
        f"[{entry.get('titel', name)} - {short(version)}]", "try:", *steps, *clean, f"notify {quote(done)}",
        "try:", *clean, f"notify {quote(name + ' wurde nicht installiert. Bitte WLAN und Speicherplatz prüfen.')}", "force_failure", "",
    ])


def supported_firmware(atmosphere):
    """Höchste Firmware, die eine Atmosphère-Version laut ihrem Quelltext kennt."""
    text = fetch(AMS_TARGET.format(atmosphere)).decode()
    match = re.search(r"define ATMOSPHERE_TARGET_FIRMWARE_CURRENT ATMOSPHERE_TARGET_FIRMWARE_(\d+)_(\d+)_(\d+)", text)
    if not match:
        raise BuildError(f"Atmosphère {atmosphere} nennt keine Firmware")
    return tuple(map(int, match.groups()))


def firmware_url(limit, known):
    """Neueste Firmware bis limit. Der Inhalt wird nur geprüft, wenn die Datei neu ist."""
    releases = {tuple(map(int, r["tag_name"].split("."))): r for r in api("github.com", f"{FIRMWARE_REPO}/releases?per_page=100")
                if re.fullmatch(r"\d+\.\d+\.\d+", r["tag_name"])}
    fitting = [v for v in releases if v <= limit]
    if not fitting:
        raise BuildError(f"keine Firmware bis {limit}")
    newest = max(fitting)
    hits = [a["browser_download_url"] for a in releases[newest]["assets"] if a["name"].lower().endswith(".zip")]
    if len(hits) != 1:
        raise BuildError(f"Firmware {newest}: {len(hits)} Archive")
    if hits[0] not in known:
        names = zipfile.ZipFile(io.BytesIO(fetch(hits[0]))).namelist()
        # Daybreak braucht alle Dateien direkt in einem Ordner.
        if len(names) < 100 or not all(re.fullmatch(r"[0-9a-f]{32}(\.cnmt)?\.nca", n) for n in names):
            raise BuildError(f"Firmware {newest} hat einen unerwarteten Aufbau: {names[:5]}")
    return ".".join(map(str, newest)), hits[0]


def firmware_page(known):
    """Seite Firmware. Sie bietet nur Versionen an, die Atmosphère im Pack kennt, und nie eine ältere als die installierte."""
    versions_file = DIST / "versions.json"
    versions = json.loads((versions_file if versions_file.exists() else ROOT / "versions.json").read_text(encoding="utf-8"))
    ams = versions["Atmosphère"]
    newest = firmware_url(supported_firmware(ams), known)
    offers = [(f"Firmware {newest[0]}", newest)]
    hoc = fetch(HOC_VERSION.format(versions["Horizon OC"])).decode().strip()
    if hoc != ams:
        tuned = firmware_url(supported_firmware(hoc), known)
        if tuned != newest:
            offers.append((f"Firmware {tuned[0]} mit Übertaktung", tuned))
    table = [";mode=table", ";alignment=left", ";spacing=4", ";section_text_color=text"]

    text = [";title=Firmware", "", "[Installiert]", ";mode=table", "'Firmware' = '{hos_version}'", "'Atmosphère' = '{ams_version}'", "",
            "[Erst Vela aktualisieren]", f";ams_version=<{ams}", *table,
            "'Diese Atmosphère ist zu alt für die' = ''", "'neue Firmware. Danach neu starten.' = ''", "",
            "[Alles aktuell]", f";hos_version=>={newest[0]}", *table, "'Neuer kann das Pack noch nicht.' = ''", "",
            "[Herunterladen]", ""]
    for title, (version, url) in offers:
        text += [f"[{title}]", f";ams_version=>={ams}", f";hos_version=<{version}", "try:", f"delete {FIRMWARE}", f"delete {TEMP}",
                 f"download {quote(url)} {TEMP}", f"unzip {TEMP} {FIRMWARE}", f"delete {TEMP}",
                 f"notify 'Firmware {version} liegt bereit. Jetzt in Sphaira Daybreak öffnen.' 22 left word 9000",
                 "try:", f"delete {TEMP}", f"delete {FIRMWARE}",
                 "notify 'Nicht geladen. Bitte WLAN prüfen, es braucht 1 GB freien Speicher.' 22 left word 9000", "force_failure", ""]
    text += ["[Hilfe]", "[*Anleitung]", "[Danach in Daybreak]", *table, "'1. Install, Ordner Vela-Firmware' = ''", "'2. Continue, Preserve settings' = ''",
             "'3. Install (FAT32 + exFAT)' = ''", "'4. Continue, am Ende Reboot' = ''",
             "'Niemals Reset to factory settings,' = ''", "'das löscht Spiele und Spielstände.' = ''", ""]
    if len(offers) > 1:
        text += ["[Übertaktung]", *table, f"'Horizon OC kennt erst Firmware {offers[1][1][0]}.' = ''",
                 "'Startet die CFW danach nicht: in hekate' = ''", "'More Configs, emuMMC ohne OC.' = ''", ""]
    (OUT / "firmware.ini").write_text("\n".join(text), encoding="utf-8")
    print("  Firmware           " + ", ".join(o[1][0] for o in offers))
    return [o[1][1] for o in offers]


def main():
    config = tomllib.loads((ROOT / "downloader.toml").read_text(encoding="utf-8"))
    OUT.mkdir(exist_ok=True)
    cache_file = OUT / "katalog.json"
    cache = json.loads(cache_file.read_text(encoding="utf-8")) if cache_file.exists() else {}
    fresh = {}
    for title, entries in config.items():
        text, group = [f";title={title.capitalize()}", ""], None
        for entry in entries:
            source = from_pack if "teile" in entry else from_github if "repo" in entry else from_lineage if "lineage" in entry else from_store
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
            if entry["gruppe"] != group:
                group = entry["gruppe"]
                text += [f"[{group}]", ""]
            text.append(item(entry, version, steps))
        # Hinweise liegen in einem Untermenü, damit die Liste übersichtlich bleibt.
        if title == "module":
            text += ["[Hilfe]", "[*Anleitung]", "[Gut zu wissen]", ";mode=table", ";alignment=left", ";spacing=4", ";section_text_color=text",
                     "'Module starten mit der Konsole.' = ''", "'Bleibt der Start danach hängen: den neuen' = ''",
                     "'Ordner in atmosphere/contents löschen.' = ''", ""]
        if title == "systeme":
            text += ["[Hilfe]", "[*Anleitung]", "[Danach in hekate]", ";mode=table", ";alignment=left", ";spacing=4", ";section_text_color=text",
                     "'Android und Ubuntu brauchen eine eigene' = ''", "'Partition: Tools, Partition SD Card.' = ''",
                     "'Das löscht die Karte. Erst sichern!' = ''", "'Ablauf: docs/DOWNLOADER.md im Repo.' = ''", ""]
        (OUT / f"{title}.ini").write_text("\n".join(text), encoding="utf-8")
    known = cache.get("Firmware", [])
    try:
        fresh["Firmware"] = firmware_page(known)
    except (BuildError, KeyError, ValueError, zipfile.BadZipFile) as error:
        print(f"::warning::Firmware: {error} (alter Stand bleibt)")
        if known:
            fresh["Firmware"] = known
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
