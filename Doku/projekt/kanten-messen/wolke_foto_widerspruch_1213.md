# Wolke gegen Foto an der Nord-Galerie: Ursache des "strittig" (13.12.2026, Zweig wolke-foto-ursache-1213)

Skill geladen: klassen-absicherung, tools-pruefen, wolke-tore. Nur Messung, kein Finder-Umbau.
Quelle: Finderlauf `/media/oem/rcdaten/tmp/finder_malerei_1213/out_a_n0` (Zweig finder-malerei-a, STL `stein1212_d290.stl`, 72 Fotos).
Skripte + Rohzahlen + Bilder: `/media/oem/rcdaten/tmp/wolke_foto_ursache_1213/` (h3 Wolkenkarte je Foto, h5 Schnitt/Histogramm, h7 Triangulation, h9/h9s 3D-Probe + Verschiebe-Kontrolle).

## Urteil
- ERGEBNIS: Wolke, Modell und Foto stimmen ueberein. Es gibt keinen echten Widerspruch. "strittig" ist ein Messartefakt der Finder-Wolkenprobe `wolke_m` (abweichungsfinder.py `foto_messen`, Zeile um 1170).
- Ursache: `wd = Modelltiefe - zf` mit zf = VORDERSTE Wolkentiefe je 12-px-Zelle (wolke_verdeckung.zkarte, >= 2 Punkte in 0,6 m Schicht), danach minus Median des GANZEN Fotos. An einer offenen Galerie (Pfosten, Brüstung, Vordachkante, Fahrdraehte vor der bemalten Rueckwand) trifft die Zelle das Holz vor der Wand, das Modellpixel (Fleck = Gemaeldekante) liegt auf der Wand: wd positiv (+0,46 / +0,97). An dichtem Stein ohne Vorbau ist wd negativ (-0,2..-0,44), weil nur der Foto-Median (+0,49 m Vorderkanten-Bias) abgezogen wird. Das Mass haengt also vom Bildinhalt ab, nicht von der Wandlage.

## H1-H4
- H1 (Wolke traegt falsche Oberflaeche): WIDERLEGT in der Form "Wolke hat die Wand nicht". Tiefenhistogramm Fleck 1 (z 12,2-16,2, 480 810 Punkte): Hauptspitze bei x 3,375 = Modellwand 3,33-3,42 (217 000 Punkte im 0,2-m-Fach 3,2-3,4), zweites Band x 4,3-4,6 = Pfosten/Front (Modellpfosten im Schnitt z 14 liegen genau auf den Wolkenklumpen). TEILWEISE BELEGT: die Wolke enthaelt auch die Frontelemente, und die Finderprobe liest nur diese (vorderste Schicht). Bild: `schnitt_histogramm.png`.
- H2 (duenne Abdeckung): WIDERLEGT. 481 000 Punkte im Kasten, Wandspitze 4x staerker als das Frontband.
- H3 (Lage verschoben): WIDERLEGT. Wandspitze der Wolke 3,375 gegen Modell 3,33-3,42 (< 0,05 m). Referenz-Wandflaechen desselben Turms gleiche Probe (72 Kameras, Median wd relativ): Wand ueber der Galerie +0,14, Wand darunter -0,09, Fleck 1 +0,50, Fleck 2 +0,84. Kein einheitlicher Versatz; Aufschlag nur dort, wo Holz vor der Wand steht.
- H4 (Messfehler der Gegenprobe): BELEGT, siehe Ursache. Nachgerechnet: Probe reproduziert +0,57/+0,93 (Finder +0,46/+0,97).

## Foto-Triangulation (unabhaengig, SfM-Kameras, 3 Fotos, Bearing -27 / -3 / +37 Grad)
- Fotos: `IMG_20261126_164159`, `IMG_20261126_164135_1`, `eigen__IMG_20261106_113231`; Bild mit Punkten: `foto_punkte_triangulation.jpg`.
- Gemalter Hutscheitel (liegt auf der Wand): x = 3,15 +- 0,11 m (Strahlabstand 4-8 cm; MC +-3 px). Wand 3,4 passt, Wolken-Wert 3,9 (= 3,4 + 0,46) liegt 7 Sigma daneben. Ebenen-Konsistenz: Schnittpunkte der drei Strahlen streuen bei x 3,0-3,4 am wenigsten (0,13), bei x 4,6 um 0,72.
- Mittlerer Frontpfosten (Achse, Peilung): x = 4,37, y = 15,56 (Modell 4,4-4,7, y 15,6). Galerietiefe 1,22 +- 0,15 m (Modell/V3 1,35).
- ANNAHME: Pixel von Hand im Arbeitsbild (1280 breit) gesetzt, unscharfe Handyfotos, Genauigkeit +-3 px.

