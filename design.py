"""Zeichnet alle Grafiken des Packs: Bootlogos, Nyx-Hintergrund und Icons."""
import io
import math
import random
import struct
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

NIGHT = (8, 8, 8)
EMBER = (242, 122, 26)
CLAY = (158, 74, 20)
CORE = (250, 196, 140)
BONE = (242, 237, 232)
ASH = (163, 155, 147)
FONT = Path(__file__).parent / "assets" / "MuseoModerno.ttf"
SCALE = 4


def galaxy(width, height, radius, count, dot, background=NIGHT, colors=(CORE, EMBER, CLAY), center=None):
    """Spiralgalaxie aus einzelnen Punkten, gestreut entlang zweier logarithmischer Arme."""
    rng = random.Random(11)
    big = Image.new("RGBA", (width * SCALE, height * SCALE), (*background, 255) if background else (0, 0, 0, 0))
    draw = ImageDraw.Draw(big)
    cx, cy = center or (width / 2, height / 2)
    tilt = math.radians(-27)
    cells = {}

    for _ in range(count):
        kind = rng.random()
        flat = 0.42
        if kind < 0.20:  # Kern
            r, angle, flat = radius * abs(rng.gauss(0, 0.085)), rng.uniform(0, math.tau), 0.58
        elif kind < 0.90:  # Arme
            r = radius * (0.07 + 0.93 * rng.random() ** 1.25)
            angle = rng.choice((0, math.pi)) + 2.03 * math.log(r / (radius * 0.07))
            angle += rng.gauss(0, 0.17 + 0.10 * (1 - r / radius))
            r *= 1 + rng.gauss(0, 0.03)
        else:  # lose Sterne dazwischen
            r, angle = radius * 1.05 * rng.random() ** 0.7, rng.uniform(0, math.tau)
        x, y = r * math.cos(angle), r * math.sin(angle) * flat
        px = cx + x * math.cos(tilt) - y * math.sin(tilt)
        py = cy + x * math.sin(tilt) + y * math.cos(tilt)
        size = dot * (rng.uniform(0.55, 1.0) + (0.9 if rng.random() < 0.035 else 0))

        # Punkte dürfen sich nicht berühren, sonst verklumpt die Zeichnung.
        cell = (int(px / 4), int(py / 4))
        near = (q for i in (-1, 0, 1) for j in (-1, 0, 1) for q in cells.get((cell[0] + i, cell[1] + j), ()))
        if any((px - qx) ** 2 + (py - qy) ** 2 < (size + qs) ** 2 * 1.05 for qx, qy, qs in near):
            continue
        cells.setdefault(cell, []).append((px, py, size))
        far = min(r / radius, 1)
        color = colors[0] if far < 0.09 else colors[1] if rng.random() > far * 0.75 else colors[2]
        draw.ellipse([v * SCALE for v in (px - size, py - size, px + size, py + size)], fill=color)
    return big.resize((width, height), Image.LANCZOS)


def font(size, weight):
    face = ImageFont.truetype(str(FONT), size)
    face.set_variation_by_axes([weight])
    return face


def boot_image(name=None, version=None):
    """Mit Name und Version für hekate, ohne Text für die Stufen danach."""
    image = galaxy(1280, 720, 265, 13000, 1.25, center=(640, 310 if name else 360))
    draw = ImageDraw.Draw(image)
    if name:
        draw.text((640, 560), name, font=font(68, 700), fill=BONE, anchor="ms")
    if version:
        draw.text((1280 - 40, 720 - 36), version, font=font(20, 600), fill=ASH, anchor="rs")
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
    pixels = galaxy(308, 350, 146, 5200, 0.95, background=None).tobytes()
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
    yield "emummc_nobox", galaxy(192, 192, 88, 2400, 0.95, background=None)
    for name, paint in (("overclock", _gauge), ("repair", _repair), ("files", _files), ("key", _key), ("chip", _chip), ("pulse", _pulse)):
        yield f"{name}_nobox", _icon(paint)


def nyx_background():
    # Sehr zurückhaltend, damit die Menütexte lesbar bleiben.
    return galaxy(1280, 720, 420, 16000, 1.5, colors=((52, 34, 20), (38, 26, 17), (26, 20, 16)), center=(960, 430))


if __name__ == "__main__":
    out = Path("dist/design")
    out.mkdir(parents=True, exist_ok=True)
    boot_image("Vela", "2026.01.01").convert("RGB").save(out / "bootlogo.png")
    boot_image().convert("RGB").save(out / "logo.png")
    nyx_background().convert("RGB").save(out / "nyx.png")
    system = Image.new("RGBA", (308, 350), (0, 0, 0, 255))
    system.alpha_composite(galaxy(308, 350, 146, 5200, 0.95, background=None))
    system.convert("RGB").save(out / "system.png")
    sheet = Image.new("RGBA", (192 * 7, 192), (*NIGHT, 255))
    for i, (_, icon) in enumerate(icons()):
        sheet.alpha_composite(icon, (192 * i, 0))
    sheet.convert("RGB").save(out / "icons.png")
