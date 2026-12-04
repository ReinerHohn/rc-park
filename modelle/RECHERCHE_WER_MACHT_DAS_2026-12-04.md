# Recherche "Wer macht das schon?" – Fotos -> druckbares Gebaeudemodell (04.12.2026)

Auftrag: Skill stand-und-hebel, Frage "gibt es schon Fertiges, wovon wir lernen koennen". Agent, nur Web lesen, nichts installiert/geladen.
Massstab jeder Bewertung: OBERSTE REGEL "Gestalt nur aus Fotokanten" (LoD2/Wolke/Laser nur Veto, Hoehe, Gegenprobe) und `modelle/LIZENZ_WERKZEUGE.md`.
Abgleich vorher: `tools/wissen_suchen.py` fuer prozedural, CGA, LoD3, HBIM, Tastmodell, Layout, Regularisierung, Generalisierung, Benchmark.
Schon bekannt (nicht wiederholt): Dax 2025, FacAID, Nishida 2018 (archiv/RECHERCHE_2026-11-07_FENSTER §4, dort geprueft: "Mini-IPM reicht");
2611.03143 als "erfindet Masse" in RECHERCHE_BESSER_2026-11-25 (Z. 240); Scan2LoD3-Prinzip ist schon `tools/freiraum_*.py` (Ast oeffnungen, 05.11.);
Fenster-Regularisierung in 2D gibt es schon (`tools/fenster_struktur.py`).

## Grenzen dieser Recherche (zuerst)
- Nicht lesbar: DAACH-2026-Papier Unibo ("Fehler in Photogrammetrie-Netzen erkennen") -> HTTP 403; Instructables "Mini World" -> leer.
- Nur Abstract + README gelesen: Xia 2025, CM2LoD3, Scan2LoD3, Texture2LoD3. Volltext gelesen: nur 2611.03143 (HTML, ohne die letzten 6 %).
- Dax/FacAID/Nishida NICHT neu gelesen (Archiv-Stand 07.11. gilt).
- Code-Lizenzen: bei LOD3-Model, CM2LoD3, Texture2LoD3 ist KEINE LICENSE-Datei sichtbar = rechtlich "alle Rechte vorbehalten" -> nicht verwendbar.
- Kommerzielle Anbieter: nur Websuche-Ausschnitte, keine Firmenauskunft; ISPRS 569/2026 ("Mask Model Method") gelesen -> Drehteller-Objektscan, irrelevant.

## A. Akademische Arbeiten (gelesen)

**1. Visual-to-Executable Procedural Reconstruction of Buildings** (Zhu/Liu/Sharf/Cheng, arXiv 2611.03143, NeurIPS-2026-Poster)
https://arxiv.org/html/2611.03143 · neurips.cc/virtual/2026/poster/155329
- Eingabe EIN Foto -> SAM-3-Maske der Hauptfassade -> Qwen-VL-7B (LoRA) schreibt Layoutbaum (Split/Repeat, YAML) -> Kacheln (CLIP+DINOv3)
  -> Attribute (Fensterraster, Rahmen, einfacher Bogen, Sohlbank) -> deterministischer Compiler -> CGA auf RECHTECKIGEM Massenmodell.
- "Reflexion": Entwurf wird schematisch gerendert, VLM vergleicht mit Foto+Maske, max. 2 Runden; Strukturmass TRC (Baum-Reparaturkosten =
  Zahl atomarer Edits) faellt 4,32 -> 2,01 -> 1,47. Grenzen laut Papier: nur ebene Fassaden, keine Eingangsboegen/Zierverbaende, Rest der
  Haelfte ergaenzt statt rekonstruiert, keine Tuerme, keine Metrik. Code/Gewichte/Daten NICHT veroeffentlicht (Checkliste "No").
- Lehre fuer uns: NICHT die Gestalt (erfindet Masse = Regelverletzung), sondern das **Strukturmass**: Kanten-F1 sieht Anzahlen kaum
  (v3-rezept A3), ein TRC-artiges Tor "wie viele Einfuege/Loesch/Verschiebe-Schritte trennen Modell-Layout und Foto-Layout" schon.
