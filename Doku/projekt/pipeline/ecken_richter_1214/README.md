# Synthetischer Richter fuer die Ecken-Wahl (14.12.2026, Plan G1, Zweig richter-sim-1214)
Verwandt: `tools/ecken_richter.py` (Modul), `tools/ecken_richter_kalibrierung.py`, `tools/test_ecken_richter.py` (Schnelltest), `bild_grenzfaelle.py`/`grenzfaelle.jpg` hier,
Klickseite `../ecken_klickseite_1214/README.md`, lokales Modell `../lokal_llm_workflow.md`. Quelle: Tor-Messung Zufallsprobe (L 0,96 / B 3,91 / R 2,43 gegen 5,03: trennt nicht) + Befund TOR189.

## Zweck / Ablauf (Hybrid)
Richter bekommt je Kandidat Fotomerkmale und sagt `auto` (Index) oder `unsicher -> Mensch` MIT Grund. Nur `unsicher` geht auf die Klickseite. Der Richter WAEHLT nur zwischen
vorhandenen Kandidaten (Peilung/Linienschnitt), erzeugt keine Geometrie (Regel Gestalt nur aus Fotokanten), ist noch NICHT in Kette/Stufe eingebaut.

## Merkmale und Score (`merkmale`, `score`, `richte`)
Je Kandidat und brauchbarem Foto (hell >= 60, Spreizung >= 40) `ecken_kantenpruefung.relevanz_mass` am projizierten Punkt (3 Skalen): Kante ja/nein, Staerke, Zweitstaerke (zweite Richtung = Ecke).
Aggregat: Kantenanteil (Mehrfoto-Einigkeit), Median Zweitstaerke/Staerke, Peil-Stimmen relativ, optional Vision. Score = gewichtete Summe 0..1 (Gewichte ANNAHME, nicht gefittet; Register).
`auto` nur wenn der Beste (a) >= 2 brauchbare Fotos, (b) Kantenanteil >= 0,5, (c) Score >= 0,35, (d) Abstand zum Zweiten >= 0,12 (Konfidenz = Abstand/0,24, begrenzt 0..1). Sonst `unsicher` + Grund.
Lagebeleg (`ecken_linienschnitt`) und STL-Sichtpruefung sind NICHT als Merkmal eingebaut (Pool/Kamerabezug 003812 nicht mehr vorhanden, ANNAHME: Sicht kommt schon aus der Fotowahl der Seite); Aufloesung nur indirekt (Skalen in Originalpixeln).
Vision (`vision_merkmal`, Qwen2.5-VL ueber Ollama, Apache-2.0): nur Zusatz (Gewicht 0,15), ohne Server None. NICHT gelaufen (GPU/Kette, Auftrag: nur bei freier GPU); Test belegt nur: Vision-Ja kippt keinen Kandidaten ohne Fotobeleg.

## WICHTIG: es gibt keine echten Menschenwahlen
Geprueft: `export_L9/B9/R10.json` wurden in derselben Millisekunde geschrieben (17:57:06,698), Kandidat 1 = bester Peilkandidat, Klickabstand 18-19 px = Skriptausgabe. `export_R_nutzer/R_klick/R_simuliert/R_frei_browser`
sind Selbsttests (Firefox headless/Skript). Also gilt als Wahrheit nur: Handmarken im Foto (Codex R-Traufe, Holdout Schlitzfenster, Claude-Rueckgabe: 2 Uhrfenster-Ecken) und 27 Nullstellen (Claude: keine Ecke).
Das ist ein Pruefsatz fuer "ist hier eine Ecke", NICHT fuer die Klick-Auswahl. Ergebnisse unten sind deshalb Indiz, keine Eichung.

