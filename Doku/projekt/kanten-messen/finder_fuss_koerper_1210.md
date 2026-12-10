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
