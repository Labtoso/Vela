#!/usr/bin/env python3
"""Baut das CFW-Pack: Releases laden, zusammenstellen, prüfen, als ZIP ausgeben.

Aufruf:  python build.py [--version 1.0.0] [--repo Besitzer/Name] [--check]
Ein GITHUB_TOKEN in der Umgebung erhöht das Abruflimit der GitHub-API.
"""
import argparse
import hashlib
import io
import json
import os
import re
import shutil
import struct
import sys
import time
import tomllib
import urllib.error
import urllib.parse
import urllib.request
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath

import design
import klaenge
import themen

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
SD = DIST / "sd"
LOGO_OFFSETS = "https://raw.githubusercontent.com/friedkeenan/switch-logo-patcher/master/gen_patches.py"
HOC_VERSION = "https://raw.githubusercontent.com/Horizon-OC/Horizon-OC/{}/ams_ver.txt"
# Persönliche Einstellungen. Sie liegen im Vollpack, aber nicht im Update.
PERSONAL = {"config/ultrahand/config.ini", "config/ultrahand/packages.ini", "switch/.packages/package.ini", "config/ultrahand/theme.ini", "config/sphaira/config.ini",
            "bootloader/nyx.ini", "atmosphere/config/override_config.ini", "config/vela/stand_1.2.1", "config/vela/stand_1.3",
            "config/vela/stand_1.4", "config/vela/stand_1.8", "config/ultrahand/overlays.ini", "config/ultrahand/wallpaper.ini",
            "config/vela/einstellungen.ini", *(f"config/ultrahand/sounds/{sound}.wav" for sound in klaenge.LOUDNESS)}
# Genau diese Pakete zeigt Ultrahand, in dieser Reihenfolge.
PACKAGES = ("Vela-Downloader", "RebootNX", "HOC Toolkit", "Cool Curves", "Alchemist")
LOOK = ("theme.ini", "home.bmp", "home.anim", "background.bmp", "font20.bin", "font30.bin", "fontmono.bin")
HINT = ("**Zum Installieren `Vela.zip` laden.** `Vela-Update.zip` musst du nie selbst herunterladen, "
        "die holt sich der Vela-Downloader auf der Konsole.\n\n")
# Was Stock auf der Karte hat, wo Vela etwas Eigenes mitbringt, siehe update/quelle/modus.c.
STOCK = "config/vela/stock/"
STOCK_MENU = """[config]
autoboot=0
autoboot_list=0
bootwait=3
noticker=0
backlight=100
autohosoff=1
autonogc=1
updater2p=1
bootprotect=0

[CFW-EmuMMC]
pkg3=atmosphere/package3
emummcforce=1
cal0blank=1

[OFW]
payload=bootloader/payloads/OFW.bin
"""
STOCK_MORE = """[CFW-EmuMMC (OC)]
pkg3=atmosphere/package3
kip1=atmosphere/kips/hoc.kip
secmon=atmosphere/exosphere.bin
emummcforce=1
cal0blank=1
"""
STOCK_NYX = """[config]
themebg=2d2d2d
themecolor=167
entries5col=0
timeoffset=0
timedst=1
homescreen=0
verification=1
umsemmcrw=0
jcdisable=0
jcforceright=0
bpmpclock=0
"""
ZIP_TIME = (2020, 1, 1, 0, 0, 0)


class BuildError(Exception):
    pass


def fetch(url, api=False):
    headers = {"User-Agent": "cfw-pack-builder"}
    host = urllib.parse.urlparse(url).hostname
    token = os.environ.get("GITHUB_TOKEN")
    if api and token and host == "api.github.com":
        headers["Authorization"] = f"Bearer {token}"
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=120) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            if error.code < 500 and error.code != 429 or attempt == 3:
                raise BuildError(f"HTTP {error.code}: {url}") from error
        except OSError as error:
            if attempt == 3:
                raise BuildError(f"{error}: {url}") from error
        time.sleep(3 * (attempt + 1))


def api(host, path):
    base = "https://api.github.com" if host == "github.com" else f"https://{host}/api/v1"
    return json.loads(fetch(f"{base}/repos/{path}", api=True))


def latest_release(source):
    host, repo = source.get("host", "github.com"), source["repo"]
    if not source.get("newest"):
        try:
            return api(host, f"{repo}/releases/latest")
        except BuildError as error:
            if "HTTP 404" not in str(error):
                raise
    # Projekte, die nur Vorabversionen veröffentlichen.
    releases = [r for r in api(host, f"{repo}/releases") if not r.get("draft")]
    if not releases:
        raise BuildError(f"{repo}: kein Release vorhanden")
    return releases[0]


def resolve(source):
    """Ermittelt Version und Download-Adresse einer Quelle."""
    host, repo = source.get("host", "github.com"), source["repo"]
    if "repo_dir" in source:
        branch = api(host, repo)["default_branch"]
        commit = api(host, f"{repo}/commits/{branch}")["sha"]
        return {"version": commit[:7], "url": f"https://codeload.github.com/{repo}/zip/{commit}", "sha256": None}
    release = latest_release(source)
    names = [a["name"] for a in release["assets"]]
    hits = [a for a in release["assets"] if re.search(source["asset"], a["name"])]
    if len(hits) != 1:
        raise BuildError(f"{len(hits)} Treffer für {source['asset']} in {repo} {release['tag_name']}: {names}")
    digest = hits[0].get("digest") or ""
    return {
        "version": release["tag_name"],
        "url": hits[0]["browser_download_url"],
        "sha256": digest.removeprefix("sha256:") or None,
    }


