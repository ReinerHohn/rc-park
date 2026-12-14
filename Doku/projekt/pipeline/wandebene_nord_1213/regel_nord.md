# Regel vorab (14.12.2026, Zweig wandebene-nord-1213, vor Schritt 4 festgelegt; Auftrag G1 automatisch)
Wandpunkte: Fensterrand-Ecken der Nordwand des Hauptturms aus dem Modell-STL (Kurzkette 20261213_003812; Ecken am Aussenrand y >= 21,30, x -0,5..5,5, z 8,5..16,5, Diederkante >= 60 Grad),
als Suchfenster-Zentren (r 0,5 m wie Anschlussdach-Stufe; Modell-Ecke NICHT als Wahrheit). Zusaetzlich werden die Positionen echt_B/L/R (ecken_zufall_1213) gepeilt, aber NICHT in die Ebene
gefittet (sie sind die Traufecken selbst = Zirkelschluss mit Schritt 4); echt_SCHLITZ/M0/M1 liegen nicht auf der Nordwand.
Fotowahl mit Verdeckung (ecken_peilung.fotos_laden(verdeckung=True)); Peilung ecken_peilung.peilen (r 0,5). Punkt zaehlt NUR wenn: gueltig (eindeutig, Zufalls-z), >= 4 Fotos, Spreizung >= 30 Grad,
Restfehler (Median ueber Fotos, tor_meter.meter_median) <= 0,12 m. Ungueltige/mehrdeutige werden verworfen und gezaehlt.
Ebene: RANSAC-Median (y = a + b*x + c*z, Inlier <= 0,08 m), Streuung = 1,4826*MAD der Inlier in m; Abstand zur Modellwand d = y_Foto - y_Modell (Median ueber die Punkte; Modellwand-y am gleichen (x,z) per Strahl;
Vorzeichen: plus = Fotoebene weiter nordlich/aussen als die Modellwand).
Urteil:
- U3, wenn < 6 gueltige Wandpunkte aus >= 4 Fotos (Liste der Stellen ohne Abdeckung).
- U1: |d| > max(0,05 m; 2 x Streuung)  -> Fotoebene weicht von der Modellwand ab.
- U2: |d| <= max(0,05; 2 x Streuung) UND Traufecken (L, R, First B, Wetterdach) liegen an >= 3 Ecken mit gleichem Vorzeichen > 0,05 m von der gefitteten Ebene (nur Vergleich, nicht gefittet).
- sonst U3 mit Liste.
Tore: T1 Streuung <= 0,08 m. T2 Nullprobe: 6 zufaellige Dachpunkte (Nicht-Wand) duerfen nicht U2 liefern (gleiche Pipeline: Peilung, Fit, Regel). T3 Bild Aufriss+Grundriss JPG < 500 kB.
