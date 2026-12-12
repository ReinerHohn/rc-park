# Recherche "besser machen" (25.11.2026) – Stand der Technik gegen die 8 Schwaechen

Nur Recherche (Web + Repo gelesen), kein Rechenlauf, nichts gebaut. Lizenzen am 25.11. an der Quelle gelesen
(GitHub-API-Feld `license`, LICENSE- bzw. README-Text), wo nicht anders vermerkt. Zahlen aus Papern sind als "laut Paper" markiert.
Keine Rechtsberatung. Webinhalte wurden nur als Daten gelesen.

Rechner (nvidia-smi und free, nur gelesen): RTX 4060 Laptop mit 8188 MiB (Budget 7000 MiB), **RAM 15 GB, nicht 32 GB** (plus Swap).
Das schliesst grosse Feed-Forward-Modelle auf vielen Bildern zugleich aus und spricht fuer Verfahren, die je Bauteilzone arbeiten.

## Vorpruefung: was schon versucht oder gesperrt ist (nicht wiederholen, ausser die Ursache gilt nicht mehr)
- **LIMAP**: lief am 7.11. (BS61: 1773 Linien, 63 % auf Fotokanten gegen 36 % bei der verschobenen Kontrolle, also echte Linien).
  Als globaler Kantenzwang fuer das Netz kam nur Rauschen heraus (BS65). Der Prototyp vom 9.11. nutzte Wolkentiefe in einem 3-m-Ausschnitt
  und traf kaum Kanten. **Benannte Ursachen**: (a) Linien wurden als Zwang fuer ein Wolkennetz benutzt, nicht als Mass fuer ein Bauteil;
  (b) Tiefe kam aus derselben Wolke, die Messung war also zirkulaer; (c) als Detektor lief nur LSD.
  **Frage an Sie, mein grosser Meister: gelten diese Ursachen noch?** Ich meine nein, siehe Idee 1.
- **PolyFit-Nachbau** (Ebenenzellen + Min-Cut, BR/BS49b): kein Gewinn. CGAL, PolyFit und City3D sind GPL bzw. brauchen Gurobi, also nur zum Test.
- **3DGS/2DGS als Netzquelle** (BR): schlechter, Ursache "uneinheitliche Fotos, Ueberanpassung". Inria-3DGS, 2DGS, PGSR, GOF, MILo und
  GS4Buildings sind NC. gsplat (Apache-2.0) ist frei.
- **Freie Netzverfeinerung mit PyTorch3D gegen Canny** (BS38/BS93/BS114): Ueberanpassung, global schlechter. **CMA-ES Stufe 4** verworfen.
  Ursache: viele freie Vertices bzw. eine globale Kennzahl, die nicht monoton mit der Guete steigt.
- **Mono-Tiefe**: Depth Anything V2 als metrische Hoehe verworfen (Korrelation 0,16, erfindet Relief). DA3-BASE als Fuelltiefe brachte
  keinen klaren Gewinn (20.11.).
- **Matching**: LightGlue+ALIKED verbog das Netz (1.11.). FlexGlue ist Standard. LoMa-Standardgewichte, MASt3R/DUSt3R, VGGSfM,
  Pi3 und VGGT-1B sind NC. Pi3 heute erneut geprueft: Code BSD-3, aber **Gewichte Pi3/Pi3X CC BY-NC 4.0** laut README.
- **Schattierungstor** (17.11.): verfehlt, Korrelation 0,02-0,17.
- **nvdiffrast** heute erneut gelesen: "Nvidia Source Code License (1-Way Commercial)", Abschnitt 3.3: "only may be used or intended for use
  non-commercially". **Weiterhin gesperrt.**
- **SegFormer-Masken** sind NC (Erkenntnis 21.11.). Ein Ersatz steht noch aus (Idee 11).
- Es gibt bereits: `rund_aus_umriss.py` und `rund_aus_huelle.py` (Rundkoerper; Haube rc 4), `foto_auftrag.py`, `foto_auftrag_skizze.py`,
  `abdeckung_quellen.py`, `render_kern.py` (eigener GPU-Rasterer), PyTorch3D 0.7.9 kompiliert, OWLv2, SAM ViT-B, Vektorkontur-Regel (Uhr 25.11.).

Beobachtung aus dem Repo, keine Recherche: Der groesste Verlust (11/11 in Kette 1120, danach 4-5/11) ist ein **Rueckschritt zwischen
Laeufen**, kein fehlendes Verfahren. Neue Methoden helfen nur, wenn jede neue Stufe ihr eigenes Eingangs-Tor hat (Plan P3, Kantenpunkte je Zone).
Das gilt fuer alle Ideen unten.

---

