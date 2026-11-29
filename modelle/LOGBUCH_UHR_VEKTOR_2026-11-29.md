# Logbuch Turmuhr als Vektor-Baukasten mit Rueckprojektions-Tor, 29.11.2026 (Agent im Worktree)

Anlass: Nutzerentscheid 29.11.2026 17:10 "Baukasten ist erlaubt ... wenn wir das 3D-Modell ins Kantenmodell rueckprojizieren und es gut passt" (Memory
feedback-baukasten-erlaubt-mit-rueckprojektion). Befund Stand 1129 032940 `audit/neben_detail_uhr_f00.jpg`: Ziffern/Zeiger aus der Zeichenmaske der Fotos
(uhren_wandbild.zifferblatt_aus_fotos -> relief_einsatz.koerper_uhr) zerrissen - Minutenzeiger in Stuecken, Sonne/Stern als Kruemel.

## Gebaut (Code, generisch)
- `tools/uhren_wandbild.py vektor_mass(npz)`: alles aus der Zeichenmaske gemessen - Drehsinn (Korrelation der Zeichenmasse je 30-Grad-Sektor mit der Strichzahl
  I..XII fuer beide Drehsinne; Stand: +1 mit 0,95 gegen 0,37-0,39), Ringbaender (radiales Profil), Ziffernband r0/r1 (Stand f00 1,77-2,36 m, f01 1,72-2,31 m),
  Zifferbreiten je Sektor -> kleinste Quadrate fuer Strichbreite b / V-X-Breite wv / Abstand s (f00 0,086/0,254/0,059, f01 0,089/0,238/0,051; robuster Ausreisser
  "I" f00 = Kabel), Zeiger: Sonne = dickste Stelle (Abstandstransformation) -> Stundenwinkel 348 Grad (beide Uhren; Minute 188 bzw. 241 Grad = 11:31 / 11:40,
  Stundenzeiger passt zur Minute), Mond auf der Gegenachse, Pfeil, Nabe, Schaft.
- `tools/uhren_wandbild.py druck_pruefung`: Inseln < 1 mm^2, Stege < 0,8 mm (Oeffnung 0,9 d_min, Anteil > 2 %), Zeiger in mehr als einem Teil = ROT.
- `tools/bauteile.py zifferblatt_vektor_flaeche(V)`: Baukasten = nur Glyphenform (I/V/X-Striche, IIII), Striche/Abstaende >= d_min, Sichel/Sonne/Pfeil, am Ende
  Oeffnung 0,9 d_min; `relief_einsatz.koerper_uhr(G=...)` baut daraus denselben Hoehenaufbau (Ring 10 cm, Feld 6 cm, Zeichen +7 cm) - ein Koerper, Geschlecht 0.
- `tools/uhr_variante.py`: Tor. `--messen` = Kettenstufe `bauplan_uhren_variante` (nach bauen_mit_bauplan): Messbauten UHR_VARIANTE=vektor/raster, dreiervergleich
  --nur_zonen uhr_ (sigma_ref raster, gleicher Fotosatz), Vektor nur bei F1 >= Raster - 0,01 UND druckbar; Felder variante/f1_vektor/f1_raster/f1_fotos in
  audit/uhren_auto.json; Generator (`bauteile.uhren_aus_json`) liest 'variante'. Teilbau-Karte 'uhr' um die Stufe erweitert.
- Test `tools/test_uhr_variante.py` (Schnelltest): Drehsinn +-1, Zeiger, Mond, Zifferhoehe/Strich aus synthetischer Maske; Vektor druckbar + ein Koerper;
  ROT: zerrissener Zeiger, Kruemel, Haarstriche; Tor-Regel; echter Stand: Raster f00/f01 ROT, Vektor gruen.

## Druckbar am Stand 1129 032940 (Raster 1 cm, 1:87)
- f00 Raster ROT: 1 Insel < 1 mm^2, Zeiger in 6 Teilen, Stege 1,3 %; Vektor gruen: 0 Inseln, 1 Zeigerteil, Stege 0,5 %.
- f01 Raster ROT: Zeiger in 2 Teilen, Stege 0,7 %; Vektor gruen: 0 Inseln, 1 Zeigerteil, Stege 0,4 %.
- Lehre: Steg-/Inselzahl allein faengt die zerrissene Raster-Uhr nicht (f01 haette bestanden) - zerrissen heisst Zeiger in Stuecken -> Zeigerteile-Kriterium.

## Rueckprojektion (Pod)
(folgt)

## Sackgassen / Zeitfresser
- Pod-Teilbau mit Worktree-Code VERWEIGERT: fassaden-Werkzeuge (tiefe_lokal, fassade_ortho, fehlteile_finden) seit dem Stand geaendert, Gruppe nicht teilbar ->
  Code-Wurzel /media/oem/rcdaten/tmp/uhr_vektor_1129/code = Worktree-tools mit diesen drei Dateien im Standstand.
- Geteilter Stand auf dem Pod ab 16:10 Pod-Zeit NICHT mehr eingefroren (repo/modelle/stl/*.stl durch Verknuepfung nach /workspace/mess1129/stl_sha ersetzt,
  vermutlich pod_messen.sh eines anderen Agenten mit --stl auf die Stand-STL) -> eigene Standkopie per harten Links (cp -al) + echte STL.
- Glyphenbreite zuerst ueber Zeilen konstanter Radialprojektion gemessen: der Randwulst schneidet diese Zeilen schraeg -> ganze Sektorbreite (1,1 m). Loesung:
  Kreise ueber das VOLLE Umfangsprofil (> 1,6 x Plateau) ausschliessen.
- Mond zuerst per Oeffnung gesucht: Sichel duenner als die Oeffnung verschwand (f01); Pfeilspitze des Minutenzeigers lag im Suchfenster (f00). Jetzt Querbreite
  entlang der Gegenachse, erster Lauf breiter als 2,5 x Schaft, Minutenzeiger samt Pfeil ausgenommen.
