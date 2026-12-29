#!/usr/bin/env python3
"""Baut die Cheat-Datenbank für Vela Cheats.

Aufruf: python3 cheats.py [Ordner mit bereits geladenen Quellen]
Ergebnis: dist/cheats.vdb und dist/cheats.json (Zahlen für Anzeige und Prüfung)
"""
import io, json, re, struct, sys, tarfile, urllib.request, zipfile, zlib
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).parent
DIST = ROOT / "dist"
SOURCES = [
    # Reihenfolge = Vorrang. Doppelte Codes kommen nur einmal in die Datenbank.
    ("devcat", "https://codeload.github.com/DevCatSKZ/Switch-Cheats-Database/tar.gz/HEAD"),
    ("hamlet", "https://github.com/HamletDuFromage/switch-cheats-db/releases/latest/download/contents_complete.zip"),
    ("hnayzdf", "https://codeload.github.com/HNAYZDF/SwitchCheats-Function-CN/tar.gz/HEAD"),
]
INDEX = "Switch-Cheats-Database-HEAD/index.json"
HAN = re.compile("[\u3400-\u9fff]")
MAX_WORDS = 0x100      # Obergrenze von Atmosphère je Cheat
NAME_BYTES = 63

GROUPS = [
    ("Grafik & FPS", r"\bfps\b|resolution|render|shadow|bloom|anti-?alias|\bfxaa|\btaa\b|\blod\b|depth of field|\bdof\b|"
                     r"ambient occl|\bssa[o0]\b|view distance|sky light|\baa\b|msaa|exposure|lens flare|chrom ab|\bgfx\b|upscal|taau|tone map|distortion|"
                     r"foggy|foliage|detail mode|\bfov\b|filtering|quality (override|type)|graphics|texture|\bblur|vignette|film grain|chromatic|sharpen|anisotropic|\d{3,4}p\b|docked|handheld|vsync|\bfog\b"),
    ("Erfahrung & Werte", r"\be?xp\b|experience|level|\blv\b|stat(s|us)?\b|skill p|\bsp\b|\bap\b|\bjp\b|attribute|strength|proficien|mastery|"
                          r"affection|friendship|\bbond|nature|\biv\b|\bev\b|rank|talent|ability p|"
                          r"max (str|mag|res|m\.?res|acc|agl|agi|def|spd|spe|atk|int|vit|dex|luk|luck|wis|end|hit|eva)\b|\bivs?\b"),
    ("Kampf", r"damage|\bdmg|attack|\batk|one.?hit|1.?hit|\bohk|kill|crit|ammo|bullet|reload|cooldown|defen[sc]e|weapon|enem|combo|"
              r"\bgun|missile|bomb|sword|shield|charge|finisher|encounter|battle|arrow|grenade|recoil|rapid"),
    ("Leben & Ausdauer", r"\bhp\b|health|\blife|\blives|heart|invinc|invuln|god ?mode|\bmp\b|mana|stamina|energy|oxygen|immortal|no death|"
                         r"hunger|sanity|air\b|\btp\b|magic|boost gauge|gauge"),
    ("Geld & Items", r"money|gold|coin|cash|item|rupee|gem|currency|credit|point|token|ticket|material|resource|inventory|shop|buy|sell|cost|"
                     r"price|craft|crystal|diamond|\bsouls?\b|zeni|\bgil\b|bell|\bmiles|ore\b|wood|food|ingredient|drop|slot|amount|stack|quantity|\bx?99+\b"),
    ("Bewegung", r"jump|speed|walk|run\b|fly|moon|teleport|dash|swim|clip|hover|sprint|position|gravity|movement|coordinates"),
    ("Freischalten", r"unlock|all .*(clothes|outfit|costume|character|stage|level)|complete|collect|achievement|open all|dlc|costume|outfit|clothing"),
]
OTHER, FOREIGN = len(GROUPS), len(GROUPS) + 1
GROUP_NAMES = [name for name, _ in GROUPS] + ["Sonstiges", "Nicht übersetzt"]
PATTERNS = [re.compile(pattern, re.I) for _, pattern in GROUPS]
# Werbung und Urhebervermerke, die als leere Cheats in den Dateien stehen.
NOISE = re.compile(r"版权|版權|收集整理|原创|原創|制作分享|b站|gbatemp|cheat(s|er)? by|credits?:|code creator|made by", re.I)


