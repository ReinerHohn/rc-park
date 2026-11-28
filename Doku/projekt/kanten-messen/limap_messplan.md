# Messplan LIMAP je Bauteilzone (25.11.2026)  ← [kanten](kanten.md) ← [kanten-messen](../kanten-messen.md)

Nutzerentscheid 25.11.: "Ja" zum Messversuch. Nur Messung, kein Einbau in `gesamtkette.py`. Zweig `agent-limap`.
Stand: Phase 1 (Plan + Skeptiker). Phase 2 laeuft erst nach `JOB_ENDE` im Probelauf `ketten-probe-32b`.

**Skeptiker 25.11.** (unabhaengiger Agent, hat nur Plan und LIMAP-Code gelesen). Urteil: "Plan tragfaehig nach Fixes". Er hat
12 Punkte gemeldet, fuenf davon hart:
- (1) Der Plan war gegen die alte LIMAP-API geschrieben, installiert ist 2.0.
- (2) Intern triangulieren ALIKED und LightGlue Punkte, und `use_point_assisted_triangulation` ist Standard. Ohne Abschalten sind die
  Linien punktgestuetzt.
- (4) Canny als Holdout-Kante bevorzugt den Sweep, weil dessen Stabilkarte Canny-artig ist, und Fugen fuellen fast jedes Foto.
- (5) Der Sweep der Kette hat das Holdout schon gesehen.
- (6) K_L und K_S zaehlten nicht dasselbe.
Alle Punkte sind unten eingearbeitet (Abschnitte 2 bis 7, jeweils mit "Skeptiker Punkt n" markiert).

## 0. Vorpruefung

### Register (Suche `tools/wissen_suchen.py` mit LIMAP, 3D-Linien, Linien-SfM, Line3D, DeepLSD)
Die alten Verwerfungen im Wortlaut:
- NICHTS_GEBRACHT §LIMAP-Stand (7.11.): "braucht je Foto 3D-Punktkarte aus Dichtwolke ... ohne torch nur LSD. ... KEIN direkter
  Diff-Gewinn zu erwarten (Diff am Rauschboden, BS46b). Zurueckgestellt bis ein Modellbau-Schritt die Linien wirklich verwendet."
- BS61 (7.11., `tools/limap_lauf.py`): COLMAP-MVS-Tiefenkarten, pytlsd-LSD, 94 Fotos. Ergebnis 1773 Linien, davon 964 mit Spur >= 5.
  Deckung >= 70 % bei 63 % gegen 36 % in der Kontrolle, also echte Linien. "92 % <= 15 cm vom Netz (zirkulaer)".
- BS65: Kantenzwang aus 114 netzfernen Linien als 4-cm-Stege auf das Netz. "Rauschboden, keine Verbesserung" (+0,0015/-0,0003).
- LAGEBILD 9.11. Nr. 26, Prototyp mit 16 Fotos, r = 3 m, LSD und Wolkentiefe: "Overlay IMG_6228 meist nicht auf Kanten |
  verworfen (mit Wolkentiefe) | Tiefe aus Wolke dominiert, LSD ohne Lernen".
- LAGEBILD Nr. 27: "LIMAP-Triangulation ohne Wolke (hloc/DeepLSD/GlueStick in venv-limap) | Installation fertig | offen, nie gelaufen".
- ERKLAERUNG_DRAHTGITTER: "LIMAP mit Wolkentiefe (Linien ohne Kanten)" steht unter Verworfenes.

### Gelten die Ursachen noch?
- (1) Globaler Netzzwang (BS65): gilt hier nicht. LIMAP misst je Zone, und die Linien gehen in kein Netz. Sie werden nur mit den
  Sweep-Kanten und den Fotos verglichen.
- (2) Wolkentiefe (BS61, Prototyp 9.11.): gilt hier nicht. Wir nehmen `line_triangulation` ohne Tiefe, ohne Punktwolke und ohne
  SfM-Punkte (siehe Abschnitt 2). Die Nachbarfotos kommen nur aus der Kamerageometrie.
- (3) Nur LSD: gilt hier nicht, wir nehmen DeepLSD. Achtung, Lizenz siehe unten.
- Was weiter gilt: Der Gesamt-Diff liegt am Rauschboden (BS46b). Deshalb ist die Messgroesse hier nur kantenbezogen und am
  Holdout-Foto gemessen, nie der Gesamt-Diff.

