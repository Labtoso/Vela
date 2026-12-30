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
from leinwand import mix, rgb

SHEET = 1024
LENGTH = 60000  # höchstens so viele Bilder zu 1/60 Sekunde läuft die Animation, danach atmet das Bild nur noch, siehe Leben.cpp
BUDGET = 520_000  # und höchstens so viele Bytes zusammen. Das HOME-Menü hält fünf solche Dateien im Speicher, mit 2 MB stürzte es ab
PICTURE = 1280 * 720 // 2  # so viele Bytes hat ein gewöhnliches Hintergrundbild, der Bogen bekommt nicht mehr
TOLERANCE = 1.5  # Faktor auf die Abweichung in Bildpunkten, die unten bei jeder Bewegung steht
X, Y, TURN, WIDE, HIGH, ALPHA = "x", "y", "r", "w", "h", "a"
TARGETS = {X: 0, Y: 1, TURN: 5, WIDE: 6, HIGH: 7, ALPHA: 16}


# ---------------------------------------------------------------- Bogen

class Sheet:
    """Weiße Formen, nur die Deckkraft zählt. Jede Zelle hat rundum einen leeren Rand."""

    def __init__(self):
        self.mask = Image.new("L", (SHEET, SHEET))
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

    def array(self, name, field, size, high=None):
        """Wie put, aber aus einer Funktion von (x, y) in 0 bis 1, Abstand zum Rand in Bildpunkten."""
        high = high or size
        self.put(name, size, lambda d, s: None, high=high)
        u0, v0 = (round(v * SHEET) for v in self.cells[name][:2])
        y, x = np.mgrid[0:high * 4, 0:size * 4].astype(np.float32)
        cover = np.clip(field((x + 0.5) / 4, (y + 0.5) / 4) * 4 + 0.5, 0, 1)
        cover = cover.reshape(high, 4, size, 4).mean((1, 3))
        self.mask.paste(Image.fromarray(np.rint(cover * 255).astype(np.uint8), "L"), (u0, v0))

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
        return next(v for v in (512, 768, 1024) if v >= right + 2), next(v for v in (512, 768, 1024) if v >= low + 2)

    def image(self):
        size = self.used()
        out = Image.new("RGBA", size, (255, 255, 255, 0))
        out.putalpha(self.mask.crop((0, 0, *size)))
        if size[0] * size[1] > PICTURE:
            out = out.resize((size[0] * 3 // 4, size[1] * 3 // 4), Image.LANCZOS)
        if out.width * out.height > PICTURE:
            raise ValueError("Der Bogen ist zu groß")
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
        return sum(len(part[k]) for part in self.parts for k in TARGETS if isinstance(part[k], list))

    def data(self):
        rows = []
        for part in self.parts:
            row = {"p": -1 if part["parent"] is None else part["parent"], "s": part["size"], "o": part["origin"],
                   "c": "FF{2:02X}{1:02X}{0:02X}".format(*part["color"])}
            if part["cell"]:
                row["u"] = self.sheet.place(part["cell"])
            row["t"] = {str(TARGETS[k]): [[round(f, 2), round(v, 4), round(s, 7)] for f, v, s in part[k]] if isinstance(part[k], list)
                        else round(part[k], 4) for k in TARGETS}
            rows.append(row)
        # Drei Dateien bekommen alle Runden, die zwei seltenen nur eine.
        rounds = max(1, min(LENGTH // self.loop, (BUDGET // max(self.keys() * 12, 1) - 2) // 3))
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
            out.paste(part["color"], (x0, y0), mask)
        return out


# ---------------------------------------------------------------- Themes

def vela(t):
    """Das Logo als räumliches Gebilde: Es schwenkt um den Kern, Licht läuft vom Kern nach außen."""
    s = Scene(t.bg, 840)
    s.sheet.sizes("kreis", lambda x, y, z: 120 - np.hypot(x - 128, y - 128), 128, 64, 32, 16)
    s.sheet.array("strich", lambda x, y: 2.4 - abs(y - 6) + 0 * x, 32, 12)
    s.sheet.cells["strich"][0] += 8 / SHEET
    s.sheet.cells["strich"][2] -= 8 / SHEET
    light, unit, tilt = 0.66, 2.35, math.radians(-27)
    core, near, far, wire = (mix(0, v, light) for v in (design.CORE, design.EMBER, design.CLAY, design.WIRE))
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

    def place(i, k):
        px, py, _ = design.STARS[i]
        if not (px or py):
            return 0.0, 0.0, 1.0
        swing, deep = 0.62 * math.sin(2 * math.pi * k), math.sin(i * 2.4) * (150 - abs(px) * 0.25)
        depth = 1 + (deep * math.cos(swing) - px * math.sin(swing)) / 1100
        fx = (px * math.cos(swing) + deep * math.sin(swing)) * depth
        fy = (py + 5 * math.sin(2 * math.pi * k + i)) * depth
        return (fx * math.cos(tilt) - fy * math.sin(tilt)) * unit, (fx * math.sin(tilt) + fy * math.cos(tilt)) * unit - 10, depth

    def between(a, b, k):
        (x0, y0, d0), (x1, y1, d1) = place(a, k), place(b, k)
        length = max(math.hypot(x1 - x0, y1 - y0), 1)
        f0 = (design.STARS[a][2] * d0 + 4) * unit / length
        f1 = 1 - (design.STARS[b][2] * d1 + 4) * unit / length
        mid = (f0 + f1) / 2
        turn = math.degrees(math.atan2(y1 - y0, x1 - x0))
        return x0 + (x1 - x0) * mid, y0 + (y1 - y0) * mid, turn, max((f1 - f0) * length, 0) / 100

    for a, b in design.LINKS:
        first = between(a, b, 0)[2]
        # Der Winkel darf nicht über 180 Grad springen.
        s.add("strich", 100, 12, wire, x=fit(lambda k: between(a, b, k)[0], s.loop, 1.6), y=fit(lambda k: between(a, b, k)[1], s.loop, 1.6),
              r=fit(lambda k: first + (between(a, b, k)[2] - first + 180) % 360 - 180, s.loop, 1.6), wide=fit(lambda k: between(a, b, k)[3], s.loop, 0.035))
    for i, (px, py, size) in enumerate(design.STARS):
        fade = min(max((abs(px) / 300 - 0.25) / 0.7, 0), 1)
        color = mix(near, far, fade) if px or py else core
        width = 2 * size * unit * 64 / 60
        big = fit(lambda k: place(i, k)[2], s.loop, 0.05)
        star = s.add(s.sheet.pick("kreis", width), width, width, color, x=fit(lambda k: place(i, k)[0], s.loop, 1.4), y=fit(lambda k: place(i, k)[1], s.loop, 1.4),
                     wide=big, high=big)
        if px or py:
            # Zwei Wellen je Durchlauf lassen jeden Stern kurz aufleuchten.
            top, half = (reach[i] / 7 / 2) % 0.5 * s.loop, 0.075 * s.loop
            points = sorted((f % s.loop, v) for n in (0, 1) for f, v in ((top + n * s.loop / 2 - half, 0), (top + n * s.loop / 2, 215), (top + n * s.loop / 2 + half, 0)))
            edge = max(0, 215 * (1 - min(top, s.loop / 2 - top) / half)) if min(top, s.loop / 2 - top) < half else 0
            keys = [(0, edge, 0)] * (points[0][0] > 0) + [(f, v, 0) for f, v in points] + [(s.loop, edge, 0)]
            s.add(s.sheet.pick("kreis", width * 1.2), width * 1.2, width * 1.2, core, alpha=keys, parent=star)
    return s


def pulsar(t):
    """Gebirge aus Linien. Jeder Hügel steigt, fällt und wandert in seinem eigenen Takt."""
    s = Scene(t.bg, 900)
    s.sheet.array("berg", lambda x, y: (y - 252 * (1 - np.exp(-((x - 192) / 60) ** 2 / 2)) - 2) /
                  np.sqrt(1 + (252 * np.exp(-((x - 192) / 60) ** 2 / 2) * (x - 192) / 3600) ** 2), 384, 256)
    s.sheet.cells["berg"][3] -= 2 / SHEET
    middle, spread, height, step = 0, 400, 150, 31
    for row in range(19):
        base = -250 + row * step
        color = mix(t.bg, t.accent, 0.9) if row == 6 else mix(t.bg, t.text, 0.42)
        s.add("voll", 1400, 3 if row == 6 else 2, color, y=base)
        rnd, hills = random.Random(row * 7 + 3), []
        for n in range(5):
            m = middle + rnd.gauss(0, 0.33) * spread
            width, a = spread * rnd.uniform(0.07, 0.15), rnd.uniform(0.25, 1)
            turn, shift = rnd.choice((1, 1, 2)), rnd.uniform(0, 2 * math.pi)

            def swing(k):
                return math.sin(2 * math.pi * turn * k + shift) - math.sin(shift)

            def lift(k):
                where = m + 0.12 * spread * swing(k)
                return max((a + 0.42 * swing(k)) * 0.8 * math.exp(-((where - middle) / spread / 1.25) ** 4 * 1.6), 0.02)

            hills.append((fit(lambda k: m + 0.12 * spread * swing(k), s.loop, 2), fit(lift, s.loop, 0.022), width))
        line = 3.6 if row == 6 else 2.4
        for x, lift, width in hills:
            s.add("berg", width * 6.4, height, color, x=x, y=base, high=lift, origin=(0, 2))
        for x, lift, width in hills:
            s.add("berg", width * 6.4 - 3, height, t.bg, x=x, y=base + line, high=lift, origin=(0, 2))
    return s


PEAKS = ((300, 250, 210, 1.0), (930, 170, 170, 0.72), (640, 520, 190, 0.55), (1120, 500, 200, 0.85), (60, 600, 180, 0.45), (560, 100, 130, 0.35))


def fjell(t):
    """Höhenlinien fließen über die Karte zu den Gipfeln."""
    s = Scene(t.bg, 1080)
    for i in range(len(PEAKS)):
        rnd = random.Random(i * 13 + 5)
        waves = [(n, rnd.uniform(0.02, 0.10) / n ** 0.5, rnd.uniform(0, 6.3)) for n in (2, 3, 4, 5, 7)]
        s.sheet.sizes(f"gipfel{i}_", lambda x, y, z: 124 / (1 + sum(w[1] for w in waves)) * (1 + sum(
            a * np.sin(n * np.arctan2(y - 128, x - 128) + p) for n, a, p in waves)) - np.hypot(x - 128, y - 128), 256, 128, 64)
    levels, step = 8, 0.9 / 8
    for slot in range(-4, levels):
        for i, (px, py, wide, high) in enumerate(PEAKS):
            def cut(k):
                return 0.17 + (slot + 4 * k) * step

            def radius(k):
                a = 2 * math.pi * k + i * 2.1
                rise = high * (1 + 0.14 * (math.sin(a) - math.sin(i * 2.1)))
                here = max(cut(k), 0.15)
                return wide * 0.98 * math.sqrt(math.log(rise / here)) if rise > here else 0.0

            most = max(radius(k / 60) for k in range(61))
            if most < 8:
                continue
            bold = slot % 4 == 3
            color, line = mix(t.bg, t.accent, 0.42 if bold else 0.20), 2.3 if bold else 1.6
            alpha = 255
            if slot < 0:
                start = min((-slot - 0.18) / 4, 0.95) * s.loop
                alpha = [(0, 0, 0), (start, 0, 0), (min(start + 0.09 * s.loop, 0.99 * s.loop), 255, 0), (s.loop, 255, 0)]
                if start <= 0:
                    alpha = alpha[1:]
            for shade, less in ((color, 0), (t.bg, line)):
                scale = fit(lambda k: max(radius(k) - less, 0) / most, s.loop, 0.8 / most, most=20)
                if isinstance(scale, float) and scale * most < 2:
                    continue
                s.add(s.sheet.pick(f"gipfel{i}_", 1.7 * most), 2 * most * 1.25 * 128 / 124, 2 * most * 128 / 124, shade, x=px - 640, y=py - 360, wide=scale, high=scale,
                      alpha=alpha if not less else 255)
    return s


def iris(t):
    """Lamellen einer Blende: Sie dreht sich halb und atmet dabei zweimal."""
    s = Scene(t.bg, 1200)
    s.sheet.array("lamelle", lambda x, y: np.minimum(y - 1.5, (x - y) / math.sqrt(2) - 1.5), 704)
    s.sheet.cells["lamelle"][2] -= 2 / SHEET
    s.sheet.cells["lamelle"][3] -= 2 / SHEET
    s.sheet.array("ring", lambda x, y: np.minimum(1.0 - abs(np.hypot(x - 128, y - 128) - 125), 9), 256)
    s.sheet.array("strich", lambda x, y: 1.5 - abs(x - 4) + 0 * y, 8)
    axle = s.add(None, 1, 1, r=[(0, 11, 180 / s.loop), (s.loop, 191, 180 / s.loop)])

    def hole(k):
        return 262 + 74 * (0.5 - 0.5 * math.cos(4 * math.pi * k)) ** 1.5

    for i in range(8):
        a = math.radians(45 * i)
        s.add("lamelle", 1080, 1080, mix(t.bg, t.accent, (0.13, 0.24, 0.17, 0.30)[i % 4]), parent=axle, r=45 * i + 67.5, origin=(1, 1),
              x=fit(lambda k: hole(k) * math.cos(a), s.loop, 1), y=fit(lambda k: hole(k) * math.sin(a), s.loop, 1))
    for r in (236, 222):
        s.add("ring", 2 * r * 128 / 125, 2 * r * 128 / 125, mix(t.bg, t.accent, 0.32))
    dial = s.add(None, 1, 1, r=[(0, 0, -60 / s.loop), (s.loop, -60, -60 / s.loop)])
    for i in range(60):
        a = math.radians(6 * i)
        s.add("strich", 8, 9, mix(t.bg, t.hint, 0.75), parent=dial, x=229 * math.cos(a), y=229 * math.sin(a), r=6 * i + 90)
    return s


PATTERN = ("gyc dwd gsa ywb dso gyc swd gya/ywb gyo syc gsd ywa dwb gyo swc/gsd wyb dwv syh gwa ysd dwc gsb"
           "/swa gyd dsc gwb syo dya gsd ywb/gyc dwd gsa ywb dso gyc swd gya")


def mosaik(t):
    """Die Fliesen drehen sich nacheinander um je ein Viertel weiter."""
    s = Scene(t.bg, 960)
    s.sheet.array("viertel", lambda x, y: np.minimum(250 - np.hypot(x - 3, y - 3), np.minimum(x, y) - 3), 256)
    s.sheet.array("halb", lambda x, y: np.minimum(125 - np.hypot(x - 128, y - 3), y - 3), 256)
    s.sheet.array("kreis", lambda x, y: 62 - np.hypot(x - 64, y - 64), 128)
    tones = {"g": t.bg, "y": t.accent, "w": t.text, "s": 0x565C66, "d": t.panel}
    tones = {key: mix(t.bg, tone, 0.36) for key, tone in tones.items()}
    size, cells = 160, [line.split() for line in PATTERN.split("/")]
    for row, line in enumerate(cells):
        for col, cell in enumerate(line):
            s.add("voll", size + 1, size + 1, tones[cell[0]], x=(col - 3.5) * size, y=(row - 2) * size)
    for row, line in enumerate(cells):
        for col, cell in enumerate(line):
            late = (0.004 + (col + row) * 0.009 + (0.03 if (col * 2 + row) % 3 == 1 else 0)) * s.loop
            place = {"color": tones[cell[1]], "x": (col - 3.5) * size, "y": (row - 2) * size}
            quarter, time = s.loop / 4, 0.105 * s.loop
            if cell[2] == "o":
                scale = [(0, 1, 0)]
                for n in range(4):
                    begin = late + n * quarter
                    scale += [(begin, 1, 0), (begin + time / 2, 1.6, 0), (begin + time, 1, 0)]
                scale.append((s.loop, 1, 0))
                s.add("kreis", size * 0.54, size * 0.54, wide=scale, high=scale, **place)
                continue
            way, start = 1 if (col + row) % 2 else -1, {"a": 0, "b": 90, "c": 180, "d": 270, "h": 0, "v": -90}[cell[2]]
            turn, scale = [(0, start, 0)], [(0, 1, 0)]
            for n in range(4):
                begin = late + n * quarter
                turn += [(begin, start + 90 * n * way, 0), (begin + time, start + 90 * (n + 1) * way, 0)]
                scale += [(begin, 1, 0), (begin + time / 2, 0.69, 0), (begin + time, 1, 0)]
            turn.append((s.loop, start + 360 * way, 0))
            scale.append((s.loop, 1, 0))
            s.add("halb" if cell[2] in "hv" else "viertel", size * 256 / 250, size * 256 / 250, r=turn, wide=scale, high=scale, **place)
    return s


def zwei(t):
    """Die Controller lösen sich seitlich von der Konsole und rasten wieder ein."""
    s = Scene(t.bg, 840)
    s.sheet.array("kante", lambda x, y: np.minimum(np.minimum(x, y), np.minimum(256 - x, 256 - y)) - 2, 256)
    s.sheet.array("griff", lambda x, y: 124 - np.hypot(np.maximum(126 - x, 0), np.maximum(np.maximum(126 - y, y - 306), 0)) - 9999 * (x > 126), 128, 432)
    s.sheet.array("kreis", lambda x, y: 62 - np.hypot(x - 64, y - 64), 128)
    dark, azur, coral = mix(t.bg, 0, 0.28), mix(t.bg, 0x59BFE8, 0.42), mix(t.bg, 0xFF6A5C, 0.42)
    s.add("kante", 676, 436, dark)
    s.add("kante", 612, 372, mix(t.bg, t.text, 0.05))

    keys = [(f * s.loop, v, 0) for f, v in ((0, 0), (0.18, 0), (0.45, 1), (0.68, 1), (0.77, 0), (1, 0))]
    for side, color, stick, buttons in ((-1, azur, 96, -50), (1, coral, -56, 90)):
        joy = s.add(None, 1, 1, x=[(f, side * (398 + 70 * v), 0) for f, v, _ in keys])
        s.add("griff", 124, 430, color, parent=joy, wide=-side)
        s.add("kreis", 68, 68, dark, parent=joy, y=-stick)
        s.add("kreis", 36, 36, color, parent=joy, y=-stick)
        for dx, dy in ((0, 27), (27, 0), (0, -27), (-27, 0)):
            s.add("kreis", 25, 25, dark, parent=joy, x=dx, y=-buttons + dy)
    return s


SCENES = {"zwei": zwei, "vela": vela, "pulsar": pulsar, "fjell": fjell, "iris": iris, "mosaik": mosaik}