## Die 12 Ideen, nach erwarteter Wirkung sortiert

### 1. Linien-Triangulation je Bauteilzone (LIMAP mit DeepLSD/ScaleLSD, nur Posen, ohne Wolkentiefe)
- **Loest**: Schwaeche 4 (Gesims, Rippen, Konsolen, Streben) und 3 (Pfostenkanten), dazu Dachkanten bei Schwaeche 6.
  Lange gerade Kanten werden aus vielen Fotos zu 3D-Segmenten mit Linien-Buendelausgleich trianguliert. Das ist die Kernmethode in Reinform.
- **Quelle**: LIMAP, "3D Line Mapping Revisited", CVPR 2023, https://github.com/cvg/limap, https://arxiv.org/abs/2303.17504
  (aktiv, letzter Push 30.09.2026). Detektoren: DeepLSD, https://github.com/cvg/DeepLSD, und ScaleLSD, https://github.com/ant-research/scalelsd.
  Neuere Line-SfM-Arbeit 2025 mit freier Lizenz: **nicht belegt** (Suche ohne Treffer). LiP-Map hat keine Lizenz (Register 22.11.).
- **Lizenz**: LIMAP BSD-3 ✓. DeepLSD MIT ✓, README: "Both models are released under an MIT license" (Gewichte wireframe und MegaDepth).
  ScaleLSD MIT laut GitHub-API (Gewichtelizenz ungeprueft). GlueStick (Linien-Matcher) MIT ✓. **SuperPoint (Magic Leap) nicht verwenden.**
- **Aufwand**: 2-3 Tage, venv-limap gibt es schon. GPU nur fuer DeepLSD (unter 2 GB), Triangulation auf der CPU, RAM unter 4 GB je Zone.
- **Messplan**: Messgroesse ist der Abstand Modellkante zu 3D-Linie in cm und die Foto-F1 der Linienzone (`teil_fotoform.py`) auf
  Holdout-Fotos. Nullkontrolle: dieselbe Zone um 0,5 m verschoben (bei BS61 sank die Deckung von 63 % auf 36 %), dazu ein Tauschtest
  mit anderem Detektor (LSD gegen DeepLSD), bei dem die Masse gleich bleiben muessen. Abbruch, wenn auf Holdout weniger als 50 % der
  Linien auf Fotokanten liegen oder das Gesims-Mass um mehr als 5 cm zwischen den Detektoren springt.
  **Zuerst am Gesims bzw. Traufkasten Schwabentor** (lange Gerade, Hand-Sollwert vorhanden), dann an den Galerie-Streben.
- **Risiko Kernmethode**: gering, denn es ist Fotokante plus Triangulation. Die Wolke darf nicht als Tiefe dienen, sonst ist es wieder zirkulaer.
- **Nicht bauen**: als globalen Netzzwang (das ist BS65) und fuer Masswerk aus Fernfotos (Rippen von 3-5 px).

### 2. Pfosten- und Holztiefe aus Schraegansichten: b·|cos a| + t·|sin a| als Ausgleichsrechnung
- **Loest**: Schwaeche 3. Jedes Foto misst die scheinbare Breite w eines Pfostens unter dem Blickwinkel a zur Wandnormalen.
  Mit mindestens 3 Winkeln ergeben sich Breite b und Tiefe t, robust per Huber-Ausgleich mit Kovarianz.
  Mit Idee 1 zusammen: die 2-4 senkrechten Kanten eines Pfostens triangulieren und b und t direkt ablesen. Beide Wege muessen uebereinstimmen.
- **Quelle**: klassische Mehrbildgeometrie (Silhouette eines Quaders); eine neue Paper-Quelle ist nicht noetig. Werkzeug ist eigener Code
  auf `foto_mass.py`.
- **Lizenz**: eigener Code ✓.
- **Aufwand**: 1-2 Tage, nur CPU.
- **Messplan**: Messgroesse sind b und t mit Standardabweichung. Nullkontrolle: nur Frontfotos (a unter 10 Grad), dann muss t als
  "nicht bestimmbar" gemeldet werden statt als Zahl (Guard). Tauschtest: Fotohaelften A und B, Ergebnis gleich innerhalb 1 sigma.
  Abbruch, wenn die Winkelspanne der vorhandenen Fotos unter 25 Grad liegt; dann geht ein Fotoauftrag raus (Idee 10).
  **Zuerst an den Galerie-Pfosten** (heute fester Querschnitt, Plan 25.11.).
- **Risiko**: keines fuer die Kernmethode. Risiko ist die Fotolage: fehlen Schraegfotos, darf kein Ersatzwert eingesetzt werden.

