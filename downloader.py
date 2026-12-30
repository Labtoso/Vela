#!/usr/bin/env python3
"""Erzeugt die Listen für den Vela-Downloader (Ordner downloader/).

Lässt sich eine Quelle nicht auflösen, bleibt ihr letzter bekannter Stand erhalten.
"""
import io
import json
import os
import re
import sys
import tomllib
import zipfile
from pathlib import Path

from build import DIST, HOC_VERSION, ROOT, BuildError, api, fetch, latest_release

OUT = ROOT / "downloader"
REPO = "Labtoso/Vela"
TEMP = "/config/vela/laden.zip"
ENTRY = "/config/vela/eintrag.ini"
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
    if day := re.search(r"^\D*20\d\d[-.](\d\d)[-.](\d\d)$", version):
        return f"{day[2]}.{day[1]}."
    if day := re.fullmatch(r"(\d\d)/(\d\d)/20\d\d", version):   # JKSV nennt den Monat zuerst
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
    version = entry.get("version") or (release["tag_name"] if re.search(r"\d", release["tag_name"]) else hits[0]["updated_at"][:10])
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
    if not (OUT / "ini" / f"{entry['name']}.ini").exists() and entry["lager"] not in ("retroarch", "mgba"):
        save_ini(entry["name"], zipfile.ZipFile(io.BytesIO(fetch(done[key][1]["browser_download_url"]))))
    steps = []
    for number in sorted(done[key]):
        steps += [f"download {done[key][number]['browser_download_url']} {TEMP}", f"unzip {TEMP} /", f"delete {TEMP}"]
    if "eintrag" in entry:
        # Das Archiv bringt seinen eigenen Eintrag mit, deshalb kommt der umbenannte erst danach an seinen Platz.
        file = OUT / "ini" / f"{entry['name']}.ini"
        text = re.sub(r"^\[.+\]$", f"[{entry['eintrag'].format(re.split('[-.]', version)[0])}]", file.read_text(encoding="utf-8"), count=1, flags=re.M)
        file.write_text(text, encoding="utf-8")
        target = text.split("\n", 1)[0][2:]
        steps = [f"download {RAW}downloader/ini/{entry['name']}.ini {ENTRY}", *steps, f"copy {ENTRY} /bootloader/ini/{target}", f"delete {ENTRY}"]
    return version, steps


L4T_MARKS = "/config/vela/l4t/"
L4T_LIST = "/config/vela/l4t_teile.ini"


def from_l4t(entry):
    """Linux-Image in Teilen (l4t.00, l4t.01, ...), das hekate mit Flash Linux auf die Karte schreibt."""
    releases = [r for r in api("github.com", f"{entry['l4t']}/releases") if any(a["name"] == "l4t.00" for a in r["assets"])]
    if not releases:
        raise BuildError("kein Release mit l4t.00")
    urls = {a["name"]: a["browser_download_url"] for a in releases[0]["assets"]}
    parts = sorted(n for n in urls if re.fullmatch(r"l4t\.\d\d", n))
    if parts != [f"l4t.{i:02}" for i in range(len(parts))]:
        raise BuildError(f"Teile unvollständig: {parts}")
    boot = zipfile.ZipFile(io.BytesIO(fetch(urls[entry["dateien"]])))
    layout = lay_out(boot.namelist(), None)
    save_ini(entry["name"], boot)
    # Ein Klick lädt alles. Jeder fertige Teil bekommt eine Marke, nach einem Abbruch
    # macht derselbe Eintrag deshalb beim ersten fehlenden Teil weiter.
    version = releases[0]["tag_name"]
    marks = f"{L4T_MARKS}{version}/"
    sections = ["[anfang]", "try:", f"path_exists {marks}", "try:", "delete /switchroot/install/l4t.*", f"delete {L4T_MARKS}",
                f"mkdir {marks}", "", "[start]", "try:", f"path_exists {marks}start",
                "try:", f"download {quote(urls[entry['dateien']])} {TEMP}", *layout, f"touch {marks}start", ""]
    for n in parts:
        sections += [f"[{n}]", "try:", f"path_exists {marks}{n}", f"path_exists /switchroot/install/{n}",
                     "try:", f"download {quote(urls[n])} /switchroot/install/{n}", f"touch {marks}{n}", ""]
    (OUT / "ini").mkdir(exist_ok=True)
    (OUT / "ini/l4t_teile.ini").write_text("\n".join(sections), encoding="utf-8")
    return version, [f"download {RAW}downloader/ini/l4t_teile.ini {L4T_LIST}"] + [
        f"exec {name} {L4T_LIST}" for name in ("anfang", "start", *parts)]


