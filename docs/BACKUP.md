# Backup vor dem ersten CFW-Start

Das Backup ist der einzige Weg zurück, wenn die NAND beschädigt wird. PRODINFO enthält Schlüssel und Kalibrierung genau dieser Konsole und lässt sich nicht ersetzen. Plane etwa zwei Stunden ein.

**Voraussetzungen:** Akku über 50 % oder Netzteil angeschlossen. Freier Platz auf der SD-Karte: gut 32 GB, bei der OLED gut 64 GB. Reicht der Platz nicht, sichert hekate in Teilen und sagt dir, wann du sie auf den PC verschieben sollst.

## 1. NAND sichern

1. Konsole starten, nach dem Bootlogo erscheint das Menü von hekate.
2. *Tools → Backup eMMC* öffnen.
3. **eMMC BOOT0 & BOOT1** antippen und warten, bis *Finished and verified!* erscheint. Dauert Sekunden.
4. **eMMC RAW GPP** antippen. Dauert je nach Karte 30 bis 90 Minuten, die Prüfung danach noch einmal so lange.

Das Pack stellt die Prüfung auf *Full*: hekate liest alles erneut und vergleicht SHA-256-Prüfsummen. Erscheint ein Fehler, ist das Backup unbrauchbar. Dann SD-Karte tauschen und neu beginnen.

## 2. Schlüssel und PRODINFO sichern

1. Auf der Startseite *Tools* neben *Nyx Settings* öffnen und *Lockpick RCM Pro* starten.
2. **Dump from SysMMC** wählen.
3. Mit *Reboot to hekate* zurück.

Danach liegen `prod.keys` im Ordner `switch` und PRODINFO unter `backup/<Geräte-ID>/`. Ohne diese Schlüssel lässt sich das NAND-Backup am PC nicht öffnen oder reparieren. Gib sie nicht weiter.

## 3. Auf den PC kopieren und prüfen

1. *Tools → USB Tools → SD Card* verbindet die Karte mit dem PC.
2. Den kompletten Ordner `backup` und `switch/prod.keys` kopieren.
3. Kontrollieren:

| Datei | Erwartet |
| --- | --- |
| `BOOT0`, `BOOT1` | je genau 4 MB (4.194.304 Byte) |
| `rawnand.bin` oder `rawnand.bin.00`, `.01`, … | zusammen etwa 29,1 GB, bei der OLED etwa 58,2 GB |
| `prod.keys` | Textdatei, enthält `bis_key_00` bis `bis_key_03` |
| `PRODINFO` | knapp 4 MB |

4. Zum Schluss `rawnand.bin` mit [NxNandManager](https://github.com/eliboa/NxNandManager) öffnen und `prod.keys` laden. Werden die Partitionen als entschlüsselbar angezeigt, passen Backup und Schlüssel zusammen.
5. Eine zweite Kopie auf einem anderen Datenträger ablegen.

Erst jetzt emuMMC erstellen und CFW starten.

## Wiederherstellen

*Tools → Restore eMMC*, zuerst **BOOT0 & BOOT1**, dann **RAW GPP**. Die Dateien müssen wieder in `backup/<eMMC-ID>/restore/` liegen. Spiele nur das Backup dieser einen Konsole ein, ein fremdes macht sie unbrauchbar. Akku vorher vollständig laden.
