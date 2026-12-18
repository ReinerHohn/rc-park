# Finder blind fuer fehlende Koerper am Fuss (M1, 10.12.2026)

Befund: Wandbrunnen/ausladende Fuesse vor der Suedwand (x ~ -7,9, y 17-21, z < 3,5) fehlen im Modell; Lauf `kurz_20261210_113528`
(main 0b42fccb8) meldete 124 Flecken, keinen davon dort. Zweig `worktree-agent-aeacebc8708e7d944`.

## Ursache als Klasse (gemessen am echten Lauf, je Filter)
- `fehlt_umriss` misst nur gegen Foto-HIMMEL: ein Koerper vor der eigenen Wand/Strasse liegt auf dem Modell (himmel_nah 1/47 Fotos) -> blind per Bauart.
- `fehlt_kante`/`zuviel_kante` vergleichen in Modelltiefe: Brunnenkanten finden richtungsgleiche Reliefkanten der Wand (fehlt_kante 0/51 Fotos; naechster Fleck #94 nur S 0,056).
- `kantentiefe` (Tiefen-Sweep) sieht Kanten vor der Wand, aber: Quellpunkte nahe JEDER Modellkante gesperrt (85 % der Brunnenpixel), 400 Zufallspunkte je
  Foto ohne Schichtung, `getrennt` bei KT_MIN_M 0,3 m (ferne Fotos 30-60 m trennen nicht), Fussabdruck-Anteil zaehlt die sichtbare Wand daneben (0,43 < 0,5),
  Stoerer (Baum/Personen) decken 43 % der Zone.
- Fotokanten tragen dort einen Koerper: ja. Dichter Sweep (Wandgitter ohne Wolke) Gipfel -0,8 m vor der Wand aus 14 Fotos, Standpunkte ueber ~54 Grad
  Azimut; Wolke nur Gegenprobe (passt). Nord-Haeufung = Strassenmoebel (Pfosten, Schaukasten), kein Baukoerper.

## Fix (generisch, Standard AUS)
Zweiter Sweep `kantentiefe(modus="vorn")` -> Art `fehlt_koerper` (Schalter `--koerper_vorn`): Quellen nur fern von Umriss/Tiefensprung (ms|mu),
1200 Punkte je Foto geschichtet in 1-m-Zellen, nur Fotokanten VOR der Flaeche, `getrennt` bei der gemessenen Tiefe, Beleg-Foto >= 6 Punkte,
Freiraum-Probe (0,2-m-Voxel) statt Fussabdruck-Anteil, Schwere mit Fussabdruck-Anteil, Verwerfung `modellumriss` (Partnerkanten = modellierter Tiefensprung).
Test `tools/test_abweichung_fuss_koerper.py` (Schnelltest): K0 Standard blind, K1 Koerper gefunden (S 1,13, 9 Fotos, tiefe -1,3), K1b/K3 ruhig, Q ohne Literale.

## Was NICHT belegt ist (deshalb Standard aus)
- K2 Nullkontrolle (Modell = Wahrheit) BEKANNT rot: Fugen neben dem modellierten Pfeiler -> fehlt_koerper S 0,38.
- Echter Lauf mit `--koerper_vorn` (neu4): 5 fehlt_koerper, uebrige 122 Flecken identisch. #12 Sued (-7,96; 18,61; 3,46) S 1,31, 3 Fotos, im
  Brunnenbereich, Belegpunkte im Bild aber auf Baum/Schildmast -> Brunnen NICHT belegt. #14 Sued z 15 (88 m2) und #20 Nord z 7 (36 m2): Punkte ueber die ganze
  Wand 0,8-1,1 m davor = Ebenenversatz oder Fehlzuordnung, kein Koerper. #17 Sued z 7,4: Steintextur, vermutlich Fehlalarm.
- Naechster Schritt: K2 gruen machen (Partnerseite: Kante muss in allen sehenden Fotos erscheinen), flaechige Gruppen als Ebenenversatz statt Koerper melden.

## Nachfolge 10.12. nachmittags: K2 gruen, Ebenenversatz, Stoerer (Zweig `worktree-agent-a2b3d1944230c2a56`)
- Ursache K2 als Klasse: GEISTERPAARUNG auf dichtem Fugenraster. Die Hintergrund-Trefferquote einer richtungsgleichen Fotokante in 2 px liegt auf
  Quaderfugen bei 0,5-0,7 (gemessen je Foto, K1 und K2 gleich) - Einzeltreffer und auch "Kante in allen sehenden Fotos" (Punkt-Trefferquote K1 0,75
  gegen K2 0,67) trennen nicht; auch "von Modellkanten erklaert" und "auf Modellumriss" (K2 0,41 gegen K1 0,07, aber Gruppe nur nah am Stock) nicht.
  Was trennt: der SICHTANTEIL der Ausgangsfotos - von den Fotos, die die Stelle frei sehen (Gruppenkanten X im Bild, vor der Modellflaeche, kein Himmel/
  Stoerer) UND dort Kantenpunkte als Quelle haben (Kasten Fussabdruck + Gruppentiefe), sind wie viele selbst Beleg? K1 9/10 = 0,90, K2 4/10 = 0,40.
- Fix `kv_sicht_probe` (nur Modus vorn): grund `sicht` bei sicht_anteil < KV_SICHT 0,5; Fotos, in denen ein segmentierter Stoerer die Stelle deckt,
  zaehlen im Nenner (Stoerer kein Beleg); grund `stoerer`, wenn X in >= 50 % der Fotos auf der Stoerermaske liegt. Art `ebenenversatz` statt
  fehlt_koerper, wenn die Gruppe keinen Umriss hat (Rahmen BUENDEL_M um den Fussabdruck fehlt oder liegt >= halb so oft in Gruppentiefe wie innen)
  oder nur die Minderheit ihrer Fussabdruck-Zellen in Gruppentiefe liegt (Zellen-Mehrheit: K1 42/72, echt #14 113/553, #20 64/226).
- Test `tools/test_abweichung_fuss_koerper.py`: rot mit altem Finder (K2 S 0,38, K2b, E3 fehlt_koerper S 8,03, Q), jetzt gruen K0/K1/K1b/K2/K2b/K3/E1-E3/Q.
  BEKANNT S1: Baum nur in 9/16 Fotos segmentiert -> Scheingruppe 1 m neben der Krone mit Sichtanteil genau 0,50, S 0,49 (Grenze; nicht auf den Fall eingestellt).
- Echter Lauf kurz_20261210_113528 (`/media/oem/rcdaten/tmp/m1_k2/finder/an2`, aus1): uebrige 122 Flecken bitgleich zu neu4 (an UND aus), Schalter aus
  = keine Probe. fehlt_koerper 5 -> 0: #12 Brunnenort (Baum/Mast) sicht 0,08 (2 Belege von 16 sehenden + 10 stoererverdeckten, Stoerer 0,43), #17 sicht 0,15,
  #47 sicht 0,14; #14 Sued (Eckquader, Bild b013) und #20 Nord -> ebenenversatz. Weitere Gruppe Ost (2,87; 22,59; 2,4) grund stoerer 0,59.
- Brunnen NICHT gefunden: alle 5 Gruppen im Umkreis 3 m haben 0-2 Belege bei 16-21 sehenden Fotos (Baeume decken die Stelle in 10-13 weiteren Fotos).
  Bedingung "fehlalarmfrei" am echten Lauf erfuellt, Bedingung "Brunnen belegt" nicht -> Schalter bleibt aus; naechster Hebel: Fotos/Kameras mit freier
  Sicht auf den Brunnen (Kamerazahl dort zaehlen), nicht weitere Schwellen.

## S04 10.12. abends: Ortsprobe mit allen zugelassenen Kameras (Zweig `s04-1210`)
- Befund (Maschine, `/media/oem/rcdaten/tmp/s04_brunnen/trichter.json`): Brunnen 105 taugliche Kameras (44 Standpunkte), Finder nutzte 20 (11); 65 Verlust Klasse
  nur 'gut', 20 Kasten-Test des ganzen Modells, fester Fotosatz fror beides ein. Klasse MM75 `ortsprobe_aus_ganzmodell_fotosatz`.
- Fix `abweichungsfinder.ortsprobe` (nur mit `--koerper_vorn`, `--ohne_ortsprobe` = alt): Kandidatenorte = Gruppen + Keime (1 Foto mit Beleg-Dichte) des ersten
  Sweeps, je Ort Kameras aus ALLEN zugelassenen (`ort_zugelassen`: kameras_waehlen ohne Obergrenze, SfM gut + kanten_gut), Sicht per `kameras_fuer_raum`, Rundlauf
  ueber Standpunkte (ORT_STANDPUNKT_M 1,5) bis ORT_MAX_KAM 24, kein Stoerer-Vorfilter (punktweise im Sweep). Quellen = kt 'vorn' des Fotos im Ort-Kasten (gleiche
  Punktdichte; ein dichterer Ort-Vorrat machte K2 rot, S 1,07). Trichter je Ort in `koerper_vorn.ortsproben`. erfindung_tor waehlt ebenfalls aus allen zugelassenen.
- Sackgasse: Ketten-Vereinen ueberlappender Ortskaesten -> 1 Ort ueber den ganzen Turm (21 x 22 x 45 m); jetzt Zuordnung nur bei Mitte im Kasten (Test O6).
- Nullbeweis (gleiche STL kurz_20261210_113528, Fotosatz 160): aus/alt/neu2 und gegen m1_k2 an2/aus1: 122 Befunde ohne Koerper, rest_je_foto, restkarte bitgleich,
  Schwere-Summe 58,067. Tests `tools/test_finder_ortsprobe.py` O1-O6 (rot vorher), test_abweichung_fuss_koerper weiter gruen.
- Echt neu2 (`/media/oem/rcdaten/tmp/s04_1210/finder/neu2`): 48 Orte, je Median 24 Kameras (3 aus dem festen Satz), 257 Fotos neu gemessen, +675 s.
  BRUNNEN NICHT BELEGT: Ort 8 mit 23 Kameras / 24 Standpunkten -> 9 Gruppen, alle grund 'fotos' (0 Beleg-Fotos bei 11-13 sehenden); nur 125 abweichende Punkte.
  Fuesse ebenso ohne fehlt_koerper (Sued-Ostpfeiler ohne Kandidatenort; Nord-Ostpfeiler Ort 2: 0-2 Belege von 7-19; Treppenturm-Fuss Ort 11: sicht 0,36 = 5/13).
  Neu: fehlt_koerper West z 11,5 (Treppenturm/Westwand-Kehle, Bild b015: Turmumriss versetzt, kein Koerper - Fehlalarm-Verdacht), ebenenversatz z 19,6.
  -> Kamerazahl war NICHT der Engpass des Brunnen-Urteils; Schalter bleibt aus. Naechster Hebel: je Brunnenfoto pruefen, warum der Sweep die Stockkanten nicht
  verortet (Silhouetten-Kanten eines runden/profilierten Stocks wandern mit der Blickrichtung, KT_HIT 0,5 aller sehenden Partner bei 140 Grad Azimutspanne).

## S04b 10.12. abends: warum der Sweep die Stockkanten nicht verortet (NUR MESSEN, Zweig `s04b-1210`)
- Messung: `/media/oem/rcdaten/tmp/s04b_brunnen/messen.py` faengt `abweichungsfinder.main` nach foto_messen ab und rechnet den Sweep der Ortsprobe nach
  (Reproduktion bitgleich: Ort 8 23 Fotos / 3568 Punkte / 1067 verortet, Ort 4 3322 / 2136 wie neu2). Ergebnisse `messung.json` (Kasten eng),
  `messung2/3.json` (Kasten weit, Sicht am Sweep-Ort, Gipfel je Winkel, Pixel-Trichter), `lauf3/*.npz` (Gipfelkurven je Punkt). Koerper-Kasten = ANNAHME
  nur LAGE (Finder-Gruppen + Wolke-Lage), eng (-9,0..-8,15; 17,9..19,3; 0,2..3,4), weit (-9,4..-8,0; 17,6..20,8; 0,1..3,8) - Bild zeigt den Stock teils
  ausserhalb des engen Kastens. Kontrolle = Ort 4 (einzige echte fehlt_koerper-Gruppe, 6 Fotos; Verdacht Treppenturm-Umriss versetzt).
- (a) Kantenpunkte: 'ohne Kantenpunkte am Ort 0' zaehlt den ganzen Ort-Kasten (6 x 7 x 7 m). Auf dem Stock (Strahl durch den Kasten vor der Wand): 613 (eng)
  / 1285 (weit) Quellen aus nur 13 von 23 Fotos. 8 Fotos liefern 0, weil 96-100 % ihrer Stockpixel KEIN Modell dahinter haben (streifender Blick: Stock vor
  Fremdhintergrund -> kein Modellpunkt -> keine Quelle; gerade diese Blicke haetten die groesste Tiefen-Parallaxe), 4 Fotos 17-23 Quellen wegen Stoerern
  28-60 %. Modellumriss-Sperre nur 2-3 %.
- (b) Partner je Punkt: im Bild Median 19-20, sehend 5 (p25 1); Verlust Median 7 'verdeckt' (Wandpunkt P im Partner hinter Modell) + 6 Trennschaerfe;
  31 % der Stockpunkte < 2 sehende (Kontrolle 12 %). Klassen (eng, 613): sehende<2 187, KT_HIT 240, Treffer<2 63, mehrdeutig 41, verortet im Kasten 17
  (2,8 %), anderswo 49, Wand 13. Kontrolle (551): im Kasten 265 (48 %), KT_HIT 29.
- (c) Tiefe/Silhouette: Gipfel-Anteil am Kasten nach Partnerwinkel 0,50 (<= 20 Grad), 0,50 (<= 35), 0,43 (<= 60), 0,32 (alle); Kontrolle 1,0 / 1,0 /
  0,75 / 0,75. Der Abfall mit dem Winkel ist da, aber schon bei kleinem Winkel trifft nur die Haelfte -> wandernde Silhouette ist NICHT die Hauptursache.
  ENTSCHEIDEND: bester Gipfel VOR der Wand 0,33 gegen den Zufalls-Gipfel an unmoeglichen Tiefen 1-2,5 m HINTER der Wand 0,30-0,31 (nur 9 % der Punkte
  >= +0,25); selbst die Wandpunkte am Brunnen: 0,36 gegen 0,33 (28 %). Kontrolle: Koerper 0,60 gegen 0,17, Wand 0,60 gegen 0,20 (65-68 %). Zufallsquote je
  Tiefenschritt 0,09 (Brunnen) gegen 0,05 (Kontrolle).
- URSACHE (Klasse MM77 `messung_ohne_trennschaerfe_still`): am Brunnen liegt der Sweep-Gipfel nicht ueber dem Zufall - dichte, zwischen Fotos nicht
  wiederholbare Kanten (Bossenquader, Ornament des Stocks; LSD +-1 Richtungsklasse, 2-px-Toleranz) saettigen die Partnerkarte, die wiederholbaren Kanten
  treffen kaum oefter als Zufall. Der Ort ist mit diesem Abgleich NICHT MESSBAR, der Finder sagt aber still 'fotos' (0 Beleg-Fotos). KT_HIT senken hilft
  nicht: bei 0,3 haetten 161 statt 32 Stockpunkte einen Kasten-Gipfel, das liegt aber unter der Zufallsquote 0,31 (= Rauschen). Nebenklasse: Koerper vor
  Fremdhintergrund hat ohne Modell dahinter keine Quelle (8/23 Fotos).
- Bilder (Modellkanten rot, Kasten tuerkis, Quellpunkte nach Klasse): Brunnen `lauf2/bilder/ort8_plus_brunnenfotos__commons_orig2__032.jpg` (frontal,
  Stock rechteckig mit Ornament, fast alles gelb = KT_HIT), `lauf1/bilder/ort8_plus_brunnenfotos__eigen__IMG_20261106_113951.jpg`, `lauf1/bilder/ort8__eigen__IMG_20261106_113830.jpg`
  (Stock ragt links ueber den Modellumriss); Kontrolle `lauf1/bilder/ort4_kontrolle__IMG_20261126_163450.jpg` (gruen verortete Turmumrisslinie) - alle unter
  `/media/oem/rcdaten/tmp/s04b_brunnen/`.
- Gegenvorschlag (NICHT im Finder, nur rote Probe `tools/test_finder_trennschaerfe.py`, nicht im Schnelltest): je Ort TRENNSCHAERFE = Anteil der Punkte
  (>= 3 sehende), deren bester Gipfel an zulaessiger Tiefe (<= +KT_MIN_M) den Zufallsgipfel (+1..+2,5 m) um >= 0,25 uebertrifft; < 0,5 -> Urteil
  'nicht_messbar' (laut, Fotoauftrag/anderer Abgleich) statt 'fotos'. Echt: Ort 8 0,31 (Gipfel 0,42 / Zufall 0,30), mit Brunnenfotos 0,27, Ort 4 0,76.
  Synthetisch: T1 Saettigung 0,21 (Gipfel 0,43 / Zufall 0,33 - wie echt), T2 Koerper vor ruhiger Wand 0,98 und verortet. ROT: T1b - Saettigung OHNE
  Koerper erzeugt heute eine 'ebenenversatz'-Meldung aus Zufallsgipfeln (passt zum Verdacht neu2 West z 11,5 / z 19,6); T3 - Finder legt keine
  Trennschaerfe/kein 'nicht_messbar' ab. Schwellen 0,25/0,5 = Vorschlag Klasse C, erst mit Eintrag `tools/schwellen_register.json` in den Finder.
- Naechster Hebel: (1) Trennschaerfe je Ort in den Finder (T3/T1b gruen, Schwellenregister, gepaart alt/neu auf derselben STL); (2) fuer den Brunnen ein
  Abgleich mit mehr Trennschaerfe auf Textur (enger Richtungsbin/kleinere Toleranz an nahen Fotos, oder Flaechen-Abgleich je Kante) - erst messen, ob die
  Zufallsquote dann unter den Gipfel faellt; (3) Quellen auch vor Fremdhintergrund (Pixel ohne Modell dahinter, Sweep ab der Modell-Huelle).

## S04c 10.12. nachts: Abgleich-Varianten gegen den Zufall (NUR MESSEN, Zweig `s04c-1210`, Finder unveraendert)
- Messung `/media/oem/rcdaten/tmp/s04c_trenn/messen_c.py` (gleiche STL kurz_20261210_113528, gleicher Abfang wie S04b, 102 Fotos, Orte aus neu2: 8 Brunnen,
  4 Kontrolle Turmumriss, 1 West, 2 Ost, 5 Durchfahrt Sued; je Ort <= 3000 Quellpunkte Seed 0). Nur die Trefferfunktion je Partner/Tiefe wechselt; Sicht,
  Partner, Geometrie bitgleich. V0 reproduziert S04b (Ort 8 Gipfel 0,417 / Zufall 0,30 / Trennschaerfe 0,30; Ort 4 0,762). Lief OHNE GPU
  (CUDA_VISIBLE_DEVICES leer, RENDER_CPU=1, nice 15): job_start verweigert bei Root 1,8 GB (Platztor 3 GB). Zahlen `messung_c_voll.json`, `messung_c2.json`,
  `analyse_c.json`, Logs `voll_A.log`, `lauf_b.log`.
- Trennschaerfe (Anteil Punkte mit Gipfel >= Zufall + 0,25; Gipfel/Zufall = Median) je Variante, Ort 8 | Kontrolle 4 | West 1 | Ost 2 | Durchfahrt 5:
  V0 heute (Richtungsklasse +-1, kt_tol): 0,30 (0,42/0,30) | 0,76 (0,67/0,20) | 0,36 | 0,48 | 0,58.
  V1a Winkel +-10 Grad: 0,21 | 0,45 | 0,23 | 0,28 | 0,27. V1b +-20 Grad: 0,28 | 0,66 | 0,31 | 0,42 | 0,47.
  V2 Toleranz 1 px: 0,22 | 0,63 | 0,28 | 0,35 | 0,45. V2n 1 px nur an nahen Partnern: 0,27 | 0,71 | 0,33 | 0,41 | 0,52. V2b +-10 Grad und 1 px: 0,15 | 0,34 | 0,18 | 0,18 | 0,21.
  V3a Flaechenabgleich NCC 11x11 >= 0,6: 0,42 (0,36/0,17) | 0,76 | 0,38 | 0,42 | 0,74. V3g NCC 17x17 >= 0,6: 0,43 (0,30/0,09) | 0,76 | 0,36 | 0,41 | 0,74.
  V3c NCC >= 0,7: 0,34 | 0,70 | 0,31 | 0,32 | 0,65. V3b NCC >= 0,8: 0,23 | 0,56 | 0,20 | 0,20 | 0,50. V4 Kante UND NCC >= 0,5: 0,27 | 0,68 | 0,30 | 0,35 | 0,60.
  Nur Koerperkasten Ort 8 (670 Punkte, Gipfel IM Kasten): V0 0,10 (Gipfel 0,30 = Zufall 0,30), V3a 0,23 (0,27/0,20), V3g 0,29 (0,20/0,10).
- SACKGASSE engeres Richtungsfenster / kleinere Toleranz (V1, V2, V2n, V2b): senkt Gipfel UND Zufall, Trennschaerfe faellt an ALLEN fuenf Orten (Ort 8
  0,30 -> 0,15-0,28, Kontrolle 0,76 -> 0,34-0,71). Die Brunnenkanten sind nicht 'zu grob gerastert', sie wiederholen sich zwischen Fotos nicht.
- TEILERFOLG Flaechenabgleich (V3a/V3g): einziger Abgleich, der Ort 8 ueber den Zufall hebt (Abstand Gipfel-Zufall Median 0,11 -> 0,18/0,20, Kasten 0 -> 0,07/0,10),
  Kontrolle unveraendert 0,76, Durchfahrt 0,58 -> 0,74, West gleich (0,36 -> 0,38/0,36), OST SCHLECHTER (0,48 -> 0,42/0,41). Mit Finder-Bedingungen
  nachgerechnet (`analyse_c.py`, Schwelle zufallsbezogen = Gipfel >= eigener Zufall + 0,25 statt KT_HIT 0,5): Ort 8 im Koerperkasten verortet 39 -> 129 (V3g),
  Beleg-Fotos mit >= KV_MIN_PUNKTE 3 -> 8 (Tiefe Median -0,6 m, M1 mass -0,8 m), unmoeglich 'hinter der Wand' 134 -> 83 (mit KT_HIT 0,5: 315 -> 77);
  Kontrolle im Kasten 226 -> 195 (-14 %), hinter der Wand 98 -> 55; Durchfahrt hinter der Wand 36 -> 13. Ort 8 bleibt nach dem S04b-Vorschlag
  (Trennschaerfe >= 0,5) NICHT messbar (0,43). Darum Teil C (Einbau in den Finder, gepaart) NICHT begonnen.
- TEIL B Quellen ohne Modell dahinter (Ort 8, streifender Blick; Sweep entlang des Strahls ab Kasten-Eintritt, Zufall = 1,0-2,5 m VOR dem Kasten in freier
  Luft; Funktion `quellen_ohne_modell`): 7672 Quellen aus 19 von 23 Fotos (S04b: 8 Fotos mit 0 Quellen), sehende Median 6. KEINE Trennschaerfe: V0 Gipfel 0,27 /
  Zufall 0,22 (0,16), V3a 0,13/0,11 (0,15), V3g 0,09/0,08 (0,13), Abstand 0. Vor Fremdhintergrund hilft der Flaechenabgleich nicht (Fleck mischt Stock und
  Hintergrund, der mit dem Blick wandert) -> nicht bauen.
- Bilder (Modellkanten ROT, Koerperkasten tuerkis; Punkte gruen = trennt mit V0 und V3g, blau = nur V3g, gelb = nur V0, grau = keine):
  `/media/oem/rcdaten/tmp/s04c_trenn/bilder/ort8__V3g__*.jpg`, `ort4_kontrolle__V3g__*.jpg`, `ort5_durchfahrt__V3g__*.jpg`.
- Wissenssuche 'Trennschaerfe'/'Zufallsgipfel': Formsitz (Trennschaerfe >= 0,25 als Urteilsbedingung, FEATURE_FORMSITZ.md), Kanten-NCC-Tiefenscan 12.11.
  verworfen (NCC 0,05-0,15 an Rippen, parallele Rippen mehrdeutig) - hier anders: NCC nur als Treffer je Partner im Kantensweep, mit Zufallsbezug.
- Naechster Hebel: (1) Trennschaerfe je Ort + 'nicht_messbar' laut in den Finder (Hebel 1 S04b, unabhaengig vom Abgleich); (2) NCC-17x17-Treffer mit
  zufallsbezogener Schwelle als SCHALTER im Koerper-Sweep, rote Probe zuerst (weltfeste dichte Textur: Kante saettigt, Flaeche trennt), dann gepaart alt/neu
  auf kurz_20261210_113528 + K2 + Nullpaar; vorher klaeren, warum Ost schlechter wird (Verdacht: glatter Putz, NCC_MIN_STD 3 wirft Partner weg);
  Schwellen 0,6 / 17 px / Zufallsmarge 0,25 erst mit Eintrag `tools/schwellen_register.json`; GPU (job_start) noetig, CPU 10-73 s je Ort.
## S04e 10.12. spaet: Posen-/Toleranz-Gegenhypothese an Ort 8 (nur gemessen; Zweig `worktree-agent-a55123a105f5e8a43`)
- Frage: ist die Trennschaerfe an Ort 8 (Brunnenstock, V0 0,304 / V3g 0,428 < 0,5) durch SfM-Posen- oder Toleranzfehler der 23 Ort-8-Kameras begrenzt?
  Gleiche STL kurz_20261210_113528, gleiche Kameras (S04c `orte.json`), S04c-Messweg per exec. Nullprobe bitgleich: Ort 8 V0 0,304 / V3g 0,428, Ort 4 0,762 / 0,763.
  Daten `/media/oem/rcdaten/tmp/s04e_pose/` (messung_e*.json, infos-Cache 537 MB), Skripte + JSON `s04e_skripte/`.
- Posenfehler (Lineal A, posenfrei gewaehlt): SIFT-Paare im Bildteil Ort-Kasten +2 m ohne Stoerer/Himmel, Inlier per freier F (RANSAC 3 px), Fehler =
  symmetrischer Epipolarabstand unter den SfM-Posen. Gleiche Aufloesung (Hoehe 1280, Breite 853-1011 px).
  Ort 8: 19 von 23 Kameras mit Wert, 40 Paare, 6212 Inlier, je Kamera Median 0,53 px (Q90 0,66, max 0,79); alle Inlier Median 0,51 / Q90 1,52 px.
  Ort 4: 21 von 22, 43 Paare, 6464 Inlier, je Kamera Median 0,61 (Q90 1,20, max 1,65); alle Inlier Median 0,60 / Q90 1,84 px.
  Lineal B (Modellkante -> richtungsgleiche Fotokante, Stockkasten ausgeschlossen; mischt Pose UND Modellform): Ort 8 Median 5,2 px (275 155 Kantenpx),
  Ort 4 4,2 px (453 149). Bild: Modellkanten rot liegen auf den Quaderfugen (`bilder/ort8_*.jpg`).
- Toleranz: Sweep-Treffer nutzt `kt_tol = max(KT_TOL_PX 2, kam_px)` (abweichungsfinder Z. 1252/1960). Ort 8 Median 2,0 (Q90 4,0, max 6,6) px,
  Ort 4 Median 2,0 (Q90 9,7, max 26,4). Die "12-21 px laut Log" aus S04d sind `tol_med_px` (Fleckentoleranz aus TOL_M 0,2 m, Logzeile `tol .. px`),
  NICHT die Sweep-Toleranz - Fehllesung, Gegenhypothese stand auf dieser Zahl. 95 % der Ort-8-Inlier liegen unter 2 px (Ort 4 91 %).
- Gegenprobe Teilmengen (V0 / V3g, alle Punkte): beste 9 nach Posenfehler 0,558 / 0,597 (283 Punkte); schlechteste 10: 0,372 / 0,526; beste 13: 0,358 / 0,442.
  Faire Kontrolle: Zufalls-9 aus denselben 19 (20 Seeds) Median 0,454 / 0,567, Q90 0,574 / 0,693, max 0,667 / 0,737 -> beste 9 nicht besonders
  (V0 ~ Q85, V3g ~ Median). Korrelation Posen-Median gegen Trennschaerfe -0,41 / -0,09, Punktzahl gegen V0 -0,76: kleine Saetze heben die Zahl
  durch weniger/andere Punkte. Ohne die 4 Kameras OHNE SIFT-Paar (alle 19): 0,364 / 0,501 (+0,06 / +0,07).
- Zusatz Fotokanten-Dichte (Pixel innerhalb kt_tol einer Fotokante, Bildteil Stockkasten bzw. Kontrollkasten): Ort 8 Median 0,23 (richtungsgleich 0,09),
  Ort 4 0,13 (0,05) - Zufallsniveau 0,30 gegen 0,20 passt zur 1,7-fach dichteren Kantentextur, nicht zu Posen.
- ENTSCHEIDUNG: Posen-Hypothese WIDERLEGT (fuer Querfehler zur Epipolare): Ort-8-Posen nicht schlechter als Ort 4 (0,51 gegen 0,60 px), alle Kameras
  << kt_tol 2 px, beste-Posen-Teilmenge nicht ueber gleich grossen Zufallssaetzen. Nicht gezeigt: Laengsfehler entlang der Epipolare (Tiefenversatz),
  Posen der 4 Kameras ohne SIFT-Paar (ob Pose oder nur wenig Ueberlappung), Fehler direkt AM Stock (SIFT-Inlier liegen v. a. auf der Wand), Verzeichnung.
- Naechster Hebel: Texturursache direkt angreifen statt Posen - je Kamera Beitrag zum Zufallsniveau (leave-one-out) inkl. der 4 Kameras ohne SIFT-Paar;
  Sichtpruefung, ob der Stock in den Fotos ueberhaupt frei sichtbar ist (b113814: Stockkasten liegt auf der Turmkante, Stock kaum sichtbar - ANNAHME).

## S04f 11.12.: Gradienten-RICHTUNG / strukturierte Kanten gegen die Steintextur (NUR MESSEN, Zweig `worktree-agent-adef49653cd8bec75`) -> SACKGASSE
- Frage (P-J): hebt ein Abgleich ueber die Gradienten-Orientierung (nicht Betrag) oder nur ueber lange zusammenhaengende Konturen die Trennschaerfe an Ort 8
  ueber 0,5, ohne Ort 2 (Ost) / Ort 4 (Kontrolle) zu verschlechtern? Erfolgskriterium vorab: Ort 8 >= 0,5 UND Ort 2, Ort 4 nicht schlechter als V0.
- Messweg = S04c (messen_c.py per exec), gleiche Kameras (orte.json), gleiche Quellpunkte (N_MAX 3000, Seed 0), gleiche Sicht/Geometrie; nur die Trefferfunktion
  wechselt. Skript + JSON `s04f_skripte/` (Daten `/media/oem/rcdaten/tmp/s04f_richtung/`). GPU per job_start (2800 MiB), je Ort 12-15 s.
  Zwei STL: (a) Cache der S04e-infos = STL kurz_20261210_113528 (nur Ort 8/4; der Laufordner selbst ist geloescht) -> NULLPROBE bitgleich S04c: Ort 8 V0 0,304 /
  V3g 0,428, Ort 4 0,762 / 0,763 (Log `cache2.log`); (b) kurz_20261210_230349 (aktueller Stand) fuer alle fuenf Orte, gepaart alt/neu auf derselben STL (`l230349.log`).
- Bausteine `tools/kanten_abgleich_richtung.py` (generisch, Test `tools/test_kanten_abgleich_richtung.py` rot -> gruen, im Schnelltest): Orientierungskorrelation OC
  (Mittel cos 2*dtheta ueber Pixel mit |grad| >= 2/px in beiden Flecken, Gradient auf dem in den Partner abgetasteten Fleck, < 25 % Gradientpixel = nan),
  lange_konturen (Canny, 8-zusammenhaengend, Erstreckung >= L px), trennschaerfe() mit lautem Urteil messbar / nicht_messbar.
- Trennschaerfe auf (b), Ort 8 | Ort 4 | Ort 2 Ost | Ort 1 West | Ort 5 Durchfahrt (Logzeilen `  ortX VNN alle {...}`):
  V0 heute 0,30 | 0,76 | 0,46 | 0,37 | 0,58.  V3g NCC 17 (S04c) 0,41 | 0,76 | 0,38 | 0,37 | 0,73.
  V5a OC17 >= 0,5: 0,07 | 0,37 | 0,08 | 0,04 | 0,18. V5b OC11 >= 0,5: 0,10 | 0,45 | 0,13 | 0,10 | 0,31. V5c OC17 >= 0,3: 0,21 | 0,65 | 0,25 | 0,21 | 0,52. V5d >= 0,7: 0,01 | 0,14 | 0,02 | 0,01 | 0,03.
  V6a lange Kontur >= 24 px (Partner): 0,32 | 0,73 | 0,51 | 0,39 | 0,49. V6b >= 48 px: 0,28 | 0,55 | 0,47 | 0,36 | 0,40.
  V6c >= 24 px Partner UND Quelle (Teilmenge 1513/2193 Punkte an Ort 8): 0,37 | 0,79 | 0,54 | 0,41 | 0,56.
  V7 dichte Gradientenrichtung je Pixel +-11,25 Grad: 0,26 (Gipfel 0,82 / Zufall 0,73) | 0,70 | 0,35 | 0,33 | 0,48. V8 V5a UND V6a: 0,04 | 0,28 | 0,07 | 0,03 | 0,11.
  NACHGESCHOBEN (nach dem ersten Lauf, nicht vorab): V5e/V5f OC17 auf Gauss-1,5-Bildern >= 0,5 / 0,3: 0,26 / 0,38 | 0,72 / 0,78 | 0,30 / 0,46 | 0,27 / 0,43 | 0,58 / 0,66;
  V9 V3g nur Quellen auf langer Kontur: 0,41 | 0,79 | 0,39 | 0,38 | 0,74. Auf (a) gleiche Reihenfolge (Ort 8 V6c 0,39, V5f 0,38, V9 0,42).
- ERGEBNIS: KEINE Variante erreicht 0,5 an Ort 8 (beste neue V6c 0,37/0,39, V9 0,41/0,42 = Niveau V3g). Erfolgskriterium verfehlt -> Sackgasse, nicht einbauen.
- URSACHEN (benannt): (1) OC = reine Richtung ist an ALLEN Orten schlechter als V0/NCC (Kontrolle 0,76 -> 0,37): die Pixelrichtung feiner Textur ist zwischen
  Fotos (Abtastung, Unschaerfe, Licht) nicht wiederholbar, der Gipfel faellt mit dem Zufall auf ~0; geglaettet (V5e/f) nur NCC-Niveau. Der Betrag/Kontrast traegt
  die Information, nicht nur die Richtung. (2) Dichte Gradientenrichtung (V7) saettigt (Zufall 0,73). (3) Lange Konturen: Anteil Konturpixel Ort 8 0,052 gegen
  Ort 4 0,045 (Median je Foto) - Bossenquader-Fugen sind selbst lange Konturen; Zufall bleibt 0,40 (Ort 4 0,20-0,22), Abstand Gipfel-Zufall 0,10-0,16 statt 0,25.
  Die Steintextur am Brunnen ist kein Punkt-Rauschen, das sich wegfiltern laesst, sondern ein Netz langer, richtungsgleicher Fugen (ANNAHME aus Kontur-
  und Zufallszahl, nicht per Bild je Fuge geprueft).
- Nebenbefund (nicht Ziel): lange Konturen heben Ort 2 Ost 0,46 -> 0,51 (V6a) / 0,54 (V6c) - einziger Ort, an dem NCC schlechter war (S04c-Verdacht glatter Putz).
  Ort 5 Durchfahrt V6a schlechter (0,58 -> 0,49). Kein Einbau ohne eigenen Auftrag.
- Naechster Hebel (nicht dieser Auftrag): Ort 8 bleibt 'nicht_messbar' (laut, Hebel 1 aus S04b = Trennschaerfe je Ort in den Finder); Messung braucht andere
  DATEN (Nahfotos mit Streiflicht/Mehrlicht, S04d; Fotoauftrag rundum), nicht einen weiteren Abgleich derselben Fotos.

## P0-C 18.12. {#p0-c-1812}
Bau der Fuss-Koerper (Zweig `fuss-koerper-1218`). Quelle der Gestalt: gepickte Fotokanten, trianguliert mit `messprotokoll/K-*.json`; Wolke nur Gegenprobe.
- Werkzeug `tools/fuss_koerper_messen.py` (Picks `modelle/schwabentor-1122/fuss_koerper_picks.json` -> `audit/fuss_koerper.json`), Baustein `bauteile.vorkoerper_aus_json`
  (Prisma; mit `grundriss_oben` konvexe Huelle = Anlauf), Test `tools/test_fuss_koerper.py` (F1-F6, Null/Dosis/uneinig).
- Brunnenstock Schaft 0,52 x 0,78 m, z 0-3,22 (3 Fotos, Rest <= 7 cm); Kranz 1,02 x 1,11 m, z 3,22-3,49 (3 Fotos, <= 7 px).
- SW-Eck-Anlauf (Westflaeche): Formklasse am Foto = geboeschter Eckfuss mit Abdeckplatte (114006/153228/114022 von West, 153202/153215/113944 von Sued).
  Aussenkante am Pflaster (-8,05; 21,37), 4 Fotos, Paarspanne 0,06 m -> 0,43 m vor der Westwand; Nordende (-7,31; 21,07) 3 Fotos, 0,08 m;
  Oberkante z 2,29 (2,19/2,33/2,29). Suedseite buendig (Aussenkante x = Turmecke). Absatz z ~1,0 nur 1 Foto, nicht gebaut.
  Lehre: drei Fotos aus Sued sind fast parallel (Peilwinkel < 15 Grad) -> x unbestimmt; erst 114006 von West macht die Kante messbar (Guard `senkrecht_streuung`).
- Eck-Silhouette (`tools/eck_silhouette.py`, Zweig eckumriss) je Band: SW oben buendig (z 3,5-5,2 Foto -8,045/20,878 = Modell), unten vom Brunnen gestoert;
  SO Fuss 0,13-0,17 m gegen 5 m (Rest 0,1 m, nicht gebaut); NO Rest 0,24 m (Tonnen/Baum); NW keine Beobachtung (11 Fotos) -> Fotoauftrag.
- V3: Schnitte z 0,3-5 zeigen am SW-Eck nur ~0,1 m Verdickung bei z 1-2, keinen Anlauf und keinen Brunnenstock.
- Becken: Halbellipse Rest 0,26 m; Kreis/Trog passen nur ohne je eine Tangente (Ausladung 1,6-2,0 m uneinig) -> Fotoauftrag 3 Schraegansichten.
- Befund Gegenprobe: Wolke liegt am Westpfeiler-Fuss bei x ~ -8,3 (0,35 m vor der Modell-Suedwand) - mit den Stock-Rueckkanten (x -8,15..-8,3, 2 Fotos) Hinweis auf
  Sockel/Anlauf auch entlang der Suedflaeche; nicht gebaut (Ostende ungemessen, Brunnen verdeckt).

## Folgeauftrag 18.12. nachmittags: automatisch erkennen statt Picks (Zweig `fuss-koerper-1218`, NUR MESSEN, Finder unveraendert)
- Werkzeug `tools/vorkoerper_finden.py` (Versuch, nicht in der Kette): Mehrbild-Konsistenz AUF DER MODELLFLAECHE (je Foto Modell rendern, Fenster der
  Partnerfotos ueber die Modellgeometrie verzerren, NCC 7 px bei 800 px) + Raumschnitzen vor der Flaeche. Zone SW-Fuss, 52 Kameras, vorher.stl f456c650.
- v1 Mehrheit gegen das Bezugsfoto: Stock klar ROT in 153556 (`/media/oem/rcdaten/tmp/fusskoerper1218/auto/b_sw1/`, Stand v1 = `sw1_masken_v1.npz`), aber
  jeder Stoerer in EINEM Partner macht das Bezugsfoto rot -> unter z 2,5 fast alles inkonsistent (Fahrraeder, Personen).
- v2 Konsens (welches Foto ist der Ausreisser): Stock frontal 'unbekannt', weil die Wand dahinter in fast allen Fotos verdeckt ist -> kein Konsens.
- v3 'kein Konsens trotz Textur' zaehlt als Koerperbeleg, Schnitzen hoechstens 1 freies Foto: Flecken am Stock nur in Hoehenbaendern (2,15-2,45 / 3,35-3,65 /
  3,95-4,45), ein 11-m3-Klumpen auf Augenhoehe (Fahrraeder/Becken), Huelle zieht sich zu den Kameras (Sichtkegel: Luft vor dem Stock wird nur von
  Fotos geschnitzt, hinter denen MODELL liegt - nach Sueden liegt hinter dem Stock kein Modell). Gestaltstufe (Profilkoerper 3 cm) laeuft, liefert so keine brauchbaren Koerper.
- Ursache als Klasse: Raumschnitzen gegen die Modellflaeche ist nach vorn (Richtung Kamera) unterbestimmt; braucht freie Hintergrundflaeche (Gelaende,
  Nachbarbauten) oder Silhouetten gegen Fremdhintergrund. Naechster Hebel: Gelaendeebene z 0 als Flaeche mitrendern; Stoerermaske (foto_stoermaske) je Foto.

## Vorkoerper aus Wolken-LAGE + Fotobeleg, 18.12. abends (Zweig `fuss-koerper-1218`, Finder unveraendert) {#vorkoerper-wolke-1812}
- Werkzeug `tools/vorkoerper_wolke.py` (Versuch, nicht in Kette/Finder), Test `tools/test_vorkoerper_wolke.py` (Schnelltest; W0-W4, U1-U4, S1/S2 = vorkoerper_aus_json `schichten`).
  Wolke `/media/oem/rcdaten/tmp/kf_ergebnis/alles_modell.npy` liegt im Modellrahmen (Abstand zur Flaeche z 5-30: Median 0,005 m, MAD 0,034, P95 0,258 = Rauschband).
  LAGE: Punkte > Band vor der NAECHSTEN Flaeche (Vorzeichen Flaechennormale), ueber Gelaende (unteres 10-%-Quantil je 0,5-m-Zelle), Gruppen je Flaechenrichtung
  (sonst wachsen Nachbarhaus und Sockel ueber die Ecke zusammen), Stufen 1/2/4 x Band. BELEG: Pixelfenster je Foto auf Ebene durch den Wolkenpunkt vs. auf die
  Modellflaeche verzerrt, NUR gegen Fotos anderer Aufnahmetage (Bestaendigkeit: Fahrrad/Passant nur in einer Serie), Stoerermaske roh (255 = benutzen!).
  Arten: fehlt_koerper / ebenenversatz (P90 < 2 x Band) / offen (>= 3 % der Punkte am Fensterrand 3,6-4 m = Nachbarhaus) / kandidat.
- Ergebnisse `/media/oem/rcdaten/tmp/fusskoerper1218/auto/wolke/` (voll2_vorher, ref2/pos2_*, sw2_nachher; Bild `../flecken_kontrollen.jpg`):
  - SW-Fuss ohne Picks: Fleck #33 Zone x -10,3..-8,1 y 17,3..21,4 z -0,2..4,6 (Becken+Stock+Kranz), 20/20 Fotos, 7 Serien. Lage-Gegenprobe der Picks (nur Kontrolle):
    Schaft-Vorderkante Wolke x -8,76/-8,77 vs Pick -8,80, Breite y 18,84..19,45 vs 18,89..19,50; Kranz z 3,25-3,75 vorn -9,04 vs Pick -9,16, y 18,63..19,67 vs 18,43..19,64.
    NEU: ueber dem Kranz z 3,75-4,6 noch Koerper (y 18,9..19,4, x -8,8) = Aufsatz, nicht in den Picks. Mit gebautem Pick-Stock (nachher) verschwindet der Schaft aus der
    Meldung; uebrig Becken, Seitenteile am Stockfuss, Aufsatz.
  - Nullkontrolle glatte Waende (W z 5-10, W z 15-30, N z 20-30, S z 5-10): 0 fehlt_koerper. N z 5-10: 1 Objekt (3 Stufen) 1,45 m vor der Wand, duenne Linie = Arm/Schild
    (bestaendig, kein Bau). Ecken: NO 1, SO 3 (Nachbarhaus-Rand), NW 5 (Sockel + Arm). Ganzes Modell Stufe 1: 41 fehlt_koerper, 18 ebenenversatz, 7 offen, 64 kandidat
    - NICHT einzeln am Foto geprueft (viele in der Nordgalerie und an Nachbarhaeusern).
  - Positivkontrolle Vorbau Nord (Flaechen entfernt, Loch auf x 3,35 geschlossen): 446 000 von 498 000 Punkten im Kasten in fehlt_koerper (Bezug mit Vorbau 10 600),
    groesster Fleck 28/29 Fotos - ABER Zone y 5,7..20,2 / x bis 7,3 (Baum/Nachbarhaus angehaengt) = Lagegrenze viel zu gross.
  - Positivkontrolle Rundkoerper West: GESCHEITERT als Kontrolle - nur 76 000 von 863 000 Wolkenpunkten gelten als 'vor der Flaeche'; Ursache: Vorzeichen ueber die
    naechste Flaeche kippt an offenen Restschalen (Kegeldach ueber z 14,6 blieb, Normalen -x/-y, sd < 0). Gilt allgemein fuer Punkte > ~1 m vor konkaven/offenen Stellen.
- Ursache-Klassen offen: (1) Vorzeichen per naechster Flaechennormale -> besser Strahl-/Sichttest (Kamera sieht Punkt vor der Modellflaeche); (2) Zone = ganze
  Zusammenhangsgruppe -> angehaengte Fremdkoerper blaehen sie auf (Schnitt an Engstellen/Stoerermaske noetig); (3) Fotobeleg trennt nur Bewegtes, nicht bestaendige
  Fremdkoerper (Arm, Tonnen, Nachbarhaus) - Unterscheidung Bau/Fremd fehlt. Deshalb KEIN Einbau in den Finder, Stufe 2 (Gestalt aus Fotokanten in der Zone) nicht begonnen.
- UEBERGABE 18.12. abends (Kontext des Agenten voll; Entscheidung Hauptsitzung: Erkennen am Zielfall belegt -> Stufe 2 am Brunnenstock beginnen, Finder-Einbau wartet):
  A) `vorkoerper_wolke.py`: (1) Vorzeichen per Sichttest statt Normale - Punkt X ist "vor", wenn Kameras mit freiem Strahl auf X (erster_treffer: t > |X-c|) existieren
     und die Modellflaeche auf dem Strahl HINTER X liegt (Funktion `erster_treffer` vorhanden); (2) Zone an Engstellen schneiden (Erosion der Voxelgruppe, dann Teile
     zurueckwachsen) und nur Teile behalten, die an Modellflaeche ODER Gelaende am Bau anschliessen, sonst Art 'offen'; feste Wandteile (Arm/Schild N z 6,3) als eigene
     Zeile 'fehlt_koerper (Anbau)', nicht filtern; (3) Rundkoerper-Kontrolle mit Generator-Modell OHNE Rundkoerper statt Flaechen loeschen. Kontrollen neu: Skript
     `/media/oem/rcdaten/tmp/fusskoerper1218/auto/wolke/kontrollen2.sh` + `paare.py` + `auswerten.py` (Zonen) + `bild_flecken.py`.
  B) Stufe 2 Brunnenstock in den Stufe-4/nachher-Zonen (sw2_nachher.json: Becken x -10,3..-9,4 y 18,2..20,1 z 0,3..0,8; Aufsatz x -8,9..-8,2 y 18,7..19,5 z 3,7..4,6;
     Kranz aus voll2 #214 x -9,2..-9,0 y 18,6..19,7 z 3,2..3,6): Stoermaske je Foto, Gelaende z 0, Silhouetten/Fotokanten >= 3 Richtungen, waagrechte Kanten per Sweep als
     Schichtgrenzen -> `schichten` fuer bauteile.vorkoerper_aus_json (Test S1 vorhanden), Tiefe nur in der Zone; Kontrollwerte Picks: Schaft 0,52 x 0,78 x 3,22, Kranz 1,02 x 1,11.
  C) Abnahmebild `/media/oem/rcdaten/tmp/fusskoerper1218/auto/abnahme_auto.jpg` (Koerper-STL + vorher.stl, Foto | schattiert, 3 Richtungen, Profilschnitt).

