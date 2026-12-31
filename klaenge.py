"""Baut die Soundpacks: vier für Ultrahand und je eines für das HOME-Menü der Komplett-Themes.

Grundlage sind die Aufnahmen in aufnahmen/, Herkunft und Lizenzen stehen in docs/SOUNDS.md. Hier werden sie
nur gestimmt, abgedämpft und zusammengesetzt. "python klaenge.py" legt die Packs nach dist/klaenge/.
"""
import io
import wave
import zipfile
from functools import cache
from pathlib import Path

import numpy as np

RATE = 48000
ZIP_TIME = (2020, 1, 1, 0, 0, 0)
RECORDINGS = Path(__file__).resolve().parent / "aufnahmen"
# Dateinamen, die Ultrahand erwartet, mit der Ziellautstärke in dB. tick und hold kommen am häufigsten
# und sind deshalb leiser als der Rest.
LOUDNESS = {"tick": -17, "hold": -22, "enter": -14, "exit": -15.5, "wall": -19, "on": -14, "off": -16,
            "settings": -15, "main_settings": -15, "move": -14, "notification": -15}
# Dasselbe für das HOME-Menü: bewegen, Seite wechseln, wählen, zurück, Ende der Liste, Spiel starten,
# HOME-Taste und Rückkehr ins HOME-Menü, Fenster öffnen, berühren, Taste, entsperren.
HOME_LOUDNESS = {"fokus": -18, "seite": -18, "wahl": -15, "zurueck": -17, "rand": -18, "start": -15, "heim": -16,
                 "auf": -16, "tippen": -20, "taste": -16, "entsperrt": -14,
                 # Symbole unten: erst der Wechsel auf ein Symbol, dann das Öffnen
                 "symbol": -18, "neuigkeiten_kurz": -19, "album_kurz": -19, "shop_kurz": -19,
                 "neuigkeiten": -15, "shop": -15, "album": -15, "controller": -15, "einstellungen": -15, "standby": -16,
                 "online": -16, "karten": -15, "teilen": -16, "software": -16, "profil": -16}
# Gemessene Tonhöhe der Aufnahmen in Hertz. note() nimmt die nächstgelegene und stimmt sie um.
PITCH = {
    "marimba": {"F3": 349, "C4": 524, "G4": 783, "B4": 988, "C6": 2094},
    "vibraphon": {"G3": 392, "D4": 588, "A4": 880, "C5": 1046, "E5": 1318},
    "kalimba": {"G3": 396, "D4": 586, "F4": 718, "Cs5": 1145, "Fs5": 1460, "Gs5": 1668},
    "harfe": {"D3": 294, "C4": 523, "E4": 657, "C5": 1046, "E5": 1317, "Fs5": 1480, "Gs5": 1660},
    "epiano": {"E4": 330, "C5": 523, "Gs5": 830, "E6": 1318},
    "balafon": {"C4": 520, "F4": 700, "C5": 1046, "F5": 1385},
}
SCALE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def samples(ms):
    return int(round(RATE * ms / 1000))


@cache
def recording(name):
    with wave.open(str(RECORDINGS / f"{name}.wav")) as file:
        return np.frombuffer(file.readframes(file.getnframes()), "<i2") / 32768


