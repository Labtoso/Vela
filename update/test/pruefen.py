"""Prüft den Installer an nachgebauten SD-Karten. Aufruf: pruefen.py <testprogramm> <arbeitsordner> [fat32|exfat]"""
import io, math, os, random, subprocess, sys, zipfile
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).parents[2]
sys.path.insert(0, str(ROOT))
import bewegung
import build
import design

os.environ["ASAN_OPTIONS"] = "detect_leaks=0"  # Das Programm läuft nur einmal und startet dann hekate.
TEST, WORK = sys.argv[1], Path(sys.argv[2])
WORK.mkdir(exist_ok=True, parents=True)
IMAGE = WORK / "karte.img"
MENU = (ROOT / "sd/bootloader/hekate_ipl.ini").read_text()
ENTRY = "\n[Update/Install]\npayload=bootloader/payloads/Vela-Installer.bin\nicon=bootloader/res/update_nobox.bmp\n"
NYX = "[config]\nhomescreen=0\n"


def call(*args, data=None, code=0):
    run = subprocess.run([TEST, IMAGE, *map(str, args)], input=data, capture_output=True, text=True)
    assert run.returncode == code, (args, run.returncode, run.stdout[-500:], run.stderr[-1500:])
    return run.stdout


def digest(data):
    total = 0
    for byte in data:
        total = (total * 31 + byte) & 0xFFFFFFFF
    return total


def card(files, exfat, size=300):
    with open(IMAGE, "wb") as image:
        image.truncate(size << 20)
    subprocess.run(["mkfs.exfat", "-c", "32K", IMAGE] if exfat else ["mkfs.vfat", "-F", "32", "-s", "1" if size < 100 else "8", IMAGE], check=True, capture_output=True)
    lines = []
    for i, (path, data) in enumerate(files.items()):
        source = WORK / f"datei{i}"
        source.write_bytes(data if isinstance(data, bytes) else data.encode())
        lines.append(f"{source}\t{path}\n")
    call("put", data="".join(lines))


def content():
    return {path: (int(size), int(value, 16)) for path, size, value in (l.split("\t") for l in call("list").splitlines())}


def check(expected, found, extra=()):
    want = {k: (len(v), digest(v)) for k, v in ((k, v.encode() if isinstance(v, str) else v) for k, v in expected.items())}
    wrong = {k for k in want if found.get(k) != want[k]} | {k for k in found if k not in want and k not in extra}
    assert not wrong, wrong


def healthy(exfat):
    run = subprocess.run(["fsck.exfat" if exfat else "fsck.vfat", "-n", IMAGE], capture_output=True, text=True)
    return run.returncode, run.stdout[-600:]


def package(files):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path, data in files.items():
            archive.writestr(path, data)
    return build.seal(buffer.getvalue())


def moving_assets():
    """Aussehen mit bewegtem Logo: Ein Punkt läuft im Kreis."""
    def draw(n):
        image = Image.new("RGB", (600, 540))
        x, y = 300 + 200 * math.cos(n * math.pi / 4), 270 + 200 * math.sin(n * math.pi / 4)
        ImageDraw.Draw(image).ellipse((x - 40, y - 40, x + 40, y + 40), fill=(90, 160, 210))
        return image

    logo, motion = bewegung.pack(draw, 8, [(0, 0, 0), (90, 160, 210)], 16, 17, turned=True)
    return design.installer_assets(accent=(90, 160, 210), emblem=logo, motion=motion)


rng = random.Random(5)
new = {"atmosphere/package3": rng.randbytes(700_000), "atmosphere/stratosphere.romfs": rng.randbytes(90_000),
       "atmosphere/config/system_settings.ini": "[usb]\nusb30_force_enabled = u8!0x0\n[atmosphere]\n; x\ndmnt_cheats_enabled_by_default = u8!0x0\n",
       "atmosphere/contents/420000000007E51A/exefs.nsp": rng.randbytes(20_000), "atmosphere/contents/420000000007E51A/flags/boot2.flag": "",
       "bootloader/hekate_ipl.ini": MENU, "config/vela/version.ini": "[vela]\nversion=1.6.0\n", "config/vela/installer.bin": design.installer_assets(),
       "config/ultrahand/themes/vela.ini": "NEU", "payload.bin": rng.randbytes(60_000), "switch/gleich.nro": b"g" * 150_000,
       "switch/ein langer Ordnername/App mit Leerzeichen.nro": rng.randbytes(300_000)}