## Stufe 2 Gestalt aus Foto-Silhouetten, 18.12. nachts (Zweig `fuss-koerper-1218`, nicht in Kette/Finder) {#vorkoerper-gestalt-1812}
- Werkzeug `tools/vorkoerper_gestalt.py` (Test `tools/test_vorkoerper_gestalt.py` G1-G6 im Schnelltest, Schwellen im Register): Zone (Lage aus der Wolke) ->
  Kameras reihum je 30-Grad-Richtung (Achse frei gegen das Modell) -> SAM-Umriss je Foto (Kasten = projizierte Zone, Plus = Zonenachse, Minus = Ring ausserhalb;
  kleinste der 3 SAM-Masken mit Plus-Punkten; Maske > 85 % der Zone = Wand mitgenommen -> keine Stimme) -> Sichthuelle 3 cm (Stoerer/Modell davor = unbekannt,
  Vetos <= max(1, 0,2 x innen), >= 3 Fotos aus >= 3 Richtungen) -> je Scheibe groesste Flaeche, Zonenrand beruehrt = nicht belegt -> Schichten (Dynamik, Mindestdicke
  0,07 m, Schraege nur bei Gewinn) -> `schichten` fuer `bauteile.vorkoerper_aus_json` (gestalt_quelle `vorkoerper_gestalt`, in FOTO_WERKZEUGE eingetragen).
  Wiederholung ohne SAM: `--huelle <name>_hull.npz`. Ausgaben `/media/oem/rcdaten/tmp/fusskoerper1218/auto/gestalt/`, Ergebnis Stock auch `modelle/schwabentor-1122/audit/vorkoerper_gestalt_stock.json`
  (NICHT im Generator verdrahtet - audit/fuss_koerper.json mit Picks bleibt aktiv).
