# Installation mit Modchip

Für Konsolen mit eingebautem Modchip (Picofly, HWFLY und baugleiche): gepatchte V1, V2, Lite und OLED. Der Einbau selbst ist nicht Teil dieser Anleitung. Er verlangt feines Löten auf der Hauptplatine, ohne Erfahrung gehört er in geübte Hände.

Mit Modchip brauchst du weder RCM-Jig noch Kabel noch einen Payload-Sender. Beim Einschalten sucht der Chip auf der SD-Karte nach `payload.bin` und startet sie. In diesem Pack ist das hekate.

| | |
| --- | --- |
| SD-Karte | ab 128 GB, FAT32 |
| Zum Kopieren | PC, Android-Gerät oder iPhone mit Kartenleser |
| Akku | mindestens 50 %, besser am Netzteil |
| Zeit | etwa zwei bis drei Stunden, fast alles davon ist das Backup |

## 1. Prüfen, ob der Chip arbeitet

Konsole ganz ausschalten: Power-Taste zwölf Sekunden halten. SD-Karte entfernen und wieder einschalten.

- **Meldung wie „NO SD“ oder das Logo des Modchips:** Der Chip arbeitet, weiter mit Schritt 2.
- **Normaler Start ins Home-Menü:** Der Chip greift nicht. Ganz ausschalten und noch einmal versuchen. Bleibt es dabei, zurück zu dem, der ihn eingebaut hat.

## 2. Pack auf die SD-Karte kopieren

Am Ende muss `payload.bin` **direkt** auf der Karte liegen, nicht in einem Unterordner. Daneben liegen `hbmenu.nro`, `atmosphere`, `bootloader`, `config` und `switch`.

### Mit dem PC

1. [`Vela.zip`](../../../releases/latest) laden und entpacken.
2. Den gesamten Inhalt in das Hauptverzeichnis der Karte kopieren.

### Mit Android

Du brauchst einen Kartenleser mit USB-C. Einen Payload-Sender wie Rekado brauchst du mit Modchip nicht.

1. [`Vela.zip`](../../../releases/latest) im Browser laden.
2. Kartenleser mit SD-Karte anstecken.
3. Einen Dateimanager öffnen, der ZIP-Dateien entpackt, zum Beispiel ZArchiver, und den Zugriff auf den USB-Speicher erlauben.
4. `Vela.zip` direkt in das Hauptverzeichnis der Karte entpacken.
5. Karte in den Android-Einstellungen unter *Speicher* auswerfen, dann erst abziehen.

### Mit iPhone oder iPad

Du brauchst einen Kartenleser mit Lightning oder USB-C. Mit Modchip reicht das iPhone aus, ein Jailbreak ist nicht nötig.

1. [`Vela.zip`](../../../releases/latest) in Safari laden.
2. In der App *Dateien* die ZIP antippen. Es entsteht ein Ordner `Vela`.
3. Kartenleser anstecken, die Karte erscheint unter *Speicherorte*.
4. Ordner `Vela` öffnen, alles auswählen und in das Hauptverzeichnis der Karte kopieren. Den Ordner `switch` immer als Ganzes kopieren, darin liegen versteckte Ordner.

Zeigt das Handy die Karte als exFAT an, muss sie vorher auf FAT32 umgestellt werden. Android und iOS können das bei großen Karten meist nicht. hekate formatiert sie in Schritt 5 selbst richtig, für den ersten Start genügt auch eine kleine FAT32-Karte.

## 3. Zum ersten Mal starten

1. Karte bei ausgeschalteter Konsole einlegen.
2. Einschalten. Beim ersten Mal kann der Chip ein paar Sekunden länger brauchen, weil er sich auf die Konsole einstellt.
3. Nach dem Vela-Logo öffnet sich das Menü von hekate.

Halte beim Einschalten keine Lautstärketaste. Bei vielen Modchips überspringt das den Chip, dann startet das normale System.

## 4. Backup anlegen

Jetzt, bevor irgendetwas anderes passiert: [Anleitung zum Backup](BACKUP.md).

