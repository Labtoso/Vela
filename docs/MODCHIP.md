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

1. [`Vela.zip`](../../../releases/latest) laden und entpacken.
2. Den gesamten Inhalt in das **Hauptverzeichnis** der Karte kopieren.
3. Kontrollieren: `payload.bin` liegt direkt auf der Karte, nicht in einem Unterordner.

Ohne PC geht es genauso, siehe [Smartphone und Tablet](HANDY.md). Der Abschnitt über Rekado und RCM entfällt für dich.

## 3. Zum ersten Mal starten

1. Karte bei ausgeschalteter Konsole einlegen.
2. Einschalten. Beim ersten Mal kann der Chip ein paar Sekunden länger brauchen, weil er sich auf die Konsole einstellt.
3. Sobald das Vela-Logo erscheint, **VOL-** drücken. Du landest im Menü von hekate.

Drücke VOL- erst beim Logo. Bei vielen Modchips überspringt eine gehaltene Lautstärketaste beim Einschalten den Chip, dann startet das normale System.

## 4. Backup anlegen

Jetzt, bevor irgendetwas anderes passiert: [Anleitung zum Backup](BACKUP.md).

Hat ein Umbauer den Chip eingebaut, frage ihn nach einem Backup von vor dem Einbau und hebe es zusätzlich auf. Manche Chips schreiben ihren Startcode in BOOT0. Dein eigenes Backup enthält ihn dann mit, das ist in Ordnung.

## 5. emuMMC anlegen

1. *Tools → Partition SD Card*, beim Schieber *emuMMC (RAW)* die volle Größe wählen. **Das löscht die Karte.** Backup und Pack müssen vorher auf einem anderen Gerät liegen.
2. Pack noch einmal auf die Karte kopieren. *Tools → USB Tools → SD Card* verbindet die Konsole dafür direkt mit dem PC.
3. *emuMMC → Create emuMMC → SD Partition*.
4. *emuMMC → Change emuMMC* und die neue Partition auswählen.

## 6. CFW starten

*Launch → emuMMC*. Ab jetzt reicht Einschalten: Chip, Vela-Logo, nach drei Sekunden startet die emuMMC. In den Systemeinstellungen steht hinter der Version ein **E**.

## Original-System starten

Mit gehaltener **VOL+** und **VOL-** einschalten. Viele Modchips überspringen dann den eigenen Start und das Original-System läuft, auch ohne SD-Karte. Welche Tasten gelten, hängt von der Firmware des Chips ab. Geht es bei dir nicht, hilft die Anleitung deines Chips.

Das Original-System bleibt von diesem Pack unberührt. DNS-Sperre und ausgeblendete Seriennummer gelten dort nicht.

## Modchip prüfen und aktualisieren

*Launch → Modchip* öffnet die modchip_toolbox. Sie zeigt die Firmware des Chips, sichert den Startcode und kann ihn aktualisieren.

Aktualisiere nur bei einem konkreten Problem. Ein Abbruch oder eine Datei für den falschen Chip kann dazu führen, dass die Konsole erst nach dem Öffnen und einem Flash per USB wieder startet.

## Wenn etwas nicht klappt

| Anzeige | Ursache und Lösung |
| --- | --- |
| „NO SD“ trotz Karte | Karte sitzt nicht richtig oder ist nicht FAT32. Neu einstecken, Format prüfen. |
| Meldung, dass `payload.bin` fehlt | Dateien liegen in einem Unterordner. Alles eine Ebene nach oben verschieben. |
| Schwarzer Bildschirm | Power zwölf Sekunden halten, erneut einschalten. Bei leerem Akku zuerst 30 Minuten laden. |
| Startet immer ins Original-System | Beim Einschalten keine Lautstärketaste halten. Sonst greift der Chip nicht, siehe Schritt 1. |
| „emuMMC“ startet nicht | Es ist noch keine emuMMC aktiv, Schritt 5 wiederholen. |

Quelle für das Startverhalten: [switch.hacks.guide](https://switch.hacks.guide/user_guide/modchip/), [modchip_toolbox](https://github.com/DefenderOfHyrule/modchip-toolbox).
