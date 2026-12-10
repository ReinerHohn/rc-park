# Rundturm rechts (P-J, 11.12.2026): Diagnose am Foto, gemessen statt gebaut

Auftrag: Planschritt P-J (plan_befunde_2026-12-10). Befund aus dem Review: Im Bild `audit/neben_eigen__IMG_20261106_113231.jpg`
(Lauf kurz_20261210_230349) steht der weisse Rundturm mit grauem Kegeldach nur als weisser Streifen.
Synonyme: Rundturm, Treppenturm, rund0, Rundkoerper, Kegeldach, Zinnfiguren-Klause, abgeflacht, Kappung, Streifen.

## Ergebnis: Der Turm fehlt nicht und ist nicht falsch bemessen
- Im Modell steht `rund0`: Achse x 1,48 / y 22,81, Schaft r 1,67, z 0 bis 12,02, Kegeldach mit Traufe 11,90 (r 1,93), Spitze 14,00,
  Kugel 15,2. Dazu kommen 5 Abflachungen (Kappungen): Sektor 1,6 Grad (Tuerseite, Quelle Fotokanten, 1,45 m vor der Achse) und
  Sektoren 165, -180, -165 und -150 Grad (Quelle Foto-Textur). Waagrechte Schnitte: `schnitt_vorher.png`.
- Der "Streifen" entsteht durch die Blickrichtung. Kamera 113231 (SfM-Klasse grob, 27 m entfernt) sieht den Turm hinter der Ecke
  des Hauptturms. Im Foto ist er dort ebenso schmal. Sichtbare Breite bei z ~8 m: im Foto 140 px, im Modell 130 px (Ausschnitt mit
  70 px/m, also etwa 14 cm Unterschied). Diese Kamera sieht fast nur die Tuerseiten-Abflachung. Sie ist eben und wird darum
  gleichmaessig hell schattiert. An ihren Raendern hat sie harte Knicke (bei etwa +-30 Grad). Das ergibt den Streifen-Eindruck.
  Bild: `vorher_113231c.jpg` (links Foto mit roten Modellkanten, rechts Modell schattiert).

## Messungen (Fotowahl, foto_mass --tri, Kantenabstand)
- Fotowahl: `tools/fotowahl.py` mit Volumenzone um den Turm, 397 Kandidaten. Gewaehlt wurden 114013, 113536, 114037, 114125,
  114114 und 114059. Die Blickrichtungen um die Turmachse liegen bei 160, 8, 87, 34, 44 und 69 Grad. Drei davon liegen mindestens
  60 Grad auseinander (8, 87, 160).
  Ausgeschlossen wurden: 159 zu fern, 48 unscharf (z. B. 114101 und 153419 mit 1,5 px = 2,1 x des scharfen Quartils), Serienbilder
  gleicher Standort (z. B. 114003 neben 114013, 050 neben 051), 113231 auf Rang 45.
  FALLE: 5 der 6 gewaehlten Fotos haben die SfM-Klasse grob. Die Fotowahl prueft nur `kamera_m` (rms) und nicht die Klasse.
  Zwei-Foto-Schnitte nur aus grob-Kameras lagen etwa 7 cm neben den Kettenpunkten (siehe unten).
- Triangulation (`modelle/schwabentor-1122/messprotokoll/M-rundturm-001..010`):
  - Knauf-Mitte: P (1,471 / 22,917 / 15,221), 3 Fotos, Strahlabstand <= 2 cm. Modell: Kugel z 15,2 auf der Achse (1,48 / 22,81).
    Das Modell liegt 0,11 m in -y daneben, die Hoehe stimmt.
  - Kegelspitze: z 14,15 +-0,16 (3 Fotos). Modell 14,00.
  - Schild-Stufe Tuerseite: P (2,957 / 23,417 / 3,33), 4 Fotos einschliesslich der gut-Kamera 114101, Strahlabstand <= 1,6 cm.
    Abstand zur Achse 1,597 m bei Azimut 22 Grad. Das Modell hat dort 1,55 (eben), der Kreis haette 1,667.
  - Tuerblatt unten: x 2,911 (1,43 vor der Achse), z 0,31, +-0,09. Das ist die Ebene des zurueckliegenden Tuerblatts. Sie
    stimmt mit der Kettenkappung von 1,45 ueberein (Quelle Gewaende-Kanten in `audit/fotokanten_punkte.json`).
  - Schlitzgitter Tuerseite z 7,86 und z 4,89: 1,53 bzw. 1,56 vor der Achse. Gemessen nur aus 2 grob-Fotos. Die Kette misst die
    Lochkanten derselben Schlitze bei 1,46-1,49. Ein Gitter kann nicht vor seiner Lochkante liegen, also haben diese Paare etwa
    7 cm Versatz.
