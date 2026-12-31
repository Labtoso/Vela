"""Die Themes des Packs: elf für alles zusammen (KOMPLETT) und fünf nur für hekate (HEKATE).

Aufruf zum Ansehen: python themen.py [Name ...] -> dist/themes/
"""
import functools
import io
import json
import math
import os
import random
import re
import struct
import sys
import zipfile
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps

import bewegung
import design
import klaenge
import leben
import menue
import motive
import vorrat
from leinwand import Canvas, fit, font, icon, mix, rgb, width_of

TOP, BOTTOM = 64, 656  # dazwischen gehört hekate die Startseite

MEGRIM = ("Megrim.ttf",)
VOLTAIRE = ("themes/Voltaire.ttf",)
SOMETYPE = ("themes/SometypeMono.ttf", 500)
SOMETYPE_BOLD = ("themes/SometypeMono.ttf", 600)
FAMILJEN = ("themes/FamiljenGrotesk.ttf", 500)
FAMILJEN_BOLD = ("themes/FamiljenGrotesk.ttf", 650)
KRONA = ("themes/KronaOne.ttf",)
SCHIBSTED = ("themes/SchibstedGrotesk.ttf", 500)
SCHIBSTED_BOLD = ("themes/SchibstedGrotesk.ttf", 700)
JOST = ("themes/Jost.ttf", 500)
JOST_BOLD = ("themes/Jost.ttf", 600)
TECH = ("themes/ShareTechMono.ttf",)
B612 = ("themes/B612Mono.ttf",)
B612_BOLD = ("themes/B612Mono-Bold.ttf",)
ROZHA = ("themes/RozhaOne.ttf",)
NEWS = ("themes/Newsreader.ttf", 560, 20)
JERSEY = ("themes/Jersey10.ttf",)
JERSEY_GRID = 56 / 3  # hier ist ein Kästchen der Schrift genau ein Bildpunkt
ARCHIVO = ("themes/Archivo.ttf", 620, 100)
ARCHIVO_WIDE = ("themes/Archivo.ttf", 880, 125)
DOTGOTHIC = ("themes/DotGothic16.ttf",)
ALICE = ("themes/Alice.ttf",)
LIMELIGHT = ("themes/Limelight.ttf",)
FEDERO = ("themes/Federo.ttf",)
TENOR = ("themes/TenorSans.ttf",)
RIGHTEOUS = ("themes/Righteous.ttf",)
JOSEFIN = ("themes/JosefinSans.ttf", 500)
JOSEFIN_BOLD = ("themes/JosefinSans.ttf", 650)


@dataclass
class Theme:
    name: str
    title: str
    bg: int
    panel: int
    button: int
    press: int
    line: int
    text: int
    hint: int
    accent: int
    on_accent: int
    ui: tuple                 # Schrift der Menüs
    home: callable            # zeichnet die Startseite, gibt die Tastflächen zurück
    back: callable            # Hintergrund der übrigen Seiten
    boot: callable            # Bild beim Einschalten
    mono: tuple = TECH
    recolor: int = 0          # 1: helle Farben abdunkeln, 2: nur Töne der Akzentfarbe
    radius: int = 6
    border: int = 0
    opa: int = 190
    tab: int = 0
    bars: int = 1


def rows(c, t, entries, spec, size, x, y, step, width, color=None, icons=0):
    """Untereinander stehende Einträge. Gibt die Tastflächen zurück."""
    areas = {}
    for i, (key, label) in enumerate(entries):
        base = y + i * step
        if icons:
            icon(c, key, x + icons / 2, base - size * 0.33, icons, t.accent, 2.4)
        c.text(x + (icons + 16 if icons else 0), base, label, spec, size, color or t.text)
        areas[key] = (x - 14, round(base - size * 0.33 - step / 2), width, step)
    return areas


def choose(c, t, areas, keys=None, inset=4, radius=None, back=None, ink=None, to_back=None, to_ink=None, box=None):
    """Legt fest, wie Knöpfe aussehen, wenn sie gewählt sind: Grund und Zeichnung bekommen in der Fläche andere Farben."""
    for key in keys or areas:
        x, y, w, h = box or (areas[key][0] + inset, areas[key][1] + inset, areas[key][2] - 2 * inset, areas[key][3] - 2 * inset)
        r = min(t.radius if radius is None else radius, w // 2, h // 2)
        tones = (t.bg if back is None else back, t.text if ink is None else ink,
                 t.accent if to_back is None else to_back, t.on_accent if to_ink is None else to_ink)
        c.picks[key] = (*(round(v) for v in (x, y, w, h, r)), *tones)
    return areas


FOOT = (("settings", "Nyx Settings"), ("tools", "Tools"), ("reload", "Reload"), ("reboot", "Reboot"), ("off", "Power Off"))


def foot(c, t, spec, size=23, y=628, left=56, right=1224, keys=FOOT, color=None, icons=20, split=2, height=60, back=None, to_back=None, to_ink=None):
    """Die kleinen Knöpfe am unteren Rand, split Stück links, der Rest rechts."""
    areas, gap, pad = {}, 38, 11
    widths = [width_of(label, spec, size) + (icons + pad if icons else 0) for _, label in keys]
    x = left
    for i, (key, label) in enumerate(keys):
        if i == split:
            x = right - sum(widths[split:]) - gap * (len(keys) - split - 1)
        if icons:
            icon(c, key, x + icons / 2, y - size * 0.34, icons, color or t.text, 2)
        c.text(x + (icons + pad if icons else 0), y, label, spec, size, color or t.text)
        areas[key] = (round(x - 16), round(y - size * 0.34 - height / 2), round(widths[i] + 32), height)
        x += widths[i] + gap
    return choose(c, t, areas, inset=8, back=back, ink=color, to_back=to_back, to_ink=to_ink)


# ---------------------------------------------------------------- Vela

def living_galaxy(c, k, x, y, radius, weight=1.0, light=1.0):
    """Das Logo als räumliches Gebilde: Es schwenkt um den Kern, Licht läuft vom Kern nach außen."""
    unit = radius / 300
    star, near_tone, far_tone, wire = (mix(0, v, light) for v in (design.CORE, design.EMBER, design.CLAY, design.WIRE))
    swing, tilt = 0.62 * math.sin(2 * math.pi * k), math.radians(-14)
    links, reach, open_ends = {}, {28: 0}, [28]
    for a, b in design.LINKS:
        links.setdefault(a, []).append(b)
        links.setdefault(b, []).append(a)
    while open_ends:
        a = open_ends.pop(0)
        for b in links[a]:
            if b not in reach:
                reach[b] = reach[a] + 1
                open_ends.append(b)

    stars = []
    for i, (px, py, size) in enumerate(design.STARS):
        # Die Tiefe steht im Logo nicht, sie ergibt sich aus der Nummer: außen flach, innen dick.
        deep = math.sin(i * 2.4) * (150 - abs(px) * 0.25) if px or py else 0
        fx = px * math.cos(swing) + deep * math.sin(swing)
        fz = deep * math.cos(swing) - px * math.sin(swing)
        near = 1 + fz / 1100
        fx, fy = fx * near, (py + 5 * math.sin(2 * math.pi * k + i)) * near if px or py else py
        fade = min(max((abs(px) / 300 - 0.25) / 0.7, 0), 1)
        color = mix(near_tone, far_tone, fade) if px or py else star
        # Eine Welle vom Kern lässt jeden Stern kurz aufleuchten.
        wave = max(math.cos(2 * math.pi * (k * 3 - reach[i] / 7)), 0) ** 6
        color = mix(color, star, wave * 0.85)
        r = size * unit * weight * near * (1 + 0.22 * wave)
        stars.append((x + (fx * math.cos(tilt) - fy * math.sin(tilt)) * unit, y + (fx * math.sin(tilt) + fy * math.cos(tilt)) * unit, r, color))
    for a, b in design.LINKS:
        if reach[a] > reach[b]:
            a, b = b, a
        (x0, y0, r0, _), (x1, y1, r1, _) = stars[a], stars[b]
        length = math.hypot(x1 - x0, y1 - y0) or 1
        f0, f1 = (r0 + 4 * unit) / length, 1 - (r1 + 4 * unit) / length
        if f0 >= f1:
            continue
        c.line([(x0 + (x1 - x0) * f, y0 + (y1 - y0) * f) for f in (f0, f1)], wire, 2.4 * unit * weight)
        spot = (k * 3 - reach[a] / 7) % 1 * 7
        if spot < 1 and reach[a] != reach[b]:
            g0, g1 = max(spot - 0.3, f0), min(spot + 0.1, f1)
            if g0 < g1:
                c.line([(x0 + (x1 - x0) * f, y0 + (y1 - y0) * f) for f in (g0, g1)], star, 3.4 * unit * weight, round_ends=True)
    for px, py, r, color in stars:
        c.circle(px, py, r, fill=color)


def vela_home(c, t):
    living_galaxy(c, c.k, 846, 272, 370)
    c.text(54, 196, "Vela", MEGRIM, 104, t.text, space=6, stroke=1.7)
    c.circle(82, 322, 27, fill=t.text)
    icon(c, "launch", 83, 322, 22, t.on_accent)
    c.text(128, 346, "Launch", VOLTAIRE, 74, t.text)
    areas = choose(c, t, {"launch": (40, 262, 380, 120)}, to_back=t.bg, to_ink=t.accent)
    for i, (key, label) in enumerate((("more", "More Configs"), ("payloads", "Payloads"), ("emummc", "emuMMC"))):
        x = 56 + i * 396
        c.line([(x, 470), (x + 376, 470)], t.line, 1.5)
        icon(c, key, x + 15, 516, 30, t.accent, 2.6)
        c.text(x + 48, 529, label, VOLTAIRE, 39, t.text)
        areas[key] = (x, 471, 376, 92)
        choose(c, t, areas, (key,), box=(x - 14, 478, 384, 78), radius=14)
    return areas | foot(c, t, VOLTAIRE, 27, 629)


def vela_back(c, t):
    c.paste(design.nyx_background(), 0, 0)


def vela_boot(c, t, name, version):
    c.paste(design.boot_image(name, version), 0, 0)


# ---------------------------------------------------------------- Pulsar

def pulses(c, t, x0, x1, y0, count, step, middle, spread, height, bright, accents=(), back=None, longer=None, width=1.7):
    for i in range(count):
        y = y0 + i * step
        start = x0 if longer is None or i not in longer else longer[i]
        room = y0 + i * step - TOP if c.h == 720 else height * 2
        rnd = random.Random(i * 7 + 3)
        hills = []
        for _ in range(6):
            m, s, a = middle + rnd.gauss(0, 0.30) * spread, spread * rnd.uniform(0.05, 0.13), rnd.uniform(0.25, 1)
            # Jeder Hügel steigt, fällt und wandert in seinem eigenen Takt. Bei k = 0 steht alles wie gezeichnet.
            turn, shift = rnd.choice((1, 1, 2, 3)), rnd.uniform(0, 2 * math.pi)
            swing = math.sin(2 * math.pi * turn * c.k + shift) - math.sin(shift)
            hills.append((m + 0.12 * spread * swing, s, max(a + 0.42 * swing, 0.03)))

        def lift(x):
            total = sum(a * math.exp(-((x - m) / s) ** 2 / 2) for m, s, a in hills)
            ripple = math.sin(x * 0.21 + i - 12 * math.pi * c.k) + math.sin(x * 0.37 + i * 2.3 + 16 * math.pi * c.k)
            return (total * 0.62 + ripple * 0.03) * min(height, room * 0.55) * math.exp(-((x - middle) / spread) ** 4 * 1.6)

        pts = [(start, y)] + [(x, y - lift(x)) for x in range(int(x0), int(x1) + 1, 3)]
        c.poly(pts + [(x1, y + 3), (start, y + 3)], t.bg if back is None else back)
        c.line(pts, t.accent if i in accents else bright, width * (1.7 if i in accents else 1))


def pulsar_home(c, t):
    # Die vier Trennlinien der Liste laufen rechts als Messkurven weiter.
    steps = 27
    lines = {i: 56 for i in (5, 9, 13, 17)}
    pulses(c, t, 560, 1224, 116, 18, steps, 892, 250, 74, mix(t.bg, t.text, 0.78), longer=lines)
    areas = {}
    entries = (("launch", "Launch"), ("more", "More Configs"), ("payloads", "Payloads"), ("emummc", "emuMMC"))
    for i, (key, label) in enumerate(entries):
        y = 116 + (5 + 4 * i) * steps
        c.text(56, y - 26, label, SOMETYPE_BOLD if not i else SOMETYPE, 50 if not i else 40, t.text)
        areas[key] = (42, y - 104, 500, 102)
        choose(c, t, areas, (key,), box=(42, y - 90, 514, 94), radius=0, to_back=t.bg, to_ink=t.accent)
    return areas | foot(c, t, SOMETYPE, 21)


def pulsar_back(c, t):
    pulses(c, t, 700, 1280, 420, 11, 24, 1000, 230, 66, mix(t.bg, t.text, 0.13))


def pulsar_boot(c, t, name, version):
    pulses(c, t, 380, 900, 130, 20, 18, 640, 210, 60, mix(t.bg, t.text, 0.85), accents=(9,), width=2)
    if name:
        c.text(640, 612, name, SOMETYPE_BOLD, 66, t.text, "ms", space=14)
    if version:
        c.text(1236, 680, version, SOMETYPE, 22, t.hint, "rs")


# ---------------------------------------------------------------- Fjell

PEAKS = ((300, 250, 210, 1.0), (930, 170, 170, 0.72), (640, 520, 190, 0.55), (1120, 500, 200, 0.85), (60, 600, 180, 0.45), (560, 100, 130, 0.35))


@functools.lru_cache(maxsize=None)
def _contours(levels, grid=8):
    """Höhenlinien nach dem Prinzip der wandernden Quadrate."""
    def level(x, y):
        z = sum(h * math.exp(-(((x - px) / (s * 1.25)) ** 2 + ((y - py) / s) ** 2)) for px, py, s, h in PEAKS)
        return z + 0.035 * math.sin(x / 61 + y / 83) + 0.03 * math.sin(x / 37 - y / 49)

    cols, lines = 1280 // grid + 1, 720 // grid + 1
    z = [[level(x * grid, y * grid) for x in range(cols)] for y in range(lines)]
    found = []
    for n in range(levels):
        cut = 0.10 + n * 0.98 / levels
        for y in range(lines - 1):
            for x in range(cols - 1):
                corner = ((x, y, z[y][x]), (x + 1, y, z[y][x + 1]), (x + 1, y + 1, z[y + 1][x + 1]), (x, y + 1, z[y + 1][x]))
                hits = []
                for (ax, ay, a), (bx, by, b) in zip(corner, corner[1:] + corner[:1]):
                    if (a < cut) != (b < cut):
                        f = (cut - a) / (b - a)
                        hits.append(((ax + (bx - ax) * f) * grid, (ay + (by - ay) * f) * grid))
                for i in range(0, len(hits) - 1, 2):
                    found.append((n, hits[i], hits[i + 1]))
    return found


def contours(c, color, strong, levels=20):
    for n, a, b in _contours(levels):
        c.line([a, b], strong if n % 5 == 4 else color, 2 if n % 5 == 4 else 1.3, round_ends=True)


def terrain(c, t, light, strong, levels=16):
    """Dieselben Berge als lebendes Gelände: Gipfel wandern, wachsen und sinken, die Höhenlinien fließen."""
    turn = 2 * math.pi * c.k
    y, x = np.mgrid[0:720, 0:1280].astype(np.float32)
    z = np.zeros_like(x)
    for i, (px, py, s, h) in enumerate(PEAKS):
        a = turn + i * 2.1
        mx, my = px + 46 * (math.cos(a) - math.cos(i * 2.1)), py + 30 * (math.sin(a) - math.sin(i * 2.1))
        rise = h * (1 + 0.20 * (math.sin(turn + i * 1.7) - math.sin(i * 1.7)))
        z += rise * np.exp(-(((x - mx) / (s * 1.25)) ** 2 + ((y - my) / s) ** 2))
    z += 0.035 * np.sin(x / 61 + y / 83 + turn) + 0.03 * np.sin(x / 37 - y / 49 - turn)
    # Fünf Stufen je Durchlauf, dann liegt wieder jede fünfte Linie als kräftige da.
    n = (z - 0.10) * levels / 0.98 - 5 * c.k
    dy, dx = np.gradient(n)
    step = np.maximum(np.hypot(dx, dy), 1e-4)
    level = np.rint(n)
    away = np.abs(n - level) / step
    bold = np.mod(level, 5) == 4
    cover = np.clip(np.where(bold, 1.4, 1.05) - away, 0, 1) * (z > 0.10 - 0.98 / levels) * (step < 0.45)
    tone = np.where(bold[..., None], np.float32(mix(t.bg, t.accent, strong)), np.float32(mix(t.bg, t.accent, light)))
    base = np.float32(rgb(t.bg))
    image = Image.fromarray(np.rint(base + (tone - base) * cover[..., None]).astype(np.uint8), "RGB")
    c.image.paste(image.resize(c.image.size, Image.NEAREST))


def fjell_home(c, t):
    terrain(c, t, 0.20, 0.42)
    c.rect(0, 0, 1280, 63, fill=t.bg)
    trail = [(300, 250), (372, 330), (470, 372), (560, 372), (640, 420), (700, 384), (760, 292), (840, 214), (930, 176),
             (1000, 240), (1012, 330), (1060, 420), (1120, 480)]
    smooth = [trail[0]]
    for a, b, d in zip(trail, trail[1:], trail[2:]):
        for k in range(1, 9):
            f = k / 8
            p0, p2 = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), ((b[0] + d[0]) / 2, (b[1] + d[1]) / 2)
            smooth.append(tuple((1 - f) ** 2 * p0[v] + 2 * f * (1 - f) * b[v] + f * f * p2[v] for v in (0, 1)))
    c.dashed(smooth + [trail[-1]], t.accent, 3, 12, 9, shift=-c.k * 6)
    areas = {}
    for key, label, x, y, size in (("launch", "Launch", 300, 250, 58), ("more", "More Configs", 640, 420, 32),
                                   ("payloads", "Payloads", 930, 176, 32), ("emummc", "emuMMC", 1120, 480, 32)):
        w = width_of(label, FAMILJEN_BOLD, size) + size * 1.5
        h = size * 1.75
        top = y + 22
        if key == "launch":
            for ring in (0, 0.5):
                f = (c.k * 4 + ring) % 1
                c.circle(x, y, 14 + 40 * f, line=mix(t.accent, t.bg, f), width=2)
        c.rect(x - w / 2, top, w, h, fill=t.panel, radius=h / 2, line=t.accent, width=2)
        c.text(x, top + h / 2 + size * 0.31, label, FAMILJEN_BOLD, size, t.text, "ms")
        c.poly([(x - 14, y + 10), (x + 14, y + 10), (x, y - 14)] if key == "launch" else
               [(x - 9, y), (x, y - 9), (x + 9, y), (x, y + 9)], t.text)
        areas[key] = (round(x - w / 2 - 8), round(y - 26), round(w + 16), round(h + 56))
        choose(c, t, areas, (key,), box=(x - w / 2 + 2, top + 2, w - 4, h - 4), radius=99, back=t.panel)
    c.rect(0, 588, 1280, 132, fill=t.bg)
    c.line([(0, 588), (1280, 588)], mix(t.bg, t.accent, 0.42), 1.5)
    return areas | foot(c, t, FAMILJEN, 25, 631)


