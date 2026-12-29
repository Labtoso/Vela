# Vela-Downloader

Aktualisiert das Pack und installiert Apps, Emulatoren und Betriebssysteme direkt auf der Konsole. Unter *Apps* wechselst du mit rechts zu Overlays, Modulen und Paketen.

Ultrahand zeigt auf der ersten Seite fünf Pakete. Alle anderen installierten Pakete liegen eine Seite weiter links unter *Weitere Pakete* (Steuerkreuz links). Mit X wird ein Paket zum Favoriten und steht dann auf der ersten Seite.

**Öffnen:** Ultrahand mit ZL + ZR + Steuerkreuz unten, *Vela-Downloader*.

Die Konsole braucht WLAN. Die Listen lädt der Downloader frisch, sobald du sie antippst. Während eines Downloads nicht in den Standby wechseln.

## Pack aktualisieren

*Vela aktualisieren* mit A antippen. Danach läuft alles von selbst:

1. Das Update wird vollständig geladen. Bricht der Download ab, ändert sich nichts.
2. Ein installiertes Home-Menü-Theme wird zur Seite gelegt.
3. Die neuen Dateien werden entpackt.
4. Das Theme kommt zurück und die Konsole startet neu.

Spiele, Spielstände, emuMMC und selbst installierte Apps bleiben unberührt. Eigene Einstellungen von Ultrahand, Sphaira, hekate-Menü und Tastenbelegung (`override_config.ini`) bleiben ebenfalls. Ersetzt werden die Starteinträge, die Schutz-Einstellungen und der Kern von Horizon OC. Eigene RAM-Werte danach neu setzen.

Vorher laufende Spiele schließen.

Die Datei `Vela-Update.zip` auf der Release-Seite ist nur für den Downloader da. Von Hand brauchst du sie nie, zum Installieren gibt es `Vela.zip`.

## Firmware aktualisieren

Das aktualisiert nur das emuMMC, das Original-System bleibt unverändert.

1. Zuerst *Vela aktualisieren* und neu starten.
2. *Firmware* öffnen und die angebotene Version laden. Das sind rund 350 MB, frei sein sollte 1 GB.
3. In Sphaira **Daybreak** öffnen, *Install* wählen und den Ordner `Vela-Firmware` nehmen.
4. *Continue*, dann **Preserve settings**. *Reset to factory settings* löscht Spiele und Spielstände.
5. *Install (FAT32 + exFAT)*, *Continue*, am Ende *Reboot*.
6. Danach lässt sich der Ordner unter *Mehr → Speicher freigeben → Firmware-Dateien* löschen.

Angeboten wird nur, was Atmosphère im Pack kennt, und nie eine ältere Version als die installierte. Ist Horizon OC noch nicht so weit, erscheint zusätzlich die letzte Version, für die es gebaut ist. Startet die CFW nach dem Update nicht, in hekate *More Configs → emuMMC ohne OC* nehmen.

## Wenn ein Download nicht klappt

1. *Hilfe → Verbindung prüfen*. Kommt keine Verbindung zustande, in den Systemeinstellungen das WLAN testen.
2. *Hilfe → Uhrzeit stellen*. Eine falsche Uhrzeit verhindert sichere Verbindungen.
3. *Mehr → Speicher freigeben → Reste von Downloads* und freien Platz auf der SD-Karte prüfen.

## Aufräumen und Einstellungen

Die rechte Seite (*Mehr*) erreichst du mit dem Steuerkreuz nach rechts.

| Menü | Optionen |
| --- | --- |
| OmniNX entfernen | Alles, nur Pack-Dateien, nur Apps, Signatur-Patches |
| Speicher freigeben | Absturzberichte, Reste von Downloads, Firmware-Dateien, Installationsdateien von Android |
| Theme | ausschalten, einschalten |
| Start der Konsole | Autostart der CFW (ab Werk aus), Autostart ohne Übertaktung |
| Ultrahand | öffnet bei Pakete, Verborgene zeigen, Vibration bei Touch und Tasten |
| System | USB 3.0, Cheats beim Spielstart an |

Einstellungen gelten nach einem Neustart und überstehen Updates.

## Themes und Firmware-Updates

Ein Theme ist an die Firmware gebunden. Nach einem **Firmware-Update** kann das alte Theme das Home-Menü abstürzen lassen. Deshalb enthält das Pack die Firmware-Prüfung von NXThemes: Passt das Theme beim Start nicht mehr zur Firmware, wird es vor dem Home-Menü abgeschaltet und aufgehoben. Installiere es danach im NXThemes Installer oder über Themezer neu. Automatisch zurück kommt es dort nicht, weil es für die neue Firmware neu erzeugt werden muss.

Unter *Mehr → Theme* lässt es sich auch von Hand aus- und einschalten.

## Emulatoren

RetroArch und andere große Programme brauchen den vollen Arbeitsspeicher: **R halten** und ein Spiel starten, dann das Programm in Sphaira öffnen. Spiele sind nicht enthalten.

## Betriebssysteme

Der Downloader legt nur die Installationsdateien ab. Die Partition und das Schreiben übernimmt hekate.

**Beim Anlegen einer neuen Partition löscht hekate die SD-Karte.** Vorher die ganze Karte sichern, bei einer emuMMC-Partition auch *Tools → Backup eMMC → SD emuMMC Raw Partition*. Sonst sind Spiele und Spielstände der emuMMC weg.

### Android (LineageOS)

*Tablet* ist die normale Oberfläche mit Touch, *TV* die für Fernseher und Controller.

1. In hekate *Tools → Partition SD Card*, für Android mindestens 10 GB, besser 32 GB. Als Typ *Dynamic: Android 13+*. Danach die gesicherten Dateien zurückkopieren.
2. Im Vela-Downloader *Betriebssysteme → Android* laden.
3. In hekate *Tools → Partition SD Card → Flash Android*. Die Frage nach dem Neustart in das Recovery ablehnen.
4. *Nyx Settings → Dump Joy-Con BT*.
5. *More Configs*, **VOL+ halten** und *LineageOS* wählen, bis das Recovery startet.
6. *Factory reset → Format data*, dann *Apply update* und auf der SD-Karte `switchroot/install/lineage-….zip` auswählen.
7. Neu starten.

### Ubuntu

1. In hekate *Tools → Partition SD Card*, für Linux mindestens 16 GB. Auf dem normalen Teil der Karte müssen mindestens 12 GB frei bleiben.
2. Im Vela-Downloader *Betriebssysteme → Ubuntu* laden. Das sind über 2 GB in mehreren Teilen.
3. In hekate *Tools → Partition SD Card → Flash Linux*, danach *Nyx Settings → Dump Joy-Con BT*.
4. Start über *More Configs*.

### Lakka

Braucht keine eigene Partition. Laden, in hekate *Nyx Settings → Dump Joy-Con BT*, dann *More Configs → Lakka*.

## Herkunft der Dateien

Apps kommen aus dem jeweils neuesten Release ihres eigenen Repos, Android direkt von LineageOS. RetroArch, mGBA, Lakka und Ubuntu gibt es nur als 7z, das die Konsole nicht entpacken kann. [`mirror.py`](../mirror.py) packt sie unverändert in ZIPs um und legt sie im Release [lager](../../../releases/tag/lager) ab. Welche Einträge erscheinen, steht in [`downloader.toml`](../downloader.toml).