### 3. Einstufige Kurven- und Segment-Optimierung gegen die Kantenabstandsfelder aller Fotos (SketchSplat/CurveGaussian-Prinzip, Eigenbau)
- **Loest**: Schwaeche 4 (geschweifte Gesimse, Streben, Vordach-Schwung) und 7 (Zeiger, Zifferblattring als 3D-Kurve).
  Bezier- oder Liniensegmente werden direkt in alle Fotos projiziert und gegen die Abstandstransformation der Kantenkarten optimiert.
  Topologie-Schritte (teilen, verschmelzen, kuerzen) gehoeren dazu.
- **Quelle**: SketchSplat, arXiv 2503.14786 (2025), https://github.com/OceanYing/SketchSplat. CurveGaussian, ICCV 2025,
  https://arxiv.org/abs/2506.21401; der dort genannte Code-Link github.com/zhirui-gao/Curve-Gaussian lieferte am 25.11. "Not Found".
  EdgeGaussians, WACV 2025, https://github.com/kunalchelani/EdgeGaussians.
  Laut Paper sind die einstufigen Verfahren auf ABC/DTU kompakter und genauer als zweistufige; Zahlen nicht nachgeprueft.
- **Lizenz**: SketchSplat-Code MIT, nutzt gsplat 1.0 (Apache). **Aber** die README sagt "uses code fragments from EdgeGaussians", und
  **EdgeGaussians hat keine Lizenz** (GitHub-API: keine). Die Kantenkarten im Paper kommen aus DexiNed, PiDiNet, 2DGS (NC) und DepthPro.
  Bewertung: fremden Code nur lesen, **Eigenbau** auf PyTorch3D (BSD-3) bzw. `render_kern.py` mit unseren eigenen Kantenkarten.
- **Aufwand**: 4-6 Tage. GPU 2-4 GB je Zone.
- **Messplan**: Messgroesse ist der gerichtete Kanten-Chamfer in cm (beidseitig) auf Holdout-Fotos, dazu Foto-F1 der Zone.
  Nullkontrollen: Start um 0,3 m verschoben, er muss zurueckfinden; eine Zone ohne Bauteil darf keine Kurve erzeugen. Abbruch: Holdout
  schlechter als Train um mehr als 30 % (Ueberanpassung wie BS38). **Zuerst am geschweiften Vordach**, dann an den Galerie-Streben.
- **Risiko**: mittel. Freie Kontrollpunkte koennen sich an Texturkanten haengen (Lehre 9.11.). Darum Start aus Idee 1 und eine Formfamilie
  aus mindestens 3 Fotos.
- **Nicht bauen**: fuer Flaechen und Relief; dort gilt das Wandbild.

### 4. Parameter-Feinabgleich je Bauteil per differenzierbarem Rendern = Foto-Tor ohne Handmodell
- **Loest**: Schwaeche 2 (zirkulaere Messung), denn die Messung kommt aus den Fotos und nicht aus dem Vormodell. Ausserdem Idee (h):
  ein Guetemass ohne Handmodell. Nur die 3-10 Parameter eines generischen Bauteils aus `bauteile.py` werden angepasst (Breite, Hoehe,
  Ausladung, Radius, Neigung), nie freie Vertices. Verlust: Silhouette und Kanten-Chamfer gegen Fotokanten, Holdout-Fotos.
- **Quelle**: PyTorch3D, https://github.com/facebookresearch/pytorch3d. Mitsuba 3, https://github.com/mitsuba-renderer/mitsuba3.
  Grundidee "parametrische Flaeche -> Netz -> Rasterer" z. B. ACM 2023, https://doi.org/10.1145/3618387 (nur ueber Crossref-Treffer).
  Eine Arbeit 2025 speziell fuer Gebaeudeparameter: **nicht belegt**.
- **Lizenz**: PyTorch3D BSD-3 ✓ und Mitsuba 3 BSD-3 mit Zusatz ✓ (beide im Register als geprueft; GitHub-API meldet heute
  "NOASSERTION", die Zeilen also vor Verkauf erneut lesen). **nvdiffrast nein** (siehe oben).
- **Aufwand**: 3-4 Tage, PyTorch3D ist schon gebaut. Je Bauteil unter 2 GB VRAM.
- **Messplan**: Messgroesse ist der Holdout-Chamfer in cm, dazu die Parameteraenderung mit Unsicherheit (Hesse-Matrix). Nullkontrolle 1:
  Start aus dem Handwert und aus einem gestoerten Wert (±20 %) muss beim selben Ergebnis landen (Tauschtest gegen Zirkularitaet).
  Nullkontrolle 2: falsches Fotopaar bzw. verschobene Kamera muss schlechter abschneiden. Abbruch: Train besser, Holdout nicht
  (BS38-Muster), oder Parameter am Guard-Rand. **Zuerst an der Rundbogennische mit Sohlbank** (Mass 0,6 statt 1,95 m, klare Silhouette).
