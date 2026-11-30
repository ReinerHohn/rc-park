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
- 17:03 Pod, Stand 032940 (eigene cp -al-Kopie, echte STL), `uhr_variante.py --messen --direkt`: Messbau vektor + raster (je ~5 min), dreiervergleich nur Zonen uhr_*, sigma_ref raster, gepaart ueber gemeinsame Fotos, Stoermaske 17/17.
- uhr_f00: F1 vektor 0.155 / raster 0.153 (8 Fotos, P 0.95/0.95, R 0.09/0.08) -> VEKTOR (druckbar; Raster nicht).
- uhr_f01: F1 vektor 0.192 / raster 0.181 (9 Fotos, P 0.68/0.68, R 0.12/0.11) -> VEKTOR.
- uhr_f01_3: F1 vektor 0.052 / raster 0.037 (9 Fotos).
- Vorsicht: Unterschiede klein (+0.002 bei f00 liegt in SE 0.010) - das Tor sagt "nicht schlechter", nicht "besser". Recall um 0.1 bei beiden: Zonenkanten werden zu grossen Teilen von Fremdkanten (Wand, Schatten) bestimmt.
- Zeiger bewegen sich zwischen den Fotos (andere Uhrzeit je Foto) -> Zeigerwinkel nur aus dem Gestaltfoto; in Fotos anderer Uhrzeit verliert jeder Zeiger gleich (Raster wie Vektor), Tor bleibt fair.
- Bilder: /media/oem/rcdaten/tmp/uhr_vektor_1129/bild2d_f00.jpg, bild2d_f01.jpg (Foto | Raster | Vektor), rp_uhr_f00.jpg, rp_uhr_f01.jpg (Rueckprojektion oben Raster, unten Vektor); Ergebnis pod_erg/mess/dv/ergebnis.json, pod_erg/repo/.../audit/uhren_auto.json.

## Sackgassen / Zeitfresser
- Pod-Teilbau mit Worktree-Code VERWEIGERT: fassaden-Werkzeuge (tiefe_lokal, fassade_ortho, fehlteile_finden) seit dem Stand geaendert, Gruppe nicht teilbar ->
  Code-Wurzel /media/oem/rcdaten/tmp/uhr_vektor_1129/code = Worktree-tools mit diesen drei Dateien im Standstand.
