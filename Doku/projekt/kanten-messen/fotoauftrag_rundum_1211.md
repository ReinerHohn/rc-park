# Fotoauftrag Schwabentor rundum (11.12.2026, Planschritt S04)
← [kanten-messen](../kanten-messen.md) · Vorlauf: [finder_fuss_koerper_1210](finder_fuss_koerper_1210.md) (S04 bis S04e, Zweig `worktree-agent-a7c12fba403f50660`), S04d `licht_nacht_s04d_1210.md` (gleicher Zweig)

Maschinenlesbar: `modelle/schwabentor-1122/fotoauftrag_rundum_1211.json` (Format wie `tools/foto_auftrag.py` 'auftraege').
Karte: `modelle/schwabentor-1122/fotoauftrag_rundum_1211.png` (Norden oben, rot = A, hohl blau = C).
Zielräume mit Quellen: `modelle/schwabentor-1122/fotoauftrag_ziele_1211.json`. Werkzeug: `tools/foto_auftrag_ziele.py`, Test `tools/test_foto_auftrag_ziele.py`.

## Kurz vorweg (aus den Daten, nicht geraten)
- Gezählt wurden alle 1265 Kameraposen des Laufs `kurz_20261210_230349`, davon 953 zugelassen (SfM gut oder kanten_gut). Je Zielraum zählen nur Kameras, die ihn frei sehen (Sichttest gegen das Modell), nicht streifend (höchstens 75 Grad zur Wandnormale).
- Geometrisch sind ALLE 19 geprüften Zielräume gut belegt: 68 bis 219 zugelassene Kameras je Raum, 14 bis 95 verschiedene Standpunkte, Blickfächer 55 bis 150 Grad, beste Auflösung 1 bis 10 mm je Pixel.
- Echte Fotolücken gibt es nur dort, wo eine Messung gezeigt hat, dass die vorhandenen Fotos den Abgleich nicht tragen: am Brunnen (Ort 8) und am Nordost-Fuß (Ort 2). Nur diese beiden sind Pflicht (A).
- Durchfahrt innen, Dachfuß von unten, Ostwand, Ecken und die Treppenturm-Kehle brauchen laut Daten KEINE neuen Fotos. Die Flecken dort sieht der Finder nur in 3 bis 13 Fotos, weil er mit einem festen Satz von 160 Fotos misst (Klasse MM75). Das ist ein Werkzeugbefund, kein Fotobedarf (siehe unten).

## Vor dem Losgehen (2 Minuten)
- Handy: Hauptkamera, Stufe 1x, KEIN Zoom. Die Stufen 35/50/72 mm sind beim nubia nur digitaler Ausschnitt; lieber näher herangehen.
- HDR, KI-Szene, Nachtmodus, Beauty, Filter: AUS. Wasserzeichen AUS. Standort (GPS) AN.
- Ein Testfoto machen und in den Bilddetails prüfen, ob ein Ort gespeichert ist.
- Später die Originale per Kabel übertragen, nicht per Messenger (der löscht das GPS).

## Licht und Wetter
- Am besten bei bedecktem Himmel (diffuses Licht), tagsüber etwa 10 bis 15 Uhr.
- Keine pralle Sonne und kein Streiflicht: harte Schatten erzeugen zusätzliche Kanten, die sich zwischen den Fotos nicht wiederholen. Am Brunnen ist genau das schon das Problem (S04b).
- Kein Nachtdreh: S04d hat gemessen, dass gleichmäßiges Licht allein am Brunnen nur +0,05 bringt (0,28 auf 0,33). Ein Mehrlicht-Verfahren ist nicht belegt.
- Möglichst trockener Stein. ANNAHME: nasser Sandstein glänzt und macht Spiegelkanten.
- Dezember ist günstig: Die Bäume vor der Südseite sind kahl. In den bisherigen Fotos verdecken Bäume den Brunnen in 10 bis 13 Bildern.

