# S04d: Hilft kuenstliches Licht (Nacht, Streiflicht, Mehrlicht) dem Kantensweep am Brunnenstock? (10.12.2026, NUR LESEN/MESSEN)
← [kanten-messen](../kanten-messen.md) · Vorlauf: S04b/S04c in `finder_fuss_koerper_1210.md` (Zweige `s04b-1210`, `s04c-1210`): Ort 8 (Brunnen) Trennschaerfe
0,30 (V0 Kante) / 0,43 (V3g NCC 17x17) < 0,5, Ursache dichte, zwischen Fotos nicht wiederholbare Kanten (Ornament, Bossen) saettigen den Abgleich.
Nutzerentscheid 10.12.: Regel "Gestalt nur aus Fotokanten" bleibt; nur Verfahren, die BILDDATEN besser machen (Gruppe A). Dreh waere NACHTS.

## Grenzen zuerst
- Im Bestand gibt es KEIN Streiflicht am Brunnen: 23.11. 15:31-15:37 Sonne 8-9 Grad / Az 226, aber EV100 5,6-8,3 = bedeckt (Bild zeigt keine Schlagschatten);
  06.11. 11:32-11:41 Sonne 26 Grad, EV100 7,6-9,9 = bedeckt/Schatten; 26.11. 16:3x Sonnenuntergang (Originale mit EXIF fehlen im Fotoordner); einziges
  Sonnenfoto online od_02 (20.06.2025, Sonne 65 Grad, EV100 13,7) - Brunnen dort im Baumschatten. Die Echtdatenpruefung ist darum NUR INDIREKT
  (Licht-Konsistenz zwischen Sitzungen), kein Streiflicht-Beleg.
- Synthetischer Render (Streiflicht vs diffus an Ort 8) NICHT gemacht: der Brunnenstock ist genau das FEHLENDE Bauteil, das Modell hat ihn nicht - ein
  Render zeigt nur die Wand. Ein synthetischer Stock waere eine Annahme der Gestalt (Regelbruch) und beweist nichts ueber echte Ornamentkanten.
- H0-Massstab: Ornamentrelief des Stocks (wenige cm) ist in 1:87 << 0,8 mm Druckminimum. Ziel ist der KOERPER des Stocks (Lage/Umriss/Tiefe vor der
  Wand), das Ornament stoert nur den Abgleich. Ein Verfahren, das Ornamentkanten STAERKER macht (reines Streiflicht), kann den Abgleich verschlechtern.
- Web-Recherche: kein Beleg fuer Mehrlicht-Verfahren an Aussenbauwerken NACHTS mit Handy; alles Folgende ist Uebertragung aus Labor/Nahbereich.

## Echtdaten (Bestand, nichts neu aufgenommen) - `/media/oem/rcdaten/tmp/s04d_licht/`
- `exif_sonne.py` -> `exif_sonne.json`: EXIF-Zeit, EV100, Sonnenstand (NOAA-Naeherung, Gegenprobe Sonnenuntergang 23.11. 16:45 MEZ) je Foto der Orte 8/4.
  Ort 8 = 11 Fotos 23.11., 8 Fotos 06.11., 2 Fotos 26.11., 1 online (Sonne), 1 commons. Kein Foto mit Streiflicht am Stock (Sichtpruefung
  `blick_a.jpg` 23.11. diffus ohne Schlagschatten, `blick_c.jpg` od_02 Brunnen im Baumschatten).
- `je_foto.py` -> `je_foto.json` (S04c-`ort8.npz` neu gruppiert, nichts neu gerechnet): Trennschaerfe je Quellfoto-Sitzung, Ort 8 V0 | V3g:
  23.11. 0,307 | 0,422 (1428 Punkte); 06.11. 0,292 | 0,421 (558); online-Sonne 0,339 | 0,375 (nur 56 Punkte, 1 Foto); 26.11. 0,282 | 0,565 (85);
  Kontrolle Ort 4 je Sitzung 0,70-0,78 | 0,66-0,80. Kein Lichtzustand hebt Ort 8 ueber 0,5 (Ausnahme 26.11. V3g 0,565 an 85 Punkten / 2 Fotos, kein
  Koerperpunkt dabei = nicht tragfaehig).