def fjell_back(c, t):
    contours(c, mix(t.bg, t.accent, 0.055), mix(t.bg, t.accent, 0.10))


def fjell_boot(c, t, name, version):
    contours(c, mix(t.bg, t.accent, 0.16), mix(t.bg, t.accent, 0.36))
    for r, tone in ((250, t.bg),):
        c.circle(640, 340, r, fill=tone, line=t.accent, width=4)
    ridge = [(446, 440), (560, 262), (612, 334), (690, 212), (834, 440)]
    c.line(ridge, t.accent, 12, round_ends=True)
    c.line([(640, 290), (690, 212), (742, 294)], t.text, 12, round_ends=True)
    if name:
        c.text(640, 520, name, FAMILJEN_BOLD, 74, t.text, "ms")
    if version:
        c.text(1236, 680, version, FAMILJEN, 25, t.hint, "rs")


# ---------------------------------------------------------------- Iris

def aperture(c, x, y, outer, hole, shades, gap, blades=8, turn=11, width=3):
    """Lamellen einer Blende: Jede Kante der Öffnung läuft bis zum Rand weiter."""
    c.circle(x, y, outer, fill=shades[0])
    corner = [(x + hole * math.cos(math.radians(turn + i * 360 / blades)), y + hole * math.sin(math.radians(turn + i * 360 / blades)))
              for i in range(blades)]
    ends = []
    for i in range(blades):
        (ax, ay), (bx, by) = corner[i - 1], corner[i]
        dx, dy = bx - ax, by - ay
        length = math.hypot(dx, dy)
        dx, dy = dx / length, dy / length
        half = (bx - x) * dx + (by - y) * dy
        reach = -half + math.sqrt(half * half - (hole * hole - outer * outer))
        ends.append((bx + dx * reach, by + dy * reach))
    for i in range(blades):
        a, b = ends[i], ends[(i + 1) % blades]
        start, stop = (math.atan2(p[1] - y, p[0] - x) for p in (a, b))
        if stop < start:
            stop += 2 * math.pi
        rim = [(x + outer * math.cos(start + (stop - start) * k / 24), y + outer * math.sin(start + (stop - start) * k / 24)) for k in range(25)]
        c.poly([corner[i]] + rim + [corner[(i + 1) % blades]], shades[i % len(shades)])
    c.poly(corner, gap)
    for i in range(blades):
        c.line([corner[i - 1], ends[i]], gap, width)


def iris_home(c, t):
    x, y = 640, 338
    for r in (258, 246):
        c.circle(x, y, r, line=t.line, width=1.5)
    for a in range(0, 360, 6):
        k = math.radians(a - 60 * c.k)
        c.line([(x + v * math.cos(k), y + v * math.sin(k)) for v in (249, 256)], t.hint, 1.4)
    # Die Blende dreht sich halb und atmet dabei zweimal.
    hole = 132 + 34 * (0.5 - 0.5 * math.cos(4 * math.pi * c.k)) ** 1.5
    aperture(c, x, y, 236, hole, [mix(t.bg, t.accent, v) for v in (0.26, 0.40, 0.32, 0.46)], t.bg, turn=11 + 180 * c.k, width=4)
    c.circle(x, y, 114, fill=t.panel, line=t.accent, width=3)
    c.text(x, y + 13, "Launch", KRONA, 34, t.text, "ms")
    areas = choose(c, t, {"launch": (x - 122, y - 122, 244, 244)}, box=(x - 114, y - 114, 228, 228), radius=114, back=t.panel)
    for key, label, side, line in (("more", "More Configs", -1, 246), ("payloads", "Payloads", -1, 430),
                                   ("emummc", "emuMMC", 1, 246), ("tools", "Tools", 1, 430)):
        edge = 56 if side < 0 else 1224
        near = x + side * math.sqrt(258 ** 2 - (line - y) ** 2)
        c.line([(edge, line), (near, line)], t.line, 1.5)
        c.circle(near, line, 5, fill=t.accent)
        c.text(edge, line - 20, label, KRONA, 26, t.text, "ls" if side < 0 else "rs")
        areas[key] = (42 if side < 0 else 918, line - 78, 320, 96)
        wide = width_of(label, KRONA, 26) + 32
        choose(c, t, areas, (key,), box=(edge - 16 if side < 0 else edge + 16 - wide, line - 58, wide, 50))
    keys = [k for k in FOOT if k[0] != "tools"]
    return areas | foot(c, t, SCHIBSTED, 23, 632, keys=keys, split=1)


def iris_back(c, t):
    aperture(c, 1130, 470, 430, 190, [mix(t.bg, t.accent, v) for v in (0.035, 0.06, 0.045, 0.075)], t.bg, width=5)
    c.circle(1130, 470, 170, fill=t.bg)


def iris_boot(c, t, name, version):
    aperture(c, 640, 300, 210, 92, [mix(t.bg, t.accent, v) for v in (0.62, 1.0, 0.78, 0.9)], t.bg, width=6)
    if name:
        c.text(640, 616, name, KRONA, 62, t.text, "ms", space=4)
    if version:
        c.text(1236, 680, version, SCHIBSTED, 23, t.hint, "rs")


# ---------------------------------------------------------------- Mosaik

def tiles(c, x0, y0, size, pattern, colors):
    """pattern: je Feld Grundfarbe, Formfarbe und Form. a bis d: Viertelkreis, o: Kreis, h/v: Halbkreis, .: leer."""
    for row, line in enumerate(pattern.split("/")):
        for col, cell in enumerate(line.split()):
            x, y = x0 + col * size, y0 + row * size
            back, front, shape = colors[cell[0]], colors[cell[1]], cell[2]
            c.rect(x, y, size + 0.5, size + 0.5, fill=back)
            if shape in "abcd":
                px, py, start = {"a": (x, y, 0), "b": (x + size, y, 90), "c": (x + size, y + size, 180), "d": (x, y + size, 270)}[shape]
                c.pie(px, py, size, start, start + 90, front)
            elif shape == "o":
                c.circle(x + size / 2, y + size / 2, size * 0.27, fill=front)
            elif shape == "h":
                c.pie(x + size / 2, y, size / 2, 0, 180, front)
            elif shape == "v":
                c.pie(x, y + size / 2, size / 2, -90, 90, front)


def turning_tiles(c, x0, y0, size, pattern, colors):
    """Wie tiles, aber die Fliesen drehen sich nacheinander um je ein Viertel weiter. Nach vieren steht alles wie am Anfang."""
    for row, line in enumerate(pattern.split("/")):
        for col, cell in enumerate(line.split()):
            late = (col + row) * 0.022 + (0.03 if (col * 2 + row) % 3 == 1 else 0)
            part = (c.k - late) % 1 * 4
            f = min((part % 1) / 0.42, 1)
            f = 4 * f ** 3 if f < 0.5 else 1 - (2 - 2 * f) ** 3 / 2
            way = 1 if (col + row) % 2 else -1
            turn = (int(part) + f) * 90 * way
            back, front, shape = colors[cell[0]], colors[cell[1]], cell[2]
            field = Canvas(math.ceil(size), math.ceil(size), back, zoom=c.z)
            m, a = size / 2, math.radians(turn)
            if shape == "o":
                field.circle(m, m, size * (0.27 + 0.16 * math.sin(math.pi * f)), fill=front)
            else:
                px, py, r, start, wide = {"a": (0, 0, size, 0, 90), "b": (size, 0, size, 90, 90), "c": (size, size, size, 180, 90),
                                          "d": (0, size, size, 270, 90), "h": (m, 0, m, 0, 180), "v": (0, m, m, -90, 180)}[shape]
                dx, dy = px - m, py - m
                field.pie(m + dx * math.cos(a) - dy * math.sin(a), m + dx * math.sin(a) + dy * math.cos(a), r, start + turn, start + turn + wide, front)
            c.image.paste(field.image, (round((x0 + col * size) * c.z), round((y0 + row * size) * c.z)))


def mosaik_colors(t):
    return {"g": t.bg, "y": t.accent, "w": t.text, "s": 0x565C66, "d": t.panel, "p": t.button}


def mosaik_home(c, t):
    s = 148
    k = mosaik_colors(t)
    turning_tiles(c, 1280 - 3 * s, TOP, s, "gyc dwd gsa/ywb gyo syc/gsd wyb dwv/syh gwa ysd", k)
    fields = (("launch", "Launch", 0, 0, 396, 2, "p"), ("more", "More Configs", 0, 2, 396, 1, "w"),
              ("payloads", "Payloads", 396, 0, 440, 1, "d"), ("emummc", "emuMMC", 396, 1, 440, 1, "s"),
              ("tools", "Tools", 396, 2, 440, 1, "d"))
    areas = {}
    for key, label, x, row, w, high, tone in fields:
        y, h = TOP + row * s, high * s
        c.rect(x, y, w, h, fill=k[tone])
        dark = tone in "yw"
        size = 88 if key == "launch" else 38
        c.text(x + 40 if x else 48, y + h - (48 if key == "launch" else 34), label, JOST_BOLD, size, t.on_accent if dark else t.text)
        if key == "launch":
            c.circle(84, y + 78, 36, fill=t.text)
            icon(c, "launch", 87, y + 78, 30, k[tone])
        areas[key] = (x, y, w, h)
        choose(c, t, areas, (key,), 0, back=k[tone], ink=t.on_accent if dark else t.text)
    y, x = TOP + 3 * s, 0
    for key, label, w in (("settings", "Nyx Settings", 236), ("reload", "Reload", 192), ("reboot", "Reboot", 192), ("off", "Power Off", 216)):
        c.rect(x, y, w, s, fill=t.bg, line=None)
        icon(c, key, x + (48 if not x else 28) + 13, y + 56, 28, t.accent, 2.6)
        c.text(x + (48 if not x else 28), y + 114, label, JOST, 26, t.text)
        if x:
            c.line([(x, y + 24), (x, y + s - 24)], t.line, 1.5)
        areas[key] = (x, y, w, s)
        choose(c, t, areas, (key,), 0)
        x += w
    return areas


def mosaik_back(c, t):
    k = {"g": t.bg, "y": mix(t.bg, t.accent, 0.10), "w": mix(t.bg, t.text, 0.05), "s": mix(t.bg, t.text, 0.035), "d": mix(t.bg, t.text, 0.02)}
    tiles(c, 1280 - 3 * 148, TOP, 148, "gyc dwd gsa/dwb gyo gyc/gsd gyb dwv/dsh gwa gsd", k)


def mosaik_boot(c, t, name, version):
    s = 130
    tiles(c, 640 - 1.5 * s, 92, s, "gyc ywd gsa/wyb gyo syc/gsd wyb dwa", mosaik_colors(t))
    if name:
        c.text(640, 612, name, JOST_BOLD, 88, t.text, "ms")
    if version:
        c.text(1236, 680, version, JOST, 26, t.hint, "rs")


# ---------------------------------------------------------------- Switch 2

