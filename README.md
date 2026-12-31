<p align="center"><img src="assets/preview.png" width="720" alt="Bootlogo"></p>

# Vela

CFW-Pack für die Nintendo Switch 1. Ein Skript lädt alle Bestandteile aus ihren Original-Repos, stellt sie mit eigener Konfiguration zusammen und packt eine fertige ZIP-Datei für die SD-Karte.

**[Neueste Version laden](../../releases/latest)** (`Vela.zip`)

`Vela-Update.zip` musst du nie selbst herunterladen. Die holt sich der Vela-Downloader auf der Konsole.

- Startet CFW nur in der emuMMC. Ohne emuMMC bricht der Start ab, die sysNAND bleibt unberührt.
- *Launch → OFW* startet die originale Firmware über den Bootloader von Nintendo, ohne Atmosphère und ohne etwas von der SD-Karte.
- Seriennummer und Zertifikate sind in der emuMMC ausgeblendet, Nintendo-Server per DNS gesperrt.
- Sphaira ersetzt das Homebrew-Menü.
- Ein täglicher Lauf prüft alle Quellen und veröffentlicht bei Änderungen eine neue Version.

Kein Schutz vor einem Bann ist vollständig. Das Risiko sinkt, verschwindet aber nicht.

## Installation

Von einem anderen Pack: [Umstieg ohne Datenverlust](docs/UMSTIEG.md). Mit Modchip: [Installation mit Modchip, auch per Handy](docs/MODCHIP.md). Kein PC zur Hand? [Installation mit Smartphone oder Tablet](docs/HANDY.md).

Du brauchst eine Switch, die Payloads starten kann (ungepatchte Konsole mit RCM-Jig oder Modchip), und eine SD-Karte ab 128 GB in **FAT32**. exFAT führt bei Homebrew zu Datenverlust.

1. **Kopieren.** `Vela.zip` entpacken und den gesamten Inhalt in das Hauptverzeichnis der SD-Karte legen. `payload.bin` muss direkt im Hauptverzeichnis liegen. Ist dort schon ein anderes Pack, folge zuerst dem [Umstieg](docs/UMSTIEG.md).
2. **Starten.** Mit Modchip startet `payload.bin` von selbst. Ohne Modchip die Konsole in den RCM-Modus bringen und `payload.bin` mit einem Launcher wie TegraRcmGUI senden.
3. **Menü.** Nach dem Bootlogo öffnet sich das Menü von hekate.
4. **Backup anlegen.** Jetzt, vor dem ersten CFW-Start: [Anleitung zum Backup](docs/BACKUP.md).
5. **emuMMC erstellen.** *Tools → Partition SD Card*: beim Schieber *emuMMC (RAW)* die volle Größe wählen. **Das löscht die SD-Karte**, sichere also vorher Backup und Pack auf den PC und kopiere das Pack danach neu. Dann *emuMMC → Create emuMMC → SD Partition* und im selben Menü über *Change emuMMC* aktivieren.
6. **CFW starten.** *Launch → CFW-EmuMMC*. Von selbst startet sie nicht. Wer das möchte, schaltet im Vela-Downloader *Einstellungen → Start der Konsole → Autostart der CFW* ein.
7. **Prüfen.** *Systemeinstellungen → Konsole*: Hinter der Version steht ein **E** für emuMMC. Danach im Album den DNS-Tester starten, alle Nintendo-Adressen müssen als gesperrt erscheinen.

Die Uhrzeit stellst du über das Overlay QuickNTP, weil die Konsole sie nicht mehr bei Nintendo abrufen kann.

## Bedienung

| Aktion | Tasten |
| --- | --- |
| Sphaira öffnen | Album |
| Echtes Album öffnen | R halten + Album |
| Sphaira mit vollem Arbeitsspeicher | R halten + Spiel starten |
| Ultrahand öffnen | ZL + ZR + Steuerkreuz unten, startet bei den Paketen. Steuerkreuz links zeigt *Weitere Pakete* |
| Spiel ohne Mods und Cheats starten | L halten + Spiel starten |
| hekate-Menü | erscheint beim Einschalten, bei aktivem Autostart mit VOL- während des Bootlogos |

Cheats: im Spiel Ultrahand öffnen, zu den Overlays wechseln und *Vela Cheats* wählen. Alles Weitere steht unter [Vela Cheats](docs/CHEATS.md).

## Themes

Sechs bewegte Themes für alles zusammen und fünf weitere nur für hekate. *Vela* ist dabei, die übrigen lädt die App *Vela Themes*, installiert über den Vela-Downloader. Mehr in [docs/THEMES.md](docs/THEMES.md).

## Sounds in Ultrahand