### Lizenz (an der Quelle geprueft am 25.11.)
- LIMAP: BSD-3 ✓. pycolmap: BSD-3 ✓ (venv-limap hat eine eigene 4.2.0).
- DeepLSD: Code und Gewichte MIT ✓ (`deeplsd-0.0.dist-info/licenses`: "MIT License, Copyright (c) 2022 Rémi Pautrat").
- **NEU, FUND: pytlsd.** Die LICENSE-Datei sagt MIT, aber der LSD-Kern `src/lsd.cpp` (raw.githubusercontent.com/iago-suarez/pytlsd)
  traegt den Kopf "Copyright (c) 2007-2011 rafael grompone von gioi ... GNU Affero General Public License ... version 3".
  **DeepLSD ruft pytlsd auf** (`deeplsd/models/deeplsd_inference.py:14 from pytlsd import lsd`), und der LSD-Detektor von LIMAP auch.
  Deshalb gilt DeepLSD, so wie es installiert ist, **nur zum Test** (AGPL). Fuer das Produkt bleiben zwei Wege:
  (a) OpenCV-LSD `cv2.createLineSegmentDetector`, das ist BSD-artige OpenCV-Lizenz (Kopf von `modules/imgproc/src/lsd.cpp` geprueft),
  oder (b) ein eigener Segmentschritt auf dem DeepLSD-Distanz- und Winkelfeld.
  Der Tauschtest N4 (DeepLSD gegen OpenCV-LSD) zeigt, ob (a) reicht.
- Nicht verwenden: SuperPoint (Magic Leap, restriktiv), und GlueStick nur zusammen mit SuperPoint-Punkten. Deshalb nimmt der Plan den
  Matcher `exhaustive` ohne Deskriptor. Fluchtpunkte bleiben aus (`use_vp = False`), dann sind JLinkage und Progressive-X nicht im Pfad.
- Bestehende Umgebung: `/media/oem/scan/venv-limap` zeigt als Symlink auf `/media/oem/rcdaten/auslagern2_84B82792/venv-limap`.
  Darin sind pylimap 2.0.0, torch 2.15, DeepLSD, GlueStick, hloc 1.5 und pycolmap 4.2.0. Diese Umgebung wird nur benutzt, nicht
  veraendert. Fehlt etwas, kommt ein neuer venv `/media/oem/rcdaten/venv-limap` dazu (Regeln aus dem Auftrag).
- **FUND 25.11.: Die alte Umgebung ist kaputt.** `import limap.sfm` bricht ab mit "A module that was compiled using NumPy 1.x cannot
  be run in NumPy 2.5.4" und "_ARRAY_API not found" aus `cv2/__init__.py`. Ursache: Die hloc-Installation hat opencv-python
  auf 4.7.0.72 zurueckgesetzt. Diese Version ist gegen NumPy 1 gebaut, die Freeze-Datei davor hatte 5.0.0.93 bei numpy 2.5.4.
  Weg: Kopie nach `/media/oem/rcdaten/venv-limap` und nur in der Kopie opencv-python 5.0.0.93 einspielen. Das Original bleibt
  unberuehrt.
- Bei Standardeinstellungen laufen in pylimap 2.0 auch ALIKED und LightGlue (Punkte) sowie die Gewichte von pxwplanar (Ebenen)
  mit. Die Lizenzen dieser drei sind ungeprueft. Sie werden per Schalter abgeschaltet (Abschnitt 2, Skeptiker Punkt 12).

