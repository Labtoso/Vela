"""Bewegte Startseiten: rechnet die Bilder eines Themes und packt sie für nyx/motion.c."""
import struct

import numpy as np
from PIL import Image

MAGIC = 0x564F4D56
TURNED = 0x4E525456  # wie MAGIC, aber die Zeilen laufen wie auf dem hochkant verbauten Bildschirm
JOIN = 4  # kürzere Lücken zwischen zwei Stücken werden mitgespeichert


def _palette(samples, keep, count):
    """Bis zu 256 Farben aus den Bildpunkten, die sich ändern. keep bleibt bitgenau."""
    pixels = np.concatenate(samples)
    if len(pixels) > 1 << 20:
        pixels = pixels[::len(pixels) >> 20]
    side = int(len(pixels) ** 0.5) + 1
    pixels = np.resize(pixels, (side * side, 3)).reshape(side, side, 3)
    colors = Image.fromarray(pixels, "RGB").quantize(count - len(keep), Image.Quantize.MEDIANCUT, kmeans=1).getpalette()
    colors = np.array(colors, np.uint8).reshape(-1, 3)[:count - len(keep)]
    colors = np.concatenate((np.array(keep, np.uint8), colors))
    return np.concatenate((colors, np.zeros((256 - len(colors), 3), np.uint8)))


def _lookup(palette):
    """Nächste Farbe für jede Kombination aus sechs Bit je Kanal."""
    axis = np.arange(64) * 255 / 63
    cube = np.stack(np.meshgrid(axis, axis, axis, indexing="ij"), -1).reshape(-1, 3).astype(np.float32)
    table = palette.astype(np.float32)
    out = np.empty(len(cube), np.uint8)
    for i in range(0, len(cube), 8192):
        part = cube[i:i + 8192]
        out[i:i + 8192] = ((part[:, None] - table[None]) ** 2 @ np.array([3, 5, 2], np.float32)).argmin(1)
    return out


def _delta(before, now, fixed):
    """Zeilen mit den geänderten Stücken, Aufbau siehe nyx/motion.c."""
    height, width = now.shape
    changed = np.zeros((height, width + 2), np.int8)
    changed[:, 1:-1] = before != now
    edges = np.diff(changed, axis=1)
    line, start = np.nonzero(edges == 1)
    _, stop = np.nonzero(edges == -1)
    if not len(line):
        return struct.pack("<H", 0xFFFF)
    apart = np.ones(len(line), bool)
    # In einer mitgespeicherten Lücke darf nichts liegen, was stillsteht. fixed zählt solche Punkte je Zeile auf.
    apart[1:] = (line[1:] != line[:-1]) | (start[1:] - stop[:-1] > JOIN)
    apart[1:] |= fixed[line[1:], start[1:]] != fixed[line[:-1], stop[:-1]]
    first = np.nonzero(apart)[0]
    last = np.append(first[1:], len(line)) - 1
    line, start, stop = line[first].tolist(), start[first].tolist(), stop[last].tolist()

    raw, out, rows = now.tobytes(), [], {}
    for y in line:
        rows[y] = rows.get(y, 0) + 1
    seen = -1
    for y, a, b in zip(line, start, stop):
        if y != seen:
            out.append(struct.pack("<HH", y, rows[y]))
            seen = y
        out.append(struct.pack("<HH", a, b - a))
        out.append(raw[y * width + a:y * width + b])
        if b - a & 1:
            out.append(b"\0")
    out.append(struct.pack("<H", 0xFFFF))
    return b"".join(out)