def from_crdroid(entry):
    device = entry["crdroid"]
    build = json.loads(fetch(f"https://raw.githubusercontent.com/crdroidandroid/android_vendor_crDroidOTA/15.0/{device}.json"))["response"][0]
    date = re.search(r"-(20\d{6})-", build["filename"])[1]
    feed = fetch(f"https://sourceforge.net/projects/crdroid/rss?path=/{device}/11.x/recovery").decode()
    base = f"https://downloads.sourceforge.net/project/crdroid/{device}/11.x/"
    steps = []
    for target in ("switchroot/install/boot.img", "switchroot/install/recovery.img", "switchroot/install/nx-plat.dtimg",
                   "switchroot/android/bl31.bin", "switchroot/android/bl33.bin", "switchroot/android/boot.scr",
                   "switchroot/android/bootlogo_android.bmp", "switchroot/android/icon_android_hue.bmp", "bootloader/ini/android.ini"):
        stem, kind = target.rsplit("/", 1)[1].rsplit(".", 1)
        name = f"{stem}-{date}.{kind}"
        if f"/{name}/" not in feed:
            raise BuildError(f"{name} fehlt")
        steps.append(f"download {quote(f'{base}recovery/{name}')} /{target}")
        if kind == "ini":
            save_ini(entry["name"], fetch(f"{base}recovery/{name}"))
    # Die ROM liegt mal im Ordner der Reihe, mal darüber. Maßgeblich ist die Dateiliste.
    listing = fetch(f"https://sourceforge.net/projects/crdroid/rss?path=/{device}").decode()
    rom = re.search(rf"/projects/crdroid/files/({device}/(?:[^/<]+/)?{re.escape(build['filename'])})/download", listing)
    if not rom:
        raise BuildError(f"{build['filename']} fehlt")
    return build["version"], [*steps, f"download {quote('https://downloads.sourceforge.net/project/crdroid/' + rom[1])} /switchroot/install/{build['filename']}"]


def save_ini(name, source):
    """Hebt den Starteintrag eines Systems auf, damit er sich einzeln wiederherstellen lässt."""
    if isinstance(source, zipfile.ZipFile):
        hits = [n for n in source.namelist() if re.fullmatch(r"bootloader/ini/[^/]+\.ini", n)]
        if len(hits) != 1:
            print(f"::warning::{name}: {len(hits)} Starteinträge")
            return
        target, source = hits[0].split("/")[-1], source.read(hits[0])
    else:
        target = "android.ini"
    (OUT / "ini").mkdir(exist_ok=True)
    (OUT / "ini" / f"{name}.ini").write_bytes(f"; {target}\n".encode() + source.replace(b"\r\n", b"\n"))


