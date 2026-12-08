# Recherche 08.12.2026: Abweichungsfinder und Linien-Rekonstruktion gegen den Stand der Technik 2024-2026
Quelle: Werkzeug (Methoden-Review 08.12.: Finder-Recall 55 %, Aufloesung TOL_M 0,2 m ueber H0-Mindestmass). Nur gelesen + Web, nichts gerechnet, nichts installiert.
Skill geladen: stand-und-hebel. Regeln: OBERSTE REGEL `SPEC_GESTALT_AUS_FOTOKANTEN.md`; Lizenzen gegen `LIZENZ_WERKZEUGE.md`.
"Geprueft" = Lizenzdatei/Seite heute per WebFetch gelesen. Was nicht gelesen wurde, steht als "unklar". Keine Rechtsberatung.

## Ergebnis in Kurzform
- Zu (1): Die Literatur zur 3D-Aenderungserkennung (2023-2026) arbeitet fast nur auf OBJEKT-Ebene (verschobene Moebel, LEGO) mit Pixel-/Merkmalsdifferenz Render-gegen-Foto; feine Aufloesung < 10 cm fuer Gebaeudefassaden belegt keiner der gefundenen Texte. Naechster Verwandter ist Xia/Gao/Stoter 2025 (Oeffnungen auf LoD2 per Mask R-CNN), ohne Zentimeterangabe.
- Zu (2): Stand der Technik fuer Linien aus bekannten Kameras = LIMAP-Familie (LIMAP, CLMAP, IncreLM, LiP-Map) und Line3D++. LIMAP lief bei uns schon zweimal (Rauschboden). S23DR-Loesungen starten von Wolke (+Semantik) und haben NC-Gewichte: nicht verwendbar.
- Kein Fund ist ein Wundermittel; zwei bringen Ideen (Merkmalsraum-Differenz, Masken-Ausbreitung), zwei sind lizenzfrei testbar (IncreLM, Line3D++).

## Funde (beste zuerst)

### 1. Merkmalsraum-Differenz + Multi-View-Change-Gaussian ("Multi-View Pose-Agnostic Change Localization with Zero Labels", arXiv 2412.03911, 2024/25)
- Tut: 3DGS der Vorher-Szene, Render an Nachher-Kameras, Aenderung = DINOv2-Merkmalsdifferenz + SSIM; Masken trainieren ein Change-3DGS (je Gaussian Aenderungskanal), das Aenderungsmasken konsistent in alle Ansichten rendert; ab 5 Nachher-Bildern. Zahlen (Eigenangabe): PASLCD mIoU 0,461 / F1 0,612 (bestes Baseline ca. 0,27 mIoU); MAD-Real mIoU 0,132.
- Reife: Forschungscode, 1x RTX 4090 (24 GB) - fuer 8 GB nicht belegt. Aufloesung: Patchraster DINOv2 (14 px), also grob; < 10 cm nicht belegt.
- Lizenz Code/Gewichte: unklar (Seite nennt keine; Code ueber MV-3DCD.github.io, nicht geprueft). DINOv2 selbst Apache-2.0 (Register). DINOv3: Meta-Lizenz, heute gelesen (LICENSE.md): "You are granted a non-exclusive, worldwide, non-transferable and royalty-free limited license"; kein Satz, der kommerzielle Nutzung ausdruecklich erlaubt oder verbietet; Verbote: Reverse Engineering (1.b.iv), Exportkontroll-/Militaer-Zwecke (1.b.v); "Meta may terminate this Agreement if you are in breach" (6). Register: "umstaendlich"; DINOv2 vorziehen.
- Regel: Render gegen Foto als Vergleichsmass, keine Gestalt - vertraeglich. (Das 3DGS als Vorher-Modell waere eine Wolke-Gestalt: bei uns nicht noetig, Vorher-Modell ist das Mesh.)
- Versucht: DINOv2 nur als Bildsuche-Vorfilter (verworfen, `RECHERCHE_SEITEN_SFM_2026-11-21.md`); als Differenzquelle im Finder nicht im Register gefunden.

