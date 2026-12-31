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
| Switch 2 | Ruhig und grau wie die Switch 2, mit bunten Symbolen. In hekate lösen sich die Controller und rasten wieder ein |
| Krokus | Eine Blüte in Lila öffnet und schließt sich |
| Samt | Ein violetter Vorhang schwingt |
| Flut | Wellen in Jadegrün laufen gegeneinander |
| Vinyl | Eine Schallplatte dreht sich |
| Mobile | Bunte Scheiben drehen sich an ihren Fäden |
| Original | Alles wieder wie von Nintendo und hekate |

Matrix, Blaupause, Papier, Handheld und Plakat ändern nur hekate. Sie stehen in derselben Liste unter *Nur hekate*. Danach bringt jedes komplette Theme auch hekate wieder in seinen Stil.

| Taste in der App | Wirkung |
| --- | --- |
| Steuerkreuz hoch, runter | Theme |
| L, R | HOME-Menü, hekate und Inhalt ansehen |
| Y | HOME-Menü *Statisch* oder *Animiert (experimentell)*, die App merkt sich die Wahl je Theme |
| + | *Alle Symbole* oder *Ohne Online* |
| − | Klänge an oder aus |
| A | Einschalten |
| X | Neu starten |

## HOME-Menü

Die Symbole federn und haben beim Drücken eine eigene Bewegung statt der Drehung. Der Sperrbildschirm kommt ohne Neuigkeiten aus. Die Bewegung des Hintergrunds beginnt bei jeder Rückkehr ins HOME-Menü neu und braucht Firmware 20 oder neuer. Auf älteren steht das Bild still.

| Schalter | Wirkung |
| --- | --- |
| Statisch | Hintergrund treibt nur leicht als Ganzes, so ist es ab Werk |
| Animiert (experimentell) | dieselbe Animation wie in hekate |
| Alle Symbole, Ohne Online | mit oder ohne eShop, Neuigkeiten, Online, GameShare und virtuelle Spielkarten, geht mit beidem |

*Animiert* wiederholt sich 64000 Bilder lang ohne Pause, bei 60 Bildern je Sekunde sind das knapp 18 Minuten. Mehr fasst das Format nicht, danach steht das Bild. Jede Rückkehr ins HOME-Menü beginnt die Animation neu. Eine echte Endlosschleife geht nicht: Mit dem Merkmal dafür startet die Konsole laut [Themezer](https://layoutdocs.themezer.net/guide/7-animations/going-further/) nicht mehr richtig. Bis 1.9.12 und in 1.9.16 stürzte *Animiert* auf Firmware 22.5.0 beim Aufbau des Menüs ab, die Berichte sprechen für vollen Speicher. Deshalb gibt es höchstens 30 bewegte Flächen, die fünf Animationsdateien teilen sich ihre Stützstellen, und Bogen und Bewegungen belegen zusammen höchstens 600 KB. *Statisch* belegt rund 680 KB. Die Animation ist dort etwas einfacher als in hekate.

| Bereich | Angepasst |
| --- | --- |
| Startseite, Sperrbildschirm, Alle Programme | ja |
| Einstellungen, Neuigkeiten, Benutzerseite, Benutzerauswahl | ja |
| Klänge des HOME-Menüs | ja, ab Werk aus |
| Rückfragen wie „Software beenden?“ | ja |
| Controller | ja, seit 1.9.19, auf Firmware 22.5.0 noch zu bestätigen |
| Album, eShop, Tastatur | nein. Im Album startet das Homebrew-Menü, die Tastatur gehört auch zu den Spielen |

Vela enthält keine Dateien von Nintendo. Die Dateien für das HOME-Menü entstehen auf der Konsole.

Das Theme Vela schaltet sich nur einmal von allein ein, nach der ersten Installation. Das macht der Dienst *vela-home*: Der erste Start zeigt noch das Menü von Nintendo, im Hintergrund entsteht das Theme, Ultrahand meldet, wenn es bereit ist, und ab dem nächsten Start ist es zu sehen. Danach gilt, was du selbst wählst:

- Ein Theme aus Vela Themes, von Themezer oder gar keines bleibt so, auch nach Updates von Vela.
- Lief beim Firmware-Update ein Theme aus Vela Themes, stellt der Dienst dasselbe für die neue Firmware noch einmal her. Fremde Themes fasst er nicht an.
- In hekate bleiben Hintergrund, Symbole, Startbild und andere Dateien in `bootloader/res`, die du ausgetauscht oder gelöscht hast. Ein Update erneuert nur, was noch zum gewählten Theme gehört. Schaltest du in Vela Themes ein Theme ein, ersetzt es deine Dateien wieder.

Die Controller-Seite ist ein eigenes Programm. Welche Dateien die App darin gefunden und geändert hat, steht in `config/vela/home/seiten.txt`.

Klappt es zweimal nicht, lässt der Dienst es bleiben. Was er getan hat, steht in `config/vela/home/protokoll.txt`.

Stürzt das HOME-Menü oder eine seiner Seiten ab, die Konsole über hekate starten. hekate erkennt den Absturz, schaltet dort das Theme aus und meldet es. War es ein Theme aus Vela Themes, macht der Dienst beim nächsten Start aus *Animiert* die Fassung *Statisch*, war es die schon, eine einfache ohne die Zusätze. Sichtbar ist sie ab dem Start danach. Vela Themes zeigt beim nächsten Öffnen das Wichtigste aus dem Absturzbericht, ein Foto davon hilft bei der Suche nach der Ursache.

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
