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

## Umsetzung Kennzeichnung (Zweig finder-wolke-markieren-1213, 13.12.)
`tools/abweichungsfinder.py`: bei farbkante 'strittig' setzt der Finder NUR `wolkenprobe_unsicher: true` + `wolkenprobe_grund` (wd mit Vorzeichen, Wolkenpunkte, Probepunkte); Schwere, Ids, Ordnung unveraendert; Ausgabezeile traegt "WOLKENPROBE UNSICHER: Foto-Beleg pruefen". `abweichung_bilanz.pakete` reicht das Feld durch, `auto_schleife.auftrag_fleck` nennt "FOTO-BELEG PRUEFEN", `arbeit_waehlen` blendet nie aus. Test `tools/test_wolkenprobe_markierung.py` (im Schnelltest). Nicht gemessen: Finderlauf auf stein1212_d290.stl (Platte / hatte 2,4 GB < 3,1 GB). Hinweis: Flecken 1/4 sind nur im Code von Zweig finder-malerei-a strittig (out_a_n0), nicht im Code dieses Zweigs (out_base_n0 ohne farbkante).

## Messung Zweig finder-wolke-markieren-lauf-1213 (13.12., = finder-malerei-a + a08e22b24; Sonnet-Agent, nur Messung)
Skill geladen: klassen-absicherung, tools-pruefen. STL `stein1212_d290.stl`, 72 Fotos, Quelle `/media/oem/rcdaten/tmp/finder_malerei_1213/out_{a_n0,mk_n0,a_xv,mk_zv}` (Quelltext `src_mk`, Skripte `kette3.sh`/`kette4.sh`).
- T1 Nullpaar a_n0 gegen mk_n0: 106 Flecken, Ids gleich, Schwere-Delta max 0,000, Summe 42,63 = 42,63. Laufzeit 185 s gegen 189 s (0,98x).
- T2 mk_n0: 29 Flecken mit `wolkenprobe_unsicher=true` = genau die 29 mit farbkante 'strittig...' (Differenz leer in beide Richtungen); 1 und 4 tragen das Feld. 'im Band' 4, 'belegt' 2, 'versetzt' 1 ohne Feld. a_n0 hat das Feld nie. (Bezug "33 strittig/5 im Band" im Auftrag stimmt hier nicht: 29 strittig, 4 im Band; 29+4 = 33.)
- T3 Verschiebung 0,5,0,0 (x): a_xv (eigener Bezugslauf, da a_zv mit z 0,3 verschoben war) gegen mk_zv: 92 Flecken, Summe 33,78 = 33,78, Delta max 0,000; Feld bei 25 Flecken.