## Sicherheit
- Durch die Tordurchfahrt fährt die Straßenbahn. Nie auf Gleis oder Fahrbahn stehen und nie in der Durchfahrt stehen bleiben.
- Alle Standpunkte liegen auf Gehweg oder Platz. Liegt ein GPS-Punkt doch auf der Fahrbahn: zum nächsten Gehwegrand gehen und die Blickrichtung beibehalten.
- Handy-GPS streut in der Altstadt 5 bis 10 m. Maßgeblich sind die Beschreibung und die Blickrichtung, nicht der Punkt auf den Meter.

## So wird jede Serie fotografiert
- Am Standpunkt das Ziel in die Bildmitte nehmen. Dann nach JEDEM Foto um den angegebenen Schritt seitlich gehen (parallel zum Ziel) und das Ziel wieder in die Mitte nehmen.
- Nicht auf der Stelle drehen: Erst der Seitenschritt erzeugt Tiefe (Parallaxe).
- Der Schritt ist so berechnet, dass sich Nachbarbilder zu mindestens 60 % überlappen und der Blickwinkel je Schritt höchstens 15 Grad wechselt.
- Format: Hochformat, mit Turmwand darüber und Pflaster darunter im Bild. Diese Ränder braucht der Rechner, um das Foto ins vorhandene Netz einzuordnen.
- Wenn möglich ohne Personen, Fahrräder oder Lieferwagen vor dem Ziel. Sonst kurz warten.

## Route A: Pflicht (8 bis 12 min, ANNAHME: 1,1 m/s, Umweg x 1,4, je Standpunkt 45 s + 6 s je Bild)
Start an der Südseite (Seite zur Schwabentorbrücke) beim Wandbrunnen. Danach um die WESTSEITE (Oberlinden) herum zur Nordost-Ecke, nicht durch die Durchfahrt.

### Ziel 1: Wandbrunnen und Fuß an der Südwand (Ort 8)
Warum: Der Brunnenstock fehlt im Modell. Den Ort sehen 145 zugelassene Kameras von 66 Standpunkten. Trotzdem gibt es 0 Beleg-Fotos, und die Trennschärfe liegt bei 0,30 (Kante) bzw. 0,43 (Flächenabgleich), Ziel wäre 0,5. Neu ist deshalb die Art der Fotos: nah (4 m statt bisher im Median 34 m), 1,4 mm je Pixel statt bisher 18 mm im Median, frei von Bäumen und Personen, gleiches diffuses Licht.
- [ ] **1** GPS 47.992808, 7.854113 – vor dem Brunnen etwas links (westlich) der Mitte, 4 m von der Wand. Blick 344 Grad (Norden), Handy fast waagrecht (+4 Grad). 6 Fotos, Schritt 1,1 m.
- [ ] **2** GPS 47.992806, 7.854090 – 4 m vor der Wand, weiter westlich. Blick 5 Grad (Norden), Handy +3 Grad. 6 Fotos, Schritt 1,1 m.
- [ ] **3** GPS 47.992812, 7.854069 – schräg von Südwesten. Blick 26 Grad (Nordnordost), Handy +3 Grad. 6 Fotos, Schritt 1,1 m.
- [ ] **4** GPS 47.992823, 7.854052 – fast entlang der Wand von Westen. Blick 49 Grad (Nordost), Handy +4 Grad. 6 Fotos, Schritt 1,1 m.
- Bewusst KEIN Standpunkt östlich des Brunnens: Dort liegt der Rand der Fahrbahn mit dem Gleis, das aus der Durchfahrt kommt.
- Zusätzlich, falls möglich: 3 Fotos ganz nah (1,5 bis 2 m), je links/mitte/rechts, damit Brunnenrand und Stock formatfüllend sind.