# Himmelblau und Koralle der Controller, dazu die Farben der Symbole in der unteren Leiste.
AZUR, KORALLE = 0x59BFE8, 0xFF6A5C
SYMBOLE = {"nso": 0xF0455A, "news": 0x46B874, "shop": 0xFF8A2B, "album": 0x5B8DEF, "share": 0x2FC4B2, "controller": 0xC9CDD2,
           "card": 0xE3B341, "settings": 0xC9CDD2, "power": 0xC9CDD2}


def konsole(c, x, y, wide, gap, left=AZUR, right=KORALLE, body=0x17181A, screen=0x3A3C40, ink=0x17181A):
    """Konsole mit zwei Controllern, gap ist ihr Abstand zum Gehäuse. wide gilt für die ganze Breite ohne Abstand."""
    u = wide / 200
    c.rect(x - 72 * u, y - 46 * u, 144 * u, 92 * u, fill=body, radius=5 * u)
    c.rect(x - 65 * u, y - 39 * u, 130 * u, 78 * u, fill=screen, radius=2 * u)
    for side, tone in ((-1, left), (1, right)):
        edge = x + side * (74 * u + gap)
        # Innen gerade, außen rund.
        c.rect(edge if side > 0 else edge - 26 * u, y - 46 * u, 26 * u, 92 * u, fill=tone, radius=13 * u)
        c.rect(edge if side > 0 else edge - 13 * u, y - 46 * u, 13 * u, 92 * u, fill=tone, radius=2 * u)
        middle = edge + side * 13 * u
        stick, keys = (-20, 10) if side < 0 else (12, -19)
        c.circle(middle, y + stick * u, 7 * u, fill=ink)
        c.circle(middle, y + stick * u, 3.6 * u, fill=tone)
        for dx, dy in ((0, -5.6), (5.6, 0), (0, 5.6), (-5.6, 0)):
            c.circle(middle + dx * u, y + (keys + dy) * u, 2.5 * u, fill=ink)


def _andocken(k):
    """Abstand der Controller, 0 bis 1: Sie lösen sich, schweben und rasten mit einem kleinen Nachfedern ein."""
    if k < 0.18:
        return 0.0
    if k < 0.45:
        v = (k - 0.18) / 0.27
        return v * v * (3 - 2 * v)
    if k < 0.66:
        return 1 + 0.06 * math.sin((k - 0.45) / 0.21 * 2 * math.pi)
    if k < 0.76:
        return (1 - (k - 0.66) / 0.1) ** 2
    return 0.10 * math.exp(-(k - 0.76) * 34) * abs(math.sin((k - 0.76) * 60))


def zwei_home(c, t):
    k, areas = getattr(c, "k", 0), {}
    fields = (("launch", "Launch"), ("more", "More Configs"), ("payloads", "Payloads"), ("emummc", "emuMMC"))
    x, y, size = 64, 128, 270
    for key, label in fields:
        c.rect(x, y, size, size, fill=t.button, radius=30)
        if key == "launch":
            konsole(c, x + size / 2, y + 112, 176, 15 * _andocken(k), body=t.bg)
        else:
            icon(c, key, x + size / 2, y + 110, 92, t.text, 5)
        c.text(x + size / 2, y + 234, label, SCHIBSTED_BOLD, 31, t.text, "ms")
        areas[key] = (x, y, size, size)
        choose(c, t, areas, (key,), 0, radius=30, back=t.button)
        x += size + 24
    # Die Leiste unten, wie im HOME-Menü eine Kapsel mit bunten Symbolen.
    keys = (("settings", "Nyx Settings", 0x5B8DEF), ("tools", "Tools", 0x46B874), ("reload", "Reload", 0xFF8A2B),
            ("reboot", "Reboot", 0xF0455A), ("off", "Power Off", 0xC9CDD2))
    step, left = 196, 640 - 5 * 196 / 2
    c.rect(left - 14, 474, 5 * step + 28, 132, fill=t.panel, radius=66)
    for i, (key, label, tone) in enumerate(keys):
        middle = left + step * (i + 0.5)
        icon(c, key, middle, 520, 40, tone, 4)
        c.text(middle, 578, label, SCHIBSTED, 23, t.text, "ms")
        areas[key] = (round(left + step * i), 474, step, 132)
        choose(c, t, areas, (key,), box=(left + step * i + 6, 482, step - 12, 116), radius=56, back=t.panel)
    return areas


def zwei_back(c, t):
    konsole(c, 880, 420, 640, 24, mix(t.bg, AZUR, 0.13), mix(t.bg, KORALLE, 0.13), mix(t.bg, 0, 0.22), mix(t.bg, t.text, 0.03), mix(t.bg, 0, 0.1))


def zwei_boot(c, t, name, version):
    konsole(c, 640, 300, 560, 0, body=0x101113)
    if name:
        c.text(640, 590, name, SCHIBSTED_BOLD, 84, t.text, "ms")
    if version:
        c.text(1236, 680, version, SCHIBSTED, 23, t.hint, "rs")


# ---------------------------------------------------------------- Matrix

def glyph(size, n):
    """Halbe Katakana und Ziffern, gespiegelt."""
    signs = "".join(map(chr, range(0xFF66, 0xFF9E))) + "0123456789Z:.=*+-<>|" + "".join(map(chr, range(0xFF71, 0xFF87)))
    face = font(DOTGOTHIC, size)
    image = Image.new("L", (size, size))
    sign = signs[n % len(signs)]
    box = face.getbbox(sign)
    ImageDraw.Draw(image).text(((size - box[2] - box[0]) / 2, size * 0.86), sign, font=face, fill=255, anchor="ls")
    return ImageOps.mirror(image)


def rain(c, t, x0, y0, cols, lines, light, seed=4):
    rnd = random.Random(seed)
    cell = 20
    for col in range(cols):
        head, length = rnd.randrange(-4, lines + 14), rnd.randrange(6, lines)
        for row in range(lines):
            age = head - row
            if 0 <= age < length:
                tone = rgb(t.text) if not age else mix(t.bg, t.accent, 0.9 - 0.8 * age / length)
                mask = glyph(cell * c.z, rnd.randrange(94))
                c.image.paste(mix(t.bg, tone, light), ((x0 + col * cell) * c.z, (y0 + row * cell) * c.z), mask)


@functools.lru_cache(maxsize=None)
def _glyph_mask(n, size):
    return glyph(96, n).resize((size, size), Image.BOX if size < 40 else Image.LANCZOS)


def flight(c, t, x0=590, middle=(948, 350)):
    """Flug durch den Code: Zeichenketten hängen im Raum, fallen und ziehen an der Kamera vorbei."""
    rnd, z, depth = random.Random(12), c.z, 10.0
    image = Image.new("RGB", (1280 * z, 720 * z), rgb(t.bg))
    strings = []
    for i in range(150):
        # Die Mitte bleibt frei, damit man hindurchfliegt.
        angle, far = rnd.uniform(0, 2 * math.pi), rnd.uniform(0.5, 3.6)
        strings.append((far * math.cos(angle) * 1.5, far * math.sin(angle), depth * i / 150, rnd.randrange(9, 22), rnd.randrange(1000), rnd.choice((1, 2))))
    placed = sorted((((s[2] - c.k * depth * 2) % depth + 0.35, s) for s in strings), key=lambda v: -v[0])
    for near, (px, py, _, length, seed, speed) in placed:
        size = round(118 / near) * z // 2
        if size < 7:
            continue
        sx = middle[0] * z + px * 260 * z / near
        light = min((depth - near) / 3.5, 1) * min((near - 0.35) / 0.5, 1)
        if light <= 0.03 or sx + size < x0 * z or sx > 1280 * z:
            continue
        run = (c.k * speed * 3 + seed / 1000) % 1
        head = run * (length + 14)
        for row in range(length + 14):
            age = head - row
            if not 0 <= age < length:
                continue
            sy = middle[1] * z + (py - 1.6) * 260 * z / near + row * size
            if sy + size < 0 or sy > 720 * z:
                continue
            flicker = int(c.k * 30 + row * 7) if (seed + row * 13) % 5 == 0 or age < 1 else 0
            tone = rgb(t.text) if age < 1 else mix(t.bg, t.accent, 0.95 - 0.8 * age / length)
            image.paste(mix(t.bg, tone, light), (round(sx), round(sy)), _glyph_mask((seed + row * 31 + flicker * 17) % 94, size))
    # Zur Liste hin läuft das Bild weich aus.
    fade = Image.new("L", (1280, 1))
    fade.putdata([round(255 * min(max((x - x0) / 110, 0), 1)) for x in range(1280)])
    fade = fade.resize((1280 * z, (BOTTOM - TOP) * z))
    box = (0, TOP * z, 1280 * z, BOTTOM * z)
    c.image.paste(image.crop(box), box[:2], fade)


def matrix_home(c, t):
    c.text(56, 132, "hekate", TECH, 30, t.accent)
    x = 56 + width_of("hekate", TECH, 30)
    c.text(x, 132, ":~$ ls", TECH, 30, t.hint)
    areas = {}
    for i, (key, label) in enumerate((("launch", "Launch"), ("more", "More Configs"), ("payloads", "Payloads"), ("emummc", "emuMMC"), ("tools", "Tools"))):
        y = 160 + i * 72
        c.text(56, y + 51, label, TECH, 50, t.accent)
        areas[key] = (42, y, 540, 72)
        choose(c, t, areas, (key,), 0, ink=t.accent)
    c.text(56, 573, ":~$", TECH, 30, t.hint)
    x = 56 + width_of(":~$ ", TECH, 30)
    keys = (("settings", "settings"), ("reload", "reload"), ("reboot", "reboot"), ("off", "poweroff"))
    areas["cursor"] = (round(x), 550, 15, 28)
    x = 56
    for key, label in keys:
        w = width_of(label, TECH, 26)
        c.text(x, 630, label, TECH, 26, t.text)
        areas[key] = (round(x - 14), 594, round(w + 28), 58)
        choose(c, t, areas, (key,), 8)
        x += w + 40
    flight(c, t)
    return areas


def matrix_back(c, t):
    rain(c, t, 0, 0, 64, 36, 0.16)


def matrix_boot(c, t, name, version):
    rain(c, t, 0, 0, 64, 36, 0.75, seed=9)
    w = width_of("hekate", TECH, 120)
    c.rect(640 - w / 2 - 34, 280, w + 68, 150, fill=t.bg)
    c.text(640, 390, "hekate", TECH, 120, t.accent, "ms")
    if version:
        c.rect(1236 - width_of(version, TECH, 26) - 12, 652, width_of(version, TECH, 26) + 24, 40, fill=t.bg)
        c.text(1236, 680, version, TECH, 26, t.accent, "rs")


# ---------------------------------------------------------------- Blaupause

def grid(c, t, y0=0, y1=720, light=1.0):
    for step, tone in ((20, 0.07), (100, 0.17)):
        for x in range(0, 1281, step):
            c.line([(x, y0), (x, y1)], mix(t.bg, t.text, tone * light), 1)
        for y in range(0, 721, step):
            if y0 <= y <= y1:
                c.line([(0, y), (1280, y)], mix(t.bg, t.text, tone * light), 1)


def handheld(c, x, y, w, h, color, width=2.4, k=None):
    """Umriss eines Handhelds von vorn mit den üblichen Bedienelementen."""
    side = w * 0.155
    c.rect(x, y, w, h, line=color, width=width, radius=h * 0.13)
    for sx in (x + side, x + w - side):
        c.line([(sx, y), (sx, y + h)], color, width)
    c.rect(x + side + w * 0.035, y + h * 0.09, w - 2 * side - w * 0.07, h * 0.82, line=color, width=width * 0.8, radius=6)
    r = side * 0.25
    for cx, cy in ((x + side / 2, y + h * 0.27), (x + w - side / 2, y + h * 0.60)):
        c.circle(cx, cy, r, line=color, width=width)
        if k is None:
            c.circle(cx, cy, r * 0.62, line=color, width=width * 0.7)
            continue
        # Der linke Stick kreist, der rechte wippt.
        a = 4 * math.pi * k
        dx, dy = (math.cos(a), math.sin(a)) if cx < x + w / 2 else (math.sin(2 * a), 0)
        c.circle(cx + dx * r * 0.26, cy + dy * r * 0.26, r * 0.62, line=color, width=width * 0.7)
    for group, (cx, cy) in enumerate(((x + side / 2, y + h * 0.60), (x + w - side / 2, y + h * 0.27))):
        for n, (dx, dy) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
            lit = k is not None and int(k * 16) % 8 == group * 4 + n
            c.circle(cx + dx * r * 0.85, cy + dy * r * 0.85, r * 0.36, line=color, width=width * 0.8, fill=color if lit else None)


def measure(c, x0, x1, y, text, color):
    c.line([(x0, y), (x1, y)], color, 1.4)
    for x, d in ((x0, 1), (x1, -1)):
        c.line([(x, y - 10), (x, y + 10)], color, 1.4)
        c.poly([(x, y), (x + d * 13, y - 4), (x + d * 13, y + 4)], color)


def blaupause_home(c, t):
    grid(c, t)
    soft = mix(t.bg, t.text, 0.62)
    x, y, w, h = 372, 214, 536, 236
    # Der Zeichenkopf fährt über das Blatt und zieht ein Raster aus feinen Linien mit.
    pen = 640 + 610 * math.sin(2 * math.pi * c.k)
    lane = 332 + 232 * math.sin(4 * math.pi * c.k)
    c.line([(pen, TOP + 2), (pen, 584)], mix(t.bg, t.text, 0.42), 1.5)
    c.line([(0, lane), (1280, lane)], mix(t.bg, t.text, 0.42), 1.5)
    c.circle(pen, lane, 13, line=t.text, width=2)
    c.circle(pen, lane, 3, fill=t.text)
    c.rect(x + w * 0.19, y + h * 0.09, w * 0.62, h * 0.82, fill=t.bg)
    handheld(c, x, y, w, h, t.text, k=c.k)
    c.text(640, y + h / 2 + 20, "Launch", B612_BOLD, 56, t.text, "ms")
    reach = w / 2 * (1 - 0.30 * (0.5 - 0.5 * math.cos(4 * math.pi * c.k)))
    measure(c, 640 - reach, 640 + reach, y - 34, "", soft)
    areas = choose(c, t, {"launch": (x + 100, y + 14, w - 200, h - 28)}, box=(x + 118, y + 64, w - 236, h - 128))
    for key, label, bx, by, points in (
            ("more", "More Configs", 56, 118, [(296, 148), (330, 148), (413, 246)]),
            ("payloads", "Payloads", 56, 482, [(296, 512), (330, 512), (413, 392)]),
            ("emummc", "emuMMC", 984, 118, [(984, 148), (950, 148), (867, 246)]),
            ("tools", "Tools", 984, 482, [(984, 512), (950, 512), (867, 392)])):
        c.line(points, t.text, 1.6)
        c.circle(*points[-1], 4.5, fill=t.text)
        # Signale laufen vom Gerät zu den Beschriftungen.
        ways = [math.dist(a, b) for a, b in zip(points, points[1:])]
        for n in range(3):
            at = (1 - (c.k * 5 + n / 3) % 1) * sum(ways)
            for (a, b), way in zip(zip(points, points[1:]), ways):
                if at <= way:
                    c.circle(a[0] + (b[0] - a[0]) * at / way, a[1] + (b[1] - a[1]) * at / way, 4, fill=t.text)
                    break
                at -= way
        c.rect(bx, by, 240, 60, fill=t.bg, line=t.text, width=2)
        c.text(bx + 120, by + 40, label, B612, 27, t.text, "ms")
        areas[key] = (bx - 6, by - 16, 252, 92)
        choose(c, t, areas, (key,), box=(bx, by, 240, 60))
    # Schriftfeld wie auf einer technischen Zeichnung.
    top, high = 584, 58
    cells = (("settings", "Nyx Settings", 292), ("reload", "Reload", 292), ("reboot", "Reboot", 292), ("off", "Power Off", 292))
    left = 56
    c.rect(left, top, 1168, high, fill=t.bg, line=t.text, width=2)
    for key, label, wide in cells:
        if left > 56:
            c.line([(left, top), (left, top + high)], t.text, 2)
        c.text(left + wide / 2, top + 37, label, B612, 22, t.text, "ms")
        areas[key] = (left, top, wide, high)
        choose(c, t, areas, (key,), 0)
        left += wide
    return areas