- **Risiko**: gering, solange nur Parameter laufen. Der Unterschied zu den verworfenen Versuchen (freie Vertices, eine globale Zahl,
  Black-Box ueber das ganze Gebaeude) ist gross genug, um es neu zu messen. Die Ursache von BS38 gilt hier nicht, die von BS114 nur bei freien Vertices.

### 5. Generische Vektorisierungsstufe + Stufigkeits-Tor (gegen Raster als Gestalt)
- **Loest**: Schwaeche 1 (Pixeltreppe, dreimal aufgetreten) und 7 (Schrift, Zifferblatt, Zeiger).
  Ablauf: Maske bzw. Hoehenfeld -> Kontur (skimage) -> Ramer-Douglas-Peucker plus Kreis-, Bogen- und Bezier-Fit (Schneider-Verfahren)
  mit Toleranz aus der Fotoaufloesung. Hoehenfelder werden in ebene Stuecke zerlegt (Variational Shape Approximation, Cohen-Steiner/Alliez/
  Desbrun, SIGGRAPH 2004, Eigenbau; die CGAL-Fassung ist GPL) statt Zellflanken zu extrudieren. Kantenerhaltendes Glaetten vorher:
  L0-Gradientenminimierung (Xu et al. 2011) oder bilateral, beides als Eigenbau.
  Tor: Anteil schraeger Zellflanken und Anzahl kollinearer Stufen je Bauteil (Uhr am 25.11.: 20,8 %) muss unter einer Schwelle aus
  einem Synthetiktest liegen.
- **Quelle**: vtracer (Raster -> Bezier-Vektor), https://github.com/visioncortex/vtracer. DiffVG (differenzierbare Vektorgrafik, Bezier gegen
  Bild optimieren), https://github.com/BachiLi/diffvg. Potrace, https://potrace.sourceforge.net/.
- **Lizenz**: vtracer MIT ✓. DiffVG Apache-2.0 ✓ (Code; braucht eigenen CUDA-Bau). **Potrace GPL** ("GNU General Public License", nur
  "Potrace Professional" ist kommerziell lizenziert): nur als Testwerkzeug, nicht in die Kette.
- **Aufwand**: 2-3 Tage (Stufe plus Tor plus Synthetiktest), nur CPU; DiffVG optional plus 1 Tag Bau.
- **Messplan**: Messgroesse ist der Stufigkeitsindex je Bauteil und der Konturabstand zur Fotokante in cm. Nullkontrolle: synthetischer
  Kreis bzw. synthetische Schrift mit bekannter Kontur, gerastert mit 2,32 cm; nach der Stufe Abweichung unter einem halben Pixel und null
  Stufen. Echte Stufen (Treppengiebel) muessen erhalten bleiben (Gegenprobe). **Zuerst an Uhr-Zifferblatt und Zeigern**, danach an der
  Galerie-Bruestung.
- **Risiko**: gering. Gefahr ist nur zu starkes Glaetten; dagegen Toleranz aus den Fotos plus Guard.

### 6. Generisches Zirkularitaets-Tor je Messstufe (Tauschtest + Holdout + Startwert-Stoerung)
- **Loest**: Schwaeche 2 direkt. Jede Messstufe wird zweimal gerechnet: mit dem Vormodell und mit einem neutralen Ersatz (Kasten bzw. leere
  Verdeckung) oder mit gestoertem Startwert. Weicht das Mass um mehr als die eigene Unsicherheit ab, ist die Stufe rot. Das ist die
  Standardpraxis aus Kreuzvalidierung und Leave-one-out.
- **Quelle**: Methodik; die Regel steht schon in der Memory (Tauschtest 25.11.), gebaut ist sie noch nicht generisch (Erkenntnis 25.11.: "offen").
- **Lizenz**: eigener Code ✓. **Aufwand**: 1-2 Tage. Rechenzeit: etwa doppelte Laufzeit der betroffenen Stufen.
- **Messplan**: Probe mit den drei bekannten Faellen vom 25.11. (Hoehenbereinigung, Treppenturm-Kreis, Balkenkopf-Schwelle): Das Tor muss
  alle drei auf dem alten Code rot und auf dem korrigierten gruen melden. Abbruch, wenn es eine der drei nicht findet.
- **Risiko**: keines. Ohne dieses Tor sind die Gewinne der Ideen 1-4 nicht belastbar.