# Manche Dateien teilen ihre Cheats selbst ein. Diese Namen werden zu Seiten im Menü.
SECTION = re.compile(r"^\W*(?:section|分段) ?(start|end|开始|結束|结束|開始)\s*[:：]\s*(.*?)[\s-]*$", re.I)
# Grundlagen, ohne die andere Cheats der Datei nicht laufen. Das Menü schaltet sie von selbst ein.
REQUIRED = re.compile(r"master ?code|^\W*master\W*$|must be on|必须码|必須碼|主代码|主代碼|主代碼", re.I)
OPTIONAL = re.compile(r"\boff\b|restore|关|關|还原|還原|恢复", re.I)


class Broken(Exception):
    pass


def check(words, needs_effect=True):
    """Liest einen Cheat wie Atmosphère und gibt ihn mit geschlossenen Blöcken zurück."""
    i, depth, loops, paused, writes = 0, 0, [], False, False
    end = len(words)
    while i < end:
        w = words[i]
        op, size = w >> 28, 1
        if op >= 0xC:
            op = w >> 24
        if op >= 0xF0:
            op = w >> 20
        def width(value):
            if value not in (1, 2, 4, 8):
                raise Broken("Breite")
            return 2 if value == 8 else 1
        if op in (0, 1):
            size = 2 + width(w >> 24 & 15)
            if op == 1:
                if not 1 <= (w >> 16 & 15) <= 6:
                    raise Broken("Vergleich")
                depth += 1
            else:
                writes = True
        elif op == 2:
            if (w >> 24 & 15) == 1:
                if not depth:
                    raise Broken("Else ohne Bedingung")     # Atmosphère bricht hier mit einem Fehler ab
            elif depth:
                depth -= 1
            else:                                           # überzähliges Blockende, harmlos
                words = words[:i] + words[i + 1:]
                end -= 1
                continue
        elif op == 3:
            register = w >> 16 & 15
            if w >> 24 & 15:
                if not loops or loops.pop() != (register, depth):
                    raise Broken("Schleife")
            else:
                size = 2
                if i + 1 >= end or not 0 < words[i + 1] <= 0x10000:
                    raise Broken("Schleife")
                loops.append((register, depth))
        elif op == 4:
            size = 3
        elif op == 5:
            size = 2
            width(w >> 24 & 15)
        elif op == 6:
            size, writes = 3, True
            width(w >> 24 & 15)
        elif op == 7:
            size = 2
            width(w >> 24 & 15)
        elif op == 8:
            depth += 1
        elif op == 9:
            wide = width(w >> 24 & 15)
            if w >> 8 & 15:
                size = 1 + wide
        elif op == 0xA:
            writes = True
            width(w >> 24 & 15)
            if (w >> 8 & 15) in (2, 4, 5):
                size = 2
        elif op == 0xC0:
            depth += 1
            wide, kind = width(w >> 20 & 15), w >> 8 & 15
            size = 1 + wide if kind == 4 else 2 if kind in (0, 2) else 1
            if kind > 5:
                raise Broken("Vergleich")
        elif op in (0xC1, 0xC2, 0xC3):
            writes = writes or op == 0xC3
        elif op == 0xC4:
            size, depth = 3, depth + 1
        elif op == 0xFF0:
            paused = True
        elif op == 0xFF1:
            paused = False
        else:
            raise Broken("Unbekannter Befehl")
        i += size
    if i != end:
        raise Broken("Unvollständig")
    if loops:
        raise Broken("Schleife")
    if paused:
        raise Broken("Spiel bliebe stehen")
    if not writes and needs_effect or not words:
        raise Broken("Ohne Wirkung")
    words = words + [0x20000000] * depth   # ein offener Block würde alle folgenden Cheats abschalten
    if len(words) > MAX_WORDS:
        raise Broken("Zu lang")
    return words


def parse(text):
    cheats, current = [], None
    for line in text.splitlines():
        line = line.strip()
        title = re.match(r"([\[{])(.*)[\]}]", line)
        if title:
            current = (title[1] == "{", title[2].strip(), [])
            cheats.append(current)
        elif current:
            for word in line.split():
                if not re.fullmatch(r"[0-9A-Fa-f]{8}", word):
                    if re.fullmatch(r"[0-9A-Fa-f]+", word):
                        current[2].append(None)     # abgeschnittener Code, Cheat fällt durch
                    break
                current[2].append(int(word, 16))
    return cheats


