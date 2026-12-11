# Sued-Torbogen f01: Spitzbogen statt fast rund (P-J, 11.12.2026)  ← [kanten-messen](../kanten-messen.md)

Befund (Abweichungsliste Kette/V3/Foto 11.12., Finder Rang 65 von 123): Tordurchfahrt f01 in der Kette Kaempfer 4,00 / Scheitel 6,28 / Weite 4,37
(Stich 2,29 bei halber Weite 2,18 = fast Halbkreis), im Foto ein Spitzbogen. Bauweise 'katalog'.

## Ursache (Klasse)
- Beide Torboegen kommen aus `tools/oeffnungen_aus_kanten.py` (Wandbild-Fotokanten) -> `--uebernehmen` -> `bauteile.oeffnungen_aus_json`
  (`bogen_querschnitt('spitz', ...)`). Es gibt keine eigene Nord-Portal-Stufe; Nord passt nur, weil dort die zweite Kante zufaellig parallel ist.
- `gewaende_waehlen` nahm eine zweite Kante 0,18 m innen als Gewaende/Fase an und baute ihren EIGENEN Ausgleich als lichte Oeffnung. Diese Kante ist
  die Hinterkante der Stirnlaibung (~0,75 m tief): von unten fotografiert liegt sie am Scheitel 0,56 m, seitlich nur 0,19 m neben der Aussenkante
  (Parallaxe). Ihr Ausgleich wird fast rund. Parallel versetzt waere der Scheitel 6,655 - Abweichung 0,371 m.
- Die eigentliche Bogenkante (Belegt-Abschluss 0,99, Rest 0,02 m) lief nur als `aussenmass`.
- Bauweise 'katalog': der Beleg der Oeffnung trug keine `gestalt_quelle` (kein Fotobeleg je Einzelfoto).
- Finder: `zuviel_kante` 0,33 m gesehen, aber Schwere 0,21 (Rang 65) - eine falsche Bogenform erzeugt nur einen duennen Kantenstreifen.

## Fix (generisch, alle Bogenoeffnungen)
- `GEWAENDE_PARALLEL_M` (0,09 m = 3 x EINZEL_TOL_M): Gewaende = rundum gleiche Breite; `parallel_abweichung` (Scheitel des eigenen Ausgleichs gegen
  den parallel versetzten Umriss) muss darunter liegen. Echte Fasen: f00 0,059, 1201c 0,017, 1122c 0,03-0,05.
- `einzelfoto_beleg` + `gestalt_aus_einzelfotos`: Umrisspunkte je Einzelfoto-Ortho (Kante <= `EINZELFOTO_TOL_M` 0,06 m) -> `gestalt_quelle`
  (werkzeug `oeffnungen_bogen`), von `bauteile.oeffnungen_aus_json` in den Beleg gereicht.
- `bogen_gewaende.steinring_messen`: Mehrheit ueber die Einzelfotos, die den Bogen SEHEN (vorher nur ueber die mit Ring: Sued "5 von 5" bei 29 sehenden ->
  erfundener zweiter Steinring 0,81-0,97 m eine Steinlage ueber den echten Bogensteinen).
- Test `tools/test_bogen_gewaende_parallel.py` (6 Teile, rot mit altem Code: 1, 3, 4, 5, 6), im Schnelltest.

## Messung (foto_mass --tri, Protokolle `modelle/schwabentor-1122/messprotokoll/M-commons_orig2__218-00[1-4]`)
- Scheitel Stirnkante 6,838 m (7 Kameras, Strahlabstand 0,015-0,052, Leave-one-out 6,834-6,841). Stufe: 6,841.
- Oberkante Bogensteinring am Scheitel 7,276 m (4 Kameras, Rest <= 0,089, LOO 7,256-7,32) -> Ringhoehe ~0,44 m; Stufe `gewaende_band` aussen 0,38.
- Gewaende links u -2,519 (tri2d, 4 Kameras), rechts u 2,203 (6 Kameras, Rest <= 0,015) -> Weite 4,722; Stufe 4,748.
- Kaempfer 3,80 nur aus dem Kantenzug-Ausgleich (783 Punkte, Flankenprobe +-0,1 m) - ANNAHME: tangentialer Uebergang hat keinen Punkt zum Triangulieren.
- Fotowahl (`fotowahl.py`, nur SfM-Klasse gut, 12 von 452): 217, 218, 052, 012, geo_020, geo_120, geo_121, vf_050, vf_009, IMG_153636, IMG_153652, IMG_113951.

## Ergebnis Teilbau (Kopie kurz_20261210_230349, `/media/oem/rcdaten/tmp/sued_bogen_1211`)
- f01: 4,367 / 3,997 / 6,284 -> 4,748 / 3,80 / 6,841, gestalt_quelle 29 von 30 sehenden Einzelfotos; f00 unveraendert 4,398 / 3,813 / 6,652.
- BAUWEISE dieser Kopie 62/66 -> 63/66 (Tordurchfahrt f01 jetzt vektor_fotomass).
- Finder gepaart (`--kameras_wie` Lauf-Liste, 160 gleiche Kameras, je 142 gemessen): Summe Schwere 53,64 -> 52,36; Kasten Sued-Torbogen
  (u +-3,5, z 3-8) 0,42 (2 Befunde) -> 0,30 (3 Befunde; Rest zuviel_kante Scheitel z 6,85 S 0,16 abw 0,44, fehlt_kante z 4,17 S 0,12 - offen).
- Kantenueberlagerung vorher | nachher: [218](sued_torbogen_1211/ueberlagerung_f01_wand_commons_orig2__218.jpg),
  [217](sued_torbogen_1211/ueberlagerung_f01_wand_commons_orig2__217.jpg), [052](sued_torbogen_1211/ueberlagerung_f01_wand_commons_orig2__052.jpg),
  Nord-Gegenprobe [113142](sued_torbogen_1211/ueberlagerung_f00_wand_eigen__IMG_20261106_113142.jpg).

## Offen
- f00 Nord bleibt 'katalog': die innere Fasenkante ist je Einzelfoto nur in 1 von 29 belegt (Parallaxe der tiefen Kante, wie Sued) - Schnitt innen/aussen
  verlangt beide; Nord braucht Beleg der Fase je Foto oder Messung der Fase in Tiefe statt im Wandbild.
- f01 Durchfahrt innen: `durchfahrt_innen_fotos` findet weder flache Decke noch Bogenlinie (14 Kameras), rechte Innenwand ungemessen.
- Finder-Luecke: falsche Bogenform als duenner Kantenstreifen unterbewertet (Schwere ~ Wurzel Fleckflaeche). Untersucht 11.12. (P-J): Scheitelfehler im Bild unter der Toleranz (Tiefenfehler), Schwere-Klassenfix Abstand -> [finder_schwere_bogen_1211](finder_schwere_bogen_1211.md).
