"""Erzeugt die Soundpacks für Ultrahand: Klassik, Taster, Tropfen und Kalimba.

Alle Töne werden berechnet, es gibt keine Aufnahmen und keine fremden Dateien. Das Ergebnis ist bei jedem
Lauf gleich. "python klaenge.py" legt die Packs zum Anhören nach dist/klaenge/.
"""
import io
import wave
import zipfile
from pathlib import Path

import numpy as np

RATE = 48000
ZIP_TIME = (2020, 1, 1, 0, 0, 0)
# Dateinamen, die Ultrahand erwartet, mit der Ziellautstärke in dB. tick und hold kommen am häufigsten
# und sind deshalb leiser als der Rest.
LOUDNESS = {"tick": -17, "hold": -22, "enter": -14, "exit": -15.5, "wall": -19, "on": -14, "off": -16,
            "settings": -15, "main_settings": -15, "move": -14, "notification": -15}


def samples(ms):
    return int(round(RATE * ms / 1000))


def ramp(ms):
    """Zeitachse in Millisekunden."""
    return np.arange(samples(ms)) * 1000 / RATE


def rise(t, ms):
    return 0.5 - 0.5 * np.cos(np.pi * np.clip(t / ms, 0, 1))


def glide(length, start, end, bend, decay, attack=1.0, overtone=0.0):
    """Sinus, dessen Tonhöhe in "bend" ms von start nach end läuft und der mit "decay" ms ausklingt."""
    t = ramp(length)
    pitch = start * (end / start) ** np.clip(t / bend, 0, 1)
    phase = 2 * np.pi * np.cumsum(pitch) / RATE
    return (np.sin(phase) + overtone * np.sin(2 * phase)) * rise(t, attack) * np.exp(-t / decay)


def ring(length, modes, attack=0.3):
    """Angeschlagener Körper: (Hz, Stärke, Ausklang in ms) je Eigenton."""
    t = ramp(length)
    return sum(level * np.sin(2 * np.pi * hz * t / 1000) * np.exp(-t / decay) for hz, level, decay in modes) * rise(t, attack)


def noise(length, low, high, decay, seed, attack=0.2):
    """Rauschen zwischen low und high Hz."""
    n, t = samples(length), ramp(length)
    raw = np.random.default_rng(seed).standard_normal(n + 512)
    hz = np.fft.rfftfreq(n + 512, 1 / RATE)
    shape = 1 / (1 + (low / np.maximum(hz, 1)) ** 4) / (1 + (hz / high) ** 4)
    y = np.fft.irfft(np.fft.rfft(raw) * shape, n + 512)[256:256 + n]
    return y / np.abs(y).max() * rise(t, attack) * np.exp(-t / decay)


def mix(*parts):
    """(Beginn in ms, Stärke, Ton) zusammenlegen."""
    out = np.zeros(max(samples(at) + len(y) for at, _, y in parts))
    for at, level, y in parts:
        out[samples(at):samples(at) + len(y)] += level * y
    return out


# --- Klassik: runde, tiefe Doppeltöne ---------------------------------------

def pop(start, end, decay=11, length=60):
    return mix((0, 1, glide(length, start, end, 22, decay, 1.2, 0.22)), (0, 0.10, noise(4, 1800, 6000, 0.8, 11)))


def snap(hz, seed):
    return mix((0, 0.8, noise(8, 2500, 9000, 0.7, seed)), (0.3, 0.6, ring(24, [(hz, 1, 4.5), (hz * 1.62, 0.5, 2.2)])))


def klassik():
    return {
        "tick": mix((0, 0.5, noise(4, 2500, 8000, 0.5, 1)), (0, 0.7, ring(16, [(1850, 1, 2.4), (3100, 0.4, 1.3)]))),
        "hold": mix((0, 0.3, noise(3, 3000, 8000, 0.4, 2)), (0, 0.7, ring(12, [(2200, 1, 1.9)]))),
        "enter": mix((0, 0.8, pop(330, 415)), (54, 1, pop(495, 660))),
        "exit": mix((0, 0.8, pop(440, 370)), (54, 1, pop(330, 262))),
        "wall": mix((0, 1, glide(55, 290, 205, 25, 10, 0.8, 0.4)), (0, 0.15, noise(5, 500, 1800, 1.2, 3))),
        "on": mix((0, 0.7, snap(1500, 4)), (26, 1, snap(2450, 5))),
        "off": mix((0, 0.7, snap(1900, 6)), (26, 1, snap(980, 7))),
        "settings": mix((0, 0.8, snap(1250, 8)), (38, 1, pop(620, 780, 13))),
        "main_settings": mix((0, 0.8, pop(392, 440)), (46, 0.9, pop(523, 587)), (92, 1, pop(698, 784, 22, 110))),
        "move": mix((0, 0.9, glide(40, 470, 640, 30, 16, 2, 0.15)), (62, 1, glide(60, 740, 930, 22, 13, 1.5, 0.15))),
        "notification": mix((0, 0.8, glide(130, 587, 587, 1, 42, 3, 0.18)), (92, 1, glide(230, 880, 880, 1, 58, 3, 0.18))),
    }


