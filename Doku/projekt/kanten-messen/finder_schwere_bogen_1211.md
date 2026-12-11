# Finder-Luecke Sued-Torbogen: "gesehen, aber zu klein gewichtet" (P-J, 11.12.2026)  ← [kanten-messen](../kanten-messen.md)

Befund: Sued-Torbogen f01 im Lauf `kurz_20261210_230349` (Commit 698b75464) fast rund statt spitz (Kaempfer 3,997 / Scheitel 6,284, Foto 6,84).
Der Abweichungsfinder fuehrte ihn nur weit unten. Fix des Bogens selbst: [sued_torbogen_1211](sued_torbogen_1211.md).
Zweig `worktree-agent-a7a56399ffec3c505`. Daten: `/media/oem/rcdaten/tmp/finder_bogen_1211/` (Laeufe `neu_alt`, `alt_alt`, `neu_nach`, `alt_nach`,
`diag`, `kt_alt`, `kt_nach`; Logs `*.log`).

## Reproduktion (alter Stand, Rohdaten)
- `repo/modelle/schwabentor-1122/audit/abweichungen_liste.json` des Laufs (finder_version 3c724cd94f0f, 160 Kameras, 123 Befunde, 22 davon `ungeprueft`):
  Befund id 66 `zuviel_kante` mitte [-7,49 17,14 4,97], Kasten y 16,94-17,34 / z 4,57-5,27, S 0,208, Quote 0,31 (8 von 26 Fotos), Flaeche 0,136 m2,
  abw 0,329 m. Listenplatz 66 von 123; nach reiner Schwere unter den 101 bewerteten Platz 68. (Die Angabe "Rang 65" im Bericht ist der 0-basierte Index.)
- Nullkontrolle des Lineals: derselbe Finder-Code mit `--schwere_streifen` auf derselben STL und demselben Fotosatz (`alt_alt`) gibt alle 123 Befunde
  identisch (S-Summe 54,46 = 54,46, Rangaenderung 0).
- Weitere Flecken am Bogen: id 62 `umriss_innen` Gewaende y 17,34 z 2,7-4,6 S 0,217 (Platz 64), id 63 `zuviel_kante` z 8,2-9,9 S 0,213.

## Ursache (an den Rohdaten belegt)
1. Der Finder sah NUR die Flanke am rechten Kaempfer (id 66, Kasten 0,4 x 0,7 m), nicht den Scheitel, wo das Modell am weitesten danebenliegt.
   Restkarte des Laufs (`restkarte.zellen`, 0,8-m-Zellen an der Suedwand x -7,9): Scheitelzellen y 13,2-16,4, z 5,6-6,4 haben `zuviel` im Mittel nur
   0,08-0,10 m (Zellen mit 19-50 m Kantenlaenge) - die runde Innenkante des Modells deckt sich im Bild mit einer echten Fotokante.
   Grund (Doku sued_torbogen): die Innenkante wurde aus der Hinterkante der Stirnlaibung (0,75 m tief) gebaut; von der Strasse aus liegt diese
   Kante durch Parallaxe genau dort, wo das Modell seine runde Kante hat. Die Abweichung ist ein TIEFEN-Fehler, im Bild nur ~ Toleranz gross.
   Fotobild `diag/diag/fotos/commons_orig2__218.jpg` (Finder-Aufloesung 853 x 1280, ~3 cm/px): Modellbogen liegt ~7 px (0,2-0,3 m) unter dem
   Fotoscheitel, kein Fleckpixel am Scheitel (tol_px >= 6,7).
2. Schwere-Formel: die Flaeche eines KANTENflecks war Linienpixel x 3 px = 3 x Laenge x (m je px) - sie wuchs mit dem KAMERAABSTAND.
   Tor, Fuss und Durchfahrt werden nah (1,5-3 cm/px), Dach/Umgang/Laterne nur fern (5-8 cm/px) fotografiert: gleiche Kante, Faktor bis 4 in der Flaeche.
3. Beschriftung: `element_ids.aktiv false` ("keine Bauschritte <stl>.schritte.npz") - alle Bogenflecken heissen `feinrelief_z0-100`, nicht
   Tordurchfahrt f01. Keiner liest sie als Torbogen. (Nicht behoben, siehe Offen.)

## Fix (generisch, alle Kantenarten, kein Bauteil-Code)
- `SCHWERE_KANTENFLAECHE` in `tools/abweichungsfinder.py`: Schwere-Flaeche eines Kantenflecks = Kantenlaenge m (Summe m je px) x Toleranzband TOL_M.
  Mindestfleck und Buendeln nutzen weiter die alte Flaeche, die Befundmenge bleibt gleich. Ausgabe `flaeche_schwere_m2`. `--schwere_streifen` = altes Lineal.
  Keine neue Zahl: TOL_M ist schon im Register.
