"""Zeichnet alle Grafiken des Packs: Bootlogos, Nyx-Hintergrund und Icons."""
import io
import math
import struct
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

NIGHT = (0, 0, 0)  # auf OLED bleiben die Pixel aus
EMBER = (242, 122, 26)
CLAY = (158, 74, 20)
WIRE = (128, 64, 23)
CORE = (250, 196, 140)
BONE = (242, 237, 232)
ASH = (163, 155, 147)
FONT = Path(__file__).parent / "assets" / "Megrim.ttf"
TEXT_FONT = Path(__file__).parent / "assets" / "themes" / "Voltaire.ttf"
SCALE = 4


def shrink(image, edge):
    """Verkleinert mit weichen Kanten. edge ist die Farbe, die halb durchsichtige Ränder annehmen."""
    size = (image.width // SCALE, image.height // SCALE)
    base = Image.new("RGBA", image.size, (*edge, 255))
    base.alpha_composite(image)
    small = base.convert("RGB").resize(size, Image.BOX)
    small.putalpha(image.getchannel("A").resize(size, Image.BOX))
    return small


# Milchstraße von der Seite: Sterne als (x, y, Radius) um den Kern, dazu die Verbindungen.
STARS = (
    (99, -25, 6.9), (-290, -1, 4.3), (-134, 18, 6.7), (34, 22, 8.9), (-210, -2, 7.2), (-252, 5, 6.0),
    (-96, -7, 6.1), (203, -20, 7.3), (5, -65, 6.7), (288, 4, 4.2), (-59, -8, 8.9), (-68, -43, 8.3),
    (134, 27, 6.8), (-164, -4, 7.2), (-66, 26, 4.7), (-14, 71, 6.0), (160, -8, 7.8), (249, 12, 4.0),
    (-33, -44, 5.6), (103, 11, 5.7), (69, 43, 7.1), (46, -15, 6.8), (-102, 33, 6.4), (25, 56, 6.7),
    (197, 21, 5.7), (-131, -20, 5.5), (38, -56, 8.3), (-46, 54, 5.1), (0, 0, 16),
)
LINKS = (
    (0, 16), (0, 19), (0, 21), (0, 26), (1, 5), (2, 6), (2, 13), (2, 22), (2, 25), (3, 20),
    (3, 21), (3, 23), (3, 28), (4, 5), (4, 13), (6, 10), (6, 11), (6, 14), (6, 22), (6, 25),
    (7, 16), (7, 17), (7, 24), (8, 18), (8, 26), (8, 28), (9, 17), (10, 11), (10, 14), (10, 18),
    (10, 28), (11, 18), (12, 16), (12, 19), (12, 24), (13, 25), (14, 22), (14, 27), (15, 23), (15, 27),
    (15, 28), (16, 24), (17, 24), (18, 28), (19, 20), (19, 21), (20, 23), (21, 26), (21, 28), (27, 28),
)


def galaxy(width, height, radius, background=NIGHT, colors=(CORE, EMBER, CLAY, WIRE), center=None, weight=1.0):
    """Zeichnet das Logo. weight verstärkt Punkte und Linien für kleine Größen."""
    big = Image.new("RGBA", (width * SCALE, height * SCALE), (*background, 255) if background else (0, 0, 0, 0))
    draw = ImageDraw.Draw(big)
    cx, cy = center or (width / 2, height / 2)
    unit = radius / 300
    tilt = math.radians(-14)
    core, near, far, wire = colors

    stars = []
    for x, y, size in STARS:
        fade = min(max((abs(x) / 300 - 0.25) / 0.7, 0), 1)
        color = tuple(round(a + (b - a) * fade) for a, b in zip(near, far)) if x or y else core
        stars.append((cx + (x * math.cos(tilt) - y * math.sin(tilt)) * unit,
                      cy + (x * math.sin(tilt) + y * math.cos(tilt)) * unit, size * unit * weight, color))

    for a, b in LINKS:
        (x0, y0, r0, _), (x1, y1, r1, _) = stars[a], stars[b]
        length = math.hypot(x1 - x0, y1 - y0)
        # Die Linien enden kurz vor den Punkten.
        start, end = (r0 + 4 * unit) / length, 1 - (r1 + 4 * unit) / length
        if start < end:
            draw.line([(v0 + (v1 - v0) * t) * SCALE for t in (start, end) for v0, v1 in ((x0, x1), (y0, y1))],
                      fill=wire, width=max(round(2.4 * unit * weight * SCALE), 1))
    for x, y, r, color in stars:
        draw.ellipse([v * SCALE for v in (x - r, y - r, x + r, y + r)], fill=color)
    return shrink(big, wire)


def boot_image(name=None, version=None):
    """Mit Name und Version für hekate, ohne Text für die Stufen danach."""
    image = galaxy(1280, 720, 300, center=(640, 290 if name else 360))
    draw = ImageDraw.Draw(image)
    # Megrim gibt es nur sehr dünn, die Kontur macht die Schrift fett.
    if name:
        face, gap = ImageFont.truetype(str(FONT), 116), 10
        x = 640 - (sum(face.getlength(c) for c in name) + gap * (len(name) - 1)) / 2
        for c in name:
            draw.text((x, 590), c, font=face, fill=BONE, anchor="ls", stroke_width=4)
            x += face.getlength(c) + gap
    if version:
        draw.text((1236, 680), version, font=ImageFont.truetype(str(FONT), 30), fill=ASH, anchor="rs", stroke_width=1.5)
    return image


def bmp32(image):
    """32-Bit-BMP, wie hekate und Nyx es erwarten."""
    image = image.convert("RGBA")
    w, h = image.size
    r, g, b, a = image.transpose(Image.FLIP_TOP_BOTTOM).split()
    pixels = Image.merge("RGBA", (b, g, r, a)).tobytes()
    header = struct.pack("<2sIHHI", b"BM", 54 + len(pixels), 0, 0, 54)
    return header + struct.pack("<IiiHHIIiiII", 40, w, h, 1, 32, 0, len(pixels), 2835, 2835, 0, 0) + pixels


def hekate_logo(name, version):
    # Das Panel ist hochkant verbaut, das Bild liegt deshalb um 90 Grad gedreht.
    return bmp32(boot_image(name, version).transpose(Image.ROTATE_90))


def update_screen(text, note=None):
    """Bild für das Programm in update/. Der Fortschrittsbalken bei y = 610 kommt von dort."""
    image = galaxy(1280, 720, 200, center=(640, 290))
    draw = ImageDraw.Draw(image)
    draw.text((640, 510), text, font=ImageFont.truetype(str(FONT), 46), fill=BONE, anchor="ms", stroke_width=1.6)
    if note:
        draw.text((640, 566), note, font=ImageFont.truetype(str(FONT), 28), fill=ASH, anchor="ms", stroke_width=1)
    return bmp32(image.transpose(Image.ROTATE_90))


def _glyphs(face, stroke, start):
    """Buchstaben einer Schrift als Graustufen, davor die Tabelle mit Maßen und Adressen."""
    letters = " " + "".join(map(chr, range(33, 127))) + "ÄÖÜäöüßè„“"
    table, pixels = b"", b""
    offset = start + 4 + 16 * len(letters)
    for letter in letters:
        left, top, right, bottom = face.getbbox(letter, anchor="ls", stroke_width=stroke)
        left, top, right, bottom = math.floor(left), math.floor(top), math.ceil(right), math.ceil(bottom)
        size = (max(right - left, 0), max(bottom - top, 0)) if letter != " " else (0, 0)
        if all(size):
            image = Image.new("L", size)
            ImageDraw.Draw(image).text((-left, -top), letter, font=face, fill=255, anchor="ls", stroke_width=stroke)
            data = image.tobytes()
        else:
            data = b""
        table += struct.pack("<4H2hI", ord(letter), *size, round(face.getlength(letter)), left, top, offset + len(pixels))
        pixels += data
    return struct.pack("<HH", len(letters), 0) + table + pixels


def card_picture(back, line, accent):
    """Eine SD-Karte statt der Galaxie, für das Update-Programm ohne Theme."""
    z = 3
    image = Image.new("RGB", (600 * z, 540 * z), back)
    draw = ImageDraw.Draw(image)
    shape = [(190, 110), (350, 110), (410, 170), (410, 430), (190, 430)]
    draw.line([(x * z, y * z) for x, y in shape + shape[:2]], fill=line, width=8 * z, joint="curve")
    for x in (225, 260, 295, 330):
        draw.rectangle((x * z, 140 * z, (x + 14) * z, 190 * z), fill=accent)
    return image.resize((600, 540), Image.LANCZOS)


def installer_assets(back=NIGHT, text=BONE, soft=ASH, accent=EMBER, track=(42, 38, 35), on_accent=NIGHT, colors=(CORE, EMBER, CLAY, WIRE),
                     emblem=None, faces=None, motion=None):
    """Alles, was update/quelle/oberflaeche.c zum Zeichnen braucht: Farben, Logo, Schriften und Formen."""
    out = bytearray(76)

    def add(data):
        out.extend(b"\0" * (-len(out) % 4))
        start = len(out)
        out.extend(data)
        return start

    def argb(color):
        return 0xFF000000 | color[0] << 16 | color[1] << 8 | color[2]

    # Der Ausschnitt mit dem Logo. Jeder Bildpunkt weiß, ab wie viel Prozent er leuchtet.
    area, center, radius = (20, 90, 600, 540), (300, 270), 270
    logo = (emblem or galaxy(*area[2:], radius, background=back, colors=colors, center=center)).convert("RGB")
    order = bytearray()
    pixels = logo.tobytes()
    for i in range(area[2] * area[3]):
        y, x = divmod(i, area[2])
        lit = motion or pixels[i * 3:i * 3 + 3] != bytes(back)
        order.append(min(1 + int(math.hypot(x - center[0], y - center[1]) / radius * 97), 100) if lit else 255)
    r, g, b = logo.split()
    logo_at = add(Image.merge("RGBA", (b, g, r, Image.new("L", logo.size, 255))).tobytes())
    order_at = add(bytes(order))

    fonts = []
    for path, size, weight, stroke in faces or ((FONT, 66, None, 1.6), (TEXT_FONT, 150, None, 0), (TEXT_FONT, 36, None, 0), (TEXT_FONT, 28, None, 0)):
        face = ImageFont.truetype(str(path), size)
        if weight:
            face.set_variation_by_axes(weight if isinstance(weight, list) else [weight])
        out.extend(b"\0" * (-len(out) % 4))
        fonts.append(add(_glyphs(face, stroke, len(out))))

    shapes = []
    for size, radius, fill, line in (((284, 76), 38, 255, 0), ((284, 76), 38, None, 2), ((36, 36), 18, 255, 0)):
        image = Image.new("L", [v * SCALE for v in size])
        ImageDraw.Draw(image).rounded_rectangle((0, 0, size[0] * SCALE - 1, size[1] * SCALE - 1), radius * SCALE, fill=fill,
                                                outline=255, width=line * SCALE)
        shapes.append(add(struct.pack("<HH", *size) + image.resize(size, Image.BOX).tobytes()))

    motion_at = add(motion) if motion else 0
    out[:76] = struct.pack("<4s6I4H10I", b"VUI1", *map(argb, (back, text, soft, accent, track, on_accent)), *area,
                           logo_at, order_at, *fonts, *shapes, motion_at)
    return bytes(out)


def splash(package3):
    """Setzt das reine Logo in den Splash-Bereich von Atmosphères package3."""
    if package3[:4] != b"PK31" or len(package3) != 0x800000:
        raise ValueError("package3 hat ein unbekanntes Format")
    r, g, b, a = boot_image().transpose(Image.ROTATE_90).split()
    raw = Image.merge("RGBA", (b, g, r, a)).tobytes()
    row, pad = 720 * 4, b"\0" * (48 * 4)
    data = b"".join(raw[i:i + row] + pad for i in range(0, len(raw), row))
    assert len(data) == 0x3C0000
    return package3[:0x400000] + data + package3[0x7C0000:]


def system_logo_patches(offsets, logo=None):
    """IPS-Patches, die das Logo beim Systemstart ersetzen (308 x 350, RGBA).

    Deckend auf Schwarz: Durchsichtige Kanten zeigt die Konsole als bunte Ränder.
    """
    pixels = (logo.convert("RGBA") if logo else galaxy(308, 350, 148, weight=1.3)).tobytes()
    if len(pixels) != 308 * 350 * 4:
        raise ValueError("Das System-Logo muss 308 x 350 groß sein")
    for build_id, offset in offsets.items():
        out = io.BytesIO()
        out.write(b"PATCH")
        for start in range(0, len(pixels), 0xFFFF):
            chunk = pixels[start:start + 0xFFFF]
            out.write((offset + start).to_bytes(3, "big") + len(chunk).to_bytes(2, "big") + chunk)
        out.write(b"EOF")
        yield build_id, out.getvalue()


def _icon(paint, color):
    size = 192 * SCALE
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    width = 9 * SCALE

    def line(*points, closed=False):
        pts = [(x * SCALE, y * SCALE) for x, y in points]
        if closed:
            pts.append(pts[0])
        draw.line(pts, fill=color, width=width)
        for x, y in pts:
            draw.ellipse((x - width / 2, y - width / 2, x + width / 2, y + width / 2), fill=color)

    def ring(x, y, r):
        r += 4.5
        draw.ellipse([v * SCALE for v in (x - r, y - r, x + r, y + r)], outline=color, width=width)

    def box(x0, y0, x1, y1, r):
        draw.rounded_rectangle([v * SCALE for v in (x0, y0, x1, y1)], r * SCALE, outline=color, width=width)

    paint(line, ring, box)
    return shrink(image, color)


def _files(line, ring, box):
    line((40, 142), (40, 54), (80, 54), (94, 72), (152, 72), (152, 142), closed=True)
    line((68, 106), (124, 106))


def _chip(line, ring, box):
    box(56, 56, 136, 136, 10)
    for p in (76, 96, 116):
        line((p, 36), (p, 52))
        line((p, 140), (p, 156))
        line((36, p), (52, p))
        line((140, p), (156, p))


def _pulse(line, ring, box):
    line((32, 100), (64, 100), (80, 58), (106, 138), (122, 100), (160, 100))


def _hekate(name, color):
    """Symbole aus hekate (nyx/resources), eingefärbt. In assets/hekate liegt nur ihre Deckkraft."""
    image = Image.new("RGBA", (192, 192), (*color, 0))
    image.putalpha(Image.open(Path(__file__).parent / "assets/hekate" / f"{name}.png").convert("L"))
    return image


def _picks(color):
    """Ein Fächer aus Dietrichen für Lockpick."""
    size = 192 * SCALE
    image = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(image)
    foot = (38, 162)
    tips = ("ball", "snake", "hook", "curve", "wave", "saw", "flat")

    def at(angle, along, side=0.0):
        a = math.radians(angle)
        return ((foot[0] + along * math.sin(a) + side * math.cos(a)) * SCALE, (foot[1] - along * math.cos(a) + side * math.sin(a)) * SCALE)

    def dot(x, y, r):
        draw.ellipse([x - r * SCALE, y - r * SCALE, x + r * SCALE, y + r * SCALE], fill=255)

    draw.polygon([at(0, 0, -5), at(0, 62, -5), *(at(a, 62) for a in range(0, 61, 5)), at(60, 62, 5), at(60, 0, 5)], fill=255)
    dot(*at(0, 0), 5)
    for number, tip in enumerate(tips):
        angle = number * 10
        draw.polygon([at(angle, 40, -4.6), at(angle, 88, -4.6), at(angle, 88, 4.6), at(angle, 40, 4.6)], fill=255)
        dot(*at(angle, 88), 4.6)
        draw.polygon([at(angle, 88, -2.4), at(angle, 140, -1.3), at(angle, 140, 1.3), at(angle, 88, 2.4)], fill=255)
        if tip == "ball":
            dot(*at(angle, 141), 3.4)
        elif tip == "snake":
            dot(*at(angle, 137), 3.6)
            dot(*at(angle, 144), 2.8)
        elif tip == "hook":
            draw.polygon([at(angle, 134, -1.3), at(angle, 145, -5), at(angle, 143, 1.3)], fill=255)
        elif tip == "curve":
            draw.line([at(angle, 138 + 12 * math.sin(t / 10), -8 * (1 - math.cos(t / 10))) for t in range(16)], fill=255, width=round(2.6 * SCALE), joint="curve")
        elif tip == "wave":
            draw.line([at(angle, 126 + t, 1.8 * math.sin(t / 2.2)) for t in range(21)], fill=255, width=round(2.8 * SCALE), joint="curve")
        elif tip == "saw":
            for t in range(4):
                draw.polygon([at(angle, 118 + t * 6, 0), at(angle, 122 + t * 6, -4.4), at(angle, 124 + t * 6, 0)], fill=255)
            dot(*at(angle, 141), 1.6)
        else:
            draw.polygon([at(angle, 128, -1.3), at(angle, 146, -3.2), at(angle, 146, 1.3)], fill=255)
    result = Image.new("RGBA", (192, 192), (*color, 0))
    result.putalpha(image.resize((192, 192), Image.BOX))
    return result


def icons(color=EMBER, colors=(CORE, EMBER, CLAY, WIRE)):
    yield "emummc_nobox", galaxy(192, 192, 92, background=None, weight=1.6, colors=colors)
    yield "ofw_nobox", _hekate("icon_switch", color)
    for name in ("repair", "update"):
        yield f"{name}_nobox", _hekate("icon_payload", color)
    yield "key_nobox", _picks(color)
    for name, paint in (("files", _files), ("chip", _chip), ("pulse", _pulse)):
        yield f"{name}_nobox", _icon(paint, color)


def nyx_background():
    # Sehr zurückhaltend, damit die Menütexte lesbar bleiben.
    return galaxy(1280, 720, 420, colors=((52, 34, 20), (38, 26, 17), (26, 20, 16), (30, 21, 15)), center=(960, 430))


if __name__ == "__main__":
    out = Path("dist/design")
    out.mkdir(parents=True, exist_ok=True)
    boot_image("Vela", "1.0.1").convert("RGB").save(out / "bootlogo.png")
    boot_image().convert("RGB").save(out / "logo.png")
    nyx_background().convert("RGB").save(out / "nyx.png")
    galaxy(308, 350, 148, weight=1.3).convert("RGB").save(out / "system.png")
    symbols = list(icons())
    sheet = Image.new("RGBA", (192 * len(symbols), 192), (*NIGHT, 255))
    for i, (_, icon) in enumerate(symbols):
        sheet.alpha_composite(icon, (192 * i, 0))
    sheet.convert("RGB").save(out / "icons.png")
