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
