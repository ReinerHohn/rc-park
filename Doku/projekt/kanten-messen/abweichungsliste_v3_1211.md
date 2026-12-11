# Abweichungsliste Kette gegen V3 gegen Foto (11.12.2026, Planschritt P-J)

Lauf `kurz_20261210_230349` (Commit 698b75464, STL `repo/modelle/stl/schwabentor-1122_1-87.stl`), Handmodell `schwab_v3_1-87.stl`.
BAUWEISE vorher: 55/66 (`bauweise_stand.json` des Laufs). Nur gelesen, gerendert und verglichen (CPU, embree, nice 15). Am Modell wurde nichts geaendert.

Frage: Welches sind die groessten SICHTBAREN Abweichungen der Kette vom Foto, und was soll als Naechstes gebaut werden?
Ergebnis in einem Satz: An Dach, Traufe, Umgang, Uhr, Laterne, Rundturm, Nord-Portal, Durchfahrt-Decke und Nord-Vorbau-Ausladung liegt
die Kette am Foto richtig und V3 daneben. Die Kette liegt nur an wenigen, kleineren Stellen falsch. Die groesste davon ist der Sued-Torbogen
(rund statt spitz, Scheitel etwa 0,4 m zu tief). Danach folgen der fehlende Wandbrunnen am Sued-Fuss und die Proportion der Rahmenbalken am Nord-Vorbau.

## Verfahren
- Fotowahl: `tools/fotowahl.fotowahl` je Seiten-/Hoehenzone (aufl_max 5 cm/px, standort_min 3 m, Stoermaske an), nur Kameras mit
  `sfm_guete.klasse == "gut"` aus den K-Dateien (452 von 1351 Kameras, Klasse selbst geprueft). Fuer die Durchfahrt wurden die Kameras
  innerhalb des Grundrisses unter z 4 m gewaehlt, fuer die Seitensicht des Nord-Vorbaus der schraege Blick (cos 0,2-0,75).
  Gewaehlt: Nord `eigen__IMG_20261106_113025` + `_113017` (Sockel), Sued `commons_orig2__052` + `__218` (Sockel), Ost
  `eigen__eigen__IMG_20261123_153905_usb0`, West `commons_orig2__054`, Turmkopf `online2_orig__od_04` (altes Dia), Durchfahrt
  `eigen__IMG_20261106_113456` / `_113450`, Vorbau seitlich `video_frames_LMS3Va6psfY__vf_102_2` / `vf_107`.
- Bild je Foto: Foto mit Kanten von Kette (rot) und V3 (gelb), Abweichungskarte V3 gegen Kette (lila nur Kette, gruen nur V3, rot Kette
  > 30 cm vorn, blau Kette > 30 cm hinten), dazu bei den Ausschnitten beide Modelle schattiert. Die Flecken der Abweichungskarte sind in 3D
  verortet (Flaeche m2, z-Bereich, Seite) in `flecken_*.json`.
- Skripte und Ergebnisse: `/media/oem/rcdaten/tmp/abweichung_v3_1211/` (`skripte/wahl.py`, `vergleich.py`, `icp2.py`, `profil.py`;
  Bilder `dreier_*.jpg`, Ausschnitte `zoom/dreier_*_<bauteil>.jpg`). Eine Auswahl liegt in `abweichung_v3_1211/` neben dieser Datei.

## Massstab und Lage V3 -> Kette (Auftrag Koordinator: erst angleichen, dann vergleichen)
- Aehnlichkeits-ICP (Skala, Drehung um z, Verschiebung; getrimmt auf 70 %) von V3 roh auf die Kette, aus den Daten geschaetzt und nicht gesetzt:
  **Skala 1,0259 +- 0,0001** (5 Stichproben je 120 000 Punkte), Drehung 0,55 Grad, Median-Rest 0,12 m. Diese Transformation liegt allen Bildern zugrunde.