### Ziel 2: Ausladender Fuß am Nordost-Eckpfeiler (Ort 2)
Warum: 219 zugelassene Kameras, 95 Standpunkte, aber die Trennschärfe an Ort 2 liegt bei 0,48 (Kante) bzw. 0,41 (Flächenabgleich), also unter 0,5. Neu: nah, 1,4 mm je Pixel (bisher 21 mm im Median), beide Seiten der Ecke.
- [ ] **5** GPS 47.993028, 7.854176 – nördlich vor dem Eckpfeiler (Seite Oberlinden), 4 m Abstand. Blick 178 Grad (Süden), Handy +3 Grad. 5 Fotos, Schritt 1,1 m.
- [ ] **6** GPS 47.993024, 7.854217 – über Eck von Nordosten. Blick 211 Grad (Südwest), Handy +3 Grad. 5 Fotos, Schritt 1,1 m.
- [ ] **7** GPS 47.993002, 7.854242 – von Osten auf die Ecke. Blick 244 Grad (Westsüdwest), Handy +2 Grad. 5 Fotos, Schritt 1,1 m.
- Die Straßenbahn fährt hier auf die Durchfahrt zu. Nur vom Gehweg aus fotografieren.

## Optional C: Kontrolle, nur wenn Zeit bleibt (etwa 15 min)
Laut Daten nicht nötig. Diese Fotos kosten aber wenig, weil du ohnehin vor Ort bist, und sie sind nah und frei von Bäumen. Reihenfolge: vom Nordost-Fuß weiter an der Nordseite, Westseite, dann Süden.
- [ ] **16** Durchfahrt, Nordost-Ecke neben dem Bogen (GPS 47.992993, 7.854137), schräg hinein auf die WESTLICHE Innenwand. Blick 218 Grad, Handy +11 Grad, 5 Fotos, Schritt 0,7 m. Nur vom Gehweg aus.
- [ ] **14** Durchfahrt, Nordwest-Ecke neben dem Bogen (GPS 47.992978, 7.854052), schräg hinein auf die ÖSTLICHE Innenwand. Blick 114 Grad, Handy +11 Grad, 5 Fotos, Schritt 0,7 m.
- [ ] **11, 12, 13** Fuß des runden Treppenturms von Nordwest, West und Südwest (GPS 47.992970, 7.853938 / 47.992917, 7.853904 / 47.992893, 7.853932). Blick 134 / 80 / 53 Grad, 5 m Abstand, Handy +6 bis +7 Grad, je 5 Fotos, Schritt 1,3 m. Café-Möbel und Passanten möglichst nicht vor dem Fuß.
- [ ] **15** Durchfahrt, Südwest-Ecke neben dem Bogen (GPS 47.992838, 7.854107), auf die östliche Innenwand. Blick 38 Grad, Handy +10 Grad, 5 Fotos.
- [ ] **17** Durchfahrt, Südost-Ecke neben dem Bogen (GPS 47.992853, 7.854193), auf die westliche Innenwand. Blick 294 Grad, Handy +10 Grad, 5 Fotos.
- [ ] **8, 9, 10** Fuß am Südost-Eckpfeiler von Süden, Südost und Osten (GPS 47.992837, 7.854256 / 47.992854, 7.854288 / 47.992881, 7.854294). Blick 334 / 301 / 268 Grad, 4 m, je 5 Fotos, Schritt 1,1 m. Ecke zur Straße: nur vom Gehweg, Ampel abwarten.

## Nicht fotografieren (Daten sagen: genug Fotos)
Die übrigen Standpunkte 18 bis 31 im JSON sind nur Kontrolle. Begründung je Zielraum (zugelassene Kameras mit freier Sicht / Standpunkte / Blickfächer / steilster Blick nach oben):
- Dachfuß, Umgang und Traufe von unten: Ost 141 / 64 / 150 Grad / 74 Grad, Nord 137 / 74 / 145 Grad / 83 Grad, Süd 144 / 80 / 148 Grad / 82 Grad, West 74 / 33 / 144 Grad / 82 Grad. Fotos steiler als 55 Grad von unten gibt es also schon. Vom Boden aus ist die Ostseite für neue Fotos ohnehin verdeckt (Nachbarhaus laut DOM1 bis z 38 bis 58 m).
- Ostwand, Band in 18 bis 24 m Höhe: 159 / 61 / 147 Grad. Die 53 m² "ohne Daten" in `seiten_luecken.json` (Abdeckung 0,404) kommen also nicht von fehlenden Fotos, sondern vom Wandbild. Vom Boden aus ist dieses Band auch gar nicht sichtbar (verdeckt bis z 28 bis 83 m).
- Ostwand oben 29 bis 37 m: 143 / 63 / 147 Grad.
- Ecke Südwest 141 / 49 / 143 Grad, Ecke Nordwest 171 / 77 / 141 Grad, Kehle Treppenturm zur Westwand 114 / 29 / 109 Grad.
- Durchfahrt innen, je Wand in Dritteln (Ost Nord/Mitte/Süd, West Nord/Mitte/Süd): 68/68/75 und 112/109/85 zugelassene Kameras, 14 bis 39 Standpunkte. Der Finder misst dort mit nur 3 bis 13 Fotos, weil er einen festen Satz von 160 Fotos nutzt (MM75); ohne den Schalter `--koerper_vorn` läuft die Ortsprobe nicht.

