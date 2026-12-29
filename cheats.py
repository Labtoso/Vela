#!/usr/bin/env python3
"""Baut die Cheat-Datenbank für Vela Cheats.

Aufruf: python3 cheats.py [Ordner mit bereits geladenen Quellen]
Ergebnis: dist/cheats.vdb und dist/cheats.json (Zahlen für Anzeige und Prüfung)
"""
import io, json, re, struct, sys, tarfile, urllib.request, zipfile, zlib
from collections import Counter, defaultdict
from multiprocessing import Pool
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
MAX_PROGRAM = 0x400    # und für alle eingeschalteten zusammen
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


def check(words):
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
    words = words + [0x20000000] * depth   # ein offener Block würde alle folgenden Cheats abschalten
    return words


def commands(words):
    """Zerlegt einen geprüften Cheat: Stelle, Art, Wörter, gelesene und geschriebene Register."""
    i, wide = 0, lambda bits: 2 if bits == 8 else 1
    while i < len(words):
        w = words[i]
        op, t, m, r, a, b, c = w >> 28, w >> 24 & 15, w >> 20 & 15, w >> 16 & 15, w >> 12 & 15, w >> 8 & 15, w >> 4 & 15
        size, reads, writes = 1, [], []
        if op == 0:
            size, reads = 2 + wide(t), [r]
        elif op == 1:
            size, reads = 2 + wide(t), [b] if a else []
        elif op == 3:
            size, reads, writes = (1, [r], [r]) if t else (2, [], [r])
        elif op == 4:
            size, writes = 3, [r]
        elif op == 5:
            size, reads, writes = 2, [r] if a == 1 else [b] if a in (2, 3) else [], [r]
        elif op == 6:
            size, reads, writes = 3, [r] + ([c] if b else []), [r] if a else []
        elif op == 7:
            size, reads, writes = 2, [r], [r]
        elif op == 9:
            size, reads, writes = 1 + wide(t) if b else 1, [a] if b else [a, c], [r]
        elif op == 10:
            size = 2 if b in (2, 4, 5) else 1
            reads, writes = [m] + ([] if b == 4 else [r]) + ([c] if b == 1 else []), [r] if a else []
        elif op == 12 and t == 0:
            size = 1 + wide(m) if b == 4 else 2 if b in (0, 2) else 1
            reads = [a] + {1: [w & 15], 2: [c], 3: [c, w & 15], 5: [c]}.get(b, [])
        elif op == 12 and t in (1, 2, 3):
            reads = writes = list(range(16))    # Sichern und Zurückholen: alles möglich
        elif op == 12 and t == 4:
            size = 3
        yield i, op, words[i:i + size], reads, writes
        i += size


def endless(words):
    """Rechnet eine Schleife auf ihrem eigenen Zähler weiter, endet sie nie und jeder andere Cheat hängt mit.

    Den Zähler neu zu setzen ist erlaubt, so brechen manche Cheats ihre Schleife ab."""
    counters = []
    for _, op, part, _, writes in commands(words):
        if op == 3 and part[0] >> 24 & 15:
            counters.pop()
        elif op in (5, 6, 7, 10) and set(counters) & set(writes):
            return True
        elif op == 3:
            counters += writes
    return False


def untangle(words, given=()):
    """Feste Adressen vom Zufall befreien.

    040B0000 heißt: Programmanfang + Register B + Adresse. Gemeint ist fast immer B = 0. Hat ein
    anderer Cheat B benutzt, landet der Wert sonst irgendwo. given = Register der Grundlage.
    """
    words, known = list(words), set()
    for i, op, part, _, writes in list(commands(words)):
        register = part[0] >> 16 & 15
        if op == 0 and register and register not in known and not (register in given and part[1] < 0x10000):
            words[i] &= ~0xF0000
        known.update(writes)
    return words


def borrowed(words):
    """Register, die der Cheat liest, ohne sie vorher selbst zu setzen."""
    known, out = set(), set()
    for _, op, part, reads, writes in commands(words):
        w = part[0]
        same = w >> 24 == 0xC0 and w >> 8 & 15 == 5 and w >> 4 & 15 == w >> 12 & 15     # vergleicht ein Register mit sich selbst
        if not same and w >> 24 not in (0xC1, 0xC2, 0xC3) and not (op == 0 and part[1] >= 0x10000):
            out |= {r for r in reads if r not in known}
        known.update(writes)
    return out