## 1. Zonen und Daten (nur lesend, Kopie nach `/media/oem/rcdaten/tmp/limap_agent`)
Objekt `schwabentor-1122`, Kette 1122zd. Die Daten liegen unter `/media/oem/scan/rc-park_daten/schwabentor-1122/`.
Die Reihenfolge der Zonen:
1. **Z1 Gesims f01** (`audit/linien_auto.json`, f01 gesims z 26,81-27,43, u -4,55..4,45, 31 Fotos). Kameras aus `ebenen/f01_wand/kam_wand.json`.
2. **Z2 Gesims f03** (z 26,93-27,52, u -3,6..6,65, 38 Fotos, kappa nicht messbar). Kameras aus `ebenen/f03_wand/`.
3. **Z3 Galerie** (`audit/umgang_auto.json` z 35,98-36,83: Pfostenkanten [2,4,2,2], Schwelle und Raehm). Je Wand mit Sweep-Punkten.
4. **Z4 Konsolen Vorbau f00_vb0** (`audit/ebenen_masse.json`, 5 Konsolen bei z 10,47). Kameras aus `ebenen/f00_vb0/`.
Zur Wiederholung kommen dieselben Zonen aus `schwabentor-1120` dazu (`ebenen/`, `audit/umgang_auto.json`, `ebenen_masse.json`), nur
wenn Z1 besteht.

Die Kameras: `kam_wand.json` und `kam_plus.json` sind die SfM-Posen im Modellrahmen (Rn, tn, C) mit Intrinsik
(SIMPLE_RADIAL f, cx, cy, k1), also genau das, was auch der Sweep bekommt. Dazu kommen die Fotos aus `daten/schwabentor-1122/fotos`.

## 2. Was in LIMAP hineingeht und was nicht (Zirkularitaets-Liste)
Die API ist pylimap 2.0 (`limap/runners/automatic_structure_triangulation.py`). Die alte `line_triangulation` bzw. `cfgs/triangulation`
gibt es dort nicht (Skeptiker Punkt 1).
- REIN: Fotos, Posen und Intrinsik aus dem SfM, als punktloses COLMAP-Modell geschrieben.
- Nachbarn: werden explizit uebergeben (`neighbors=`) und kommen nur aus der Kamerageometrie (Blick auf die Zonenmitte, Schnittwinkel
  3-40 Grad, Abstandsverhaeltnis 0,5-2). Ohne Uebergabe wuerde LIMAP sie aus der Ko-Sichtbarkeit von 3D-Punkten nehmen
  (`structure_frontend.py:228-262`).
- PFLICHTSCHALTER (in `lauf.json` mitschreiben und pruefen):
  - `use_exhaustive_line_matching=True`, also kein Deskriptor, kein GlueStick, kein SuperPoint;
  - `use_groups=False`, also kein JLinkage, kein pxwplanar, keine Fluchtpunkt- und Ebenenpruefung;
  - `line_triangulation.use_point_assisted_triangulation=False` und `line_triangulation.use_vp_assisted_triangulation=False`;
  - `skip_point_detection=True` und `skip_point_matching=True`, also kein ALIKED und kein LightGlue;
  - `run_bundle_adjustment=False`.
- WAECHTER: Das Zwischenmodell `point_triangulation` muss 0 3D-Punkte haben, sonst wird der Lauf ungueltig.
- Bereichskasten: Er ist KEINE Eingabe von `global_line_triangulation` (`sfm/pipelines.py:35-56`). Uebergeben wird er nur als `ranges`,
  damit LIMAP keine Ranges aus Punkten rechnet. Fuer die Messung ist er ein reiner Nachfilter (Lage-Veto), siehe N5.
- NICHT REIN: dichte Wolke, MVS-Tiefenkarten, SfM-3D-Punkte, neu triangulierte Punkte, `sweep.npz`, `ebene.stl`, Netz,
  linien_auto-Masse.
- GEMEINSAM MIT DEM SWEEP: dieselben Posen. Ein Posenfehler verschiebt also beide gleich. Darum beweist die Naehe LIMAP-zu-Sweep (M1)
  allein nichts. Wahrheit ist nur die Holdout-Fotokante (M2). Zusaetzlich wird der Reprojektionsfehler der B-Posen gemeldet
  (Skeptiker Punkt 9).

