"""Sperrbildschirm, Unterseiten und Tastendruck im HOME-Menü, im Format der NXThemes-Anordnungen.

Geändert werden nur Farbe, Rundung, Sichtbarkeit und Lage vorhandener Elemente. Fehlt eines in einer
Firmware, lässt der Installer es aus.
"""
import base64
import json

# Farben aus der Palette der Konsole (dunkles Design). Elemente mit mehreren Zuständen nehmen nur diese Nummern an.
PALETTE = {"vela": 89, "pulsar": 92, "fjell": 17, "iris": 88, "mosaik": 90, "zwei": 92,
           "krokus": 90, "samt": 89, "flut": 17, "vinyl": 88, "mobile": 9}
ROUND = {"vela": 14, "pulsar": 3, "fjell": 26, "iris": 40, "mosaik": 0, "zwei": 20,
         "krokus": 22, "samt": 8, "flut": 30, "vinyl": 12, "mobile": 4}
BUTTONS = ("LR", "Ntf", "Shop", "Pvr", "Splay", "Ctrl", "Vgc", "Set", "Pow")
X, Y, FLIP_X, FLIP_Y, TURN, WIDE, HIGH, ALPHA = 0, 1, 3, 4, 5, 6, 7, 16


def color(value, alpha=255):
    r, g, b = value >> 16 & 255, value >> 8 & 255, value & 255
    return f"{alpha:02X}{b:02X}{g:02X}{r:02X}"


def usd(name, *values, kind=1):
    return {"PropName": name, "PropValues": [str(v) for v in values], "type": kind}


def tint(pane, value, alpha=255, radius=None, **more):
    """Feste Farbe statt der Palette von Nintendo."""
    tone = color(value, alpha)
    props = [usd("C_W", 0, 0, 0, 0), usd("C_B", 0, 0, 0, 0)]
    if radius is not None:
        props.append(usd("S_RoundRadius", radius, kind=2))
    return {"PaneName": pane, "ColorTL": tone, "ColorTR": tone, "ColorBL": tone, "ColorBR": tone, "UsdPatches": props, **more}


def states(pane, *numbers):
    return {"PaneName": pane, "UsdPatches": [usd("C_W", *numbers)]}


def hide(*panes):
    return [{"PaneName": pane, "Visible": False} for pane in panes]


def white(*names):
    return [{"MaterialName": name, "ForegroundColor": "00FFFFFF", "BackgroundColor": "FFFFFFFF"} for name in names]


def layer(name, patches, materials=(), groups=None):
    out = {"FileName": f"blyt/{name}.bflyt", "Patches": patches}
    if materials:
        out["Materials"] = white(*materials)
    if groups:
        out["AddGroups"] = [{"GroupName": group, "Panes": list(panes)} for group, panes in groups.items()]
    return out


# ---------------------------------------------------------------- Bewegungen

def track(target, *points, steps=False):
    """Stützstellen als (Bild, Wert). Dazwischen weich, mit steps springend."""
    keys = []
    for i, (frame, value) in enumerate(points):
        if steps:
            if i:
                keys.append((frame, points[i - 1][1], 0))
            keys.append((frame, value, 0))
            continue
        slope = 0
        if 0 < i < len(points) - 1:
            before = (value - points[i - 1][1]) / (frame - points[i - 1][0])
            after = (points[i + 1][1] - value) / (points[i + 1][0] - frame)
            if before * after > 0:
                slope = 2 * before * after / (before + after)
        keys.append((frame, value, slope))
    return {"Index": 0, "AnimationTarget": target, "DataType": 2, "FLEUUnknownInt": 0, "FLEUEntryName": "",
            "KeyFrames": [{"Frame": f, "Value": round(v, 5), "Blend": round(s, 7)} for f, v, s in keys]}