def lost(words):
    """Anteil der Schreibbefehle, deren Adresse aus einem nie gesetzten Register kommt."""
    LOST, FIXED, LIVE = 0, 1, 2
    state = [LOST] * 16
    total = bad = 0
    def mix(registers):
        kinds = {state[r] for r in registers}
        return LIVE if LIVE in kinds else LOST if LOST in kinds else FIXED
    for _, op, part, reads, writes in commands(words):
        w = part[0]
        t, r, a, b, c = w >> 24 & 15, w >> 16 & 15, w >> 12 & 15, w >> 8 & 15, w >> 4 & 15
        if op == 3 and not t or op == 4:
            state[r] = FIXED
        elif op == 5:
            source = mix(reads)
            state[r] = LOST if a in (1, 2) and source == LOST else LIVE
        elif op == 9:
            state[r] = mix(reads)
        elif op == 12 and t in (1, 2, 3):
            state = [LIVE] * 16
        elif op in (0, 6, 10):
            total += 1
            if op == 6:
                bad += mix(reads) == LOST
            elif op == 10 and b < 3:
                bad += mix([r] + ([c] if b == 1 else [])) == LOST
    return bad / total if total else 0


def recipe(words, wanted):
    """Der Teil eines Cheats, der die gesuchten Register ausrechnet, ohne selbst etwas zu schreiben."""
    steps = list(commands(words))
    if any(op in (1, 2, 3, 8, 12) for _, op, *_ in steps):
        return [w for _, op, part, _, _ in steps if op not in (0, 6, 10) for w in part]
    wanted, out = set(wanted), []
    for _, op, part, reads, writes in reversed(steps):
        if op in (0, 10) or op == 6 and not writes:
            continue
        if wanted & set(writes):
            if op in (6, 10):       # zählt beim Schreiben eine Adresse weiter
                part = [0x78000000 | part[0] & 0xF0000, part[0] >> 24 & 15]
            elif op in (4, 9) or op == 5 and part[0] >> 16 & 15 not in reads:
                wanted -= set(writes)
            wanted |= set(reads)
            out[:0] = part
    return out


def used(words):
    return {r for *_, writes in commands(words) for r in writes}


def patches(words):
    """Feste 4-Byte-Werte im Programm: Adresse -> Wert."""
    out = {}
    for _, op, part, _, _ in commands(words):
        w = part[0]
        if op == 0 and (w >> 20 & 15 == 0 or w >> 20 & 15 > 4) and not w >> 16 & 15:
            at = (w & 0xFF) << 32 | part[1]
            if w >> 24 & 15 == 8:
                out[at], out[at + 4] = part[3], part[2]
            elif w >> 24 & 15 == 4:
                out[at] = part[2]
    return out


def target(at, x):
    """Ziel eines Sprungbefehls, sonst None."""
    if x & 0x7C000000 == 0x14000000:
        return at + 4 * ((x & 0x3FFFFFF) - ((x & 0x2000000) << 1))
    if x & 0xFF000010 == 0x54000000 or x & 0x7E000000 == 0x34000000:
        return at + 4 * ((x >> 5 & 0x7FFFF) - ((x >> 23 & 1) << 19))
    return None


def stretch(spots, at):
    """Zusammenhängender eigener Code rund um eine Adresse."""
    first = last = at
    while first - 4 in spots:
        first -= 4
    while last + 4 in spots:
        last += 4
    return {a: spots[a] for a in range(first, last + 4, 4)}


def write(spots):
    """Feste Werte als Cheat, zwei Nachbarn passen in einen Befehl."""
    out, left = [], sorted(spots)
    while left:
        at = left.pop(0)
        if left and left[0] == at + 4:
            left.pop(0)
            out += [0x08000000 | at >> 32, at & 0xFFFFFFFF, spots[at + 4], spots[at]]
        else:
            out += [0x04000000 | at >> 32, at & 0xFFFFFFFF, spots[at]]
    return out