def tune(y, ratio):
    """Schneller oder langsamer abspielen, wie bei einem Tonband."""
    if abs(ratio - 1) < 1e-4:
        return y
    padded = np.concatenate([y, np.zeros(len(y) // 4 + 64)])
    size = int(round(len(padded) / ratio))
    spectrum = np.fft.rfft(padded)
    bins = size // 2 + 1
    fitted = np.zeros(bins, complex)
    fitted[:min(bins, len(spectrum))] = spectrum[:bins]
    return np.fft.irfft(fitted, size)[:int(len(y) / ratio)] * size / len(padded)


def damp(y, ms):
    """Den Klang nach "ms" Millisekunden verstummen lassen, wie mit der Hand abgedämpft."""
    y = y[:samples(ms)].copy()
    hold = len(y) // 4
    y[hold:] *= (0.5 + 0.5 * np.cos(np.linspace(0, np.pi, len(y) - hold))) ** 1.5
    return y


def hit(name, ms, at=0, gain=1.0, ratio=1.0):
    """Eine Aufnahme: Name, Länge, Einsatz in Millisekunden, Stärke, Geschwindigkeit."""
    return at, gain * damp(tune(recording(name), ratio), ms)


def note(instrument, tone, ms, at=0, gain=1.0):
    """Ein Ton wie "G5" auf einem Instrument (A4 = 440 Hz)."""
    hz = 440 * 2 ** ((SCALE[tone[0]] - 9 + 12 * (int(tone[-1]) - 4)) / 12)
    nearest = min(PITCH[instrument], key=lambda key: abs(np.log(PITCH[instrument][key] / hz)))
    return hit(f"{instrument}_{nearest}", ms, at, gain, hz / PITCH[instrument][nearest])


def play(*hits):
    out = np.zeros(max(samples(at) + len(y) for at, y in hits))
    for at, y in hits:
        out[samples(at):samples(at) + len(y)] += y
    return out


PACKS = {
    # Marimba, mit weichen Schlägeln gespielt und schnell abgedämpft
    "Klassik": {
        "tick": [note("marimba", "G5", 60)],
        "hold": [note("marimba", "G5", 35)],
        "enter": [note("marimba", "C5", 90), note("marimba", "G5", 150, 55)],
        "exit": [note("marimba", "G5", 80), note("marimba", "C5", 140, 55)],
        "on": [note("marimba", "G5", 80), note("marimba", "C6", 150, 60)],
        "off": [note("marimba", "C6", 70), note("marimba", "G5", 130, 60)],
        "wall": [note("marimba", "F4", 80)],
        "move": [note("marimba", "D5", 80), note("marimba", "E5", 120, 50)],
        "settings": [note("marimba", "C5", 80), note("marimba", "E5", 80, 50), note("marimba", "G5", 170, 100)],
        "main_settings": [note("marimba", "G4", 90), note("marimba", "C5", 90, 55), note("marimba", "G5", 200, 110)],
        "notification": [note("marimba", "G5", 110), note("marimba", "C6", 110, 90), note("marimba", "E6", 260, 180)],
    },
    # Mechanische Tastatur, einzelne Anschläge
    "Taster": {
        "tick": [hit("taste", 50)],
        "hold": [hit("taste", 28)],
        "enter": [hit("taste_enter", 66)],
        "exit": [hit("taste_zurueck", 66)],
        "on": [hit("taste", 50), hit("taste_enter", 66, 70)],
        "off": [hit("taste_enter", 50), hit("taste_los", 49, 65)],
        "wall": [hit("taste_dumpf", 60)],
        "move": [hit("taste", 50), hit("taste_zurueck", 66, 60)],
        "settings": [hit("leertaste", 63)],
        "main_settings": [hit("leertaste", 63), hit("leertaste_los", 60, 85, 0.5)],
        "notification": [hit("taste", 60), hit("taste", 60, 90), hit("leertaste", 63, 180)],
    },
    "Tropfen": {
        "tick": [hit("tropfen_1", 45)],
        "hold": [hit("tropfen_1", 25)],
        "enter": [hit("tropfen_3", 90)],
        "exit": [hit("tropfen_4", 100, ratio=0.85)],
        "on": [hit("tropfen_3", 60), hit("tropfen_1", 90, 65)],
        "off": [hit("tropfen_1", 50), hit("tropfen_4", 100, 60)],
        "wall": [hit("bong", 80)],
        "move": [hit("tropfen_2", 90, ratio=1.15)],
        "settings": [hit("tropfen_4", 60), hit("tropfen_3", 60, 55), hit("tropfen_1", 100, 110)],
        "main_settings": [hit("bong", 90), hit("tropfen_3", 110, 70)],
        "notification": [hit("tropfen_3", 80), hit("tropfen_1", 80, 95), hit("tropfen_1", 130, 190, ratio=1.26)],
    },
    # Kalimba aus Tansania
    "Kalimba": {
        "tick": [note("kalimba", "D5", 60)],
        "hold": [note("kalimba", "D5", 32)],
        "enter": [note("kalimba", "D5", 100), note("kalimba", "A5", 200, 60)],
        "exit": [note("kalimba", "A5", 90), note("kalimba", "D5", 180, 60)],
        "on": [note("kalimba", "A5", 90), note("kalimba", "D6", 200, 65)],
        "off": [note("kalimba", "D6", 80), note("kalimba", "A5", 160, 65)],
        "wall": [note("kalimba", "G4", 90)],
        "move": [note("kalimba", "G5", 80), note("kalimba", "A5", 140, 55)],
        "settings": [note("kalimba", "D5", 90), note("kalimba", "G5", 90, 55), note("kalimba", "A5", 220, 110)],
        "main_settings": [note("kalimba", "G4", 120), note("kalimba", "D5", 120, 60), note("kalimba", "A5", 260, 120)],
        "notification": [note("kalimba", "A5", 130), note("kalimba", "D6", 130, 100), note("kalimba", "G6", 320, 200)],
    },
}


def shift(ratio, *hits):
    """Alles zusammen höher oder tiefer, die Abstände rücken mit."""
    return [(at / ratio, tune(y, ratio)) for at, y in hits]


def symbols(ratio, focus):
    """Symbole unten: die kurzen Töne von Ultrahand, je Theme anders gestimmt. Der Wechsel auf ein
    Symbol klingt wie der Wechsel zwischen den Spielen, nur etwas höher. Zurück liegt eine Quinte tiefer."""
    def tone(name, ms=180, at=0, gain=1.0, pitch=1.0):
        return hit(f"standard_{name}", ms, at, gain, pitch)
    sounds = {
        "neuigkeiten": [tone("notification")],
        "shop": [tone("on"), tone("enter", at=38, pitch=1.12)],
        "album": [tone("on"), tone("off", at=45)],
        "controller": [tone("tick"), tone("move", at=16)],
        "einstellungen": [tone("settings")],
        "standby": [tone("exit", pitch=0.67)],
        "online": [tone("enter")],
        "karten": [tone("tick"), tone("tick", at=40, pitch=0.8), tone("off", at=70)],
        "teilen": [tone("tick"), tone("enter", at=50, pitch=0.84)],
        "software": [tone("main_settings")],
        "profil": [tone("move", pitch=1.26)],
    }
    return {name: shift(ratio, *hits) for name, hits in sounds.items()} | {
        "symbol": shift(1.122, *focus), "neuigkeiten_kurz": shift(1.26, *focus),
        "zurueck": shift(2 / 3, *focus), "album_kurz": shift(1.335, *focus), "shop_kurz": shift(1.498, *focus)}


# HOME und Spielstart sind je ein einziger Anschlag. Zwei Töne nacheinander klappern dort nach.
THEMES = {
    # Vibraphon
    "vela": {
        **symbols(1.0, [note("vibraphon", "C6", 60)]),
        "heim": [note("vibraphon", "C5", 130), note("vibraphon", "G5", 90, 0, 0.35)],
        "start": [note("vibraphon", "G5", 200), note("vibraphon", "C6", 170, 0, 0.7), note("vibraphon", "C5", 150, 0, 0.5)],
        "fokus": [note("vibraphon", "C6", 60)],
        "seite": [note("vibraphon", "G5", 60), note("vibraphon", "C6", 80, 45)],
        "wahl": [note("vibraphon", "G5", 120), note("vibraphon", "D6", 300, 60)],
        "rand": [note("vibraphon", "G4", 90)],
        "auf": [note("vibraphon", "D5", 200), note("vibraphon", "A5", 320, 70)],
        "tippen": [note("vibraphon", "G5", 45)],
        "taste": [note("vibraphon", "A5", 130)],
        "entsperrt": [note("vibraphon", "A5", 200), note("vibraphon", "D6", 200, 90), note("vibraphon", "E6", 500, 180)],
    },
    # Elektrisches Klavier mit einem trockenen Klick davor
    "pulsar": {
        **symbols(1.12, [hit("klick_3", 18)]),
        "heim": [hit("klick_3", 18, 0, 0.5), note("epiano", "E4", 130), note("epiano", "B4", 90, 0, 0.35)],
        "start": [hit("klick_3", 18, 0, 0.6), note("epiano", "B4", 200), note("epiano", "E5", 170, 0, 0.7)],
        "fokus": [hit("klick_3", 18)],
        "seite": [hit("klick_3", 18), hit("klick_2", 11, 50)],
        "wahl": [hit("klick_3", 18, 0, 0.6), note("epiano", "E5", 90), note("epiano", "B5", 220, 60)],
        "rand": [note("epiano", "E4", 80)],
        "auf": [note("epiano", "G5", 90), note("epiano", "A5", 240, 70)],
        "tippen": [hit("klick_2", 11)],
        "taste": [hit("schalter", 45)],
        "entsperrt": [note("epiano", "E5", 90), note("epiano", "B5", 90, 80), note("epiano", "E6", 420, 160)],
    },
    # Holz und Kalimba
    "fjell": {
        **symbols(0.75, [hit("holzblock_leise", 45)]),
        "heim": [hit("holzblock_leise", 40, 0, 0.5), note("kalimba", "G4", 140)],
        "start": [hit("holzblock_leise", 40, 0, 0.5), note("kalimba", "D5", 200), note("kalimba", "G5", 170, 0, 0.7)],
        "fokus": [hit("holzblock_leise", 45)],
        "seite": [hit("holzblock_leise", 45), hit("holzblock", 60, 60, 0.8)],
        "wahl": [hit("holzblock_leise", 40, 0, 0.4), note("kalimba", "G5", 320, 12)],
        "rand": [hit("schlitztrommel_tief", 110)],
        "auf": [note("kalimba", "D5", 180), note("kalimba", "G5", 260, 75)],
        "tippen": [hit("holzblock_leise", 28)],
        "taste": [hit("klangholz", 60)],
        "entsperrt": [note("kalimba", "D5", 160), note("kalimba", "G5", 160, 90), note("kalimba", "B5", 500, 180)],
    },
    # Harfe
    "iris": {
        **symbols(1.26, [note("harfe", "E6", 65)]),
        "heim": [note("harfe", "E5", 140), note("harfe", "B5", 90, 0, 0.35)],
        "start": [note("harfe", "B5", 200), note("harfe", "E6", 170, 0, 0.7), note("harfe", "E5", 150, 0, 0.5)],
        "fokus": [note("harfe", "E6", 65)],
        "seite": [note("harfe", "B5", 60), note("harfe", "E6", 80, 40)],
        "wahl": [note("harfe", "E5", 150), note("harfe", "B5", 350, 55)],
        "rand": [note("harfe", "D4", 90)],
        "auf": [note("harfe", "A5", 160, 0), note("harfe", "D6", 160, 40), note("harfe", "E6", 300, 80)],
        "tippen": [note("harfe", "E6", 35)],
        "taste": [note("harfe", "D6", 100)],
        "entsperrt": [note("harfe", "D5", 300), note("harfe", "A5", 300, 60), note("harfe", "D6", 300, 120),
                      note("harfe", "A6", 500, 180)],
    },
    # Balafon und Klanghölzer
    "mosaik": {
        **symbols(0.89, [hit("klangholz", 40)]),
        "heim": [hit("klangholz", 40, 0, 0.3), note("balafon", "C5", 120)],
        "start": [note("balafon", "F5", 180), note("balafon", "C6", 150, 0, 0.7), note("balafon", "C5", 130, 0, 0.5)],
        "fokus": [hit("klangholz", 40)],
        "seite": [hit("klangholz", 40), hit("klangholz_hoch", 50, 50)],
        "wahl": [note("balafon", "C5", 90), note("balafon", "F5", 220, 55)],
        "rand": [hit("holzblock", 70, ratio=0.7)],
        "auf": [note("balafon", "F5", 100), note("balafon", "G5", 200, 60)],
        "tippen": [hit("klangholz_hoch", 28)],
        "taste": [hit("holzblock_hell", 60)],
        "entsperrt": [note("balafon", "F5", 110), note("balafon", "C6", 110, 80), note("balafon", "F6", 350, 160)],
    },
    # Runde Tropfen mit Marimba darunter
    "zwei": {
        **symbols(0.84, [hit("tropfen_1", 45), note("marimba", "A5", 45, 0, 0.35)]),
        "heim": [hit("tropfen_4", 60, 0, 0.6, 0.85), note("marimba", "E5", 120)],
        "start": [hit("tropfen_3", 60, 0, 0.5), note("marimba", "B5", 180), note("marimba", "E5", 150, 0, 0.6)],
        "fokus": [hit("tropfen_1", 45), note("marimba", "A5", 45, 0, 0.35)],
        "seite": [hit("tropfen_4", 45), hit("tropfen_1", 50, 45)],
        "wahl": [hit("tropfen_3", 60, 0, 0.7), note("marimba", "E5", 90), note("marimba", "B5", 200, 55)],
        "rand": [hit("bong", 80)],
        "auf": [hit("tropfen_4", 60), hit("tropfen_3", 60, 45), note("marimba", "A5", 220, 60, 0.6)],
        "tippen": [hit("tropfen_1", 28)],
        "taste": [hit("tropfen_2", 80, ratio=1.15)],
        "entsperrt": [hit("schalter", 50, 0, 0.7), note("marimba", "A5", 120, 60), note("marimba", "E6", 380, 140)],
    },
    # Kalimba in hoher Lage, die Harfe klingt darunter nach
    "krokus": {
        **symbols(1.19, [note("kalimba", "D6", 60)]),
        "heim": [note("kalimba", "G5", 130), note("harfe", "G4", 120, 0, 0.5)],
        "start": [note("kalimba", "D6", 180), note("harfe", "G5", 200, 0, 0.6), note("harfe", "B4", 160, 0, 0.4)],
        "fokus": [note("kalimba", "D6", 60)],
        "seite": [note("kalimba", "B5", 60), note("kalimba", "D6", 80, 45)],
        "wahl": [note("kalimba", "G5", 110), note("kalimba", "B5", 280, 60)],
        "rand": [note("kalimba", "G4", 90)],
        "auf": [note("harfe", "G5", 160), note("kalimba", "D6", 280, 70)],
        "tippen": [note("kalimba", "G5", 40)],
        "taste": [note("kalimba", "B5", 110)],
        "entsperrt": [note("harfe", "G4", 260), note("kalimba", "B5", 180, 90), note("kalimba", "D6", 460, 180)],
    },
    # Tiefe Harfe mit einem gedämpften Schlag wie auf Stoff
    "samt": {
        **symbols(0.79, [hit("bong", 40, 0, 0.5, 1.3), note("harfe", "A4", 60, 0, 0.5)]),
        "heim": [hit("bong", 60, 0, 0.5), note("harfe", "D4", 180)],
        "start": [hit("bong", 70, 0, 0.5), note("harfe", "A4", 220), note("harfe", "D4", 220, 0, 0.7)],
        "fokus": [hit("bong", 40, 0, 0.5, 1.3), note("harfe", "A4", 60, 0, 0.5)],
        "seite": [hit("bong", 45, 0, 0.7, 1.3), hit("bong", 60, 55, 0.6)],
        "wahl": [note("harfe", "D4", 150), note("harfe", "F4", 340, 60)],
        "rand": [hit("schlitztrommel_tief", 90, 0, 0.8)],
        "auf": [note("harfe", "A4", 180), note("harfe", "D5", 320, 75)],
        "tippen": [hit("bong", 30, 0, 0.7, 1.4)],
        "taste": [note("harfe", "F4", 110)],
        "entsperrt": [note("harfe", "D4", 320), note("harfe", "A4", 320, 80), note("harfe", "F5", 520, 170)],
    },
    # Wassertropfen über Vibraphon
    "flut": {
        **symbols(0.94, [hit("tropfen_4", 50, ratio=1.1)]),
        "heim": [hit("tropfen_3", 60, 0, 0.7, 0.9), note("vibraphon", "A4", 160)],
        "start": [hit("tropfen_4", 60, 0, 0.6), note("vibraphon", "E5", 220), note("vibraphon", "A4", 200, 0, 0.6)],
        "fokus": [hit("tropfen_4", 50, ratio=1.1)],
        "seite": [hit("tropfen_3", 50), hit("tropfen_4", 55, 50, 1.0, 1.15)],
        "wahl": [hit("tropfen_3", 60, 0, 0.7), note("vibraphon", "A4", 110), note("vibraphon", "E5", 300, 65)],
        "rand": [hit("tropfen_2", 90, ratio=0.7)],
        "auf": [hit("tropfen_4", 60, 0, 0.8), note("vibraphon", "B4", 160, 30, 0.7), note("vibraphon", "E5", 300, 95)],
        "tippen": [hit("tropfen_3", 30, ratio=1.2)],
        "taste": [hit("tropfen_4", 80, ratio=0.85)],
        "entsperrt": [hit("tropfen_3", 60, 0, 0.6), note("vibraphon", "A4", 200, 40), note("vibraphon", "B4", 200, 130), note("vibraphon", "E5", 500, 220)],
    },
    # Weiches E-Piano, davor setzt die Nadel auf
    "vinyl": {
        **symbols(1.06, [hit("schalter", 22, 0, 0.6), note("epiano", "G5", 45, 0, 0.4)]),
        "heim": [hit("schalter", 25, 0, 0.35), note("epiano", "C5", 150), note("epiano", "E5", 120, 0, 0.5)],
        "start": [note("epiano", "G5", 220), note("epiano", "E5", 200, 0, 0.7), note("epiano", "C5", 180, 0, 0.6)],
        "fokus": [hit("schalter", 22, 0, 0.6), note("epiano", "G5", 45, 0, 0.4)],
        "seite": [hit("schalter", 22, 0, 0.6), note("epiano", "A5", 90, 35, 0.7)],
        "wahl": [note("epiano", "E5", 100), note("epiano", "G5", 260, 65)],
        "rand": [hit("taste_dumpf", 70)],
        "auf": [note("epiano", "A5", 100), note("epiano", "C6", 260, 70)],
        "tippen": [hit("schalter", 20)],
        "taste": [hit("schalter", 30, 0, 0.6), note("epiano", "C5", 80, 0, 0.6)],
        "entsperrt": [hit("schalter", 25, 0, 0.6), note("epiano", "C5", 120, 50), note("epiano", "G5", 120, 135), note("epiano", "B5", 440, 220)],
    },
    # Metall und Holz, die sich leise berühren
    "mobile": {
        **symbols(1.33, [hit("klangholz_hoch", 30, 0, 0.6), note("vibraphon", "A5", 45, 0, 0.4)]),
        "heim": [hit("klangholz", 35, 0, 0.35), note("vibraphon", "F5", 150)],
        "start": [hit("klangholz", 35, 0, 0.4), note("vibraphon", "C6", 220), note("vibraphon", "F5", 200, 0, 0.6)],
        "fokus": [hit("klangholz_hoch", 30, 0, 0.6), note("vibraphon", "A5", 45, 0, 0.4)],
        "seite": [hit("klangholz_hoch", 30, 0, 0.7), note("vibraphon", "C6", 80, 45, 0.7)],
        "wahl": [note("vibraphon", "F5", 130), note("vibraphon", "A5", 300, 60)],
        "rand": [hit("klangholz", 60, 0, 1.0, 0.6)],
        "auf": [note("vibraphon", "A5", 160), hit("klangholz_hoch", 30, 60, 0.4), note("vibraphon", "C6", 300, 70)],
        "tippen": [hit("klangholz_hoch", 24, 0, 0.8, 1.15)],
        "taste": [hit("klangholz", 40, 0, 0.5), note("vibraphon", "C5", 90, 0, 0.6)],
        "entsperrt": [note("vibraphon", "F5", 200), hit("klangholz_hoch", 30, 80, 0.4), note("vibraphon", "C6", 200, 90), note("vibraphon", "A5", 520, 180)],
    },
}


def loudness(y):
    """Empfundene Lautstärke nach ITU-R BS.1770, gemessen nur dort, wo etwas zu hören ist."""
    size = len(y) + 4096
    z = np.exp(-2j * np.pi * np.arange(size // 2 + 1) / size)
    shelf = (1.53512486 - 2.69169619 * z + 1.19839281 * z**2) / (1 - 1.69065929 * z + 0.73248077 * z**2)
    cut = (1 - 2 * z + z**2) / (1 - 1.99004745 * z + 0.99007225 * z**2)
    heard = np.fft.irfft(np.fft.rfft(y, size) * shelf * cut, size)[:len(y)]
    frames = len(y) // 48 * 48
    active = np.abs(y[:frames].reshape(-1, 48)).max(1) > np.abs(y).max() * 0.05
    return -0.691 + 10 * np.log10((heard[:frames].reshape(-1, 48)[active] ** 2).mean())


def finish(y, target):
    """Auf Ziellautstärke bringen, ohne zu übersteuern, und in Stille enden lassen."""
    fade = samples(4)
    y = y.copy()
    y[-fade:] *= np.linspace(1, 0, fade) ** 2
    y *= min(10 ** ((target - loudness(y)) / 20), 0.89 / np.abs(y).max())
    return np.round(y * 32767).astype("<i2")


def wav(pcm):
    out = io.BytesIO()
    with wave.open(out, "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes(pcm.tobytes())
    return out.getvalue()


def pack(name):
    """Ein Soundpack als ZIP, wie Ultrahand es in config/ultrahand/.sounds erwartet."""
    sounds = {sound: play(*hits) for sound, hits in PACKS[name].items()}
    if set(sounds) != set(LOUDNESS):
        raise ValueError(f"Soundpack {name}: {sorted(set(sounds) ^ set(LOUDNESS))}")
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for sound, y in sorted(sounds.items()):
            info = zipfile.ZipInfo(f"{sound}.wav", ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, wav(finish(y, LOUDNESS[sound])))
    return out.getvalue()


def theme_files(theme):
    """Die Töne eines Themes für das HOME-Menü: {Dateiname: Inhalt}."""
    sounds = {sound: play(*hits) for sound, hits in THEMES[theme].items()}
    if set(sounds) != set(HOME_LOUDNESS):
        raise ValueError(f"Klänge für {theme}: {sorted(set(sounds) ^ set(HOME_LOUDNESS))}")
    files = {f"{sound}.wav": wav(finish(y, HOME_LOUDNESS[sound])) for sound, y in sorted(sounds.items())}
    return files


if __name__ == "__main__":
    folder = Path(__file__).resolve().parent / "dist/klaenge"
    folder.mkdir(parents=True, exist_ok=True)
    for title in PACKS:
        data = pack(title)
        (folder / f"{title}.zip").write_bytes(data)
        zipfile.ZipFile(io.BytesIO(data)).extractall(folder / title)
        print(f"{title:<9} {len(data) / 1024:.0f} KB")
    for title in THEMES:
        (folder / title).mkdir(exist_ok=True)
        for file, data in theme_files(title).items():
            (folder / title / file).write_bytes(data)
