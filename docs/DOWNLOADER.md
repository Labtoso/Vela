# Vela-Downloader

Aktualisiert das Pack und installiert Apps, Emulatoren und Betriebssysteme direkt auf der Konsole. Er steht in Ultrahand ganz oben. Auch Programme aus dem Pack stehen in den Listen und lassen sich dort neu laden, falls eines fehlt.

Ultrahand zeigt auf der ersten Seite fünf Pakete. Alle anderen installierten Pakete liegen eine Seite weiter links unter *Weitere Pakete* (Steuerkreuz links). Mit X wird ein Paket zum Favoriten und steht dann auf der ersten Seite.

**Öffnen:** Ultrahand mit ZL + ZR + Steuerkreuz unten, *Vela-Downloader*.

Die Konsole braucht WLAN. Die Listen lädt der Downloader frisch, sobald du sie antippst. Während eines Downloads nicht in den Standby wechseln.

| Menü | Inhalt |
| --- | --- |
| Vela Updater | Pack und Firmware aktualisieren, neue Cheats laden, Änderungen lesen. Rechts: *Erweitert* mit Downloader-Update und Firmware-Archiv |
| Apps | Homebrew, dazu *Weitere Apps* |
| Systeme & Payloads | Payloads, Android, Linux, verlorene Starteinträge, weitere Systeme |
| Emulatoren | RetroArch, Lakka und andere, dazu *Spiele* |
| System Module | Erweiterungen, die mit der Konsole starten |
| Overlays | Zusätze für Ultrahand |

## Pack aktualisieren

1. *Vela Updater → Vela* antippen. Ultrahand lädt das Update nur, am System ändert sich noch nichts.
2. *In hekate fortfahren* antippen. Der Punkt erscheint, sobald alles geladen ist.
3. hekate öffnet gleich das Startmenü. Dort *Update/Install* starten.
4. Im Installer *Installieren* wählen: A-Taste, Power oder antippen. Danach geht es von selbst in hekate weiter.

Der Installer prüft zuerst, ob der Download vollständig ist. Geht mittendrin der Strom aus, startest du *Update/Install* einfach noch einmal. Danach verschwindet der Eintrag wieder.

Spiele, Spielstände, emuMMC und selbst installierte Apps bleiben unberührt. Eigene Einstellungen von Ultrahand, Sphaira, hekate-Menü und Tastenbelegung (`override_config.ini`) bleiben ebenfalls. Ersetzt werden die Starteinträge, die Schutz-Einstellungen und der Kern von Horizon OC. Eigene RAM-Werte danach neu setzen.

Vorher laufende Spiele schließen.

Die Datei `Vela-Update.zip` auf der Release-Seite ist nur für den Downloader da. Von Hand brauchst du sie nie, zum Installieren gibt es `Vela.zip`.

## Vela oder Stock

*Vela-Downloader*, rechte Seite, *Einstellungen → Vela oder Stock*. Die Konsole startet neu, der Installer stellt alles um und öffnet hekate.

| | In Stock |
| --- | --- |
| hekate | Farben, Startbild, Symbole und Einstellungen ab Werk. *Launch* startet ohne Übertaktung, *CFW-EmuMMC (OC)* steht unter *More Configs* |
| Atmosphère | Startlogos, HOME-Menü und Einstellungen ab Werk, das Album öffnet das normale Homebrew-Menü |
| Ultrahand | Aussehen, Klänge und Anordnung ab Werk |
| Funktionen | Tools, Overlays, Pakete, Cheats, Apps und Module bleiben. Nur die App *Vela Themes* pausiert |
| Updates | wie gewohnt über den *Vela Updater*. Stock bleibt Stock, Vela wird im Hintergrund mit erneuert |

Vela und Stock merken sich ihre Einstellungen getrennt, auch die Nyx Settings und Boot-Einträge. Updates ändern daran in Stock nichts.