class Entry:
    """Ein Cheat aus einer Datei, needs = Grundlagen, ohne die er nicht läuft."""
    def __init__(self, name, base, words, kind=None):
        self.name, self.base, self.words, self.kind = name, base, words, kind
        self.needs, self.extra, self.original, self.hidden = [], [], None, False


# Schreibt eigenen Code ins Spiel, dessen Adresse aus Register F und B kommt.
def writes_code(words):
    return any(op == 6 and part[0] & 0x0F0FFFF0 & ~0xF000000 == 0xF01B0 for _, op, part, _, _ in commands(words))


def supply(entries, others):
    """Cheats, die auf Registern anderer Einträge aufbauen, bekommen deren Rechenweg vorangestellt."""
    bases = [e for e in entries if e.base]
    plain = {id(e): (set(used(e.words)), borrowed(e.words), writes_code(e.words)) for e in entries + others}
    def source(place, e, register, code):
        for b in bases:
            if register in plain[id(b)][0]:
                return b, True
        def fits(o):
            sets, asks, writes = plain[id(o)]
            return o is not e and register in sets and register not in asks and (not code or writes or len(o.words) <= 4)
        near = entries[:place][::-1] + (entries[place:] if code else [])
        for o in near:
            if fits(o):
                return o, code
        for o in others:
            if (code or o.base) and fits(o):
                return o, True
        return None, False
    for place, e in enumerate(entries):
        missing = plain[id(e)][1]
        if e.base or not missing:
            continue
        heads = {}
        for register in sorted(missing):
            o, need = source(place, e, register, plain[id(e)][2])
            if o:
                heads.setdefault(id(o), (o, need, set()))[2].add(register)
        head = []
        for o, need, registers in heads.values():
            path = recipe(o.original, registers)
            head += resume(e.words, path, min(registers)) if len(registers) == 1 else path
            if need and not o.base:
                e.extra.append(o)
                o.hidden = True     # der Autor hat seine Grundlage nur nicht so genannt
        if head and len(head) + len(e.words) < MAX_WORDS:
            e.words = head + e.words


def resume(words, path, register):
    """Fehlt einem Cheat nur die erste Zeile seines Zeigerwegs, reicht genau diese Zeile."""
    follow = [part for _, op, part, _, _ in commands(words)][:2]
    if len(follow) < 2 or any(part[0] >> 28 != 5 or part[0] >> 12 & 15 != 1 for part in follow):
        return path
    steps = [part for _, _, part, _, _ in commands(path)]
    for i, part in enumerate(steps):
        if part[0] >> 28 == 5 and not part[0] >> 12 & 15 and part[0] >> 16 & 15 == register and steps[i + 1:i + 3] == follow:
            return part
    return path


def complete(entries, others=()):
    """Macht jeden Cheat einer Datei für sich vollständig. others = Einträge anderer Quellen zum selben Stand."""
    bases = [e for e in entries if e.base]
    given = {r for e in bases for r in used(e.words)}
    for e in entries:
        e.words = e.original = untangle(e.words, () if e.base else given)
    others = list(others)
    for e in others:
        if e.original is None:
            e.original = untangle(e.words)
    supply(entries, others)
    def effective(e):
        return any(op in (0, 6, 10) for _, op, *_ in commands(e.words))
    bases = [e for e in bases if effective(e)]
    spots = {id(e): patches(e.words) for e in entries}
    jumps = {}
    for e in entries:
        for at, x in spots[id(e)].items():
            if (to := target(at, x)) is not None and to not in spots[id(e)]:
                jumps.setdefault(to, []).append((e, at, x))
    made = {}
    def shared(values):
        key = tuple(sorted(values.items()))
        if key not in made:
            made[key] = Entry("Grundlage", True, write(values))
        return made[key]
    for place, e in enumerate(entries):
        if e.base:
            continue
        e.needs = bases + [o for o in e.extra if effective(o)]
        have = dict(spots[id(e)])
        for b in e.needs:
            have |= patches(b.original)
        # Sprung in Code, den nur ein anderer Cheat mitbringt
        todo = list(spots[id(e)].items())
        while todo:
            at, x = todo.pop()
            to = target(at, x)
            if to is None or to in have:
                continue
            owners = [(abs(place - n), n) for n, o in enumerate(entries) if o is not e and all(to + k in spots[id(o)] for k in (0, 4, 8))]
            if owners:
                found = {a: v for a, v in stretch(spots[id(entries[min(owners)[1]])], to).items() if a not in have}
                e.needs.append(shared(found))
                have |= found
                todo += found.items()
        # Eigener Code, den nur ein anderer Cheat anspringt
        own = {target(at, x) for at, x in have.items()}
        for to, users in jumps.items():
            if to in spots[id(e)] and to + 4 in spots[id(e)] and to + 8 in spots[id(e)] and not own & stretch(spots[id(e)], to).keys():
                hooks = {at: x for user, at, x in users if user is not e and at not in have}
                if len(hooks) == 1:
                    e.needs.append(shared(hooks))
    return entries