def motion(file, group, frames, panes, loop=False):
    entries = []
    for pane, tracks in panes.items():
        tags = []
        for kind, own in (("FLPA", [k for k in tracks if k["AnimationTarget"] < 10]),
                          ("FLVC", [k for k in tracks if k["AnimationTarget"] == ALPHA])):
            if own:
                tags.append({"Unknown": 0, "TagType": kind, "Entries": own})
        entries.append({"Name": pane, "Target": 0, "Tags": tags, "UnkwnownData": ""})
    # Ab Version 9 stehen im Kopf Anfang, Ende und Bindung in je zwei und vier Bytes, das erste davon ist ChildBinding.
    data = {"LittleEndian": True, "Version": 150994944,
            "pat1": {"AnimationOrder": 8, "Name": file.split("_")[-1], "ChildBinding": 0, "Groups": [group],
                     "Unk_StartOfFile": 0, "Unk_EndOfFile": 0, "Unk_EndOfHeader": base64.b64encode(bytes((0, frames & 255, frames >> 8, 0, 0, 0, 0))).decode()},
            "pai1": {"FrameSize": frames, "Flags": int(loop), "Textures": [], "Entries": entries}}
    return {"FileName": f"anim/{file}.bflan", "AnimJson": json.dumps(data, separators=(",", ":"))}


# Was beim Drücken eines runden Symbols passiert: das Symbol und die Fläche dahinter, je 28 Bilder.
PRESS = {
    # Das Symbol taucht kurz ein, ein Lichthof geht auf.
    "vela": ([track(WIDE, (0, 1), (5, .84), (14, 1.07), (24, 1)), track(HIGH, (0, 1), (5, .84), (14, 1.07), (24, 1))],
             [track(WIDE, (0, .7), (26, 2.1)), track(HIGH, (0, .7), (26, 2.1)), track(ALPHA, (0, 0), (4, 130), (26, 0))]),
    # Zwei Herzschläge.
    "pulsar": ([track(WIDE, (0, 1), (4, 1.16), (10, 1), (15, 1.09), (24, 1)), track(HIGH, (0, 1), (4, 1.16), (10, 1), (15, 1.09), (24, 1))],
               [track(WIDE, (0, 1), (10, 1.6), (11, 1), (26, 1.9)), track(HIGH, (0, 1), (10, 1.6), (11, 1), (26, 1.9)),
                track(ALPHA, (0, 130), (10, 0), (11, 110), (26, 0))]),
    # Das Symbol hüpft, darunter legt sich ein flacher Schein wie Nebel.
    "fjell": ([track(Y, (0, 0), (8, 13), (18, -2), (25, 0))],
              [track(WIDE, (0, .8), (26, 2.7)), track(HIGH, (0, .5), (26, .32)), track(ALPHA, (0, 0), (5, 120), (26, 0))]),
    # Die Blende schließt sich und öffnet sich wieder.
    "iris": ([track(WIDE, (0, 1), (8, .06), (18, 1.06), (25, 1))],
             [track(WIDE, (0, 1.9), (9, .5), (26, 1.7)), track(HIGH, (0, 1.9), (9, .5), (26, 1.7)), track(ALPHA, (0, 0), (9, 150), (26, 0))]),
    # Fliese in festen Schritten.
    "mosaik": ([track(WIDE, (0, .8), (6, 1.14), (13, 1), steps=True), track(HIGH, (0, .8), (6, 1.14), (13, 1), steps=True)],
               [track(WIDE, (0, 1.1), (7, 1.35), (14, 1.6), steps=True), track(HIGH, (0, 1.1), (7, 1.35), (14, 1.6), steps=True),
                track(ALPHA, (0, 140), (7, 90), (14, 45), (21, 0), steps=True)]),
    # Schließt sich wie eine Knospe und blüht wieder auf.
    "krokus": ([track(WIDE, (0, 1), (7, .72), (18, 1.08), (26, 1)), track(HIGH, (0, 1), (7, .9), (18, 1.08), (26, 1)),
                track(TURN, (0, 0), (7, -14), (18, 5), (26, 0))],
               [track(WIDE, (0, .6), (26, 1.9)), track(HIGH, (0, .6), (26, 1.9)), track(ALPHA, (0, 0), (6, 130), (26, 0))]),
    # Schwingt aus wie schwerer Stoff.
    "samt": ([track(TURN, (0, 0), (6, 9), (14, -6), (21, 3), (27, 0))],
             [track(WIDE, (0, .3), (26, 2.2)), track(HIGH, (0, 1.3), (26, 1.3)), track(ALPHA, (0, 0), (5, 120), (26, 0))]),
    # Taucht unter und kommt wieder hoch, oben läuft ein Ring auseinander.
    "flut": ([track(Y, (0, 0), (7, -11), (17, 5), (26, 0))],
             [track(WIDE, (0, .6), (26, 2.6)), track(HIGH, (0, .3), (26, .9)), track(ALPHA, (0, 0), (6, 130), (26, 0))]),
    # Kurz an der Platte gezogen.
    "vinyl": ([track(TURN, (0, 0), (6, 26), (16, -10), (26, 0)), track(WIDE, (0, 1), (6, .92), (26, 1)), track(HIGH, (0, 1), (6, .92), (26, 1))],
              [track(WIDE, (0, 1), (26, 1.7)), track(HIGH, (0, 1), (26, 1.7)), track(ALPHA, (0, 140), (26, 0))]),
    # Dreht sich einmal am Faden.
    "mobile": ([track(WIDE, (0, 1), (6, .1), (13, 1), (19, .55), (26, 1))],
               [track(WIDE, (0, 1.6), (7, .15), (14, 1.6), (26, 1.9)), track(HIGH, (0, 1.5), (26, 1.7)), track(ALPHA, (0, 0), (5, 120), (26, 0))]),
}