- GEPAARTE MESSUNG gleiche Sitzung (`messen_d.py` = Kopie S04c + Schalter SITZUNG_GLEICH: nur Partner aus der Sitzung des Quellfotos, also gleiches
  Licht; gleiche STL kurz_20261210_113528, gleiche Fotos/Punkte; `messung_sg1.json`, Log `lauf_sg1.log`; Gegenlauf SITZUNG_GLEICH=0 `messung_sg0.json`):
  Ort 8 V0 0,326 (gemischt 0,304), V3g 0,421 (0,428); Koerper V0 0,221 (0,178), V3g 0,310; Kontrolle Ort 4 V0 0,772 (0,762), V3g 0,817 (0,76).
  Gegenlauf SG0 reproduziert S04c bitgenau in den Kennzahlen (Ort 8 0,304 / 0,428, Ort 4 0,762 / 0,763). SG1 hat nur 1290 statt 2195 Punkte mit >= 3
  sehenden; auf DENSELBEN 1290 Punkten: Ort 8 V0 0,278 -> 0,326, V3g 0,359 -> 0,421, Koerper (429) V0 0,166 -> 0,221, V3g 0,303 -> 0,310; Ort 4 (1528)
  V0 0,772 -> 0,772, V3g 0,772 -> 0,817. Gleiches Licht bringt also +0,05..0,06 am Brunnen - klein, weit unter 0,5 (Vorbehalt: weniger Partner je
  Punkt = groebere Anteile).
  => Licht-WECHSEL zwischen Aufnahmetagen ist NICHT die Hauptursache: auch unter gleichem diffusem Licht wiederholen sich die Stockkanten zwischen Fotos nicht
  (Gipfel V3g nur 0,29 der Partner). Ein Nachtdreh, der nur "einheitliches Licht" bringt, haette keinen Hebel. Hebel bliebe nur ein Verfahren, das
  Texturkanten ENTFERNT (Mehrlicht-Tiefenkanten / PS-Normalen) - dafuer gibt es im Bestand keine Daten, also auch keinen Beleg.
- Gegenhypothese (nicht geprueft, wichtig vor jedem Dreh): Posen-/Toleranzfehler an Ort 8 (kt_tol der Fotos 12-21 px laut Log) - dann scheitert auch
  jede Nachtaufnahme, die ueber dieselbe SfM registriert wird. Vorab pruefbar ohne Dreh: Rueckprojektionsfehler der Ort-8-Kameras an Wandkanten neben dem
  Stock gegen Ort 4.