def fit(words):
    """Kürzt zu lange Cheats, wenn sie nur aus festen Werten bestehen."""
    if len(words) < MAX_WORDS or any(op or w[0] >> 20 & 0xF or w[0] >> 24 != 4 for _, op, w, _, _ in commands(words)):
        return words
    return write(patches(words))


def portions(words):
    """Teilt zu langen Code dort, wo etwas Neues beginnt. Ein Teil allein = nicht teilbar."""
    if len(words) < MAX_WORDS:
        return [list(words)]
    parts = [[]]
    for _, op, part, _, _ in commands(words):
        if op in (1, 2, 3, 8, 12):      # Bedingungen und Schleifen gehören zusammen
            return [list(words)]
        if op == 0 or op == 5 and not part[0] >> 12 & 15:
            parts.append([])
        parts[-1] += part
    out = [[]]
    for part in parts:
        if len(out[-1]) + len(part) >= MAX_WORDS:
            out.append([])
        out[-1] += part
    return [part for part in out if part]


def parts_of(need):
    """Eine Grundlage in Stücken, die Atmosphère annimmt, danach sind ihre Register wieder null."""
    words = need.original or need.words
    whole = clean(words)
    parts = [whole] if len(whole) <= MAX_WORDS else portions(words) + [whole[-1:]] * bool(used(words))
    return list(map(tuple, parts))


def clean(words):
    """Räumt am Ende die benutzten Register auf, damit der nächste Cheat bei null anfängt."""
    mask = sum(1 << r for r in used(words))
    return words + [0xC2300000 | mask] if mask else words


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


def merge(lists):
    """Fasst die Einträge aller Quellen zu einem Spielstand zusammen."""
    build, stats = {}, Counter()
    for entries in lists:
        fresh = not build
        others = [e for other in lists if other is not entries for e in other]
        for entry in complete(entries, others):
            if entry.base or entry.hidden:
                continue
            if (share := lost(entry.words)) >= 0.5 or not any(op in (0, 6, 10) or part[0] >> 24 == 0xC3 for _, op, part, _, _ in commands(entry.words)):
                stats["aussortiert: Grundlage fehlt" if share else "aussortiert: Ohne Wirkung"] += 1
                continue
            first, *rest = portions(fit(entry.words))
            code = tuple(clean(first))
            if len(code) > MAX_WORDS:
                stats["aussortiert: Zu lang"] += 1
                continue
            if code in build:
                stats["doppelt"] += 1
                continue
            if entry.kind == FOREIGN and not fresh:
                stats["weggelassen, Name nicht übersetzbar"] += 1
                continue
            needs = [part for need in entry.needs for part in parts_of(need)] + [tuple(clean(part)) for part in rest]
            if sum(map(len, needs)) + len(code) > MAX_PROGRAM or any(len(part) > MAX_WORDS for part in needs):
                stats["aussortiert: Zu lang"] += 1
                continue
            stats["mit Grundlage"] += bool(needs)
            build[code] = (entry.name, 0, entry.kind, needs)
    return build, stats