old = {**{k: (v[:-7] + b"alt" if isinstance(v, bytes) else v) for k, v in new.items() if "langer" not in k and "installer" not in k},
       "switch/gleich.nro": new["switch/gleich.nro"], "bootloader/hekate_ipl.ini": MENU + ENTRY, "config/vela/version.ini": "[vela]\nversion=1.5.1\n",
       "bootloader/nyx.ini": NYX.replace("=0", "=2"), "config/vela/nyx.ini": NYX, "atmosphere/package3.ultra": "halb",
       "config/vela/einstellungen.ini": "[vela]\nautoboot=1\nautoboot_list=0\nusb30=u8!0x1\ncheats=u8!0x1\n",
       "config/ultrahand/config.ini": "[ultrahand]\ncurrent_theme=vela\n", "config/ultrahand/theme.ini": "ALT", "Nintendo/spiel": rng.randbytes(50_000)}
zipped = package(new)
wanted = {**new, "bootloader/nyx.ini": NYX, "config/vela/einstellungen.ini": old["config/vela/einstellungen.ini"],
          "config/ultrahand/config.ini": old["config/ultrahand/config.ini"], "config/ultrahand/theme.ini": "NEU", "Nintendo/spiel": old["Nintendo/spiel"],
          "bootloader/hekate_ipl.ini": MENU.replace("autoboot=0\n", "autoboot=1\n", 1),
          "atmosphere/config/system_settings.ini": new["atmosphere/config/system_settings.ini"].replace("0x0", "0x1")}