**Nur mit dem Handy:** Das Backup braucht gut 32 GB, bei der OLED gut 64 GB. Kopiere den Ordner `backup` über den Kartenleser auf das Handy oder besser auf eine externe SSD. Mit einem Android-Gerät geht es auch per Kabel: in hekate *Tools → USB Tools → SD Card*, dann erscheint die Karte im Dateimanager. Die Kontrolle mit NxNandManager holst du nach, sobald ein PC da ist.

Hat ein Umbauer den Chip eingebaut, frage ihn nach einem Backup von vor dem Einbau und hebe es zusätzlich auf. Manche Chips schreiben ihren Startcode in BOOT0. Dein eigenes Backup enthält ihn dann mit, das ist in Ordnung.

## 5. emuMMC anlegen

1. *Tools → Partition SD Card*, beim Schieber *emuMMC (RAW)* die volle Größe wählen. **Das löscht die Karte.** Backup und Pack müssen vorher auf einem anderen Gerät liegen.
2. Pack noch einmal auf die Karte kopieren. *Tools → USB Tools → SD Card* verbindet die Konsole dafür direkt mit PC oder Android-Gerät. Beim iPhone den Kartenleser benutzen.
3. *emuMMC → Create emuMMC → SD Partition*.
4. *emuMMC → Change emuMMC* und die neue Partition auswählen.

## 6. CFW starten

*Launch → CFW-EmuMMC*. Beim nächsten Einschalten erscheint wieder das Menü. Einen Autostart gibt es im Vela-Downloader unter *Mehr → Start der Konsole*. In den Systemeinstellungen steht hinter der Version ein **E**.

## Original-System starten

*Launch → OFW*. Die Konsole startet neu und der Bootloader von Nintendo übernimmt. Atmosphère, Übertaktung, Patches und Module sind nicht aktiv, von der SD-Karte wird beim Start nichts geladen. Landest du stattdessen wieder in hekate, hat der Modchip beim Neustart noch einmal eingegriffen. Dann hilft meist eine neuere Firmware für den Chip.

Ohne hekate geht es auch: Mit gehaltener **VOL+** und **VOL-** einschalten. Viele Modchips überspringen dann den eigenen Start und das Original-System läuft, auch ohne SD-Karte. Welche Tasten gelten, hängt von der Firmware des Chips ab. Geht es bei dir nicht, hilft die Anleitung deines Chips.

Das Original-System bleibt von diesem Pack unberührt. DNS-Sperre und ausgeblendete Seriennummer gelten dort nicht, die Konsole meldet sich also normal bei Nintendo.

## Modchip prüfen und aktualisieren

*Tools* neben *Nyx Settings*, dann *Modchip*, öffnet die modchip_toolbox. Sie zeigt die Firmware des Chips, sichert den Startcode und kann ihn aktualisieren.

Aktualisiere nur bei einem konkreten Problem. Ein Abbruch oder eine Datei für den falschen Chip kann dazu führen, dass die Konsole erst nach dem Öffnen und einem Flash per USB wieder startet.

## Wenn etwas nicht klappt

| Anzeige | Ursache und Lösung |
| --- | --- |
| „NO SD“ trotz Karte | Karte sitzt nicht richtig oder ist nicht FAT32. Neu einstecken, Format prüfen. |
| Meldung, dass `payload.bin` fehlt | Dateien liegen in einem Unterordner. Alles eine Ebene nach oben verschieben. |
| Schwarzer Bildschirm | Power zwölf Sekunden halten, erneut einschalten. Bei leerem Akku zuerst 30 Minuten laden. |
| Startet immer ins Original-System | Beim Einschalten keine Lautstärketaste halten. Sonst greift der Chip nicht, siehe Schritt 1. |
| „CFW-EmuMMC“ startet nicht | *More Configs → CFW-EmuMMC (Kein OC)* versuchen. Kommt eine Meldung zur emuMMC, ist noch keine aktiv: Schritt 5 wiederholen. |

Quelle für das Startverhalten: [switch.hacks.guide](https://switch.hacks.guide/user_guide/modchip/), [modchip_toolbox](https://github.com/DefenderOfHyrule/modchip-toolbox).