*Schutz vor Nintendo* ist auch in Stock an: Nintendo-Server gesperrt, Seriennummer im emuMMC ausgeblendet. Der Schalter auf derselben Seite schaltet beides aus, dann ist auch das wie bei Atmosphère ab Werk. Damit online zu gehen kann zum Bann führen.

Technik: `config/vela/stock.txt` nennt jede Datei, die sich unterscheidet, `update/quelle/modus.c` tauscht sie.

## Firmware aktualisieren

Das aktualisiert nur das emuMMC, das Original-System bleibt unverändert.

1. Zuerst das Pack aktualisieren, siehe oben.
2. *Vela Updater → Switch Firmware* antippen. Das sind rund 350 MB, frei sein sollte 1 GB.
3. In Sphaira **Daybreak** öffnen, *Install* wählen und den Ordner `Vela-Firmware` nehmen.
4. *Continue*, dann **Preserve settings**. *Reset to factory settings* löscht Spiele und Spielstände.
5. *Install (FAT32 + exFAT)*, *Continue*, am Ende *Reboot*.
6. Danach lässt sich der Ordner unter *Mehr → Speicher freigeben → Firmware-Dateien* löschen.

Angeboten wird nur, was Atmosphère im Pack kennt. Ältere Versionen liegen unter *Erweitert → Firmware Archiv*. Ein Wechsel nach unten kann das emuMMC unbrauchbar machen, vorher sichern. Startet die CFW nach dem Update nicht, in hekate *More Configs → CFW-EmuMMC (Kein OC)* nehmen.

## Wenn ein Download nicht klappt

1. *Hilfe → Verbindung prüfen*. Kommt keine Verbindung zustande, in den Systemeinstellungen das WLAN testen.
2. *Hilfe → Uhrzeit stellen*. Eine falsche Uhrzeit verhindert sichere Verbindungen.
3. *Mehr → Speicher freigeben → Reste von Downloads* und freien Platz auf der SD-Karte prüfen.

## Aufräumen und Einstellungen

Die rechte Seite (*Mehr*) erreichst du mit dem Steuerkreuz nach rechts.

| Menü | Optionen |
| --- | --- |
| OmniNX entfernen | Alles, nur Pack-Dateien, nur Apps, Signatur-Patches |
| Speicher freigeben | Absturzberichte, Reste von Downloads, Firmware-Dateien |
| Installationsdateien löschen → Linux | Armada OS, Fedora und Ubuntu, auch halbe Downloads. Ein installiertes Linux bleibt. |
| Installationsdateien löschen → Android | LineageOS und crDroid samt ZIP-Dateien in `switchroot/install`. Ein installiertes Android bleibt. |
| Theme | ausschalten, einschalten |
| Start der Konsole | Autostart der CFW (ab Werk aus), Autostart ohne Übertaktung |
| Ultrahand | öffnet bei Pakete, Verborgene zeigen, Vibration bei Touch und Tasten |
| System | USB 3.0, Cheats beim Spielstart an |

Einstellungen gelten nach einem Neustart und überstehen Updates.

## Themes und Firmware-Updates

Ein Theme ist an die Firmware gebunden. Nach einem **Firmware-Update** kann das alte Theme das Home-Menü abstürzen lassen. Deshalb enthält das Pack die Firmware-Prüfung von NXThemes: Passt das Theme beim Start nicht mehr zur Firmware, wird es vor dem Home-Menü abgeschaltet und aufgehoben. Installiere es danach im NXThemes Installer oder über Themezer neu. Automatisch zurück kommt es dort nicht, weil es für die neue Firmware neu erzeugt werden muss.

Unter *Mehr → Theme* lässt es sich auch von Hand aus- und einschalten.

## Spiele

DevilutionX und fheroes2 sind nur die Programme. Die Spieldateien brauchst du aus deiner eigenen Kopie von Diablo und Heroes of Might and Magic II. Unter *Apps* gibt es außerdem den Homebrew App Store mit vielen weiteren Programmen.

## Emulatoren

RetroArch und andere große Programme brauchen den vollen Arbeitsspeicher: **R halten** und ein Spiel starten, dann das Programm in Sphaira öffnen. Spiele sind nicht enthalten.

