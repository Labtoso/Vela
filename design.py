"""Zeichnet alle Grafiken des Packs: Bootlogos, Nyx-Hintergrund und Icons."""
import io
import math
import struct
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

NIGHT = (8, 8, 8)
EMBER = (242, 122, 26)
CLAY = (158, 74, 20)
CORE = (250, 196, 140)
BONE = (242, 237, 232)
ASH = (163, 155, 147)
FONT = Path(__file__).parent / "assets" / "Megrim.ttf"
SCALE = 4


def galaxy(width, height, radius, background=NIGHT, colors=(CORE, EMBER, CLAY), center=None):
    """Spiralgalaxie aus wenigen geschwungenen Flächen, zwei gleiche Arme um einen Kern."""
    big = Image.new("RGBA", (width * SCALE, height * SCALE), (*background, 255) if background else (0, 0, 0, 0))
    draw = ImageDraw.Draw(big)
    cx, cy = center or (width / 2, height / 2)
    unit = radius / 262
    tilt = math.radians(-25)

    def place(r, angle):
        x, y = r * math.cos(angle) * unit, r * math.sin(angle) * 0.5 * unit
        return ((cx + x * math.cos(tilt) - y * math.sin(tilt)) * SCALE,
                (cy + x * math.sin(tilt) + y * math.cos(tilt)) * SCALE)

    # Winkel und Radius am Anfang und Ende, größte Breite, Farbe.
    strokes = ((0.2, 4.3, 58, 262, 27, colors[1]), (1.5, 4.7, 66, 214, 9, colors[2]), (-0.6, 1.9, 44, 92, 8, colors[2]))
    for arm in (0, math.pi):
        for a0, a1, r0, r1, thick, color in strokes:
            outer, inner = [], []
            for step in range(300):
                t = step / 299
                angle = arm + a0 + (a1 - a0) * t
                r = r0 + (r1 - r0) * t ** 1.15
                half = thick * math.sin(math.pi * t ** 0.62) ** 1.1 / 2 if 0 < t < 1 else 0
                outer.append(place(r + half, angle))
                inner.append(place(r - half, angle))
            draw.polygon(outer + inner[::-1], fill=color)
    core = 19 * unit
    draw.ellipse([v * SCALE for v in (cx - core, cy - core, cx + core, cy + core)], fill=colors[0])
    return big.resize((width, height), Image.LANCZOS)


def boot_image(name=None, version=None):
    """Mit Name und Version für hekate, ohne Text für die Stufen danach."""
    image = galaxy(1280, 720, 262, center=(640, 290 if name else 360))
    draw = ImageDraw.Draw(image)
    # Megrim ist sehr dünn, die Kontur hält die Schrift auf dem kleinen Panel lesbar.
    if name:
        draw.text((640, 610), name, font=ImageFont.truetype(str(FONT), 112), fill=BONE, anchor="ms", stroke_width=1)
    if version:
        draw.text((1236, 680), version, font=ImageFont.truetype(str(FONT), 28), fill=ASH, anchor="rs", stroke_width=1)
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


def system_logo_patches(offsets):
    """IPS-Patches, die das Logo beim Systemstart ersetzen (308 x 350, RGBA)."""
    pixels = galaxy(308, 350, 146, background=None).tobytes()
    for build_id, offset in offsets.items():
        out = io.BytesIO()
        out.write(b"PATCH")
        for start in range(0, len(pixels), 0xFFFF):
            chunk = pixels[start:start + 0xFFFF]
            out.write((offset + start).to_bytes(3, "big") + len(chunk).to_bytes(2, "big") + chunk)
        out.write(b"EOF")
        yield build_id, out.getvalue()


def _icon(paint):
    size = 192 * SCALE
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    width = 9 * SCALE

    def line(*points, closed=False):
        pts = [(x * SCALE, y * SCALE) for x, y in points]
        if closed:
            pts.append(pts[0])
        draw.line(pts, fill=EMBER, width=width)
        for x, y in pts:
            draw.ellipse((x - width / 2, y - width / 2, x + width / 2, y + width / 2), fill=EMBER)

    def ring(x, y, r):
        r += 4.5
        draw.ellipse([v * SCALE for v in (x - r, y - r, x + r, y + r)], outline=EMBER, width=width)

    def box(x0, y0, x1, y1, r):
        draw.rounded_rectangle([v * SCALE for v in (x0, y0, x1, y1)], r * SCALE, outline=EMBER, width=width)

    paint(line, ring, box)
    return image.resize((192, 192), Image.LANCZOS)


def _repair(line, ring, box):
    ring(96, 96, 52)
    line((96, 70), (96, 122))
    line((70, 96), (122, 96))


def _files(line, ring, box):
    line((40, 142), (40, 54), (80, 54), (94, 72), (152, 72), (152, 142), closed=True)
    line((68, 106), (124, 106))


def _key(line, ring, box):
    ring(66, 96, 26)
    line((96, 96), (156, 96), (156, 118))
    line((130, 96), (130, 112))


def _chip(line, ring, box):
    box(56, 56, 136, 136, 10)
    for p in (76, 96, 116):
        line((p, 36), (p, 52))
        line((p, 140), (p, 156))
        line((36, p), (52, p))
        line((140, p), (156, p))


def _pulse(line, ring, box):
    line((32, 100), (64, 100), (80, 58), (106, 138), (122, 100), (160, 100))


def _gauge(line, ring, box):
    points = [(96 + 60 * math.cos(math.radians(a)), 112 + 60 * math.sin(math.radians(a))) for a in range(-200, 21, 4)]
    line(*points)
    line((96, 112), (126, 78))


def icons():
    yield "emummc_nobox", galaxy(192, 192, 88, background=None)
    for name, paint in (("overclock", _gauge), ("repair", _repair), ("files", _files), ("key", _key), ("chip", _chip), ("pulse", _pulse)):
        yield f"{name}_nobox", _icon(paint)


def nyx_background():
    # Sehr zurückhaltend, damit die Menütexte lesbar bleiben.
    return galaxy(1280, 720, 420, colors=((52, 34, 20), (38, 26, 17), (26, 20, 16)), center=(960, 430))


if __name__ == "__main__":
    out = Path("dist/design")
    out.mkdir(parents=True, exist_ok=True)
    boot_image("Vela", "1.0.0").convert("RGB").save(out / "bootlogo.png")
    boot_image().convert("RGB").save(out / "logo.png")
    nyx_background().convert("RGB").save(out / "nyx.png")
    system = Image.new("RGBA", (308, 350), (0, 0, 0, 255))
    system.alpha_composite(galaxy(308, 350, 146, background=None))
    system.convert("RGB").save(out / "system.png")
    sheet = Image.new("RGBA", (192 * 7, 192), (*NIGHT, 255))
    for i, (_, icon) in enumerate(icons()):
        sheet.alpha_composite(icon, (192 * i, 0))
    sheet.convert("RGB").save(out / "icons.png")