### 7. Rundkoerper mit Haube: Kegelspitze als echter Punkt, Drehprofil aus Silhouetten-Erzeugenden
- **Loest**: Schwaeche 5 (Treppenturm-Haube; `rund_aus_huelle` meldet rc 4 "Spitze 15,4 nicht ueber Traufe 15,3").
  Bei einem Kegel ist die Spitze, anders als die Traufspitzen (Register 10.11.: "Silhouettenspitzen sind keine Punkte"), ein **echter**
  Raumpunkt, durch den in jedem Foto beide Umrisslinien laufen. Also die beiden Umrissgeraden je Foto per LSD/DeepLSD finden, ihren
  Schnittpunkt aus mindestens 3 Fotos triangulieren, dann den Oeffnungswinkel aus den Umrisstangenten bestimmen. Dazu das Profil
  r(z) des Rotationskoerpers aus den Umrissen mehrerer Ansichten (Geometrie von Rotationsflaechen).
- **Quelle**: Wong, Mendonca, Cipolla, "Camera Calibration from Surfaces of Revolution", IEEE TPAMI 25(2), 2003,
  https://i.cs.hku.hk/~kykwong/publications/kykwong_pami2003.pdf (Geometrie der Umrisse von Rotationsflaechen; hier nur als Grundlage).
- **Lizenz**: eigener Code ✓. **Aufwand**: 1-2 Tage, CPU.
- **Messplan**: Messgroesse ist die Spitzenhoehe mit Unsicherheit und der Rueckprojektionsfehler der Spitze in px. Nullkontrolle: ein
  Synthetik-Kegel mit bekannter Spitze und ein Zylinder ohne Spitze (er muss "keine Spitze" melden). Tauschtest: Fotohaelften.
  Abbruch: Strahlabstand der Spitze ueber 0,15 m. **Erstes Bauteil: Treppenturm-Haube Schwabentor.**
- **Risiko**: gering. Bei geschweiften Hauben (Zwiebel) gilt nur das Profil, nicht die Kegelannahme; Formfamilie aus mindestens 3 Fotos.

### 8. Dach als Ebenen aus Kantenpaaren: First, Grat, Traufe als 3D-Linien, Ebenen aus je zwei Linien
- **Loest**: Schwaeche 6. Statt Wolken-RANSAC (PolyFit-Nachbau ohne Gewinn) bilden zwei triangulierte Dachkanten (Traufe plus First bzw.
  Grat) eine Dachflaeche. Die Wolke prueft nur noch die Lage (Veto). Dachknick bzw. Aufschiebling ist dann ein zusaetzliches Linienpaar.
- **Quelle**: Linien aus Idee 1. Zum Vergleich der Stand bei Flaechenprimitiven: PlanarSplatting, CVPR 2025,
  https://github.com/ant-research/PlanarSplatting (Code Apache-2.0, aber fuer Innenraeume; nutzt VGGT (Standard NC) und Metric3D v2;
  der Rasterer ant-research/diff-rect-rasterization ohne lesbare LICENSE = **unklar**). GS2Poly (2025, Zeitschrift, Gaussian Opacity Fields)
  https://scholar.hit.edu.cn/en/publications/gs2poly-textured-polygonal-building-reconstruction-guided-by-gaus/ – **kein Code gefunden**,
  GOF ist NC. COMPOD (raphaelsulzer/compod): LICENSE sagt nur "Contact INRIA for licensing questions" = **nein**.
  abspy (Zellkomplex) MIT ✓, https://github.com/chenzhaiyu/abspy.
- **Lizenz**: Eigenbau auf LIMAP-Linien ✓.
- **Aufwand**: 2 Tage nach Idee 1.
- **Messplan**: Messgroesse sind Dachneigung und Firsthoehe gegen Fotokanten (Holdout-Chamfer), Foto-F1 der Dachzone. Nullkontrolle: ein
  Linienpaar aus zwei verschiedenen Dachflaechen muss als windschief erkannt werden (Guard). **Zuerst am Zeltdach/Traufkasten**, dann am Dachknick.
- **Risiko**: gering. Nicht bauen, wo von oben keine Fotos existieren; dann Fotoauftrag statt Annahme.

### 9. Registrierung schwieriger Fotos (Seiten, Schraegen, Gegenseite): MP-SfM mit freien Priors bzw. MapAnything-Apache nur fuer Kameras
- **Loest**: Schwaeche 8, also Fotos mit wenig Ueberlappung oder extremen Blickwechseln, die SIFT/FlexGlue nicht einhaengt.
  Die Geometrie bleibt Fotokante; das Verfahren liefert nur Kameras.
- **Quelle**: MP-SfM, "Monocular Surface Priors for Robust Structure-from-Motion", CVPR 2025, https://github.com/cvg/mpsfm,
  https://arxiv.org/abs/2504.20040. Laut README fuer "extreme viewpoint changes with little visual overlap".
  MapAnything, https://github.com/facebookresearch/map-anything (Gewichte `map-anything-apache`).