def target(relative):
    path = PurePosixPath(relative)
    if path.is_absolute() or ".." in path.parts or "\\" in relative or ":" in relative:
        raise BuildError(f"Unzulässiger Pfad im Archiv: {relative}")
    return SD / path


def put(relative, data):
    path = target(relative)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def unpack(data, base, exclude=(), prefix=""):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for info in archive.infolist():
            name = info.filename.removeprefix("./")
            if info.is_dir() or not name.startswith(prefix) or "__MACOSX" in name or name.endswith(".DS_Store"):
                continue
            name = name[len(prefix):]
            if any(re.search(pattern, name) for pattern in exclude):
                continue
            put(f"{base}/{name}" if base else name, archive.read(info))


def pick(data, pattern):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        names = [i.filename for i in archive.infolist() if not i.is_dir()]
        hits = [n for n in names if re.search(pattern, n.rsplit("/", 1)[-1])]
        if len(hits) != 1:
            raise BuildError(f"{len(hits)} Treffer für {pattern} im Archiv: {names[:30]}")
        return archive.read(hits[0])


def install(source, found):
    data = fetch(found["url"])
    if found["sha256"] and hashlib.sha256(data).hexdigest() != found["sha256"]:
        raise BuildError("Prüfsumme stimmt nicht mit dem Release überein")
    if "repo_dir" in source:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            top = archive.namelist()[0].split("/")[0]
        unpack(data, source["copy"], prefix=f"{top}/{source['repo_dir']}/")
        required = source.get("expect", [source["copy"]])
    elif "unzip" in source:
        unpack(data, source["unzip"], source.get("exclude", ()))
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for path in source.get("stock", ()):
                put(STOCK + path, archive.read(path))
        required = source.get("expect", [])
    else:
        if "pick" in source and found["url"].endswith(".zip"):
            data = pick(data, source["pick"])
        put(source["copy"], data)
        required = [source["copy"]]
    missing = [path for path in required if not (SD / path).exists()]
    if missing:
        names = zipfile.ZipFile(io.BytesIO(data)).namelist()[:25] if zipfile.is_zipfile(io.BytesIO(data)) else []
        raise BuildError(f"Nach dem Entpacken fehlt: {missing}, Archiv: {names}")


def romfs_file(nro, name):
    """Liest eine Datei aus dem RomFS, das an eine NRO angehängt ist."""
    size = struct.unpack_from("<I", nro, 0x18)[0]
    if nro[0x10:0x14] != b"NRO0" or nro[size:size + 4] != b"ASET":
        raise BuildError("NRO ohne angehängte Daten")
    base = size + struct.unpack_from("<Q", nro, size + 0x28)[0]
    table, length, data = struct.unpack_from("<QQQ", nro, base + 0x38)
    position = 0
    while position < length:
        entry = base + table + position
        offset, count = struct.unpack_from("<QQ", nro, entry + 8)
        chars = struct.unpack_from("<I", nro, entry + 28)[0]
        if nro[entry + 32:entry + 32 + chars] == name.encode():
            start = base + data + offset
            return nro[start:start + count]
        position += 32 + (chars + 3 & ~3)
    raise BuildError(f"{name} fehlt in der NRO")


def replace_romfs_file(nro, name, content):
    """Tauscht eine Datei im RomFS einer NRO aus. Der neue Inhalt kommt ans Ende, wo das RomFS aufhört."""
    romfs_file(nro, name)
    size = struct.unpack_from("<I", nro, 0x18)[0]
    begin, length = struct.unpack_from("<QQ", nro, size + 0x28)
    base = size + begin
    if base + length != len(nro):
        raise BuildError("Das RomFS steht nicht am Ende der NRO")
    table, _, data = struct.unpack_from("<QQQ", nro, base + 0x38)
    entry = nro.index(struct.pack("<I", len(name)) + name.encode(), base + table) - 28
    out = bytearray(nro) + bytes(-(length - data) % 16)
    struct.pack_into("<QQ", out, entry + 8, len(out) - base - data, len(content))
    out += content
    struct.pack_into("<Q", out, size + 0x30, len(out) - base)
    if romfs_file(out, name) != content:
        raise BuildError(f"{name} ließ sich nicht in die NRO schreiben")
    return bytes(out)