def glossary():
    pairs = (line.split("=", 1) for line in (ROOT / "cheats/woerter.txt").read_text("utf-8").splitlines()
             if "=" in line and not line.startswith("#"))
    return dict(pairs)


def translator():
    from opencc import OpenCC
    simplify, words = OpenCC("t2s").convert, glossary()
    pattern = re.compile("|".join(sorted(map(re.escape, words), key=len, reverse=True)))
    def translate(name):
        name = pattern.sub(lambda m: f" {words[m[0]]} ", simplify(name))
        return name.translate(str.maketrans("（）【】，。：；！？＋－×＝％～／", "()[],.:;!?+-x=%~/"))
    return translate


def tidy(name):
    name = "".join(c for c in name if c.isprintable()).replace("[", "(").replace("]", ")").replace("{", "(").replace("}", ")")
    name = re.sub(r"\s+", " ", name)
    name = re.sub(r"(\d) x\b", r"\1x", name)
    name = re.sub(r"\( +", "(", re.sub(r" +([),.:])", r"\1", name)).strip(" -*#=_.")
    return name


def cut(name, limit=NAME_BYTES):
    return name.encode()[:limit].decode("utf-8", "ignore").strip()


def group(name):
    if HAN.search(name) and len(HAN.findall(name)) * 2 > len(re.sub(r"\W|\d", "", name)):
        return FOREIGN
    return next((i for i, pattern in enumerate(PATTERNS) if pattern.search(name)), OTHER)


def files(name, url, cache):
    local = cache and cache / f"{name}{'.zip' if url.endswith('.zip') else '.tgz'}"
    if local and local.exists():
        data = local.read_bytes()
    else:
        request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(request, timeout=300) as answer:
            data = answer.read()
    if url.endswith(".zip"):
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for info in archive.infolist():
                yield info.filename, lambda info=info: archive.read(info)
    else:
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            for info in archive:
                if info.isfile():
                    yield info.name, lambda info=info: archive.extractfile(info).read()


def collect(cache):
    builds, games, stats = defaultdict(dict), {}, Counter()
    translate = translator()
    for source, url in SOURCES:
        found = 0
        for path, read in files(source, url, cache):
            if source == "devcat" and path.endswith("/index.json") and path.count("/") == 1:
                games = {g["id"]: g for g in json.loads(read())["games"]}
            match = re.search(r"([0-9A-Fa-f]{16})/cheats/([0-9A-Fa-f]{16})\.txt$", path)
            if not match or not match[1].startswith("01"):
                continue
            found += 1
            build = builds[(int(match[1], 16), int(match[2], 16))]
            fresh = not build
            sections = []
            for master, name, words in parse(read().decode("utf-8-sig", "replace")):
                if section := SECTION.match(name):
                    if section[1].lower() in ("start", "开始", "開始"):
                        sections.append(tidy(translate(section[2])))
                    elif sections:
                        sections.pop()
                    continue
                if not words:
                    continue
                if NOISE.search(name) and len(words) <= 6:
                    stats["Werbung"] += 1
                    continue
                stats["gelesen"] += 1
                if None in words:
                    stats["aussortiert: Unvollständig"] += 1
                    continue
                required = bool(REQUIRED.search(name)) and not OPTIONAL.search(name)
                try:
                    code = tuple(check(words, not (master or required)))
                except Broken as why:
                    stats[f"aussortiert: {why}"] += 1
                    continue
                if code in build:
                    stats["doppelt"] += 1
                    continue
                name = tidy(translate(name) if HAN.search(name) else name)
                if not re.search(r"\w", name):
                    name = "Cheat"
                kind = group(name)
                if sections and sections[-1] and not HAN.search(sections[-1]):
                    kind = cut(sections[-1], 40)
                if kind == FOREIGN and not fresh:
                    stats["weggelassen, Name nicht übersetzbar"] += 1
                    continue
                if master or required:
                    if not fresh:       # die Grundlagen der anderen Quelle passen nur zu deren eigenen Cheats
                        continue
                    if master and any(role == 1 for _, role, _ in build.values()):
                        master = False
                build[code] = (name, 1 if master else 2 if required else 0, kind)
        if found < 500:
            raise SystemExit(f"{source}: nur {found} Dateien gefunden, die Quelle hat sich geändert")
        print(f"  {source:<8} {found} Dateien")
    return {key: build for key, build in builds.items() if build}, games, stats