## 3. Messgroessen
Die Fotos jeder Zone werden geteilt. A ist die Eingabe mit etwa 2/3 der Fotos. B ist der **Holdout** mit etwa 1/3, als
**zusammenhaengende Blickwinkel-Bloecke** gewaehlt. B-Fotos, die naeher als 3 Grad an einem A-Foto liegen (Serienbilder), werden
gestrichen (Skeptiker Punkt 8). LIMAP sieht nur A.
Auch der **Sweep wird fuer den Vergleich nur auf A neu gerechnet** (`kanten_tiefe_sweep_flaeche.py` mit derselben Kamerajson ohne B).
Grund: Der Sweep der Kette hat alle Fotos als Referenz und Nachbarn genutzt, also auch B. Das waere ein Holdout-Leck (Skeptiker Punkt 5).
Daraus kommen die Referenzkanten fuer K_S (`linien_bauteile.py --nur fid` auf dem A-Sweep, Ausgabe nur in rcdaten/tmp).
**Gemeinsame Referenzliste** fuer K_L und K_S: die Zonenkanten aus `linien_auto` (waagerecht), die Pfosten aus `umgang_auto` und die
Konsolen und den Kasten aus `ebenen_masse`, alle aus der Kette mit allen Fotos. Gezaehlt wird die **belegte Laenge** in m, nicht die
Stueckzahl. Vorher werden LIMAP-Stuecke auf derselben Kante zusammengefuehrt (kollinear, <= 5 cm, Luecke <= 0,3 m). Waagerechte und
senkrechte Kanten werden getrennt berichtet (Skeptiker Punkt 6).
Die Winkelschwelle ist als **Endpunktabstand** formuliert: beide Endpunkte der LIMAP-Linie <= 5 cm von der Referenzgeraden. Bei langen
Kanten entspricht das etwa 1 Grad, bei kurzen Konsolen ist es nicht strenger als 5 cm (Skeptiker Punkt 10).
- **M1 Deckung gegen den Sweep.** Anteil der Sweep-Kanten der Zone mit einer LIMAP-Linie, die drei Bedingungen erfuellt:
  senkrechter Abstand <= 5 cm (Median ueber die Ueberlappung), Winkel <= 1 Grad und Ueberlappung >= 50 % der Kantenlaenge.
  Sweep-Kanten sind die Kanten aus `linien_auto.json` (z, u0, u1, ausladung mit Wandrahmen o, d, n, w), die Pfostenkanten aus
  `umgang_auto.json` und die Konsolen- und Kastenlinien aus `ebenen_masse.json`.
- **M2 Fotobeleg am Holdout (Hauptgroesse).** Jede 3D-Linie wird in die B-Fotos projiziert, in denen sie im Bild liegt. Eine Linie
  gilt als belegt, wenn in >= 50 % dieser Fotos >= 70 % ihrer Pixel <= 2 px von einer Fotokante liegen.
  Als Fotokante dient OpenCV-Canny mehrstufig, auf 1500 px Bildbreite normiert wie der Sweep.
  - **Richtungspflicht:** Ein Pixel zaehlt nur, wenn die Gradientenrichtung <= 10 Grad von der Liniennormalen abweicht.
  - **Zufallsbasis je Foto:** Dieselbe Linie wird um 5, 10 und 20 px senkrecht versetzt und um 3 Grad gedreht. Gemeldet wird
    **M2 minus Zufallsbasis**. Grund: Canny feuert auf Bruchstein und Fugen fast ueberall, und die Stabilkarte des Sweeps
    (`kanten_stabil.py`) ist selbst Canny-artig. Ohne diese Basis waere das Mass zugunsten des Sweeps verzerrt (Skeptiker Punkt 4).
  - Belegt heisst: M2 minus Basis >= 0,3 in >= 3 Holdout-Fotos.
  Dieselbe Pruefung bekommen die Sweep-Kanten aus dem A-Sweep. Der faire Vergleich ist **K_L = belegte Referenzlaenge mit LIMAP**
  gegen **K_S = belegte Referenzlaenge mit dem A-Sweep**.
- **M3 Zusatzlinien.** LIMAP-Linien mit M2-Beleg (gleiche Regel: >= 3 Holdout-Fotos ueber der Basis), die keine Referenzkante und
  keine A-Sweep-Punkte in der Naehe haben (Abstand <= 5 cm, >= 10 Punkte). Gezaehlt werden Anzahl und Laenge, dazu kommt eine Liste mit
  Bild. Ob eine Zusatzlinie ein Bauteil ist, wird NICHT hier entschieden. Das bleibt eine spaetere Abnahme
  (Regel "Beobachtung nur als Abnahme").
- **M4 Masse.** Gesimshoehe z und Ausladung, gemessen als Abstand von Vorderkante zu Wandanschlusslinie aus LIMAP-Linienpaaren,
  gegen den Wert in `linien_auto.json`. Die Masse werden nur gemeldet, nicht uebernommen.