## Messung `ecken_richter_kalibrierung.py` (Kurzkette 20261214_183105 fuer Fotos/Kamerasize; Pixel der Marken unabhaengig von der Pose)
- **A Ecke ja/nein** (n = 4 Positive, 27 Negative): AUC 1,0; Leave-one-out (Schwelle ohne die Stelle) 4/4 Positive, 27/27 Negative. Wilson-95 %: Positive 0,51-1,0, Negative 0,88-1,0 (zusammen 31/31: 0,89-1,0).
  Score Positive 0,94-1,0, hoechste Negative 0,76 (null_wand13), 0,67 (dach00), 0,66 (dach07): Ziegeltextur und Dachkantenschatten erzeugen Kanten - Luecke zwischen 0,76 und 0,94 ist klein und die Positive sind die klarsten Ecken (Fenster/Traufe).
  Bild `grenzfaelle.jpg` angesehen: Positive eindeutig; Negative mit hohem Score sind Ziegelflaechen (dach00/07) und eine Dachkante ohne Endpunkt (wand13). Kein LOO-Fehler, aber knappe Fehlalarme nahe.
  ZWEIT_REF/STAERKE_REF (6/10) stammen aus den frueheren Kontaktbild-Positiven (README Klickseite), die Positive hier haben Median 5,9/9,3 - kein Anpassen an diese 4 (kein Zirkelschluss geprueft, aber nahe beieinander).
- **B Kandidatenwahl** auf `kantenpruefung.json` (Seiten L3/B3/R4): R -> `auto`, Kandidat 2 (Marge 0,136, Konfidenz 0,57) = Codex-Marken-Kandidat (Wahrheit, n = 1 Ecke, 1/1). L -> `unsicher` (bester Kandidat nicht an Kante, 0 von 4 Fotos). B -> `unsicher` (Marge 0,001: Kandidaten 3 und 6 gleich, kein Kantenanteil >= 0,5). L/B: keine Wahrheit vorhanden, also nicht als richtig/falsch zaehlbar; ob "unsicher" dort Recht hat, entscheidet erst der Mensch (TOR189: Peilkandidat L liegt an keiner Kante - Richter bestaetigt: kein Kandidat ok).
- Gesamt: Trefferquote Entscheidungen mit Wahrheit 1/1 (R) + 31/31 Stellen; Unsicher-Rate Kandidatenwahl 2 von 3 Ecken.

## Grenzen (ehrlich)
- n klein (4 Positive, 1 Kandidatenwahl mit Wahrheit), Positive deutlich klarer als die echten Kandidaten; Ergebnis = Indiz.
- Fotokriterium belegt "Struktur/Kante am Punkt", nicht "dies ist die gesuchte Ecke" (Ziegeltextur und Dachkanten-Schatten bestehen bis Score 0,76; Stein neben Stein mit Kabel, vgl. Klickseite README).
- Gewichte und Schwellen ANNAHME (Register, Klasse B), nichts gefittet; keine Vision-Messung; kein Touch/Handy; keine Mehrobjekt-Pruefung (nur Schwabentor, Kurzkette 003812-Fotos).
- Kandidatennummern sind seitenabhaengig (R10 Kand. 1 = Kantenpruefung R4 Kand. 2); Beispiele ordnen daher ueber den Punkt (<= 5 mm), nie ueber die Nummer.

## Was fuer eine echte Eichung fehlt
1. Echte Menschenwahlen vom Handy/Browser (>= 30 je Eckenart, mit Kandidatenmerkmalen); Quelle-Art `mensch` strikt getrennt von `skript`.
2. Trennung Trainings-/Pruefsatz je Objekt/Ecke; erst dann Gewichte anpassen (Leave-one-OBJECT-out).
3. Wahrheit fuer L/B (Handmarken >= 3 Fotos mit Restfehler <= 8 px, Regel Claude-Rueckgabe) und Negativfaelle aus echten Fehlkandidaten (Ziegel/Putz).
4. Vision-Lauf bei freier GPU: gepaart mit/ohne Vision auf demselben Pruefsatz.
5. Fehlalarmkosten festlegen (auto-falsch ist teurer als unsicher): Schwellen erst dann ueber Kostenfunktion setzen.

## Sammeln (erweiterter Export, ohne Seitenaenderung)
`tools/py tools/ecken_wahl_lesen.py export.json --aus gew.json --beispiele kantenpruefung.json --beispiele-aus richter_beispiele.jsonl --quelle-art mensch|skript`
haengt je Wahl ein `richter_beispiel_v1` an (Kandidatenmerkmale, gewaehlter Index, Richterurteil, Herkunft, Seiten-ID). Auswerten: `ecken_richter.beispiele_auswerten` (auto / richtig / unsicher / falsch).
Offen: die Klickseite selbst (JS) schreibt noch keine Merkmale in den Export; sie muessen aus `ecken_kantenpruefung` beim Seitenbau erzeugt und mitgegeben werden (nicht umgesetzt, kein Seitencode angefasst).
