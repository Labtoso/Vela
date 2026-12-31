"""Zeichen und Bewegung der Themes Krokus, Samt, Flut, Vinyl und Mobile.

Jedes Motiv ist eine Funktion (c, t, x, y, r, k, strong): Mitte, halbe Größe, Stelle im Ablauf und wie kräftig
es sich vom Hintergrund abhebt. Startseite, Startbild, Overlay, Update-Programm und Zeichen nehmen dieselbe.
leben.py baut daraus die Flächen für das HOME-Menü.
"""
import math

import numpy as np
from PIL import Image, ImageDraw

from leinwand import Canvas, mix, rgb

TAU = 2 * math.pi

# ---------------------------------------------------------------- Krokus

BLUETE, AUSSEN, SAFRAN = 0xB596E6, 0x7A58AE, 0xF2A52E


def petal(n=36):
    """Umriss eines Blatts: Breite -1 bis 1, Länge 0 bis 1, am breitesten über der Mitte."""
    right = [(math.sin(math.pi * (i / n) ** 1.35) ** 0.85, i / n) for i in range(n + 1)]
    return right + [(-a, b) for a, b in reversed(right)]


def opening(k, ring):
    """Breite, Länge und Drehung der Blätter. ring 0: außen, 1: innen."""
    a = TAU * k - 0.9 * ring
    return 0.90 - 0.12 * math.cos(a), 0.95 - 0.05 * math.cos(a), (9 if ring else -7) * math.sin(TAU * k) + 30 * ring


VEINS = ((-0.5, 0.60), (-0.24, 0.76), (0, 0.82), (0.24, 0.76), (0.5, 0.60))


def vein(place, end):
    return [(place * math.sin(math.pi * (end * i / 14) ** 1.35) ** 0.85 * 0.9, end * i / 14) for i in range(2, 15)]


def krokus(c, t, x, y, r, k, strong=1.0):
    for ring, tone in ((0, AUSSEN), (1, BLUETE)):
        wide, high, turn = opening(k, ring)
        length, half = r * high * (1 if ring == 0 else 0.86), r * 0.31 * wide
        for i in range(6):
            a = math.radians(60 * i + turn)

            def put(points):
                return [(x + u * half * math.cos(a) + v * length * math.sin(a), y + u * half * math.sin(a) - v * length * math.cos(a)) for u, v in points]

            c.poly(put(petal()), mix(t.bg, mix(tone, t.bg, 0.10 * (i % 2)), strong))
            for place, end in VEINS:
                c.line(put(vein(place, end)), mix(t.bg, mix(tone, 0xFFFFFF if ring else 0x2A1840, 0.28), strong), max(r * 0.008, 0.8))
    c.circle(x, y, r * 0.13, fill=mix(t.bg, 0x3A2358, strong))
    for i in range(3):
        a = math.radians(120 * i - 14 * math.sin(TAU * k))
        tip = (x + r * 0.27 * math.sin(a), y - r * 0.27 * math.cos(a))
        c.line([(x, y), tip], mix(t.bg, SAFRAN, strong), r * 0.045, round_ends=True)
        c.circle(*tip, r * 0.052, fill=mix(t.bg, SAFRAN, strong))


# ---------------------------------------------------------------- Samt

STOFF, FALTE = 0x7440CC, 0x24104A


def fold(v):
    """Helligkeit quer über eine Falte: weicher Rücken, dunkle Kehle."""
    return math.sin(math.pi * v) ** 1.6


def curtain(c, t, x0, x1, y0, y1, n, k, strong=1.0, sway=0.16, hem=True):
    """Vorhang aus n Falten. Unten schwingt er weiter aus als oben."""
    step, cuts = (x1 - x0) / n, 14

    def edge(i, low):
        if i in (0, n) and not low:
            return x0 + i * step
        return x0 + (i + sway * (1 if low else 0.3) * math.sin(TAU * k + 0.75 * i)) * step

    for i in range(n):
        top, low = (edge(i, 0), edge(i + 1, 0)), (edge(i, 1), edge(i + 1, 1))
        for j in range(cuts):
            a, b = j / cuts, (j + 1) / cuts
            light = fold((a + b) / 2)
            at = lambda pair, v: pair[0] + (pair[1] - pair[0]) * v
            ends = [y1 + step * 0.22 * fold(v) for v in (a, b)]
            c.poly([(at(top, a), y0), (at(top, b) + 0.6, y0), (at(low, b) + 0.6, ends[1]), (at(low, a), ends[0])],
                   mix(t.bg, mix(FALTE, STOFF, light), strong))
            if hem:
                thick = step * 0.16
                c.poly([(at(low, a), ends[0] - thick * 1.9), (at(low, b) + 0.6, ends[1] - thick * 1.9), (at(low, b) + 0.6, ends[1] - thick * 0.9),
                        (at(low, a), ends[0] - thick * 0.9)], mix(t.bg, mix(0x8A4A3C, t.accent, light), strong))


