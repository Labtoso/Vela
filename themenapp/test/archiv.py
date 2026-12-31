"""Baut ein kleines BFSAR nach der Formatbeschreibung, ohne Daten von Nintendo, und prüft das Ergebnis von Klang.cpp."""
import struct
import sys
import wave
from pathlib import Path

import numpy as np

NONE = 0xFFFFFFFF
ref = lambda kind, offset: struct.pack("<HxxI", kind, offset)


def pad(data, size=32):
    return data + bytes(-len(data) % size)


def container(magic, *sections):
    """Kopf und Abschnitte: (Kennung, Name, Inhalt)."""
    head, body = b"", b""
    start = (20 + 12 * len(sections) + 31) // 32 * 32
    for kind, name, content in sections:
        block = pad(content + bytes(-(len(content) + 8) % 32), 1)
        block = name + struct.pack("<I", len(block) + 8) + block
        head += struct.pack("<HxxII", kind, start + len(body), len(block))
        body += block
    return pad(magic + struct.pack("<HHIIHxx", 0xFEFF, start, 0x10000, start + len(body), len(sections)) + head) + body


def table(kind, entries):
    """Tabelle aus Verweisen, danach die Einträge."""
    out, body, start = struct.pack("<I", len(entries)), b"", 4 + 8 * len(entries)
    for entry in entries:
        if entry is None:
            out += ref(0, NONE)
        else:
            out += ref(kind, start + len(body))
            body += pad(entry, 4)
    return out + body


def linked(children):
    """Liste von Verweisen auf Tabellen, die gleich danach folgen."""
    out, body, start = b"", b"", 8 * len(children)
    for kind, content in children:
        out += ref(kind, start + len(body))
        body += pad(content, 4)
    return out + body


def adpcm(pcm):
    out = b""
    for i in range(0, len(pcm), 14):
        part = [int(x) for x in pcm[i:i + 14]]
        scale = next(s for s in range(16) if s == 15 or max(map(abs, part)) <= 7 << s)
        nibbles = [max(-8, min(7, round(x / (1 << scale)))) & 15 for x in part] + [0]
        out += bytes([scale]) + bytes(nibbles[j] << 4 | nibbles[j + 1] for j in range(0, len(part), 2))
    return out


def fwav(form, rate, pcm, channels=1, loop=0):
    raw = [(pcm >> 8).astype("<i1").tobytes(), pcm.astype("<i2").tobytes(), adpcm(pcm)][form]
    entries, size = [], len(pad(raw))
    for c in range(channels):
        entries.append(ref(0x1F00, 24 + c * size) + (ref(0x300, 16) + bytes(46) if form == 2 else ref(0, NONE)))
    info = struct.pack("<BBxxIIII", form, loop, rate, 0, len(pcm), 0) + table(0x7100, entries)
    return container(b"FWAV", (0x7000, b"INFO", info), (0x7001, b"DATA", bytes(24) + pad(raw) * channels))


def fwar(waves):
    out, body = struct.pack("<I", len(waves)), b""
    for w in waves:
        out += struct.pack("<HxxII", 0x1F00, 24 + len(body), len(w))
        body += pad(w)
    return container(b"FWAR", (0x6800, b"INFO", out), (0x6801, b"FILE", bytes(24) + body))


def fwsd(ids):
    waves = struct.pack("<I", len(ids)) + b"".join(struct.pack("<II", 5 << 24 | a, w) for a, w in ids)
    entries = []
    for i in range(len(ids)):
        notes = table(0x4902, [struct.pack("<II", i, 0)])
        tracks = table(0x4903, [bytes(8)])
        entries.append(ref(0x4901, 24) + ref(0x101, 28) + ref(0x101, 28 + len(tracks)) + bytes(4) + tracks + notes)
    return container(b"FWSD", (0x6800, b"INFO", linked([(0x100, waves), (0x101, table(0x4900, entries))])))