Fünf Soundpacks: *Standard* von Ultrahand, *Klassik*, *Taster*, *Tropfen* und *Kalimba*. Mehr in [docs/SOUNDS.md](docs/SOUNDS.md).

## Menü von hekate

| Knopf | Inhalt |
| --- | --- |
| Launch | CFW-EmuMMC mit Horizon OC, dazu OFW: die originale Firmware ohne jeden Zusatz |
| More Configs | CFW-EmuMMC (Kein OC), dazu Android, Ubuntu und Lakka, sobald sie installiert sind |
| Tools (neben *Nyx Settings*) | Vela Repair, Tegra_Explorer, Lockpick RCM Pro, Modchip, Hardwaretest |

**Boot-Einträge ändern:** *Launch* oder *More Configs* öffnen und oben auf *Edit* tippen. Eintrag antippen, dann:

| Knopf | Wirkung |
| --- | --- |
| Up, Down | Reihenfolge ändern |
| To Launch, To More Configs | in die andere Liste verschieben |
| Delete | Eintrag löschen, nach zwei Rückfragen. Dateien des Systems bleiben auf der Karte |
| Restore Originals | gelöschte Einträge von Vela zurückholen |

Jede Änderung wird sofort gespeichert und bleibt bei Updates erhalten. Ein eingestellter Autostart folgt seinem Eintrag.

## Übertakten

*CFW-EmuMMC* startet mit dem Kern von Horizon OC. **RAM-Übertaktung kann Daten auf NAND und SD-Karte beschädigen.** Lege vorher dein Backup auf den PC und erhöhe Werte in kleinen Schritten.

**Startet die Konsole nicht mehr?** Power zwölf Sekunden halten, einschalten und im Menü *More Configs → CFW-EmuMMC (Kein OC)* wählen. Danach die Werte in Horizon OC senken.

Horizon OC bringt eigene Teile von Atmosphère mit und braucht nach einem großen Firmware-Update oft ein paar Wochen. Der Text jedes Releases nennt die Version, für die es gebaut ist. Bis es passt, startet *CFW-EmuMMC (Kein OC)*. Im Vela-Downloader lässt sich das unter *Einstellungen → Start der Konsole* auch als Autostart wählen.

## Aktualisieren

Auf der Konsole: *Ultrahand → Vela-Downloader → Vela Updater → Vela* lädt das Update. Danach *In hekate fortfahren* antippen und in hekate *Update/Install* starten. Eigene Einstellungen, Spiele und Spielstände bleiben erhalten.

Der [Vela-Downloader](docs/DOWNLOADER.md) installiert auch Apps, Emulatoren und Betriebssysteme, räumt auf und merkt sich deine Einstellungen. Neue Cheats lädt er unter *Vela Updater → Neue Cheats laden*.

Am PC: neue `Vela.zip` über die alten Dateien kopieren. Der Ordner `emuMMC`, Spiele und Spielstände bleiben erhalten.