def collect(cache):
    builds, stock, games, stats = {}, defaultdict(list), {}, Counter()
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
            sections, entries = [], []
            for master, name, words in parse(read().decode("utf-8-sig", "replace")):
                if section := SECTION.match(name):
                    if section[1].lower() in ("start", "开始", "開始"):
                        sections.append(tidy(translate(section[2])))
                    elif sections:
                        sections.pop()
                    continue
                if not words:
                    continue
                base = master or bool(REQUIRED.search(name)) and not OPTIONAL.search(name)
                advert = NOISE.search(name) and len(words) <= 6
                stats["Werbung" if advert else "gelesen"] += 1
                try:
                    if None in words:
                        raise Broken("Unvollständig")
                    words = check(words)
                    if endless(words):
                        raise Broken("Endlose Schleife")
                except Broken as why:
                    stats[f"aussortiert: {why}"] += not advert
                    continue
                if advert and not base:
                    # Hinter manchem Vermerk steckt Code, den die Cheats darunter brauchen.
                    base = bool(patches(untangle(words)))
                    if not base and not used(words):
                        continue
                name = tidy(translate(name) if HAN.search(name) else name)
                kind = group(name)
                if sections and sections[-1] and not HAN.search(sections[-1]):
                    kind = cut(sections[-1], 40)
                entries.append(Entry(name if re.search(r"\w", name) else "Cheat", base, words, kind))
            stock[(int(match[1], 16), int(match[2], 16))].append(entries)
        if found < 500:
            raise SystemExit(f"{source}: nur {found} Dateien gefunden, die Quelle hat sich geändert")
        print(f"  {source:<8} {found} Dateien")
    with Pool() as pool:
        for key, (build, counted) in zip(stock, pool.imap(merge, stock.values(), 64)):
            if build:
                builds[key] = build
            stats.update(counted)
    return builds, games, stats


def block(build):
    """Ein Spielstand der Datenbank: Cheats nach Gruppen sortiert, Namen eindeutig.

    Vorn stehen die Grundlagen, ganz hinten steht für jeden Cheat, welche er braucht."""
    out, seen = [], Counter()
    bases = list(dict.fromkeys(need for *_, needs in build.values() for need in needs))
    where = {code: i for i, code in enumerate(bases)}
    own = list(dict.fromkeys(kind for _, _, kind, _ in build.values() if isinstance(kind, str)))[:200]
    groups = own + [n for i, n in enumerate(GROUP_NAMES) if any(kind == i for _, _, kind, _ in build.values()) and n not in own]
    def place(kind):
        kind = kind if isinstance(kind, str) else GROUP_NAMES[kind]
        return groups.index(kind) if kind in groups else 0
    rows = [(code, (f"Vela Grundlage {i + 1}", 2, None, ())) for code, i in where.items()]
    rows += sorted(build.items(), key=lambda item: place(item[1][2]))
    links = b""
    for code, (name, role, kind, needs) in rows:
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
        out.append(struct.pack("<BBBH", role, place(kind) if kind is not None else 0, len(raw), len(code)) + raw + struct.pack(f"<{len(code)}I", *code))
        wanted = sorted({where[need] for need in needs})
        links += struct.pack(f"<B{len(wanted)}H", len(wanted), *wanted)
    head = b"".join(struct.pack("<B", len(name.encode())) + name.encode() for name in groups)
    return struct.pack("<HB", len(out), len(groups)) + head + b"".join(out) + links


def database(builds, games):
    """Kopf, Spiele (nach Titel-ID), Stände (nach Titel- und Build-ID), Namen, gepackte Blöcke."""
    versions = {(int(g["id"], 16), int(b["id"], 16)): b["version"] or "" for g in games.values() for b in g["builds"]}
    blobs, entries, titles = [], [], defaultdict(int)
    offset = 0
    for (title, build_id), build in sorted(builds.items()):
        raw = block(build)
        packed = zlib.compress(raw, 9)
        version = re.sub(r"[^\w.]", "", versions.get((title, build_id), "")).encode()[:11]
        entries.append((title, build_id, offset, len(packed), len(raw), min(len(build), 65535), version))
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
    kinds = Counter(kind for build in builds.values() for _, _, kind, _ in build.values())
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