def block(build):
    """Ein Spielstand der Datenbank: Cheats nach Gruppen sortiert, Namen eindeutig."""
    out, seen = [], Counter()
    own = list(dict.fromkeys(kind for _, _, kind in build.values() if isinstance(kind, str)))[:200]
    groups = own + [n for i, n in enumerate(GROUP_NAMES) if any(kind == i for _, _, kind in build.values()) and n not in own]
    def place(kind):
        kind = kind if isinstance(kind, str) else GROUP_NAMES[kind]
        return groups.index(kind) if kind in groups else 0
    for code, (name, role, kind) in sorted(build.items(), key=lambda item: place(item[1][2])):
        short = cut(name)
        seen[short.lower()] += 1
        if seen[short.lower()] > 1:
            while True:
                suffix = f" ({seen[short.lower()]})"
                candidate = cut(name, NAME_BYTES - len(suffix)) + suffix
                if candidate.lower() not in seen:
                    break
                seen[short.lower()] += 1
            seen[candidate.lower()] += 1
            short = candidate
        raw = short.encode()
        out.append(struct.pack("<BBBH", role, place(kind), len(raw), len(code)) + raw + struct.pack(f"<{len(code)}I", *code))
    head = b"".join(struct.pack("<B", len(name.encode())) + name.encode() for name in groups)
    return struct.pack("<HB", len(out), len(groups)) + head + b"".join(out)


def database(builds, games):
    """Kopf, Spiele (nach Titel-ID), Stände (nach Titel- und Build-ID), Namen, gepackte Blöcke."""
    versions = {(int(g["id"], 16), int(b["id"], 16)): b["version"] or "" for g in games.values() for b in g["builds"]}
    blobs, entries, titles = [], [], defaultdict(int)
    offset = 0
    for (title, build_id), build in sorted(builds.items()):
        raw = block(build)
        packed = zlib.compress(raw, 9)
        version = re.sub(r"[^\w.]", "", versions.get((title, build_id), "")).encode()[:11]
        entries.append((title, build_id, offset, len(packed), len(raw), len(build), version))
        blobs.append(packed)
        offset += len(packed)
        titles[title] += 1
    names, table, first = b"", b"", 0
    for title, count in sorted(titles.items()):
        name = cut(tidy(games.get(f"{title:016X}", {}).get("name", "")), 95).encode()
        table += struct.pack("<QIHHI", title, first, count, len(name), len(names))
        names += name
        first += count
    index = b"".join(struct.pack("<QQIIIH12s2x", *entry) for entry in entries)
    head = 32
    data = head + len(table) + len(index) + len(names)
    header = struct.pack("<4sIIIIIII", b"VCDB", 1, len(titles), len(entries), head + len(table),
                         head + len(table) + len(index), data, sum(len(b) for b in builds.values()))
    return header + table + index + names + b"".join(blobs)


def main():
    cache = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    builds, games, stats = collect(cache)
    data = database(builds, games)
    kinds = Counter(kind for build in builds.values() for _, _, kind in build.values())
    summary = {
        "spiele": len({title for title, _ in builds}),
        "staende": len(builds),
        "cheats": sum(map(len, builds.values())),
        "gruppen": {GROUP_NAMES[k]: v for k, v in kinds.items() if isinstance(k, int)} | {"Eigene Seiten": sum(v for k, v in kinds.items() if isinstance(k, str))},
        "pruefung": dict(stats.most_common()),
    }
    if summary["cheats"] < 100_000:
        raise SystemExit("Zu wenige Cheats, die Datenbank wird nicht ersetzt")
    DIST.mkdir(exist_ok=True)
    (DIST / "cheats.vdb").write_bytes(data)
    (DIST / "cheats.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), "utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1), f"{len(data) / 1e6:.1f} MB", sep="\n")


if __name__ == "__main__":
    main()