Vor einem Firmware-Update der emuMMC immer zuerst das Pack aktualisieren. Die Firmware lädt danach *Vela Updater → Switch Firmware*, installiert wird sie mit Daybreak ([Ablauf](docs/DOWNLOADER.md#firmware-aktualisieren)).

## Enthalten

| Bereich | Bestandteile |
| --- | --- |
| Basis | Atmosphère, hekate mit Nyx, Sphaira |
| Payloads | Vela Repair, TegraExplorer, Lockpick RCM Pro, modchip_toolbox, HWTest-RCM |
| Overlays | Ultrahand, Vela Cheats, Status Monitor, EdiZon, Horizon OC, FPSLocker, ReverseNX-RT, Sysmodules, QuickNTP, DNS-MITM Manager |
| Ultrahand-Pakete | Vela-Downloader, RebootNX, Horizon OC (HOC Toolkit), Cool Curves, Alchemist. Alles andere liegt unter *Weitere Pakete* |
| Homebrew | DBI, ftpd, Breeze, JKSV, Themezer, NXThemes Installer, SimpleModDownloader, SimpleModAlchemist, NXGallery, Furmark-NX, DNS-Tester, AIO-Switch-Updater |

sys-clk steckt als Weiterentwicklung in Horizon OC. Beide teilen sich eine Titel-ID und können nicht nebeneinander laufen.

*Vela Repair* ist die angepasste Fassung von [RepairNX](https://git.niklascfw.de/OmniNX/RepairNX) (GPL-2.0), gebaut aus `repair/`.

Signatur-Patches (Sigpatches, sys-patch) sind nicht enthalten.

## Aufbau der SD-Karte

```
SD
├── payload.bin                    Einstieg, startet hekate
├── exosphere.ini                  blendet die Seriennummer aus
├── hbmenu.nro                     Sphaira, von Atmosphère über das Album geöffnet
├── atmosphere/
│   ├── package3                   Atmosphère, mit eigenem Splash
│   ├── reboot_payload.bin         hekate, für den Neustart aus dem System
│   ├── exosphere.bin              von Horizon OC, für CFW-EmuMMC
│   ├── kips/hoc.kip               von Horizon OC, für CFW-EmuMMC
│   ├── config/                    system_settings.ini, override_config.ini
│   ├── hosts/                     emummc.txt, sysmmc.txt
│   ├── exefs_patches/bootlogo/    Logo beim Systemstart
│   └── contents/                  Systemmodule
├── bootloader/
│   ├── hekate_ipl.ini             Einträge unter Launch
│   ├── ini/                       Einträge unter More Configs und Tools
│   ├── nyx.ini                    Farben des Menüs
│   ├── bootlogo.bmp               Bootlogo mit Name und Version
│   ├── payloads/                  Werkzeuge
│   └── res/                       Hintergrund und Icons
├── config/                        Sphaira, Ultrahand, Updater
├── switch/
│   ├── .overlays/
│   ├── .packages/
│   └── …                          Homebrew
└── themes/systemPatches/          Patches für den NXThemes Installer
```

## Selbst bauen

```
pip install -r requirements.txt
python build.py
```

Benötigt Python 3.11 oder neuer. Das Ergebnis liegt in `dist/Vela.zip`. Vorher `nyx/bauen.sh v6.5.6` ausführen, das baut das Menü und den Start der originalen Firmware. Für den Installer und die Seite *Weitere Pakete* zusätzlich `update/bauen.sh` und `ultrahand/bauen.sh v2.6.5` ausführen. Für die App der Themes `themenapp/bauen.sh`. Alle vier brauchen Docker.

| Datei | Zweck |
| --- | --- |
| [`pack.toml`](pack.toml) | Quellen |
| [`sd/`](sd) | alle Konfigurationsdateien, so wie sie auf der Karte landen |
| [`design.py`](design.py) | zeichnet Bootlogo, Splash, Hintergrund und Icons |
| [`build.py`](build.py) | lädt, prüft und packt |
| [`downloader.toml`](downloader.toml) | Angebot des Vela-Downloaders |
| [`nyx/`](nyx) | Änderungen am Menü von hekate (GPL-2.0) und das Skript, das es baut |
| [`themen.py`](themen.py) | Zeichnet die Themes, siehe [docs/THEMES.md](docs/THEMES.md) |
| [`themenapp/`](themenapp) | App *Vela Themes* (GPL-2.0, Grundlage ist der NXThemes Installer von exelix) |
| [`klaenge.py`](klaenge.py) | Baut die Soundpacks aus den Aufnahmen in [`aufnahmen`](aufnahmen), siehe [docs/SOUNDS.md](docs/SOUNDS.md) |
| [`update/`](update) | Installer, der ein geladenes Update aus hekate heraus einspielt (GPL-2.0, Grundlage ist TegraExplorer), mit Prüfung an nachgebauten SD-Karten |
| [`ultrahand/`](ultrahand) | Änderung an Ultrahand für die Seite *Weitere Pakete* (GPL-2.0) |
| [`cheatsupdater/`](cheatsupdater) | Anpassung des Cheats Updaters an heutige Firmware (GPL-3.0), nachladbar über den Vela-Downloader |
| [`mirror.toml`](mirror.toml) | Archive, die für die Konsole umgepackt werden |

Der Build bricht ab, wenn ein Starteintrag keine emuMMC erzwingt, die Seriennummer nicht ausgeblendet wird oder die DNS-Sperre fehlt.

Versionen folgen dem Muster `1.0.0`. Die letzte Stelle zählt jeder Lauf selbst hoch, die ersten beiden stehen als `version` in `pack.toml`.

## Bekannte Grenzen

- Das Logo beim Systemstart ist an die Firmware gebunden. Für eine neue Firmware erscheint das Nintendo-Logo, bis [switch-logo-patcher](https://github.com/friedkeenan/switch-logo-patcher) sie kennt. Das Bootlogo mit Version ist davon unabhängig.
- Themes für das Home-Menü brauchen nach jedem Firmware-Update neue Patches.

Alle Programme gehören ihren Autoren und stehen unter deren Lizenzen. Schriften: Megrim sowie die in [`assets/themes`](assets/themes), alle SIL Open Font License. Die Anordnung des HOME-Menüs in [`assets/home`](assets/home) stammt von Migush und Zhi aus den Themezer Layouts, MPL-2.0. Symbole der Konsole und des Zahnrads: hekate, GPL-2.0. Entpacker im Installer: miniz, MIT.
