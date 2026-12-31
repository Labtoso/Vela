"""Der Hintergrund im HOME-Menü bewegt sich wie die Startseite von hekate.

Das HOME-Menü kennt keine Videos. Jedes Bild entsteht deshalb aus einzelnen Flächen, die alle aus einem
Bogen ausgeschnitten sind und eigene Bewegungen haben. So läuft es in voller Bildrate. Die App Vela Themes
baut die Flächen auf der Konsole in die Anordnung ein (themenapp/quelle/Leben.cpp).
"""
import json
import math
import random

import numpy as np
from PIL import Image, ImageDraw

import design
import motive
from leinwand import Canvas, mix, rgb

SHEET = 1024
LENGTH = 64000  # so viele Bilder läuft die Animation, mehr fasst das Format nicht. Eine echte Schleife lässt das HOME-Menü nicht zu
MEMORY = 600_000  # so viele Bytes Speicher bekommen Bogen und Bewegungen zusammen, „Statisch“ belegt 680 KB. Mit 690 KB lief das HOME-Menü, mit 830 KB stürzte es ab
PANES = 30  # und höchstens so viele gezeichnete Flächen. Beide Abstürze hatten 107 bis 209 und lagen in Nintendos Animationsteil
TOLERANCE = 1.5  # Faktor auf die Abweichung in Bildpunkten, die unten bei jeder Bewegung steht
X, Y, TURN, WIDE, HIGH, ALPHA = "x", "y", "r", "w", "h", "a"
TARGETS = {X: 0, Y: 1, TURN: 5, WIDE: 6, HIGH: 7, ALPHA: 16}


# ---------------------------------------------------------------- Bogen

class Sheet:
    """Weiße Formen, bei denen nur die Deckkraft zählt, und farbige Bilder. Jede Zelle hat rundum einen leeren Rand."""

    def __init__(self):
        self.mask = Image.new("L", (SHEET, SHEET))
        self.tone, self.colored = Image.new("RGB", (SHEET, SHEET), (255, 255, 255)), set()
        self.cells, self.x, self.y, self.row = {}, 0, 0, 0
        self.put("voll", 24, lambda d, s: d.rectangle((0, 0, s, s), fill=255), inset=8)

    def put(self, name, size, draw, inset=0, high=None):
        high = high or size
        if self.x + size > SHEET:
            self.x, self.y, self.row = 0, self.y + self.row, 0
        if self.y + high > SHEET:
            raise ValueError("Der Bogen ist voll")
        big = Image.new("L", (size * 4, high * 4))
        draw(ImageDraw.Draw(big), size * 4)
        self.mask.paste(big.resize((size, high), Image.LANCZOS), (self.x, self.y))
        self.cells[name] = [v / SHEET for v in (self.x + inset, self.y + inset, self.x + size - inset, self.y + high - inset)]
        self.x, self.row = self.x + size, max(self.row, high)

    def at(self, x, y):
        """Die nächste Zelle beginnt hier."""
        self.x, self.y, self.row = x, y, 0

    def array(self, name, field, size, high=None):
        """Wie put, aber aus einer Funktion von (x, y) in 0 bis 1, Abstand zum Rand in Bildpunkten."""
        high = high or size
        self.put(name, size, lambda d, s: None, high=high)
        u0, v0 = (round(v * SHEET) for v in self.cells[name][:2])
        y, x = np.mgrid[0:high * 4, 0:size * 4].astype(np.float32)
        cover = np.clip(field((x + 0.5) / 4, (y + 0.5) / 4) * 4 + 0.5, 0, 1)
        cover = cover.reshape(high, 4, size, 4).mean((1, 3))
        self.mask.paste(Image.fromarray(np.rint(cover * 255).astype(np.uint8), "L"), (u0, v0))

    def picture(self, name, colors, mask, inset=0):
        """Ein farbiges Bild. colors reicht unter den Rand der Maske, sonst entstehen helle Säume."""
        self.put(name, colors.width, lambda d, s: None, high=colors.height)
        at = tuple(round(v * SHEET) for v in self.cells[name][:2])
        self.tone.paste(colors, at)
        self.mask.paste(mask, at)
        self.colored.add(name)
        left, top, right, low = self.cells[name]
        self.cells[name] = [left + inset / SHEET, top, right - inset / SHEET, low]

    def sizes(self, name, field, *sizes):
        """Dieselbe Form in mehreren Größen, field rechnet mit 256. Ohne Zwischenstufen flimmern kleine Flächen."""
        for size in sizes:
            z = 256 / size
            self.array(f"{name}{size}", lambda x, y: field(x * z, y * z, z) / z, size)

    def pick(self, name, width):
        """Die kleinste Größe der Form, die für diese Breite reicht."""
        own = sorted(int(cell[len(name):]) for cell in self.cells if cell.startswith(name) and cell[len(name):].isdigit())
        return f"{name}{next((size for size in own if size >= width * 0.9), own[-1])}"

    def used(self):
        """Breite und Höhe des benutzten Teils."""
        _, _, right, low = self.mask.getbbox()
        return min(math.ceil((right + 1) / 64) * 64, SHEET), min(math.ceil((low + 1) / 16) * 16, SHEET)

    def bytes(self):
        """Speicher auf der Konsole, DXT5 braucht ein Byte je Bildpunkt. Sie teilt die Höhe in Blöcke, bis 256 sind sie kleiner."""
        wide, high = self.used()
        block = next(size for size in (32, 64, 128, 256, 512) if size >= min(high, 512))
        return wide * math.ceil(high / block) * block

    def image(self):
        size = self.used()
        out = self.tone.crop((0, 0, *size)).convert("RGBA")
        out.putalpha(self.mask.crop((0, 0, *size)))
        return out

    def place(self, name):
        """Lage einer Zelle im Bild aus image(), 0 bis 1."""
        size = self.used()
        return [round(v * SHEET / size[i % 2], 6) for i, v in enumerate(self.cells[name])]


