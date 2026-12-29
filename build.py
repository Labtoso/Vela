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
import sys
import time
import tomllib
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

import design

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
SD = DIST / "sd"
LOGO_OFFSETS = "https://raw.githubusercontent.com/friedkeenan/switch-logo-patcher/master/gen_patches.py"
CHEATS_REPO = "HamletDuFromage/switch-cheats-db"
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


def install_cheats(wanted):
    found = resolve({"repo": CHEATS_REPO, "asset": r"^contents\.zip$"})
    wanted = wanted if wanted == "all" else {title.upper() for title in wanted}
    titles = set()
    with zipfile.ZipFile(io.BytesIO(fetch(found["url"]))) as archive:
        for info in archive.infolist():
            match = re.search(r"([0-9A-Fa-f]{16})/cheats/([0-9A-Fa-f]{16}\.txt)$", info.filename)
            if match and (wanted == "all" or match[1].upper() in wanted):
                put(f"atmosphere/contents/{match[1].upper()}/cheats/{match[2]}", archive.read(info))
                titles.add(match[1].upper())
    if not titles:
        raise BuildError("Keine Cheats in der Datenbank gefunden")
    return found["version"], len(titles)


def ultrahand_theme():
    """Leitet das Ultrahand-Theme aus dem mitgelieferten ab, damit neue Schlüssel nie fehlen."""
    base = fetch("https://raw.githubusercontent.com/ppkantorski/Ultrahand-Overlay/main/themes/classic.ini").decode()
    ember, text, muted, line, night = "F27A1A", "F2EDE8", "A39B93", "3A3531", "000000"
    rules = (
        (r"(invalid|bad_ram|battery_low|warning).*color", "E0452F"),
        (r"(bg|backdrop)_color$", night),
        (r"(separator|border|wall|empty|radio_ring|toggle_off)\w*color", line),
        (r"(version|off_text|unfocused|time)\w*color", muted),
        (r"(highlight|logo|click_color|progress_color|^on_text|star|trackbar_full|scrollbar_color|selection_text"
         r"|selection_value|inprogress|radio_selected|toggle_on|table_info|table_section|ult_)\w*", ember),
        (r"\w*text_color$|^(clock|temperature|battery|bottom_button|default_\w+)_color$", text),
    )
    lines = []
    for row in base.splitlines():
        match = re.match(r"^(\w+)=([0-9A-Fa-f]{6})$", row)
        if match:
            color = next((value for rule, value in rules if re.search(rule, match[1])), match[2])
            row = f"{match[1]}={color}"
        lines.append(row)
    theme = ("\n".join(lines) + "\n").encode()
    put("config/ultrahand/themes/vela.ini", theme)
    put("config/ultrahand/theme.ini", theme)
    put("config/ultrahand/config.ini", b"[ultrahand]\ndefault_lang=de\ncurrent_theme=vela\n")


def finish(name, version, repo):
    shutil.copytree(ROOT / "sd", SD, dirs_exist_ok=True)

    # hekate liegt dreifach: Einstieg, eigener Update-Mechanismus, Neustart aus dem System.
    loaders = sorted(SD.glob("hekate_ctcaer_*.bin"))
    if len(loaders) != 1:
        raise BuildError(f"hekate-Payload nicht eindeutig: {[p.name for p in loaders]}")
    payload = loaders[0].read_bytes()
    loaders[0].unlink()
    for path in ("payload.bin", "bootloader/update.bin", "atmosphere/reboot_payload.bin"):
        put(path, payload)

    # Atmosphères Lader öffnet /hbmenu.nro. Dort liegt Sphaira.
    put("hbmenu.nro", (SD / "switch/sphaira/sphaira.nro").read_bytes())

    package3 = SD / "atmosphere/package3"
    package3.write_bytes(design.splash(package3.read_bytes()))
    put("bootloader/bootlogo.bmp", design.hekate_logo(name, version))
    put("bootloader/res/background.bmp", design.bmp32(design.nyx_background()))
    for icon, image in design.icons():
        put(f"bootloader/res/{icon}.bmp", design.bmp32(image))

    offsets = {m[1]: int(m[2]) for m in re.finditer(r'"([0-9A-F]{40})":\s*(\d+)', fetch(LOGO_OFFSETS).decode())}
    if not offsets:
        raise BuildError("Keine Adressen für das System-Logo gefunden")
    for build_id, patch in design.system_logo_patches(offsets):
        put(f"atmosphere/exefs_patches/bootlogo/{build_id}.ips", patch)

    ultrahand_theme()
    link = f"https://github.com/{repo}/releases/latest/download/{name}.zip"
    packs = {"ams": {f"[PACK] {name}": link}, "misc": {}}
    put("config/aio-switch-updater/custom_packs.json", json.dumps(packs, indent=4).encode())


def verify():
    """Bricht den Build ab, wenn eine Sicherheitsvorgabe verletzt ist."""
    ini = (SD / "bootloader/hekate_ipl.ini").read_text()
    for section in re.split(r"^(?=\[)", ini, flags=re.M)[1:]:
        title = section.split("]")[0][1:]
        if "pkg3=" in section and "emummcforce=1" not in section:
            raise BuildError(f"Boot-Eintrag {title} erzwingt keine emuMMC")
        for path in re.findall(r"^(?:payload|icon|logopath|pkg3|kip1|secmon)=(.+)$", section, re.M):
            if not (SD / path).is_file():
                raise BuildError(f"Boot-Eintrag {title} verweist auf fehlende Datei {path}")
    exosphere = (SD / "atmosphere/config/exosphere.ini").read_text()
    for line in ("blank_prodinfo_emummc=1", "blank_prodinfo_sysmmc=0", "allow_writing_to_cal_sysmmc=0"):
        if not re.search(f"^{line}$", exosphere, re.M):
            raise BuildError(f"exosphere.ini: {line} fehlt")
    if "enable_dns_mitm = u8!0x1" not in (SD / "atmosphere/config/system_settings.ini").read_text():
        raise BuildError("DNS-Umleitung ist nicht aktiv")
    hosts = (SD / "atmosphere/hosts/emummc.txt").read_text()
    for domain in ("*nintendo.com", "*nintendo.net"):
        if f"127.0.0.1 {domain}\n" not in hosts:
            raise BuildError(f"emummc.txt sperrt {domain} nicht")
    foreign = [p.relative_to(SD).as_posix() for p in SD.rglob("*") if re.search(r"omninx|niklas", p.name, re.I)]
    if foreign:
        raise BuildError(f"Fremdes Branding im Pack: {foreign}")


def pack(path):
    path.unlink(missing_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for file in sorted(p for p in SD.rglob("*") if p.is_file()):
            info = zipfile.ZipInfo(file.relative_to(SD).as_posix(), ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, file.read_bytes())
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
        cheat_version, titles = install_cheats(config["pack"]["cheats"])
        print(f"  {'Cheats':<22} {cheat_version} ({titles} Titel)")
        finish(name, version, args.repo)
        verify()
    except (BuildError, ValueError) as error:
        sys.exit(f"Fehler: {error}")
    archive = DIST / f"{name}.zip"
    pack(archive)
    rows = "\n".join(f"| {key} | {value} |" for key, value in versions.items())
    (DIST / "notes.md").write_text(f"| Bestandteil | Version |\n| --- | --- |\n{rows}\n", encoding="utf-8")
    print(f"\n{archive.relative_to(ROOT)}  {archive.stat().st_size / 2**20:.1f} MiB  Version {version}")


if __name__ == "__main__":
    main()
