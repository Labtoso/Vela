# Sounds in Ultrahand

Umschalten: Ultrahand öffnen, die Optionen aufrufen, *Geräusche*. Ein Pack antippen, es gilt sofort. Ganz oben in der Liste lassen sich die Töne abschalten.

| Pack | Klang |
| --- | --- |
| Standard | die hellen Töne von Ultrahand |
| Klassik | Marimba, weich angeschlagen und schnell abgedämpft |
| Taster | einzelne Anschläge einer mechanischen Tastatur |
| Tropfen | kurze, runde Tropfen |
| Kalimba | Kalimba aus Tansania |

Updates von Vela behalten die Auswahl. Hat sich ein Pack mit dem Update geändert, klingt es neu, sobald man es noch einmal antippt.

## Klänge der Themes

Davon getrennt bringt jedes Komplett-Theme eigene Klänge für das HOME-Menü mit: Vela Vibraphon, Pulsar E-Piano, Fjell Holz und Kalimba, Iris Harfe, Mosaik Balafon, Switch 2 Tropfen und Marimba, Krokus Kalimba mit Harfe, Samt tiefe Harfe, Flut Tropfen und Vibraphon, Vinyl weiches E-Piano, Mobile Vibraphon und Klangholz. Die Symbole unten nutzen die kurzen Töne von Ultrahand, je Symbol ein anderer und je Theme anders gestimmt. Beim Wechsel klingen sie wie der Wechsel zwischen den Spielen, etwas höher. Sie wechseln mit dem Theme, siehe [THEMES.md](THEMES.md). Die Konsole setzt sie in eine Kopie ihrer eigenen Klangdatei ein, von Nintendo liegt nichts im Pack.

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

*Standard* und die Dateien `standard_*.wav` gehören zu [Ultrahand](https://github.com/ppkantorski/Ultrahand-Overlay) (ppkantorski, GPL-2.0). Die anderen setzt `klaenge.py` aus den Aufnahmen in `aufnahmen/` zusammen, `python klaenge.py` legt sie zum Anhören nach `dist/klaenge/`.

| Aufnahmen | Quelle | Lizenz |
| --- | --- | --- |
| Marimba, Kalimba, Vibraphon, Harfe, Balafon, Holzblock, Klanghölzer, Schlitztrommel, Ratsche, E-Piano | [Versilian Community Sample Library](https://github.com/sgossner/VCSL) | CC0 1.0 |
| Tasten | [Mechanical Keyboard Simulator](https://github.com/tplai/kbsim), Thomas Lai | MIT, siehe [`aufnahmen/Taster.txt`](../aufnahmen/Taster.txt) |
| Tropfen, Bong, Klicks | [Interface Sounds](https://kenney.nl/assets/interface-sounds), Kenney | CC0 1.0 |
| Münzen, Zeitung (zurzeit ungenutzt) | [RPG Audio](https://kenney.nl/assets/rpg-audio), Kenney | CC0 1.0 |
| Spielkarten (zurzeit ungenutzt) | [Casino Audio](https://kenney.nl/assets/casino-audio), Kenney | CC0 1.0 |
| Kamera (zurzeit ungenutzt) | [Android Open Source Project](https://android.googlesource.com/platform/frameworks/base/) | Apache 2.0, siehe [`aufnahmen/Kamera.txt`](../aufnahmen/Kamera.txt) |