def samt(c, t, x, y, r, k, strong=1.0):
    curtain(c, t, x - r * 0.86, x + r * 0.86, y - r * 0.80, y + r * 0.68, 6, k, strong)
    c.line([(x - r * 0.95, y - r * 0.82), (x + r * 0.95, y - r * 0.82)], mix(t.bg, t.accent, strong), max(r * 0.06, 2), round_ends=True)


# ---------------------------------------------------------------- Flut

def crest(u):
    """Eine Welle über u = 0 bis 1, Höhe etwa -1 bis 1. Die Kämme sind spitzer als die Täler."""
    return 0.78 * np.cos(TAU * u) + 0.24 * np.cos(2 * TAU * u - 0.5) + 0.07 * np.cos(3 * TAU * u - 1.1)


# Je Schicht von hinten nach vorn: Richtung, Versatz, Höhe der Welle, Deckkraft des Wassers.
LAYERS = ((1, 0.10, 0.9, 0.50), (-1, 0.55, 1.0, 0.36), (1, 0.30, 1.15, 0.24), (-1, 0.82, 1.3, 0.13))


def sea(c, t, x0, x1, y0, y1, period, high, k, strong=1.0):
    for j, (way, shift, size, deep) in enumerate(LAYERS):
        base = y0 + high * 1.2 + (y1 - y0 - high * 1.2) * j / len(LAYERS) + high * 0.25 * math.sin(TAU * k + 1.6 * j)
        xs = np.linspace(x0, x1, 161)
        line = [(float(x), float(base - high * size * crest((x - x0) / period - way * k + shift))) for x in xs]
        c.poly([(x0, y1)] + line + [(x1, y1)], mix(t.bg, t.accent, deep * strong))
        c.line(line, mix(t.bg, t.accent, (0.95 - 0.13 * j) * strong), max(high * 0.09, 1.6))


def flut(c, t, x, y, r, k, strong=1.0):
    """Wasser in einem runden Ausschnitt."""
    size = math.ceil(2 * r)
    inner = Canvas(size, size, t.bg, zoom=c.z)
    sea(inner, t, 0, size, r * 0.42, size, 2 * r, r * 0.19, k, strong)
    mask = Image.new("L", inner.image.size)
    ImageDraw.Draw(mask).ellipse((0, 0, 2 * r * c.z - 1, 2 * r * c.z - 1), fill=255)
    c.image.paste(inner.image, (round((x - r) * c.z), round((y - r) * c.z)), mask)
    c.circle(x, y, r, line=mix(t.bg, t.accent, strong), width=max(r * 0.045, 2))


# ---------------------------------------------------------------- Vinyl

LACK, RILLE, GLANZ = 0x0B0706, 0x2C201C, 0x6B554C


def label(c, t, x, y, r, turn, strong=1.0):
    dark, pink = mix(t.bg, 0x4A1F2A, strong), mix(t.bg, t.accent, strong)
    c.circle(x, y, r, fill=pink)
    c.circle(x, y, r * 0.86, line=dark, width=max(r * 0.02, 0.8))
    spot = lambda a, d: (x + d * r * math.cos(math.radians(a + turn)), y + d * r * math.sin(math.radians(a + turn)))
    # Ein halber Kreis und zwei Zeilen, daran sieht man die Drehung.
    c.poly([spot(180 + i * 9, 0.68) for i in range(21)], dark)
    for low, half in ((0.38, 0.46), (0.56, 0.28)):
        a, b = (spot(math.degrees(math.atan2(low, side * half)), math.hypot(low, half)) for side in (-1, 1))
        c.line([a, b], dark, r * 0.075, round_ends=True)
    c.circle(x, y, r * 0.17, fill=pink)
    c.circle(x, y, r * 0.065, fill=t.bg)


def grooves(c, t, x, y, r, strong=1.0):
    """Rillen vom Rand bis zum Etikett, dazwischen die Pausen zwischen den Stücken."""
    for i in range(34):
        d = 0.97 - i * 0.0182
        if i in (8, 19, 27):
            continue
        c.circle(x, y, r * d, line=mix(t.bg, RILLE, strong), width=max(r * 0.0045, 0.7))