# Kurz nach unten gedrückt und zurückgefedert, ohne Schein in Farbe.
PRESS["zwei"] = ([track(WIDE, (0, 1), (6, .88), (15, 1.05), (24, 1)), track(HIGH, (0, 1), (6, .88), (15, 1.05), (24, 1))],
                 [track(WIDE, (0, 1), (24, 1.35)), track(HIGH, (0, 1), (24, 1.35)), track(ALPHA, (0, 90), (24, 0))])

# Statt des kreisenden Ladezeichens, eine Runde dauert so viele Bilder.
WAIT = {
    "vela": (80, [track(WIDE, (0, .8), (40, 1.05), (80, .8)), track(HIGH, (0, .8), (40, 1.05), (80, .8)), track(ALPHA, (0, 80), (40, 255), (80, 80))]),
    "pulsar": (60, [track(HIGH, (0, 1), (8, .45), (16, 1), (24, .7), (32, 1), (60, 1)), track(ALPHA, (0, 255), (60, 255))]),
    "fjell": (90, [track(Y, (0, -5), (45, 5), (90, -5)), track(ALPHA, (0, 140), (45, 255), (90, 140))]),
    "iris": (70, [track(WIDE, (0, 1), (35, .08), (70, 1)), track(HIGH, (0, 1), (35, 1), (70, 1))]),
    "mosaik": (48, [track(WIDE, (0, 1), (12, .75), (24, .5), (36, .75), (48, 1), steps=True),
                    track(HIGH, (0, 1), (12, .75), (24, .5), (36, .75), (48, 1), steps=True)]),
    "krokus": (80, [track(WIDE, (0, .55), (40, 1), (80, .55)), track(HIGH, (0, .8), (40, 1), (80, .8)), track(ALPHA, (0, 140), (40, 255), (80, 140))]),
    "samt": (90, [track(WIDE, (0, .6), (45, 1.15), (90, .6)), track(ALPHA, (0, 150), (45, 255), (90, 150))]),
    "flut": (90, [track(Y, (0, -7), (45, 7), (90, -7)), track(HIGH, (0, .8), (45, 1), (90, .8)), track(ALPHA, (0, 160), (45, 255), (90, 160))]),
    "vinyl": (66, [track(WIDE, (0, .86), (33, 1), (66, .86)), track(HIGH, (0, .86), (33, 1), (66, .86)), track(ALPHA, (0, 120), (33, 255), (66, 120))]),
    "mobile": (100, [track(WIDE, (0, 1), (25, .08), (50, 1), (75, .08), (100, 1)), track(HIGH, (0, 1), (100, 1))]),
}


WAIT["zwei"] = (60, [track(WIDE, (0, .7), (30, 1), (60, .7)), track(HIGH, (0, .7), (30, 1), (60, .7)), track(ALPHA, (0, 110), (30, 255), (60, 110))])


def waiting(t):
    """Das Ladezeichen gibt es in zwei Größen, es liegt in fast jedem Bereich."""
    frames, tracks = WAIT[t.name]
    names = ("Waiticon", "WaiticonS")
    return ([layer(name, [tint("P_Wait", t.accent)], ["P_Wait"], {"Vela_Wait": ["P_Wait"]}) for name in names],
            [motion(f"{name}_Wait", "Vela_Wait", frames, {"P_Wait": tracks}, loop=True) for name in names])