def fbnk(ids):
    """Ein Instrument je Welle: direkt, nach Bereich und nach Liste."""
    waves = struct.pack("<I", len(ids)) + b"".join(struct.pack("<II", 5 << 24 | a, w) for a, w in ids)
    tone = lambda i: ref(0x6000, 8) + ref(0x5902, 8) + struct.pack("<II", i, 0)
    entries = [ref(0x6000, 8) + ref(0x5901, 8) + tone(0),
               ref(0x6001, 8) + struct.pack("<BBxx", 60, 61) + ref(0x5901, 20) + ref(0x5901, 20 + len(tone(0))) + tone(0) + tone(1),
               ref(0x6002, 8) + struct.pack("<IBBxx", 2, 50, 127) + ref(0x5901, 24) + ref(0x5901, 24 + len(tone(0))) + tone(0) + tone(2)]
    return container(b"FBNK", (0x5800, b"INFO", linked([(0x100, waves), (0x101, table(0x5900, entries))])))


def fsar(names, sounds, banks, archives, groups, files):
    strings = struct.pack("<I", len(names))
    at, text = 4 + 12 * len(names), b""
    for n in names:
        strings += struct.pack("<HxxII", 0x1F01, at + len(text), len(n) + 1)
        text += n.encode() + b"\0"
    strg = linked([(0x2400, strings + text), (0x2401, struct.pack("<II", 0, 0))])
    body, rows = b"", []
    for data, inside in files:
        rows.append(ref(0x220C, 12) + bytes(4) + (struct.pack("<HxxII", 0x1F00, 24 + len(body), len(data)) if inside else struct.pack("<HxxII", 0xFFFF, NONE, NONE)))
        body += pad(data) if inside else b""
    info = linked([(0x2100, table(0x2200, sounds)), (0x2101, table(0x2206, banks)), (0x2102, table(0x2209, [])), (0x2103, table(0x2207, archives)),
                   (0x2104, table(0x2204, [])), (0x2105, table(0x2208, groups)), (0x2106, table(0x220A, rows))])
    return container(b"FSAR", (0x2000, b"STRG", strg), (0x2001, b"INFO", info), (0x2002, b"FILE", bytes(24) + body))


def tone(ms, rate, hz=900, level=0.3):
    t = np.arange(int(rate * ms / 1000)) / rate
    return (np.sin(2 * np.pi * hz * t) * np.exp(-t * 20) * level * 32767).astype(np.int16)


WAVES = [(2, 48000, tone(90, 48000), 1, 0), (1, 32000, tone(120, 32000), 2, 0), (0, 22050, tone(200, 22050), 1, 0),
         (2, 32000, tone(400, 32000, 700, .1), 2, 0), (1, 48000, tone(300, 48000), 1, 1), (2, 48000, tone(3500, 48000), 1, 0),
         (2, 44100, tone(70, 44100), 1, 0), (2, 48000, tone(100, 48000), 1, 0), (1, 48000, tone(80, 48000), 1, 0), (2, 48000, tone(120, 48000) * 0, 1, 0)]
NAMES = ["SeBtnFocus", "SeFooterDecideFinish", "SeKeyError", "SeBtnDecide", "BgmLoop", "SeUnlockLong", "SeSeqDirect", "SeSeqNaviFocus", "SeSeqDialogOpen", "SeSilentBtn"]
# Die Symbole unten: Name, Welle, Ton danach. Beim Wechsel teilen sich alle Symbole eine Welle.
ICON_WAVES = [(2, 48000, tone(ms, 48000, hz), 1, 0) for ms, hz in ((80, 700), (500, 600), (300, 500), (520, 650), (310, 550), (540, 620), (320, 520), (450, 480), (600, 560), (400, 640), (110, 460))]
ICONS = [("SeNewsBtnFocus", 0, "neuigkeiten_kurz"), ("SeAppletBtnFocus", 0, "symbol"), ("SeAlbumBtnFocus", 0, "album_kurz"),
         ("SeShopBtnFocus", 0, "shop_kurz"), ("SeNsoBtnFocus", 0, "symbol"), ("StartupShop", 1, "shop"), ("EntShop", 2, "shop"),
         ("StartupAlbum", 3, "album"), ("EntAlbum", 4, "album"), ("StartupSet", 5, "einstellungen"), ("EntSet", 6, "einstellungen"),
         ("StartupSleep", 7, "standby"), ("SeFlcIconDecide", 8, "start"), ("SeGameIconDecide", 8, "start"),
         ("StartupMenu_Game", 9, "heim"), ("StartupMenu_Applet", 9, "heim"), ("SeFooterDecideBack", 10, "zurueck")]