- Brunnenstock (Zone x -9,6..-7,85 y 17,9..20,3 z 0..4,8; 14 Fotos, 11 Richtungen): 11 Schichten z 0,72-4,41 = Sockel (z 0,72-1,56, 0,80 breit, Ausladung 0,70-0,98),
  Schaft (1,74-3,15, 0,60-0,65 breit, Ausl. 0,68-0,84), Kranz (3,15-3,57, 0,95-0,99 breit, Ausl. 0,85-0,97), Aufsatz/Figur (3,57-4,41, verjuengt 0,95 -> 0,15).
  Kontrolle Picks: Schaft 0,61 breit / Ausl. 0,80 (Wolke 0,61 / 0,76); Kranz 1,02-1,21 / 1,08 (Wolke 1,04 / 1,04), z 3,22-3,49 (Wolke 3,25-3,75). Aufsatz fehlt in den Picks.
  Abnahmebild `/media/oem/rcdaten/tmp/fusskoerper1218/auto/abnahme_auto.jpg` (Foto | Auto rot | Picks, 3 Richtungen + Profil): Stufenkoerper statt Quader,
  Hoehen der Absaetze passen zum Foto. Fehler: Sockel-Keil (Fahrrad-Stoerer, Ausladung 0,70->0,98), Kranz ~10 cm zu flach, Figur nur als Kegelstumpf, unter z 0,72 nichts.