def cursor(t, size=5, radius=None):
    radius = ROUND[t.name] if radius is None else radius
    # Gleiche Farbe an beiden Enden des Verlaufs: Der Rahmen steht still, statt zu kreisen.
    materials = [{"MaterialName": name, "ForegroundColor": color(t.accent, 0), "BackgroundColor": color(t.accent)} for name in ("P_Main", "P_Grow")]
    more = [usd("S_RoundRadius", radius, kind=2), usd("S_BorderSize", size, kind=2)]
    panes = [{"PaneName": name, "UsdPatches": [usd("C_W", 0, 0, 0, 0), usd("C_B", 0, 0, 0, 0), *more]} for name in ("P_Main", "P_Grow")]
    return {"FileName": "blyt/Cursor3.bflyt", "Patches": panes, "Materials": materials}


# „Alle Software“: Rundung der Fläche und die vier Kacheln darauf als (x, y, Breite, Höhe, Drehung, Farbe).
LAUNCHER = {
    # Vier Sterne eines Sternbilds.
    "vela": (100, ((-31, -16, 20, 20, 45, "accent"), (-4, 20, 32, 32, 45, "text"), (22, -10, 24, 24, 45, "accent"), (40, 30, 14, 14, 45, "accent"))),
    # Ausschlag eines Signals.
    "pulsar": (28, ((-33, 0, 11, 26, 0, "accent"), (-11, 0, 11, 72, 0, "text"), (11, 0, 11, 46, 0, "accent"), (33, 0, 11, 18, 0, "accent"))),
    # Höhenlinien bis zum Gipfel.
    "fjell": (52, ((0, -30, 88, 9, 0, "accent"), (0, -10, 64, 9, 0, "accent"), (0, 10, 40, 9, 0, "accent"), (0, 30, 16, 9, 0, "text"))),
    # Vier Lamellen um eine Öffnung.
    "iris": (100, ((-13, 25, 46, 15, 0, "accent"), (25, 13, 15, 46, 0, "accent"), (13, -25, 46, 15, 0, "accent"), (-25, -13, 15, 46, 0, "accent"))),
    # Vier Blätter einer Blüte.
    "krokus": (100, tuple((x, y, 36, 22, turn, tone) for x, y, turn, tone in (
        (-17, 17, -45, "accent"), (17, 17, 45, "accent"), (-17, -17, 45, "accent"), (17, -17, -45, "text")))),
    # Falten, unten der Saum.
    "samt": (10, ((-27, 7, 18, 58, 0, "line"), (0, 7, 18, 58, 0, "line"), (27, 7, 18, 58, 0, "line"), (0, -30, 72, 8, 0, "accent"))),
    # Vier Schichten Wasser.
    "flut": (100, ((-6, 27, 44, 10, 0, "text"), (6, 9, 66, 10, 0, "accent"), (-6, -9, 66, 10, 0, "accent"), (6, -27, 44, 10, 0, "accent"))),
    # Platte, Etikett und Loch.
    "vinyl": (100, ((0, 0, 82, 82, 0, "bg"), (0, 0, 60, 60, 0, "panel"), (0, 0, 34, 34, 0, "accent"), (0, 0, 8, 8, 0, "bg"))),
    # Stab mit drei Scheiben.
    "mobile": (6, ((0, 26, 70, 5, 0, "text"), (-28, -4, 28, 28, 0, "accent"), (4, -18, 22, 22, 0, "text"), (30, 0, 18, 18, 0, "accent"))),
    # Vier Fliesen ohne Fuge.
    # Vier runde Kacheln auf einer Scheibe.
    "zwei": (100, tuple((x, y, 30, 30, 0, "text") for x, y in ((-18, 18), (18, 18), (-18, -18), (18, -18)))),
    "mosaik": (0, ((-20, 20, 40, 40, 0, "accent"), (20, 20, 40, 40, 0, "line"), (-20, -20, 40, 40, 0, "text"), (20, -20, 40, 40, 0, "accent"))),
}