## Danach (Rechner, Skill `3d-foto-eingang`)
- Originale nach `/media/oem/rcdaten/schwabentor-1122_fotos_nutzer_<datum>/original/` sichern, GPS prüfen, Standpunkte mit `tools/foto_auftrag_skizze.py --pruefen` gegen `fotoauftrag_rundum_1211.json` vergleichen (Treffer bis ~10 m zählen).
- Einordnen ins Netz, als Zusatzordner anmelden, Nutzung zählen. Erst diese Zahl melden.
- ERFOLGSMESSUNG, vorher festgelegt: S04c-Messung (`/media/oem/rcdaten/tmp/s04c_trenn/messen_c.py`) an Ort 8 und Ort 2 mit den neuen Kameras. Erfolg = Trennschärfe >= 0,5 und Gipfel im Körperkasten. Abbruch: Ort 8 <= 0,43 (bisher bestes Tagesergebnis) -> Eintrag in `modelle/NICHTS_GEBRACHT.md`, kein zweiter Fototermin ohne neuen Grund. Zwischen 0,43 und 0,5: kein Einbau, nur Eintrag.

## Fehlerliste / Unsicheres (zuerst lesen)
- ANNAHME: Nahe, hochaufgelöste, baumfreie Fotos heben die Trennschärfe am Brunnen über 0,5. Das ist NICHT belegt. S04b/S04c zeigen eine Sättigung durch die Steintextur. Mehr Auflösung kann auch mehr Ornamentkanten bringen. Deshalb gibt es das Abbruchkriterium oben.
- Die Sicht auf neue Standpunkte rechnet mit LoD2/DOM1/DGM1. Straßen, Gleise, Café-Möbel, Bauzäune und parkende Autos kennt das Werkzeug nicht. Die Gleisachse südlich der Durchfahrt habe ich von Hand aus dem Fächer genommen (Brunnen nur westliche Standpunkte).
- Der Sichttest nutzt ein Belegungsgitter mit 0,25 m (statt Strahl-Dreieck-Schnitt, der 77 min brauchte). Dünne Teile unter 0,25 m können als frei oder belegt verschätzt werden.
- "Frei gesehen" heißt: mindestens 30 % der Randproben des Kastens sind frei (`erfindung_tor.FREI_MIN`). Ein langer Kasten kann über seine Enden zählen. Deshalb sind die Durchfahrtswände gedrittelt; die Mitte ist mit 68 bzw. 109 Kameras trotzdem belegt.
- Bäume, Personen und Störer sind im Kamerabestand NICHT abgezogen. Die Segmentierung (S04: Störer 0,43 am Brunnen) ging nicht in die Zahlen ein. Die Zahlen sind also Obergrenzen.
- Die Kästen (Brunnen weit, Füße, Kehle, Traufe) sind Lage-ANNAHMEN aus Fleckenmitten, Ortsproben und Turmecken (Quellen in der Zieldatei). Der Südost-Fuß hatte nie einen Kandidatenort.
- Die Prioritäten A kommen nur aus Fremdmessungen (befund_extern). Ohne diese würde das Werkzeug auch Brunnen und Nordost-Fuß als C einstufen.
- Die Zeiten sind ANNAHMEN, nicht gemessen.
- Das Dach (Zeltdach, Laterne) und die Brücke/den Steg habe ich hier nicht neu geprüft. Für den Steg gilt weiter `modelle/schwabentor-1122/fotoauftrag_steg_1127/`.