- Regelverletzung: ja als Gestaltquelle; nein als Tor-Idee. Lizenz: nichts verfuegbar. 8 GB: Inferenz 7B nur 4-bit, Training nein.

**2. Enriching LoD2 Building Models with Facade Openings Using Oblique Imagery** (Xia/Gao/Stoter, ISPRS Annals X-4-W6-2025, S. 225)
https://isprs-annals.copernicus.org/articles/X-4-W6-2025/225/2025/ · Code github.com/YitongXia/LOD3-Model
- Eingabe LoD2 (3D BAG) + Schraegluftbilder mit Kameras; Fassaden perspektivisch ins Bild projiziert, Kleinste-Quadrate-Registrierung
  gegen systematischen Versatz Modell<->Bild, Mask R-CNN (ResNet-101) findet Oeffnungen, 2D-Layout-Regularisierung, dann wasserdicht in CityJSON.
- Lehre: Reihenfolge "Versatz Modell<->Foto zuerst schaetzen, dann Zonen" deckt sich mit unserer Wandbild-Kette; neu waere nur die
  ausdrueckliche Versatz-Schaetzung je Wand VOR `oeffnungen_wandbild` (bei uns Kameras aus SfM, Versatz sollte klein sein -> erst messen).
- Regelverletzung: ja (LoD2 = Wand/Gestalt). Lizenz Code: keine LICENSE -> nicht nutzbar. Keine Genauigkeitszahlen im Abstract.

**3. Texture2LoD3** (Tang/.../Wysocki/Jutzi, CVPRW 2025, arXiv 2504.05249) · wenzhaotang.github.io/Texture2LoD3
- Strassen-Panoramen auf die Ebenen eines groben Gebaeudemodells entzerrt (Ortho-Textur), dann Fassadensegmentierung; +11 % Segmentiergenauigkeit;
  ohne Entzerrung sinkt die Genauigkeit mit der Fassadenbreite. Datensatz ReLoD3 (Zenodo 15178144, Lizenz nicht genannt).
- Lehre: bestaetigt "Wandbild = Bauplan" (Erkennen auf entzerrtem Wandbild statt im Rohfoto) – fuer uns nichts Neues zu bauen.
- Regelverletzung: ja, wenn die Ebene aus LoD2 kommt; unsere Ebenen kommen aus Fotokanten. Code ohne LICENSE.

**4. Scan2LoD3 / CM2LoD3** (TUM, arXiv 2305.06314 bzw. 2508.15672) · github.com/InFraHank/CM2LoD3
- Konfliktkarten: Laser-/Sichtstrahlen gegen LoD2-Vorwissen; wo Strahlen DURCH die Wand gehen = Oeffnung; Bayes-Netz bzw. U-Net/Mask R-CNN;
  CM2LoD3 meldet 61 % (Metrik unklar). Gewichte nur auf Anfrage, Code ohne LICENSE.
- Lehre: Prinzip ist bei uns schon als Freiraum-Tor umgesetzt (Ast oeffnungen 05.11.) – kein neuer Hebel.
- Regelverletzung: ja (Laser + LoD2 als Gestalt).

**5. GT-LOD3 Benchmark** (Kim/Wysocki/Hoegner/Bittner/Carpenter/Fraundorfer/Kusari, ISPRS Annals XI-2-2026, S. 293-302)
https://isprs-annals.copernicus.org/articles/XI-2-2026/293/2026/ · github.com/gdslab/GT-LOD3-Benchmark
- Erstes LoD3-Benchmark: TUM-Teil 962 UAS-Bilder, 28 LoD3-Gebaeude, ~500 Fenster/Tueren; Gold-Coast-Teil 4705 Schraegbilder (DJI M300/P1),
  5 LoD3-Modelle (+SketchUp, Metashape-Projekt); Referenz CityGML; Lizenz **CC BY 4.0** (Repo-Seite).