## Betriebssysteme

Der Downloader legt nur die Installationsdateien ab. Die Partition und das Schreiben übernimmt hekate.

**Beim Anlegen einer neuen Partition löscht hekate die SD-Karte.** Vorher die ganze Karte sichern, bei einer emuMMC-Partition auch *Tools → Backup eMMC → SD emuMMC Raw Partition*. Sonst sind Spiele und Spielstände der emuMMC weg.

### Android (LineageOS)

*Tablet* ist die normale Oberfläche mit Touch, *TV* die für Fernseher und Controller.

1. In hekate *Tools → Partition SD Card*, für Android mindestens 10 GB, besser 32 GB. Als Typ *Dynamic: Android 13+*. Danach die gesicherten Dateien zurückkopieren.
2. Im Vela-Downloader *Systeme & Payloads → Android* laden.
3. In hekate *Tools → Partition SD Card → Flash Android*. Die Frage nach dem Neustart in das Recovery ablehnen.
4. *Nyx Settings → Dump Joy-Con BT*.
5. *More Configs*, **VOL+ halten** und *Android LineageOS* wählen, bis das Recovery startet.
6. *Factory reset → Format data*, dann *Apply update* und auf der SD-Karte `switchroot/install/lineage-….zip` auswählen.
7. Neu starten.

### Ubuntu und Fedora

1. In hekate *Tools → Partition SD Card*, für Linux mindestens 16 GB. Auf dem normalen Teil der Karte müssen mindestens 12 GB frei bleiben.
2. Im Vela-Downloader *Systeme & Payloads → Linux* öffnen und das System laden. Das sind über 2 GB in mehreren Teilen.
3. In hekate *Tools → Partition SD Card → Flash Linux*, danach *Nyx Settings → Dump Joy-Con BT*.
4. Start über *More Configs*.

### Armada OS

[Armada](https://github.com/ETCHDEV/armada) ist ein Linux nach dem Vorbild des Steam Deck, mit Steam und KDE-Desktop. Die Portierung für die Switch ist inoffiziell und **nur auf der OLED getestet**. Sie läuft langsam, viele Windows-Spiele starten nicht, der Standby schaltet nur den Bildschirm aus und am Fernseher gibt es kein Bild.

1. SD-Karte samt emuMMC am PC sichern. Das Aufteilen löscht alles.
2. In hekate *Tools → Partition SD Card*: für Linux mindestens 32 GB. Auf dem normalen Teil müssen für den Download 21 GB frei bleiben, dazu kommt der Platz für das emuMMC. Praktisch heißt das eine Karte ab 128 GB.
3. Die Sicherung zurückkopieren und die CFW starten.
4. Im Vela-Downloader *Systeme & Payloads → Linux → Armada OS*. Das sind rund 20 GB. Ladekabel anschließen und den Standby ausschalten. Ein Klick lädt alles. Bricht es ab, denselben Eintrag nochmal antippen: Fertige Teile bleiben, es geht beim ersten fehlenden weiter.
5. In hekate *Tools → Partition SD Card → Flash Linux*, danach *Dump Joy-Con BT*.
6. *More Configs → Armada*. Der erste Start dauert 5 bis 10 Minuten.

### Lakka

Braucht keine eigene Partition. Laden, in hekate *Nyx Settings → Dump Joy-Con BT*, dann *More Configs → Lakka-Switch*.

## Herkunft der Dateien

Apps kommen aus dem jeweils neuesten Release ihres eigenen Repos, Android direkt von LineageOS und crDroid, die Firmware aus [NX_Firmware](https://github.com/THZoria/NX_Firmware). RetroArch, mGBA, Lakka, Fedora und Ubuntu gibt es nur als 7z, das die Konsole nicht entpacken kann. [`mirror.py`](../mirror.py) packt sie unverändert in ZIPs um und legt sie im Release [lager](../../../releases/tag/lager) ab. Welche Einträge erscheinen, steht in [`downloader.toml`](../downloader.toml).
