# Ecken-Peilung (`tools/ecken_peilung.py`, 13.12.2026, Plan F)

Allgemeines Werkzeug: Suchfenster (3D-Punkt + Radius aus Modell/Hypothese) -> Ecke/Endpunkt aus >= 3 Fotos peilen. Baut nichts am Modell, kein Kettenschritt,
Finder/Kette unveraendert. Aufruf und rc im Kopf der Datei. Test `tools/test_ecken_peilung.py` (synthetisch + 3 Nullkontrollen, im Schnelltest).
Tor gegen Hand-Marken: `tools/ecken_peilung_tor.py`; Bild: `tools/ecken_peilung_bild.py` (`bild_ecken.jpg` hier: GRUEN = Peilung, ROT = Hand-Marke).

## Verfahren
Je Foto Fenster -> Bild (verzeichnet, k1); Eckkandidaten = Maxima des kleineren Eigenwerts des Strukturtensors (p95-normiert). RANSAC ueber Fotopaare ->
Dreieckspunkt im Fenster -> Zustimmung (Kandidat <= TOL_PX) in den anderen Fotos -> robuster Fit. Gueltig: >= 3 Fotos, Spreizung >= 20 Grad, im Fenster,
eindeutig (keine andere Ecke > 0,5 m entfernt mit >= 80 % der Fotos). `alternativen` im JSON nennt die anderen Hypothesen.

## Messung Schwabentor (Kurzkette 20261213_003812, 60 Fotos, CPU ~15-30 s je Ecke)
Fenster aus der Hypothese echt13 (Kette), NICHT aus Codex-Marken. First: Mitte Hypothese, r 1,0 m. Traufecken L/R: x/y Hypothese, z = Kegel-Traufhoehe, r 0,5 m (TRAUF_BAND).
Tor gegen Codex-Marken (Median px; Punkt der Peilung, auch wenn das Werkzeug ihn als mehrdeutig meldet): First 9,7 (<= 17,3), links 7,3 (<= 22,3), rechts 7,1 (<= 18,6). Holdout Schlitzfenster-Ecke (eigene Marken, 3 Fotos): 0,16 m, Median 6,9 px (<= 15).
Grenzen: (1) Ecke rechts mit r 1,0 m Mitte Hypothese -> Falschecke (Stein-Putz-Kante 0,8 m tiefer, 13 Fotos, Median 4 px, aber Marke 144 px entfernt); r 0,8 m -> "mehrdeutig" (17:14),
r 0,5 m + z_traufe richtig. Das Werkzeug kann sauber zwischen gleich gut gestuetzten Ecken nicht entscheiden - der Aufrufer muss das Fenster aus einem Modellwissen (Traufhoehe) eng setzen.
(2) Verdeckung durch das Modell nicht geprueft. (3) Nullkontrolle glatte Wand ist ungueltig, aber ueber "ausserhalb/mehrdeutig" (es gibt Zufallshypothesen mit 7-8 Fotos), nicht ueber ECK_MIN.
(4) `anschlussdach_mass.py` nutzt die Peilung NICHT (keine belegte, getestete Erweiterung - Ost-Endpunkte noch ungueltig); naechster Schritt: Peilung der Ost-Traufecke als Endpunkt-Eingabe der Polylinie, nur mit gepaarter Messung.
(5) ERGEBNIS-STAND 13.12. (KAND_REL 0,05, EINDEUTIG_M 0,6): Traufecken L/R und Schlitz-Holdout GUELTIG; First liefert denselben Punkt (Tor gruen), das Werkzeug meldet ihn aber "mehrdeutig"
(zweite Hypothese 9 gegen 11 Fotos 0,8 m laengs der Firstkante = Gleiten laengs der Kante, laengs schwach bestimmt - bekannte LAENGS-Grenze). Bei ZWEIT_ANTEIL 0,9 waere sie gueltig, dann aber waere die Falschecke R (r 0,8/1,0 m) ebenfalls "gueltig": bewusst
nicht gelockert. EINDEUTIG_M, KAND_REL wurden NACH Sicht der Echtdaten gesetzt (kein unabhaengiger Beleg ausser Holdout Schlitz, der selbst ungesehen war, aber vor der Schwellenaenderung gruen).

## Fotowahl mit Verdeckung (ecken-verdeckung-1213, 13.12.2026)
`ecken_peilung.fotos_laden` prueft bisher KEINE Verdeckung (Grenze (2) oben). Neu hinter Schalter `VERDECKUNG_FOTOWAHL` (Standard AUS; CLI `--verdeckung <STL>`): Fotos nur, wenn Fensterpunkt im Bild mit Rand 40 px,
Strahl Kamera -> Fensterzentrum vor dem Punkt (Toleranz Fensterradius) nicht vom Modell-STL geschnitten wird und Blickwinkel zur Wandnormalen < 80 Grad (`sicht_frei`, Test `tools/test_ecken_fotowahl.py`).
`tools/ecken_fotowahl.py <objekt.json> <stellen_blind.json> <stl> --aus x.json`: je Stelle die freien Fotos (bis 8, Blickspreizung gross) mit Kameranamen, damit Claude/Codex dieselben Fotos beurteilen.
Messung Kurzkette 20261213_003812, 33 Stellen: ohne Pruefung 33/33 Stellen mit >= 5 Fotos im Bild, mit Pruefung 29/33 mit >= 5 FREIEN (S06, S11, S16, S22: Punkt liegt auf einer vom Modell selbst verdeckten Flaeche, 0-1 freie Fotos).
Peilung Tor (Median px, Grenzen B 17,3 / L 22,3 / R 18,6): Schalter AUS B 9,5 / L 6,5 / R 56,4 (ROT, wie Basis: Datei byte-gleich); Schalter AN B 6,3 / L 8,0 / R 6,8 (alle gruen; R fand ohne Verdeckung die Falschecke).