def item(entry, version, steps):
    name = entry["name"]
    done = (f"{name} ist geladen. Weiter in hekate, siehe Anleitung." if entry.get("menue") in ("Android", "Linux") else f"{name} ist installiert.") + (" Aktiv nach einem Neustart." if entry.get("neustart") else "")
    clean = [f"delete {TEMP}", f"delete {STAGE}"]
    failed = f"{name} wurde nicht installiert. Bitte WLAN und Speicherplatz prüfen."
    if "l4t" in entry:
        failed = f"{name} ist noch nicht vollständig. Einfach nochmal antippen, es geht dort weiter."
    elif entry.get("menue") == "Linux":     # nutzt dieselben Dateinamen in switchroot/install
        steps = [f"delete {L4T_MARKS}", *steps]
    return "\n".join([
        f"[{entry.get('titel', name)} - {short(version)}]", "try:", *steps, *clean, f"notify {quote(done)}",
        "try:", *clean, f"notify {quote(failed)}", "force_failure", "",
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


# Ohne Kasten: Ultrahand zeichnet ihn höher als seinen Platz, der nächste schneidet dann in die Schrift.
TABLE = [";mode=table", ";background=false", ";alignment=left", ";spacing=5", ";gap=16", ";wrapping_mode=word", ";section_text_color=text"]
GAP = ["[gap]", ";mode=table", ";background=false", ";gap=30", ""]
UPDATE = "/config/vela/update.zip"
NEW = os.environ.get("VERSION")      # beim Bauen: die Version, die gleich veröffentlicht wird
BOOT = "/switch/.packages/Vela-Downloader/boot_package.ini"
RAW = f"https://raw.githubusercontent.com/{REPO}/main/"


def heading(title, value="", *source):
    """Überschrift mit Wert am rechten Rand. Anders als [Titel] allein beendet sie kein Untermenü."""
    return [f"[{title}]", ";mode=table", ";background=false", ";header_indent=true", ";section_text_color=header", *source, f"{quote(title)} = {quote(value)}", ""]


def paragraphs(*lines):
    return [row for line in lines for row in ("[Text]", *TABLE, f"{quote(line)} = ''", "")]


def text_box(title, *lines):
    return [*heading(title), *paragraphs(*lines), *GAP]


def firmware_steps(version, url):
    return ["try:", f"delete {FIRMWARE}", f"delete {TEMP}", f"download {quote(url)} {TEMP}", f"unzip {TEMP} {FIRMWARE}", f"delete {TEMP}",
            f"notify 'Firmware {version} liegt bereit. Weiter in Daybreak, Ordner Vela-Firmware.' 22 left word 9000",
            "try:", f"delete {TEMP}", f"delete {FIRMWARE}",
            "notify 'Nicht geladen. Bitte WLAN prüfen, es braucht 1 GB freien Speicher.' 22 left word 9000", "force_failure", ""]


def changelog():
    """Neuerungen je Version aus den Commit-Texten."""
    releases = [r for r in api("github.com", f"{REPO}/releases?per_page=30") if re.fullmatch(r"\d\.\d+\.\d+", r["tag_name"])]
    if NEW and all(r["tag_name"] != NEW for r in releases):
        releases.append({"tag_name": NEW, "created_at": "9999"})
    releases.sort(key=lambda r: r["created_at"], reverse=True)
    commits = api("github.com", f"{REPO}/commits?per_page=100")
    text = [";title=Neueste Änderungen", ""]
    shown = 0
    for number, release in enumerate(releases):
        before = releases[number + 1]["created_at"] if number + 1 < len(releases) else ""
        lines = [c["commit"]["message"].splitlines()[0].replace("'", "’") for c in commits
                 if before < c["commit"]["committer"]["date"] <= release["created_at"]]
        lines = [line for line in lines if not re.match(r"Listen aktualisiert|Versionsstand|Merge ", line)]
        if lines and shown < 5:
            text += [f"[Vela {release['tag_name']}]", "", *paragraphs(*lines)]
            shown += 1
    return text


def update_steps():
    """Die Schritte aus [aktualisieren] für die Seite selbst. Das spart eine Ebene exec."""
    text = (ROOT / "sd" / BOOT.lstrip("/")).read_text(encoding="utf-8")
    steps = re.search(r"^\[aktualisieren\]\n(.*?)(?=^\[|^#|\Z)", text, re.S | re.M)[1].split("\n")
    return [f"{line} /config/vela/schritte.ini" if line.startswith("exec ") else line for line in steps if line]


def updater_page(known):
    """Seite Vela Updater. Die Firmware ist auf das begrenzt, was Atmosphère im Pack kennt."""
    versions_file = DIST / "versions.json"
    versions = json.loads((versions_file if versions_file.exists() else ROOT / "versions.json").read_text(encoding="utf-8"))
    ams = versions["Atmosphère"]
    limit = supported_firmware(ams)
    releases = {tuple(map(int, r["tag_name"].split("."))): r for r in api("github.com", f"{FIRMWARE_REPO}/releases?per_page=100")
                if re.fullmatch(r"\d+\.\d+\.\d+", r["tag_name"])}
    newest, url = firmware_url(limit, known)
    hoc = fetch(HOC_VERSION.format(versions["Horizon OC"])).decode().strip()
    tuned = supported_firmware(hoc)
    pack = NEW or api("github.com", f"{REPO}/releases/latest")["tag_name"]
    installed = f"matching_ini_val /config/vela/version.ini vela version {pack}"
    text = [";title=Vela Updater", "", "[@CFW Pack]", *heading("Installiert", "{ini_file(vela,version)}", "ini_file /config/vela/version.ini"),
            f"[Vela - {pack}]", f";visibility_condition=!{installed}", *update_steps(), "",
            "[Vela - aktuell]", f";visibility_condition={installed}",
            f"notify 'Die neueste Version {pack} ist schon installiert.' 22 left word 6000", "",
            "[In hekate fortfahren]", f";visibility_condition=path_exists {UPDATE}", "reboot HEKATE", "", *GAP,
            *heading("Firmware", "{hos_version}"),
            f"[Switch Firmware - {newest}]", f";ams_version=>={ams}", f";hos_version=<{newest}", *firmware_steps(newest, url),
            "[Switch Firmware - warten]", f";ams_version=<{ams}",
            "notify 'Bitte zuerst Vela aktualisieren und neu starten. Diese Firmware braucht das neue Atmosphère.' 22 left word 9000", "force_failure", "",
            "[Switch Firmware - aktuell]", f";hos_version=>={newest}", f";ams_version=>={ams}",
            "notify 'Die Firmware ist aktuell. Neuere Versionen kann das Pack noch nicht.' 22 left word 6000", ""]
    text += ["[Cheats]", "", "[Neue Cheats laden]", "try:", f"download https://github.com/{REPO}/releases/download/lager/cheats.vdb /config/vela/cheats.vdb",
             "notify 'Die Cheats sind auf dem neuesten Stand.'",
             "try:", "notify 'Nicht geladen. Bitte WLAN prüfen.'", "force_failure", ""]
    text += ["[Infos]", "", "[*Neueste Änderungen]", ";mode=forwarder", "package_source /switch/.packages/Vela-Downloader/listen/changelog.ini",
             "try:", f"download-no-retry https://github.com/{REPO}/releases/latest/download/changelog.ini /switch/.packages/Vela-Downloader/listen/changelog.ini",
             "try:", f"download-no-retry {RAW}downloader/changelog.ini /switch/.packages/Vela-Downloader/listen/changelog.ini", ""]
    # Ein Untermenü reicht bis zur nächsten Seite, deshalb steht es am Ende.
    text += ["[*Anleitung]", *text_box("Danach in Daybreak", "1. In Sphaira Daybreak öffnen, Install", "2. Ordner Vela-Firmware, Continue",
                                      "3. Preserve settings", "4. Install (FAT32 + exFAT), Continue", "5. Am Ende Reboot",
                                      "Niemals Reset to factory settings. Das löscht Spiele und Spielstände.")]
    if tuned < limit:
        text += text_box("Übertaktung", f"Horizon OC kennt erst Firmware {'.'.join(map(str, tuned))}.",
                         "Startet die CFW danach nicht: in hekate More Configs, CFW-EmuMMC (Kein OC).")
    text += ["[@Erweitert]", "[Vela-Downloader]", f"exec selbst_aktualisieren {BOOT}", "", *GAP,
             "[*Firmware Archiv]", ""]
    for version in sorted((v for v in releases if (18, 0, 0) <= v <= limit), reverse=True):
        hits = [a["browser_download_url"] for a in releases[version]["assets"] if a["name"].lower().endswith(".zip")]
        if len(hits) == 1:
            name = ".".join(map(str, version))
            text += [f"[Firmware {name}]", *firmware_steps(name, hits[0])]
    text += GAP + text_box("Hinweis", "Ein Wechsel auf eine ältere Firmware kann das emuMMC unbrauchbar machen. Vorher in hekate sichern.",
                     f"Das Pack unterstützt höchstens {newest}.")
    (OUT / "updater.ini").write_text("\n".join(text), encoding="utf-8")
    (OUT / "changelog.ini").write_text("\n".join(changelog()), encoding="utf-8")
    print(f"  Firmware           {newest}")
    return [url]


def boot_entries():
    """Untermenü Hekate INIs: stellt gelöschte Starteinträge der Systeme wieder her."""
    text = ["[*Hekate INIs]", ""]
    for name in ("Android Tablet", "CrDroid", "Armada OS", "Fedora", "Lakka", "Ubuntu Bionic", "Ubuntu Jammy", "Ubuntu Noble"):
        file = OUT / "ini" / f"{name}.ini"
        if name == "Android Tablet":
            source, target, title = "sd/switch/.packages/Vela-Downloader/dateien/android.ini", "android.ini", "Android LineageOS"
        elif file.exists():
            source, title = f"downloader/ini/{name.replace(' ', '%20')}.ini", name
            target = file.read_text(encoding="utf-8").split("\n", 1)[0][2:]
        else:
            continue
        text += [f"[{title} - SD]", "try:", f"download {RAW}{source} {quote(f'/bootloader/ini/{target}')}",
                 f"notify {quote(f'{title} steht wieder unter More Configs.')}", "try:", "notify 'Nicht geladen. Bitte WLAN prüfen.'", "force_failure", ""]
    return text


SOURCES = {"teile": from_pack, "repo": from_github, "lineage": from_lineage, "lager": from_store, "l4t": from_l4t, "crdroid": from_crdroid}
TITLES = {"apps": "Apps", "systeme": "Systeme & Payloads", "emulatoren": "Emulatoren", "module": "System Module", "overlays": "Overlays"}


def main():
    config = tomllib.loads((ROOT / "downloader.toml").read_text(encoding="utf-8"))
    OUT.mkdir(exist_ok=True)
    cache_file = OUT / "katalog.json"
    cache = json.loads(cache_file.read_text(encoding="utf-8")) if cache_file.exists() else {}
    fresh = {}
    for title, entries in config.items():
        text, group, menu = [f";title={TITLES[title]}", ""], None, None
        if "menue" in entries[0]:
            text += [f"[{TITLES[title]}]", ""]
        for entry in entries:
            source = next(function for key, function in SOURCES.items() if key in entry)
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
            if entry.get("menue") != menu:
                # Hekate INIs steht wie die Systeme vor den weiteren Systemen.
                if entry["menue"] == "Weitere Systeme":
                    text += boot_entries()
                menu = entry["menue"]
                text += [f"[*{menu}]", ""]
            # Eine leere Überschrift beendet ein Untermenü, deshalb gibt es sie nur davor.
            if not menu and entry["gruppe"] != group:
                group = entry["gruppe"]
                text += [f"[{group}]", ""]
            text.append(item(entry, version, steps))
        if title == "module":
            text += ["[*Anleitung]", *text_box("Gut zu wissen", "Module starten mit der Konsole.",
                                               "Bleibt der Start danach hängen: den neuen Ordner in atmosphere/contents löschen.")]
        if title == "systeme":
            text += ["[*Anleitung]", *text_box("Vor dem Laden", "In hekate: Tools, Partition SD Card. Das löscht die ganze Karte samt emuMMC. Erst sichern!",
                                               "Android braucht 10 GB, Ubuntu und Fedora 16 GB, Armada OS 32 GB."),
                     *text_box("Nach dem Laden", "Wieder Partition SD Card, dann Flash Linux oder Flash Android.",
                               "Danach Dump Joy-Con BT. Start über More Configs."),
                     *text_box("Armada OS", "Ein Klick lädt alles, rund 20 GB. Am Ladekabel lassen, kein Standby. Nach einem Abbruch nochmal antippen, fertige Teile bleiben.",
                               "Nur auf der OLED getestet. Läuft langsam, kein Bild am Fernseher.")]
        (OUT / f"{title}.ini").write_text("\n".join(text), encoding="utf-8")
    known = cache.get("Firmware", [])
    try:
        fresh["Firmware"] = updater_page(known)
    except (BuildError, KeyError, ValueError, zipfile.BadZipFile) as error:
        print(f"::warning::Firmware: {error} (alter Stand bleibt)")
        if known:
            fresh["Firmware"] = known
    cache_file.write_text(json.dumps(fresh, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    try:
        version = NEW or api("github.com", f"{REPO}/releases/latest")["tag_name"]
        (OUT / "stand.ini").write_text(f"[vela]\nversion={version}\n", encoding="utf-8")
    except BuildError as error:
        print(f"::warning::Pack-Version: {error}")
    if not fresh:
        sys.exit("Keine Quelle erreichbar.")


if __name__ == "__main__":
    main()
