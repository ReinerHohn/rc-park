# Regel des Kanten-Waehlers (VORAB festgelegt, 13.12.2026, vor jedem Vergleich mit Codex-Marken)

Zweck: unter den Kandidaten einer Peilung (Hauptpunkt + `alternativen` aus n_*.json) den gemeinten Eckpunkt OHNE Klick waehlen. Stimmenzahl (Fotos, die einem Kandidaten zustimmen) ist KEIN Kriterium (R08: 17 Stimmen = falsche Stein-Putz-Kante).

Je Kandidat X und je Foto (Fotos = alle der Fotowahl, die das Fenster im Bild sehen; Kamera mit Verzeichnung, `anschlussdach_mass.projektion`):

- K1 Zwei-Kanten-Test (Gewicht 1/4): Fenster 16 x 16 px (Bild auf <= 1600 px) um die Projektion von X. Besteht, wenn (a) der kleinere Eigenwert des Strukturtensors (Gradient auf p95 des Fotos normiert, wie ECK_MIN) >= `ECK_MIN` UND (b) im Gradienten-Orientierungshistogramm (Gradientenbetrag gewichtet, Orientierung mod 180 Grad) zwei Spitzen mit Winkel >= 30 Grad liegen, die zweite mit >= 15 % der Energie. K1 = Anteil bestandener Fotos unter den frei sehenden Fotos.
- K2 Verdeckungsfreiheit (Gewicht 1/4): Strahl Kamera -> X gegen Modell-STL (`ecken_peilung.sicht_frei` aus Zweig ecken-verdeckung-1213, Toleranz 0,3 m, Blickwinkel < 80 Grad zur Wandnormalen). K2 = frei / im Bild.
- K3 Triangulationsrestfehler in Metern (Gewicht 1/4): je Foto Abstand der Projektion zum naechsten Eckkandidaten des Fotos (<= TOL_PX stimmt zu), umgerechnet `tor_meter.meter_je_foto`; Median ueber zustimmende Fotos (mind. 3, sonst K3 = 0); K3 = 1 / (1 + m / METER_TOR), METER_TOR = 0,12 m.
- K4 Foto-Spreizung (Gewicht 1/4): groesster Winkel zweier Sehstrahlen der zustimmenden Fotos am Kandidaten; K4 = min(1, Spreizung / 30 Grad).

Wertung = (K1 + K2 + K3 + K4) / 4. Rang = absteigend nach Wertung. GLEICHE Gewichte, nicht getunt, nie an Marken angepasst. Gewaehlt = Rang 1.

Gueltigkeit: ein Waehler-Ergebnis gilt nur, wenn Wertung >= WERT_MIN. WERT_MIN = Minimum der gewaehlten Wertungen der 6 echten Stellen aus `ecken_zufall_1213/stellen.json` (echt_B, L, R, SCHLITZ, M0, M1), neu gerechnet mit dieser Regel; keine Anpassung nach Blick auf die Nullstellen.

Tore (vorab): T1 an B, L, R, Schlitz waehlt der Waehler den Kandidaten, der der Marken-Triangulation (`trianguliert_m`) am naechsten liegt (<= 0,15 m); Rang des Stimmenfavoriten und des Marken-Kandidaten je Punkt melden, auch bei Verdeckung AN (Peilung mit verdeckungsgeprueftem Fotosatz). T2 Anteil der 27 Nullstellen, deren Maximum >= WERT_MIN (faelschlich "gewaehlt"). T3 Leave-one-out: Rang mit je einem Kriterium allein und ohne je ein Kriterium melden; Gewichte werden nie an den vier Punkten getunt.
Pruefstein = nur Wahrheit zum Nachrechnen, nie Eingabe. Gestalt nur aus Fotokanten (kein Wolken-/LoD2-Einfluss; das Modell-STL dient nur der Verdeckung).
