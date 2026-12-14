# Tore Fotozahl der gewaehlten Ecke + Zusammenfuehren (vorab festgelegt 14.12.2026, VOR dem Test)
Verwandt: tools/anschlussdach_ecken.py, tools/ecken_wahl_zusammen.py, tools/ecken_wahl_lesen.py, tools/tor_meter.py, tools/gestalt_quelle.py, tools/test_ecken_fotozahl.py, regel_wahl.md, README.md, modelle/SPEC_GESTALT_AUS_FOTOKANTEN.md.

Problem: gestalt_quelle.n_fotos = Zahl der Klick-Fotos (Einzelklick = 1) -> Tor gestalt_quelle.gueltig (>= 3 Fotos, MIN_FOTOS) lehnt das Dach ab.
Entscheidung (Beleg Oberste Regel): der Klick waehlt nur den Kandidaten; die GESTALT kommt aus Fotokanten. n_fotos = Zahl der unabhaengigen (verschiedene Fotonamen) Fotos, deren Eckkandidat (Fotokante, ecken_peilung.kandidaten) zum gewaehlten Punkt mit Restfehler <= tor_meter.METER_TOR passt - am gewaehlten Punkt NEU gerechnet (px * Entfernung / f_px), nicht die Stimmenzahl. Klickfotos zusaetzlich als klick_fotos. Schwelle 3 bleibt; < 3 stuetzende Fotos -> Ecke gueltig=false mit Ursache (Stufe nicht gueltig).
ANNAHME: "Unabhaengig" = verschiedene Fotodateien; Spreizung der Blickrichtungen wird nur gemeldet, nicht als Tor verlangt.

- T1: Schalter ANSCHLUSSDACH_ECKEN_WAHL AUS -> Stufendatei byte-identisch (md5 alt/neu, 4 Faelle wie regel_wahl.md: ungueltig/alle gueltig x mit/ohne ohne_projektion, Eingang echt13/anschlussdach.json).
- T2: tools/test_ecken_fotozahl.py erst ROT, dann gruen: 5 stuetzende Fotos -> n_fotos 5, gueltig; 2 -> gueltig=false + Ursache; Zaehlung nutzt METER_TOR; Zusammenfuehren L+R+B -> eine Datei, gleiche Wahl doppelt -> 'bestaetigt' (Abstand m), verschiedene Kandidaten -> Fehler.
- T3: reale Dateien ecken_gewaehlt_R_klick.json + n_R08.json (+ L aus n_L): stuetzende Fotos, gueltig ja/nein, Restfehler in m.
- T4: schnelltest nur wenn keiner laeuft; baum_erzeugen; test_schwellen_beleg, test_eine_fotowahl, temp_ordner gruen.