def launcher(t, item):
    """Knopf „Alle Software“ neben den Spielen."""
    radius, tiles = LAUNCHER[t.name]
    soft = {"vela": 100, "pulsar": 6, "fjell": 5, "iris": 3, "mosaik": 0, "zwei": 9,
            "krokus": 100, "samt": 4, "flut": 100, "vinyl": 100, "mobile": 100}[t.name]
    patches = [tint("P_PictBase", t.button, 0xC0, radius)]
    for i, (x, y, wide, high, turn, tone) in enumerate(tiles):
        patches.append(tint(f"P_Pict_{i:02}", getattr(t, tone), 0xC0, soft, Position={"X": x, "Y": y, "Z": 0},
                            Size={"X": wide, "Y": high}, Rotation={"X": 0, "Y": 0, "Z": turn}))
    # Auswahlrahmen und Druck folgen der Form.
    patches += [{"PaneName": name, "UsdPatches": [usd("S_RoundRadius", value, kind=2)]}
                for name, value in (("P_BtnDecideKey", radius), ("P_BtnTouch", radius), ("P_Effect", radius), ("N_BtnFocusKey", radius and radius + 5))]
    item["Patches"] = patches
    item["Materials"] = white("P_PictBase", *(f"P_Pict_{i:02}" for i in range(4)))
    item["AddGroups"].append({"GroupName": "Vela_Press", "Panes": ["N_DecideTouch"]})


COVER = {"zwei": 28}  # Rundung der Spiele, sonst 44


def home(t, layout):
    """Ergänzt die Anordnung des HOME-Menüs um Rahmenfarbe und Tastendruck."""
    files = {item["FileName"]: item for item in layout["Files"]}
    radius = 100 if ROUND[t.name] else 0
    for pane in files["blyt/RdtBtnIconGame.bflyt"]["Patches"] if t.name in COVER else ():
        for prop in pane.get("UsdPatches") or ():
            if prop["PropName"] == "S_RoundRadius":
                prop["PropValues"] = [str(COVER[t.name])]
    for name in BUTTONS:
        item = files[f"blyt/RdtBtn{name}.bflyt"]
        item["Patches"] = [p for p in item["Patches"] if p["PaneName"] != "P_Effect"] + [tint("P_Effect", t.accent, radius=radius)]
        item["Materials"] = [m for m in item.get("Materials") or [] if m["MaterialName"] != "P_Effect"] + white("P_Effect")
        icon, glow = PRESS[t.name]
        moves = {"N_DecideTouch": icon, "P_Effect": glow}
        if name == "Set":
            # Das Zahnrad dreht sich sonst.
            moves["N_PictRotate"] = [track(TURN, (0, 0), (28, 0))]
        item["AddGroups"].append({"GroupName": "Vela_Press", "Panes": list(moves)})
        # Taste und Berührung haben eigene Dateien. Fehlt eine in der Firmware, lässt der Installer sie aus.
        for event in ("Effect", "DecideKey", "DecideTouch"):
            layout["Anims"].append(motion(f"RdtBtn{name}_{event}", "Vela_Press", 28, moves))
    launcher(t, files["blyt/RdtBtnFullLauncher.bflyt"])
    layout["Anims"] += [motion(f"RdtBtnFullLauncher_{event}", "Vela_Press", 28, {"N_DecideTouch": PRESS[t.name][0]})
                        for event in ("DecideKey", "DecideTouch")]
    layout["Files"][layout["Files"].index(files["blyt/Cursor3.bflyt"])] = cursor(t, 6, COVER.get(t.name, 44) + 4)
    more, anims = waiting(t)
    layout["Files"] += more
    layout["Anims"] += anims


# Ohne Konto bei Nintendo sinnlos: Online, Neuigkeiten, eShop, GameChat und virtuelle Softwarekarten.
ONLINE = ("L_BtnLR", "L_BtnNoti", "L_BtnShop", "L_BtnSplay", "L_BtnVgc")
KEPT = ("L_BtnPvr", "L_BtnCtrl", "L_BtnSet", "L_BtnPow")


def slim(layout):
    """Nimmt die Knöpfe aus ONLINE aus dem Bild und rückt die übrigen in die Mitte."""
    files = {item["FileName"]: item for item in layout["Files"]}
    base = files["blyt/RdtBase.bflyt"]
    base["Patches"] = [p for p in base["Patches"] if p["PaneName"] not in ONLINE + KEPT]
    # Manche dieser Knöpfe blendet das Menü selbst wieder ein, deshalb liegen sie zusätzlich weit außerhalb.
    base["Patches"] += [{"PaneName": name, "Visible": False, "Position": {"X": -20000, "Y": 0, "Z": 0}} for name in ONLINE]
    base["Patches"] += [{"PaneName": name, "Position": {"X": 84 * i - 126, "Y": 0, "Z": 0}} for i, name in enumerate(KEPT)]
    for pane in files["blyt/RdtBtnChildLock.bflyt"]["Patches"]:
        if pane["PaneName"] == "P_BaseOn":
            pane["Size"] = {"X": 356, "Y": 92}