def blaupause_back(c, t):
    grid(c, t, light=0.55)


def blaupause_boot(c, t, name, version):
    grid(c, t)
    c.rect(28, 28, 1224, 664, line=t.text, width=2)
    handheld(c, 300, 180, 680, 300, t.text, 3)
    c.text(640, 356, "hekate", B612_BOLD, 74, t.text, "ms")
    measure(c, 300, 980, 540, "", mix(t.bg, t.text, 0.62))
    if version:
        c.rect(1052, 632, 200, 60, fill=t.bg, line=t.text, width=2)
        c.text(1152, 671, version, B612, 24, t.text, "ms")


# ---------------------------------------------------------------- Papier

def halftone(c, t, text, x, y, size):
    """Die Schlagzeile als Druck: Ein Rasterband wandert durch die Buchstaben."""
    z = c.z
    mask = Image.new("L", c.image.size)
    ImageDraw.Draw(mask).text((x * z, y * z), text, font=font(ROZHA, size * z), fill=255, anchor="ls")
    box = mask.getbbox()
    ink = np.asarray(mask.crop(box), np.float32) / 255
    v, u = np.mgrid[box[1]:box[3], box[0]:box[2]].astype(np.float32) / z
    a, b = (u + v) * 0.7071, (u - v) * 0.7071
    dots = (np.cos(2 * math.pi * a / 9) + np.cos(2 * math.pi * b / 9)) / 4 + 0.5
    # Das Band läuft einmal schräg hindurch und ist an beiden Enden ganz verschwunden.
    at = -200 + 1060 * c.k
    band = np.exp(-(((u + (v - y) * 0.5) - at) / 105) ** 2)
    keep = np.clip((dots - band * 0.80) * 9 + 0.9, 0, 1)
    paper = Image.fromarray(np.rint(ink * keep * 255).astype(np.uint8), "L")
    c.image.paste(rgb(t.text), box[:2], paper)


def papier_home(c, t):
    c.text(640, 158, "hekate", ROZHA, 104, t.text, "ms")
    c.line([(56, 182), (1224, 182)], t.text, 5)
    c.line([(56, 190), (1224, 190)], t.text, 1.5)
    areas = {}
    size = fit("Launch", ROZHA, 560)
    halftone(c, t, "Launch", 50, 196 + size * 0.78, size)
    areas["launch"] = (42, 200, 598, 370)
    choose(c, t, areas, box=(42, 200, 612, 196), to_back=t.bg, to_ink=t.accent)
    c.line([(56, 548), (640, 548)], t.text, 1.5)
    c.line([(664, 208), (664, 560)], t.text, 1.5)
    # Angedeuteter Artikel unter der Schlagzeile.
    rnd = random.Random(11)
    wide = [[rnd.choice((176, 176, 176, rnd.randrange(60, 130))) for _ in range(12)] for _ in range(3)]
    for col in range(3):
        # Zeile für Zeile läuft der Satz nach oben, unten schreibt sich die neue.
        run = c.k * 12 + col / 3
        for row in range(10):
            y = 408 + (row - run % 1) * 15
            w = wide[col][(row + int(run)) % 12]
            if row == 9:
                w *= run % 1
            if 400 <= y <= 540 and w > 3:
                light = min((y - 400) / 14, 1)
                c.line([(56 + col * 196, y), (56 + col * 196 + w, y)], mix(t.bg, t.line, light), 3)
    for i, (key, label) in enumerate((("more", "More Configs"), ("payloads", "Payloads"), ("emummc", "emuMMC"))):
        y = 200 + i * 120
        c.text(690, y + 70, label, ROZHA, 56, t.text)
        if i:
            c.line([(690, y - 6), (1224, y - 6)], t.text, 1.5)
        areas[key] = (676, y - 4, 562, 116)
        choose(c, t, areas, (key,), box=(680, y + 4, 552, 104), to_back=t.bg, to_ink=t.accent)
    c.line([(56, 574), (1224, 574)], t.text, 5)
    return areas | foot(c, t, ("themes/Newsreader.ttf", 600, 24), 27, 626, icons=0, to_back=t.bg, to_ink=t.accent)


def papier_back(c, t):
    pass


def papier_boot(c, t, name, version):
    c.line([(140, 210), (1140, 210)], t.text, 7)
    c.line([(140, 222), (1140, 222)], t.text, 2)
    c.text(640, 430, "hekate", ROZHA, 230, t.text, "ms")
    c.line([(140, 500), (1140, 500)], t.text, 2)
    c.line([(140, 512), (1140, 512)], t.text, 7)
    if version:
        c.text(640, 560, version, NEWS, 28, t.accent, "ms")


# ---------------------------------------------------------------- Handheld

SPRITES = {
    "moon": "..xxxx../.xxxxxx./xxxx..../xxx...../xxx...../xxxx..../.xxxxxx./..xxxx..",
    "arrow": "x..../xx.../xxx../xxxx./xxxxx/xxxx./xxx../xx.../x....",
    "cart": "xxxxxxxxxxxx/x..........x/x.xxxxxxxx.x/x.x......x.x/x.x.xxxx.x.x/x.x.x..x.x.x/x.x.xxxx.x.x/x.x......x.x/x.xxxxxxxx.x/x..........x/x....xx....x/xx........xx/.xxxxxxxxxx.",
}


def sprite(c, name, x, y, dot, color):
    for row, line in enumerate(SPRITES[name].split("/")):
        for col, mark in enumerate(line):
            if mark == "x":
                c.rect(x + col * dot, y + row * dot, dot, dot, fill=color)


def pixel_text(c, x, y, text, dot, color, anchor="l"):
    """Jersey 10 im eigenen Raster, damit jeder Bildpunkt gleich groß ist. y ist die Grundlinie."""
    face = font(JERSEY, JERSEY_GRID)
    w = math.ceil(face.getlength(text))
    small = Image.new("1", (w + 2, 20))
    pen = ImageDraw.Draw(small)
    pen.fontmode = "1"
    pen.text((1, 15), text, font=face, fill=1, anchor="ls")
    box = small.getbbox()
    small = small.crop((box[0], 0, box[2], 20))
    x -= {"l": 0, "m": small.width * dot / 2, "r": small.width * dot}[anchor]
    for v in range(20):
        for u in range(small.width):
            if small.getpixel((u, v)):
                c.rect(round(x) + u * dot, y + (v - 15) * dot, dot, dot, fill=color)
    return small.width * dot


def frame(c, x, y, w, h, t, dot=4):
    """Fenster mit abgesetzten Ecken wie in alten Rollenspielen."""
    c.rect(x, y, w, h, fill=t.bg)
    for inset in (dot, 3 * dot):
        c.rect(x + inset, y + inset, w - 2 * inset, h - 2 * inset, line=t.text, width=dot)
    for cx in (x + dot, x + w - 4 * dot):
        for cy in (y + dot, y + h - 4 * dot):
            c.rect(cx, cy, 3 * dot, 3 * dot, fill=t.text)