# --- Taster: mechanische Tastatur mit schwerem Gehäuse ------------------------

def key(size, force, seed):
    """size < 1 klingt nach großer Taste, > 1 nach kleiner. Erst der Auslöser, dann der Aufschlag."""
    body = [(215, 0.9, 13), (430, 1, 11), (690, 0.75, 8), (1130, 0.5, 5), (1900, 0.28, 2.6), (3300, 0.16, 1.4)]
    return mix((0, 0.22 * force, noise(5, 2600, 7500, 0.6, seed)),
               (5, force, ring(62, [(hz * size, level, decay) for hz, level, decay in body])),
               (5, 0.42 * force, noise(14, 350, 3200, 2.4, seed + 1)))


def release(size, force, seed):
    """Die Taste federt zurück: kürzer und heller."""
    return mix((0, 0.5 * force, noise(8, 1200, 5200, 1.3, seed)),
               (0, force, ring(30, [(620 * size, 0.8, 5), (1240 * size, 0.7, 3.5), (2300 * size, 0.4, 2)])))


def taster():
    return {
        "tick": mix((0, 0.45, noise(5, 1500, 5500, 0.8, 20)), (0, 0.8, ring(24, [(520, 0.8, 5), (980, 0.8, 3.4), (2100, 0.4, 1.6)]))),
        "hold": mix((0, 0.4, noise(4, 1800, 6000, 0.6, 21)), (0, 0.7, ring(14, [(1150, 0.8, 2.4), (2400, 0.4, 1.2)]))),
        "enter": mix((0, 1, key(1.0, 1, 22)), (64, 0.42, release(1.05, 1, 24))),
        "exit": mix((0, 0.5, release(0.9, 1, 26)), (34, 1, key(0.80, 1, 27))),
        "wall": mix((0, 1, ring(60, [(190, 1, 12), (355, 0.9, 9), (610, 0.35, 5)])), (0, 0.25, noise(10, 250, 1200, 2.5, 29))),
        "on": mix((0, 0.55, key(1.15, 1, 30)), (30, 1, release(1.5, 1, 32))),
        "off": mix((0, 0.6, release(1.2, 1, 33)), (30, 1, key(0.92, 0.9, 34))),
        "settings": mix((0, 0.7, key(1.2, 1, 36)), (58, 1, key(0.95, 1, 38))),
        "main_settings": mix((0, 0.6, key(1.3, 1, 40)), (52, 0.75, key(1.1, 1, 42)), (112, 1, key(0.78, 1, 44))),
        "move": mix((0, 0.8, release(0.85, 1, 46)), (44, 1, key(1.12, 1, 47))),
        "notification": mix((0, 0.8, key(1.1, 1, 49)), (74, 0.7, key(1.25, 1, 51)), (165, 1, key(0.85, 1, 53)),
                            (171, 0.5, ring(170, [(1318, 1, 42), (2637, 0.25, 20)], 1.5))),
    }


# --- Tropfen: Wasser in einer Schale -----------------------------------------

def drop(start, end, decay=15, length=80):
    """Eine Luftblase schwingt beim Schließen schneller, deshalb steigt der Ton."""
    return mix((0, 1, glide(length, start, end, decay * 3, decay, 1.6, 0.06)), (0, 0.05, noise(5, 3500, 9000, 1, int(start))))


def bowl(y, wet=0.22):
    """Kurzer Nachhall der Schale."""
    parts, soft = [(0, 1, y)], y
    for step, at in enumerate((19, 31, 47, 68)):
        soft = np.convolve(soft, np.ones(5 + 3 * step) / (5 + 3 * step), "same")
        parts.append((at, wet * 0.62 ** step, soft))
    return mix(*parts)