def dialog(t):
    """Fenster mit Rückfrage wie „Software beenden?“ und Listen, die von unten kommen."""
    round_ = min(ROUND[t.name], 28)
    flat = usd("S_BorderSize", 0, kind=2)
    window, button = tint("P_Base", t.panel, 255, round_), tint("P_BtnBase", t.button, 255, round_)
    window["UsdPatches"].append(flat)
    button["UsdPatches"].append(flat)
    press = [tint(name, t.accent, 90, round_) for name in ("P_BtnDecideKey", "P_BtnTouch")]

    def dim(file, pane, *more, names=()):
        """Abdunkeln in der Farbe des Themes. Wie stark, steht hier im Material."""
        item = layer(file, [tint(pane, 0xFFFFFF), *more], names)
        item.setdefault("Materials", []).append({"MaterialName": pane, "ForegroundColor": color(t.bg, 0), "BackgroundColor": color(t.bg, 190)})
        return item

    return [
        layer("DBaseNml", [window], ["P_Base"]),
        dim("DBtmBaseNml", "P_DummyBgMask", tint("P_Base", t.panel), names=["P_Base"]),
        dim("BgMask", "P_Mask"),
        layer("BtnDialogNml", [button, *press, {"PaneName": "P_BtnFocusKeyInv", "UsdPatches": [usd("S_RoundRadius", round_, kind=2)]}], ["P_BtnBase"]),
        layer("LinePlateDlg", hide("L_Line")),
        layer("IconGame", [{"PaneName": "P_Icon", "UsdPatches": [usd("S_RoundRadius", min(round_, 20), kind=2)]}]),
    ]


def common(t, layout):
    layout["Files"] += [cursor(t), *dialog(t), layer("BtnLineNml", hide("P_BtnBase"))]
    more, anims = waiting(t)
    layout["Files"] += more
    layout["Anims"] = layout.get("Anims", []) + anims


# ---------------------------------------------------------------- Seiten

def lock(t):
    """Ohne Neuigkeiten links und ohne Kreis: Bild, Uhrzeit, Weiter."""
    full = {"Size": {"X": 1280, "Y": 720}}
    return [
        layer("EntMain", [
            *hide("P_BgL", "N_CntL", "N_News", "L_BtnNtf"),
            {"PaneName": "P_BgR", **full}, {"PaneName": "P_LocBgRMask", **full}, {"PaneName": "P_LockBgR", **full},
            # Was rechts stand, kommt in die Mitte.
            *({"PaneName": name, "Position": {"X": -180}} for name in ("N_CntRMain", "L_BtnSystemAppletLock", "L_BtnResume")),
        ]),
        layer("EntBtnLockIndicator", [tint("P_Btn", t.accent, radius=200 if ROUND[t.name] else 0)], ["P_Btn"]),
        layer("EntBtnCenter", [tint("P_BtnTouch", t.accent, 110, 28 if ROUND[t.name] else 0)]),
    ]


def shared(t):
    """Teile, die jede Unterseite mitbringt."""
    mark, round_ = PALETTE[t.name], ROUND[t.name]
    small = min(round_, 12)
    return [
        layer("LineHeader_Root", [tint("P_Line", t.accent)], ["P_Line"]),
        layer("Line_Root", [tint("P_Line", t.line, 150)], ["P_Line"]),
        layer("LineVertical", [tint("P_Line", t.line, 150)], ["P_Line"]),
        layer("DBtmHeaderNml", [tint("P_Line", t.accent)], ["P_Line"]),
        layer("BgNav_Root", [tint("P_NavBg", t.panel, 150)], ["P_NavBg"]),
        layer("BtnNav_Root", [tint("P_Active", t.accent), states("T_00", 9, mark, 4, 0), states("T_Sub", 9, mark, 4, 0)], ["P_Active"]),
        layer("TextH2", [tint("P_Mark", t.accent)], ["P_Mark"]),
        layer("ScrollIndicatorS", [tint("P_Indicator", t.accent, 200, small)], ["P_Indicator"]),
        layer("BtnIslandNml", [tint("P_BtnBase", t.button, 230, round_)], ["P_BtnBase"]),
        layer("BtnOpt_Root", [tint("P_CheckBaseOn", t.accent), tint("P_Check", t.on_accent)], ["P_CheckBaseOn", "P_Check"]),
    ]


