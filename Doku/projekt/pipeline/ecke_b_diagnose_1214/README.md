# Diagnose Ecke B (First): warum zeigt die Fotowahl keine Fotos mit sichtbarem First? (14.12.2026, Plan G1, Zweig `ecke-b-diagnose-1214`)

Anlass: Seite `klickseite_1214/B8.html` (Lagebeleg nur 3 von 16, die 2 Hauptfotos 113428/113514 zeigen keinen First). Basis: `fotowahl-lage-1214` (7bb610e98), Kamerastand `kurz_20261213_003812`.
Werkzeuge hier (nur lesend, keine GPU): `diagnose.py` (Trichter + je Foto), `verdeckung.py` (wer verdeckt), `fotowahl_mit_ohne_stl.py` (Seitenwahl ohne/mit `--stl`), `kontakt.py` (Kontaktbilder).
Daten: `diagnose.json`, `verdeckung.json`, `fotowahl_mit_ohne_stl.json`. Bilder: `kontakt_frei.jpg`, `kontakt_verdeckt.jpg` (Kopien aus `/media/oem/rcdaten/tmp/klickseite_1214/kontakt_B_diagnose*.jpg`).

## Ergebnis in einem Satz
Der First ist in den Fotos zu sehen (aus Nordwest, 20-24 m), aber die Fotowahl der Seite B8 wirft diese Fotos nicht heraus, sondern waehlt Fotos, aus denen der Rundturm/die Galerie den First verdeckt.
Ursachenklasse: **Fotowahl ohne Sichtpruefung (Verdeckung)**, nicht Kandidatenraum, nicht Pose, nicht "Ecke unsichtbar".

## Zahlen (B-Kandidatenraum = 6 Kandidaten aus kand_B5.json, Mitte 1,65/21,43/14,37, Radius 1,24 m)
- 1351 K-Dateien, **736 mit B im Bild**, davon **ohne Sichtpruefung "frei" = 736** (B8 ohne `--stl`: frei = im Bild). Mit STL (`schwabentor-1122_1-87.stl` des Kamerastands): **frei 101, verdeckt 574, streifend 33**; 708 im Bild mit 40 px Bildrand (28 Fotos nur am Rand) -> **78 % der Kameras im Bild sehen B nicht**.
- Wer verdeckt (Hypothesenpunkt 1,54/21,33/14,14 liegt 0,02 m von der Modellflaeche, d. h. an der Wand): erster Treffer 335 von 603 Strahlen mehr als 2 m UNTER B, 181 zwischen 0,5 und 2 m darunter; Trefferpunkte Median y 19,1, z 12,0 = Rundturmkoerper und Gesims zwischen Kamera und Anschluss.
- Azimut (Kamera von B aus): im Bild 736, davon frei 101; 88 von 101 freien Fotos stehen bei Azimut 90-180 Grad (Nordwest-Seite, Hoehe -15..-53 Grad), die Masse der Fotos (Azimut 180-360: 506) sieht B nie frei.
- Pose ist NICHT die Ursache: nur 3 von 101 freien Fotos wegen Pose verworfen; in den 16 freien Kontaktbildern liegen Kandidat 1 und Hypothesenpunkt im selben Bildbereich.
- Lagebeleg: 77 von 736 Fotos belegt, davon nur **23 frei**; **54 belegte Fotos sind verdeckt** (Lagebeleg = Kantenschnitte am Kandidaten; Steinfugen, Seile, Balken erzeugen auch hinter der Wand welche) -> der Beleg prueft die Sicht nicht.
- Seitenwahl ohne STL (B8 reproduziert): Pool 16 nach Relevanz, 3 belegt (113428, 113514 gezeigt - beide verdeckt). Mit STL: Pool 16, 5 belegt, aber nur 1 gezeigt (Blickspreizung), Notfall-Hinweis; obwohl 23 freie belegte Fotos existieren: Der Pool nimmt die 16 staerksten Kanten (Naehe/Grossaufnahme, fernes IMG_20261128_113714 zuerst) und findet nur 5 der 23.

## Bilder (selbst angesehen)
`kontakt_frei.jpg` (16 freie Fotos mit Lagebeleg, Kreise blau 1-6 = Kandidaten, gelb = Hypothesenpunkt): in ALLEN 16 sieht man den Kupferkegel des Rundturms, rechts die weisse Wand mit rotem Sandsteinstufen-Absatz, am Kegel einen dunklen Kehlblech-Streifen. Gelber Kreis/Kandidat 1 sitzt am oberen Ende des Streifens, dort wo der Kegel die Wand beruehrt. Kandidaten 3/4/5/6 liegen 0,5-1 m daneben (auf Kupfer bzw. Sandstein). Ehrlich: das ist ein Kegel-Wand-Anschluss mit Kehlblech, nicht zwei klar getrennte Dachflaechen mit einem Firststrich; ob die Beschreibung "First" dazu passt, ist eine fachliche Frage (Dachform), die Sicht ist gegeben.
`kontakt_verdeckt.jpg` (16 verdeckte Fotos mit "Lage ok"): in KEINEM sieht man einen First. Zu sehen: weisser Rundturm-Putz mit Gesims (153241, 153343, 153352, 164111), Sandsteinwand mit Seil (113428), Galeriebalken (113514, 113648), dunkle Unterseite (113730). Die Kreise liegen auf Putz/Stein/Holz, der First ist dahinter oder darueber.

## Klasse und Fix
Klasse (klassen-absicherung 4: "Kamerawahl ohne Sicht, still"): `tools/ecken_klickseite.py` ohne `--stl` meldet "frei 736" ohne zu sagen, dass nicht geprueft wurde.
Fix (klein, nur Sichtbarkeit, Test zuerst rot): `sicht_zeile()` in Log und Seitenkopf: "Sichtpruefung AUS (kein --stl): frei = nur im Bild ..." bzw. "Sichtpruefung AN: im Bild/frei/verdeckt/streifend"; `trichter.sicht_geprueft`. Test `tools/test_ecken_sichtzeile.py` (rot: AttributeError, grün nach Fix), im Schnelltest.
NICHT geaendert: Fotowahl-Logik, Pool, Schwellen, Sollwerte, Bestand.

## Offen (Empfehlung, nicht umgesetzt)
1. B-Seite immer mit `--stl` bauen (sonst Auswahl aus verdeckten Fotos); Auto-STL aus dem Kamerastand waere der naechste Schritt (nicht gemacht: Stufen-/Schalterentscheidung).
2. Pool-Reihenfolge: Rang nach Kantenstaerke bevorzugt nahe Fotos; Lagebeleg fuer alle freien Fotos (101) kostet wenig, fand 23 statt 5 (nicht umgesetzt, Arbeitswert POOL_LAGE im Schwellenregister).
3. Lagebeleg ist nicht sichtbewusst (54 von 77 belegten verdeckt) - Messgeraet-Wechsel, braucht gepaarte Messung (Klasse 5), nicht hier.
4. Fotoauftrag: nicht noetig, B ist aus 23 freien Fotos (Nordwest) sichtbar; fehlend sind Fotos von Sued/West/Ost mit freier Sicht (Verdeckung durch Rundturmkoerper, nicht aufloesbar). Fuer Spreizung >= 20 Grad liegen die freien Fotos nur in Azimut 90-180.
Nicht geprueft: Touch am Handy, ob die STL-Verdeckung den Anschlussdach-Koerper selbst mitzaehlt (Hypothese: Punkt liegt 0,02 m an der Modellflaeche, Toleranz 1,24 m), Kandidatenraum gegen Handmarken fuer B (keine vorhanden).