# ---------------------------------------------------------------- Bewegungen

def fit(value, loop, tolerance, most=24):
    """Stützstellen (Bild, Wert, Steigung je Bild) einer Funktion von 0 bis 1, so wenige wie möglich."""
    tolerance *= TOLERANCE
    probe = np.array([value(i / 96) for i in range(97)])
    if np.ptp(probe) < tolerance:
        return float(probe.mean())
    for n in (2, 3, 4, 5, 6, 8, 10, 12, 16, 20, most):
        keys = []
        for i in range(n + 1):
            f = i / n
            keys.append((f * loop, float(value(f)), float(value(f + 5e-4) - value(f - 5e-4)) / (1e-3 * loop)))
        if max(abs(at(keys, i / 96 * loop) - probe[i]) for i in range(97)) < tolerance:
            break
    return keys


def at(track, frame):
    """Wert einer Spur, wie ihn die Konsole berechnet."""
    if not isinstance(track, (list, tuple)):
        return track
    if frame <= track[0][0]:
        return track[0][1]
    for (f0, v0, s0), (f1, v1, s1) in zip(track, track[1:]):
        if f0 <= frame < f1:
            d, p = f1 - f0, (frame - f0) / (f1 - f0)
            return v0 + (v0 - v1) * (2 * p - 3) * p * p + d * (p - 1) * (s0 * (p - 1) + s1 * p) * p
    return track[-1][1]


class Scene:
    def __init__(self, back, loop):
        self.back, self.loop, self.parts, self.sheet = rgb(back), loop, [], Sheet()

    def add(self, cell, w, h, color=0xFFFFFF, x=0, y=0, r=0, wide=1, high=1, alpha=255, parent=None, origin=(0, 0)):
        """x und y wie auf dem Bildschirm, 0/0 ist die Mitte. cell=None: unsichtbarer Träger für andere."""
        def flip(track):
            return [(f, -v, -s) for f, v, s in track] if isinstance(track, list) else -track

        self.parts.append({"cell": cell, "size": (w, h), "color": rgb(color), "parent": parent, "origin": origin,
                           X: x, Y: flip(y), TURN: flip(r), WIDE: wide, HIGH: high, ALPHA: alpha})
        return len(self.parts) - 1

    def keys(self):
        """Stützstellen je Runde. Gleiche Bewegungen liegen nur einmal in der Datei."""
        return sum(len(track) - 1 for track in {tuple(part[k]) for part in self.parts for k in TARGETS if isinstance(part[k], list)})

    def data(self):
        if sum(1 for part in self.parts if part["cell"]) > PANES:
            raise ValueError("Zu viele Flächen für das HOME-Menü")
        rows = []
        for part in self.parts:
            row = {"p": -1 if part["parent"] is None else part["parent"], "s": part["size"], "o": part["origin"],
                   "c": "FF{2:02X}{1:02X}{0:02X}".format(*part["color"])}
            if part["cell"]:
                row["u"] = self.sheet.place(part["cell"])
            row["t"] = {str(TARGETS[k]): [[round(f, 2), round(v, 4), round(s, 7)] for f, v, s in part[k]] if isinstance(part[k], list)
                        else round(part[k], 4) for k in TARGETS}
            rows.append(row)
        rounds = math.ceil(LENGTH / self.loop)
        if rounds * self.keys() * 12 + self.sheet.bytes() > MEMORY:
            raise ValueError(f"Zu viel Speicher für das HOME-Menü: Bogen {self.sheet.bytes()}, Bewegungen {rounds * self.keys() * 12}")
        return json.dumps({"back": "FF{2:02X}{1:02X}{0:02X}".format(*self.back), "white": self.sheet.place("voll"),
                           "loop": self.loop, "rounds": rounds, "parts": rows}, separators=(",", ":"))

    def draw(self, k):
        """Das Bild an einer Stelle des Ablaufs, zum Ansehen und als stehender Hintergrund."""
        frame = k % 1 * self.loop
        out, sheet, places = Image.new("RGB", (1280, 720), self.back), self.sheet.mask, []
        for part in self.parts:
            x, y, r, sx, sy, a = (at(part[key], frame) for key in (X, Y, TURN, WIDE, HIGH, ALPHA))
            cos, sin = math.cos(math.radians(r)), math.sin(math.radians(r))
            own = np.array([[cos * sx, -sin * sy, x], [sin * sx, cos * sy, y], [0, 0, 1]])
            if part["parent"] is not None:
                own = places[part["parent"]] @ own
            places.append(own)
            if not part["cell"] or a < 1:
                continue
            w, h = part["size"]
            left = {0: -w / 2, 1: 0, 2: -w}[part["origin"][0]]
            top = {0: h / 2, 1: 0, 2: h}[part["origin"][1]]
            u0, v0, u1, v1 = (v * SHEET for v in self.sheet.cells[part["cell"]])
            # Bogen -> Fläche -> Bildschirm, für PIL umgekehrt.
            cell = np.array([[w / (u1 - u0), 0, left], [0, -h / (v1 - v0), top], [0, 0, 1]])
            if u1 < u0 or v1 < v0:  # gespiegelt
                cell = cell @ np.array([[1, 0, min(u1 - u0, 0)], [0, 1, min(v1 - v0, 0)], [0, 0, 1]])
                u0, v0, u1, v1 = min(u0, u1), min(v0, v1), max(u0, u1), max(v0, v1)
            screen = np.array([[1, 0, 640], [0, -1, 360], [0, 0, 1]])
            whole = screen @ own @ cell
            corners = whole @ np.array([[0, u1 - u0, 0, u1 - u0], [0, 0, v1 - v0, v1 - v0], [1, 1, 1, 1]])
            x0, y0 = np.floor(corners[:2].min(1)).astype(int) - 1
            x1, y1 = np.ceil(corners[:2].max(1)).astype(int) + 1
            x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, 1280), min(y1, 720)
            if x0 >= x1 or y0 >= y1 or abs(np.linalg.det(whole[:2, :2])) < 1e-7:
                continue
            back = np.linalg.inv(whole) @ np.array([[1, 0, x0], [0, 1, y0], [0, 0, 1]])
            piece = sheet.crop([round(v) for v in (u0, v0, u1, v1)])
            mask = piece.transform((x1 - x0, y1 - y0), Image.AFFINE, back[:2].flatten().tolist(), Image.BILINEAR)
            if a < 254:
                mask = mask.point(lambda v: round(v * a / 255))
            tone = part["color"]
            if part["cell"] in self.sheet.colored:
                tone = self.sheet.tone.crop([round(v) for v in (u0, v0, u1, v1)]).transform(
                    (x1 - x0, y1 - y0), Image.AFFINE, back[:2].flatten().tolist(), Image.BILINEAR)
            out.paste(tone, (x0, y0, x1, y1), mask)
        return out