## Verfahren (Gruppe A = machen Bilddaten besser; Quelle, Lizenz)
Kernfrage je Verfahren: trennt es GEOMETRISCHE Kanten (Tiefensprung, Knick) von Farb-/Texturkanten (Moos, Steinfarbe, Ornamentmuster)? Nur das
greift die S04b-Ursache an (nicht wiederholbare Texturkanten saettigen den Abgleich).
1. Mehrblitz-Tiefenkanten (Raskar et al. SIGGRAPH 2004, "Non-photorealistic Camera", https://www.merl.com/publications/TR2004-050): Kamera fest,
   Licht nacheinander links/rechts/oben/unten nahe der Kamera; Schattensaeume an Tiefenspruengen -> Tiefenkanten-Karte OHNE Texturkanten. Liefert
   genau Umriss/Tiefensprung des Stocks vor der Wand. Braucht: feste Kamera je Standpunkt, Licht deutlich heller als Umgebung, 4-8 Bilder.
   Lizenz: Verfahren veroeffentlicht, eigener Code (numpy/OpenCV, Verhaeltnisbild + Epipolar-Schattensuche) - verkaufstauglich. Grenze: Patent der
   MERL-Familie (US 2004/0212725, https://patents.justia.com/patent/20040212725) - Laufzeit vermutlich abgelaufen (2004 + 20 J.), UNGEPRUEFT.
   Aussen: Abstand Licht-Kamera muss zum Objektabstand passen (3-4 m -> Licht 0,5-1 m neben der Kamera), sonst keine sichtbaren Saeume.
2. Photometric Stereo mit nahem, handgefuehrtem Licht (Lichy/Sengupta/Jacobs 2022, iPhone + Taschenlampe, https://arxiv.org/abs/2203.16515;
   Sparse Views Near Light 2024, Handy + COLMAP-Posen, https://arxiv.org/abs/2404.00098; Shape-from-Shifting, Yeh et al., mobiles unkalibriertes PS fuer
   Kulturgut): liefert Normalen + Albedo je Pixel; Kanten aus Normalensprung sind farbunabhaengig. Braucht: Kamera fest (Stativ), 10-60 Lichtrichtungen,
   Licht dominant (Nacht oder Dunkelbild-Abzug), Lichtrichtung bekannt (Glanzkugel) oder geschaetzt (nah-Licht hat keine lineare Mehrdeutigkeit, Lichy).
   Lizenz: klassisches Lambert-PS = eigener Code (Kleinste Quadrate), verkaufstauglich; Lichy-Code Lizenz NICHT gefunden (Repo 404). Grenze: Sandstein
   ist matt (gut), aber Schatten/Interreflexion in tiefen Ornamenten; Normalen-Integration driftet (fuer uns egal, wir nutzen nur Kanten).
3. RTI / Highlight-RTI (PTM/HSH; Historic England "Multi-light Imaging for Heritage Applications",
   https://live.historicengland.org.uk/images-books/publications/multi-light-imaging-heritage-applications/heag069-multi-light-imaging; Mytum et al. 2017 Grabsteine im Feld,
   https://www.debs.ac.uk/files/Mytum_et_al_2017-RTI.pdf): Handlicht + Glanzkugel, Kamera fest, RAW, Fernausloeser. Liefert reflektanz-Funktion/Normalen,
   KEINE Metrik ("RTI does not provide metric data", Virtual-RTI-Studie). Software RelightLab/relight GPL-3.0 (geprueft, GitHub-API) - als eigenstaendiges
   Werkzeug nutzbar, Code nicht in eigene Werkzeuge kopieren; Auswertung sonst eigener PS-Code. Fuer uns = Aufnahmeprotokoll von Nr. 2.
4. Streiflicht-Fotogrammetrie / Virtual RTI (Telmessos-Inschriften, Liverpool,
   https://livrepository.liverpool.ac.uk/3087505/1/For%20Review_JFA%20MANUSCRIPT%20CORRECTED%20WITH%20FIGURES.pdf; Ellesiya-Relief Turin,
   https://iris.polito.it/bitstream/11583/2989182/1/applsci-14-04768-V-RTI.pdf): Streiflicht macht flaches Relief LESBAR; dort hoher Umgebungslicht-Anteil
   als Hauptproblem im Feld genannt. ACHTUNG fuer uns: EIN festes Streiflicht verstaerkt Ornamentkanten (mehr Texturkanten) - konsistent zwischen
   Kamerablicken nur, wenn das Licht beim Standpunktwechsel NICHT mitwandert. Kein Beleg, dass es die Saettigung senkt.
5. Mitgefuehrtes Handylicht (co-located, WildLight CVPR 2023, MIT-Lizenz geprueft, https://openaccess.thecvf.com/content/CVPR2023/papers/Cheng_WildLight_In-the-Wild_Inverse_Rendering_With_a_Flashlight_CVPR_2023_paper.pdf;
   PM-PMVS CVPR 2021): Licht aus Kamerarichtung = kaum Schatten an Kanten, Handy-Torch zu schwach gegen Strassenlicht auf 3-6 m (Rechnung unten),
   Verfahren fuer kleine Objekte/Innen. Fuer den Stock UNGEEIGNET.
6. Streifenlicht (Beamer/Display-Muster): projiziert ZUSAETZLICHE Textur; hilft bei texturarmen Flaechen, der Stock hat zu VIEL Textur. Tagsueber
   unbrauchbar (Gupta ICCV 2013, https://openaccess.thecvf.com/content_iccv_2013/papers/Gupta_Structured_Light_in_2013_ICCV_paper.pdf), nachts mit
   Akku-Beamer denkbar; als Geometriequelle (Musterdecodierung) = Gruppe B. Niedriger Rang.
7. Outdoor-PS mit Sonnenstaenden (Jung et al. CVPR 2015 "One-Day Outdoor PS", https://openaccess.thecvf.com/content_cvpr_2015/papers/Jung_One-Day_Outdoor_Photometric_2015_CVPR_paper.pdf):
   braucht klare Tage, feste Kamera ueber Stunden; Brunnen liegt im Schatten von Baum/Turm - entfaellt.
- Gruppe B (eigene Geometriequelle: Handy-LiDAR ~1,3-4,6 cm RMS laut EGU26-2752 https://meetingorganizer.copernicus.org/EGU26/EGU26-2752.html,
  Laserscanner, Laserlinien-Triangulation, Streifenlicht-Decodierung) ENTFAELLT nach Nutzerentscheid "A" (Regel Gestalt nur aus Fotokanten).

Nacht-Randbedingungen (Recherche + Rechnung, ANNAHMEN gekennzeichnet):
- Stoerlicht: Fussgaengerzonen-Beleuchtung EN 13201 P-Klassen 2-15 lx horizontal (Fotios 2019, https://eprints.whiterose.ac.uk/id/eprint/151808/);
  Turm-Anstrahlung laut Stadt Freiburg (KommunenLicht, https://stadt.freiburg.de/pb/site/Freiburg/get/params_E2040314978/578060/Abschluss_KommunenLicht.pdf)
  waehrend Sanierung abgeschaltet - aktueller Stand UNGEPRUEFT, vor Ort ansehen. Herausrechnen: Dunkelbild (Licht aus) je Standpunkt abziehen; kostet
  Rauschen (Varianz ~verdoppelt, BMVC 2016 Near-Field PS in Ambient Light, https://bmva-archive.org.uk/bmvc/2016/papers/paper061/paper061.pdf) ->
  Handlicht muss >= 3-5x heller sein als Umgebung am Stock.
- Lichtbudget (RECHNUNG, ANNAHME typische Datenblattwerte): LED-Taschenlampe 1000 lm mit ~10 000 cd: auf 3 m 1100 lx senkrecht, bei 20 Grad Streifwinkel
  ~380 lx; Handy-Torch ~50-100 lm / ~100-300 cd: auf 3 m 10-30 lx senkrecht, streifend 4-10 lx = in der Groessenordnung der Strassenbeleuchtung -> Handy-Torch
  reicht NICHT, eigene Lampe >= 1000 lm noetig. Sandstein Albedo ~0,3 bei 380 lx -> Leuchtdichte ~36 cd/m2 -> EV100 ~8 = wie die Tagfotos vom 23.11.
  (EV100 5,6-8,3, 1/50 s, ISO 250, f/1,75): Belichtung ohne Stativ machbar, fuer Mehrlicht-Verfahren ist das Stativ trotzdem Pflicht (Pixelgleichheit).
- Handy nachts: Nachtmodus/HDR AUS (Mehrbild-Stapelung zerstoert Photometrie), feste Belichtung/ISO/Weissabgleich/Fokus (Pro-Modus oder Video-App mit
  manueller Belichtung), RAW wenn moeglich; Video: Rollverschluss verfaelscht Posen sichtbar unmerklich (ISPRS 2026,
  https://isprs-archives.copernicus.org/articles/XLVIII-2-W12-2026/495/2026/isprs-archives-XLVIII-2-W12-2026-495-2026.pdf) - fuer die Pose darum
  Einzelfotos, Video nur bei fester Kamera (Licht-Serie).
- Registrierung Nacht zu Tag-SfM: Tag-Nacht-Abgleich ist mit SuperPoint/ALIKED+LightGlue in Benchmarks moeglich (Aachen Day-Night, LightGlue
  https://arxiv.org/abs/2306.13643: ~88 % Nachtabfragen bei 0,25 m/2 Grad; ALIKED+LightGlue robust bei wenig Licht laut ISPRS 2025
  https://isprs-archives.copernicus.org/articles/XLVIII-1-W4-2025/81/2025/) - ALIKED (BSD-3) und LightGlue sind im Projekt schon im Einsatz. Fuer den
  Stock mit wanderndem Handlicht UNSICHER -> je Standpunkt ein "Registrierbild" mit breitem, frontalem Licht + Turm im Bild; Rueckfall: Stativ ab
  Daemmerung stehen lassen (Daemmerungsbild registriert wie die 26.11.-Serie, danach Lichtserie aus identischer Pose).

## Protokoll-Entwurf Nachtdreh (nur Entwurf, kein Auftrag)
Ziel: an Ort 8 Kantenkarten, die nur GEOMETRISCHE Kanten zeigen (Verfahren 1 Mehrlicht-Tiefenkanten, mit denselben Bildern zusaetzlich 2 PS-Normalen),
dann DIESELBE Trennschaerfe-Messung wie S04b/S04c. Kein Bauteil, keine Sonderregel - nur andere Kantenkarten als Eingabe des gleichen Sweeps.
- Ausruestung: Handy, kleines Handystativ (Pflicht, fester Bildausschnitt je Standpunkt), LED-Lampe >= 1000 lm (ANNAHME: Handy-Torch reicht nicht,
  Rechnung oben), optional Bluetooth-Ausloeser, glaenzende Kugel (z. B. Christbaumkugel, ~8 cm) auf dem Brunnenrand im Bild fuer die Lichtrichtung.
- Zeit: nach Einbruch der Dunkelheit (Dezember ab ~17:15), wenig Passanten; vorher pruefen, ob die Turm-Anstrahlung an ist (Dunkelbild misst es).
- Standpunkte: 5 (Pflicht >= 4, weil der Sweep >= 3 sehende Partner je Punkt braucht): um den Stock im Bogen -60/-30/0/+30/+60 Grad, 3-4 m Abstand,
  Stock + etwas Turmwand + Pflaster im Bild (Registrierung). Kamera: Nachtmodus/HDR aus, feste ISO (200-400), feste Zeit (1/30-1/60 s), fester
  Weissabgleich und Fokus, RAW wenn moeglich.
- Je Standpunkt (~3-4 min): (a) 2 Dunkelbilder (Lampe aus); (b) 1 Registrierbild: Lampe breit von vorn neben der Kamera; (c) Mehrlicht-Serie:
  Lampe 0,7-1 m links, rechts, ueber, unter der Kamera (4 Fotos = Raskar-Anordnung), dann 8-12 Fotos mit der Lampe im Halbkreis 2-3 m um den Stock bei
  10-40 Grad Streifwinkel (Fotos per Ausloeser, KEIN Video noetig; Video nur, wenn die App feste Belichtung haelt - dann Einzelbilder ziehen);
  (d) 1 Dunkelbild zum Schluss (Driftkontrolle). Gesamt minimal 5 x ~20 Fotos, ~20-30 min vor Ort.
- Auswertung (Rechner, ~1 Tag Arbeit, eigener Code): Dunkelbild abziehen, Verhaeltnis Lampe/Umgebung je Bild messen; Tiefenkanten nach Raskar
  (Verhaeltnisbild, Schattensaum entlang der Lichtrichtung) und Normalenkanten aus Lambert-PS; Registrierbilder per ALIKED+LightGlue in die bestehende
  SfM (gleicher Massstab k, keine neue Quelle der Lage); Kantenkarten der 5 Standpunkte als `kt['bin']`-Ersatz in die S04c-Messung
  (`messen_c.py`-Kopie), Ort 8 Koerperkasten + Wandpunkte am Brunnen als Kontrolle.
- ERFOLGSKRITERIUM (vor dem Dreh fest): Trennschaerfe (Definition S04c `ts()`: >= 3 sehende, Gipfel <= +0,3 m >= Zufall +1..+2,5 m + 0,25) an Ort 8
  >= 0,5 UND im Koerperkasten (Gipfel IM Kasten, `tsk`) >= 0,5 (heute 0,10 V0 / 0,29 V3g), UND an den Wandpunkten am Brunnen nicht schlechter als
  heute; mindestens 4 Standpunkte registriert (Rueckprojektion <= 2 px).
- ABBRUCH (vor dem Dreh fest, kein zweiter Nachttermin ohne neuen Grund): (1) < 4 Standpunkte registrierbar -> Ergebnis "Registrierung", Rueckfall
  Daemmerungs-Stativ nur, wenn der Nutzer es will; (2) Lampe/Umgebung am Stock < 3 -> Daten unbrauchbar; (3) Trennschaerfe Ort 8 <= 0,43 (bestes
  Tagesergebnis V3g) -> Verfahren in NICHTS_GEBRACHT; 0,43-0,5 -> kein Einbau, nur Eintrag.

## Empfehlung
NUR UNTER BEDINGUNG, nicht jetzt drehen.
- Rangliste Gruppe A nach Gewinn je Aufwand (alle UNBEWIESEN am Stock): 1. Mehrlicht-Tiefenkanten (Raskar), 2. PS-Normalenkanten (gleiche Bilder wie 1,
  nur mehr Lichtpositionen), 3. Highlight-RTI (= Aufnahmeweise von 2 mit Glanzkugel), 4. festes Streiflicht mit wandernder Kamera (staerkt eher
  Ornamentkanten), 5. Streifenlicht als Zusatztextur, 6. mitgefuehrtes Handylicht, 7. Sonnen-PS (entfaellt, Brunnen im Schatten).
- Bedingung 1 (ohne Dreh, zuerst): Posen-Gegenhypothese an Ort 8 ausschliessen (oben). Bedingung 2: Pilot an EINEM Standpunkt (~10 min Nacht):
  Tiefenkantenkarte des Stocks gegen LSD-Kanten derselben Stelle - weiter nur, wenn der Stockumriss zu >= 70 % als Tiefenkante erscheint und die
  Kantenpixel im Stockbereich um >= Faktor 3 sinken (Schwellen = Vorschlag Klasse C, vor Nutzung in `tools/schwellen_register.json`). Erst dann die
  5 Standpunkte mit dem Erfolgs-/Abbruchkriterium oben.
- Begruendung: Echtdaten zeigen, dass gleiches Licht allein wenig aendert (gemeinsame Punkte 0,28 -> 0,33 / 0,36 -> 0,42), d. h. reines Streiflicht/Nachtlicht hat keinen
  belegten Hebel; nur die Texturtrennung (Verfahren 1/2) greift die S04b-Ursache an, ist aber fuer Aussenbauwerke nachts nirgends belegt.

## Skeptiker (selbst, gegen jeden Befund) und drei Zahlen an der Rohdatei
- "Kein Streiflicht im Bestand": Gegenargument EV misst die ganze Szene, der Stock koennte trotzdem Sonne haben -> Sichtpruefung blick_a (23.11.)
  zeigt keine Schlagschatten; Sonne Az 226 / 8-9 Grad liegt ohnehin hinter Bebauung (ANNAHME, nicht vermessen).
- "Gleiches Licht hilft wenig": Gegenargument Partnerzahl sinkt (1290 statt 2195 Punkte) -> auf gemeinsamen Punkten verglichen; bleibt +0,05.
  Gegenargument 2: 23.11. und 06.11. sind BEIDE diffus, der Test zeigt nur "diffus = diffus", nicht "Streiflicht hilft nicht" - darum Empfehlung bedingt.
- "Mehrlicht-Tiefenkanten sind der Hebel": Gegenargument nirgends an Aussenbauwerken nachts belegt; Ornament-Unterschneidungen werfen auch Schatten
  (= weitere Kanten); Posenfehler wuerde alles entwerten -> Bedingung 1 und Pilot.
- Rohdatei-Pruefung: (1) EXIF IMG_20261123_153511: 1/50 s, f/1,75, ISO 250 -> EV100 = log2(3,06/0,02) - log2(2,5) = 5,94 (= exif_sonne.json);
  (2) S04c `messung_c2.json` Ort 8 V0 0,304 / V3g 0,428 / Ort 4 V0 0,762 = Gegenlauf SG0 `lauf_sg0.log` identisch; (3) Sonnenuntergang der eigenen
  Sonnenformel 23.11. 16:45 MEZ (Freiburg real ~16:4x) -> Sonnenhoehe 8-9 Grad um 15:35 plausibel.