def ultrahand_settings():
    """Ultrahand ab Werk: deutsch, Theme von Vela, die eigenen Pakete vorn."""
    put("config/ultrahand/config.ini", b"[ultrahand]\ndefault_lang=de\ncurrent_theme=vela\ncurrent_wallpaper=vela.uaw\n"
        b"page_swap=true\nhide_hidden=true\ntouch_haptics=false\nbutton_haptics=false\nhaptic_feedback=false\n")
    put("config/ultrahand/wallpaper.ini", b"[wallpaper]\nanimated=/config/ultrahand/wallpapers/vela.uaw\n")
    order = "\n".join(f"[{folder}]\npriority={place}\nmain=true\n" for place, folder in enumerate(PACKAGES, 1))
    put("config/ultrahand/packages.ini", order.encode())
    put("config/vela/stand_1.2.1", b"")
    put("config/vela/stand_1.3", b"")
    put("config/vela/stand_1.4", b"")
    put("config/vela/stand_1.8", b"")
    put("config/ultrahand/overlays.ini", b"[Vela-Cheats.ovl]\npriority=1\n")
    put("config/vela/einstellungen.ini", b"[vela]\nautoboot=0\nautoboot_list=0\nusb30=u8!0x0\ncheats=u8!0x0\ntheme=vela\nhekate=komplett\n")


