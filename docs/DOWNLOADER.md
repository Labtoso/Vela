# Vela-Downloader

Aktualisiert das Pack und installiert Apps, Emulatoren und Betriebssysteme direkt auf der Konsole.

**Öffnen:** Ultrahand mit ZL + ZR + Steuerkreuz unten, nach rechts zu den Paketen, *Vela-Downloader*.

Die Konsole braucht WLAN. Bei jedem Öffnen lädt der Downloader die aktuellen Listen. Während eines Downloads nicht in den Standby wechseln.

## Pack aktualisieren

*Vela aktualisieren* auswählen und **A halten**. Danach läuft alles von selbst:

1. Das Update wird vollständig geladen. Bricht der Download ab, ändert sich nichts.
2. Ein installiertes Home-Menü-Theme wird zur Seite gelegt.
3. Die neuen Dateien werden entpackt.
4. Das Theme kommt zurück und die Konsole startet neu.

Spiele, Spielstände, emuMMC und selbst installierte Apps bleiben unberührt. Eigene Einstellungen von Ultrahand, Sphaira, hekate-Menü und Tastenbelegung (`override_config.ini`) bleiben ebenfalls. Ersetzt werden die Starteinträge, die Schutz-Einstellungen und der Kern von Horizon OC. Eigene RAM-Werte danach neu setzen.

Vorher laufende Spiele schließen.

Die Datei `Vela-Update.zip` auf der Release-Seite ist nur für den Downloader da. Von Hand brauchst du sie nie, zum Installieren gibt es `Vela.zip`.

## Themes und Firmware-Updates

Ein Theme ist an die Firmware gebunden. Nach einem **Firmware-Update** kann das alte Theme das Home-Menü abstürzen lassen. Deshalb enthält das Pack die Firmware-Prüfung von NXThemes: Passt das Theme beim Start nicht mehr zur Firmware, wird es vor dem Home-Menü abgeschaltet und aufgehoben. Installiere es danach im NXThemes Installer oder über Themezer neu. Automatisch zurück kommt es dort nicht, weil es für die neue Firmware neu erzeugt werden muss.

Auf der Seite *Theme* lässt es sich auch von Hand aus- und einschalten.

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