- Becken: NICHT gebaut - Huelle reicht in allen Scheiben bis an den Zonenrand (Seitenansichten von Fahrraedern verdeckt, nur Frontfotos begrenzen) -> Fotoauftrag
  2-3 Schraegansichten von Nord/Sued ohne Raeder (deckt sich mit P0-C-Fotoauftrag oben). Damit fehlt auch der Stock unter z 0,72 (hinter dem Becken).
- Eckanlauf SW: GESCHEITERT als Klasse "Anbau aus gleichem Mauerwerk hat keinen Umriss": SAM nimmt den ganzen Turmfuss (gleicher Stein, Verband) bzw. die weisse
  Nachbarwand; Zone liegt an der Ecke (Wandnormale mehrdeutig). Bild `.../gestalt/eckanlauf_masken.jpg`. Silhouette taugt nur fuer Koerper mit Fremd-/Materialgrenze
  gegen die Wand (Brunnen rot vs. Wand), fuer Anlauf/Sockel bleibt Kanten-Sweep bzw. Picks (fuss_koerper_messen).
- A) (Sichttest per erster_treffer, Engstellen, Anbau-Zeile, Rundkoerper-Kontrolle, kontrollen2.sh) NICHT begonnen.
- Nachtrag (Auftrag Hauptsitzung nach Bildpruefung): Sockel-Keil allgemein behoben durch Stoerrand - Stoermaske je Foto um 15 px (bei 1024 px, `VKG_STOER_RAND_PX`)
  erweitert, Pixel neben Fahrraedern geben keine Stimme; Reste werden je zusammenhaengendem Lauf (nicht je Schicht) verworfen. Gemessen: Vetos vor der Vorderkante
  unterscheiden den Sockel NICHT von guten Scheiben (Anteil Veto>=2 0,7-0,95 ueberall) -> kein Front-Veto-Kriterium. Folge: Stock jetzt erst ab z 1,41 gebaut
  (Sockel z 0,72-1,41 nicht belegt statt geraten), Kranz Ausladung 1,03 (vorher 0,97; Picks 1,08, Wolke 1,04) - die 10 cm kamen vom Stoerer, nicht von der 0,07-m-Grenze.
  Ergebnis `audit/vorkoerper_gestalt_stock.json` (Huelle `/media/oem/rcdaten/tmp/fusskoerper1218/auto/gestalt2/`), mit `ersetzt` = Pick-Schaft/Kranz und Annahmen.