- Umriss/Kantenabstand je Bildzeile: Fotokante gegen die Modellkante derselben Kamera, im entzerrten Bild
  (`kantenabstand_vorher.txt`, `kantenabstand_114003.txt`):
  - Umriss am Turm in 114037 (gut), 113536 und 114059 rechts: 13 Zeilen mit 0 bis +6 cm.
  - 114059 links: -6 bis -10 cm. Ungeklaert, ob das der Turm ist oder die Ecke des Hauptturms davor.
  - 114003 (gut) und 114013 (grob) vom selben Standort, Azimut 160 Grad: Die Anschlusskante des Turms an die +y-Wand des
    Hauptturms liegt im Modell 20-21 cm innen (je 2-3 Zeilen). Auf der linken Seite ist das Modell 7-9 cm schmaler.
    Das ist die groesste gemessene Abweichung. Sie liegt auf der Seite, die das Foto 113231 nicht zeigt.
- Kantenueberlagerung auf 9 Fotos: `wahl6_vorher.jpg` (6 Fotos), `vorher_1.jpg` (6) und `flat_x.jpg` (3, streifend auf die
  Tuerseite). Umriss, Traufe, Kegel, Schlitze und Tuer liegen auf den Fotokanten. Zu viel sind nur die senkrechten Knicklinien der
  Abflachungen, etwa in 113536 links und rechts der Tuer. Das Foto zeigt dort keine Kante: Das Helligkeitsprofil ueber den Turm
  faellt in Zeile 300-1300 gleichmaessig von 186 auf 175 (`kontrast_113536.jpg`).

## Was noch falsch oder ungeprueft ist
1. Anschluss an der +y-Wand (Azimut etwa -120 Grad): das Modell liegt 20 cm innen (2 Kameras vom selben Standort). Ursache offen:
   Der Turm koennte dort voller sein (Textur-Kappung bei -150 Grad, d -0,11), die +y-Wand koennte falsch liegen, oder
   `rund_anschluss` hat den Schaft um 0,18 m verschoben. Naechster Schritt: Zwei-Foto-Punkte an der Anschlusskante mit
   gut-Kameras aus zwei Standorten.
2. Harte Knicke an den Kappungsraendern: Das Foto zeigt keine Kante. Ob der Querschnitt eine gleichmaessige Abplattung statt
   Sehne plus Knick ist, ist nicht gemessen. Kein Umbau ohne Messung (ANNAHME waere die Form des Uebergangs).
3. Die Traufhoehe ist nicht trianguliert. Ein eindeutiger Punkt an der Traufe war in 2 Fotos nicht zuordenbar. Belegt ist nur
   die Ueberlagerung (Traufe und Kegel liegen in 6 Fotos auf der Fotokante).
4. Achse 0,11 m in y daneben (Knauf). Kleiner als die Abweichung von 0,2 m an der Anschlusskante.

## Lehre
- "Bauteil sieht im Nebeneinander-Bild falsch aus" zuerst mit roten Modellkanten aus mehreren Richtungen pruefen. Das
  Schattenbild einer einzigen grob-Kamera mit Verdeckung ist kein Formbefund.
- Zwei-Foto-Triangulation nur aus SfM-grob-Kameras: vorher gegen einen gut-Punkt oder einen Kettenpunkt pruefen. Hier lag der
  Versatz bei etwa 7 cm.
- Werkzeuge der Runde (Arbeitskopien, nicht in tools/): /media/oem/rcdaten/tmp/pj_rundturm_1211/{overlay.py, kantenabstand.py,
  tri.py, schnitt.py}.