- **Lizenz**: MP-SfM-Code Apache-2.0 ✓. **Korrektur zum Register (22.11.: "nur mit MoGe-2 als Prior ja")**: Die README nennt als Tiefen-Priors
  Metric3Dv2, DepthPro, DepthAnythingV2 und MASt3R, als Normalen-Priors Metric3Dv2 und DSINE. **MoGe-2 ist nicht dabei** (bräuchte einen
  eigenen Adapter). Der Standard-Matcher ist SuperPoint+LightGlue; Magic-Leap-SuperPoint ist restriktiv, aber es gibt einen
  **MIT-SuperPoint**: https://github.com/rpautrat/SuperPoint, README: "This provides a version of SuperPoint with MIT license"
  (Gewichte superpoint_v6_from_tf.pth). Weitere Prior-Lizenzen heute gelesen: Metric3D-Code BSD-2, README zusaetzlich "For further
  commercial inquiries, please contact ..." = **unklar**. DepthPro (apple/ml-depth-pro): Apple-Beispielcode-Lizenz gilt laut README auch
  fuer die Gewichte, ohne NC-Satz = **ja mit Vorbehalt** (Trainingsdaten ungeprueft). DSINE = "other" (Register: nur Forschung) = nein.
  DA V2 Small Apache ✓. MapAnything-Apache ✓ mit Auflage (ScanNet++ im Training, Register 22.11.).
- **Aufwand**: 3-4 Tage (Konfiguration mit MIT-SuperPoint + DA-V2-Small oder DepthPro, Normalen abschalten oder Adapter). VRAM laut README
  nicht angegeben; ANNAHME unter 7 GB bei 1600 px, vorher Dummy-Test.
- **Messplan**: Messgroesse ist die Zahl zusaetzlich registrierter Objektbilder je Seite, Reprojektion unter 2 px, GPS- und Seiten-Tor
  gruen. Nullkontrolle: Fremdbilder (seiten.json "fremd") duerfen nicht einhaengen; Doppelgaenger-Pruefung bleibt an. Tauschtest: Lage der
  schon registrierten Kameras darf sich nicht mehr als 5 cm bewegen. Abbruch, wenn eine Seitenverwechslung auftaucht (symmetrische Tuerme!).
  **Zuerst an den Schwabentor-Fotos der Sued- und Westseite**, die heute nicht registriert sind.
- **Risiko**: mittel (Verkleben symmetrischer Seiten). Nur als Nachstufe nach dem Seitenfilter.

### 10. Fotoauftrag nach Bauteil-Unsicherheit (Next-Best-View fuer den Nutzer)
- **Loest**: Schwaeche 8 und 3. Je Bauteil wird verlangt: Schnittwinkel mindestens X Grad, Bodenaufloesung (GSD) mindestens Y cm/px und ein
  Schraegwinkel fuer Tiefen (Idee 2). Aus den vorhandenen Kameras folgt, welche Standorte fehlen. Auswahl der wenigsten Standorte als
  Ueberdeckungsproblem (gierig oder ILP).
- **Quelle**: BIM-gestuetzte Aufnahmeplanung per ILP mit Strafe fuer schwache Stereogeometrie, GSD und Triangulationsunsicherheit,
  Geomatics 5(4) 79, 2025, https://www.mdpi.com/2673-7418/5/4/79 (nur ueber Suchtreffer). Vorhersagebasiertes NBV in der Photogrammetrie,
  ISPRS Annals X-2-W2-2025, https://isprs-annals.copernicus.org/articles/X-2-W2-2025/207/2025/ (laut Abstract 88 % Abdeckung).
- **Lizenz**: eigener Code auf `foto_auftrag.py` und `abdeckung_quellen.py` ✓ (scipy bzw. OR-Tools, Lizenz von OR-Tools vor Einsatz pruefen).
- **Aufwand**: 2 Tage, CPU.
- **Messplan**: Messgroesse ist die Zahl der Bauteile mit "messbar" vor und nach den neuen Fotos sowie die Unsicherheit von b, t, Spitzenhoehe.
  Nullkontrolle: ein Bauteil, das heute schon gut belegt ist, darf keinen Auftrag bekommen. **Zuerst fuer Galerie-Pfosten (Schraegen) und Haube (von oben/weit).**
- **Risiko**: keines. Regel "erst Software, dann Fotoauftrag" (16.11.) bleibt: erst Bestand und Downloads auswerten.