- Lehre: schliesst die Luecke aus RECHERCHE_BESSER_2026-11-25 Z. 254 ("lizenzfreie externe Wahrheit fuer Fassaden: nicht belegt") –
  externe, handmodellierte Oeffnungs-Wahrheit fuer unsere Wandbild-/Oeffnungsstufen. ANNAHME: Bilder reichen fuer unser SfM (Drohne, schraeg;
  unsere Kette ist auf Bodenfotos gebaut) – vor Download Bildzahl je Gebaeude pruefen. Seitenangaben 32 vs. 5+28=33 widersprechen sich.
- Regelverletzung: nein, solange nur Gegenprobe (Referenz nie in die Kette).

**6. HBIM-Stand 2025/26** (Barazzetti/Previtali 2025 Kreuzgewoelbe; Naples 2023 "AI for HBIM"; PoliTo)
https://link.springer.com/article/10.1007/s12518-020-00341-4 (Suchtreffer, nur Ausschnitte)
- Parametrische Bauteile mit 5 bzw. 9 Variablen per Best-Fit an die Wolke, Restfehler als Abnahme; Segmentierung per ML weit, Rekonstruktion
  weiter halbautomatisch, nicht-normierte Elemente passen in keine Bibliothek.
- Lehre: bestaetigt Bauart-Baustein mit wenigen Parametern + Restfehler-Tor (v3-rezept B2/B4); bei uns Fit an Fotokanten statt Wolke.
- Regelverletzung: ja in der HBIM-Form (Wolke = Gestalt); Idee regelkonform uebertragbar.

## B. Wer baut aus Fotos druckbare Gebaeude? (Praxis)
- **Zagreb-Stadtmodell (Geofoto, ab 2008)**: LoD3 aus Luftbild-Photogrammetrie, Pulverdruck ZPrint Z510, 527 Bloecke, Gesamtmodell 28 x 18 m.
  Druckregel: Dachelemente erst ab 5 x 5 m (sonst zerstoert der Druck sie) = Generalisierung VOR dem Druck. https://www.isprs.org/proceedings/XXXVIII/2-W11/Franic_Novakovic_Bacic-Deprato.pdf
- **Generalisierung 3D-Stadtmodelle (Kada, Uni Stuttgart)**: Merkmale unter einem Mindestmass aus dem Massstab werden entfernt, Dach neu aufgebaut;
  ISPRS 2024: kaum Arbeiten fuer den Zweck "Druck". https://ifpwww.ifp.uni-stuttgart.de/publications/phowo07/070Kada.pdf
- **Pix4D / Unautregard (Abtei Chateliers, 2017)**: Drohnenfotos -> Netz -> Vollfarbdruck; "Reparatur" = Gebuesch/Autos von Hand im Pix4D-Editor
  loeschen, Netz in Blender von Hand optimiert. https://pix4d.com/leveraging-3d-model-printing-as-service/
- **Denkmal-Repliken (ISPRS 2019, Fassade 16. Jh.; 2024 Skulpturen)**: Netz wird von Hand nachbearbeitet bis wasserdicht, Genauigkeit am Druck
  gegengemessen. https://isprs-archives.copernicus.org/articles/XLVIII-2-W8-2024/61/2024/
- **Tastmodelle fuer Blinde**: Scianna/Di Filippo 2019 (Druckaufloesung vs. Lesbarkeit je Massstab), CNR Pisa (Schnitt 1 m ueber Boden),
  Arctron (Bronze mit Braille aus 3D-Aufmass, gefraest/gegossen). Ablauf: Laser/Drohne -> Netz -> Handbearbeitung.
  https://isprs-archives.copernicus.org/articles/XLII-2-W15/1077/2019/ · https://www.arctron.de/?p=29219
- **Modellbahn/Miniaturwelt**: 3DK (UK) Kartonbausaetze "nach Fotos echter Gebaeude" (Hand-CAD); Busch-Bausatz nach Goerlitzer Vorbild;
  World-in-Scale CAD + Laserschnitt; MinNature Malaysia: Gebaeude besuchen, fotografieren, dann von Hand 3D modellieren, Prototyp drucken;
  Miniatur Wunderland: 3D-Druck im Haus, Photogrammetrie nicht belegt. Hobby: Hackaday 06/2025 Bahnhof per Drohnen-Photogrammetrie (Netz direkt).
  https://www.3dnatives.com/de/minnature-malaysia-3d-2802171/ · https://hackaday.com/2025/06/22/photogrammetry-takes-to-the-skies
