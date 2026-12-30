# Sounds in Ultrahand

Umschalten: Ultrahand öffnen, die Optionen aufrufen, *Geräusche*. Ein Pack antippen, es gilt sofort. Ganz oben in der Liste lassen sich die Töne abschalten.

| Pack | Klang |
| --- | --- |
| Standard | die hellen Töne von Ultrahand |
| Klassik | runde, tiefe Doppeltöne |
| Taster | mechanische Tastatur mit schwerem Gehäuse |
| Tropfen | Wassertropfen in einer Schale |
| Kalimba | Metallzungen auf Holz |

Updates von Vela behalten die Auswahl.

## Eigene Packs

Eine ZIP-Datei nach `config/ultrahand/.sounds/` legen, der Dateiname steht dann in der Liste. Darin liegen WAV-Dateien mit 16 Bit und höchstens 48 kHz:

| Datei | Wann |
| --- | --- |
| `tick.wav` | Auswahl bewegt sich |
| `hold.wav` | Auswahl läuft bei gehaltener Taste |
| `enter.wav`, `exit.wav` | Menü öffnen, zurück |
| `on.wav`, `off.wav` | Schalter an, aus |
| `wall.wav` | Ende der Liste |
| `move.wav` | Eintrag verschieben |
| `settings.wav`, `main_settings.wav` | Optionen öffnen |
| `notification.wav` | Meldung |

## Herkunft

*Standard* gehört zu Ultrahand (ppkantorski, GPL-2.0). Die vier anderen berechnet `klaenge.py`, ohne Aufnahmen und fremde Dateien. `python klaenge.py` legt sie zum Anhören nach `dist/klaenge/`.