### 11. Lizenzsaubere Segmentierung fuer Masken, Oeffnungen und Fenster (Ersatz fuer SegFormer)
- **Loest**: das offene Verkaufsrisiko vom 21.11. (SegFormer NC in handy_masken, video_masken, gebaeude_segment) sowie Schwaeche 8
  (Verdeckung). Bei Fenstern und Boegen hilft das als Zonenvorschlag (Erkennen = nur Zone/Loch); die Gestalt bleibt Wandbild plus Kanten.
- **Quelle**: RF-DETR, https://github.com/roboflow/rf-detr. README: "every RF-DETR-Seg size (Nano through 2XLarge) ... released under the
  Apache 2.0", ausgenommen die "plus"-Modelle (PML 1.0). SAM 2 (Apache, Register), SAM 3 (SAM License vom 19.11.2025, kommerziell mit
  AUP-Auflagen, Text heute gelesen), Grounding DINO Apache-2.0 (GitHub-API). Fassaden-Segmentierer SAAF, arXiv 2506.09071 (2025): Lizenz
  **nicht belegt**. CMP-Fassaden-Daten sind CC BY-SA, also nicht zum Trainieren verwenden.
- **Aufwand**: 1-2 Tage (RF-DETR-Seg COCO-Klassen bzw. Grounding DINO + SAM 2 fuer Menschen, Autos, Baeume, Draehte). GPU unter 3 GB.
- **Messplan**: Messgroesse ist die Masken-IoU gegen die heutigen SegFormer-Masken auf 50 Fotos sowie die Zahl registrierter Bilder
  und die Wandbild-Guete. Muss gleich gut oder besser sein. Nullkontrolle: Fotos ohne Verdecker duerfen keine grossen Masken liefern.
- **Risiko**: keines fuer die Kernmethode.

### 12. Mono-Tiefe und Normalen nur als Lage-Veto bzw. Zonen-Plausibilitaet (MoGe-2, DA3, VGGT-1B-Commercial)
- **Loest**: einen kleinen Teil von Schwaeche 8 (Zonen mit wenig Fotos): Erkennt eine Stufe dort einen Vorsprung, den die Mono-Tiefe
  widerlegt, wird das als Befund gemeldet. Nie als Mass.
- **Quelle**: MoGe-2, https://github.com/microsoft/MoGe. Depth Anything 3, https://github.com/ByteDance-Seed/Depth-Anything-3.
  VGGT-1B-Commercial (Register 22.11.).
- **Lizenz**: MoGe-2 MIT ✓, DA3 BASE/SMALL/METRIC-LARGE/MONO-LARGE Apache ✓ (GIANT/LARGE/NESTED NC), VGGT-1B-Commercial ja mit Auflage.
  UniK3D heute gelesen: **CC BY-NC-SA 4.0 = nein**.
- **Aufwand**: 1 Tag. GPU 2-4 GB.
- **Messplan**: Messgroesse ist die Trefferquote des Vetos auf bekannten Fehlteilen (z. B. Fremdblock unter der Galerie) gegen
  Fehlalarme auf richtigen Teilen. Abbruch bei mehr als 20 % Fehlalarmen. Nicht wiederholen: DA V2 als Hoehe (0,16) und DA3 als Fuelltiefe.
- **Risiko**: hoch, falls jemand die Tiefe als Mass verwendet. Darum nur als Meldung.

---

## Rangliste Top 5 mit Begruendung
1. **Idee 6, Zirkularitaets-Tor** – billig, ohne Risiko, und ohne dieses Tor ist kein Gewinn der anderen Ideen glaubwuerdig.
   Es zielt direkt auf den Grund, warum 11/11 auf 5/11 fiel (stille Rueckschritte, Selbstmessung).
2. **Idee 1, Linien-Triangulation je Zone (LIMAP + DeepLSD)** – Kernmethode in Reinform, lizenzfrei, schon installiert. Die Ursachen der alten
   Verwerfung (globaler Netzzwang, Wolkentiefe, nur LSD) gelten fuer die neue Nutzung nicht. Hilft bei 3, 4 und 6.
3. **Idee 2, Pfostentiefe aus Schraegen** – loest die Galerie (Bauteil 1 der Reihenfolge) mit 1-2 Tagen Eigenbau; Rueckfall bei fehlenden
   Winkeln ist ein ehrliches "nicht bestimmbar" plus Fotoauftrag.
4. **Idee 4, Parameter-Feinabgleich per differenzierbarem Rendern** – ein Foto-Tor ohne Handmodell; nur wenige Parameter, Holdout und
   Startwert-Stoerung. Das unterscheidet es klar von den verworfenen Vertex- und CMA-ES-Versuchen. Hilft bei Nische, Tor, Fenstern.