- Streuung ueber die Hoehe (Gesamtrahmen, je Band nachgefuehrt): z 0-18 m x0,998, z 18-37 m x1,006, z 37-53 m x1,027. Das obere Band ist
  ein Formunterschied (V3-Dach liegt am Foto zu tief, siehe unten) und kein Massstab.
- Zweiter Weg: V3 und Kette 1130d einzeln per ICP auf die dichte Wolke gelegt (`/media/oem/rcdaten/tmp/dv_rahmen_1201/rahmen.json`, V3 s 1,0347)
  und danach auf die heutige Kette gelegt (s 0,9966). Daraus folgt V3 -> Kette 1,0312. **BEFUND: Die beiden Wege liegen 0,5 % auseinander**
  (Wolken-Rahmen gegen Kettenrahmen). Bei 50 m Hoehe sind das etwa 0,25 m. Das liegt unter allen Punkten der TOP-Liste, eine Zahl wurde nicht gesetzt.
- Kette-k aus `tools/entscheidungen.json` (massstab.k 0,9697 +- 0,0093, Laser 0,9692) gilt laut `lesart` fuer Hoehe/Druck. Beide Modelle
  liegen im SfM-Kamerarahmen, darum geht k in diesen Vergleich nicht ein.
  ANNAHME: Die V3-eigene Skala (frueher DOM1-Laser) steht in keinem JSON, das ich gelesen habe. Den Abgleich "k / V3-Faktor gegen ICP-Skala" habe ich darum nicht gerechnet.
- Getrennt nach Art:
  (a) nur Massstab/Lage: gruene Bodenstreifen (V3 reicht 0,2-0,4 m unter z 0) in allen Bildern sowie die Restskala 0,5 % (s. o.). Diese Punkte sind nicht in der TOP-Liste.
  (b) echte Formunterschiede: alle Punkte unten.

## Formunterschiede, am Foto entschieden
Wer recht hat, steht am Ende jeder Zeile. Groessen stammen aus der Abweichungskarte (Flaeche, Median-Tiefenabstand) oder sind am Bild geschaetzt (ANNAHME).

Kette richtig, V3 falsch (V3 nicht nachbauen):
- Zeltdach Kopf alle Seiten, z 37,6-44,4: Kette liegt 0,8-1,1 m vor V3 (21-61 m2 je Bild). Am Foto folgt die rote Dachkontur samt
  Knick und Traufspitze der Silhouette (Nord `zoom/dreier_eigen__IMG_20261106_113025_dach.jpg`, Ost `..._153905_usb0_dach.jpg`,
  West `commons_orig2__054_dach.jpg`). Die gelbe V3-Kontur liegt innerhalb des Dachs (V3-Dach zu niedrig, Traufe zu kurz). → Kette.
- Umgang unter der Traufe, z 36-37,6: Kette offen und ~1,4 m zurueckgesetzt (blau, ~20 m2 je Seite). Am Foto dunkler Laufgang mit Pfosten,
  die Wandkrone liegt auf der roten Linie, gelb liegt 10-20 px tiefer. → Kette.
- Uhrscheiben Nord/Sued z ~31-34: V3-Ring liegt etwa ein Viertel des Durchmessers zu tief, der Ring der Kette deckt sich mit dem Foto. → Kette.
- Laterne/Haube z 46-49: V3 hat Krempe und Sockel breiter und tiefer (gruen). Bei der Kette passen die Krempe und die offene Pfostenlaterne. → Kette.
- Rundturm West (x 1,5 / y 22,8, z 0-14): Die Schaftkanten der Kette liegen auf dem Foto, V3 ist links breiter (gruener Streifen). → Kette (bestaetigt den Zweig a77657e7680655cf9).
- Nord-Portal (Spitzbogen) z 0-6,7: Kette spitz mit Scheitel am Foto (`zoom/..._113017_nordbogen.jpg`), V3-Bogen deutlich tiefer. → Kette.
- Bilder hier: `abweichung_v3_1211/nord_dach_113025.jpg` (Dach/Umgang/Uhr/Laterne), `durchfahrt_decke_113450.jpg`.
- Durchfahrt-Decke z ~5-6: Die Deckenkante der Kette (rot) liegt am Foto auf der Kante Wand/Holzbalkendecke (`zoom/..._113450_innen.jpg`).
  V3 schliesst 1,4 m tiefer (blau, 17-18 m2). → Kette.