## 3D-Gegenprobe ohne Kamera (alle 30 strittigen Flecken)
Je Kasten (+0,3 m): Anteil Wolkenpunkte <= 15 cm vom Modell / Anteil Modellflaeche mit Wolke <= 15 cm. Fleck 1: 0,84 / 0,95; Fleck 4: 0,78 / 0,81. 25 von 30 Flecken beidseitig >= 0,75: Wolke traegt das Modell. Nicht bestaetigt (offen): Fleck 5 (Nord Umgang z 36-37,6, 0,45/0,55), 8 und 17 (Innen feinrelief, 0,15-0,17 / 0,71-0,74), 30 (West, 1315 Punkte, Modell gestuetzt 0,57), 35 (Ost Eckquader +1,2, 1472 Punkte, 0,63/0,67). Kontrolle gegen Phantom: Modell kuenstlich um 0,25 m in x verschoben, die Probe faellt von 0,84-0,98 auf 0,15-0,42 (0,5 m: 0,1-0,2). Die Probe trennt also, "alles eben" liegt nicht an ihr.

## Klassen der 30 strittigen Flecken (nur `out_a_n0`; Bezugslauf base hat keine, weil die Malereiprobe dort fehlt)
- A offene Holzgalerie/Umgang/Vorbau vor Wand, wolke_m POSITIV (+0,46..+1,07): Flecken 1, 4, 10, 11, 16, 43 (Nord, Galerie/Vorbau f00, Feinrelief), 5 (Umgang, +0,70, offen). Recht: Foto (Triangulation oben); Wolke sieht Holz vor der Wand.
- B Stein/Gesims/Ortstein/Eckquader/Feinrelief Nord/West, wolke_m NEGATIV (-0,19..-0,49): Flecken 7, 9, 13, 15, 19, 23, 24, 25, 27, 28, 30, 32, 33, 45, 48, 52, 56, 59. Recht: Modell und Foto (3D-Probe 0,84-1,0); Negativwert = Median-Abzug-Artefakt. Fotodreieck hier NICHT gemessen (nur Wolke-Gegenprobe).
- C Innen/Ost/wenig Wolke: 8, 17 (Innen), 30 (West), 35 (Ost +1,2): offen, nicht belegt; 58 (Ost) mit 344 Punkten unter der 1000er-Grenze.
- Also keine Eigenheit der Galerie, sondern der Wolkenprobe (Klasse "vorderste Zelle gegen Fotomedian"); Galerie/offene Konstruktion ist die Sorte, bei der sie positiv ausschlaegt.

## Vorschlag Regel (NICHT umgesetzt)
"Wolken-Gegenprobe nur als 3D-Anteil-Test (Wolke <= 15 cm vom Modell UND Modell von Wolke gestuetzt) auf dem Fleckkasten, nicht als vorderste Zelle minus Fotomedian. Gueltig, wenn >= 1000 Wolkenpunkte im Kasten. Strittig nur, wenn beide Anteile < 0,5; sonst gilt Foto 'eben'." Gegenprobe gegen Phantom: Verschiebe-Kontrolle (Modell +0,25 m muss auf < 0,5 fallen) als Test; synthetisch pro Klasse. Vor Umsetzung: Klasse B mit Fotodreieck an 1-2 Steinflecken belegen; Klassen C pruefen (Fleck 5/8/17).