### 2. Line3D++ (Manhofer, Graz; aelter, weiter Referenz)
- Tut: Mehrbild-Linientriangulation aus bekannten Kameras (Liniensegmente je Bild, Gruppierung nach Sichtbarkeit/Konsistenz, Cluster zu 3D-Linie). Liest COLMAP `cameras.txt/images.txt/points3D.txt`.
- Reife: ausgereift, aber README (Jan. 2018): COLMAP-Schnittstelle von 2016, Autor pflegt sie nicht; Bilder muessen entzerrt sein (haben wir).
- Lizenz: geprueft, LICENSE-Datei: "Mozilla Public License Version 2.0"; README: "This software is published under the Mozilla Public License 2.0." Dateiweites Copyleft; Nutzung im Verkaufsprodukt erlaubt, Aenderungen an MPL-Dateien offenlegen. Abhaengigkeiten (Eigen, Boost, OpenCV, CUDA optional) nicht gelesen = unklar. Register bisher "ungeprueft" -> Code hiermit geprueft.
- 8 GB: CPU-tauglich. Regel: triangulierte Fotokanten = vertraeglich.
- Versucht: nur als Vorschlag (`RECHERCHE_BRUECKE_UND_PUTZ_2026-11-27.md` Z. 116-118); im Register kein Lauf gefunden (nicht erschoepfend gesucht).

### 3. IncreLM (BMVC 2024) und CLMAP (ECCV 2024), Bai/Cui/Shen, CASIA
- Tut: Nachfolger von LIMAP. CLMAP: Vorschlaege, Auswahl, Tracks, gemeinsame Optimierung mit 3D-Punkten, Ebenen und Fluchtpunkten (passt zu Fassaden). IncreLM: Segment fuer Segment, Ausreisser frueherer Schritte steuern spaetere, Track-Verschmelzung zu laengeren Tracks.
- Reife: Forschungscode, nur Linux, COLMAP 3.8 + PoseLib + HDF5 + PyTorch >= 1.12; Benchmarks Hypersim (>= 33 GB) / Tanks and Temples (>= 26 GB) laut README (Speicher-/Plattenbedarf, nicht VRAM). Genauigkeitszahlen nicht gelesen.
- Lizenz: IncreLM geprueft: Datei `LICENCE` = "BSD 3-Clause License / Copyright (c) 2024, Xulong Bai". CLMAP: GitHub-Seite zeigt "BSD-3-Clause license", Datei `LICENCE` vorhanden, Wortlaut NICHT gelesen = unklar bis gelesen. Beide bauen auf LIMAP und nennen DeepLSD/GlueStick: DeepLSD "MIT License / Copyright (c) 2022 Remi Pautrat" (geprueft), aber Register: Kern pytlsd AGPL-3 -> nur Test; mit OpenCV-LSD sauber. GlueStick-Gewichte ungeprueft.
- Regel: triangulierte Fotolinien vertraeglich; Ebenenzwang aus SfM-Punkten nur als Veto/Regulierer, nicht als Gestalt-Quelle (Grenzfall).
- Versucht: Vorgaenger LIMAP ja (Nr. 4); IncreLM/CLMAP nicht im Register gefunden.

### 4. LIMAP (Liu et al., CVPR 2023; 2.0 gepflegt)
- Tut: Referenz fuer 3D-Linien aus bekannten Kameras: Triangulation, Scoring, Tracks, Optimierung, Fluchtpunkt-/Punkt-Linien-Beziehungen.
- Lizenz: geprueft heute, LICENSE: "BSD 3-Clause License / Copyright (c) Shaohui Liu". Drittkomponenten (DeepLSD, SOLD2, HAWP, GlueStick, SuperPoint, Progressive-X) nicht geprueft; SuperPoint verboten.
- Versucht: JA, zweimal. BS61 (7.11.: 1773 Linien, 63 % Deckung gegen 36 % Kontrolle), BS65 (Kantenzwang im Rauschboden), 9.11. (Linien liegen nicht auf sichtbaren Kanten), 28.11. T1-T4 (nur Test). Siehe `NICHTS_GEBRACHT.md`, `Doku/projekt/kanten-messen/limap_messplan.md`. Die Nachfolger (3) loesen vor allem Tracks/Konsistenz; ob das unseren Rauschboden hebt, ist offen (ANNAHME: wenig).