def pack_theme(item):
    theme, files = item
    with zipfile.ZipFile(DIST / f"Theme-{theme}.zip", "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path, data in sorted(files.items()):
            info = zipfile.ZipInfo(path, ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data)


def built(name, required=True):
    """Liest ein selbst gebautes Programm aus dist/. In der Action darf nur ein optionales fehlen."""
    path = DIST / name
    if path.exists():
        return path.read_bytes()
    if required and os.environ.get("GITHUB_ACTIONS"):
        raise BuildError(f"dist/{name} fehlt")
    print(f"  Hinweis: dist/{name} fehlt, das Pack enthält das Original.")
    return None


ULTRAHAND_OWN = ("config.ini", "theme.ini", "wallpaper.ini", "wallpaper.rgba", "packages.ini", "overlays.ini")
SOUNDS = [f"config/ultrahand/sounds/{sound}.wav" for sound in klaenge.LOUDNESS]
UNCHANGED = ("atmosphere/package3", "switch/.overlays/ovlmenu.ovl", "switch/.packages/package.ini",
             "config/ultrahand/lang/de.json", "config/ultrahand/lang/en.json", *SOUNDS)


def keep_unchanged():
    """Hebt für Stock auf, was finish() gleich durch die Fassung von Vela ersetzt."""
    for path in UNCHANGED:
        if (SD / path).is_file():
            put(STOCK + path, (SD / path).read_bytes())


def stock_files():
    """Schreibt die Vorgaben von Stock und die Liste für den Installer.

    Aus der Liste darf nie eine Zeile verschwinden: Auf Karten, die auf Stock stehen, käme die Datei von Vela
    sonst nicht mehr zurück. hekate_ipl.ini steht am Ende, von dort geht es nach einem Stromausfall weiter."""
    for path, text in {
        "bootloader/nyx.ini": STOCK_NYX,
        "config/ultrahand/config.ini": "[ultrahand]\ndefault_lang=de\n",
        "config/vela/einstellungen.ini": f"[vela]\nautoboot=0\nautoboot_list=0\ntheme={themen.ORIGINAL}\nhekate=komplett\n",
        # Wie in Atmosphères Vorlage, nur bleibt die Seriennummer im emuMMC ausgeblendet.
        "exosphere.ini": "[exosphere]\ndebugmode=1\ndebugmode_user=0\ndisable_user_exception_handlers=0\nenable_user_pmu_access=0\n"
                         "enable_mem_mode=0\nblank_prodinfo_sysmmc=0\nblank_prodinfo_emummc=1\nallow_writing_to_cal_sysmmc=0\n"
                         "log_port=0\nlog_baud_rate=115200\nlog_inverted=0\n",
    }.items():
        put(STOCK + path, text.encode())
    # Werkzeuge ohne Symbole und Namen von Vela. Auch "Restore Originals" in hekate holt in Stock diese Einträge.
    tools = (SD / "bootloader/ini/werkzeuge.ini").read_text(encoding="utf-8").replace("Vela Repair", "Repair").replace("Vela-Repair", "Repair")
    entries = {"hekate_ipl.ini": STOCK_MENU, "ini/00_emummc.ini": STOCK_MORE, "ini/werkzeuge.ini": re.sub(r"^(icon=.*|#.*)\n", "", tools, flags=re.M)}
    for path, text in entries.items():
        put(f"{STOCK}bootloader/{path}", text.encode())
        put(f"{STOCK}config/vela/boot_defaults/{path}", text.encode())
    # Dieselben Programme ohne den Namen. Gleich lang, damit im Programm nichts verrutscht.
    for before, after, word in (("bootloader/payloads/Vela-Repair.bin", "bootloader/payloads/Repair.bin", b"Vela Repair"),
                                ("switch/.overlays/Vela-Cheats.ovl", "switch/.overlays/Cheats.ovl", b"Vela Cheats")):
        if (SD / before).exists():
            put(STOCK + after, (SD / before).read_bytes().replace(word, word[5:].ljust(len(word))))
    put(STOCK + "atmosphere/hosts/emummc.txt", (SD / "atmosphere/hosts/emummc.txt").read_bytes())

    own = ["bootloader/nyx.ini", "bootloader/ini/00_emummc.ini", "bootloader/ini/werkzeuge.ini", "config/vela/eigene_eintraege", "atmosphere/config/system_settings.ini",
           "atmosphere/config/override_config.ini", "config/vela/einstellungen.ini", "config/sphaira/config.ini", "switch/.packages/package.ini",
           *(f"config/ultrahand/{name}" for name in ULTRAHAND_OWN), *SOUNDS,
           # HOME-Menü, Controller, Benutzerseite, Spielerauswahl, Schrift. Alle Titel aus themenapp müssen hier stehen.
           *(f"atmosphere/contents/{title}" for title in ("0100000000001000", "0100000000001003", "0100000000001007", "0100000000001013", "0100000000000811", "0100000000000039"))]
    names = [t.name for t in themen.KOMPLETT] + [themen.ORIGINAL]
    package = [*(path for path in UNCHANGED if path not in own), "hbmenu.nro", "switch/reboot_to_payload.nro",
               # Der Schutz vor Nintendo gilt auch in Stock, jedes Update stellt ihn wieder her.
               "exosphere.ini", "atmosphere/hosts/emummc.txt",
               "atmosphere/contents/4200000056454C41",
               *sorted(p.relative_to(SD).as_posix() for p in (SD / "atmosphere/exefs_patches/bootlogo").iterdir()),
               "bootloader/bootlogo.bmp", *(f"bootloader/res/{file}" for file in LOOK), *(f"bootloader/res/{icon}.bmp" for icon, _ in design.icons()),
               *(f"config/vela/boot_defaults/{path}" for path in entries),
               "bootloader/payloads/Vela-Repair.bin", "bootloader/payloads/Repair.bin", "bootloader/payloads/Vela-Installer.bin",
               "switch/.overlays/Vela-Cheats.ovl", "switch/.overlays/Cheats.ovl",
               *(f"config/ultrahand/themes/{name}.ini" for name in names), *(f"config/ultrahand/wallpapers/{name}.uaw" for name in names),
               *(f"config/sphaira/themes/{name}.ini" for name in names),
               "config/aio-switch-updater/custom_packs.json", "switch/Vela-Themes"]
    lines = [f"e {path}" for path in own] + [f"d {path}" for path in package] + ["e bootloader/hekate_ipl.ini"]
    put("config/vela/stock.txt", ("\n".join(lines) + "\n").encode())


def verify_stock():
    """In Stock darf außer dem Vela-Downloader nichts von Vela zu sehen sein."""
    lines = (SD / "config/vela/stock.txt").read_text().splitlines()
    paths = [line[2:] for line in lines]
    if len(set(paths)) != len(paths) or any(a != b and a.startswith(b + "/") for a in paths for b in paths):
        raise BuildError("stock.txt nennt etwas doppelt")
    shipped = {p.relative_to(SD / STOCK).as_posix() for p in (SD / STOCK).rglob("*") if p.is_file()}
    if shipped - set(paths):
        raise BuildError(f"Stock hat Dateien, die nicht in der Liste stehen: {sorted(shipped - set(paths))}")
    needed = {"atmosphere/package3", "switch/.overlays/ovlmenu.ovl", "hbmenu.nro", "bootloader/hekate_ipl.ini"}
    if needed - shipped:
        raise BuildError(f"Für Stock fehlt: {sorted(needed - shipped)}")
    for path in shipped & {"switch/.overlays/Cheats.ovl", "bootloader/payloads/Repair.bin"}:
        if re.search(rb"Vela (Cheats|Repair)", (SD / STOCK / path).read_bytes()):
            raise BuildError(f"{path} nennt in Stock noch Vela")
    if "blank_prodinfo_emummc=1" not in (SD / STOCK / "exosphere.ini").read_text() or not {"d exosphere.ini", "d atmosphere/hosts/emummc.txt"} <= set(lines) \
            or (SD / STOCK / "atmosphere/hosts/emummc.txt").read_bytes() != (SD / "atmosphere/hosts/emummc.txt").read_bytes():
        raise BuildError("Der Schutz vor Nintendo fehlt in Stock")
    hidden = tuple(path + "/" for path in paths)
    allowed = ("config/vela/", "switch/.packages/Vela-Downloader/")
    seen = [p for p in (f.relative_to(SD).as_posix() for f in SD.rglob("*") if f.is_file())
            if "vela" in p.lower() and p not in paths and not p.startswith(hidden + allowed)]
    if seen:
        raise BuildError(f"In Stock noch zu sehen: {seen}")


def finish(name, version, repo):
    keep_unchanged()
    shutil.copytree(ROOT / "sd", SD, dirs_exist_ok=True)

    # hekate liegt dreifach: Einstieg, eigener Update-Mechanismus, Neustart aus dem System.
    loaders = sorted(SD.glob("hekate_ctcaer_*.bin"))
    if len(loaders) != 1:
        raise BuildError(f"hekate-Payload nicht eindeutig: {[p.name for p in loaders]}")
    payload = loaders[0].read_bytes()
    loaders[0].unlink()
    for path in ("payload.bin", "bootloader/update.bin", "atmosphere/reboot_payload.bin"):
        put(path, payload)

    # Vorlage für "Restore Originals" in hekate, falls jemand die Einträge von Vela löscht.
    originals = SD / "config/vela/boot_defaults"
    shutil.copytree(SD / "bootloader/ini", originals / "ini")
    shutil.copyfile(SD / "bootloader/hekate_ipl.ini", originals / "hekate_ipl.ini")

    # Nyx mit dem Knopf Tools und der Verwaltung der Boot-Einträge, gebaut von nyx/bauen.sh aus derselben hekate-Version.
    nyx = DIST / "nyx.bin"
    if nyx.exists():
        data = nyx.read_bytes()
        if data[0x98:0x9C] != b"GCTC" or len(data) < 0x40000 or b" Tools\0" not in data or b"To More Configs\0" not in data:
            raise BuildError("dist/nyx.bin ist unvollständig")
        put("bootloader/sys/nyx.bin", data)
    elif os.environ.get("GITHUB_ACTIONS"):
        raise BuildError("dist/nyx.bin fehlt")
    else:
        print("  Hinweis: dist/nyx.bin fehlt, das Pack enthält das unveränderte Menü von hekate.")

    # Der Eintrag OFW startet nur dieses kleine Programm, gebaut von nyx/bauen.sh.
    ofw = DIST / "OFW.bin"
    if ofw.exists():
        if not 32 <= ofw.stat().st_size <= 256:
            raise BuildError("dist/OFW.bin hat eine unerwartete Größe")
        put("bootloader/payloads/OFW.bin", ofw.read_bytes())
    else:
        raise BuildError("dist/OFW.bin fehlt, zuerst nyx/bauen.sh ausführen")

    # Vela Repair repariert die Karte ohne PC, gebaut von repair/bauen.sh.
    repair = built("Vela-Repair.bin")
    if repair:
        if not 0x8000 < len(repair) <= 126296 or b"Vela Repair" not in repair or b"OmniNX" in repair:
            raise BuildError("dist/Vela-Repair.bin ist unvollständig")
        put("bootloader/payloads/Vela-Repair.bin", repair)

    # Der Installer spielt ein geladenes Update ein und startet hekate. Ultrahand und der
    # AIO-Switch-Updater bringen je ein eigenes Programm mit, das hier ersetzt wird.
    updater = built("update.bin")
    if updater:
        if not 0x8000 < len(updater) <= 126296:
            raise BuildError("dist/update.bin hat eine unerwartete Größe")
        put("config/ultrahand/payloads/ultrahand_updater.bin", updater)
        put("bootloader/payloads/Vela-Installer.bin", updater)
        shutil.copyfile(DIST / "update.bin", DIST / "Vela-Installer.bin")
        aio = SD / "switch/aio-switch-updater/aio-switch-updater.nro"
        aio.write_bytes(replace_romfs_file(aio.read_bytes(), "aio_rcm.bin", updater))
    put("config/vela/update.bmp", design.update_screen("Update wird abgeschlossen", "Bitte nicht ausschalten"))
    put("config/vela/update_fehler.bmp", design.update_screen("Update nicht komplett", "Bitte noch einmal starten"))

    # Ultrahand mit der Seite "Weitere Pakete", gebaut von ultrahand/bauen.sh.
    overlay = built("ovlmenu.ovl", required=False)
    if overlay:
        if overlay[0x10:0x14] != b"NRO0" or b"ovlmenu" not in overlay and len(overlay) < 0x100000:
            raise BuildError("dist/ovlmenu.ovl ist unvollständig")
        put("switch/.overlays/ovlmenu.ovl", overlay)

    # Das Cheat-Menü mit seiner Datenbank, gebaut von cheatmenu/bauen.sh und cheats.py.
    menu, cheats = built("Vela-Cheats.ovl"), built("cheats.vdb")
    if menu:
        if menu[0x10:0x14] != b"NRO0" or not menu.endswith(b"ULTR"):
            raise BuildError("dist/Vela-Cheats.ovl ist unvollständig")
        put("switch/.overlays/Vela-Cheats.ovl", menu)
    if cheats:
        magic, form, titles, builds, *_, total = struct.unpack_from("<4sIIIIIII", cheats)
        if magic != b"VCDB" or form != 1 or total < 100_000:
            raise BuildError("dist/cheats.vdb ist unvollständig")
        put("config/vela/cheats.vdb", cheats)
        print(f"  {'Cheats':<22} {total} in {titles} Spielen, {builds} Spielversionen")
    for language, label in (("de", "Weitere Pakete"), ("en", "More Packages")):
        path = SD / f"config/ultrahand/lang/{language}.json"
        texts = json.loads(path.read_text(encoding="utf-8"))
        if "HIDDEN_PACKAGES" not in texts:
            raise BuildError(f"{path.name}: HIDDEN_PACKAGES fehlt")
        texts["HIDDEN_PACKAGES"] = label
        path.write_text(json.dumps(texts, indent=4, ensure_ascii=False) + "\n", encoding="utf-8")

    # Atmosphères Lader öffnet /hbmenu.nro. Dort liegt Sphaira.
    put("hbmenu.nro", (SD / "switch/sphaira/sphaira.nro").read_bytes())

    package3 = SD / "atmosphere/package3"
    package3.write_bytes(design.splash(package3.read_bytes()))

    offsets = {m[1]: int(m[2]) for m in re.finditer(r'"([0-9A-F]{40})":\s*(\d+)', fetch(LOGO_OFFSETS).decode())}
    if not offsets:
        raise BuildError("Keine Adressen für das System-Logo gefunden")
    ultrahand = fetch("https://raw.githubusercontent.com/ppkantorski/Ultrahand-Overlay/main/themes/classic.ini").decode()
    looks, single = themen.pack_files(version, offsets, ultrahand)
    for path, data in looks.items():
        put(path, data)
    # Die App lädt jedes Theme für sich, sobald man es einschaltet.
    with ThreadPoolExecutor() as workers:
        list(workers.map(pack_theme, single.items()))
    put("config/ultrahand/theme.ini", looks["config/ultrahand/themes/vela.ini"])

    # Die App stellt die Dateien für das HOME-Menü auf der Konsole her, gebaut von themenapp/bauen.sh.
    # Sie liegt einzeln im Release, der Vela-Downloader installiert sie.
    app = built("Vela-Themes.nro")
    if app and (app[0x10:0x14] != b"NRO0" or b"Vela Themes" not in app):
        raise BuildError("dist/Vela-Themes.nro ist unvollständig")

    # Dieser Dienst wendet das gewählte Theme von allein auf das HOME-Menü an, solange dort noch keines liegt.
    service = built("vela-home.nsp")
    if service:
        if service[:4] != b"PFS0" or b"main.npdm" not in service:
            raise BuildError("dist/vela-home.nsp ist unvollständig")
        put("atmosphere/contents/4200000056454C41/exefs.nsp", service)
        put("atmosphere/contents/4200000056454C41/flags/boot2.flag", b"")
        put("atmosphere/contents/4200000056454C41/toolbox.json",
            json.dumps({"name": "Vela Theme im HOME-Menü", "tid": "4200000056454C41", "requires_reboot": True}, ensure_ascii=False).encode())
        for path, data in themen.home_source("vela").items():
            put(f"config/vela/home/quelle/vela/{path}", data)

    # Schaltet ein Theme beim Start ab, das nicht mehr zur Firmware passt.
    installer = (SD / "switch/NXThemesInstaller/NXThemesInstaller.nro").read_bytes()
    module = romfs_file(installer, "ThemeSysmodule.nsp")
    if module[:4] != b"PFS0":
        raise BuildError("Firmware-Prüfung für Themes hat ein unbekanntes Format")
    put("atmosphere/contents/00FF007468656D65/exefs.nsp", module)

    lists = SD / "switch/.packages/Vela-Downloader/listen"
    shutil.copytree(ROOT / "downloader", lists, ignore=shutil.ignore_patterns("*.json", "*.bmp"))
    (lists / "stand.ini").write_text(f"[vela]\nversion={version}\n")
    put("config/vela/version.ini", f"[vela]\nversion={version}\n".encode())

    ultrahand_settings()
    for title in klaenge.PACKS:
        put(f"config/ultrahand/.sounds/{title}.zip", klaenge.pack(title))
    # Die Lizenz der Tastaturaufnahmen muss mit dabei sein. Ultrahand zeigt dort nur ZIP-Dateien an.
    put("config/ultrahand/.sounds/Taster.txt", (klaenge.RECORDINGS / "Taster.txt").read_bytes())
    link = f"https://github.com/{repo}/releases/latest/download/{name}.zip"
    packs = {"ams": {f"[PACK] {name}": link}, "misc": {}}
    put("config/aio-switch-updater/custom_packs.json", json.dumps(packs, indent=4).encode())
    stock_files()


def verify_downloader():
    folder = SD / "switch/.packages/Vela-Downloader"
    lists = re.findall(r"^package_source \./(.+)$", (folder / "package.ini").read_text(encoding="utf-8"), re.M)
    for path in ("package.ini", "boot_package.ini", *lists):
        if not (folder / path).is_file():
            raise BuildError(f"Vela-Downloader: {path} fehlt")
    sections = set(re.findall(r"^\[(.+)\]$", (folder / "boot_package.ini").read_text(), re.M))
    scripts = (folder / "package.ini").read_text() + (folder / "boot_package.ini").read_text()
    scripts += "\n".join((folder / path).read_text(encoding="utf-8") for path in lists)
    called = set(re.findall(r"^exec (\S+)(?: /switch/\.packages/Vela-Downloader/boot_package\.ini| /config/vela/schritte\.ini)?$", scripts, re.M))
    if called - sections:
        raise BuildError(f"Vela-Downloader ruft unbekannte Abschnitte auf: {called - sections}")
    boot = (folder / "boot_package.ini").read_text(encoding="utf-8")
    nested = {name for name, body in re.findall(r"^\[(\S+)\]\n(.*?)(?=^\[|\Z)", boot, re.S | re.M) if re.search(r"^exec ", body, re.M)}
    if called & nested:
        raise BuildError(f"Vela-Downloader: exec ruft Abschnitte auf, die selbst exec enthalten: {called & nested}")
    icon = ROOT / "downloader/installer.bmp"
    if icon.read_bytes() != (SD / "bootloader/res/update_nobox.bmp").read_bytes():
        raise BuildError("downloader/installer.bmp passt nicht zum Symbol aus design.py")


def verify_themes():
    """Im Pack liegen genau Vela und Original, alle anderen Themes als vollständige ZIP-Dateien daneben."""
    whole, single = [t.name for t in themen.KOMPLETT], [t.name for t in themen.HEKATE]
    look = {"bootlogo.bmp", *(f"res/{file}" for file in LOOK)}
    look |= {f"res/{icon}.bmp" for icon, _ in design.icons()}
    for name in whole + single:
        folder = f"config/vela/{'themes' if name in whole else 'hekate'}/{name}/"
        with zipfile.ZipFile(DIST / f"Theme-{name}.zip") as archive:
            found = set(archive.namelist())
            if archive.testzip() or archive.read(folder + themen.STAND_FILE) != str(themen.STAND).encode():
                raise BuildError(f"Theme-{name}.zip ist beschädigt")
        boot = {path.removeprefix(folder + "bootloader/") for path in found if path.startswith(folder + "bootloader/")}
        if boot != look:
            raise BuildError(f"Theme {name}: {sorted(boot ^ look)}")
        extra = {f"config/ultrahand/themes/{name}.ini", f"config/ultrahand/wallpapers/{name}.uaw", f"config/sphaira/themes/{name}.ini"}
        if {path for path in found if not path.startswith(folder)} != (extra if name in whole else set()):
            raise BuildError(f"Theme-{name}.zip enthält etwas Falsches")
        if any(path.endswith("package3") for path in found):
            raise BuildError("package3 darf nicht in einem Theme liegen")
        if name == "vela" and any(not (SD / path).is_file() for path in found):
            raise BuildError("Das Theme Vela fehlt im Pack")
    for path in sorted(look):
        if (SD / "bootloader" / path).read_bytes() != (SD / "config/vela/themes/vela/bootloader" / path).read_bytes():
            raise BuildError(f"bootloader/{path} gehört nicht zum Theme Vela")
    if {path.name for path in (SD / "config/vela/themes").iterdir()} != {"vela", themen.ORIGINAL} or (SD / "config/vela/hekate").exists():
        raise BuildError("Im Pack dürfen nur die Themes Vela und Original liegen")


def verify_sounds():
    """Ultrahand zeigt ein Soundpack auch dann an, wenn Töne darin fehlen."""
    folder = SD / "config/ultrahand/.sounds"
    found = {path.stem for path in folder.glob("*.zip")}
    if not found >= {"default", *klaenge.PACKS}:
        raise BuildError(f"Soundpacks für Ultrahand unvollständig: {sorted(found)}")
    for path in folder.glob("*.zip"):
        with zipfile.ZipFile(path) as archive:
            missing = {f"{sound}.wav" for sound in klaenge.LOUDNESS} - set(archive.namelist())
        if missing:
            raise BuildError(f"Soundpack {path.stem}: {sorted(missing)} fehlt")


def verify():
    """Bricht den Build ab, wenn eine Sicherheitsvorgabe verletzt ist."""
    main = SD / "bootloader/hekate_ipl.ini"
    if re.findall(r"^\[(.+)\]$", main.read_text(), re.M) != ["config", "CFW-EmuMMC", "OFW"]:
        raise BuildError("Launch soll genau CFW-EmuMMC und OFW enthalten")
    ofw = re.findall(r"^(\w+)=", main.read_text().split("[OFW]\n")[1], re.M)
    if ofw != ["payload", "icon"]:
        raise BuildError("OFW darf nichts außer seinem Startprogramm laden")
    ini = "\n".join(path.read_text() for path in (main, *sorted((SD / "bootloader/ini").glob("*.ini"))))
    for section in re.split(r"^(?=\[)", ini, flags=re.M)[1:]:
        title = section.split("]")[0][1:]
        if "pkg3=" in section and "emummcforce=1" not in section:
            raise BuildError(f"Boot-Eintrag {title} erzwingt keine emuMMC")
        for path in re.findall(r"^(?:payload|icon|logopath|pkg3|kip1|secmon)=(.+)$", section, re.M):
            if not (SD / path).is_file():
                raise BuildError(f"Boot-Eintrag {title} verweist auf fehlende Datei {path}")
    if not re.search(r"^autoboot=0$", main.read_text(), re.M):
        raise BuildError("Autoboot soll ab Werk aus sein")
    exosphere = (SD / "exosphere.ini").read_text()
    for line in ("blank_prodinfo_emummc=1", "blank_prodinfo_sysmmc=0", "allow_writing_to_cal_sysmmc=0"):
        if not re.search(f"^{line}$", exosphere, re.M):
            raise BuildError(f"exosphere.ini: {line} fehlt")
    if "enable_dns_mitm = u8!0x1" not in (SD / "atmosphere/config/system_settings.ini").read_text():
        raise BuildError("DNS-Umleitung ist nicht aktiv")
    hosts = (SD / "atmosphere/hosts/emummc.txt").read_text()
    for domain in ("*nintendo.com", "*nintendo.net"):
        if f"127.0.0.1 {domain}\n" not in hosts:
            raise BuildError(f"emummc.txt sperrt {domain} nicht")
    found = {path.parent.name for path in (SD / "switch/.packages").glob("*/package.ini")}
    if found != set(PACKAGES):
        raise BuildError(f"Falsche Ultrahand-Pakete: {sorted(found)}")
    if list((SD / "switch/.overlays").glob("*[mM][iI][tT][mM]*")):
        raise BuildError("Der Schutz vor Nintendo darf sich nicht ausschalten lassen")
    foreign = [p.relative_to(SD).as_posix() for p in SD.rglob("*") if re.search(r"omninx|niklas", p.name, re.I)]
    if foreign:
        raise BuildError(f"Fremdes Branding im Pack: {foreign}")


def seal(data):
    """Schreibt die Prüfsumme des Archivs in seinen Kommentar. Der Installer in update/ liest sie vor dem Kopieren."""
    end = data.rindex(b"PK\5\6")
    if len(data) - end != 22:
        raise BuildError("ZIP hat schon einen Kommentar")
    note = f"vela:{zlib.crc32(data[:end]):08x}".encode()
    return data[:-2] + len(note).to_bytes(2, "little") + note


def pack(path, skip=(), extra=()):
    path.unlink(missing_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for file in sorted(SD.rglob("*")):
            # Der AIO-Switch-Updater legt Ordner nur an, wenn sie als eigener Eintrag im Archiv stehen,
            # und stürzt sonst bei der ersten Datei eines neuen Ordners ab.
            if file.is_dir():
                info = zipfile.ZipInfo(file.relative_to(SD).as_posix() + "/", ZIP_TIME)
                info.external_attr = 0o40755 << 16 | 0x10
                archive.writestr(info, b"")
                continue
            if file.relative_to(SD).as_posix() in skip:
                continue
            info = zipfile.ZipInfo(file.relative_to(SD).as_posix(), ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, file.read_bytes())
        for name in extra:
            archive.writestr(zipfile.ZipInfo(name, ZIP_TIME), b"")
    path.write_bytes(seal(path.read_bytes()))
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    path.with_suffix(".zip.sha256").write_text(f"{digest}  {path.name}\n")


def main():
    parser = argparse.ArgumentParser(description="Baut das CFW-Pack.")
    parser.add_argument("--version", help="ohne Angabe: Reihe aus pack.toml mit .0")
    parser.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", "Labtoso/Vela"))
    parser.add_argument("--check", action="store_true", help="nur Versionen ermitteln, nichts bauen")
    args = parser.parse_args()

    config = tomllib.loads((ROOT / "pack.toml").read_text(encoding="utf-8"))
    name = config["pack"]["name"]
    version = args.version or f"{config['pack']['version']}.0"
    shutil.rmtree(SD, ignore_errors=True)
    DIST.mkdir(exist_ok=True)

    versions, errors = {}, []
    for source in config["source"]:
        try:
            found = resolve(source)
            if not args.check:
                install(source, found)
            versions[source["name"]] = found["version"]
            print(f"  {source['name']:<22} {found['version']}", flush=True)
        except (BuildError, zipfile.BadZipFile) as error:
            errors.append(f"{source['name']}: {error}")
            print(f"! {errors[-1]}", flush=True)
    if errors:
        sys.exit(f"\n{len(errors)} Quellen fehlgeschlagen, es wurde kein Pack gebaut.")
    (DIST / "versions.json").write_text(json.dumps(versions, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if args.check:
        return

    try:
        finish(name, version, args.repo)
        verify()
        verify_downloader()
        verify_themes()
        verify_sounds()
        verify_stock()
    except (BuildError, ValueError) as error:
        sys.exit(f"Fehler: {error}")
    archive = DIST / f"{name}.zip"
    # An der letzten Datei erkennt der Dienst vela-home, dass es keine erste Installation ist.
    with ThreadPoolExecutor() as workers:
        list(workers.map(pack, (archive, DIST / f"{name}-Update.zip"), ((), PERSONAL), ((), ("config/vela/home/update",))))
    hint = HINT
    needed = fetch(HOC_VERSION.format(versions["Horizon OC"])).decode().strip()
    if needed != versions["Atmosphère"]:
        hint += (f"**Übertaktung:** Horizon OC {versions['Horizon OC']} ist für Atmosphère {needed} gebaut, im Pack ist "
                 f"{versions['Atmosphère']}. Bleibt der Start mit *CFW-EmuMMC* hängen, in hekate *More Configs → "
                 "CFW-EmuMMC (Kein OC)* benutzen.\n\n")
    rows = "\n".join(f"| {key} | {value} |" for key, value in versions.items())
    (DIST / "notes.md").write_text(hint + f"| Bestandteil | Version |\n| --- | --- |\n{rows}\n", encoding="utf-8")
    print(f"\n{archive.relative_to(ROOT)}  {archive.stat().st_size / 2**20:.1f} MiB  Version {version}")


if __name__ == "__main__":
    main()
