# Installation mit Smartphone oder Tablet

Du brauchst keinen PC. Ein Android-Gerät kann alles, ein iPhone oder iPad nur die Dateien kopieren.

| Schritt | Android | iPhone / iPad |
| --- | --- | --- |
| Pack laden und auf die SD kopieren | ja | ja |
| Payload senden (Konsole ohne Modchip) | ja, mit Rekado | nur mit Jailbreak oder TrollStore |
| Konsole mit Modchip starten | kein Handy nötig | kein Handy nötig |
| NAND-Backup auslagern | ja, bei genug Speicher | besser auf eine externe SSD |

**Material**

- USB-Kartenleser für microSD, passend zum Anschluss deines Geräts (USB-C oder Lightning)
- microSD ab 128 GB, FAT32
- Ohne Modchip zusätzlich: RCM-Jig und ein USB-**Datenkabel** zur Switch. Rekado empfiehlt USB-A auf USB-C mit OTG-Adapter.

## 1. SD-Karte vorbereiten

Handys formatieren große Karten oft als exFAT. Das ist für dieses Pack ungeeignet. Am sichersten formatiert hekate die Karte selbst, das passiert beim Anlegen der emuMMC (Schritt 5). Für den ersten Start genügt jede Karte, die in FAT32 vorliegt. Zeigt dein Handy exFAT an, formatiere sie einmal auf einem Gerät, das FAT32 schreiben kann.

## 2. Pack kopieren

**Android**

1. [`Vela.zip`](../../../releases/latest) im Browser laden.
2. Kartenleser mit SD-Karte anstecken.
3. Einen Dateimanager öffnen, der ZIP-Dateien entpackt und versteckte Ordner anzeigt, zum Beispiel ZArchiver. Zugriff auf den USB-Speicher erlauben.
4. `Vela.zip` direkt in das **Hauptverzeichnis** der SD-Karte entpacken.

**iPhone / iPad**

1. [`Vela.zip`](../../../releases/latest) in Safari laden.
2. In der App *Dateien* die ZIP antippen. Sie wird in einen Ordner `Vela` entpackt.
3. Kartenleser anstecken. Die Karte erscheint unter *Speicherorte*.
4. Ordner `Vela` öffnen, alles auswählen und in das Hauptverzeichnis der Karte kopieren. Den Ordner `switch` immer als Ganzes kopieren, denn darin liegen versteckte Ordner, die iOS nicht anzeigt.

**Kontrolle:** `payload.bin`, `hbmenu.nro` und die Ordner `atmosphere`, `bootloader`, `config`, `switch` liegen direkt auf der Karte, nicht in einem Unterordner. Danach die Karte in den Einstellungen auswerfen und erst dann abziehen.

## 3. Switch starten

**Mit Modchip:** Karte einlegen und einschalten. Der ganze Weg mit Modchip und Handy steht in der [Modchip-Anleitung](MODCHIP.md).

**Ohne Modchip, mit Android:**

1. [Rekado](https://github.com/MenosGrante/Rekado/releases) installieren. Root ist nicht nötig.
2. `payload.bin` aus dem Pack auf das Handy kopieren und in Rekado unter *Payloads* mit **+** hinzufügen.
3. Switch ausschalten, Jig in die rechte Schiene stecken, **VOL+** halten und **Power** drücken. Der Bildschirm bleibt schwarz.
4. Handy und Switch verbinden, USB-Zugriff erlauben und `payload.bin` auswählen.

Passiert nichts: OTG in den Android-Einstellungen einschalten, anderes Kabel versuchen und Rekado neu öffnen. Manche älteren Geräte mit USB-2.0-Controller funktionieren nicht.

**Ohne Modchip, mit iPhone oder iPad:** Das geht nur mit [NXBoot](https://mologie.github.io/nxboot/) auf Geräten mit Jailbreak oder TrollStore. Sonst brauchst du für diesen Schritt ein Android-Gerät, einen PC oder einen RCM-Dongle.

## 4. Backup anlegen

Während des Bootlogos **VOL-** drücken und der [Backup-Anleitung](BACKUP.md) folgen. Zum Auslagern die Switch in hekate unter *Tools → USB Tools → SD Card* mit dem Handy verbinden oder die Karte in den Kartenleser stecken.

Das Backup ist gut 32 GB groß, bei der OLED gut 64 GB. Prüfe vorher den freien Speicher. Die Kontrolle mit NxNandManager braucht einen Windows-PC. Hole sie nach, sobald du Zugriff auf einen hast.

## 5. emuMMC anlegen und CFW starten

Weiter mit Schritt 5 der [Installation](../README.md#installation). Beim Partitionieren wird die Karte gelöscht. Sichere vorher den Ordner `backup` und kopiere das Pack danach noch einmal wie in Schritt 2.

## Aktualisieren

Auf der Konsole über den [Vela-Downloader](DOWNLOADER.md). Dafür brauchst du weder Handy noch Kartenleser.