### 5. Has Anything Changed? (Adam, Karantzalos, Grammatikopoulos, Sattler; arXiv 2312.01148, 2023)
- Tut: Tiefen-Render-und-Vergleich liefert unvollstaendige Aenderungs-Saatpunkte, generische 2D-Segmentmasken breiten sie ueber das ganze Objekt aus, Graphoptimierung ueber Ansichten. Datensatz 3RScan (Innenraum, Objekte).
- Reife: Forschung; Seite ohne Code-Link und ohne Zahlen. Lizenz: unklar (kein Code gefunden). Aufloesung: Objektebene, nicht Zentimeter.
- Uebertrag: "Saat -> Maske -> ganzes Bauteil" passt zu unseren Flecken (heute Pixel-Zusammenhaenge). SAM 2 laut Register Apache-2.0 (Gewichte vor Einsatz pruefen).
- Regel: nur Vergleich/Maske, keine Gestalt: vertraeglich. Versucht: nicht im Register gefunden.

### 6. Xia, Gao, Stoter: Oeffnungen auf LoD2 aus Schraegluftbildern (ISPRS Annals X-4/W6-2025; Repo YitongXia/LOD3-Model)
- Tut: 3D-Fassaden in mehrere Schraegbilder projizieren, per kleinste Quadrate systematische Versaetze ausgleichen, Fenster/Tueren mit Mask R-CNN detektieren, als wasserdichte Teile ins Modell. Naechster Verwandter unserer Methode.
- Lizenz: Repo nennt KEINE Lizenz = unklar, nicht nutzbar. Keine Genauigkeitszahlen auf der Paper-Seite gelesen. Reife: Studie/Thesis-Niveau, Mask R-CNN in Colab.
- Regel: Detektor-Boxen statt Fotokanten-Triangulation - nur Gegenprobe. Versucht: Fensterdetektion ja (Fassaden-Pipeline), dieses Paper nicht.

### 7. LiP-Map (arXiv 2602.01296, 01.02.2026)
- Tut: lernbare Rechteckebenen, deren Raender die 3D-Linien sind; Tiefen-/Normalenkarten + 2D-Linien als Aufsicht, keine Linienzuordnung. Eigenangabe F-Score (5 mm): ScanNetV2/LSD 0,444 gegen LIMAP 0,144; Hypersim 0,442 gegen 0,309; ScanNet++/DeepLSD 0,400 gegen 0,077; 3-5 min/Szene auf RTX A6000 (48 GB).
- Lizenz: Repo calmke/LiPMAP ohne LICENSE-Datei laut Register (Z. 207) = unklar, nicht verwendbar. Braucht Tiefenkarten (Wolke/Monokular) = Gestalt aus Tiefe, kollidiert mit der OBERSTEN REGEL, ausser Tiefe nur Regulierer. 48 GB: fuer 8 GB nicht belegt.
- Versucht: nur Lizenzprobe, nicht gelaufen.

### 8. S23DR / HoHo25k: Dach-Wireframe (Gewinner 2025 arXiv 2506.16421; 2026 WireDiT)
- Tut: aus SfM-Punkten + Tiefe + Semantik Eckpunkte und Kanten des Daches lernen (2025: zwei PointNet-artige Netze, HSS 0,43; 2026-Gewinner HSS 0,654, Flow-Matching-DiT, 64 Eckpunkt-Slots).
- Lizenz WireDiT (HF-Modellkarte gelesen): "apache-2.0-code-cc-by-nc-weights"; Code Apache-2.0, S23DR-Gewichte CC BY-NC 4.0, Building3D-Gewichte CC BY-NC-SA 4.0; Daten unter Challenge-Datenlizenz. Gewichte NC = nicht fuer das Verkaufsprodukt.
- Regel: Eingabe Wolke + Semantik, Ausgabe gelernte Dachform = Gestalt aus Wolke/Prior -> VERLETZT die oberste Regel. Fuer Muenster-Masswerk ungeeignet (US-Wohnhaeuser, Dachlinien). Nicht einsetzen. Versucht: nein.

