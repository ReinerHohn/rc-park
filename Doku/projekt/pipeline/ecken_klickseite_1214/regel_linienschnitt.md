# Kandidatenquelle Linienschnitt (14.12.2026, Plan G1, Befund TOR189)
Verwandt: `tools/ecken_linienschnitt.py`, `tools/ecken_linienschnitt_bild.py`, `tools/test_ecken_linienschnitt.py`, `tools/ecken_peilung.py`, `tools/tor_meter.py`, `README.md` (Klickseite), Schwellen `tools/schwellen_register.json` (Praefix `tools/ecken_linienschnitt.py:`).

Anlass: Peilung nimmt die auffaelligste Ecke (Strukturtensor); bei B/R liegen Kandidaten auf Dachspitze/Dachrand statt am Kontakt Dach-Wand (`/media/oem/rcdaten/tmp/klickseite_1214/kontakt_fotowahl_L5_B5_R6.jpg`).
Regel Gestalt-aus-Fotokanten bleibt: nur Fotokanten + Kameras, keine Wolke/LoD2 als Quelle.

## Verfahren
1. Je Foto im projizierten Suchfenster LSD-Segmente (cv2), kollineare Stuecke zusammengefasst, nur Segmente, die ins Fenster reichen.
2. Linienpaare mit Winkel >= `MIN_WINKEL_GRAD` -> Geradenschnitt; gueltig nur, wenn er auf BEIDEN Segmenten im Verlauf liegt (+- `SCHLUPF_PX`): Schnitt auf der Verlaengerung ueber eine Spitze hinaus faellt weg.
3. Ueber Fotos: Strahlen-Triangulation (`ecken_peilung._tri`, SfM-Kameras), Zustimmung <= `TOL_PX`, in jedem stuetzenden Foto muss der Punkt auf beiden Linien liegen; Bestaetigung: >= 3 Fotos, Spreizung >= 20 Grad, Restfehler (`tor_meter.meter_median`) <= `METER_TOR` (0,12 m).
Standard AUS: nichts ruft das Werkzeug auf, `ecken_peilung.py` und die Klickseite sind unveraendert (Peildateien byte-identisch).

## Aufruf
`tools/py tools/ecken_linienschnitt.py <objekt.json> --peilung n_L.json --aus linienschnitt_L.json` (Suchfenster aus der Peilungsdatei). rc 0 bestaetigt, 3 keiner, 4 < 3 Fotos.
Ausgabe wie `n_*.json` (`punkt`, `n_fotos`, `alternativen[{n, punkt, fehler_px_mittel}]`) + `quelle: "linienschnitt"`, `fehler_m`, je Foto die zwei Linien.
Kontaktbild: `tools/py tools/ecken_linienschnitt_bild.py --objekt <objekt.json> --ecke L=linienschnitt_L.json:n_L.json ... --aus kontakt.jpg`.

## Schalter fuer die Klickseite (--kandidaten_zusatz, vom anderen Agenten einzubauen)
`ecken_linienschnitt.kandidaten_zusatz_lesen(pfad, ecke)` -> `{ecke: {kandidaten: [{punkt, stimmen, quelle}]}}` (leer bei `None`/ungueltiger Datei = Standard AUS);
`kandidaten_zusammen(basis, zusatz)` haengt den Zusatz HINTER die Peilungskandidaten (Nummern der Basis bleiben), Zusatz < 0,12 m an einem vorhandenen entfaellt, `quelle` je Kandidat ('peilung' / 'linienschnitt').
Vorschlag: `ecken_klickseite.py ... --kandidaten_zusatz linienschnitt_R08.json`; die Klickseite faerbt `quelle: linienschnitt` anders.

## Messung 14.12. (Kurzkette kurz_20261213_003812, je 40 Fotos, 5-8 s je Ecke, CPU)
Bild `/media/oem/rcdaten/tmp/klickseite_1214/kontakt_linienschnitt.jpg`, Dateien `/media/oem/rcdaten/tmp/klickseite_1214/linienschnitt/linienschnitt_{L,B,R08}.json`.
- L: Hauptpunkt (-0,115 / 21,414 / 11,796), 4 Fotos, 0,027 m; 4 cm neben dem Peilungspunkt; Kandidat 1 sitzt in den Bildern am Innenwinkel Dach-Wand (Fotos 2 und 4 klar). PLAUSIBEL.
- R: Hauptpunkt 3 Fotos (Minimum), 0,015 m, 1 weiterer; Kandidat 1 sitzt in allen 3 Fotos am Ende der weissen Dachverkleidung an der Wand. PLAUSIBEL, liegt aber 0,7 m von Codex-Kandidat 2 (3,374/21,504/11,856) entfernt - nicht entschieden, wer am Kontakt liegt.
- B: 8 Kandidaten, Hauptpunkt 4 Fotos; Kandidat 1 liegt auf Kabel/Regenrohr bzw. Geruest, NICHT am Kontakt Kupferdach/Wandkante. NICHT BELEGT. Ursache: lange Kabel und Fallrohr liefern Scheinlinien; die Linien werden nicht ueber Fotos als dieselbe 3D-Gerade bestaetigt.
Grenzen: kein Zufallsvergleich gerechnet; Schwellen Klasse B sind ANNAHMEN ohne Messreihe; keine Verdeckungspruefung; Klickseite nicht angefasst.