- Nord-Vorbau Ausladung z 12-16: Die Kette baut Pfosten und Rahmen 1,3-1,5 m vor der Wand (x max 4,86 bei Wand 3,38). V3 hat dort nichts
  ueber 0,2 m (x max 3,57). In der Seitensicht `vf_107` stehen die Pfosten deutlich vor dem Wandbild. → Kette.
- Gurtgesims Sued z 27,2: Die Kette hat ein vortretendes Band (0,34 m, 4 m2), das Foto zeigt das Sandsteinband. V3 ist dort glatt. → Kette (das Mass ist nicht geprueft).

Kette falsch oder beide falsch (Bauauftraege, gerankt nach Sichtbarkeit = Flaeche x Abweichung im Gesamtbild):
1. **Sued-Torbogen: rund statt spitz.** Seite Sued (f01), z 4,0-6,7, lichte Breite 4,37 m. Die Kette hat Kaempfer 4,00 und Scheitel 6,28
   (elemente.json `Tordurchfahrt Fassade f01 (spitz, automatisch erkannt)`, Bauweise *katalog*, OWLv2) und baut damit einen fast runden Bogen
   (Stich 2,29 bei halber Breite 2,18). Das Foto `commons_orig2__218` / `__052` zeigt einen deutlichen Spitzbogen mit Keilsteinring, der
   Scheitel liegt etwa 40 px ueber dem der Kette, bei 1,04 cm/px also ANNAHME ~0,4 m (+-0,15 m; Pixelschaetzung, nicht trianguliert). Das passt zu
   `modelle/WEG_HAND_ZU_KETTE.md` (Sued-Scheitel 6,69). V3 ist ebenfalls rund und liegt noch tiefer. Abweichungsflaeche ~1 m2 Bogenzwickel, dazu
   der falsche Bogencharakter an der meistfotografierten Seite. Wer recht hat: beide falsch, die Kette naeher. Quelle: vorhandene Fotos reichen
   (Sued-Strassenfotos 052/190/191/217/218, Nord-Seite zeigt das Rezept). Bild `abweichung_v3_1211/sued_torbogen_218.jpg`.
2. **Wandbrunnen / ausladender Fuss vor der Sued-Wand.** Seite Sued, x ~ -7,9, y 17-21, z 0-3,5, Ausladung ~0,8 m (Mass aus
   `finder_fuss_koerper_1210.md`). Im Foto `commons_orig2__052` steht links vom Tor ein Steinkoerper mit Nische/Becken. Er fehlt in Kette UND V3.
   Flaeche ~2-3 m2 Ansicht. Wer recht hat: beide falsch. Quelle: Die vorhandenen Fotos sehen ihn nur teilweise (Tram, Baum und Schildmast
   verdecken ihn, S04 fand 0 Belege bei 11-13 sehenden Kameras). Es ist also **ein Fotoauftrag noetig** (frontal und zweimal 45 Grad,
   ohne Tram). Bild `abweichung_v3_1211/sued_fuss_052.jpg`.
3. **Nord-Vorbau Oberteil: Rahmenbalken zu massig, Vordach-Form.** Seite Nord, z 16-19, Breite ~8,3 m. Der obere Kastenbalken der Kette ist
   im Seitenbild `vf_107` etwa 2-3x so hoch wie der dunkle Balken unter dem gruenen Dach (Foto ~0,25 m, Kette ~0,6 m; ANNAHME Pixelschaetzung).
   In `vf_102` steht die linke Stirn ~50 px vor der Traufkante des Fotos, in `vf_107` passt sie. Das ist also unsicher. Das geschweifte
   (glockenfoermige) Vordach der Kette liegt 0,44 m (Median) vor V3, Flaeche 17,9 m2. Die Gratlinie ist in keinem Modell als Kante sichtbar,
   darum habe ich die Form nicht entschieden. Wer recht hat: offen, der Beleg spricht leicht gegen die Balkenhoehe der Kette. Quelle: vorhandene
   Fotos reichen (Seitensichten `LMS3Va6psfY vf_096-112`, Nord 113017/113025). Bild `abweichung_v3_1211/nord_vorbau_vf107.jpg`.