- **Bild je Zone:** ein Holdout-Foto mit den LIMAP-Linien in Gruen und den Sweep-Kanten in Rot, dazu eine Legende mit M1 bis M3.

## 4. Nullkontrollen (alle muessen bestehen)
- **N1 Kameras vertauscht:** Die Posen werden zufaellig unter den A-Bildern permutiert, die Bilder bleiben. Bestanden, wenn K_L
  <= 10 % des echten Werts ist. Das ist nur die grobe Pflicht, weil vertauschte Posen ohnehin kaum triangulieren
  (Skeptiker Punkt 7).
- **N2 Posenstoerung abgestuft (Hauptkontrolle):** Jede A-Pose wird zufaellig gestoert, mit festem Seed in vier Stufen:
  2 cm/0,02 Grad, 5 cm/0,05 Grad, 10 cm/0,1 Grad und 30 cm/0,3 Grad. Verlangt ist, dass K_L und M2-minus-Basis **monoton fallen** und
  bei 10 cm/0,1 Grad um mindestens 30 % relativ niedriger liegen.
- **N2b Linien verschoben:** Die fertigen Linien werden in z um eine halbe Profilteilung verschoben (Haelfte des kleinsten
  Kantenabstands im Profil, beim Gesims f01 0,55/2 m). Sie duerfen so nicht die Nachbarkante treffen. Zusaetzlich gibt es eine
  Verschiebung um 0,5 m senkrecht zur Wand. Beide Male muss M2-minus-Basis um mindestens 50 % relativ fallen.
- **N3 Eingabe halbieren:** A wird in A1 und A2 geteilt. Beide Laeufe muessen dieselben belegten Kanten liefern (K_L +-1, Lage <= 5 cm).
  Faellt die Zahl ab, wird das berichtet, aber die Lage muss gleich bleiben.
- **N4 Detektor tauschen:** DeepLSD gegen OpenCV-LSD. Die M4-Masse muessen <= 5 cm gleich sein. Das ist zugleich die Produktfrage
  aus der Lizenz.
- **N5 Bereichskasten (Nachfilter):** Gezaehlt werden die belegten Linien in einem Saum von 0,5 m knapp ausserhalb des Kastens. Liegen
  dort viele belegte Linien, schneidet der Kasten echte Struktur ab. Das wird gemeldet, und dann wird der Kasten fuer die Zone
  vergroessert.

## 5. Abbruchregel (Stopp und Registerzeile)
Gestoppt wird, wenn einer dieser Faelle eintritt:
- K_L < K_S in Z1, also weniger belegte Referenzlaenge als der A-Sweep. M3 wird trotzdem gemeldet.
- Der Waechter meldet Punkte im Zwischenmodell (> 0 3D-Punkte) oder ein Pflichtschalter fehlt in `lauf.json`.
- N1, N2 (monoton) oder N2b besteht nicht.
- Ein LIMAP-Lauf dauert mehr als 15 min, Z1 insgesamt mehr als 90 min, oder ein Lauf braucht mehr als 6 GB RAM oder mehr als 2,5 GB VRAM.
- Die Installation braucht mehr als 1 h oder mehr als 20 GB.
Weiter zu Z2 bis Z4 geht es nur, wenn Z1 ohne Stopp durchlaeuft.

## 6. Budget
- Rechner: RTX 4060 mit 8188 MiB, VRAM-Summe <= 7000 MiB, 15 GB RAM. Root hat 14 GB frei, deshalb nichts auf Root.
- Job: `bash tools/job_start.sh` mit `JOB_GPU_MB=2500` und `JOB_RAM_MB=6000`, nur DeepLSD auf der GPU. Die Triangulation laeuft auf der
  CPU mit `nice`. Vorher ein Dummy-Test mit 4 Fotos.
- Platz: <= 5 GB unter `/media/oem/rcdaten/tmp/limap_agent`. Nie in `/media/oem/scan/rc-park_daten` schreiben.
- Zeit je LIMAP-Lauf: <= 8 min bei `max_image_dim=1600` mit 20-40 Fotos. Je Zone sind etwa 9 Laeufe noetig: echt, N1, N2 in
  4 Stufen, N3 in 2 Haelften und N4. Dazu kommt ein A-Sweep (<= 5 min GPU). Das ergibt etwa 75 min je Zone.
