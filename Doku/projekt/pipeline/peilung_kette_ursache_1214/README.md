# Warum ist die Ecken-Peilung in der Kette ungueltig? (14.12.2026, Zweig peilung-kette-ursache-1214)

Nur Messung, kein Umbau. Quelle: Kurzkette kurz_20261214_084218 (ANSCHLUSSDACH_ECKEN=1 + OHNE_PROJEKTION=1), Ecke L `Zufallsecke moeglich: Zustimmung 4, z 3,27 < 5,03`.
Vorab-Regel: `regel_ursache.md` (eigener Commit vor dem Auswerten). Tabelle: `tabelle.json`, Bild: `peilung_kette_ursache.jpg`, Skripte: `skripte/` (Standalone `tools/ecken_peilung.py`, Objekt der Kette, 4 Prozesse parallel).

## Gilt (gemessen)
- Der Kettenlauf nutzt `anschlussdach_ecken.anwenden(max_fotos=24)` (tools/anschlussdach_ecken.py Z. 69, aufgerufen ohne max_fotos aus tools/anschlussdach_mass.py Z. 609); die CLI von
  `anschlussdach_ecken.py` (Z. 220) und die Doku-Standardwahl nehmen 60. Gleiche Fotowahl: Standalone mit 24 reproduziert die Kette exakt (K-Dateien 1351, sehen das Fenster 704, gewaehlt 24).
- Hypothese der Kette (Stufe ohne Ecken, `punkte`): L (0,475 / 21,286), R (3,205 / 21,397); echt13: L (0,332 / 21,280), R (3,305 / 21,401). Unterschied L 0,14 m, R 0,10 m (xy); z der Fenster identisch
  (Mitte des Rasters z_E = 11,9, gleiches Raster). Fenster r_h 0,6 m, r_v 0,5 m (POLY_E_LAENGS).
- Ergebnis je Fall (gueltig / Zustimmung n / z; Zufallsschwelle 5,03):
  - L, Kette-Hyp, 24 Fotos: UNGUELTIG, n 4, z 3,27 (Punkt 0,874 / 21,345 / 11,627 = falsche Ecke)  -> T1 reproduziert.
  - L, Kette-Hyp, 60 Fotos: UNGUELTIG "Punkt ausserhalb des Suchfensters", n 13, z 5,67 (Punkt -0,111 / 21,41 / 11,837; horizontaler Abstand zur Fenstermitte 0,60 m, Ellipsoid-Wert knapp > 1)
  - L, echt13, 24 Fotos: GUELTIG n 6, z 5,20 (0,035 / 21,727 / 12,048); 60 Fotos: GUELTIG n 14, z 5,78 (-0,118 / 21,419 / 11,837).
  - R: in allen vier Faellen GUELTIG (24: 3,107 / 21,442 / 11,745, z 8,7-8,9; 60: 3,37 / 21,50 / 11,85, z 6,0).
  - B: in allen vier Faellen UNGUELTIG (mehrdeutig; zweite Hypothese 6 bzw. 10 Fotos), unabhaengig von Hypothese und Fotozahl.
  - Restfehler in Metern (tor_meter, Median der Fotos): L/R 0,02-0,03 m (Tor 0,12), B 0,05 (24) / 0,13 (60) - die Peilung ist, wo sie gilt, in der Messgenauigkeit.
- Empfindlichkeit (Sweep Fenstermitte L x = 0,0 ... 0,7, y 21,283, z 11,9): 24 Fotos gueltig nur bei x 0,1-0,3; 60 Fotos gueltig bei x 0,0-0,4. Kette x 0,475 und alles >= 0,5 ungueltig;
  echt13 (0,332) liegt nur ~0,07 m vom gueltigen Rand (24 Fotos). Die Ecke selbst liegt bei x ~ -0,12 (60 Fotos) bzw. 0,035 (24 Fotos, andere Fotowahl): Peilungsort haengt von der Fotozahl ab (0,15 m).
- T2 Nullprobe (3 Nullstellen null_wand00/01/02 aus ecken-zufall-1213, 24 und 60 Fotos): alle 6 UNGUELTIG (z 2,4-4,8 gegen 5,03; null_wand02 24 Fotos z 4,83 knapp darunter).
- T3: `peilung_kette_ursache.jpg`.

## Urteil H1-H4
- H1 (Hypothese/Suchfenster falsch): BELEGT nach Vorab-Regel (Kette-Hyp ungueltig, echt13 gueltig, bei 24 UND 60 Fotos). Praezisiert: nicht "falsche Ecke", sondern Fenstermitte 0,14 m weiter von der echten Ecke
  weg; die echte Ecke liegt am Fensterrand (0,60 m bei r 0,6) bzw. die Zufalls-Auswahl kippt auf eine falsche Ecke. Fensterregel ist ein harter Schnitt ohne Nachzentrieren.
- H2 (Fotozahl 24 statt 60): WIDERLEGT als Ursache (Kette-Hyp + 60 Fotos ist ebenfalls ungueltig). Aber 24 ist ein Konfigurationsfehler (Kette 24, CLI/Doku 60) und ein Verstaerker: n 4 statt 13.
- H3 (anderer Modellstand/Verdeckung): WIDERLEGT fuer die Peilung - Verdeckung ist in der Kette AUS, es geht kein STL ein; R identisch in beiden Hypothesen (gleiche Fotowahl). Die Zusatzbeobachtung
  der Vorgaenger (frische Stufe ohne Ecken liefert andere Punkte als echt13) bleibt als Ursache der Hypothesen-Abweichung OFFEN (Kantenmessung der Stufe, hier nicht untersucht).
- H4 (z-Schwelle bei kleinem n): TEILWEISE. Bei 24 Fotos reicht n 6 knapp (z 5,20 gegen 5,03); mit Fenster im richtigen Bereich ist die Schwelle erreichbar. Die Ablehnung der Kette kommt aber nicht
  von der Schwelle, sondern vom Fenster (60 Fotos: z 5,67 waere gueltig). Schwelle selbst nicht angefasst.

## Fix-Vorschlag (nicht umgesetzt)
1. Nachzentrieren: nach der ersten Peilung ein zweiter Durchgang mit Fenstermitte = gepeilter Punkt (nur wenn der erste Punkt innerhalb ~1,5 x Radius liegt), gueltig nur wenn der zweite Durchgang denselben
   Punkt (< 0,1 m) und die Zufallsschwelle bestaetigt. Erwartung: Kette-L bei 60 Fotos wird gueltig (-0,11 / 21,41 / 11,84; z ~5,7-5,9 wie Sweep x 0,0), Nullstellen bleiben ungueltig (zu pruefen, T2 neu).
2. `max_fotos` in `anwenden()` auf 60 (Kette = CLI = Doku), mit gepaarter Messung (Messgeraet-Wechsel, Klasse 5 der klassen-absicherung).
Beides ersetzt nicht die Grenzen: Gueltigkeit beweist die Lage nicht (Codex-Marken, Doku anschlussdach_ecken_1213), Zufalls-Luecke 0,18.

## Nicht geprueft
- Warum die Stufe in der Kette L 0,14 m anders misst als bei echt13 (Kantenmessung/Fotowahl der Stufe).
- Nullprobe fuer das Nachzentrier-Verfahren; mehr als 3 Nullstellen; B (First) ist in allen Faellen mehrdeutig.
- Codex-Marken-Tor an den neuen Punkten; Aenderung am gebauten STL. ANNAHME: Objekt der Kette (messprotokoll 1351 K) ist dasselbe Fotoset wie bei echt13.