def build():
    first, second = fwar([fwav(*w) for w in WAVES[:6] + WAVES[9:] + ICON_WAVES]), fwar([fwav(*w) for w in WAVES[6:9]])
    starts = [0, 6, 28]
    code = b"\x81\x00\x3c\x7f\x10\xff"                                       # Programm 0, eine Note
    code += b"\xfe\x00\x03\x88\x01\x00\x00\x12\x89\x00\x00\x19"               # zweite Spur ab 18, Sprung nach 25
    code += b"\x81\x01\x3d\x7f\x81\x00\xff" + b"\x80\x05\xff"                  # Programm 1, Note 61
    code += b"\x8a\x00\x00\x21\xff" + b"\x81\x02\x3c\x7f\x10\xfd"               # Aufruf nach 33, Programm 2
    fseq = container(b"FSEQ", (0x5000, b"DATA", code))
    group = first
    row = struct.pack("<I", 0) + ref(0x1F00, 24) + struct.pack("<I", len(group))
    fgrp = container(b"FGRP", (0x7800, b"INFO", table(0x7900, [row])), (0x7801, b"FILE", bytes(24) + group))
    files = [(first, True), (second, True), (fwsd([(0, i) for i in range(7)] + [(0, 7 + w) for _, w, _ in ICONS]), True), (fbnk([(1, 0), (1, 1), (1, 2)]), True), (fseq, True), (fgrp, True)]

    def sound(i, kind, file, detail):
        return struct.pack("<IIBBxx", file, 4 << 24, 96, 0) + ref(kind, 28) + struct.pack("<II", 1, i) + detail
    wave_sound = lambda i, n: sound(i, 0x2202, 2, struct.pack("<III", n, 1, 0))
    seq_sound = lambda i, at: sound(i, 0x2203, 4, ref(0x100, 20) + struct.pack("<III", 1, 1, at) + struct.pack("<II", 1, 3 << 24))
    sounds = [wave_sound(i, i) for i in range(6)] + [seq_sound(6 + i, at) for i, at in enumerate(starts)] + [wave_sound(9 + i, 6 + i) for i in range(1 + len(ICONS))]
    plain = lambda file: struct.pack("<III", file, 0, 0)
    return fsar(NAMES + [name for name, _, _ in ICONS], sounds, [struct.pack("<I", 3) + ref(0, NONE) + bytes(4)], [plain(0), plain(1)], [struct.pack("<II", 5, 0)], files)


def fwavs(data):
    at = data.find(b"FWAV")
    while at >= 0:
        yield at
        at = data.find(b"FWAV", at + 4)