# ---------------------------------------------------------------- Themes

def paint(size, scale, back, draw):
    """Farben und Maske eines Bildes. draw bekommt für beide dieselbe Zeichenfunktion mit Farbe oder None."""
    colors, mask = Image.new("RGB", [v * 4 for v in size], tuple(back)), Image.new("L", [v * 4 for v in size])
    for image, solid in ((colors, None), (mask, 255)):
        draw(ImageDraw.Draw(image), scale * 4, lambda color, solid=solid: solid if solid is not None else tuple(color))
    return colors.resize(size, Image.LANCZOS), mask.resize(size, Image.LANCZOS)


def vela(t):
    """Das Logo als räumliches Gebilde: Es schwenkt um den Kern, Licht läuft vom Kern nach außen.

    Alles liegt auf senkrechten Streifen, die wie ein gefaltetes Band schwenken. So führen wenige Bewegungen das
    ganze Bild. Die großen Sterne sind eigene Flächen, die der Faltung entgegenwirken und rund bleiben.
    """
    s = Scene(t.bg, 840)
    s.sheet.array("kreis", lambda x, y: 45 - np.hypot(x - 48, y - 48), 96)
    light, unit, tilt, fine = 0.66, 2.35, math.radians(-27), 1.4
    core, near, far, wire = (mix(0, v, light) for v in (design.CORE, design.EMBER, design.CLAY, design.WIRE))
    # Die Schnitte liegen dort, wo sie die wenigsten kleinen Sterne treffen.
    crossed = lambda cut: sum(abs(px - cut) < size + 2 for px, _, size in design.STARS if size < 6.2)
    cuts = [-302, *(min(range(v - 24, v + 25), key=lambda c: (crossed(c), abs(c - v))) for v in (-200, -100, 0, 100, 200)), 302]

    def color(px):
        return mix(near, far, min(max((abs(px) / 300 - 0.25) / 0.7, 0), 1))

    def strip(px):
        return next(i for i, cut in enumerate(cuts[1:]) if px <= cut or i == len(cuts) - 2)

    def baked(px, size):
        return size < 6.2 and not any(abs(px - cut) < size + 2 for cut in cuts)

    def drawing(d, z, tone):
        def at_(px, py):
            return (px + 306) * z, (80 - py) * z

        for a, b in design.LINKS:
            d.line([at_(*design.STARS[a][:2]), at_(*design.STARS[b][:2])], fill=tone(wire), width=round(1.9 * z))
        for px, py, size in design.STARS:
            # Um jeden Stern bleibt die Linie frei.
            (x, y), r = at_(px, py), (size + 4) * z
            if d.im.mode == "L":
                d.ellipse((x - r, y - r, x + r, y + r), fill=0)
            if baked(px, size):
                r = size * z
                d.ellipse((x - r, y - r, x + r, y + r), fill=tone(color(px)))

    whole = paint((round(612 * fine), round(160 * fine)), fine, wire, drawing)
    for i, (a, b) in enumerate(zip(cuts, cuts[1:])):
        box = (round((a + 306) * fine) - 3, 0, round((b + 306) * fine) + 3, whole[0].height)
        s.sheet.picture(f"streifen{i}", whole[0].crop(box), whole[1].crop(box), inset=2)

    bends = [36 * math.sin(x * 0.0145 + 0.6) for x in cuts]
    bends = [v - np.interp(0, cuts, bends) for v in bends]

    def place(px, py, k):
        swing, deep = 0.38 * math.sin(2 * math.pi * k), float(np.interp(px, cuts, bends))
        depth = 1 + (deep * math.cos(swing) - px * math.sin(swing)) / 3000
        return (px * math.cos(swing) + deep * math.sin(swing)) * depth * unit, py * depth * unit, depth

    # Alles liegt auf einem Träger, der die Neigung hat.
    base = s.add(None, 1, 1, y=10, r=math.degrees(tilt))
    strips, against = [], []
    for i, (a, b) in enumerate(zip(cuts, cuts[1:])):
        ends = lambda k: (place(a, 0, k)[0], place(b, 0, k)[0])
        grow = lambda k: (ends(k)[1] - ends(k)[0]) / (b - a) / unit
        middle, high = lambda k: sum(ends(k)) / 2, lambda k: (place(a, 0, k)[2] + place(b, 0, k)[2]) / 2
        strips.append(s.add(f"streifen{i}", (b - a + 2 / fine) * unit, whole[0].height / fine * unit, parent=base,
                            x=fit(middle, s.loop, 1.0), wide=fit(grow, s.loop, 0.012), high=fit(high, s.loop, 0.01)))
        against.append(fit(lambda k: high(k) / grow(k), s.loop, 0.03))

    links, reach, todo = {}, {28: 0}, [28]
    for a, b in design.LINKS:
        links.setdefault(a, []).append(b)
        links.setdefault(b, []).append(a)
    while todo:
        a = todo.pop(0)
        for b in links[a]:
            if b not in reach:
                reach[b] = reach[a] + 1
                todo.append(b)

    shown = sorted((reach[i], *star) for i, star in enumerate(design.STARS) if not baked(star[0], star[2]))
    glowing = [star for star in shown if star[3] >= 7.3 and star[1]]
    for star in shown:
        _, px, py, size = star
        width, moves = 2 * size * unit * 48 / 45, bool(px or py)
        if not moves:
            s.add("kreis", width, width, core, parent=base)
            continue
        i = strip(px)
        own = {"parent": strips[i], "x": (px - (cuts[i] + cuts[i + 1]) / 2) * unit, "y": -py * unit, "wide": against[i]}
        s.add("kreis", width, width, color(px), **own)
        if star in glowing:
            # Das Licht wandert vom Kern nach außen durch diese Sterne.
            begin = 0.02 + 0.8 * glowing.index(star) / len(glowing)
            s.add("kreis", width * 1.12, width * 1.12, core, **own,
                  alpha=[(0, 0, 0), (begin * s.loop, 0, 0), ((begin + 0.08) * s.loop, 215, 0), ((begin + 0.17) * s.loop, 0, 0), (s.loop, 0, 0)])
    return s