def controller(t):
    """Eigenes Programm mit eigenen Dateien. BgNml ist die Vorlage für jeden Hintergrund darin, siehe Seiten.cpp."""
    return shared(t) + [layer("BgNml", [tint("P_Bg_00", t.bg)])]


def users(t):
    """„Wer verwendet diese Software?“: frei stehende Karten ohne Balken dahinter."""
    round_ = min(ROUND[t.name], 26)
    return [
        *(item for item in shared(t) if "Line" not in item["FileName"]),
        layer("PslSelectSinglePlayer", [*hide("P_Bg"), {"PaneName": "N_Cnt", "Position": {"X": 0, "Y": 0, "Z": 0}}]),
        layer("PslBtnCardPlayer", [
            tint("P_BgName", t.panel, 235),
            {"PaneName": "P_BtnCardBase", "UsdPatches": [usd("S_RoundRadius", min(round_, 8), kind=2)]},
            tint("P_BtnDecideKey", t.accent, 90), tint("P_BtnTouch", t.accent, 90)], ["P_BgName"]),
        layer("PslBtnParts", [tint("P_BtnBase", t.button, 235, round_), tint("P_Icon", t.accent)], ["P_BtnBase", "P_Icon"]),
        layer("Line_Root", hide("N_Root", "P_Line")),
        layer("LineHeader_Root", hide("N_Line", "P_Line")),
        layer("DBtmHeaderNml", hide("P_Line")),
        layer("TextH1", hide("L_Line")),
        layer("PslTextH1Edit", hide("L_Line")),
    ]


def settings(t):
    return shared(t) + [
        layer("SetSlider", [tint("P_Meter", t.accent)], ["P_Meter"]),
        layer("SetBtnListBluetooth", [tint("P_CheckBaseOn", t.accent), tint("P_Check", t.on_accent)], ["P_CheckBaseOn", "P_Check"]),
        layer("SetBtnListCheckTheme_", [tint("P_CheckBaseOn", t.accent), tint("P_Check", t.on_accent)], ["P_CheckBaseOn", "P_Check"]),
        layer("BtnCenterCheck", [tint("P_Check", t.accent)], ["P_Check"]),
        layer("SetBtnCardPlayer", [tint("P_BgName", t.panel, 235)], ["P_BgName"]),
        layer("SetBtnCardPlayerOrder", [tint("P_BgName", t.panel, 235)], ["P_BgName"]),
    ]


def profile(t):
    round_ = max(ROUND[t.name], 0)
    panes = ("P_Image", "P_BtnDecideKey", "P_BtnTouch", "N_BtnFocusKey", "P_BtnShdw", "P_InnerCursor")
    return shared(t) + [
        layer("MypBtnUserIcon", [{"PaneName": name, "UsdPatches": [usd("S_RoundRadius", round_, kind=2)]} for name in panes]),
        layer("MypBtnEditName", [tint("P_IcoPencil", t.accent)], ["P_IcoPencil"]),
    ]


def software(t):
    round_ = min(ROUND[t.name], 26)
    same = [{"PaneName": name, "UsdPatches": [usd("S_RoundRadius", round_, kind=2)]}
            for name in ("P_IconGame", "P_BtnBase", "P_BtnDecideKey", "P_BtnTouch", "P_InnerCursor")]
    return shared(t) + [
        layer("FlcBtnIconGame", same),
        layer("FlcBtnGrp", [tint("P_BtnCardBase", t.panel, 235)], ["P_BtnCardBase"]),
        layer("BtnExpand", [{"PaneName": name, "UsdPatches": [usd("S_RoundRadius", 25 if round_ else 0, kind=2)]}
                            for name in ("P_BtnBase", "P_BtnDecideKey", "P_TouchEff")]),
    ]


PAGES = {"lock": lock, "psl": users, "set": settings, "user": profile, "apps": software, "news": shared, "controller": controller}


def page(t, part, firmware):
    files = {}
    for item in [cursor(t), *dialog(t), *PAGES[part](t)]:
        files[item["FileName"]] = item
    more, anims = waiting(t)
    return json.dumps({"PatchName": f"Vela {t.title}", "AuthorName": "Labtoso", "TargetFirmware": firmware,
                       "Files": [*files.values(), *more], "Anims": anims}, separators=(",", ":"))