- Antwort: **Niemand gefunden**, der automatisch aus Fotos ein vektorielles, druckbares Bausatzmodell eines einzelnen historischen Gebaeudes macht.
  Praxis = (a) Fotos nur als Vorlage, Form von Hand in CAD, oder (b) Photogrammetrie-Netz direkt drucken + Handreparatur, oder
  (c) Stadtmassstab mit LoD-Generalisierung und Mindest-Merkmalsgroesse. Forschung (LoD3) zielt auf CityGML, nicht Druck, und nutzt LoD2/Laser als Gestalt.

## Top 3 Lehren als Versuchsvorschlaege (Workflow versuch-messen)

1. {idee: "Struktur-Tor Reparaturkosten" nach TRC aus 2611.03143 – je Wandzone das Layout des Modells (Projektion der Bauteile aus
   elemente.json: Zahl, Reihen, Achsen von Oeffnungen/Pfosten/Zinnen) gegen das am Foto erkannte Layout (fassade_parsing + fenster_struktur,
   Mehrheit >= 3 Fotos) als minimale Zahl Einfuegen/Loeschen/Verschieben; ergaenzt Kanten-F1, das Anzahlen kaum sieht,
   schritt: reine Auswertung auf dem eingefrorenen Kettenstand Schwabentor + kaufhaus_grob3 (kein Generator, keine GPU), bekannte Struktur-
   Befunde der Befundliste (fehlende/zu viele Pfosten, Oeffnungen, Zinnen) als Rot-Faelle,
   messgroesse: Anteil bekannter Struktur-Befunde, die das Tor rot meldet und F1 nicht (Ziel >= 70 %), Fehlalarme am Bestand <= 1 je Objekt}
2. {idee: GT-LOD3 (CC BY 4.0) als erste externe Wahrheit fuer die Oeffnungsstufen – Referenz nur Gegenprobe, nie Kettenquelle,
   schritt: erst Bildzahl/Abdeckung je TUM-Gebaeude aus der STAC-/tum2t.win-Beschreibung pruefen; dann EIN Gebaeude: Bilder -> unser SfM ->
   fassade_fein/oeffnungen_wandbild/oeffnung_bauart -> Oeffnungen gegen CityGML-Referenz (nach Massstab/Lage per GPS, nicht per Referenz-ICP),
   messgroesse: Oeffnungs-Recall/Praezision (IoU >= 0,5 in der Wandebene) und Median-Lagefehler der Oeffnungskanten in cm}
3. {idee: Generalisierung VOR dem Export je Bauart-Baustein (Zagreb 5x5-m-Regel, Kada) statt Netzreparatur danach – jeder Baustein in
   bauteile.py entscheidet bei Mass < 0,8 mm (1:87 ~ 7 cm): bauen / als Rille-Relief (wie gewaende_malkante) / weglassen + im audit melden,
   schritt: Zaehlung auf dem Bestand: welche Bauteile aus elemente.json liegen unter 0,8 mm und was veraendern mesh_druckbar/druckbar_export/
   schweben_pruefen nachtraeglich an ihnen (Vorher/Nachher-Volumen je Bauteil),
   messgroesse: Zahl der Bauteile, die erst die Netzreparatur veraendert (Ziel 0), schweben_pruefen gruen, Rueckprojektions-F1 nicht schlechter}

Quellen (zusaetzlich): https://arxiv.org/abs/2508.15672 · https://arxiv.org/abs/2305.06314 · https://arxiv.org/abs/2504.05249 ·
https://github.com/WenzhaoTang/Texture2LoD3 · https://www.gim-international.com/content/article/3d-model-of-zagreb ·
https://www.miniatur-wunderland.com/news/wunderland-special-alle-infos-zu-unserem-3d-druck