- Generator-Schalter `VORKOERPER_AUTO=1` (Standard AUS, `bauteile.vorkoerper_aus_json`): Koerper aus `audit/vorkoerper_gestalt_*.json` ersetzen die genannten
  Pick-Koerper; Eckanlauf bleibt Picks (ANNAHME). Test G7: aus = Picks, an = ersetzt. Bau mit Schalter an: `.../gestalt2/bau_auto.sh` (Bau-Kopie `fusskoerper1218/repo`,
  alte Dateien in `gestalt2/repo_alt/`); Schalter aus = `fusskoerper1218/nachher.stl` (gleicher Code-Pfad ohne Variable).

### Nachtrag 18.12. spaet: Sockel, Becken, Anlauf (Nutzerauftrag "Brunnenstock so realistisch wie es geht")
- Pick-Rest (`bauteile.vorkoerper_aus_json`, nur mit VORKOERPER_AUTO=1): Teil eines ersetzten Pick-Prismas unter/ueber dem belegten z-Bereich der Auto-Koerper bleibt als ANNAHME (Beleg `rolle=bericht`). Stock: Pick-Schaft z 0-1,41 traegt den Silhouetten-Stock ab 1,41. Test G8.
- Kamerawahl nach Stoeranteil (`VKG_STOER_WAHL=1`, Standard aus): Stock mit 153502 statt 114006 -> Sockel z 0,72-1,29 belegt, aber Luecke 1,29-1,41, unterste Schicht u 1,10 (Beckenrand mit drin) und Kranz 1,03 -> 0,96. Nicht uebernommen. Daten `/media/oem/rcdaten/tmp/fusskoerper1218/auto/gestalt3/` (abnahme3.jpg).
- Becken/Eckanlauf per Silhouette (Stoerwahl an): Becken ungeschnitten bis Zonenrand (u 2,1; Seitensichten mit Fahrraedern 85-92 % Stoerer), Anlauf nur z 2,07-2,40. Silhouette fuer beide = Sackgasse ohne neue Seitenfotos.
- Becken-Picks nachgeprueft (Raster-Ausschnitte): R_B (153511) lag 60 px ausserhalb des Randes; korrigiert Rest 0,26 -> 0,18-0,20 m (Grenze 0,12). Weitere Tangenten (153215 links ok, 153502 rechts Rest 0,38 = falsch zugeordnet). Superellipse laeuft an die Grenze e=8 (Kasten) - widerspricht dem runden Rand auf 032. Ursache offen (Becken evtl. an den Sockel statt an die Wand angesetzt, oder Bauch breiter als Rand) -> nicht gebaut, Fotoauftrag: 4 Schraegansichten des Beckens auf Kniehoehe (je 45 Grad, ohne Fahrraeder), Draufsicht vom Rand.