def tropfen():
    return {
        "tick": drop(1150, 1750, 6.5, 34),
        "hold": drop(1500, 2100, 4, 20),
        "enter": bowl(mix((0, 0.75, drop(620, 980)), (62, 1, drop(860, 1560, 17)))),
        "exit": bowl(mix((0, 0.75, drop(880, 1420)), (62, 1, drop(470, 760, 18)))),
        "wall": drop(300, 390, 13, 60),
        "on": bowl(mix((0, 0.5, drop(900, 1300, 8, 40)), (36, 1, drop(1250, 2150, 13)))),
        "off": bowl(mix((0, 0.5, drop(1250, 1700, 8, 40)), (36, 1, drop(640, 900, 14)))),
        "settings": bowl(mix((0, 0.7, drop(720, 1050, 11)), (48, 0.8, drop(980, 1400, 11)), (84, 0.6, drop(1500, 2200, 9)))),
        "main_settings": bowl(mix((0, 1, drop(430, 720, 24, 120)), (78, 0.7, drop(1020, 1600, 13)), (122, 0.5, drop(1450, 2300, 11)))),
        "move": bowl(mix((0, 0.8, drop(560, 900, 12)), (58, 1, drop(800, 1300, 13)))),
        "notification": bowl(mix((0, 0.9, drop(660, 1000, 20, 100)), (110, 1, drop(990, 1500, 22, 110)), (205, 0.6, drop(1500, 2250, 16))), 0.3),
    }


# --- Kalimba: Metallzungen auf Holz ------------------------------------------

D5, E5, FIS5, A5, H5, D6, E6, FIS6, A6 = 587.3, 659.3, 740.0, 880.0, 987.8, 1174.7, 1318.5, 1480.0, 1760.0


def tine(hz, decay=48, length=190):
    return mix((0, 1, ring(length, [(hz, 1, decay), (hz * 2.01, 0.16, decay * 0.5), (hz * 5.4, 0.14, 6), (hz * 8.9, 0.05, 2.5)], 0.8)),
               (0, 0.30, ring(26, [(265, 1, 6), (410, 0.6, 4)])), (0, 0.10, noise(6, 1200, 5000, 1.2, int(hz))))


def wood(hz, decay=5, length=30):
    return mix((0, 1, ring(length, [(hz, 1, decay), (hz * 2.7, 0.35, decay * 0.45)], 0.4)), (0, 0.18, noise(5, 900, 4000, 0.9, int(hz))))


def kalimba():
    return {
        "tick": wood(A5, 5.5, 34),
        "hold": wood(D6, 3, 18),
        "enter": mix((0, 0.7, tine(D5, 30)), (58, 1, tine(A5))),
        "exit": mix((0, 0.7, tine(A5, 30)), (58, 1, tine(D5))),
        "wall": mix((0, 1, wood(255, 9, 55)), (0, 0.5, ring(40, [(410, 1, 6)]))),
        "on": mix((0, 0.5, wood(H5)), (30, 1, tine(D6, 34, 140))),
        "off": mix((0, 0.5, wood(H5)), (30, 1, tine(E5, 30, 130))),
        "settings": mix((0, 0.7, tine(FIS5, 28)), (52, 0.9, tine(H5, 40))),
        "main_settings": mix((0, 0.75, tine(D5, 40)), (48, 0.75, tine(FIS5, 40)), (96, 0.8, tine(A5, 44)), (144, 0.9, tine(D6, 56, 220))),
        "move": mix((0, 0.8, tine(E5, 22, 90)), (56, 1, tine(H5, 32, 130))),
        "notification": mix((0, 0.8, tine(A5, 55)), (105, 0.8, tine(E6, 55)), (210, 1, tine(FIS6, 70, 280)), (210, 0.35, tine(D5, 70, 280))),
    }


PACKS = {"Klassik": klassik, "Taster": taster, "Tropfen": tropfen, "Kalimba": kalimba}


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
    sounds = PACKS[name]()
    if set(sounds) != set(LOUDNESS):
        raise ValueError(f"Soundpack {name}: {sorted(set(sounds) ^ set(LOUDNESS))}")
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for sound, y in sorted(sounds.items()):
            info = zipfile.ZipInfo(f"{sound}.wav", ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, wav(finish(y, LOUDNESS[sound])))
    return out.getvalue()


if __name__ == "__main__":
    folder = Path(__file__).resolve().parent / "dist/klaenge"
    folder.mkdir(parents=True, exist_ok=True)
    for title in PACKS:
        data = pack(title)
        (folder / f"{title}.zip").write_bytes(data)
        zipfile.ZipFile(io.BytesIO(data)).extractall(folder / title)
        print(f"{title:<9} {len(data) / 1024:.0f} KB")
