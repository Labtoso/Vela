# Vela Cheats

Ein eigenes Cheat-Menü mit eigener Datenbank: rund 226.000 Cheats für 4.800 Spiele in 9.100 Spielversionen. Im Spiel Ultrahand öffnen (*ZL + ZR + Steuerkreuz unten*), zu den Overlays wechseln, *Vela Cheats*.

| Taste | Wirkung |
| --- | --- |
| A | Cheat an oder aus |
| X | Cheat anpassen |

- **An und aus:** Beim Ausschalten kommt der ursprüngliche Programmcode zurück, das Spiel muss dafür nicht neu starten. Schreiben zwei Cheats Verschiedenes auf dieselbe Stelle, etwa *480p* und *720p*, geht der ältere aus.
- **Merken:** Eingeschaltete Cheats sind beim nächsten Start des Spiels wieder an. Abschaltbar unter *Einstellungen*.
- **Hängt ein Spiel beim Start:** *L* halten und das Spiel starten, dann lädt es ohne Cheats. Danach *Alle ausschalten*.

## Wirkt er?

Kurz nach dem Einschalten sieht das Menü im Spiel nach und meldet, wenn noch etwas fehlt. *Cheats prüfen* zeigt das für alle eingeschalteten.

| Anzeige | Bedeutung |
| --- | --- |
| wirkt | Der Wert steht im Speicher des Spiels |
| Name einer Taste | Wirkt nur, solange du sie drückst |
| Spielstand laden | Im Hauptmenü gibt es Figur und Inventar noch nicht |
| wartet | Der Cheat wartet auf eine Situation im Spiel, etwa einen Kampf |
| überschrieben | Das Spiel rechnet den Wert laufend neu, der Cheat kommt nicht dagegen an |
| teilweise | Ein Teil der Werte kommt an |

## Anpassen

- **Werte:** Zahlen im Cheat ändern, etwa Geld, Schaden oder Tempo. In Klammern steht bei vielen Cheats, was gerade im Spiel steht. Bei Cheats, die Befehle im Programm ändern, begrenzt der Befehl den höchsten Wert.
- **Taste:** Der Cheat wirkt nur, solange die gewählten Tasten gehalten werden.
- **Auf Original zurück:** nimmt alle Änderungen zurück.
- **Code ansehen:** zeigt den Cheat, wie er gerade läuft.

## Werte suchen

Hilft bei Spielen ohne fertige Cheats.

1. *Genauer Wert* und zum Beispiel das Geld eingeben. Das Spiel hält während der Suche an.
2. Im Spiel etwas ausgeben, dann den neuen Wert suchen. Wiederholen, bis wenige *Fundstellen* übrig sind.
3. Fundstelle öffnen: *Wert ändern* oder *Festhalten*.
4. *Als Cheat speichern* oder *Dauerhaften Weg suchen* macht daraus einen eigenen Cheat, der auch nach einem Neustart gilt. Nicht jeder gefundene Weg übersteht den Neustart, dann einen anderen nehmen.

Leben ist oft eine Kommazahl, dafür *Art der Zahl* umstellen. Für Balken ohne Zahl gibt es *Unbekannter Wert*, danach *Ist kleiner geworden* oder *Ist größer geworden*. Das braucht 1,5 GB freien Platz auf der Karte.

## Grenzen

- Ein Cheat passt immer nur zu genau einer Version eines Spiels. Nach einem Spiel-Update fehlen Cheats oft, bis jemand neue macht.
- Jeder Cheat läuft vor der Veröffentlichung durch die Cheat-Engine von Atmosphère, in einem nachgestellten Spiel. Cheats, denen Teile fehlen, werden ergänzt oder aussortiert. Ob er im Spiel das tut, was sein Name sagt, kann nur das Spiel zeigen.
- Keine Cheats in Online-Spielen. Das verdirbt anderen das Spiel und führt zur Sperre.

## Herkunft

Die Datenbank entsteht jeden Tag neu aus [Switch-Cheats-Database](https://github.com/DevCatSKZ/Switch-Cheats-Database), [switch-cheats-db](https://github.com/HamletDuFromage/switch-cheats-db) mit [NX-60FPS-RES-GFX-Cheats](https://github.com/ChanseyIsTheBest/NX-60FPS-RES-GFX-Cheats) und [SwitchCheats-Function-CN](https://github.com/HNAYZDF/SwitchCheats-Function-CN). Die Rechte an den Codes liegen bei ihren Autoren. `dmntcht` im Menü stammt aus Atmosphère (GPLv2), die Oberfläche baut auf libultrahand von ppkantorski (GPLv2) auf.
