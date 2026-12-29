# Von einem anderen Pack zu Vela wechseln

Spiele, Updates, Spielstände, Benutzer und Einstellungen bleiben erhalten. Gelöscht wird nichts, die alten Ordner werden nur umbenannt.

## Was wo liegt

| Inhalt | Ort | Beim Wechsel |
| --- | --- | --- |
| Spielstände, Benutzer, Einstellungen | emuMMC (eigene Partition oder Ordner `emuMMC`) | nicht anfassen |
| Installierte Spiele, Updates, DLC | Ordner `Nintendo` oder `emuMMC/…/Nintendo` | nicht anfassen |
| Zuordnung der emuMMC | `emuMMC/emummc.ini` | nicht anfassen |
| Altes Pack | `atmosphere`, `bootloader`, `config`, `switch` | umbenennen |

**Nicht neu partitionieren, keine neue emuMMC erstellen, die Karte nicht formatieren.** Nur dabei gehen Daten verloren. Die Schritte 4 und 5 der normalen Installation entfallen, wenn du Backup und emuMMC schon hast.

## Ablauf

1. **Sichern.** Mit JKSV wichtige Spielstände exportieren und die SD-Karte auf einen PC kopieren.
2. **Karte verbinden.** In hekate *Tools → USB Tools → SD Card* oder Kartenleser.
3. **Ordner `altes-pack` anlegen** und `atmosphere`, `bootloader`, `config` und `switch` hineinschieben. `emuMMC`, `Nintendo` und `backup` bleiben, wo sie sind.
4. **Vela kopieren.** Den Inhalt von `Vela.zip` in das Hauptverzeichnis der Karte legen und vorhandene Dateien ersetzen.
5. **Eigenes zurückholen**, falls vorhanden:

| Aus `altes-pack` | Inhalt |
| --- | --- |
| `switch/JKSV`, `switch/Checkpoint`, `switch/DBI/saves` | exportierte Spielstände |
| `switch/prod.keys` | Schlüssel |
| `atmosphere/contents/<Spiel-ID>` | Mods und Cheats eines Spiels, die ID beginnt mit `01` und gehört nicht zu `0100000000000…` |

6. **Starten** über *Launch → CFW emuMMC*. Läuft alles, kannst du `altes-pack` irgendwann entfernen. Zurück zum alten Pack geht es, indem du die Ordner wieder tauschst.

Nicht zurückholen: Systemmodule und Themes des alten Packs. Ein altes Theme liegt in `atmosphere/contents/0100000000001000`, installiere es lieber im NXThemes Installer neu.

## Ohne PC von OmniNX

Liegt Vela schon über OmniNX, entfernt *Vela-Downloader → rechte Seite → OmniNX entfernen* die Reste. Zur Wahl stehen alles, nur die Pack-Dateien, nur die Apps oder die Signatur-Patches. Spiele, Spielstände, emuMMC, Mods und Cheats bleiben erhalten.

## Gut zu wissen

- Vela enthält keine Signatur-Patches. Titel, die sie brauchen, bleiben installiert, starten aber nicht. Dazu gehören auch Homebrew-Verknüpfungen auf dem Home-Bildschirm.
- Die Firmware der emuMMC bleibt, wie sie ist. Ist sie neuer als die vom Pack unterstützte Version, zuerst auf ein neues Vela warten.
- Zeigt hekate keine emuMMC an, unter *emuMMC → Change emuMMC* die vorhandene auswählen. Nicht neu erstellen.