- **Z1 komplett <= 90 min.** Z2 bis Z4 folgen nur nach bestandenem Z1, in einem eigenen Auftrag oder Folgeschritt (Skeptiker Punkt 10).

## 7. Entscheidungsregel (fuer spaeter, nicht in diesem Auftrag)
- **Einbauen** (als Gegenprobe oder Ergaenzung der Kantenstufe, mit eigenem Eingangs-Tor) nur, wenn ALLE Bedingungen gelten:
  - K_L >= K_S in >= 3 von 4 Zonen;
  - N1 bis N5 bestehen;
  - der Produktpfad ist lizenzfrei, also OpenCV-LSD nach N4 oder eigene Segmentierung.
  M3-Zusatzlinien allein reichen nie (Skeptiker Punkt 11). Sie gehen nur als Kandidatenliste in eine Abnahme.
- **Mehr messen:** Die Kontrollen bestehen, aber K_L ~ K_S und M3 = 0 bis 1.
- **Nicht einbauen:** Abbruchregel aus Abschnitt 5.

## 8. Ergebnis Phase 2 (25.11.2026, 11:38-12:10)
Umgebung: Kopie `/media/oem/rcdaten/venv-limap`. Darin sind nur opencv-python 5.0.0.93 (statt 4.7.0.72, die nicht zu NumPy 2 passt) und
scikit-image 0.26 (BSD-3) neu. Das Original ist unberuehrt. Daten, Laeufe und Bilder liegen unter
`/media/oem/rcdaten/tmp/limap_agent/z1/`. Der Job hiess `rcpark-limap-z1`.
Die Zone ist Z1, Gesims f01 (z 26,2-27,6, u -4,55..4,45). Es gibt 33 Front-Kameras: A = 22, B = 7 als Holdout-Bloecke,
4 Serienbilder wurden gestrichen. Die Referenz besteht aus 3 Kanten mit zusammen 17,75 m.
Zum Vergleich wurde dieselbe Wand als ganze Zone gemessen ("ganz", 54 Referenzkanten, 117 m).
Waechter: Das Zwischenmodell hatte 0 3D-Punkte, alle Pflichtschalter waren gesetzt.
Kosten je Lauf: 17-41 s und 1,6 GB RAM. **Der VRAM lag bei 3,45 GB und damit ueber dem Planwert von 2,5 GB.** Die Grenze von
7 GB fuer die ganze Karte wurde eingehalten, und es lief kein anderer GPU-Job.

Ergebnis Z1 Gesims:
- DeepLSD: 391 Linien, davon 1 in der Zone und 0 belegt. **K_L = 0,0 m.**
- OpenCV-LSD (N4): 366 Linien, davon 6 in der Zone und 3 belegt. **K_L = 1,4 m.**
- A-Sweep: **K_S = 7,5 m** von 17,75 m.
- Damit greift die Abbruchregel K_L < K_S. Z2 bis Z4 sind nicht gelaufen.
- M4 (Gesimsmasse aus LIMAP) ist nicht bestimmbar, weil es keine Linien am Gesims gibt.

Ergebnis ganze Wand f01 (Gegenprobe, ob die Linien ueberhaupt echt sind), DeepLSD:
- 307 Linien in der Zone, davon **227 am Holdout belegt**.
- Score 0,80 gegen eine Zufallsbasis von 0,43.
- Die Linien liegen im Median 7 cm vor der Wandebene, und das ohne Wolke.
- K_L = 4,8 m gegen K_S = 10,7 m von 117 m waagerechter Referenz.
- M3 (Zusatzlinien): 186 Linien mit zusammen 131 m, die weder die Referenz noch der A-Sweep haben. Im Bild sind das
  Steinfugen, Eckquader-Raender, der Ortgang und das Vordach des Nachbarhauses. Das ist Textur oder Nachbarbau und kein Bauteilbeweis.

Nullkontrollen (ganze Wand, belegte Linien):
- **N1** Posen vertauscht: 4 Linien, 0 belegt. **Bestanden.**
- **N2** Posenstoerung, Reihe: echt 227, 2 cm 178, 5 cm 91, 10 cm 35, 30 cm 1. Die Reihe faellt monoton, bei 10 cm um 85 %.
  **Bestanden.**