5. **Idee 5, Vektorisierungsstufe + Stufigkeits-Tor** – der Fehler ist dreimal aufgetreten; ein generisches Tor beendet ihn dauerhaft
   und bringt Zifferblatt und Schrift gleich mit (vtracer MIT, DiffVG Apache; Potrace GPL nicht).
Danach: 7 (Haube, klein und gezielt), 8 (Dach, braucht 1), 3 (Kurven, groesster Aufwand), 10, 11, 9, 12.

## Was wahrscheinlich NICHT bringt (ehrlich)
- **Rein generative Bild-zu-3D-Modelle** (TRELLIS, Hunyuan3D, TripoSG u. a.) und **Bild-zu-CAD/CGA-Programm-Verfahren**
  (z. B. "Visual-to-Executable Procedural Reconstruction of Buildings", arXiv 2611.03143, Nov. 2026, Einzelbild, kein Code gefunden;
  Pro-DG arXiv 2504.01571): Sie erfinden plausible Masse und Wiederholungen statt sie zu messen. Das widerspricht "keine Handwerte,
  alle Masse aus Fotos". Hunyuan3D schliesst die EU zudem lizenzseitig aus.
- **Splatting-Netze als Geometriequelle** (2DGS/PGSR/MILo/GOF/GS2Poly): schon verloren (BR), Ursache gilt weiter; die meisten sind NC.
  gsplat-2DGS hoechstens lokal als Gegenprobe.
- **Feed-Forward-Rekonstruktion als Form** (VGGT, MapAnything, Pi3): bei 15 GB RAM nur auf wenigen Bildern machbar, metrisch zu grob
  fuer Zentimeter; Pi3-Gewichte NC. Nur fuer Kameras (Idee 9).
- **Neue Matcher statt FlexGlue** (RoMa v2: Gewichtelizenz ungeprueft; LoMa Standard NC; MASt3R NC): kein Engpass, der sich damit sicher loest.
- **Shape-Grammatiken als Detektor**: Sie eignen sich als Zielmodell, nicht zum Finden (Register 9.11.); ShapeML ist GPL, CityEngine/PyPRT nicht kommerziell.
- **Schattierungs- und LPIPS-Tore**: Schattierung ist verfehlt (17.11.), LPIPS reagiert auf Textur (Brei-Gefahr).
- **Fassaden-Segmentierer, die auf CMP (CC BY-SA) trainiert sind**: Lizenzrisiko, und die Gestalt kommt ohnehin aus dem Wandbild.

## Zweites Objekt und Testdaten
- Lizenzfreie externe Benchmarks mit Laser-Wahrheit fuer Fassaden: **nicht belegt**. ETH3D, Tanks and Temples und Building3D sind laut
  Register NC bzw. Forschung, also nur zum Test.
- Empfehlung: Martinstor und Kaufhaus als zweites bzw. drittes Objekt durch dieselbe Kette, dazu **synthetische Szenen mit bekannter
  Wahrheit** je Idee (Kegel, Pfosten unter Winkeln, gerasterte Schrift). Das deckt sich mit "Fertig, wenn" im Plan (zweites Objekt ohne Sonderweg).

## Fuer LIZENZ_WERKZEUGE.md nachzutragen (nicht von mir geaendert)
- nvdiffrast: "1-Way Commercial"-Titel, Abschnitt 3.3 nur nicht-kommerziell – weiter nein (25.11. gelesen).
- Pi3/Pi3X: Code BSD-3, Gewichte CC BY-NC 4.0 (README, HF-API) – nein.
- UniK3D: CC BY-NC-SA 4.0 (LICENSE) – nein.
- DeepLSD: Code und Gewichte MIT (README) – ja. ScaleLSD MIT (API), GlueStick MIT (API).
- rpautrat/SuperPoint: PyTorch-Gewichte superpoint_v6_from_tf.pth MIT (README) – ja; Magic-Leap-SuperPoint weiter nein.
- MP-SfM: Prior-Liste ohne MoGe-2 (README) – Registerzeile 22.11. korrigieren.
- Metric3D: Code BSD-2, README verweist fuer kommerzielle Nutzung auf Anfrage – unklar. DepthPro: Apple-Lizenz fuer Code und Gewichte ohne NC-Satz – ja mit Vorbehalt.
- SketchSplat MIT, aber Fragmente aus EdgeGaussians (ohne Lizenz) – nur lesen. CurveGaussian: Code-Link 404.
- vtracer MIT, DiffVG Apache-2.0, Potrace GPL (nur Test). RF-DETR-Seg alle Groessen Apache-2.0 (README), plus-Modelle PML 1.0.
- COMPOD: "Contact INRIA" – nein. PlanarSplatting Apache, Rasterer ohne LICENSE – unklar.