def pulsar(t):
    """Gebirge aus Linien. Jeder Kamm steigt, fällt und wandert in seinem eigenen Takt."""
    s = Scene(t.bg, 900)
    spread, height, step, rows, wide, high = 400, 150, 31, 19, 840, 150
    fine, shapes = (500 - 4) / wide, 6
    plain, loud = mix(t.bg, t.text, 0.42), mix(t.bg, t.accent, 0.9)

    def ridge(row):
        rnd, hills = random.Random(row * 7 + 3), []
        for n in range(6):
            m = rnd.gauss(0, 0.33) * spread
            hills.append((m, spread * rnd.uniform(0.07, 0.15), rnd.uniform(0.35, 1) * 0.92 * math.exp(-(m / spread / 1.25) ** 4 * 1.6)))
        return lambda x: height * np.max([a * np.exp(-((x - m) / w) ** 2 / 2) for m, w, a in hills], axis=0) * np.clip((wide / 2 - 6 - abs(x)) / 60, 0, 1)

    for row in range(shapes):
        curve, size = ridge(row), (500, 76)
        y, x = np.mgrid[0:size[1] * 4, 0:size[0] * 4].astype(np.float32)
        across, up = ((x + 0.5) / 4 - size[0] / 2) / fine, (size[1] - (y + 0.5) / 4) / (size[1] - 3) * high
        slope = (curve(across + 0.5) - curve(across - 0.5))
        gap = (curve(across) - up) / np.sqrt(1 + slope ** 2)
        line = 3.8 if row == 5 else 2.9
        cover, body = np.clip(gap * 2 + 0.5, 0, 1), np.clip((gap - line) * 2 + 0.5, 0, 1)
        cover[:, :8] = cover[:, -8:] = 0
        shrink = lambda v: v.reshape(size[1], 4, size[0], 4).mean((1, 3))
        cover, body = shrink(cover), shrink(body)
        ink, back = np.array(loud if row == 5 else plain, float), np.array(t.bg if isinstance(t.bg, tuple) else rgb(t.bg), float)
        colors = ink + (back - ink) * body[..., None]
        s.sheet.picture(f"kamm{row}", Image.fromarray(np.rint(colors).astype(np.uint8)), Image.fromarray(np.rint(cover * 255).astype(np.uint8)))

    s.sheet.array("linien", lambda x, y: 1.0 - abs(x % step - step / 2) + 0 * y, 10 * step, 16)
    lines = s.sheet.cells["linien"]
    # Die geraden Linien, zehn und neun auf je einer Fläche. Im Bogen liegen sie quer.
    top = -250
    for first, count in ((0, 10), (10, 9)):
        left, high_, right, low = lines
        s.sheet.cells[f"linien{count}"] = [left, high_ + 5 / SHEET, left + count * step / SHEET, low - 5 / SHEET]
        s.add(f"linien{count}", count * step, 1400, plain, y=top + (first + (count - 1) / 2) * step, r=90)
    s.add("voll", 1400, 3, loud, y=top + 6 * step)
    for row in range(rows):
        shape, rnd = 5 if row == 6 else row % 5, random.Random(row * 11 + 5)
        turn, shift = rnd.choice((1, 1, 2)), rnd.uniform(0, 2 * math.pi)
        s.add(f"kamm{shape}", 500 / fine, 76 / 73 * high, y=top + row * step + 1.5, origin=(0, 2),
              x=fit(lambda k: 34 * math.sin(2 * math.pi * k + shift * 2), s.loop, 0.8),
              high=fit(lambda k: 0.68 + 0.34 * math.sin(2 * math.pi * turn * k + shift), s.loop, 0.008), wide=1 if row // 5 % 2 == 0 else -1)
    return s


PEAKS = ((300, 250, 210, 1.0), (930, 170, 170, 0.72), (640, 520, 190, 0.55), (1120, 500, 200, 0.85), (60, 600, 180, 0.45), (560, 100, 130, 0.35))


def fjell(t):
    """Höhenlinien fließen über die Karte zu den Gipfeln."""
    s = Scene(t.bg, 1080)
    line = mix(t.bg, t.accent, 0.36)
    # Drei Formen, die anderen drei Gipfel bekommen sie gespiegelt.
    for i in range(3):
        rnd = random.Random(i * 13 + 5)
        waves = [(n, rnd.uniform(0.02, 0.10) / n ** 0.5, rnd.uniform(0, 6.3)) for n in (2, 3, 4, 5, 7)]
        for size, thick, place in ((248, 1.1, (24 + 248 * i, 0)), (96, 1.7, (768 + 96 * (i % 2), 96 * (i // 2)))):
            s.sheet.at(*place)
            y, x = (np.mgrid[0:size * 4, 0:size * 4].astype(np.float32) + 0.5) / 4 - size / 2
            angle = np.arctan2(y, x)
            gap = (size / 2 - 2) / (1 + sum(w[1] for w in waves)) * (1 + sum(a * np.sin(n * angle + p) for n, a, p in waves)) - np.hypot(x, y)
            cover, body = (np.clip(v * 4 + 0.5, 0, 1).reshape(size, 4, size, 4).mean((1, 3)) for v in (gap, gap - thick))
            colors = np.array(line, float) + (np.array(rgb(t.bg), float) - np.array(line, float)) * body[..., None]
            s.sheet.picture(f"gipfel{i}_{size}", Image.fromarray(np.rint(colors).astype(np.uint8)), Image.fromarray(np.rint(cover * 255).astype(np.uint8)))
            left, high_, right, low = s.sheet.cells[f"gipfel{i}_{size}"]
            s.sheet.cells[f"gipfel{i + 3}_{size}"] = [right, high_, left, low]
            s.sheet.colored.add(f"gipfel{i + 3}_{size}")
    flow, step = 2, 0.2
    for slot in range(-flow, 6):
        for i, (px, py, wide, high) in enumerate(PEAKS):
            def cut(k):
                return 0.17 + (slot + flow * k) * step

            def radius(k):
                a = 2 * math.pi * k + i * 2.1
                rise = high * (1 + 0.14 * (math.sin(a) - math.sin(i * 2.1)))
                here = max(cut(k), 0.15)
                return wide * 0.98 * math.sqrt(math.log(rise / here)) if rise > here else 0.0

            most = max(radius(k / 60) for k in range(61))
            if most < 40:
                continue
            alpha = 255
            if slot < 0:
                start = min((-slot - 0.18) / flow, 0.95) * s.loop
                alpha = [(0, 0, 0), (start, 0, 0), (min(start + 0.12 * s.loop, 0.99 * s.loop), 255, 0), (s.loop, 255, 0)]
            size = 248 if most > 60 else 96
            scale = fit(lambda k: radius(k) / most, s.loop, 2.0 / most, most=10)
            s.add(f"gipfel{i}_{size}", 2 * most * 1.25 * size / (size - 4), 2 * most * size / (size - 4), x=px - 640, y=py - 360, wide=scale, high=scale, alpha=alpha)
    return s


def iris(t):
    """Lamellen einer Blende: Sie dreht sich halb und atmet dabei zweimal."""
    s = Scene(t.bg, 1200)
    s.sheet.array("lamelle", lambda x, y: np.minimum(y - 1.5, (x - y) / math.sqrt(2) - 1.5), 448)
    s.sheet.cells["lamelle"][2] -= 2 / SHEET
    s.sheet.cells["lamelle"][3] -= 2 / SHEET
    # Ringe und Striche der Skala auf einem Bild.
    ring, mark, zoom = mix(t.bg, t.accent, 0.32), mix(t.bg, t.hint, 0.75), 448 / 480

    def scale(d, z, tone):
        for r in (236, 222):
            d.ellipse([240 * z + side * r * z for side in (-1, -1, 1, 1)], outline=tone(ring), width=round(2 * z))
        for i in range(60):
            c, n = math.cos(math.radians(6 * i)), math.sin(math.radians(6 * i))
            d.line([((240 + r * c) * z, (240 + r * n) * z) for r in (224.5, 233.5)], fill=tone(mark), width=round(3 * z))

    s.sheet.picture("skala", *paint((448, 448), zoom, ring, scale))
    axle = s.add(None, 1, 1, r=[(0, 11, 180 / s.loop), (s.loop, 191, 180 / s.loop)])

    def hole(k):
        return 262 + 74 * (0.5 - 0.5 * math.cos(4 * math.pi * k)) ** 1.5

    for i in range(8):
        a = math.radians(45 * i)
        s.add("lamelle", 1080, 1080, mix(t.bg, t.accent, (0.13, 0.24, 0.17, 0.30)[i % 4]), parent=axle, r=45 * i + 67.5, origin=(1, 1),
              x=fit(lambda k: hole(k) * math.cos(a), s.loop, 1), y=fit(lambda k: hole(k) * math.sin(a), s.loop, 1))
    s.add("skala", 480, 480, r=[(0, 0, -60 / s.loop), (s.loop, -60, -60 / s.loop)])
    return s


PATTERN = ("gyc dwd gsa ywb dso gyc swd gya/ywb gyo syc gsd ywa dwb gyo swc/gsd wyb dwv syh gwa ysd dwc gsb"
           "/swa gyd dsc gwb syo dya gsd ywb/gyc dwd gsa ywb dso gyc swd gya")


def mosaik(t):
    """Die Fliesen drehen sich nacheinander um je ein Viertel weiter."""
    s = Scene(t.bg, 960)
    tones = {"g": t.bg, "y": t.accent, "w": t.text, "s": 0x565C66, "d": t.panel}
    tones = {key: mix(t.bg, tone, 0.36) for key, tone in tones.items()}
    size, cells = 160, [line.split() for line in PATTERN.split("/")]

    def still(d, z, tone):
        """Der Boden und jede zweite Fliese, sie stehen."""
        for row, line in enumerate(cells):
            for col, cell in enumerate(line):
                x, y, r = col * size * z, row * size * z, size * z
                d.rectangle((x, y, x + r, y + r), fill=tone(tones[cell[0]]))
                if (row + col) % 2:
                    if cell[2] == "o":
                        d.ellipse((x + r * 0.24, y + r * 0.24, x + r * 0.76, y + r * 0.76), fill=tone(tones[cell[1]]))
                    elif cell[2] in "hv":
                        box = (x - r * 0, y - r / 2, x + r, y + r / 2) if cell[2] == "h" else (x - r / 2, y, x + r / 2, y + r)
                        d.pieslice(box, *((0, 180) if cell[2] == "h" else (-90, 90)), fill=tone(tones[cell[1]]))
                    else:
                        cx, cy = {"a": (0, 0), "b": (1, 0), "c": (1, 1), "d": (0, 1)}[cell[2]]
                        begin = {"a": 0, "b": 90, "c": 180, "d": 270}[cell[2]]
                        d.pieslice((x + (cx - 1) * r, y + (cy - 1) * r, x + (cx + 1) * r, y + (cy + 1) * r), begin, begin + 90, fill=tone(tones[cell[1]]))

    s.sheet.picture("boden", *paint((600, 375), 600 / 1280, tones["g"], still), inset=1)
    s.sheet.at(624, 0)
    s.sheet.array("viertel", lambda x, y: np.minimum(164 - np.hypot(x - 3, y - 3), np.minimum(x, y) - 3), 170)
    # Gespiegelt statt gedreht, dann teilen sich alle Fliesen dieselben Bewegungen.
    left, high_, right, low = s.sheet.cells["viertel"]
    s.sheet.cells |= {"viertel_a": [left, high_, right, low], "viertel_b": [right, high_, left, low],
                      "viertel_c": [right, low, left, high_], "viertel_d": [left, low, right, high_]}
    s.sheet.at(624, 170)
    s.sheet.array("halb", lambda x, y: np.minimum(82 - np.hypot(x - 85, y - 3), y - 3), 170)
    s.sheet.at(624, 340)
    s.sheet.array("kreis", lambda x, y: 28 - np.hypot(x - 30, y - 30), 60)
    s.add("boden", 1280 * 598 / 600, 800)
    for row, line in enumerate(cells):
        for col, cell in enumerate(line):
            if (row + col) % 2:
                continue
            late = (0.004 + (col + row) // 3 * 0.03) * s.loop
            place = {"color": tones[cell[1]], "x": (col - 3.5) * size, "y": (row - 2) * size}
            quarter, time = s.loop / 4, 0.105 * s.loop
            if cell[2] == "o":
                scale = [(0, 1, 0)]
                for n in range(4):
                    begin = late + n * quarter
                    scale += [(begin, 1, 0), (begin + time / 2, 1.6, 0), (begin + time, 1, 0)]
                scale.append((s.loop, 1, 0))
                s.add("kreis", size * 0.52 * 60 / 56, size * 0.52 * 60 / 56, wide=scale, high=scale, **place)
                continue
            way, start = 1 if col % 2 else -1, -90 if cell[2] == "v" else 0
            turn, scale = [(0, start, 0)], [(0, 1, 0)]
            for n in range(4):
                begin = late + n * quarter
                turn += [(begin, start + 90 * n * way, 0), (begin + time, start + 90 * (n + 1) * way, 0)]
                scale += [(begin, 1, 0), (begin + time / 2, 0.69, 0), (begin + time, 1, 0)]
            turn.append((s.loop, start + 360 * way, 0))
            scale.append((s.loop, 1, 0))
            s.add("halb" if cell[2] in "hv" else f"viertel_{cell[2]}", size * 170 / 164, size * 170 / 164, r=turn, wide=scale, high=scale, **place)
    return s


def zwei(t):
    """Die Controller lösen sich seitlich von der Konsole und rasten wieder ein."""
    s = Scene(t.bg, 840)
    dark, azur, coral = mix(t.bg, 0, 0.28), mix(t.bg, 0x59BFE8, 0.42), mix(t.bg, 0xFF6A5C, 0.42)

    def console(d, z, tone):
        d.rectangle((2 * z, 2 * z, 674 * z, 434 * z), fill=tone(dark))
        d.rectangle((34 * z, 34 * z, 642 * z, 402 * z), fill=tone(mix(t.bg, t.text, 0.05)))

    s.sheet.picture("konsole", *paint((608, 392), 608 / 676, dark, console))
    s.add("konsole", 676, 436)

    keys = [(f * s.loop, v, 0) for f, v in ((0, 0), (0.18, 0), (0.45, 1), (0.68, 1), (0.77, 0), (1, 0))]
    for side, color, stick, buttons in ((-1, azur, 96, -50), (1, coral, -56, 90)):
        def grip(d, z, tone):
            left = 2 if side < 0 else -122
            d.rounded_rectangle((left * z, 2 * z, (left + 244) * z, 428 * z), 122 * z, fill=tone(color))

            def dot(x, y, r, ink):
                d.ellipse(((62 + x - r) * z, (215 + y - r) * z, (62 + x + r) * z, (215 + y + r) * z), fill=tone(ink))

            dot(0, -stick, 33, dark)
            dot(0, -stick, 17.5, color)
            for dx, dy in ((0, 27), (27, 0), (0, -27), (-27, 0)):
                dot(dx, dy - buttons, 12, dark)

        s.sheet.picture(f"griff{side}", *paint((112, 388), 112 / 124, color, grip))
        s.add(f"griff{side}", 124, 430, x=[(f, side * (398 + 70 * v), 0) for f, v, _ in keys])
    return s


def inset(s, *names):
    """Einen Bildpunkt vom Rand weg. Gedrehte Flächen zeigen sonst eine Haarlinie aus dem Nachbarbild."""
    for name in names:
        left, top, right, low = s.sheet.cells[name]
        s.sheet.cells[name] = [left + 1 / SHEET, top + 1 / SHEET, right - 1 / SHEET, low - 1 / SHEET]


def krokus(t):
    """Sechs äußere und sechs innere Blätter, sie öffnen sich versetzt und schwenken gegeneinander."""
    s, strong, r = Scene(t.bg, 1080), 0.42, 430
    size, half, long = (156, 312), 74, 306

    def leaf(tone, ink):
        def draw(d, z, pen):
            put = lambda points: [((78 + a * half) * z, (309 - b * long) * z) for a, b in points]
            d.polygon(put(motive.petal(60)), fill=pen(mix(t.bg, tone, strong)))
            for place, end in motive.VEINS:
                d.line(put(motive.vein(place, end)), fill=pen(mix(t.bg, mix(tone, ink, 0.28), strong)), width=round(2.2 * z), joint="curve")
        return draw

    s.sheet.picture("aussen", *paint(size, 1, mix(t.bg, motive.AUSSEN, strong), leaf(motive.AUSSEN, 0x2A1840)))
    s.sheet.picture("innen", *paint(size, 1, mix(t.bg, motive.BLUETE, strong), leaf(motive.BLUETE, 0xFFFFFF)))

    def heart(d, z, pen):
        d.ellipse([v * z for v in (56, 56, 104, 104)], fill=pen(mix(t.bg, 0x3A2358, strong)))
        for i in range(3):
            a = 2 * math.pi * i / 3
            x, y = 80 + 56 * math.sin(a), 80 - 56 * math.cos(a)
            d.line([(80 * z, 80 * z), (x * z, y * z)], fill=pen(mix(t.bg, motive.SAFRAN, strong)), width=round(9 * z))
            d.ellipse([v * z for v in (x - 11, y - 11, x + 11, y + 11)], fill=pen(mix(t.bg, motive.SAFRAN, strong)))

    s.sheet.picture("narbe", *paint((160, 160), 1, mix(t.bg, motive.SAFRAN, strong), heart))
    inset(s, "aussen", "innen", "narbe")
    for ring, cell in ((0, "aussen"), (1, "innen")):
        long_side = r * (1 if ring == 0 else 0.86)
        base = s.add(None, 1, 1, r=fit(lambda k: motive.opening(k, ring)[2], s.loop, 0.15))
        wide, high = (fit(lambda k: motive.opening(k, ring)[i], s.loop, 0.002) for i in (0, 1))
        for i in range(6):
            s.add(cell, 0.62 * r * size[0] / (2 * half), long_side * size[1] / long, parent=base, r=60 * i, origin=(0, 2), wide=wide, high=high)
    s.add("narbe", 332, 332, r=fit(lambda k: -14 * math.sin(2 * math.pi * k), s.loop, 0.15))
    return s


def samt(t):
    """Falten eines Vorhangs über die ganze Breite, eine nach der anderen schwingt."""
    s = Scene(mix(t.bg, motive.FALTE, 0.55), 960)
    wide, count = 32, 14
    light = Image.new("L", (wide, 16))
    light.putdata([round(255 * motive.fold((x + 0.5) / wide)) for _ in range(16) for x in range(wide)])
    s.sheet.picture("falte", Image.new("RGB", (wide, 16), mix(t.bg, motive.STOFF, 0.52)), light)
    left, top, right, low = s.sheet.cells["falte"]
    # Einen Bildpunkt vom Rand weg und etwas überlappend, sonst blitzen Nähte auf.
    s.sheet.cells["falte"] = [left + 1 / SHEET, top + 4 / SHEET, right - 1 / SHEET, low - 4 / SHEET]
    step = 1400 / count
    for i in range(count):
        at = lambda j, k: 0.30 * math.sin(2 * math.pi * k + 0.75 * j)
        s.add("falte", step + 2, 800, r=fit(lambda k: 0.8 * at(i + 1, k) / 0.30, s.loop, 0.03),
              x=fit(lambda k: -700 + step * (i + 0.5 + (at(i, k) + at(i + 1, k)) / 2), s.loop, 0.5),
              wide=fit(lambda k: 1 + at(i + 1, k) - at(i, k), s.loop, 0.005))
    return s


def flut(t):
    """Vier Schichten Wasser. Jede läuft in einem Durchgang genau eine Welle weit und hebt sich dabei."""
    s, strong, period, high = Scene(t.bg, 960), 0.5, 640, 40
    size, z = (516, 112), 640 / 512
    surface = lambda x: 56 - high / z * motive.crest((x - 2) / 512)
    slope = lambda x: np.sqrt(1 + (surface(x + 0.5) - surface(x - 0.5)) ** 2)
    s.sheet.array("wasser", lambda x, y: (y - surface(x)) / slope(x), *size)
    s.sheet.array("kamm", lambda x, y: 1.5 - abs(y - surface(x) - 1) / slope(x), *size)
    for name in ("wasser", "kamm"):
        left, top, right, low = s.sheet.cells[name]
        s.sheet.cells[name] = [left + 2 / SHEET, top + 2 / SHEET, right - 2 / SHEET, low - 2 / SHEET]
    tall = (size[1] - 4) * z
    for j, (way, _, large, deep) in enumerate(motive.LAYERS):
        base = 300 + 112 * j - 360
        start = way * -period / 2
        layer = s.add(None, 1, 1, x=[(0, start, way * period / s.loop), (s.loop, -start, way * period / s.loop)],
                      y=fit(lambda k: base + 11 * math.sin(2 * math.pi * k + 1.6 * j), s.loop, 0.4))
        water, foam = mix(t.bg, t.accent, deep * strong), mix(t.bg, t.accent, (0.95 - 0.13 * j) * strong)
        for i in (-1, 0, 1):
            s.add("wasser", period, tall, water, x=period * i, parent=layer, high=large * 0.8)
        # Darunter ist alles Wasser. Die Fläche reicht ein Stück in die Wellen hinein.
        under = tall / 2 * large * 0.8 - 1
        s.add("voll", 1960, 500, water, y=under, parent=layer, origin=(0, 1))
        for i in (-1, 0, 1):
            s.add("kamm", period, tall, foam, x=period * i, parent=layer, high=large * 0.8)
    return s


def vinyl(t):
    """Die Platte steht, weil man ihre Drehung nur am Etikett sieht. Glanz und Tonarm bewegen sich wenig."""
    s, strong, r, x0, y0 = Scene(t.bg, 900), 0.6, 420, -240, -30
    side = 384
    whole = Canvas(2 * side, 2 * side, mix(t.bg, motive.LACK, strong), zoom=2)
    motive.grooves(whole, t, side, side, side - 2, strong)
    disc = whole.finish().crop((0, 0, side, side))
    s.sheet.picture("platte", disc, Image.new("L", disc.size))
    v, u = np.mgrid[0:side * 4, 0:side * 4].astype(np.float32) / 4
    cover = np.clip((side - 2 - np.hypot(side - u, side - v)) * 4 + 0.5, 0, 1).reshape(side, 4, side, 4).mean((1, 3))
    at = tuple(round(value * SHEET) for value in s.sheet.cells["platte"][:2])
    s.sheet.mask.paste(Image.fromarray(np.rint(cover * 255).astype(np.uint8), "L"), at)
    left, top, right, low = s.sheet.cells["platte"]
    corner = (round(right * SHEET), round(top * SHEET))
    # An den Schnittkanten einen Bildpunkt nach innen, dafür überlappen die Viertel in der Mitte.
    right, low = right - 1 / SHEET, low - 1 / SHEET
    disc = s.add(None, 1, 1, x=x0, y=y0)
    for name, cell, x, y in (("platte", (left, top, right, low), -1, -1), ("platte_b", (right, top, left, low), 1, -1),
                             ("platte_c", (right, low, left, top), 1, 1), ("platte_d", (left, low, right, top), -1, 1)):
        s.sheet.cells[name] = list(cell)
        s.sheet.colored.add(name)
        s.add(name, r + 1, r + 1, x=x * (r - 1) / 2, y=y * (r - 1) / 2, parent=disc)
    s.sheet.at(*corner)

    def shine(x, y):
        # Ein Keil um die Mitte, nach außen weich, innen vom Etikett verdeckt.
        return np.minimum((y - 2) * 0.27 - abs(x - 40), 250 - np.hypot(x - 40, y))

    s.sheet.array("glanz", shine, 80, 256)
    for turn, wide, alpha in ((38, 1.25, 40), (38, 0.7, 50), (218, 1.25, 40), (218, 0.7, 50)):
        s.add("glanz", 80 * r / 254, 256 * r / 254, mix(t.bg, motive.GLANZ, 0.9), parent=disc, origin=(0, 1), alpha=alpha, wide=wide,
              r=fit(lambda k: turn - 180 + 5 * math.sin(2 * math.pi * k), s.loop, 0.1))
    s.sheet.at(corner[0], corner[1] + 260)
    paper = Canvas(124, 124, mix(t.bg, t.accent, strong), zoom=4)
    motive.label(paper, t, 62, 62, 60, 0, strong)
    mask = Image.new("L", (496, 496))
    ImageDraw.Draw(mask).ellipse((8, 8, 487, 487), fill=255)
    s.sheet.picture("etikett", paper.finish(), mask.resize((124, 124), Image.LANCZOS))
    inset(s, "etikett")
    s.add("etikett", 122 * 0.335 * r / 60, 122 * 0.335 * r / 60, parent=disc, r=[(0, 0, 360 / s.loop), (s.loop, 360, 360 / s.loop)])
    s.sheet.at(corner[0] + 128, corner[1])
    s.sheet.array("kreis", lambda x, y: 30 - np.hypot(x - 32, y - 32), 64)
    tone = mix(t.bg, t.text, 0.85 * strong)
    needle = s.add(None, 1, 1, x=x0 + r * 1.12, y=y0 - r * 0.74, r=fit(lambda k: 28 + 1.4 * math.sin(4 * math.pi * k), s.loop, 0.04))
    s.add("voll", r * 0.026, r * 0.98, tone, parent=needle, origin=(0, 1))
    s.add("voll", r * 0.07, r * 0.15, tone, parent=needle, origin=(0, 1), y=r * 0.96, r=23)
    for size, color in ((0.095, mix(t.bg, t.line, strong)), (0.045, tone)):
        s.add("kreis", 2 * r * size * 32 / 30, 2 * r * size * 32 / 30, color, parent=needle)
    return s


def mobile(t):
    """Stäbe und Scheiben. Jeder Stab hängt an einem Träger, der mit dem Ende des Stabs darüber wandert."""
    s, strong, u = Scene(t.bg, 1320), 0.62, 1.12
    s.sheet.array("scheibe", lambda x, y: 125 - np.hypot(x - 128, y - 128), 256)
    wire = mix(t.bg, t.text, 0.8 * strong)

    def hang(node, parent):
        if len(node) == 4:
            w, h, tone, phase = node
            s.add("scheibe", 2 * w * u * 128 / 125, 2 * h * u * 128 / 125, mix(t.bg, t.accent if tone is None else tone, strong), y=h * u,
                  parent=parent, wide=fit(lambda k: motive.spin(k, phase, 68), s.loop, 0.008))
            return
        left, right, phase, *sides = node
        for end, drop, child in zip((-left, right), sides[::2], sides[1::2]):
            drop += 215 if len(child) == 4 else 0
            carrier = s.add(None, 1, 1, parent=parent, x=fit(lambda k: end * u * motive.spin(k, phase), s.loop, 0.4))
            s.add("voll", 1.8, drop * u, wire, parent=carrier, origin=(0, 1))
            hang(child, s.add(None, 1, 1, parent=carrier, y=drop * u))
        s.add("voll", (left + right) * u, 3.6, wire, parent=parent, wide=fit(lambda k: motive.spin(k, phase), s.loop, 0.001),
              x=fit(lambda k: (right - left) / 2 * u * motive.spin(k, phase), s.loop, 0.3))

    top = s.add(None, 1, 1, x=-90, y=-300)
    s.add("voll", 1.8, 130, wire, parent=top, origin=(0, 2))
    hang(motive.TREE, top)
    return s


SCENES = {"krokus": krokus, "samt": samt, "flut": flut, "vinyl": vinyl, "mobile": mobile, "zwei": zwei, "vela": vela, "pulsar": pulsar, "fjell": fjell, "iris": iris, "mosaik": mosaik}