- **N2b** 0,5 m vor die Wand: 10 belegt (-96 %). Halbe Profilteilung (0,275 m in z): 47 belegt (-79 %). **Bestanden.**
- **N3** Halbierung: A1 157, A2 62 belegt. **Nicht stabil.** Die Haelften waren zufaellig aufgeteilt, und A2 hat weniger gute
  Paare. Der Lagevergleich ist nicht gerechnet.
- **N4** Detektortausch: OpenCV-LSD 182 belegt gegen DeepLSD 227. Damit ist der Produktpfad ohne AGPL etwa gleichwertig. Ein
  Massvergleich ist mangels Gesimslinien nicht moeglich.
- **N5** Saum: In Z1 0 belegte Linien im Saum, ganze Wand 18.

Bilder: `z1/echt_bild.jpg` (Holdout IMG_113852, Gesims-Referenz rot, LIMAP gruen) und `z1/ganz_echt.jpg` (Holdout usb0_153134,
ganze Wand). Auf beiden fehlt LIMAP an den langen Waagerechten, also an Gesims, Bandkanten und Feldgrenzen. Dicht ist es an
senkrechten Fugen und Eckquadern.

**Urteil: NICHT einbauen fuer Gesimse und waagerechte Linien-Bauteile.** Fuer senkrechte Kanten (Galerie-Pfosten, Eckquader,
Ortsteine) heisst es **mehr messen**, mit eigenem Messplan, weil Z3 nach der Abbruchregel nicht gelaufen ist.
**Ursache eingegrenzt, aber nicht geklaert** (Diagnose ohne Rechenlast, 25.11.):
- (a) Die Epipolar-Entartung ist **WIDERLEGT**. Der Winkel zwischen Gesimslinie und Epipolarlinie liegt ueber alle Nachbarpaare
  im Median bei 30 Grad, nur 12 % der Paare liegen unter 5 Grad. Eine senkrechte Kante an derselben Stelle kommt auf 43 Grad.
- (b) Die 2D-Erkennung ist **in Ordnung**. Die DeepLSD-Segmente decken die obere Gesimskante (z 27,36) in 18 von 19 A-Bildern zu
  100 % ab (Median), die Kante z 26,81 in 9 von 21 Bildern.
- (c) Der Bereichskasten ist **ohne Einfluss**. Mit 4-fachem Kasten kommt dasselbe Ergebnis heraus, bitgleich 391 Linien.
- (d) Der Verlust entsteht also in der LIMAP-Triangulation selbst. Aus 32 999 2D-Linien in 22 Bildern werden nur 1066 Vorschlaege
  und 391 3D-Linien.
- Verdaechtig sind die Vorschlags- und Filterstufe im exhaustive-Modus (iou_threshold 0,1, filtering2d, sensitivity) und die
  Zerstueckelung langer Segmente. Das ist ungeprueft, und es wurde absichtlich nicht weiter an Parametern gedreht.
Offen ist ausserdem die VP-gestuetzte Triangulation (`use_vp_assisted_triangulation`). Sie nutzt nur Bildlinien und waere daher
nicht zirkulaer. Die Lizenz von JLinkage ist vorher zu pruefen.

## 9. Test T1-T4 vom 28.11.2026 (Agent-Zweig, nur Test, Lizenz egal)
Fuer den Turm-Kettenlauf abgebrochen (Koordinator). Daten: `/media/oem/rcdaten/tmp/limap_t1` (T1) und `/media/oem/rcdaten/tmp/limap_t2` (T2).
Werkzeuge: `tools/limap_zone.py` mit neuen Schaltern (`--gluestick --topk --vp --ebenen --punkte --ba --setze --det_aus --merge`),
`tools/limap_trichter.py`, `tools/limap_senkrecht.py`, `tools/limap_draufsicht.py`. Alle Laeufe nutzen die DeepLSD-Linien von z1/echt wieder
(`--det_aus`), deshalb brauchen die Parameterlaeufe keine GPU.