def landscape(c, t, width, floor, dot=8, seed=5):
    """Berge in vier Tönen, dazwischen ein Schachbrett als Übergang."""
    tones = (mix(t.bg, t.text, 0.22), mix(t.bg, t.text, 0.52), rgb(t.text))
    for layer, (tone, base, rise, wave) in enumerate(zip(tones, (250, 340, 440), (90, 70, 40), (120, 180, 240))):
        for x in range(0, width, dot):
            # Nach vier Einheiten wiederholt sich die Kette, so weit zieht sie in einem Durchlauf.
            u = (x + int(c.k * 4 * wave / dot) * dot) / wave + layer * 1.7 + seed
            top = base - rise * (abs((u % 2) - 1) * 0.8 + 0.25 * abs((u * 2.5 % 2) - 1))
            top = round(top / dot) * dot
            c.rect(x, top + dot * 2, dot, floor - top, fill=tone)
            for k in range(2):
                if (x // dot + k) % 2:
                    c.rect(x, top + k * dot, dot, dot, fill=tone)


def runner(c, t, x, floor, dot=8):
    """Die kleine Figur läuft auf der Stelle, die Berge ziehen vorbei. Ab und zu springt sie."""
    step = int(c.k * 60) % 4
    part = c.k * 5 % 1
    jump = round(max(1 - ((part - 0.5) / 0.22) ** 2, 0) * 9) * dot
    y = floor - 11 * dot - jump
    body = "..xxxxx./.xxxxxxx/.xx.x.x./.xxxxxxx/..xxxxx./.xxxxxx./xxxxxxx./x.xxxx.x/..xxxx.."
    legs = ("..x..x../.xx..xx.", "...xx.../..xx....", "..x..x../.x....x.", "...xx.../...xx...")[step]
    if jump:
        legs = ".xx..xx./........"
    for row, line in enumerate((body + "/" + legs).split("/")):
        for col, mark in enumerate(line):
            if mark == "x":
                c.rect(x + col * dot - 2, y + row * dot - 2, dot + 4, dot + 4, fill=t.bg)
    for row, line in enumerate((body + "/" + legs).split("/")):
        for col, mark in enumerate(line):
            if mark == "x":
                c.rect(x + col * dot, y + row * dot, dot, dot, fill=t.text)


def handheld_home(c, t):
    landscape(c, t, 1280, BOTTOM)
    stars = random.Random(3)
    for n in range(26):
        sx, sy, beat = stars.randrange(4, 86) * 8, stars.randrange(9, 26) * 8, stars.randrange(10)
        if int(c.k * 10 + beat) % 5:
            c.rect(sx, sy, 8, 8, fill=mix(t.bg, t.text, 0.22))
    c.rect(84, 88, 520, 84, fill=t.bg)
    sprite(c, "moon", 92, 96 + (8 if int(c.k * 10) % 2 else 0), 8, t.text)
    pixel_text(c, 204, 158, "hekate", 7, t.text)
    runner(c, t, 300, 440)
    x, y, w = 700, 84, 524
    frame(c, x, y, w, 424, t)
    areas = {}
    for i, (key, label) in enumerate((("launch", "Launch"), ("more", "More Configs"), ("payloads", "Payloads"), ("emummc", "emuMMC"), ("tools", "Tools"))):
        top = y + 22 + i * 76
        pixel_text(c, x + 88, top + 58, label, 4, t.text)
        sprite(c, "arrow", x + 46, top + 18, 4, t.text)
        areas[key] = (x + 20, top, w - 40, 76)
        choose(c, t, areas, (key,), 4)
    frame(c, 56, 524, 1168, 116, t)
    for (key, label), left, wide in zip((k for k in FOOT if k[0] != "tools"), (76, 410, 660, 910), (334, 250, 250, 294)):
        pixel_text(c, left + wide / 2, 597, label, 3, t.text, "m")
        areas[key] = (left, 544, wide, 76)
        choose(c, t, areas, (key,), 4)
    return areas


def handheld_back(c, t):
    tone = mix(t.bg, t.text, 0.05)
    for x in range(0, 1280, 8):
        c.line([(x, 0), (x, 720)], tone, 1)
    for y in range(0, 720, 8):
        c.line([(0, y), (1280, y)], tone, 1)


def handheld_boot(c, t, name, version):
    handheld_back(c, t)
    sprite(c, "cart", 568, 130, 12, t.text)
    pixel_text(c, 640, 480, "hekate", 16, t.text, "m")
    if version:
        pixel_text(c, 640, 590, version, 4, t.text, "m")


# ---------------------------------------------------------------- Plakat

def kinetic(c, t, word, left, right, base, size):
    """Jeder Buchstabe atmet: Breite und Stärke der Schrift laufen als Welle durch das Wort."""
    z = c.z
    swell = 0.5 - 0.5 * math.cos(2 * math.pi * c.k)  # am Anfang steht das Wort wie gedruckt
    letters = []
    for i, letter in enumerate(word):
        wave = math.sin(4 * math.pi * c.k - i * 2 * math.pi / len(word))
        push = min(swell * 1.8, 1)
        spec = ("themes/Archivo.ttf", round(880 - 330 * push * (0.5 - 0.5 * wave)), round(125 - 63 * push * (0.5 - 0.5 * wave), 1))
        face = font(spec, round(size * z))
        box = face.getbbox(letter, anchor="ls")
        letters.append((letter, face, box))
    space = size * 0.035 * z
    natural = sum(b[2] - b[0] for _, _, b in letters)
    scale = ((right - left) * z - space * (len(word) - 1)) / natural
    x = left * z
    for letter, face, box in letters:
        w, h = box[2] - box[0], box[3] - box[1]
        mask = Image.new("L", (w, h))
        ImageDraw.Draw(mask).text((-box[0], -box[1]), letter, font=face, fill=255, anchor="ls")
        mask = mask.resize((max(round(w * scale), 1), h), Image.BILINEAR)
        c.image.paste(rgb(t.text), (round(x), round(base * z) + box[1]), mask)
        x += w * scale + space


def plakat_home(c, t):
    word = "Launch"
    size = fit(word, ARCHIVO_WIDE, 1176)
    base = 96 + size * 0.72
    kinetic(c, t, word, 60, 1220, base, size)
    areas = choose(c, t, {"launch": (42, 76, 1196, round(base - 76) + 24)}, inset=0)
    y = round(base) + 46
    x = 56
    for key, label in (("more", "More Configs"), ("payloads", "Payloads"), ("emummc", "emuMMC")):
        w = {"more": 480, "payloads": 336, "emummc": 304}[key]
        c.rect(x, y, w, 10, fill=t.text)
        c.text(x - 3, y + 82, label, ARCHIVO_WIDE, 51, t.text)
        areas[key] = (x - 8, y, w + 16, 124)
        choose(c, t, areas, (key,), box=(x - 8, y + 20, w + 16, 92))
        x += w + 24
    c.rect(0, 568, 1280, 88, fill=t.text)
    return areas | foot(c, t, ARCHIVO, 25, 620, color=t.bg, height=84, back=t.text, to_back=t.bg, to_ink=t.text)


def plakat_back(c, t):
    c.text(700, 700, "h", ARCHIVO_WIDE, 900, mix(t.bg, t.text, 0.06))


def plakat_boot(c, t, name, version):
    size = fit("hekate", ARCHIVO_WIDE, 1230)
    c.text(24 - size * 0.05, 700 - 24, "hekate", ARCHIVO_WIDE, size, t.text)
    c.rect(28, 28, 1224, 14, fill=t.text)
    if version:
        c.text(1252, 92, version, ARCHIVO, 32, t.text, "rs")


# ---------------------------------------------------------------- Krokus, Samt, Flut, Vinyl, Mobile

def krokus_home(c, t):
    motive.krokus(c, t, 938, 350, 268, c.k)
    c.text(58, 236, "Launch", ALICE, 98, t.text)
    c.line([(60, 262), (430, 262)], t.accent, 3)
    areas = choose(c, t, {"launch": (44, 140, 400, 112)})
    more = rows(c, t, (("more", "More Configs"), ("payloads", "Payloads"), ("emummc", "emuMMC"), ("tools", "Tools")), ALICE, 38, 60, 324, 66, 330, icons=28)
    keys = [k for k in FOOT if k[0] != "tools"]
    return areas | choose(c, t, more) | foot(c, t, ALICE, 24, 630, keys=keys, split=4, right=1224)


def krokus_back(c, t):
    motive.krokus(c, t, 1010, 420, 380, 0, 0.12)


def krokus_boot(c, t, name, version):
    motive.krokus(c, t, 640, 270, 214, 0.3)
    if name:
        c.text(640, 626, name, ALICE, 104, t.text, "ms")
    if version:
        c.text(1236, 680, version, ALICE, 26, t.hint, "rs")


def samt_home(c, t):
    # Die Bühne in der Mitte bleibt frei, dort stehen die Knöpfe.
    for x0, x1, k in ((-30, 330, c.k), (950, 1310, c.k + 0.5)):
        motive.curtain(c, t, x0, x1, 0, 690, 5, k, 0.92)
    c.text(640, 206, "Launch", LIMELIGHT, 92, t.accent, "ms")
    c.line([(470, 232), (810, 232)], t.line, 2)
    areas = choose(c, t, {"launch": (430, 112, 420, 116)}, ink=t.accent)
    for i, (key, name) in enumerate((("more", "More Configs"), ("payloads", "Payloads"), ("emummc", "emuMMC"), ("tools", "Tools"))):
        y = 292 + 66 * i
        c.text(640, y, name, FEDERO, 40, t.text, "ms")
        areas[key] = (480, y - 46, 320, 66)
        choose(c, t, areas, (key,))
    x = 408
    for key, label in (("settings", "Settings"), ("reload", "Reload"), ("reboot", "Reboot"), ("off", "Power Off")):
        icon(c, key, x + 58, 572, 28, t.accent, 2.6)
        c.text(x + 58, 624, label, FEDERO, 24, t.text, "ms")
        areas[key] = (x, 548, 116, 96)
        choose(c, t, areas, (key,), 2)
        x += 116
    return areas


def samt_back(c, t):
    motive.curtain(c, t, 760, 1300, 0, 760, 6, 0, 0.26, hem=False)


def samt_boot(c, t, name, version):
    for x0, x1, k in ((-30, 330, 0.1), (950, 1310, 0.6)):
        motive.curtain(c, t, x0, x1, 0, 690, 5, k)
    if name:
        c.text(640, 418, name, LIMELIGHT, 176, t.accent, "ms")
    if version:
        c.text(640, 480, version, FEDERO, 30, t.hint, "ms")


def flut_home(c, t):
    motive.sea(c, t, 0, 1280, 372, 720, 640, 30, c.k)
    c.text(56, 206, "Launch", TENOR, 96, t.text)
    areas = choose(c, t, {"launch": (40, 108, 400, 122)})
    x = 56
    for key, name in (("more", "More Configs"), ("payloads", "Payloads"), ("emummc", "emuMMC"), ("tools", "Tools")):
        wide = width_of(name, TENOR, 36)
        c.text(x, 300, name, TENOR, 36, t.accent)
        areas[key] = (round(x - 16), 254, round(wide + 32), 66)
        choose(c, t, areas, (key,), ink=t.accent)
        x += wide + 58
    # Die kleinen Knöpfe stehen oben rechts über dem Wasser.
    x = 1240
    for key, name in (("off", "Power Off"), ("reboot", "Reboot"), ("reload", "Reload"), ("settings", "Settings")):
        wide = max(width_of(name, TENOR, 21) + 26, 92)
        x -= wide
        icon(c, key, x + wide / 2, 136, 32, t.accent, 2.6)
        c.text(x + wide / 2, 188, name, TENOR, 21, t.text, "ms")
        areas[key] = (round(x), 106, round(wide), 98)
        choose(c, t, areas, (key,), 2)
    return areas


def flut_back(c, t):
    motive.sea(c, t, 0, 1280, 330, 720, 1280, 44, 0, 0.16)


def flut_boot(c, t, name, version):
    motive.sea(c, t, 0, 1280, 380, 720, 640, 34, 0.1)
    if name:
        c.text(640, 316, name, TENOR, 190, t.text, "ms")
    if version:
        c.text(1236, 60, version, TENOR, 26, t.hint, "rs")


def vinyl_home(c, t):
    motive.vinyl(c, t, 262, 356, 330, c.k, needle=True)
    c.text(726, 222, "Launch", RIGHTEOUS, 92, t.accent)
    areas = choose(c, t, {"launch": (708, 128, 380, 122)}, ink=t.accent)
    entries = (("more", "More Configs"), ("payloads", "Payloads"), ("emummc", "emuMMC"), ("tools", "Tools"))
    for i, (key, name) in enumerate(entries):
        y = 306 + 68 * i
        c.text(728, y, f"{i + 1}", RIGHTEOUS, 30, t.accent)
        c.text(776, y, name, RIGHTEOUS, 38, t.text)
        c.line([(728, y + 20), (1224, y + 20)], t.line, 1.5)
        areas[key] = (712, y - 47, 512, 68)
        choose(c, t, areas, (key,), inset=3)
    keys = [k for k in FOOT if k[0] != "tools"]
    return areas | foot(c, t, RIGHTEOUS, 21, 626, keys=keys, split=0, right=1224, height=62)


def vinyl_back(c, t):
    motive.vinyl(c, t, 1080, 470, 430, 0.08, 0.2)


def vinyl_boot(c, t, name, version):
    motive.vinyl(c, t, 400, 360, 270, 0.0, needle=True)
    if name:
        c.text(806, 404, name, RIGHTEOUS, 150, t.accent)
    if version:
        c.text(1236, 680, version, RIGHTEOUS, 24, t.hint, "rs")


def mobile_home(c, t):
    motive.whole_mobile(c, t, 520, 84, 0.90, c.k)
    areas, wide = {}, 292
    for i, (key, name) in enumerate((("launch", "Launch"), ("more", "More Configs"), ("payloads", "Payloads"), ("emummc", "emuMMC"))):
        x = 56 + i * wide
        c.line([(x, 500), (x + wide - 28, 500)], t.accent if not i else t.line, 3 if not i else 2)
        c.text(x, 556, name, JOSEFIN_BOLD if not i else JOSEFIN, 42 if not i else 36, t.text)
        areas[key] = (x - 14, 506, wide - 8, 74)
        choose(c, t, areas, (key,), inset=3)
    keys = [k for k in FOOT if k[0] != "tools"] + [("tools", "Tools")]
    keys = [keys[0], keys[-1], *keys[1:-1]]
    return areas | foot(c, t, JOSEFIN, 24, 630, keys=keys, height=58)


def mobile_back(c, t):
    motive.whole_mobile(c, t, 660, 110, 1.0, 0.1, 0.13, above=120)


def mobile_boot(c, t, name, version):
    motive.whole_mobile(c, t, 600, 60, 0.94, 0.05)
    if name:
        c.text(640, 640, name, JOSEFIN_BOLD, 130, t.text, "ms")
    if version:
        c.text(1236, 680, version, JOSEFIN, 26, t.hint, "rs")


# ---------------------------------------------------------------- Zeichen für den Starteintrag, 192 x 192

def vela_mark(c, t):
    c.paste(design.galaxy(192, 192, 92, weight=1.6), 0, 0)


def pulsar_mark(c, t):
    pulses(c, t, 12, 180, 52, 9, 14, 96, 58, 34, t.text, accents=(4,), width=2.6)


def fjell_mark(c, t):
    c.circle(96, 96, 84, line=t.accent, width=6)
    c.line([(36, 126), (74, 72), (92, 98), (116, 54), (156, 126)], t.accent, 8, round_ends=True)


def iris_mark(c, t):
    aperture(c, 96, 96, 86, 36, [mix(t.bg, t.accent, v) for v in (0.62, 1.0, 0.78, 0.9)], t.bg, width=4)


def mosaik_mark(c, t):
    tiles(c, 12, 12, 84, "gyc ywd/dwb syo", mosaik_colors(t))


def zwei_mark(c, t):
    konsole(c, 96, 96, 178, 0, body=0x101113)


def matrix_mark(c, t):
    rnd = random.Random(2)
    for col in range(5):
        head = (3, 6, 4, 7, 2)[col]
        for row in range(8):
            if 0 <= head - row < 6:
                c.image.paste(rgb(t.text) if head == row else mix(t.bg, t.accent, 1 - (head - row) * 0.16),
                              ((16 + col * 32) * c.z, (8 + row * 22) * c.z), glyph(32 * c.z, rnd.randrange(56)))


def blaupause_mark(c, t):
    handheld(c, 8, 56, 176, 78, t.text, 2.6)


def papier_mark(c, t):
    c.text(96, 146, "h", ROZHA, 184, t.accent, "ms")


def handheld_mark(c, t):
    sprite(c, "cart", 24, 18, 12, t.text)


def plakat_mark(c, t):
    c.circle(96, 96, 84, fill=t.text)
    icon(c, "launch", 102, 96, 74, t.bg)


KOMPLETT = (
    Theme("vela", "Vela", 0x000000, 0x14110F, 0x1D1917, 0x3A2413, 0x3B342F, 0xF2EDE8, 0xA39B93, 0xF27A1A, 0x000000,
          VOLTAIRE, vela_home, vela_back, vela_boot),
    Theme("pulsar", "Pulsar", 0x080C18, 0x0F1730, 0x141E3C, 0x24365F, 0x34456E, 0xE6EEFC, 0x8C9ABA, 0x7DB8FF, 0x080C18,
          SOMETYPE, pulsar_home, pulsar_back, pulsar_boot, mono=SOMETYPE, radius=2),
    Theme("fjell", "Fjell", 0x0D1714, 0x15231E, 0x1B2D27, 0x34472F, 0x3A5046, 0xEEF2E6, 0x97A89D, 0xCFDC74, 0x0D1714,
          FAMILJEN, fjell_home, fjell_back, fjell_boot, radius=26),
    Theme("iris", "Iris", 0x12080A, 0x1F0E11, 0x2A1317, 0x4F181B, 0x59292D, 0xF8ECE8, 0xB3928F, 0xFF4A3D, 0x12080A,
          SCHIBSTED, iris_home, iris_back, iris_boot, radius=14),
    Theme("mosaik", "Mosaik", 0x181C21, 0x292C31, 0x33373D, 0x5A4F22, 0x4A4F57, 0xF1ECDF, 0xA6A79F, 0xFFC93C, 0x181C21,
          JOST, mosaik_home, mosaik_back, mosaik_boot, radius=0),
    Theme("zwei", "Switch 2", 0x2B2C2F, 0x222326, 0x3B3D41, 0x4C5661, 0x55585E, 0xF6F7F8, 0xB3B6BB, 0x3CC8F0, 0x17181A,
          SCHIBSTED, zwei_home, zwei_back, zwei_boot, radius=20),
    Theme("krokus", "Krokus", 0x15101C, 0x1F1828, 0x292036, 0x44345A, 0x4A3C5E, 0xF4EFF6, 0xA99DB6, 0xB596E6, 0x15101C,
          ALICE, krokus_home, krokus_back, krokus_boot, radius=22),
    Theme("samt", "Samt", 0x13082A, 0x1D0F3C, 0x281752, 0x4A2B82, 0x4B3480, 0xF8F0E6, 0xAEA0C6, 0xFFB68C, 0x13082A,
          FEDERO, samt_home, samt_back, samt_boot, radius=8),
    Theme("flut", "Flut", 0x03201F, 0x082B29, 0x0D3835, 0x17574F, 0x23655E, 0xE8F6F1, 0x8AB0A8, 0x48D8B2, 0x03201F,
          TENOR, flut_home, flut_back, flut_boot, radius=30),
    Theme("vinyl", "Vinyl", 0x1D1310, 0x281B17, 0x34241F, 0x5A3830, 0x5C443C, 0xF8ECE4, 0xB8A196, 0xF29DB2, 0x1D1310,
          RIGHTEOUS, vinyl_home, vinyl_back, vinyl_boot, radius=12),
    Theme("mobile", "Mobile", 0x1C1C1A, 0x262624, 0x32322F, 0x4D4B44, 0x55534C, 0xF5F1E6, 0xAAA79B, 0xF0E3C1, 0x1C1C1A,
          JOSEFIN, mobile_home, mobile_back, mobile_boot, radius=0),
)
HEKATE = (
    Theme("matrix", "Matrix", 0x000000, 0x031208, 0x04190B, 0x0B4A20, 0x0F5A29, 0xD9FFE4, 0x2FA357, 0x1FE668, 0x000000,
          TECH, matrix_home, matrix_back, matrix_boot, recolor=2, radius=0, border=1, tab=1, bars=0, opa=230),
    Theme("blaupause", "Blaupause", 0x1A4380, 0x1F4C8E, 0x1A4380, 0x3A6BB0, 0x9DBBE3, 0xFFFFFF, 0xB5CCEC, 0xFFFFFF, 0x1A4380,
          B612, blaupause_home, blaupause_back, blaupause_boot, mono=B612, recolor=2, radius=0, border=2, opa=255, tab=1),
    Theme("papier", "Papier", 0xF2EDE1, 0xE7E0D0, 0xEAE4D6, 0xD8CEB9, 0xB9B0A0, 0x1C1A17, 0x6A6358, 0xA6281C, 0xF2EDE1,
          NEWS, papier_home, papier_back, papier_boot, recolor=1, radius=0, border=1, opa=255, tab=0),
    Theme("handheld", "Handheld", 0xC5CBA4, 0xB7BE94, 0xB7BE94, 0x8D966C, 0x59623F, 0x20261A, 0x4A5236, 0x20261A, 0xC5CBA4,
          JERSEY, handheld_home, handheld_back, handheld_boot, mono=JERSEY, recolor=2, radius=0, border=4, opa=255, tab=1, bars=0),
    Theme("plakat", "Plakat", 0xF3B8C4, 0xEDA9B7, 0xEDA9B7, 0xD98A9B, 0x0F3D31, 0x0F3D31, 0x3F5F50, 0x0F3D31, 0xF3B8C4,
          ARCHIVO, plakat_home, plakat_back, plakat_boot, recolor=1, radius=0, border=3, opa=255, tab=1),
)


# ---------------------------------------------------------------- Dateien für hekate

SAMPLE = "Console Info More Configs emuMMC Power Off Reload Boot entries 0123"


def nyx_font(spec, height, letter_space, target=None, cell=None, size=None):
    """Schrift im Format von nyx/look.c. target ist die Breite von SAMPLE, cell die feste Breite je Zeichen."""
    scale = 4

    def cell_width(face, letter):
        if cell:
            return cell
        left, _, right, _ = face.getbbox(letter, anchor="ls")
        # Der Abstand zwischen den Buchstaben kommt von Nyx dazu.
        return max(round(face.getlength(letter) / scale) - letter_space, 4 if letter == " " else math.ceil((right - left) / scale), 1)

    fixed, size = size, size or height * 0.92
    while True:
        face = font(spec, size * scale)
        wide = face.getlength("0") / scale if cell else sum(cell_width(face, ch) + letter_space for ch in SAMPLE)
        up, down = -face.getbbox("T", anchor="ls")[1], face.getbbox("gjp", anchor="ls")[3]
        if fixed or wide <= (cell or target) and (up + down) / scale <= height * 0.94:
            break
        size *= 0.985
    base = min(round((height - (up + down) / scale) / 2 + up / scale), height - math.ceil(down / scale))
    table, data = [], b""
    for code in range(32, 127):
        letter = chr(code)
        width = cell_width(face, letter)
        left, _, right, _ = face.getbbox(letter, anchor="ls")
        shift = (width * scale - face.getlength(letter)) / 2 if cell else (width * scale - left - right) / 2
        big = Image.new("L", (width * scale, height * scale))
        ImageDraw.Draw(big).text((shift, base * scale), letter, font=face, fill=255, anchor="ls")
        table.append(width | len(data) << 8)
        data += big.resize((width, height), Image.BOX).tobytes()
    return struct.pack("<4sBBHI95I", b"VFNT", height, 0, 95, len(data), *table) + data


def theme_ini(t, areas, picks):
    out = ["[look]"]
    for key, value in (("bg", t.bg), ("panel", t.panel), ("button", t.button), ("press", t.press), ("line", t.line),
                       ("text", t.text), ("hint", t.hint), ("accent", t.accent), ("onaccent", t.on_accent)):
        out.append(f"{key}={value:06X}")
    for key in ("recolor", "radius", "border", "opa", "tab", "bars"):
        out.append(f"{key}={getattr(t, key)}")
    out += ["", "[home]"] + [f"{key}={','.join(map(str, area))}" for key, area in areas.items()]
    out += ["", "[select]"] + [f"{key}={','.join(map(str, pick[:5]))}," + ",".join(f"{v:06X}" for v in pick[5:]) for key, pick in picks.items()]
    return "\n".join(out) + "\n"


def check_areas(t, areas):
    need = {"launch", "more", "payloads", "emummc", "tools", "settings", "reload", "reboot", "off"}
    assert need <= set(areas), (t.name, need - set(areas))
    boxes = [(k, *areas[k]) for k in need]
    for k, x, y, w, h in boxes:
        assert x >= 0 and y >= TOP and x + w <= 1280 and y + h <= BOTTOM + 2, (t.name, k, x, y, w, h)
        assert w >= 56 and h >= 56, (t.name, k, "zu klein zum Tippen", w, h)
    for i, (k, x, y, w, h) in enumerate(boxes):
        for m, a, b, d, e in boxes[i + 1:]:
            assert x >= a + d or a >= x + w or y >= b + e or b >= y + h, (t.name, k, m, "überlappen")


# Dauer eines Durchlaufs in Sekunden, Bilder je Sekunde und Zahl der Farben.
MOTION = {"vela": (10, 30, 256), "pulsar": (8, 30, 64), "fjell": (7, 26, 20), "iris": (10, 30, 64), "mosaik": (8, 30, 64), "zwei": (7, 30, 64),
          "krokus": (9, 30, 64), "samt": (8, 30, 64), "flut": (8, 30, 64), "vinyl": (8, 30, 64), "mobile": (12, 30, 64),
          "matrix": (6, 30, 16), "blaupause": (10, 30, 64), "papier": (6, 30, 64), "handheld": (10, 20, 16), "plakat": (7, 30, 32)}


def _moment(job):
    name, k = job
    t = next(t for t in KOMPLETT + HEKATE if t.name == name)
    c = Canvas(back=t.bg)
    c.k = k
    t.home(c, t)
    return c.finish()


def motion(t):
    """Startseite und home.anim eines Themes."""
    seconds, rate, colors = MOTION[t.name]
    count = seconds * rate
    return bewegung.pack(lambda n: _moment((t.name, n / count)), count, [rgb(t.bg), rgb(t.text), rgb(t.accent)], colors, 1000 // rate)


def boot_picture(t, version):
    c = Canvas(back=t.bg)
    t.boot(c, t, "Vela", version)
    return c.finish()


def boot_logo(t, version):
    """Startbild für hekate, dort liegt es quer."""
    return design.bmp32(boot_picture(t, version).transpose(Image.ROTATE_90))


def hekate_files(t, version, move=True):
    """Alles, was ein Theme in bootloader/ braucht. Schlüssel sind Pfade ab der SD-Karte."""
    pictures = {}
    c = Canvas(back=t.bg)
    areas = t.home(c, t)
    picks = c.picks
    check_areas(t, areas)
    assert set(picks) == set(areas) - {"cursor"}, (t.name, set(picks) ^ set(areas))
    if move:
        pictures["home"], moving = motion(t)
    else:
        pictures["home"], moving = c.finish(), None
    c = Canvas(back=t.bg)
    t.back(c, t)
    pictures["background"] = c.finish()
    boot = boot_picture(t, version)

    files = {f"bootloader/res/{name}.bmp": design.bmp32(image) for name, image in pictures.items()}
    files["bootloader/bootlogo.bmp"] = design.bmp32(boot.transpose(Image.ROTATE_90))
    files["bootloader/res/theme.ini"] = theme_ini(t, areas, picks).encode()
    files["bootloader/res/font30.bin"] = nyx_font(t.ui, 30, 3, target=WIDTH30, size=2 * JERSEY_GRID if t.ui is JERSEY else None)
    files["bootloader/res/font20.bin"] = nyx_font(t.ui, 20, 1, target=WIDTH20 * 0.97)
    files["bootloader/res/fontmono.bin"] = nyx_font(t.mono, 20, 0, cell=10)
    if moving:
        files["bootloader/res/home.anim"] = moving
    mark = pictures["mark"] = emblem(t, 192)
    for name, image in design.icons(rgb(t.accent)):
        image = mark if name == "emummc_nobox" else image
        files[f"bootloader/res/{name}.bmp"] = design.bmp32(image)
    return files, {**pictures, "bootlogo": boot}


def emblem(t, size, width=None, height=None):
    """Das Zeichen des Themes, auf Wunsch mittig in einem größeren Feld."""
    c = Canvas(192, 192, back=t.bg, zoom=max(2, math.ceil(size * 2 / 192)))
    if t.name in motive.MOTIVE:
        motive.MOTIVE[t.name](c, t, 96, 96, 86, 0.05)
    else:
        globals()[f"{t.name}_mark"](c, t)
    mark = c.image.resize((size, size), Image.LANCZOS)
    out = Image.new("RGB", (width or size, height or size), rgb(t.bg))
    out.paste(mark, ((out.width - size) // 2, (out.height - size) // 2))
    return out


# Breite von SAMPLE in den Schriften, die Nyx mitbringt, samt Abstand zwischen den Buchstaben.
WIDTH30, WIDTH20 = 951, 616


# ---------------------------------------------------------------- HOME-Menü

def vela_wall(c, t):
    c.paste(design.galaxy(1280, 720, 610, colors=tuple(mix(0, v, 0.42) for v in (design.CORE, design.EMBER, design.CLAY, design.WIRE)),
                          center=(640, 380)), 0, 0)


def pulsar_wall(c, t):
    pulses(c, t, 0, 1280, 130, 26, 23, 640, 420, 70, mix(t.bg, t.text, 0.26), accents=(12,))


def fjell_wall(c, t):
    contours(c, mix(t.bg, t.accent, 0.12), mix(t.bg, t.accent, 0.27))


def iris_wall(c, t):
    aperture(c, 640, 360, 760, 300, [mix(t.bg, t.accent, v) for v in (0.09, 0.17, 0.12, 0.21)], t.bg, width=8)
    c.circle(640, 360, 262, line=mix(t.bg, t.accent, 0.3), width=2)


def krokus_wall(c, t):
    motive.krokus(c, t, 640, 372, 452, 0.2, 0.34)


def samt_wall(c, t):
    motive.curtain(c, t, -20, 1300, 0, 760, 12, 0.1, 0.5, hem=False)


def flut_wall(c, t):
    motive.sea(c, t, 0, 1280, 250, 720, 640, 38, 0.1, 0.5)


def vinyl_wall(c, t):
    motive.vinyl(c, t, 400, 330, 420, 0.05, 0.55)


def mobile_wall(c, t):
    motive.whole_mobile(c, t, 560, 72, 1.12, 0.08, 0.5, above=120, longer=205)


def zwei_wall(c, t):
    """Eine ruhige Fläche wie auf der Konsole."""


def mosaik_wall(c, t):
    k = {key: mix(t.bg, tone, 0.22) for key, tone in mosaik_colors(t).items()}
    tiles(c, 0, 0, 160, "gyc dwd gsa ywb dso gyc swd gya/ywb gyo syc gsd ywa dwb gyo swc/gsd wyb dwv syh gwa ysd dwc gsb"
          "/swa gyd dsc gwb syo dya gsd ywb/gyc dwd gsa ywb dso gyc swd gya", k)


def homescreen_icon(t, name):
    """Symbole der unteren Leiste, 64 x 56, durchsichtiger Grund."""
    c = Canvas(64, 56, back=0, zoom=4)
    w, white = 3.4, 0xFFFFFF

    def line(*points):
        c.line(points, white, w, round_ends=True)

    if name == "album":
        c.rect(14, 12, 36, 32, line=white, width=w, radius=5)
        line((18, 38), (28, 27), (35, 34), (40, 30), (46, 36))
    elif name == "news":
        c.rect(14, 13, 36, 24, line=white, width=w, radius=6)
        line((24, 37), (24, 44), (32, 37))
    elif name == "shop":
        line((16, 20), (48, 20), (45, 44), (19, 44), (16, 20))
        c.arc(32, 20, 8, 180, 360, white, w)
    elif name == "controller":
        c.rect(12, 17, 40, 23, line=white, width=w, radius=11)
        line((23, 24), (23, 33))
        line((18.5, 28.5), (27.5, 28.5))
        c.circle(41, 28.5, 3.2, fill=white)
    elif name == "settings":
        for y, k in ((18, 40), (28, 24), (38, 36)):
            line((15, y), (49, y))
            c.circle(k, y, 5, fill=white)
    elif name == "power":
        c.arc(32, 30, 14, -52, 232, white, w)
        line((32, 11), (32, 27))
    elif name == "nso":
        c.circle(32, 28, 16, line=white, width=w)
        c.circle(32, 28, 6, fill=white)
    elif name == "card":
        line((21, 11), (38, 11), (45, 18), (45, 45), (21, 45), (21, 11))
        line((28, 18), (28, 23))
        line((35, 18), (35, 23))
    elif name == "share":
        c.circle(20, 28, 5.5, fill=white)
        c.arc(20, 28, 15, -48, 48, white, w)
        c.arc(20, 28, 25, -42, 42, white, w)
    image = Image.new("RGBA", (64, 56), (*rgb(SYMBOLE[name] if t.name == "zwei" else t.accent), 255))
    image.putalpha(c.finish().convert("L"))
    return image


HOME_ICONS = ("album", "news", "shop", "controller", "settings", "power", "nso", "card", "share")
HOME_PARTS = {"home": "scene", "lock": "boot", "apps": "back", "set": "back", "news": "back", "user": "back", "psl": "back"}


def encoded(image, form, **options):
    out = io.BytesIO()
    image.save(out, form, **options)
    return out.getvalue()


# Ab dieser Firmware passt die Anordnung aus assets/home. Ältere bekommen das HOME-Menü mit stehendem Bild.
HOME_LAYOUT = 2000

# Bewegung des Hintergrunds: Dauer in Sekunden, waagerecht, senkrecht, Grad, Größe, Atmen in der Breite und Höhe.
DRIFT = {"vela": (48, 26, 12, 7, 1.27, 0.03, 0.03), "pulsar": (22, 44, 0, 0, 1.12, 0, 0.11), "fjell": (30, 78, 38, 0, 1.17, 0.03, 0.03),
         "iris": (36, 0, 0, 13, 1.46, 0.06, 0.06), "mosaik": (32, 72, 40, 0, 1.14, 0, 0), "zwei": (40, 0, 0, 0, 1.0, 0, 0),
         "krokus": (36, 0, 0, 11, 1.42, 0.05, 0.05), "samt": (26, 30, 0, 0, 1.16, 0.05, 0), "flut": (24, 90, 14, 0, 1.22, 0, 0.03),
         "vinyl": (40, 40, 22, 6, 1.30, 0, 0), "mobile": (30, 34, 0, 3, 1.16, 0.04, 0)}
DRIFT_FRAMES = 64000  # Bilder zu je 1/60 Sekunde, mehr fasst das Format nicht


def drift(t, seconds):
    """Lage des Hintergrunds: x, y, Drehung, Breite, Höhe."""
    period, dx, dy, turn, size, wide, high = DRIFT[t.name]
    a = 2 * math.pi * seconds / period
    return dx * math.sin(a), dy * math.sin(2 * a), turn * math.sin(a), size + wide * math.sin(2 * a), size + high * math.sin(2 * a)


def _wave(size, speed, period, base=0.0):
    """Eine Sinuswelle als Stützstellen. Blend ist die Steigung je Bild."""
    step = period * 60 / speed / 4
    keys = []
    for i in range(int(DRIFT_FRAMES / step) + 1):
        value, slope = ((0, 1), (1, 0), (0, -1), (-1, 0))[i % 4]
        keys.append({"Frame": round(i * step, 3), "Value": round(base + size * value, 5),
                     "Blend": round(size * slope * math.pi / 2 / step, 7)})
    return keys


# Fassungen je Theme: leicht treibend oder bewegt wie hekate, beides auch ohne alles was online ist. Mit „hekate“ stürzte das HOME-Menü bis
# 1.9.12 auf Firmware 22.5.0 beim Start ab (2168-0002), seitdem reichen dafür höchstens 30 Flächen, siehe leben.py.
# „sicher“ ist die Anordnung bis 1.8 ohne jeden Zusatz aus menue.py. Sie lief auf einer Konsole und springt ein,
# wenn das HOME-Menü mit einer anderen abstürzt.
LOOKS = ("treibend", "schlank", "hekate", "hekate_schlank", "sicher")


def home_layout(t, look):
    """Anordnung des HOME-Menüs mit federnden Symbolen. Der Hintergrund bewegt sich, solange das Menü offen ist.

    Das Menü spielt beim Öffnen eine kurze Animation. Sie läuft hier einfach weiter und führt dabei den Hintergrund.
    Das ganze Bild schwebt, nur bei „hekate“ und „hekate_schlank“ baut die App die einzelnen Flächen aus leben.py ein.
    """
    folder = Path(__file__).parent / "assets/home"
    layout = json.loads((folder / "layout.json").read_text())
    layout["Anims"] += json.loads((folder / "ankunft.json").read_text())["Anims"]
    period, dx, dy, turn, size, wide, high = DRIFT[t.name]
    moves = [(0, _wave(dx, 1, period)), (1, _wave(dy, 2, period)), (5, _wave(turn, 1, period)),
             (6, _wave(wide, 2, period, size)), (7, _wave(high, 2, period, size))]
    tag = {"Unknown": 0, "TagType": "FLPA", "Entries": [
        {"Index": 0, "AnimationTarget": target, "DataType": 2, "KeyFrames": keys if any(k["Blend"] for k in keys) else keys[:1],
         "FLEUUnknownInt": 0, "FLEUEntryName": ""} for target, keys in moves]}
    led = 0
    for item in layout["Anims"]:
        anim = json.loads(item["AnimJson"])
        for entry in anim["pai1"]["Entries"]:
            if entry["Name"] == "L_BgNml":
                entry["Tags"] = [part for part in entry["Tags"] if part["TagType"] != "FLPA"] + ([tag] if not look.startswith("hekate") else [])
                anim["pai1"]["FrameSize"] = DRIFT_FRAMES
                led += 1
        item["AnimJson"] = json.dumps(anim, separators=(",", ":"))
    if led != 5:
        raise ValueError(f"assets/home/layout.json: Hintergrund {led}-mal gefunden")
    layout["TargetFirmware"] = HOME_LAYOUT
    layout["PatchName"] = f"Vela {t.title}"
    common = json.loads((folder / "common.json").read_text())
    if look != "sicher":
        menue.home(t, layout)
        if look.endswith("schlank"):
            menue.slim(layout)
        menue.common(t, common)
    return json.dumps(layout, separators=(",", ":")), json.dumps(common, separators=(",", ":")) if look != "sicher" else (folder / "common.json").read_text()


def nxthemes(t):
    """Ein Theme je Bereich des HOME-Menüs, im Format des NXThemes Installer."""
    scene = leben.SCENES[t.name](t)
    images = {"scene": scene.draw(0), "wall": wall(t)}
    for kind in ("boot", "back"):
        c = Canvas(back=t.bg)
        if kind == "boot":
            t.boot(c, t, None, None)
        else:
            t.back(c, t)
        images[kind] = c.finish().convert("RGB")
    pictures = {kind: encoded(image, "DDS", pixel_format="DXT1") for kind, image in images.items()}
    pictures["sheet"] = encoded(scene.sheet.image(), "DDS", pixel_format="DXT5")
    icons = {f"{name}.png": encoded(homescreen_icon(t, name), "PNG") for name in HOME_ICONS}

    def packed(part, image, **files):
        out = io.BytesIO()
        info = {"Version": 17, "Target": part, "ThemeName": f"Vela {t.title}", "Author": "Labtoso", "LayoutInfo": ""}
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
            for name, data in {"info.json": json.dumps(info), "image.dds": pictures[image], **files}.items():
                archive.writestr(zipfile.ZipInfo(name, (2020, 1, 1, 0, 0, 0)), data, zipfile.ZIP_DEFLATED)
        return out.getvalue()

    for part, kind in HOME_PARTS.items():
        if part != "home":
            yield part, packed(part, kind, **{"layout.json": menue.page(t, part, HOME_LAYOUT)})
    # Ein eigenes Programm mit wenig Speicher, deshalb das Bild in halber Größe. Eingebaut wird es in Seiten.cpp.
    pictures["small"] = encoded(images["back"].resize((640, 360), Image.LANCZOS), "DDS", pixel_format="DXT1")
    yield "controller", packed("news", "small", **{"layout.json": menue.page(t, "controller", HOME_LAYOUT)})
    yield "home_ruhig", packed("home", "wall", **icons)
    for look in LOOKS:
        layout, common = home_layout(t, look)
        files = {**icons, "layout.json": layout, "common.json": common}
        if look.startswith("hekate"):
            files["scene.json"] = scene.data()
        yield f"home_{look}", packed("home", "sheet" if look.startswith("hekate") else "wall", **files)


# ---------------------------------------------------------------- Ultrahand, Sphaira, Installer

def ultrahand_ini(t, base):
    """Leitet das Ultrahand-Theme aus dem mitgelieferten ab, damit neue Schlüssel nie fehlen."""
    accent, text, muted, line, night, press = (f"{v:06X}" for v in (t.accent, t.text, t.hint, t.line, t.bg, t.press))
    rules = (
        (r"(invalid|bad_ram|battery_low|warning).*color", "E0452F"),
        (r"(bg|backdrop)_color$", night),
        (r"(separator|border|wall|empty|radio_ring|toggle_off)\w*color", line),
        (r"(version|off_text|unfocused|time)\w*color", muted),
        (r"^click_color$", accent if t.name == "vela" else press),
        (r"(highlight|logo|click_color|progress_color|^on_text|star|trackbar_full|scrollbar_color|selection_text"
         r"|selection_value|inprogress|radio_selected|toggle_on|table_info|table_section|ult_)\w*", accent),
        (r"\w*text_color$|^(clock|temperature|battery|bottom_button|default_\w+)_color$", text),
    )
    lines = []
    for row in base.splitlines():
        match = re.match(r"^(\w+)=([0-9A-Fa-f]{6})$", row)
        if match:
            row = f"{match[1]}={next((value for rule, value in rules if re.search(rule, match[1])), match[2])}"
        lines.append(row)
    return ("\n".join(lines) + "\n").encode()


WALL_SECONDS, WALL_RATE = 6, 24


def _wall_moment(t, k):
    """Hintergrund des Overlays: 448 x 720, leise genug für die Menütexte. Unten bleibt Platz für die Knopfzeile."""
    c = Canvas(1280 if t.name == "fjell" else 448, 720, back=t.bg)
    c.k = k
    if t.name == "vela":
        living_galaxy(c, k, 224, 430, 330, weight=1.2, light=0.24)
    elif t.name == "pulsar":
        pulses(c, t, 0, 448, 300, 14, 25, 224, 190, 70, mix(t.bg, t.text, 0.2), accents=(6,))
    elif t.name == "fjell":
        terrain(c, t, 0.10, 0.20)
        c.image = c.image.crop((80 * c.z, 0, 528 * c.z, 720 * c.z))
        c.w, c.draw = 448, ImageDraw.Draw(c.image)
    elif t.name == "iris":
        aperture(c, 224, 440, 330, 150 + 50 * (0.5 - 0.5 * math.cos(2 * math.pi * k)), [mix(t.bg, t.accent, v) for v in (0.07, 0.13, 0.09, 0.16)],
                 t.bg, turn=11 + 180 * k, width=5)
    elif t.name == "mosaik":
        turning_tiles(c, 0, 196, 149.34, "gyc dwd gsa/ywb gyo syc/gsd wyb dwv", {key: mix(t.bg, tone, 0.16) for key, tone in mosaik_colors(t).items()})
    elif t.name == "zwei":
        konsole(c, 224, 440, 330, 22 * _andocken(k), mix(t.bg, AZUR, 0.2), mix(t.bg, KORALLE, 0.2), mix(t.bg, 0, 0.25), mix(t.bg, t.text, 0.05), mix(t.bg, 0, 0.1))
    elif t.name == "samt":
        motive.curtain(c, t, -10, 458, 0, 760, 5, k, 0.24, hem=False)
    elif t.name == "flut":
        motive.sea(c, t, 0, 448, 300, 700, 448, 16, k, 0.2)
    elif t.name in motive.MOTIVE:
        motive.MOTIVE[t.name](c, t, 224, 430, 230, k, 0.2)
    c.rect(0, 648, 448, 72, fill=t.bg)
    return c.finish()


def ultrahand_wallpaper(t):
    count = WALL_SECONDS * WALL_RATE
    return bewegung.wallpaper(lambda n: _wall_moment(t, n / count), count, WALL_RATE)


def sphaira_ini(t):
    """Farben für Sphaira."""
    def tone(value):
        return "0x%02x%02x%02x" % rgb(value)

    soft, panel = mix(t.bg, t.line, 0.6), tone(t.panel)
    return f"""[meta]
name=Vela {t.title}
author=Labtoso
version=1.0.0
inherit=romfs:/themes/base_black_theme.ini

[theme]
background = {tone(t.bg)}
grid = {panel}
popup = {panel}
error = 0xe0452f

line = {tone(t.line)}
line_separator = {tone(soft)}

text = {tone(t.text)}
text_info = {tone(t.hint)}
text_selected = {tone(t.accent)}
selected_background = {tone(t.button)}

sidebar = {tone(t.bg)}f0

scrollbar = {tone(t.accent)}
scrollbar_background = ; hide the background

progressbar = {tone(t.accent)}
progressbar_background = {tone(soft)}

highlight_1 = {tone(t.accent)}
highlight_2 = {tone(t.accent)}
""".encode()


SPHAIRA_ORIGINAL = b"[meta]\nname=Original\nauthor=Sphaira\nversion=1.0.0\ninherit=romfs:/themes/base_black_theme.ini\n"
TITLE_FACES = {"pulsar": SOMETYPE_BOLD, "fjell": FAMILJEN_BOLD, "iris": KRONA, "mosaik": JOST_BOLD, "zwei": SCHIBSTED_BOLD,
               "krokus": ALICE, "samt": LIMELIGHT, "flut": TENOR, "vinyl": RIGHTEOUS, "mobile": JOSEFIN_BOLD}


LOGO_SECONDS, LOGO_RATE = 6, 60  # so schnell wie der Bildschirm


def _logo_moment(t, k):
    """Das bewegte Zeichen im Update-Programm, 600 x 540."""
    c = Canvas(1280 if t.name == "fjell" else 600, 720 if t.name == "fjell" else 540, back=t.bg)
    c.k = k
    if t.name == "vela":
        living_galaxy(c, k, 300, 270, 270)
    elif t.name == "pulsar":
        pulses(c, t, 40, 560, 170, 13, 25, 300, 200, 100, mix(t.bg, t.text, 0.75), accents=(6,))
    elif t.name == "fjell":
        terrain(c, t, 0.45, 0.95)
        z = c.z
        hill = c.image.crop((60 * z, 60 * z, 660 * z, 600 * z))
        mask = Image.new("L", hill.size)
        ImageDraw.Draw(mask).ellipse((50 * z, 20 * z, 550 * z, 520 * z), fill=255)
        c.image = Image.composite(hill, Image.new("RGB", hill.size, rgb(t.bg)), mask)
        c.w, c.h, c.draw = 600, 540, ImageDraw.Draw(c.image)
        c.circle(300, 270, 250, line=t.accent, width=3)
    elif t.name == "iris":
        aperture(c, 300, 270, 240, 105 + 60 * math.cos(2 * math.pi * k), [mix(t.bg, t.accent, v) for v in (0.45, 0.8, 0.6, 1)], t.bg, turn=11 + 180 * k, width=4)
    elif t.name == "zwei":
        konsole(c, 300, 270, 440, 40 * _andocken(k), body=0x101113)
    elif t.name == "mosaik":
        turning_tiles(c, 90, 60, 140, "gyc dwd gsa/ywb gyo syc/gsd wyb dwv", mosaik_colors(t))
    else:
        motive.MOTIVE[t.name](c, t, 300, 270, 240, k)
    return c.finish()


def installer(t):
    """Aussehen des Update-Programms, siehe update/quelle/oberflaeche.c."""
    def face(spec, size):
        return Path(design.__file__).parent / "assets" / spec[0], size, list(spec[1:]) or None, 0

    count = LOGO_SECONDS * LOGO_RATE
    logo, moving = bewegung.pack(lambda n: _logo_moment(t, n / count), count, [rgb(t.bg), rgb(t.accent)], 48, 17, turned=True)
    if t.name == "vela":
        return design.installer_assets(emblem=logo, motion=moving)
    title = TITLE_FACES[t.name]
    faces = (face(title, 50), face(t.ui, 124), face(t.ui, 29), face(t.ui, 22))
    return design.installer_assets(rgb(t.bg), rgb(t.text), rgb(t.hint), rgb(t.accent), rgb(t.panel), rgb(t.on_accent),
                                   emblem=logo, motion=moving, faces=faces)


def system_logo(t, offsets):
    """Das Zeichen des Themes beim Start der Konsole."""
    logo = None if t.name == "vela" else emblem(replace(t, bg=0), 290, 308, 350)
    return {f"atmosphere/exefs_patches/bootlogo/{build_id}.ips": patch for build_id, patch in design.system_logo_patches(offsets, logo)}


ORIGINAL = "original"


def original_files(offsets):
    """Der Weg zurück: hekate, wie es ausgeliefert wird, und das Logo von Nintendo beim Systemstart.

    Dateien, die hekate nicht lesen kann, behandelt es so, als wären sie nicht da: Es zeigt dann sein eigenes Logo,
    seinen Hintergrund und seine Symbole. Damit kann ein Update die Dateien von Vela zurücklegen, und der Ordner
    macht sie danach wieder unwirksam.
    """
    nothing = bytes(64)
    files = {
        "bootloader/bootlogo.bmp": nothing,
        "bootloader/res/theme.ini": b"# Original\n",
        "bootloader/res/background.bmp": nothing,
        "bootloader/res/home.bmp": nothing,
    }
    for name, _ in design.icons():
        files[f"bootloader/res/{name}.bmp"] = nothing
    for build_id in offsets:
        files[f"atmosphere/exefs_patches/bootlogo/{build_id}.ips"] = b"PATCHEOF"
    # Das Update-Programm gibt es nur in Vela, hier in den Farben von hekate.
    grey, turquoise = (45, 45, 45), (0, 255, 200)
    files["config/vela/installer.bin"] = design.installer_assets(grey, (255, 255, 255), (168, 168, 168), turquoise, (74, 74, 74), grey,
                                                                 emblem=design.card_picture(grey, (255, 255, 255), turquoise))
    return files


# Steht in jedem Theme-Ordner. Die App lädt ein Theme neu, wenn ihre eigene Nummer eine andere ist.
STAND = 15
STAND_FILE = "config/vela/theme_stand"

# Was ein Theme bewegt, für die Infoseite in der App.
ABOUT = {
    "vela": "Die Galaxie aus dem Logo schwenkt um ihren Kern. Von dort läuft Licht über die Sterne nach außen.",
    "pulsar": "Ein Gebirge aus Linien, wie die Funksignale eines Pulsars. Jeder Hügel steigt, fällt und wandert.",
    "fjell": "Eine Wanderkarte. Die Höhenlinien fließen langsam zu den Gipfeln.",
    "iris": "Die Blende einer Kamera dreht sich und atmet dabei.",
    "zwei": "Die Controller lösen sich von der Konsole und rasten wieder ein. HOME-Menü ruhig und grau, mit runden Kacheln, Kapsel unten und bunten Symbolen.",
    "mosaik": "Geometrische Fliesen drehen sich nacheinander um ein Viertel weiter.",
    "krokus": "Eine Blüte in Lila öffnet und schließt sich, in der Mitte leuchtet Safran.",
    "samt": "Ein Vorhang aus violettem Samt schwingt vor der Bühne, der Saum ist apricot.",
    "flut": "Vier Schichten Wasser in Jadegrün laufen gegeneinander.",
    "vinyl": "Eine Schallplatte mit Etikett in Rosé dreht sich auf warmem Kakaobraun.",
    "mobile": "Scheiben in Elfenbein, Ziegel, Petrol und Ocker schweben an dünnen Stäben und drehen sich an ihren Fäden.",
    "original": "Alles wie ab Werk, ohne ein Bild oder eine Farbe von Vela.",
    "matrix": "Grüne Zeichen regnen herab, daneben eine Kommandozeile.",
    "blaupause": "Technische Zeichnung der Switch auf blauem Papier. Der Plotter fährt die Linien ab.",
    "papier": "Titelseite einer Zeitung. Die Schlagzeile zieht als Druckraster durch.",
    "handheld": "Vier Grüntöne und große Bildpunkte, unten läuft eine kleine Figur.",
    "plakat": "Eine riesige Schrift, deren Buchstaben breiter und schmaler werden.",
}


def about(t, original=False):
    """Zeilen der Infoseite: Überschrift und Text im Wechsel."""
    if original:
        return ["Original", ABOUT[ORIGINAL],
                "HOME-Menü", "Das von Nintendo: Startseite, Sperrbildschirm, alle Seiten, Klänge und das Logo beim Systemstart.",
                "hekate", "So wie es kommt: eigenes Startbild, grauer Hintergrund, Schrift, Farben und Symbole von hekate, keine Animation.",
                "Außerdem", "Ultrahand und Sphaira mit ihren eigenen Farben und ohne Hintergrundbild.",
                "Bleibt", "Alle Einträge und Knöpfe funktionieren weiter, auch Tools und Update/Install."]
    if t in HEKATE:
        return ["Bewegung", ABOUT[t.name], "Ändert", "Nur hekate und das Bild beim Einschalten: Startseite, Unterseiten, Schriften, Symbole und Auswahl.",
                "Bleibt", "HOME-Menü, Ultrahand und Sphaira behalten ihr Theme."]
    return ["Bewegung", ABOUT[t.name],
            "HOME-Menü", ("Ruhiger" if t.name == "zwei" else "Langsam treibender") + " Hintergrund, eigene Symbole, eigene Bewegung beim Drücken statt der Drehung. ",
            "Animation", "Y wechselt zwischen Statisch, da treibt das Bild nur leicht, und Animiert wie in hekate. Das wiederholt sich viele Minuten lang ohne Pause. Jede Rückkehr ins HOME-Menü beginnt neu.",
            "Ohne Online", "Plus nimmt eShop, Neuigkeiten, Online, GameShare und virtuelle Spielkarten heraus. Geht mit beidem.",
            "Sperrbildschirm", "Eigenes Bild über die ganze Breite, ohne Neuigkeiten.",
            "Unterseiten", "Eigenes Bild, eigene Farben und Formen für Einstellungen, Benutzerauswahl, Profil, Neuigkeiten, Alle Programme und Controller, dazu für Rückfragen wie „Software beenden?“. Das Album bleibt, wie es ist.",
            "Klänge", "26 eigene Töne für das HOME-Menü, auch für jedes Symbol unten, ab Werk aus. Minus schaltet sie ein.",
            "Außerdem", "hekate, Startbilder, Update-Programm, Ultrahand mit bewegtem Hintergrund und Sphaira."]


PREVIEW = (860, 484)  # so groß zeigt die App die Startseite von hekate


def _hekate_preview(name):
    """Erstes Bild und Bewegung der Startseite für die App, verkleinert und mit weniger Farben."""
    t = next(t for t in KOMPLETT + HEKATE if t.name == name)
    seconds, rate, colors = MOTION[name]
    count = seconds * rate
    first, moving = bewegung.pack(lambda n: _moment((name, n / count)).convert("RGB").resize(PREVIEW, Image.LANCZOS), count,
                                  [rgb(t.bg), rgb(t.text), rgb(t.accent)], min(colors, 64), 1000 // rate)
    box = io.BytesIO()
    with zipfile.ZipFile(box, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path, data in (("bild.png", encoded(first, "PNG")), ("home.anim", moving)):
            info = zipfile.ZipInfo(path, (2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data)
    return name, encoded(first, "JPEG", quality=92, subsampling=0), box.getvalue()


def app_files(previews=True):
    """Bilder, Töne und Themes, die die App Vela Themes mitbringt."""
    nothing = (1, 0, 0, 0, 1, 0, 0)
    rows = [(t.name, t.title, "komplett", t.bg, t.text, t.hint, t.accent, t.on_accent, DRIFT[t.name]) for t in KOMPLETT]
    rows.append((ORIGINAL, "Original", "komplett", 0x2D2D2D, 0xFFFFFF, 0xA8A8A8, 0x00C3E3, 0x000000, nothing))
    rows += [(t.name, t.title, "hekate", t.bg, t.text, t.hint, t.accent, t.on_accent, nothing) for t in HEKATE]
    files = {"themes.txt": "".join(f"{n} {title.replace(' ', '_')} {kind} " + " ".join(f"{c:06x}" for c in colors) + " " + " ".join(map(str, moves)) + "\n"
                                   for n, title, kind, *colors, moves in rows).encode(),
             "stand": str(STAND).encode()}
    for t in KOMPLETT:
        for part, data in nxthemes(t):
            files[f"{t.name}_{part}.nxtheme"] = data
        scene = leben.SCENES[t.name](t)
        files[f"{t.name}.json"] = scene.data().encode()
        files[f"{t.name}_bogen.png"] = encoded(scene.sheet.image(), "PNG", optimize=True)
        files[f"{t.name}_schlank.png"] = encoded(home_front(t, slim=True), "PNG")
        for path, data in klaenge.theme_files(t.name if t.name in klaenge.THEMES else "vela").items():
            files[f"klang/{t.name}/{path}"] = data
    for name, t in [(t.name, t) for t in KOMPLETT] + [(ORIGINAL, None)]:
        files[f"{name}.jpg"] = encoded(wall(t), "JPEG", quality=90, subsampling=0)
        files[f"{name}.png"] = encoded(home_front(t), "PNG")
    for t in KOMPLETT + HEKATE:
        files[f"{t.name}.txt"] = "\n".join(about(t)).encode()
    files[f"{ORIGINAL}.txt"] = "\n".join(about(None, original=True)).encode()
    if previews:
        with ProcessPoolExecutor(min(4, os.cpu_count())) as workers:
            for name, still, moving in workers.map(_hekate_preview, [t.name for t in KOMPLETT + HEKATE]):
                files[f"{name}_hekate.jpg"], files[f"{name}_hekate.zip"] = still, moving
    c = Canvas(256, 256, back=0)
    for i, t in enumerate(KOMPLETT[1:5]):
        c.rect(i % 2 * 128, i // 2 * 128, 128, 128, fill=t.bg)
        c.paste(emblem(t, 84).convert("RGBA"), i % 2 * 128 + 22, i // 2 * 128 + 22)
    c.circle(128, 128, 44, fill=0)
    c.paste(emblem(KOMPLETT[0], 60).convert("RGBA"), 98, 98)
    files["symbol.jpg"] = encoded(c.finish().convert("RGB"), "JPEG", quality=95, subsampling=0)
    return files


def wall(t):
    c = Canvas(back=t.bg if t else 0x2D2D2D)
    if t:
        globals()[f"{t.name}_wall"](c, t)
    return c.finish().convert("RGB")


def home_front(t, slim=False):
    """Was im HOME-Menü ungefähr vor dem Hintergrund liegt. t=None zeigt die Anordnung von Nintendo."""
    text, accent = (t.text, t.accent) if t else (0xFFFFFF, 0x00C3E3)
    tile = mix(t.bg, t.text, 0.14) if t else 0x464646
    names = ("nso", "news", "shop", "album", "share", "controller", "card", "settings", "power")
    if slim:
        names = ("album", "controller", "settings", "power")
    first = 640 - 42 * (len(names) - 1)
    shots = []
    for back in (0x000000, 0xFFFFFF):
        c = Canvas(back=back)
        for i in range(4):
            c.circle(74 + i * 61, 76, 25, fill=mix(tile, accent, 0.25 * i if t else 0))
        c.text(1160, 86, "12:30", VOLTAIRE, 32, text, "rs")
        c.rect(1180, 66, 34, 18, line=text, width=2)
        if t:
            cover = 26 if t.name == "zwei" else 44
            for i in range(4):
                c.rect(418 + i * 229, 211, 218, 218, fill=tile, radius=round(cover * 34 / 44))
            c.rect(169, 193, 254, 254, fill=mix(tile, accent, 0.35), radius=cover)
            c.rect(169, 193, 254, 254, line=accent, width=6, radius=cover)
            c.rect(first - 52, 529, 84 * len(names) + 20, 92, fill=tile, radius=46)
        else:
            for i in range(5):
                c.rect(100 + i * 270, 208, 256, 256, fill=tile)
            c.rect(94, 202, 268, 268, line=accent, width=5, radius=4)
            for i in range(len(names)):
                c.circle(first + i * 84, 575, 36, fill=tile)
            c.line([(30, 645), (1250, 645)], 0xA8A8A8, 2)
        image = c.finish()
        for i, name in enumerate(names):
            mark = homescreen_icon(t or replace(KOMPLETT[0], accent=0xFFFFFF), name)
            image.paste(mark, (first + i * 84 - 32, 575 - 28), mark)
        shots.append(np.asarray(image.convert("RGB"), np.float32))
    # Zweimal gezeichnet, auf Schwarz und auf Weiß: Der Unterschied ist die Durchsicht.
    alpha = 1 - (shots[1] - shots[0]).mean(2, keepdims=True) / 255
    color = np.where(alpha > 0.004, shots[0] / np.maximum(alpha, 0.004), 0)
    return Image.fromarray(np.rint(np.concatenate((np.minimum(color, 255), np.clip(alpha, 0, 1) * 255), 2)).astype(np.uint8), "RGBA")


def home_moment(t, seconds, front=None):
    """So sieht das HOME-Menü nach einigen Sekunden aus."""
    x, y, turn, wide, high = drift(t, seconds)
    a = math.radians(turn)
    # Im Menü zeigt y nach oben und die Drehung läuft gegen den Uhrzeiger.
    cos, sin = math.cos(a), math.sin(a)
    px, py = 640 + x, 360 - y
    matrix = (cos / wide, -sin / wide, 640 - (cos * px - sin * py) / wide, sin / high, cos / high, 360 - (sin * px + cos * py) / high)
    image = wall(t).transform((1280, 720), Image.AFFINE, matrix, Image.BICUBIC, fillcolor=(255, 0, 255))
    front = front or home_front(t)
    image.paste(front, (0, 0), front)
    return image


# ---------------------------------------------------------------- Seiten für Ultrahand

CHOICE = "/config/vela/einstellungen.ini"
MENUS = "/config/ultrahand"
HOME_TITLES = ("0100000000001000", "0100000000001007", "0100000000001013", "0100000000001003")


def _build(job):
    """Rechnet einen Teil eines Themes, läuft für mehrere gleichzeitig."""
    name, part = job
    t = next(t for t in KOMPLETT + HEKATE if t.name == name)
    work = {"hekate": lambda: hekate_files(t, "")[0], "installer": lambda: installer(t), "wallpaper": lambda: ultrahand_wallpaper(t)}
    return vorrat.remembered(f"{name}-{part}", work[part])


def build_all():
    """Die langen Rechnungen für alle Themes. Lange Teile zuerst, damit am Ende kein Kern auf den letzten wartet."""
    jobs = [(t.name, part) for part in ("hekate", "installer", "wallpaper") for t in (KOMPLETT if part != "hekate" else KOMPLETT + HEKATE)]
    jobs.sort(key=lambda job: job[0] != "fjell")
    with ProcessPoolExecutor(min(4, os.cpu_count())) as workers:
        return dict(zip(jobs, workers.map(_build, jobs)))


def home_source(name):
    """Woraus der Dienst vela-home das HOME-Menü eines Themes herstellt, dieselben Dateien wie in der App."""
    return {path: data for path, data in app_files(previews=False).items()
            if path == "stand" or path.startswith(f"klang/{name}/") or path.startswith(f"{name}_") and path.endswith(".nxtheme")}


def pack_files(version, offsets, ultrahand_base):
    """Vela und Original kommen mit dem Pack, die übrigen Themes lädt die App einzeln.

    Zurück kommen die Dateien für die SD-Karte und je Theme der Inhalt seines ZIP. Vela liegt auf der Karte
    zusätzlich schon an seinem Platz."""
    files, single = {}, {}
    parts = build_all()
    for t in KOMPLETT + HEKATE:
        name, own = t.name, parts[t.name, "hekate"]
        place = f"config/vela/{'themes' if t in KOMPLETT else 'hekate'}/{name}"
        if name == "vela":
            own["bootloader/bootlogo.bmp"] = boot_logo(t, version)
        if t in KOMPLETT:
            own |= system_logo(t, offsets)
            own["config/vela/installer.bin"] = parts[name, "installer"]
        single[name] = {f"{place}/{path}": data for path, data in own.items()}
        single[name][f"{place}/{STAND_FILE}"] = str(STAND).encode()
        if t in KOMPLETT:
            single[name][f"config/ultrahand/wallpapers/{name}.uaw"] = parts[name, "wallpaper"]
        if name == "vela":
            files.update(own)
    for t in KOMPLETT:
        single[t.name][f"config/ultrahand/themes/{t.name}.ini"] = ultrahand_ini(t, ultrahand_base)
        single[t.name][f"config/sphaira/themes/{t.name}.ini"] = sphaira_ini(t)
    files.update(single["vela"])
    files.update({f"config/vela/themes/{ORIGINAL}/{path}": data
                  for path, data in original_files(offsets).items()})
    files[f"config/ultrahand/themes/{ORIGINAL}.ini"] = ultrahand_base.encode()
    files[f"config/sphaira/themes/{ORIGINAL}.ini"] = SPHAIRA_ORIGINAL
    return files, single


def _preview(name):
    t = next(t for t in KOMPLETT + HEKATE if t.name == name)
    files, pictures = hekate_files(t, "1.8.0")
    out = Path("dist/themes") / name
    for path, data in files.items():
        (out / path).parent.mkdir(parents=True, exist_ok=True)
        (out / path).write_bytes(data)
    for key, image in pictures.items():
        image.save(out / f"{key}.png")
    return name


if __name__ == "__main__":
    if sys.argv[1:] == ["--vorrat"]:
        build_all()
        sys.exit()
    if sys.argv[1:2] == ["--app"]:
        target = Path(sys.argv[2])
        target.mkdir(parents=True, exist_ok=True)
        for path, data in app_files().items():
            (target / path).parent.mkdir(parents=True, exist_ok=True)
            (target / path).write_bytes(data)
        sys.exit()
    names = sys.argv[1:] or [t.name for t in KOMPLETT + HEKATE]
    with ProcessPoolExecutor() as workers:
        for name in workers.map(_preview, names):
            print(name)