ONLY = sys.argv[3:]  # Ohne Angabe laufen beide Dateisysteme.
for exfat in [n for n, form in enumerate(("fat32", "exfat")) if not ONLY or form in ONLY]:
    start = {**old, "config/vela/update.zip": zipped}
    card(start, exfat)
    call("run", "b")
    check(start, content())
    call("run", "a-", -1, WORK / f"bild{exfat}")
    check(wanted, content())
    code, report = healthy(exfat)
    assert not code, report
    print("Update, Abbrechen" , "exFAT" if exfat else "FAT32", "ok", flush=True)

    # Strom weg an zufälligen Stellen, danach noch einmal starten.
    cuts = 0
    card(start, exfat)
    original = IMAGE.read_bytes()
    for _ in range(40):
        IMAGE.write_bytes(original)
        for cut in range(rng.randint(1, 3)):
            run = subprocess.run([TEST, IMAGE, "run", "a-", str(rng.randint(1, 5500))], capture_output=True, text=True)
            assert run.returncode in (0, 9), (run.returncode, run.stdout, run.stderr[-800:])
            cuts += run.returncode == 9
            if run.returncode == 0:
                break
            menu = content()
            assert "bootloader/hekate_ipl.ini" in menu or "bootloader/hekate_ipl.ini.neu" in menu
        if "config/vela/update.zip" in content():
            call("run", "a-")
        found = content()
        check(wanted, {k: v for k, v in found.items() if not k.endswith(".neu")})
    print(f"{cuts} Stromausfälle ok", flush=True)

    broken = bytearray(zipped)
    broken[len(broken) // 2] ^= 1
    for bad in (bytes(broken), zipped[:-3000], b"", None):
        files = {**old, "config/vela/installer.bin": new["config/vela/installer.bin"], **({} if bad is None else {"config/vela/update.zip": bad})}
        card(files, exfat)
        call("run", "a", -1, WORK / f"defekt{exfat}")
        after = {**files, "bootloader/nyx.ini": NYX, "bootloader/hekate_ipl.ini": MENU + "\n"}
        for gone in ("config/vela/update.zip", "config/vela/nyx.ini", "atmosphere/package3.ultra"):
            after.pop(gone, None)
        check(after, content())
    print("Defekte und fehlende Datei ok", flush=True)

    themed = {**start, "config/vela/einstellungen.ini": old["config/vela/einstellungen.ini"] + "theme=nacht\nhekate=rot\n",
              "config/vela/themes/nacht/bootloader/res/background.bmp": "BILD",
              "config/vela/themes/nacht/bootloader/res/zwei.bmp": "A", "config/vela/hekate/rot/bootloader/res/zwei.bmp": "B",
              "config/vela/themes/nacht/config/vela/installer.bin": moving_assets()}
    card(themed, exfat)
    call("run", "a-", -1, WORK / f"thema{exfat}")
    found = content()
    assert found["bootloader/res/background.bmp"] == (4, digest(b"BILD")) and found["bootloader/res/zwei.bmp"] == (1, digest(b"B"))
    # hekate kann auch wie ein anderes der kompletten Themes aussehen, der Rest bleibt dann beim gewählten.
    themed["config/vela/einstellungen.ini"] = old["config/vela/einstellungen.ini"] + "theme=nacht\nhekate=tag\n"
    themed |= {"config/vela/themes/tag/bootloader/res/zwei.bmp": "TAG", "config/vela/themes/tag/config/nur.ini": "X"}
    card(themed, exfat)
    call("run", "a-")
    found = content()
    assert found["bootloader/res/background.bmp"] == (4, digest(b"BILD")) and found["bootloader/res/zwei.bmp"] == (3, digest(b"TAG"))
    assert "config/nur.ini" not in found
    print("Theme ok", flush=True)

    # Was der Nutzer in hekate selbst ausgetauscht oder entfernt hat, bleibt. Der Rest kommt neu, auch nach einem Stromausfall.
    look = {f"bootloader/res/{n}": rng.randbytes(9000) for n in ("background.bmp", "theme.ini", "home.anim", "icon.bmp")} | {"bootloader/bootlogo.bmp": rng.randbytes(9000)}
    fresh = {k: rng.randbytes(9100) for k in look} | {"bootloader/res/ganz_neu.bmp": b"N"}
    for name in ("vela", "rot"):
        place = "config/vela/hekate/rot/" if name == "rot" else "config/vela/themes/vela/"
        chosen = {k: v[::-1] for k, v in look.items()} if name == "rot" else look
        before = {**start, **look, **chosen, "config/vela/einstellungen.ini": old["config/vela/einstellungen.ini"] + f"theme=vela\nhekate={'rot' if name == 'rot' else 'komplett'}\n",
                  **{f"config/vela/themes/vela/{k}": v for k, v in look.items()}, **{place + k: v for k, v in chosen.items()},
                  "config/vela/update.zip": package({**new, **fresh, **{f"config/vela/themes/vela/{k}": v for k, v in fresh.items()}})}
        after = {**fresh, **(chosen if name == "rot" else {})}
        for mine in ({}, {"bootloader/res/background.bmp": b"MEIN BILD", "bootloader/res/theme.ini": None}):
            files = {k: v for k, v in {**before, **mine}.items() if v is not None}
            want = {**after, **mine}
            card(files, exfat)
            original = IMAGE.read_bytes()
            for attempt in range(12):
                IMAGE.write_bytes(original)
                if attempt:
                    subprocess.run([TEST, IMAGE, "run", "a-", str(rng.randint(1, 6500))], capture_output=True)
                if "config/vela/update.zip" in content():
                    call("run", "a-")
                found = content()
                for path, data in want.items():
                    assert found.get(path) == (None if data is None else (len(data), digest(data))), (name, mine.keys(), attempt, path)
    print("Eigenes Aussehen von hekate bleibt", flush=True)

    own = MENU.replace("[CFW-EmuMMC]", "[Mein Name]")
    card({**start, "bootloader/hekate_ipl.ini": own + ENTRY + "\n[Danach]\npayload=x.bin\n", "config/vela/eigene_eintraege": ""}, exfat)
    call("run", "a-")
    text = own + "\n[Danach]\npayload=x.bin\n"
    assert content()["bootloader/hekate_ipl.ini"] == (len(text.encode()), digest(text.encode()))
    print("Eigene Boot-Einträge ok", flush=True)

    # Aus RepairNX wird Vela Repair, auch wenn der Eintrag verschoben oder umbenannt wurde.
    renamed = {**start, "config/vela/update.zip": package({**new, "bootloader/payloads/Vela-Repair.bin": "NEU"}), "bootloader/payloads/RepairNX.bin": "ALT", "config/vela/eigene_eintraege": "",
               "bootloader/hekate_ipl.ini": MENU + "\n[RepairNX]\npayload=bootloader/payloads/RepairNX.bin\nicon=a.bmp\n" + ENTRY,
               "bootloader/ini/eigene.ini": "# x\n[Retter]\npayload=bootloader/payloads/RepairNX.bin\n", "bootloader/ini/andere.ini": "[Lakka]\npayload=l.bin\n"}
    card(renamed, exfat)
    call("run", "a-")
    found = content()
    for path, text in {"bootloader/hekate_ipl.ini": MENU + "\n[Vela Repair]\npayload=bootloader/payloads/Vela-Repair.bin\nicon=a.bmp\n\n",
                       "bootloader/ini/eigene.ini": "# x\n[Retter]\npayload=bootloader/payloads/Vela-Repair.bin\n",
                       "bootloader/ini/andere.ini": renamed["bootloader/ini/andere.ini"], "bootloader/payloads/Vela-Repair.bin": "NEU"}.items():
        assert found[path] == (len(text.encode()), digest(text.encode())), path
    assert "bootloader/payloads/RepairNX.bin" not in found
    print("Vela Repair ok", flush=True)

    # Vela, Stock, Update in Stock und zurück, auch mit Stromausfällen.
    menu = "[config]\nautoboot=0\n\n[CFW-EmuMMC]\npkg3=atmosphere/package3\n"
    listed = ("e bootloader/nyx.ini\ne atmosphere/config/system_settings.ini\ne config/vela/einstellungen.ini\ne config/ultrahand/theme.ini\n"
              "e atmosphere/contents/0100000000001000\nd atmosphere/package3\nd bootloader/bootlogo.bmp\nd bootloader/ini/x.ini\nd hbmenu.nro\nd switch/.packages/RebootNX\n"
              "e bootloader/hekate_ipl.ini\n")
    stock = {"bootloader/hekate_ipl.ini": menu, "bootloader/nyx.ini": NYX + "themecolor=167\n", "atmosphere/package3": rng.randbytes(500_000),
             "config/vela/einstellungen.ini": "[vela]\ntheme=original\n"}
    aside, own = "config/vela/modus/vela/", "config/vela/modus/stock_eigen/"
    fixed = {"config/vela/stock.txt": listed, **{f"config/vela/stock/{k}": v for k, v in stock.items()}}
    vela = {**wanted, **fixed, "bootloader/bootlogo.bmp": "LOGO", "bootloader/ini/x.ini": "[X]\n", "switch/.packages/RebootNX/package.ini": "P", "switch/.packages/RebootNX/a/b.ini": "B",
            "atmosphere/contents/0100000000001000/romfs/lyt/a.szs": "THEME", "config/vela/themes/original/config/vela/installer.bin": new["config/vela/installer.bin"]}
    change = "\n[Umstellung]\npayload=config/ultrahand/payloads/ultrahand_updater.bin\n"

    def ask(files, target):
        return {**files, f"config/vela/modus/zu_{target}": "", "bootloader/hekate_ipl.ini": files["bootloader/hekate_ipl.ini"] + change}

    def in_stock(files, names):
        moved = {k: v for k, v in files.items() if any(k == n or k.startswith(n + "/") for n in names)}
        return {**{k: v for k, v in files.items() if k not in moved}, **{aside + k: v for k, v in moved.items()}, "config/vela/modus/stock": ""}

    def trial(files, keys, want, extra=()):
        """Einmal am Stück, dann mit Stromausfällen an zufälligen Stellen."""
        card(files, exfat)
        original = IMAGE.read_bytes()
        for attempt in range(25):
            IMAGE.write_bytes(original)
            if attempt:
                subprocess.run([TEST, IMAGE, "run", keys, str(rng.randint(1, 6000))], capture_output=True)
            left = content()
            if any(k.startswith("config/vela/modus/zu_") or k == "config/vela/update.zip" for k in left):
                call("run", keys)
            check(want, {k: v for k, v in content().items() if not k.endswith(".neu")}, extra)

    names = [line[2:] for line in listed.splitlines()]
    aside_menu = {aside + "bootloader/hekate_ipl.ini": vela["bootloader/hekate_ipl.ini"] + "\n"}   # Der Eintrag Umstellung ist wieder weg.
    there = {**in_stock(vela, names), **stock, **aside_menu, aside + "hbmenu.nro.fehlt": ""}
    trial(ask(vela, "stock"), "-", there)
    call("run", "a")   # Ohne Update und ohne Auftrag ändert sich nichts.
    check({**there, "bootloader/hekate_ipl.ini": menu}, content())

    # In Stock geändert und dann aktualisiert: Stock bleibt, die neue Fassung von Vela wartet.
    used = {**there, "bootloader/nyx.ini": NYX + "themecolor=5\n", "atmosphere/config/system_settings.ini": "[usb]\n"}
    fresh_stock = {**fixed, "config/vela/stock/atmosphere/package3": b"neues Original"}
    release = {**new, **fresh_stock, "atmosphere/package3": b"neu von Vela", "bootloader/bootlogo.bmp": "LOGO", "bootloader/ini/x.ini": "[X2]\n", "hbmenu.nro": "H"}
    pending = {**used, "config/vela/update.zip": package(release), "config/vela/nyx.ini": used["bootloader/nyx.ini"], "bootloader/hekate_ipl.ini": menu + ENTRY}
    managed = lambda k: k in names
    after = {**used, **{(aside + k if managed(k) else k): v for k, v in release.items()}, "atmosphere/package3": b"neues Original", "bootloader/hekate_ipl.ini": menu + "\n",
             aside + "bootloader/hekate_ipl.ini": wanted["bootloader/hekate_ipl.ini"],
             aside + "atmosphere/config/system_settings.ini": wanted["atmosphere/config/system_settings.ini"]}
    trial(pending, "a-", after)

    back = {k: v for k, v in after.items() if not k.startswith(aside) and k not in names and k != "config/vela/modus/stock"}
    back |= {k.removeprefix(aside): v for k, v in after.items() if k.startswith(aside) and not k.endswith(".fehlt")}
    back |= {own + k: after[k] for k in names if k in after and f"e {k}" in listed}
    trial(ask(after, "vela"), "-", back | {own + "bootloader/hekate_ipl.ini": menu + "\n\n"})
    print("Vela und Stock ok", flush=True)

if ONLY == ["exfat"]:
    sys.exit()

# Volle Karte: Das Update bleibt liegen, die alten Dateien auch.
full = {**old, "config/vela/update.zip": zipped, "fueller": bytes(56 << 20)}
card(full, 0, 64)
free = 0
while True:
    probe = {f"klein{free}": bytes(300_000)}
    (WORK / "klein").write_bytes(bytes(300_000))
    if subprocess.run([TEST, IMAGE, "put"], input=f"{WORK / 'klein'}\tklein{free}\n", capture_output=True, text=True).returncode:
        break
    free += 1
call("run", "ab", -1, WORK / "voll")
found = content()
assert "config/vela/update.zip" in found and "bootloader/hekate_ipl.ini" in found
assert found["atmosphere/package3"][0] == len(old["atmosphere/package3"]) or found["atmosphere/package3"][0] == len(new["atmosphere/package3"])
print("Volle Karte ok")