- VERWORFEN (gemessen): Laenge x Abweichung (Flaeche zwischen den Kanten). Rauschflecken ohne Partnerkante liegen an der Kappe 3 x Toleranz und
  wuchsen staerker als echte Fehler (test_abweichung_bogen_umriss: Rauschfleck 0,12 -> 0,35, Torbogen-Fehler nur 0,15 -> 0,32, Gegenprobe G rot).
- Test `tools/test_finder_schwere_kantenflaeche.py` (im Schnelltest): K1 gleiche Kante nah/fern gleiche Flaeche (alt 3,97 x), K3 gleiche Gruppe nah/fern
  gleiche Schwere (alt 1,99 x). Rot mit `RCPARK_TEST_ALTES_LINEAL=1` (K1, K3), gruen mit neuem.
- Tests, deren Schwellen in alten Einheiten stehen und die die ALTE Luecke belegen, laufen mit `--schwere_streifen`: test_abweichung_bogen_umriss L/A,
  test_abweichung_fuss_koerper K0 (dort meldet der Standard-Finder mit neuem Lineal schon zuviel_kante S 0,46 am fehlenden Koerper).

## Messung gepaart (gleiche STL 0b7bad34, gleicher Fotosatz, 160 Kameras)
- Alt (`alt_alt`) -> neu (`neu_alt`): S-Summe 54,46 -> 59,54; Befunde 123 = 123; Rangaenderung gepaart Median 3, max +17 / -11.
- Nach Hoehe: z 0-12 im Mittel 2,4 Plaetze hoeher, z 12-30 0,2, z 30-60 2,8 Plaetze tiefer (Abstandsfehler behoben: Nahes steigt).
- Alte Top 20: alle in den neuen Top 22 (groesste Faller versetzt Ost z 37 von 14 -> 22, 13 -> 20). Kein grosser Fleck verloren.
- Sued-Torbogen: umriss_innen Gewaende 64 -> 60 (S 0,217 -> 0,288, obere Haelfte), zuviel_kante Kaempfer 68 -> 75 (S 0,208 -> 0,203, Fotos fern),
  fehlt_kante Laibung innen 38 -> 28, 47 -> 39.
- Alter Stand gegen Bogen-Fix (STL `sued_bogen_1211/stl_nachher.stl`, Teilbau-Kopie, nicht ein main-Lauf), Kasten Stirn-Bogen (x -8,5..-7,3,
  y 11,5..18,5, z 2,5..8): altes Lineal 0,425 (2 Befunde, Rang 64/68) -> 0,296 (3 Befunde, Rang 77/86/101); neues Lineal 0,491 (Rang 60/75) -> 0,340
  (Rang 82/86/101). In beiden Linealen kleiner, die Kaempfer-Flecken verschwinden.
- ZIEL NICHT ERREICHT: der Bogen kommt nicht in die Top 20. Die Gewichtung kann nur verstaerken, was gesehen wird - und der Scheitelfehler ist im
  Bild unter der Toleranz (Ursache 1).

## Erkundung Tiefen-Sweep an Modellkanten (nicht im Code)
- `kantentiefe` mit Quellen bis an die Modellkanten (KT_RAND_PX -1,5) und 5-mal dichter (2000 Punkte je Foto, KT_MIN_PUNKTE 10), 66 Fotos um den
  Bogen: alter Stand 111 345 Punkte, 0 Befunde, keine verworfene Gruppe am Bogen; neuer Stand ebenso 0. Mit diesem Fotosatz und 1280 px gibt
  die Mehrbild-Tiefe am Bogen kein Signal.

## Offen
- Tiefenfehler einer Kante, die im Bild auf einer echten Fotokante anderer Tiefe liegt (Laibungs-Hinterkante): braucht Messung in voller
  Fotoaufloesung (Nahfotos 1 cm/px) oder eine Kanten-Tiefenprobe nur mit Nahkameras - Entwurf, nicht gebaut.
- `element_ids` in der Kurzkette inaktiv (keine `.schritte.npz`): Befunde tragen Zonen-Namen statt Bauteil.
- Lineal gewechselt: `finder_bezug.json` (Bestand) und Rauschband `tools/abweichung_rauschen.json` (noch Finder 8c12d061a040 vom 06.12., passt schon
  heute zu keinem Lauf) nach dem Merge neu einfrieren; bis dahin meldet `kurzkette` "FINDER-CODE GEWECHSELT".
