# Vorab-Regeln Nachzentrieren der Ecken-Peilung (14.12.2026, VOR dem Auswerten)

Schalter NACHZENTRIEREN in tools/ecken_peilung.py (Standard AUS). Stabilitaetsprobe: L, R und 6 echte Stellen (stellen.json echt_*, nur Positionen), je 24/40/60 Fotos,
je 5 zufaellige Fototeilmengen (Seed 1214) aus den Fotos, die das Fenster sehen; Schalter aus und an. Zufallsprobe: 27 Nullstellen (null_wand00-17, null_dach00-07, null_rot_alt).

- T1: Schalter AUS byte-identisch zur Basis (cmp Peilungs-JSON B/L/R, test_ecken_peilung.py gruen).
- T2: Nachzentrieren zaehlt als Verbesserung NUR wenn (a) Streuung der Eckpunkte ueber Fototeilmengen bei 60 Fotos <= 0,10 m UND (b) >= 80 % gueltig bei L und R UND
  (c) Zufallsprobe: Anteil faelschlich gueltig an den 27 Nullstellen <= vorher + 1 Stelle. Sonst Urteil "Peilung als Gestaltquelle zu unsicher", Schalter bleibt AUS, kein Merge-Vorschlag.
  Streuung = Wurzel aus der mittleren quadratischen Abweichung der gueltigen Punkte vom Median (3D, m). Gueltig-Anteil = gueltige / 5 Teilmengen.
- T3: Test tools/test_ecken_nachzentrieren.py erst rot, dann gruen; Schnelltest nur wenn frei; baum_erzeugen; test_schwellen_beleg gruen.
- "Fensterkern" = Ellipsoid-Norm <= 1 (im Fenster); Nachzentrieren nur bei Norm in (1; 1,5]. Zweiter Durchgang: Fenstermitte = erster Punkt; gueltig nur bei Abstand < 0,1 m UND gueltig (inkl. ZUFALL_Z_MIN).
- max_fotos der Kette wird NICHT geaendert.