def decode(data, base):
    """Eigener Leser, unabhängig von Klang.cpp. Gibt Töne, Rate und die veränderbaren Bereiche zurück."""
    info, samples = (base + struct.unpack_from("<I", data, base + 24 + 12 * i)[0] for i in range(2))
    form, _, rate, _, count = struct.unpack_from("<BBxxIII", data, info + 8)
    channels, start = struct.unpack_from("<I", data, info + 28)[0], info + 28
    out, free = [], []
    size = [count, count * 2, count // 14 * 8 + (1 + (count % 14 + 1) // 2 if count % 14 else 0)][form]
    for c in range(channels):
        entry = start + struct.unpack_from("<I", data, start + 8 + 8 * c)[0]
        at = samples + 8 + struct.unpack_from("<I", data, entry + 4)[0]
        free.append((at, size))
        if form < 2:
            out.append(np.frombuffer(data, ["<i1", "<i2"][form], count, at) / [128, 32768][form])
            continue
        coefs = entry + struct.unpack_from("<I", data, entry + 12)[0]
        free.append((coefs, 38))
        table_, one, two, pcm = struct.unpack_from("<16h", data, coefs), 0, 0, []
        for i in range(count):
            head, pair = data[at + i // 14 * 8], data[at + i // 14 * 8 + 1 + i % 14 // 2]
            n = pair & 15 if i % 2 else pair >> 4
            n, k = n - 16 if n > 7 else n, head >> 4
            one, two = max(-32768, min(32767, (n * (1 << (head & 15)) * 2048 + 1024 + table_[2 * k] * one + table_[2 * k + 1] * two) >> 11)), one
            pcm.append(one)
        out.append(np.array(pcm) / 32768)
    return out, rate, free


def players(data):
    """Je Klang des Archivs die Stelle, an der sein Eintrag steht, und die Welle, die er spielt."""
    u32 = lambda at: struct.unpack_from("<I", data, at)[0]
    info, files = u32(36) + 8, u32(48) + 8
    list_, rows = info + u32(info + 4), info + u32(info + 52)
    inside = lambda file: files + u32(rows + u32(rows + 8 + 8 * file) + 12 + 4)
    wsd, war = inside(2), inside(0)
    base = wsd + u32(wsd + 24) + 8
    ids, entries, waves = base + u32(base + 4), base + u32(base + 12), war + u32(war + 24) + 8
    out = {}
    for number, (name, _, _) in enumerate(ICONS, len(NAMES)):
        sound = list_ + u32(list_ + 8 + 8 * number)
        place = sound + u32(sound + 16)
        entry = entries + u32(entries + 8 + 8 * u32(place))
        notes = entry + u32(entry + 20)
        index = u32(ids + 8 + 8 * u32(notes + u32(notes + 8)))
        out[name] = place, war + u32(war + 36) + 8 + u32(waves + 8 + 12 * index)
    return out


def compare(old, new, tones):
    """Welche Welle klingt jetzt wie welcher Ton? Außerhalb der Klangdaten darf sich kein Byte ändern."""
    assert len(old) == len(new)
    changed = np.frombuffer(old, "u1") != np.frombuffer(new, "u1")
    for place, _ in players(old).values():
        changed[place:place + 4] = False
    result = {}
    for at in fwavs(old):
        before, rate, free = decode(old, at)
        after, _, _ = decode(new, at)
        for start, size in free:
            changed[start:start + size] = False
        if all(np.array_equal(a, b) for a, b in zip(before, after)):
            result[at] = "-"
            continue
        assert all(np.array_equal(after[0], other) for other in after)
        best = ("?", 0)
        for name, source in tones.items():
            # Am Ende der Welle blendet Klang.cpp aus, dort weicht der Ton ab.
            # Nach dem Ende eines kurzen Tons muss Stille kommen, sonst gälte ein längerer mit gleichem Anfang als gleich.
            count = min(int(len(after[0]) * .85), int(rate * .1))
            want = np.interp(np.arange(count) * 48000 / rate, np.arange(len(source)), source, right=0)
            match = float(np.dot(want, after[0][:count]) / (np.linalg.norm(want) * np.linalg.norm(after[0][:count]) + 1e-9))
            best = max(best, (name, match), key=lambda x: x[1])
        result[at] = f"{best[0]} {best[1]:.3f}"
    assert not changed.any(), f"{changed.sum()} fremde Bytes geändert"
    return result


if __name__ == "__main__":
    if sys.argv[1] == "bauen":
        Path(sys.argv[2]).write_bytes(build())
    else:
        tones = {}
        for path in sorted(Path(sys.argv[4]).glob("*.wav")):
            with wave.open(str(path)) as file:
                tones[path.stem] = np.frombuffer(file.readframes(file.getnframes()), "<i2") / 32768
        old, new = (Path(path).read_bytes() for path in sys.argv[2:4])
        found = compare(old, new, tones)
        waves = list(found.values())
        first = ["fokus", "zurueck", "rand", "wahl", "-", "-", "-"]
        icons = len(ICON_WAVES)
        assert waves[:7 + icons] == waves[10 + icons:], "die Kopie in der Gruppe klingt anders"
        checks = [*zip(first, waves), *zip(["fokus", "seite", "auf"], waves[7 + icons:])]
        checks += [(want, found[players(new)[name][1]]) for name, _, want in ICONS]
        for want, got in checks:
            print(want, "<-", got)
            name, _, match = got.partition(" ")
            assert name == want and (want == "-" or float(match) > 0.97), f"erwartet {want}, gefunden {got}"
        print("Klang.cpp: in Ordnung")
