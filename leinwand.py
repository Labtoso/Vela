"""Zeichenfläche für die Themes: doppelte Auflösung, weiche Kanten, Schriften, Formen."""
import functools
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ASSETS = Path(__file__).parent / "assets"
ZOOM = 2


def rgb(value):
    return (value >> 16 & 255, value >> 8 & 255, value & 255) if isinstance(value, int) else tuple(value)


def mix(a, b, t):
    """Farbe zwischen a (t = 0) und b (t = 1)."""
    return tuple(round(x + (y - x) * t) for x, y in zip(rgb(a), rgb(b)))


@functools.lru_cache(maxsize=None)
def font(spec, size):
    """spec ist (Datei, Achsenwerte ...), z. B. ("themes/Jost.ttf", 600)."""
    face = ImageFont.truetype(str(ASSETS / spec[0]), size)
    if len(spec) > 1:
        face.set_variation_by_axes(list(spec[1:]))
    return face


class Canvas:
    def __init__(self, width=1280, height=720, back=0, zoom=ZOOM):
        self.z, self.w, self.h = zoom, width, height
        self.image = Image.new("RGB", (width * zoom, height * zoom), rgb(back))
        self.draw = ImageDraw.Draw(self.image)
        self.k = 0  # Stelle im Ablauf einer bewegten Startseite, 0 bis 1
        self.picks = {}  # Farben der gewählten Knöpfe, siehe themen.choose

    def _p(self, points):
        return [(x * self.z, y * self.z) for x, y in points]

    def line(self, points, color, width=2, round_ends=False):
        pts, w = self._p(points), max(round(width * self.z), 1)
        self.draw.line(pts, fill=rgb(color), width=w, joint="curve")
        if round_ends:
            for x, y in (pts[0], pts[-1]):
                self.draw.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill=rgb(color))

    def dashed(self, points, color, width=2, dash=10, gap=8, shift=0):
        """shift verschiebt die Striche, eine ganze Zahl ergibt wieder dasselbe Bild."""
        left, on = (shift % 1) * (dash + gap), False
        if left > gap:
            left, on = left - gap, True
        elif not left:
            left, on = dash, True
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            length, at = math.hypot(x1 - x0, y1 - y0), 0
            while at < length:
                step = min(left, length - at)
                if on:
                    self.line([(x0 + (x1 - x0) * t / length, y0 + (y1 - y0) * t / length) for t in (at, at + step)], color, width)
                at, left = at + step, left - step
                if left <= 0:
                    on = not on
                    left = dash if on else gap

    def rect(self, x, y, w, h, fill=None, line=None, width=2, radius=0):
        box = [v * self.z for v in (x, y, x + w, y + h)]
        box[2] -= 1
        box[3] -= 1
        self.draw.rounded_rectangle(box, radius * self.z, fill=None if fill is None else rgb(fill),
                                    outline=None if line is None else rgb(line), width=round(width * self.z))

    def circle(self, x, y, r, fill=None, line=None, width=2):
        self.draw.ellipse([v * self.z for v in (x - r, y - r, x + r, y + r)], fill=None if fill is None else rgb(fill),
                          outline=None if line is None else rgb(line), width=round(width * self.z))

    def arc(self, x, y, r, start, end, color, width=2):
        self.draw.arc([v * self.z for v in (x - r, y - r, x + r, y + r)], start, end, fill=rgb(color), width=round(width * self.z))

    def pie(self, x, y, r, start, end, fill):
        self.draw.pieslice([v * self.z for v in (x - r, y - r, x + r, y + r)], start, end, fill=rgb(fill))

    def poly(self, points, fill):
        self.draw.polygon(self._p(points), fill=rgb(fill))

    def paste(self, image, x, y):
        """Setzt ein RGBA-Bild in normaler Auflösung ein."""
        big = image.resize((image.width * self.z, image.height * self.z), Image.LANCZOS)
        self.image.paste(big, (round(x * self.z), round(y * self.z)), big)

    def text(self, x, y, text, spec, size, color, anchor="ls", space=0, stroke=0):
        """space ist zusätzlicher Buchstabenabstand. Gibt die Breite zurück."""
        face = font(spec, size * self.z)
        width = width_of(text, spec, size, space)
        args = dict(font=face, fill=rgb(color), stroke_width=stroke * self.z)
        if not space:
            self.draw.text((x * self.z, y * self.z), text, anchor=anchor, **args)
            return width
        x -= {"l": 0, "m": width / 2, "r": width}[anchor[0]]
        for c in text:
            self.draw.text((x * self.z, y * self.z), c, anchor="l" + anchor[1], **args)
            x += face.getlength(c) / self.z + space
        return width

    def finish(self):
        return self.image.resize((self.w, self.h), Image.BOX)


