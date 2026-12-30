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
| Y | Fassung des HOME-Menüs |
| − | Klänge an oder aus |
| A | Einschalten |
| X | Neu starten |

## HOME-Menü

| Fassung | Was sie macht |
| --- | --- |
| Wie in hekate | Der Hintergrund bewegt sich wie die Startseite von hekate |
| Ohne Online | Dasselbe ohne Nintendo Switch Online, Neuigkeiten, eShop, GameShare und virtuelle Spielkarten |
| Treibend | Das Bild treibt langsam als Ganzes |

Die Bewegung läuft je nach Theme zwischen zwei und siebzehn Minuten am Stück, dann steht das Bild. Sie beginnt bei jeder Rückkehr ins HOME-Menü neu. Der bewegte Hintergrund braucht Firmware 20 oder neuer. Auf älteren steht das Bild still.

| Bereich | Angepasst |
| --- | --- |
| Startseite, Sperrbildschirm, Alle Programme | ja |
| Einstellungen, Neuigkeiten, Benutzerseite, Benutzerauswahl | ja |
| Klänge des HOME-Menüs | ja |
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