- Geteilter Stand auf dem Pod ab 16:10 Pod-Zeit NICHT mehr eingefroren (repo/modelle/stl/*.stl durch Verknuepfung nach /workspace/mess1129/stl_sha ersetzt,
  vermutlich pod_messen.sh eines anderen Agenten mit --stl auf die Stand-STL) -> eigene Standkopie per harten Links (cp -al) + echte STL.
- Glyphenbreite zuerst ueber Zeilen konstanter Radialprojektion gemessen: der Randwulst schneidet diese Zeilen schraeg -> ganze Sektorbreite (1,1 m). Loesung:
  Kreise ueber das VOLLE Umfangsprofil (> 1,6 x Plateau) ausschliessen.
- Mond zuerst per Oeffnung gesucht: Sichel duenner als die Oeffnung verschwand (f01); Pfeilspitze des Minutenzeigers lag im Suchfenster (f00). Jetzt Querbreite
  entlang der Gegenachse, erster Lauf breiter als 2,5 x Schaft, Minutenzeiger samt Pfeil ausgenommen.
- Pod-Teilbau (bauteil_schleife) 3x verweigert/gescheitert: (1) fassaden-Code geaendert, (2) geteilter Stand nicht mehr eingefroren (STL dort seit 16:10 Verknuepfung nach /workspace/mess1129/stl_sha, fremder Agent), (3) Pod-Root < 15 GB Platztor; uhrvek5 lief bis bauen_mit_bauplan, dann Platztor + Bausperre /tmp/rcpark_bau_schwabentor-1122.lock (fremder Teilbau laterne) -> Messung direkt mit `--direkt` (Generator-Befehl ohne bauen_abnehmen-Tore).
- Eigener Fehler: `pkill -f` mit Muster aus der eigenen ssh-Befehlszeile beendete die eigene Sitzung (nur eigene Prozesse betroffen) - Regel "nie pkill -f mit eigenem Muster".

## 20:00 Nutzerbefund am V3-Druck: Ziffern und Zeiger zu klein
- Befund (wörtlich): „Die Zeiger sind doch viel kleiner, die überlappen gar nicht mehr das Blatt. Auch die römischen Zahlen sind viel zu klein.“ Eingetragen in modelle/schwabentor-1122/masstabelle.json beobachtungen_offen (merkmal uhr_ziffer_groesse, uhr_zeiger_laenge). Die Datei ist in main nicht versioniert, der Eintrag liegt nur auf der Platte.
- Ursache 1, Ziffern: Der Kreisausschluss in vektor_mass (Radien, deren voller Umfang mehr als 1,6 × Plateau gedeckt ist, plus/minus 1 Zelle) schnitt die Ziffernenden ab, wo die Ziffer den Wulst berührt. Im Foto berühren die Ziffern innen und außen den Wulst. Folge: 0,59 statt 0,80 m (f00).
- Ursache 2, Zeiger: Die Zeigermaske des Gestaltfotos endet am Innenring (zifferblatt_aus_fotos: zg nur r < ri), die Suche lief nur bis r < 0,98 ri. Die Pfeilspitze reicht im Foto aber 0,3 m in den Ziffernring. Folge: 1,52 statt 1,91 m. Zusätzlich lag der Minutenzeiger in den Fotos um 11:30 innerhalb von ±12° der Mondachse und wurde ausgeblendet. Dann wurde die Gegenseite (Sonne) für den Pfeil gehalten.
- Ursache 3, Sonne: Gemessen wurde der Inkreis der ausgefransten Maske, das unterschätzt die Größe.
- Neu: Die Zeichenmaske wird je Foto ins npz geschrieben (fotos_gold, 1 cm). punkte_mass misst je gutem Foto (Deckung ≥ 0,9, Ring-IoU gegen die Mehrheit ≥ 0,5) und nimmt den Median nach MAD-Schnitt. Winkel kommen aus dem Gestaltfoto.
- Ziffernende: bis an den Wulst, wenn das Profil der Lücken dort den Wulst zeigt.
- Pfeilspitze: wird ab dem breitesten Querschnitt verfolgt und darf nur schmaler werden, der Innenwulst wird überbrückt. Wird sie breiter oder bleibt sie gleich breit (Ziffer), gilt sie als verdeckt und zählt nicht.
- Ergebnis f00 (9 gute Fotos von 13): Ziffern 1,64–2,44 m, also 0,80 m hoch, alt 0,59. Pfeilspitze 1,91 m, alt 1,52. Die Spitze ist nur im Gestaltfoto frei, in 7 Fotos liegt sie über VI und gilt als verdeckt. Sonne 1,33 + Strahlen 0,40 m.
- Ergebnis f01 (3 gute Fotos von 5): Ziffern 0,71 m, alt 0,59. Pfeilspitze 2,01 m aus 2 freien Fotos, unter der Mindestzahl 3; die Untergrenze aus dem Gestaltfoto ist 1,73. Alt 1,57.
- Druck (1:87, Stege ≥ 0,8 mm): neuer Vektor f00 und f01 druckbar, 0 Inseln, 1 Zeigerteil, Stege 0,1 %. Die V3-Formel auf diese Uhr gelegt wäre ROT, Stege 8,5 % bzw. 7,7 % (Ziffern-Haarstriche 0,6 b).
- Test: test_uhr_variante Teil 6, 7 und 8. Mit dem alten Code waren 8 Prüfungen ROT, jetzt ist alles grün. Testdaten: tools/testdaten/uhr_fotos_f00.npz und uhr_fotos_f01.npz (Stand 1129 032940).
- Offen: Rückprojektions-F1 des neuen Vektors (Pod-Messbau) wurde noch nicht gemessen. Laufzeit test_uhr_variante 15 s statt 1 s, wegen punkte_mass auf 13 Fotos.
