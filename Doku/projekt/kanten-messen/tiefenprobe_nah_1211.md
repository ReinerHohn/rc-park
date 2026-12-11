# Kanten-Tiefenprobe nur mit Nahkameras (P-J, 11.12.2026)  ← [kanten-messen](../kanten-messen.md)

Anlass: Finder-Luecke Sued-Torbogen ([finder_schwere_bogen_1211](finder_schwere_bogen_1211.md) im Zweig `worktree-agent-a7a56399ffec3c505`,
Bogen-Fix [sued_torbogen_1211](sued_torbogen_1211.md)). Der Abweichungsfinder sah am Scheitel (y 13,2-16,4, z 5,6-6,4) nur 'zuviel' 0,08-0,10 m:
die falsche Modellkante liegt im Fernbild auf einer echten Fotokante anderer Tiefe. Werkzeug `tools/kanten_tiefenprobe_nah.py`,
Test `tools/test_kanten_tiefenprobe_nah.py` (Schnelltest), Daten `/media/oem/rcdaten/tmp/tiefenprobe_bogen_1211/` (Logs `lauf4.log`, `lauf5.log`).

## Verfahren (generisch, nur Pruefung, baut keine Gestalt)
- Modellkanten im Kasten (Knick > Finder-KNICK_GRAD), Proben alle 2 cm, Tiefe je Probe hinter der vordersten Kante ('vorn' <= halbes Tiefenfenster, sonst 'tief').
- Nahkameras: EINE Fotowahl (`fotowahl.fotowahl`) je Kachel 3 x 3 der Kastenansicht, nur SfM-Klasse 'gut', <= 1,7 cm/px, ein Foto je Standort, volle Aufloesung.
- Je Probe 2D-Suche senkrecht zur Kante (Tiefe +-0,3 m, quer +-0,7 m, + = hoeher bei waagrechten Kanten); Antwort = Fotokante (FK.otsu_canny wie Finder,
  kontrastunabhaengig) x cos^2 Richtung; je Kamera auf ihr Maximum normiert, Mittel ueber 20-30 Kameras; Spitze = naechste lokale Spitze >= 0,8 x Maximum.
- Leave-one-out je Kamera, Parallaxe senkrecht zur Kante (< 10 Grad = Tiefe unbestimmt), Urteil 'abweichung' ab RP.DRUCK_MIN_M (0,07 m).

## Messung gepaart (gleiche 27 Kameras, alter Laufstand gegen Teilbau)
STL alt = `kurz_20261210_230349/repo/modelle/stl/schwabentor-1122_1-87.stl` (= `sued_bogen_1211/stl_lauf_original.stl`, md5 58f34d48),
neu = `sued_bogen_1211/stl_nachher.stl` (Teilbau-Kopie, KEIN main-Lauf). Scheitel-Kasten x -8,5..-6,8 / y 14,0..16,0 / z 5,9..7,4 (`lauf4.log`):
- Vorderkante (Stirn, x ~ -7,76): alt quer Median **+0,34 m** (12 Abschnitte, bis +0,48, alle 'abweichung', 23 Kameras) -> neu **+0,00 m** (12 Abschnitte).
- Laibung Zwischenkanten (Tiefe 0,29-0,34): alt +0,40 / +0,38 / +0,45 m; im neuen Stand nicht mehr vorhanden.
- Hinterkante der Laibung (Tiefe 0,61-0,65, x ~ -7,2): alt quer +0,52 m, Tiefe -0,20 -> neu quer +0,06, Tiefe **-0,19** (siehe Fehlerliste).
- Zusammenfassung Kasten: alt vorn |Versatz| Median 0,33 (14 von 14 'abweichung'), tief 0,44 (22/22); neu vorn 0,08 (16/29), tief 0,22 (5/5).
- Hand-Gegenprobe (foto_mass --tri, 7 Kameras, M-commons_orig2__218-001): Scheitel Stirnkante (-7,670 / 15,083 / 6,838). Probe neu: Vorderkante z 6,79-6,82
  'passt'; alt: 6,27 + 0,34..0,48. Wandtiefe: Probe Vorderkanten-Tiefe Median +0,10 (Wand im Modell ~0,1 m zu weit vorn), Hand x -7,67 gegen Modell -7,77.
- Gegenprobe Nord-Torbogen f00 (beide Staende gleich, Kasten x 2,4..4,0 / y 12,6..18,4 / z 3,0..7,6, 30 Kameras): vorn |Versatz| Median 0,089, quer -0,02,
  Tiefe +0,04 - das ist das Grundrauschen der Probe an einem als passend geltenden Bogen; vorn alt = neu gleich (253 Abschnitte, Median 0,089), tief
  188 -> 174 Abschnitte (der Teilbau aendert auch Kanten im Nord-Kasten, nicht untersucht).
- Ganzer Sued-Bogen (Kasten bis z 3,0..7,6): alt vorn Median 0,19 / tief 0,30 (quer +0,26), neu vorn 0,12 / tief 0,13.
- Bilder (Modellkanten ROT, triangulierte Fotokante GRUEN, links alt, rechts neu): [218](tiefenprobe_nah_1211/neben_commons_orig2__218.jpg),
  [012](tiefenprobe_nah_1211/neben_commons_orig2__012.jpg). Alt: rote Bogenkante ~0,4-0,5 m unter dem Spitzbogen, Gruen sitzt auf der Fotokante; neu: Rot auf der Kante.

## Fehlerliste (ehrlich)
- Die Probe ist NICHT im Finder und NICHT in der Kette: sie meldet nur, wenn man sie mit einem Kasten aufruft. Offen: Einbau als Finder-Nachprobe je Fleck
  (Kasten um Flecken mit Kantenart, Nahkameras vorhanden) oder als Kurzkettenstufe mit Bezug-STL.
- 'abweichung' je Abschnitt ist zu empfindlich: am Nord-Bogen 95 von 166 vorn-Abschnitten 'abweichung' bei Median 0,09 m; LOO misst nur Zufall zwischen
  Kameras (fast immer 0,00-0,04), keinen gemeinsamen Posen-/Rahmenfehler. Ein Rauschband aus Gegenproben (wie abweichung_rauschen.json) fehlt.
- Ganze Suedwand im Modell ~0,1 m vor der Foto-Triangulation (Probe +0,10, Hand -7,67 gegen -7,77). ANNAHME: echt (zwei Messwege stimmen), aber beide
  nutzen dieselben SfM-Posen - ein gemeinsamer Posenfehler ist nicht ausgeschlossen.
- Laibungs-Hinterkante beider Staende -0,19..-0,20 Tiefe: die Laibung ist laut Probe nur ~0,45 m statt 0,65 m tief. Nicht nachgeprueft (keine Handmessung).
- Felder mit Mauerwerk: Fugen sind Fotokanten; die Probe nimmt die naechste konsistente Kante. Kleine Versaetze (< 0,1 m) koennen Fugen sein.
- Tiefe nur so gut wie die Parallaxe: Synthetik T4 nennt eine Kante 0,1 m vor einer echten Kante 'passt'.
- Kastenbilder sind klein (2-m-Kasten = 200 px); `--bild_kameras` waehlt gleiche Fotos fuer alle Staende.
- Erste Fassung (Gradientenbetrag, Kappung bei 1, eine Fotowahl fuer den ganzen Kasten) war falsch: Plateaus (Synthetik T1 Tiefe -0,14), nur Fotos aus
  13-56 m, Sprung auf staerkere Nachbarkanten (Steinring 0,44 m ueber dem Scheitel). Alle drei behoben und als Test T1/T6 bzw. Kachel-Wahl abgesichert.
