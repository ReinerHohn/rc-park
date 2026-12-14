# Tore Fotowahl: Posenguete und Herkunft (festgelegt 14.12.2026, Plan G1, Zweig fotowahl-qualitaet-1214)
Verwandt: tools/ecken_fotowahl.py, tools/ecken_klickseite.py, tools/ecken_peilung.py, tools/test_ecken_fotowahl_pose.py, regel_lesbar.md, README.md.

Befund (Messung Klickseiten L3/B3/R4): die Fotowahl prueft Sicht, Spreizung, Gruen, Struktur, aber nicht die Posenguete. `commons_orig2__082` (Ampel im Ausschnitt,
Kandidatenpunkte auf deren Gehaeuse) steht in allen drei Seiten. Klasse "Kamerawahl ohne Sicht" (klassen-absicherung 4). kamera_kanten_guete (M1c) misst die Web-Fotos
mit Pose aus kamera_verfeinern NICHT (K-Datei ohne `bild`), also keine Vorab-Messung vorhanden.

- T1 Test tools/test_ecken_fotowahl_pose.py (synthetisch, erst rot, dann gruen): Foto mit Pose nur an 1 Wand, Foto mit Restfehler ueber Schwelle und SfM-schlecht werden
  verworfen, ein gut belegtes Web-Foto (Herkunft dl_/commons, 3 Waende, kleiner Rest) und ein Buendel-Foto bleiben; Ausgabe nennt Grund und Herkunft.
- T2 Real (Kurzkette 20261213_003812, Kandidatengruppen L/B/R): Filter verwirft commons_orig2__082 UND laesst >= 3 Fotos je Ecke, die das Objekt zeigen (benannt);
  Sichtpruefung des Kontaktbilds der gewaehlten 12 Ausschnitte: kein Fremdobjekt.
- T3 Seiten neu L4.html, B4.html, R5.html (alte bleiben) in /media/oem/rcdaten/tmp/klickseite_1214/; Seitenkopf nennt "Filter: N Fotos wegen Pose/Herkunft verworfen" mit Gruenden; Kontaktbild JPG < 500 kB.
- T4 tools/schnelltest.sh (nur wenn kein anderer Lauf), baum_erzeugen, test_schwellen_beleg, test_eine_fotowahl, test_temp_ordner gruen.
- Grenze: Herkunft allein schliesst nie aus (Web-Fotos mit belegter Pose bleiben); Rueckfall nie still.