Ursache fuer die fehlenden Gesimslinien (Trichter, `limap_trichter.py` auf z1/echt):
- An den 3 Gesimskanten gibt es 38-58 2D-Segmente in 17-21 Bildern.
- Daraus entstehen 780-1878 Paare, davon 214-375 mit IoU >= 0,1. Davon liegen 116-164 Vorschlaege <= 20 cm an der Referenz, aber nur 9-15 <= 5 cm.
- Die Vorschlaege streuen um die Referenz: im Median dz ~0 und dw -3 bis -7 cm, p10/p90 aber +-20 cm in z und w.
- Im Endmodell bleibt 0 davon uebrig.
- Damit liegt der Verlust in der Auswahl und Bewertung im exhaustive-Modus. ANNAHME: Mehrdeutigkeit zwischen parallelen Waagerechten.

T1 (Z1, K_S = 7,5 m von 17,75 m):
- Basis wiederholt bitgleich mit 391 Linien, K_L = 0.
- Einzelparameter, alle mit K_L = 0: iou 0, sensitivity 85, fullscore 0,5, scale_inv 0,02 und 0,05, linker3d Winkel 20, n_visible 2,
  filtering2d 10 px/15 Grad, sv 85, overlap 2, min_length 40, 2D-merge, nb 20.
- Alle Lockerungen zusammen: K_L = 5,7 m. Ganze Wand 11,6 gegen 10,7 m.
- **GlueStick statt exhaustive: K_L = 7,0 m** (die Kante z 26,81 ganz, Sweep dort 3,3 m; die Kante z 27,36 mit 0 gegen Sweep 4,2 m).
  Ganze Wand: K_L 10,6 gegen K_S 10,7 m, 310 belegte Linien, Score 0,82 bei Zufall 0,45.
  Nullkontrollen: N1 (Posen vertauscht) 0 Linien. N2 (10 cm Posenfehler) 92 Linien, K_L 0.
- GlueStick+VP: K_L = 0. GlueStick+VP+Punkte+BA (also LIMAP-Standard ohne Ebenen): K_L = 0. Ursache ungeklaert.
- Exhaustive mit VP auf der CPU: Abbruch nach 15 min (Abbruchregel).
- Nicht gelaufen (Stopp durch den Koordinator): Wiederholbarkeit GlueStick (gs_seed), N2 bei 5 cm, topk 3/10, GlueStick nb 20,
  GlueStick+OpenCV-LSD, VP+Lockerung.
- pxwplanar fehlt in venv-limap und ist nicht installiert.

T2 Senkrechte (ganze Wand f01, `limap_senkrecht.py`):
- Ganze Wand, Basis: LIMAP hat 128 belegte Senkrechte mit 104 m. Die Sweep-Punkte decken davon nur 15 m ab, die Lage stimmt dort (dw -0,9 cm).
  Diese Linien liegen fast nur bei z 5-16, also an den Bossenfugen ueber dem Tor und an den Turmecken.
- Band der Eckquader (z 12-25):
  - Basis: LIMAP 16 Linien mit 34 m gegen Sweep 153 Linien mit 69 m.
  - GlueStick: LIMAP 25 Linien mit 22 m gegen 69 m.
  - Die Zahnung der Eckquader findet nur der Sweep (Bild `limap_t2/senk_gs_12_25.jpg`).
- N3 mit ausbalancierten Haelften ist **nicht gelaufen** (Stopp). Die Zone liegt bereit unter `limap_t2/zone_ganz_bal.json` und `n3.txt`.

T3 nur teilweise (ganze Wand bewertet, Galerie Z3 nicht). T4 LiP-Map lokal abgebrochen: Es braucht nvcc bzw. ein CUDA-Toolkit
(diff-rect-rasterization, pytorch3d) sowie conda mit py3.10 und torch 2.3.1, und hier fehlt beides. Die Einrichtung dauert sicher > 60 min, dazu kommt eine
eigene Posen-Umwandlung. Das ist Kandidat fuer den Pod-Agenten.

Bilder: `limap_t1/bild_gs.jpg` (GlueStick, Holdout IMG_113852), `limap_t1/bild_basis.jpg`, `limap_t1/drauf_z1_{basis,gs,locker}.jpg`,
`limap_t2/senk_echt.jpg`, `limap_t2/drauf_echt.jpg`, `limap_t2/senk_gs_0_99.jpg` und `limap_t2/senk_gs_12_25.jpg`.
