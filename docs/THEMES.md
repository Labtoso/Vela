# Themes

In Ultrahand: *Vela-Downloader → Themes*. Ein Theme ändert alles zusammen: hekate, die Startbilder, das HOME-Menü, Ultrahand, Sphaira und das Update-Programm. Nach einem Neustart ist es zu sehen, Updates von Vela behalten es.

| Theme | Was sich bewegt |
| --- | --- |
| Vela | Die Galaxie dreht sich |
| Pulsar | Gebirge aus Linien, sie steigen, sinken und wandern |
| Fjell | Höhenlinien fließen über die Karte |
| Iris | Eine Blende öffnet und schließt sich |
| Mosaik | Fliesen drehen sich |
| Original | Alles wieder wie von Nintendo und hekate |

*hekate-Themes* ändert nur hekate: Matrix, Blaupause, Papier, Handheld und Plakat. Auf derselben Seite geht es zurück zum Theme, zu Vela oder zum Original.

## HOME-Menü

Vela enthält keine Dateien von Nintendo. Die App *Vela Themes* stellt die Dateien für das HOME-Menü auf der Konsole her. Einmal nach der Installation und nach jedem Firmware-Update öffnen, danach wechselt Ultrahand allein.

Der bewegte Hintergrund und die federnden Symbole brauchen Firmware 20 oder neuer. Auf älteren steht das Bild still.

Stürzt das HOME-Menü ab, die Konsole über hekate starten. hekate erkennt den Absturz, schaltet dort das Theme aus und meldet es.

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

`themen.py` zeichnet alles, `bewegung.py` packt die Animationen, `nyx/themen.patch` spielt sie in hekate ab, `themenapp/` ist die App. `python themen.py pulsar` legt die Dateien eines Themes zum Ansehen nach `dist/themes/`.