def pack(draw, count, keep=(), colors=256, period=33, turned=False):
    """draw(n) zeichnet Bild n. Gibt das erste Bild und die Datei mit allen Übergängen zurück.

    turned legt die Bilder gedreht ab, dann liegen ihre Zeilen im Bildspeicher am Stück.
    """
    first = np.asarray(draw(0).convert("RGB"))
    keep = list(dict.fromkeys(tuple(c) for c in keep))
    samples = []
    for n in range(1, count, max(count // 12, 1)):
        picture = np.asarray(draw(n).convert("RGB"))
        changed = (picture != first).any(2)
        samples += [picture[changed], first[changed]]
    palette = _palette(samples, keep, colors)
    table = _lookup(palette)

    moving, indexed = np.zeros(first.shape[:2], bool), []
    for n in range(count):
        picture = np.asarray(draw(n).convert("RGB")) if n else first
        moving |= (picture != first).any(2)
        # Auf sechs Bit gerundet nachschlagen, die wichtigen Farben genau treffen.
        small = (picture.astype(np.uint16) * 63 + 127) // 255
        index = table[(small[..., 0].astype(np.int32) << 12) | (small[..., 1] << 6) | small[..., 2]]
        for i, color in enumerate(keep):
            index[(picture == color).all(2)] = i
        indexed.append(index)
    for index in indexed:
        index[~moving] = 0

    home = first.copy()
    home[moving] = palette[indexed[0][moving]]
    still = ~moving
    if turned:
        indexed, still = [np.ascontiguousarray(index.T[::-1]) for index in indexed], still.T[::-1]
    fixed = np.pad(np.cumsum(still, axis=1), ((0, 0), (1, 0)))
    parts = [_delta(indexed[i - 1], indexed[i], fixed) for i in range(count)]
    head = 16 + 1024 + 4 * len(parts)
    starts, at = [], head
    for part in parts:
        starts.append(at)
        at += len(part)
    shades = [0xFF000000 | int(r) << 16 | int(g) << 8 | int(b) for r, g, b in palette]
    data = struct.pack("<4I256I", TURNED if turned else MAGIC, len(parts), at, period, *shades) + struct.pack(f"<{len(starts)}I", *starts) + b"".join(parts)

    return Image.fromarray(home, "RGB"), data


def unpack(home, data):
    """Spielt die Datei wie nyx/motion.c ab, zum Prüfen."""
    magic, count = struct.unpack_from("<2I", data)
    colors = np.frombuffer(data, "<u4", 256, 16)
    palette = np.stack((colors >> 16 & 255, colors >> 8 & 255, colors & 255), 1).astype(np.uint8)
    picture = np.asarray(home).copy()
    if magic == TURNED:
        picture = np.ascontiguousarray(picture.swapaxes(0, 1)[::-1])
    for n in [*range(1, count), 0]:
        at, changed = struct.unpack_from("<I", data, 16 + 1024 + 4 * n)[0], 0
        while (y := struct.unpack_from("<H", data, at)[0]) != 0xFFFF:
            spans = struct.unpack_from("<H", data, at + 2)[0]
            at += 4
            for _ in range(spans):
                x, length = struct.unpack_from("<HH", data, at)
                picture[y, x:x + length] = palette[np.frombuffer(data, np.uint8, length, at + 4)]
                at += 4 + (length + 1 & ~1)
                changed += length
        yield (np.ascontiguousarray(picture[::-1].swapaxes(0, 1)) if magic == TURNED else picture), changed


# ---------------------------------------------------------------- Ultrahand

def _blocks(picture):
    """Blöcke zu 4 x 4 Punkten im Format UAW1: zwei Farben, dazwischen zwei Stufen, zwei Bit je Punkt."""
    height, width = picture.shape[:2]
    grid = picture.reshape(height // 4, 4, width // 4, 4, 3).swapaxes(1, 2).reshape(-1, 16, 3).astype(np.int32)
    light = grid @ np.array([3, 5, 2])
    rows = np.arange(len(grid))
    low, high = grid[rows, light.argmin(1)], grid[rows, light.argmax(1)]
    steps = np.stack((low, high, (2 * low + high) // 3, (low + 2 * high) // 3), 1)
    index = ((grid[:, :, None] - steps[:, None]) ** 2).sum(3).argmin(2).astype(np.uint32)
    bits = (index << (2 * np.arange(16, dtype=np.uint32))).sum(1, dtype=np.uint32)
    return np.concatenate((low.astype(np.uint8), high.astype(np.uint8), bits.astype("<u4").view(np.uint8).reshape(-1, 4)), 1)


def wallpaper(draw, count, rate):
    """Bewegter Hintergrund für Ultrahand, 448 x 720. Jedes Bild enthält nur die Blöcke, die sich ändern."""
    records, last = [], None
    for n in range(count):
        now = _blocks(np.asarray(draw(n).convert("RGB")))
        if last is None:
            body = b"\1" + now.tobytes()
        else:
            changed = np.flatnonzero((now != last).any(1))
            if len(changed):
                cuts = np.flatnonzero(np.diff(changed) > 1) + 1
                begin, end = changed[np.append(0, cuts)], changed[np.append(cuts, len(changed)) - 1] + 1
                skip = begin - np.append(0, end[:-1])
                runs = np.stack((skip, end - begin), 1).astype("<u2")
                bits = np.zeros(len(now), np.uint8)
                bits[changed] = 1
                short, wide = struct.pack("<H", len(runs)) + runs.tobytes(), np.packbits(bits, bitorder="little").tobytes()
                body = (b"\3\0\0" + short if len(short) < len(wide) else b"\2\0\0" + wide) + now[changed].tobytes()
            else:
                body = b"\0"
        records.append(struct.pack("<I", len(body)) + body)
        last = now
    return struct.pack("<4sHHHHIII8x", b"UAW1", 448, 720, rate, 1, count, max(map(len, records)) - 4, 32) + b"".join(records)
