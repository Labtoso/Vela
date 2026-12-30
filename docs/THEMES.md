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
| Original | Alles wieder wie von Nintendo und hekate |

Matrix, Blaupause, Papier, Handheld und Plakat ändern nur hekate. Sie stehen in derselben Liste unter *Nur hekate*. Danach bringt jedes komplette Theme auch hekate wieder in seinen Stil.

| Taste in der App | Wirkung |
| --- | --- |
| Steuerkreuz hoch, runter | Theme |
| L, R | HOME-Menü, hekate und Inhalt ansehen |
| Y oder antippen | Variante des HOME-Menüs: Standard, Ohne Online, Wie in hekate |
| − | Klänge an oder aus |
| A | Einschalten |
| X | Neu starten |

## HOME-Menü

Die Symbole federn und haben beim Drücken eine eigene Bewegung statt der Drehung. Der Sperrbildschirm kommt ohne Neuigkeiten aus. Die Bewegung des Hintergrunds beginnt bei jeder Rückkehr ins HOME-Menü neu und braucht Firmware 20 oder neuer. Auf älteren steht das Bild still.

| Variante | Inhalt |
| --- | --- |
| Standard | Hintergrund treibt langsam als Ganzes, alle Knöpfe |
| Ohne Online | wie Standard, aber ohne eShop, Neuigkeiten, Online, GameShare und virtuelle Spielkarten |
| Wie in hekate | dieselbe Animation wie in hekate, je nach Theme eine halbe bis anderthalb Minuten am Stück (Iris länger), danach steht das Bild bis zur nächsten Rückkehr |

*Wie in hekate* stürzte in 1.9.0 bis 1.9.3 auf Firmware 22.5.0 ab, vermutlich wegen des Speichers. Die neue Fassung braucht etwa ein Drittel davon.

| Bereich | Angepasst |
| --- | --- |
| Startseite, Sperrbildschirm, Alle Programme | ja |
| Einstellungen, Neuigkeiten, Benutzerseite, Benutzerauswahl | ja |
| Klänge des HOME-Menüs | ja, ab Werk aus |
| Controller, Album, eShop, Tastatur | nein, dafür gibt es keinen sicheren Weg |

Vela enthält keine Dateien von Nintendo. Die Dateien für das HOME-Menü entstehen auf der Konsole.

Das Theme Vela schaltet sich nur einmal von allein ein, nach der ersten Installation. Das macht der Dienst *vela-home*: Der erste Start zeigt noch das Menü von Nintendo, im Hintergrund entsteht das Theme, Ultrahand meldet, wenn es bereit ist, und ab dem nächsten Start ist es zu sehen. Danach gilt, was du selbst wählst:

- Ein Theme aus Vela Themes, von Themezer oder gar keines bleibt so, auch nach Updates von Vela.
- Lief beim Firmware-Update ein Theme aus Vela Themes, stellt der Dienst dasselbe für die neue Firmware noch einmal her. Fremde Themes fasst er nicht an.
- In hekate bleiben Hintergrund, Symbole, Startbild und andere Dateien in `bootloader/res`, die du ausgetauscht oder gelöscht hast. Ein Update erneuert nur, was noch zum gewählten Theme gehört. Schaltest du in Vela Themes ein Theme ein, ersetzt es deine Dateien wieder.

Klappt es zweimal nicht, lässt der Dienst es bleiben. Was er getan hat, steht in `config/vela/home/protokoll.txt`.

Stürzt das HOME-Menü oder eine seiner Seiten ab, die Konsole über hekate starten. hekate erkennt den Absturz, schaltet dort das Theme aus und meldet es. War es ein Theme aus Vela Themes, macht der Dienst beim nächsten Start eine einfache Fassung ohne die Zusätze, sichtbar ab dem Start danach.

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
