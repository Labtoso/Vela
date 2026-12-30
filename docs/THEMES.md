# Themes

Ein Theme ändert alles zusammen: hekate, die Startbilder, das HOME-Menü mit seinen Seiten und Klängen, Ultrahand, Sphaira und das Update-Programm. Nach einem Neustart ist es zu sehen, Updates von Vela behalten es.

Im Pack liegen nur *Vela* und *Original*. Alles Weitere steckt in der App *Vela Themes*:

1. In Ultrahand *Vela-Downloader → Vela-Themes installieren* antippen.
2. *Vela Themes* über Sphaira oder das Homebrew-Menü starten.
3. Theme wählen und A drücken. Die App lädt nur dieses eine und bereitet nur dieses vor.

| Theme | Was sich bewegt |
| --- | --- |
| Vela | Die Galaxie dreht sich |
| Pulsar | Gebirge aus Linien, sie steigen, sinken und wandern |
| Fjell | Höhenlinien fließen über die Karte |
| Iris | Eine Blende öffnet und schließt sich |
| Mosaik | Fliesen drehen sich |
| Original | Alles wieder wie von Nintendo und hekate |

Matrix, Blaupause, Papier, Handheld und Plakat ändern nur hekate. Sie stehen in derselben Liste unter *Nur hekate*. Danach bringt jedes komplette Theme auch hekate wieder in seinen Stil.

| Taste in der App | Wirkung |
| --- | --- |
| Steuerkreuz hoch, runter | Theme |
| L, R | HOME-Menü, hekate und Inhalt ansehen |
| − | Klänge an oder aus |
| A | Einschalten |
| X | Neu starten |

## HOME-Menü

Der Hintergrund treibt langsam als Ganzes, die Symbole federn. Die Bewegung beginnt bei jeder Rückkehr ins HOME-Menü neu und braucht Firmware 20 oder neuer. Auf älteren steht das Bild still.

Die Fassungen *Wie in hekate* und *Ohne Online* aus 1.9.0 bis 1.9.3 sind vorerst draußen: Damit stürzte das HOME-Menü auf Firmware 22.5.0 beim Start ab.

| Bereich | Angepasst |
| --- | --- |
| Startseite, Sperrbildschirm, Alle Programme | ja |
| Einstellungen, Neuigkeiten, Benutzerseite, Benutzerauswahl | ja |
| Klänge des HOME-Menüs | ja, ab Werk aus |
| Controller, Album, eShop, Tastatur | nein, dafür gibt es keinen sicheren Weg |

Vela enthält keine Dateien von Nintendo. Die Dateien für das HOME-Menü entstehen auf der Konsole.

Nach der Installation und nach jedem Firmware-Update macht das der Dienst *vela-home* von allein: Der erste Start zeigt noch das Menü von Nintendo. Im Hintergrund entsteht dabei das Theme, Ultrahand meldet, wenn es bereit ist, und ab dem nächsten Start ist es zu sehen. Er nimmt das zuletzt gewählte Theme. Bei *Original* macht er nichts, ein schon vorhandenes Theme fasst er nicht an. Klappt es zweimal nicht, lässt er es bleiben. Was er getan hat, steht in `config/vela/home/protokoll.txt`. Mit der App geht es jederzeit auch von Hand.

Stürzt das HOME-Menü oder eine seiner Seiten ab, die Konsole über hekate starten. hekate erkennt den Absturz, schaltet dort das Theme aus und meldet es.

## hekate mit Joy-Con

Der gewählte Knopf bekommt die Farbe des Themes, sie wandert beim Drücken mit. Wie das je Theme aussieht, steht unter `[select]` in `theme.ini`.

| Taste | Wirkung |
| --- | --- |
| Steuerkreuz, linker Stick | zum nächsten Knopf |
| A | drücken |
| B | zurück |
| L, R | Reiter wechseln |
| rechter Stick | freier Zeiger |
| − und + zusammen | Konsole im Hintergrund |

## Aufbau

`themen.py` zeichnet alles, `bewegung.py` packt die Animationen, `nyx/themen.patch` spielt sie in hekate ab, `leben.py` beschreibt den Hintergrund des HOME-Menüs, `menue.py` seine Seiten, `themenapp/` ist die App, `themenapp/dienst` der Dienst. `build.py` packt jedes Theme als `Theme-<Name>.zip`. Ändert sich ein Theme, `STAND` in `themen.py` erhöhen, dann lädt die App es neu. `python themen.py pulsar` legt die Dateien eines Themes zum Ansehen nach `dist/themes/`.