## Umsetzung 3D-Anteil-Test (13.12.2026, Zweig finder-wolke-3d-1213, Plan A) - ERGEBNIS: NICHT UEBERNEHMEN (Tor 2 und Tor 3/4 nicht bestanden)
Skill geladen: klassen-absicherung, tools-pruefen, fehlersucher-luecke. Code: `wolke3d_probe` in tools/abweichungsfinder.py (Schalter `--ohne_wolke3d` = alte 2D-Probe), Test `tools/test_abweichung_wolke3d.py`, Schwellen WOLKE3D_* im Register. Rohdaten, Skripte (lauf.sh, cmp2.py, attr2.py, t4.py): `/media/oem/rcdaten/tmp/finder_wolke3d_1213/`.
Gepaart: STL stein1212_d290, 72 Fotos, Bezug = Kandidat a (out_a_n0). Messgeraet: Finder-Version 282dab9e9f4a. Wandnormale der Nordwand ist x (z ist die Hoehe), Verschiebung deshalb in x.
- Nullpaar: k1/k2 (gleicher Code, 3D an) 98 von 98 Flecken identisch; s0 (Schalter aus) = Bezug a_n0 (106 Flecken, Summe 42,63 gleich).
- Tor 1 BESTANDEN: Fleck 1 S 4,486 -> 0 (farbkante_flach, 3D 0,879/0,978, 183 838 Punkte), Fleck 4 S 2,682 -> 0 (0,611/0,773, 1 552 Punkte). Summe 42,63 -> 23,50, strittig 29 -> 1, farbkante_flach 2 -> 18, 3 mal keine Aussage; keine neuen Flecken (> 2 m) gegen Bezug.
- Tor 2 NICHT BESTANDEN (Phantomschutz): Modell 0,25 m in x verschoben: Fleck 1 bleibt gestuetzt (0,409/0,860), Fleck 4 bleibt gestuetzt (0,854/0,920); nur Fleck 7 (0,078/0,41) und 9 (0,164/0,296) werden wieder strittig. Bei 0,5 m: Fleck 4 strittig (0,126/0,0), Fleck 1 weiter gestuetzt (0,135/0,679). Ursache (HYPOTHESE, nicht belegt): an der dichten Galerie liegt der Modellanteil mit Wolke <= 15 cm hoch, weil Pfosten/Bruestung/Wand-Wolke das Volumen fuellen; die Regel "strittig nur wenn BEIDE < 0,5" ist an offener Galerie zu tolerant. Schwellen nachtraeglich NICHT veraendert (vorab festgelegter Plan).
- Tor 3 (Holdout martinstor-1120) NICHT AUSFUEHRBAR: modelle/martinstor-1120 hat keine SfM-Kameras, keine STL in modelle/stl (Kameras 0 von 6). Kein Ersatz-Holdout mit eigener Basis.
- Tor 4 NICHT BESTANDEN: Fleck 7 (Uhr Nord, keine Stein-/Gesimsstelle) mit 7 Fotos von Hand: Nabe x = 3,55 +- 0,24 (MC +-3 px), Strahlabstaende bis 0,29 m; Modell 3,22-3,46, Wolke 3,30 - nicht unterscheidbar (Parallaxe zu klein, alle Fotos frontal). Kein zweiter Steinfleck gemessen, nicht mit foto_mass.py --tri sondern eigenem Skript t4.py auf SfM-Kameras. Klasse B nicht freigegeben.
- Tor 5 Laufzeit: 193-202 s je Lauf gegen 189 s Bezug (Faktor 1,02-1,07, bestanden).
- Attrappen (Tor 2, nur Vorbau VOR der Flaeche; "hinter" nicht gebaut): attr.stl = stein1212_d290 + Box 0,5 m (2x2 m, y 15 z 25) + Box 1,0 m (2x2 m, y 19 z 33) an glatter Nordwand, ohne Bauschritte (`--schritte aus`). Basis (Schalter aus): naechster Fleck 1,74 m ('ungeprueft') bzw. 2,28 m (fehlt_kante S 0,965) - die Boxen werden auch von der Basis NICHT klar gefunden (Treffer > 1,5 m daneben, Zuordnung unsicher). Neu: dieselben Flecken (2,26 m, S 0,965) werden farbkante_flach S 0; Summe 56,5 -> 39,4. Also kein Recall-Gewinn, moeglicherweise Verlust; Recall (finder_recall.py) wegen fehlendem Befund-Ort nicht gerechnet.