def arm(c, t, x, y, r, k, strong=1.0):
    """Tonarm rechts oben. Er wippt mit der Platte."""
    px, py, a = x + r * 1.12, y - r * 0.74, math.radians(118 + 1.4 * math.sin(2 * TAU * k))
    ex, ey = px + r * 0.98 * math.cos(a), py + r * 0.98 * math.sin(a)
    tone = mix(t.bg, t.text, 0.85 * strong)
    c.line([(px, py), (ex, ey)], tone, r * 0.026)
    c.line([(ex, ey), (ex + r * 0.15 * math.cos(a + 0.4), ey + r * 0.15 * math.sin(a + 0.4))], tone, r * 0.07)
    c.circle(px, py, r * 0.095, fill=mix(t.bg, t.line, strong))
    c.circle(px, py, r * 0.045, fill=tone)


def vinyl(c, t, x, y, r, k, strong=1.0, needle=False):
    c.circle(x, y, r, fill=mix(t.bg, LACK, strong))
    for middle, wide, light in ((-52, 34, 0.25), (-52, 18, 0.45), (128, 34, 0.25), (128, 18, 0.45)):
        c.pie(x, y, r * 0.985, middle - wide / 2, middle + wide / 2, mix(t.bg, mix(LACK, GLANZ, light), strong))
    grooves(c, t, x, y, r, strong)
    c.circle(x, y, r * 0.355, fill=mix(t.bg, LACK, strong))
    label(c, t, x, y, r * 0.335, 360 * k, strong)
    if needle:
        arm(c, t, x, y, r, k, strong)


# ---------------------------------------------------------------- Mobile

ZIEGEL, PETROL, OCKER = 0xC8573A, 0x2F929B, 0xD3A23C

# Stab: Länge links und rechts, Takt, dann je Seite Fadenlänge und was daran hängt. Scheibe: Breite, Höhe, Farbe, Takt.
TREE = (330, 300, 0.0,
        66, (120, 150, 3.9, 76, (44, 44, PETROL, 0.6), 120, (58, 58, None, 2.0)),
        46, (165, 215, 1.3, 104, (54, 54, ZIEGEL, 4.4),
             44, (105, 140, 2.6, 118, (40, 40, OCKER, 1.1),
                  52, (62, 84, 4.9, 54, (24, 24, ZIEGEL, 3.0), 92, (32, 32, PETROL, 5.2)))))


def spin(k, phase, most=52):
    """Wie breit ein Stab oder eine Scheibe erscheint, während sie sich am Faden dreht."""
    return math.cos(math.radians(most * math.sin(TAU * k + phase)))


def hang(c, t, node, x, y, u, k, strong, thread, longer=0):
    wire = mix(t.bg, t.text, 0.8 * strong)
    if len(node) == 4:
        w, h, tone, phase = node
        half = w * u * spin(k, phase, 68)
        c.poly([(x + half * math.cos(a), y + h * u + h * u * math.sin(a)) for a in (TAU * i / 60 for i in range(60))],
               mix(t.bg, t.accent if tone is None else tone, strong))
        return
    left, right, phase, *sides = node
    s = spin(k, phase)
    ends = (x - left * u * s, x + right * u * s)
    for end, drop, child in zip(ends, sides[::2], sides[1::2]):
        drop += longer if len(child) == 4 else 0
        c.line([(end, y), (end, y + drop * u)], wire, thread * 0.6)
        hang(c, t, child, end, y + drop * u, u, k, strong, thread, longer)
    c.line([(ends[0], y), (ends[1], y)], wire, thread * 1.5, round_ends=True)


def mobile(c, t, x, y, r, k, strong=1.0):
    """Für kleine Bilder nur der rechte Ast, groß gezeichnet."""
    u, top = r / 262, y - r * 0.62
    c.line([(x - 30 * u, y - r), (x - 30 * u, top)], mix(t.bg, t.text, 0.8 * strong), max(r * 0.012, 1.2))
    hang(c, t, TREE[6], x - 30 * u, top, u * 0.72, k, strong, max(r * 0.02, 1.6))


def whole_mobile(c, t, x, top, u, k, strong=1.0, above=60, longer=0):
    """longer verlängert die Fäden der Scheiben. Im HOME-Menü hängen sie so unter den Spielen."""
    c.line([(x, top - above), (x, top)], mix(t.bg, t.text, 0.8 * strong), 1.4)
    hang(c, t, TREE, x, top, u, k, strong, 2.4, longer)


MOTIVE = {"krokus": krokus, "samt": samt, "flut": flut, "vinyl": vinyl, "mobile": mobile}