4. **Nord-Galerie-Konsolen z 9,9-10,5:** Die Kette liegt 1,2-1,3 m hinter V3 (blau, 5 m2). Die Konsolen der Kette sind lange Schraegstreben,
   am Foto sind es kurze Kragkloetze unter dem Kasten. Wer recht hat: am Foto eher keiner der beiden. Das Mass ist nicht geprueft.
   Quelle: vorhandene Fotos (Nord nah 113017, Seitensichten).
   NACHTRAG 11.12. (P-J): am Foto Kragbalken + EINE Kopfstrebe je Konsole - Bauart der Kette richtig, V3 falsch; Kettenfehler = Doppelstrebe, Schalter
   `GALERIE_STREBE_EINE` (Standard aus, Finder neutral) - [galerie_konsolen_1211](galerie_konsolen_1211.md).
5. **Sued-Fenster z ~22-23 (ueber dem Georgsbild)** und **Nord-Rundbogenfenster z ~23:** Leibung/Sohlbank der Kette weichen 0,3-0,6 m
   von V3 ab (je < 1 m2). Wer recht hat: nicht entschieden, klein.

Damit gibt es nur 2 sichere und 3 unsichere Punkte, bei denen die Kette falsch liegt. Die Liste "TOP 8" ist bewusst nicht aufgefuellt,
weil die uebrigen grossen Flecken alle V3-Fehler sind.

## Fehlersucher-Luecke (Skill fehlersucher-luecke, nur Befund, kein Fix in diesem Auftrag)
- Sued-Torbogen: Der Finder SAH ihn (Befund 65 `zuviel_kante` am Ort [-7,49 17,14 4,97], Abweichung 0,33 m), stufte ihn aber mit S 0,21 auf Rang 65 von 123.
  Klasse "gesehen, aber zu klein gewichtet": Eine falsche Bogenform ergibt nur einen duennen Kantenstreifen, ihre Flaeche zaehlt kaum.
  Vorschlag: Bogenscheitel-Pruefung als Formklasse (Kaempfer/Scheitel/Stich je Oeffnung aus Fotokanten gegen das gebaute Profil) statt Kantenflaeche.
- Wandbrunnen: schon bekannt (M1 `fehlt_koerper`, S04). Der Finder bleibt mangels freier Sicht blind.
- Hinweis: In den Bestenlisten-Regionen (Nord x2,8 z4,5: 240 m Kante; Sued-Traufe z38: 166 m) zeigt sich am Foto kein grober Formfehler der Kette
  (Dach/Traufe passen, Nord-Portal passt). Die Kantenlaenge der Bestenliste misst dort eher Relief/Quader als Gestalt.

## Ungeprueft / unsicher
- Groessen der Kette-falsch-Punkte 1, 3 und 4 sind am Bild geschaetzt, nicht trianguliert (ANNAHME je Punkt angegeben).
- West- und Ost-Fuss liegen im Schatten bzw. hinter Baum und Nachbarhaus und wurden nicht beurteilt. Die Ost-Fassade unter z ~25 m ist vom Haus zum Schwabentor verdeckt.
- Das Turmkopf-Foto `od_04` ist ein altes Dia (Zustand evtl. anders) und wurde nur zur Gegenprobe benutzt.
- Die Kantenfarbe der Modelle bricht an Knicken unter 30 Grad (Vordach-First). Darum gibt es fuer den Nord-Vorbau zusaetzlich die schattierten Bilder.