def width_of(text, spec, size, space=0):
    face = font(spec, size * ZOOM)
    if not space:
        return face.getlength(text) / ZOOM
    return sum(face.getlength(c) / ZOOM + space for c in text) - space


def fit(text, spec, width, space=0):
    """Schriftgröße, bei der text genau width breit ist."""
    size = 400
    face = font(spec, size)
    box = face.getbbox(text)
    return round(size * width / (box[2] - box[0] + space), 1)


def icon(c, name, x, y, size, color, width=3):
    """Einfache Symbole aus Linien, mittig auf x, y."""
    s = size / 2

    def line(*points):
        c.line([(x + a * s, y + b * s) for a, b in points], color, width, round_ends=True)

    if name == "launch":
        c.poly([(x - 0.55 * s, y - 0.8 * s), (x + 0.85 * s, y), (x - 0.55 * s, y + 0.8 * s)], color)
    elif name == "more":
        for v in (-0.55, 0, 0.55):
            c.circle(x - 0.75 * s, y + v * s, width * 0.8, fill=color)
            line((-0.3, v), (0.85, v))
    elif name == "payloads":
        line((0, -0.85), (0.8, -0.42), (0.8, 0.45), (0, 0.9), (-0.8, 0.45), (-0.8, -0.42), (0, -0.85))
        line((-0.8, -0.42), (0, 0.02), (0.8, -0.42))
        line((0, 0.02), (0, 0.9))
    elif name == "emummc":
        line((-0.62, -0.85), (0.3, -0.85), (0.62, -0.5), (0.62, 0.85), (-0.62, 0.85), (-0.62, -0.85))
        for v in (-0.3, 0, 0.3):
            line((v, -0.5), (v, -0.2))
    elif name == "tools":
        pts = [(0.9 * math.cos(math.radians(a)), 0.9 * math.sin(math.radians(a))) for a in range(0, 361, 60)]
        line(*pts)
        c.circle(x, y, 0.36 * s, line=color, width=width)
    elif name == "settings":
        for v, k in ((-0.55, 0.3), (0, -0.35), (0.55, 0.1)):
            line((-0.85, v), (0.85, v))
            c.circle(x + k * s, y + v * s, width * 1.7, fill=color)
    elif name in ("reload", "reboot"):
        c.arc(x, y, 0.8 * s, -40, 270, color, width)
        tip = (x + 0.8 * s * math.cos(math.radians(-40)), y + 0.8 * s * math.sin(math.radians(-40)))
        if name == "reboot":
            c.arc(x, y, 0.28 * s, 0, 360, color, width)
        c.poly([(tip[0] - 0.42 * s, tip[1] - 0.02 * s), (tip[0] + 0.24 * s, tip[1] + 0.3 * s), (tip[0] + 0.2 * s, tip[1] - 0.42 * s)], color)
    elif name == "off":
        c.arc(x, y + 0.08 * s, 0.75 * s, -52, 232, color, width)
        line((0, -0.9), (0, -0.05))