## Vergleich mit unserer Methode (ehrlich)
Wo wir besser sind: (a) Wir rendern das GANZE Modell gegen JEDES Foto mit SfM-Kamera ohne Zonen und buendeln Flecken per Mehrfoto-Quote und Raumschnitt in 3D; die gefundene Literatur vergleicht ein Foto-Paar oder arbeitet auf Objektmasken, ohne Verdeckungs-/Quotenpruefung ueber viele Kameras (Ausnahme: das 3DGS-Verfahren, das aber ein Gaussian-Modell statt unseres druckbaren Netzes braucht). (b) Wir haben Foto-Toleranz je Kamera (Himmelsumriss-Rauschen) und Stoerer-Maske (SegFormer); die Papers nutzen feste Schwellen oder gelernte Masken. (c) Gestalt aus Kanten statt gelernter Priors: S23DR/LiP-Map wuerden die oberste Regel brechen.
Wo wir schlechter oder blind sind: (a) Recall 55 % und TOL_M 0,2 m: Relief/Fensterrahmen < 10 cm sehen wir nicht; die Literatur belegt das aber ebenfalls nicht (kein Fund mit gemessener < 10-cm-Aufloesung an Fassaden) - "andere koennen es" ist nicht belegt, die Luecke bleibt unsere. (b) Wir vergleichen nur KANTEN; Material-, Textur- und Flaechenfehler (falsche Wandtiefe bei gleicher Silhouette) sieht Merkmalsraum-Differenz teilweise. (c) Flecken sind Pixel-Zusammenhaenge, keine Bauteile; Masken-Ausbreitung (Fund 5) liefert vollstaendige Bauteilflaechen und senkt Zersplitterung. (d) Linien: LIMAP und Nachfolger sind besser auf Konsistenz (Tracks, Ebenen, Fluchtpunkte), scheiterten bei uns aber im Rauschboden; unsere Sweep-Methode ist spezialisiert, die Nachfolger sind ungemessen.

## Bausteine zum Uebernehmen (maximal 3; Aufwand = ANNAHME)
1. DINOv2-Merkmalsdifferenz (Apache-2.0) + SSIM als ZWEITE Fleckenquelle im Abweichungsfinder (nur Render gegen Foto, an Fleck-Kandidaten, Patchgroesse an Zonenfeinheit angepasst). Faengt Flaechen-/Materialfehler, die der Kantenfinder verfehlt. Aufwand ANNAHME 2-3 Tage Agent + 1 Kurzlauf; Messgroesse: Befund-Pruefsatz-Recall (`tools/test_befund_pruefsatz.py`) gegen 55 %. DINOv3 nicht (Lizenz).
2. Masken-Ausbreitung (Fund 5): Finder-Flecken als Saat, SAM-2-Segmente (Apache laut Register, Gewichte vor Einsatz lesen) fuer Ausdehnung und Bauteilzuordnung; zersplitterte Flecken zu einem Bauteil. ANNAHME 2 Tage. Messgroesse: Flecken je bekanntem Nutzerbefund (soll 1 statt n).
3. Gegenprobe Linien: Line3D++ (MPL-2.0) und IncreLM (BSD-3, OpenCV-LSD statt DeepLSD) auf EINER Zone (Muenster-Rippen oder Bruecke) gegen unseren Kanten-Tiefen-Sweep, nur Messung nach `versuch-messen`, CPU. ANNAHME 3 Tage inkl. COLMAP-3.8-Umgebung. Abbruch, wenn wie BS61/65 im Rauschboden (Erwartung niedrig).
Nicht uebernehmen: S23DR (Regel + NC), LiP-Map (Lizenz unklar, Tiefenaufsicht).

## Quellen
- arXiv 2312.01148; 2412.03911; 2411.03706 (3DGS-CD); 2512.22830 (SCaR-3D); 2605.07203; 2602.01296 (LiP-Map); 2506.16421 (S23DR 2025); HF jskvrna/2026_s23dr
- github.com/cvg/limap (LICENSE), github.com/manhofer/Line3Dpp, github.com/3dv-casia/IncreLM (LICENCE), github.com/3dv-casia/clmap, github.com/cvg/DeepLSD (LICENSE), github.com/facebookresearch/dinov3 (LICENSE.md), github.com/YitongXia/LOD3-Model
- ISPRS Annals X-4/W6-2025 S. 225 (Xia et al.)
