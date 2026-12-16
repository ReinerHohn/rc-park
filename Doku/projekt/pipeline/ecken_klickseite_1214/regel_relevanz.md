# Tore Fotowahl: Relevanz des Ausschnitts (festgelegt 14.12.2026, Plan G1, Zweig fotowahl-relevanz-1214)
Verwandt: tools/ecken_kantenpruefung.py, tools/ecken_klickseite.py, tools/ecken_fotowahl.py, tools/test_ecken_relevanz.py, tools/schwellen_register.json, regel_fotowahl.md, README.md.

Befund (Kontaktbild kontakt_fotowahl_L4_B4_R5.jpg): nach dem Pose-/Herkunftsfilter bleiben Fotos OHNE Eckbezug: L4#2 (Putz mit Schlitz), L4#3 (dunkel, verwackelt),
B4#3/B4#4 (reine helle Wand), R5#3 (Wandmalerei), R5#5 (reine Wand). Klasse "Kamerawahl ohne Sicht" (klassen-absicherung 4): Auswahl nach Sicht/Spreizung/Pose, nie
nach dem, was am projizierten Kandidatenpunkt im Bild ist. Gute Beispiele: R5#2, R5#4, L4#5.

Mass (ecken_kantenpruefung.relevanz_mass, mehrskalig 12/25/50 px): Helligkeit, Spreizung der Grauwerte (p95-p5), Kantenstaerke (sqrt l1 des Strukturtensors) und
Zweitstaerke (sqrt l2 = zweite Richtung) am projizierten Kandidatenpunkt je Skala. Hartfilter nur, wenn Positive und Negative trennbar sind (sonst Rangfolge).
Auswahl: die n=4 relevantesten Fotos mit Blickwinkel >= 20 Grad zu allen schon gewaehlten.

- T1 Test tools/test_ecken_relevanz.py (synthetisch, erst rot, dann gruen): Bild mit Kante/Ecke am Kandidatenpunkt bleibt; einfarbige Flaeche, dunkles Bild und
  Bild mit Struktur nur weit vom Kandidatenpunkt werden verworfen (Grund genannt); Auswahl nimmt hoechste Relevanz, haelt 20 Grad Spreizung ein.
- T2 Real (Kurzkette 20261213_003812, Kandidatengruppen L/B/R): die Negativ-Beispiele (L4#2, L4#3, B4#3/B4#4, R5#3, R5#5) sind nicht mehr unter den gewaehlten 4,
  UND mindestens 3 der 4 Fotos je Ecke zeigen im Kontaktbild (JPG < 500 kB) die Eckregion (Sichtpruefung). Ist ein Negativ vom Mass nicht trennbar: ehrlich melden.
- T3 Seiten neu L5.html, B5.html, R6.html in /media/oem/rcdaten/tmp/klickseite_1214/ (alte bleiben); Seitenkopf nennt "Relevanzfilter: N verworfen" mit Gruenden.
- T4 tools/schnelltest.sh (nur wenn kein anderer Lauf), baum_erzeugen, test_schwellen_beleg, test_eine_fotowahl, test_temp_ordner gruen.
- Grenze: Schwellen aus 3 Positiven und 6 Negativen (Arbeitswerte, Register); Kontrast-abhaengig (Gradient in Grauwerten), kein Zufallspunkt-Bezug.
