# Messplan A/B: Fotokanten-Quelle fuer den Baustein-Fit (Canny vs. DeepLSD), Zone fenster_f01 (30.11.2026)

Skill: versuch-messen. Oberste Regel: Gestalt nur aus Fotokanten - beide Arme fitten NUR gegen Fotokanten; Wolke/LoD2 spielen keine Rolle.

## Vorpruefung
- Register (wissen_suchen DeepLSD/LIMAP/GlueStick/Canny/differenzierbar): DeepLSD nur als Detektor in LIMAP benutzt (BS61, K2 27.11.: 3D-Linien,
  waagerechte Gesimskanten fehlten = Triangulations-Entartung, kein Detektorfehler). TEED/DexiNed (08.11.) gegen Canny ohne Gewinn (BSDS-Konturen).
  PyTorch3D-Netzverfeinerung gegen Canny-DT (BS38/BS114) deutlich schlechter (freies Netz, keine Bausteinparameter). Ein Fit WENIGER Bausteinparameter
  gegen richtungsgetrennte Kantenfelder ueber viele kalibrierte Fotos wurde noch nicht gemessen.
- Lizenz: DeepLSD MIT (Code; Gewichte deeplsd_md.tar laut Repo MIT, BERICHT_K2_K8), Canny = OpenCV (Apache-2). Verkaufstauglich.
- Hardware: DeepLSD-Inferenz auf Ausschnitten (< 1 MP) ~1 GB VRAM, Sekunden je Foto; Fit CPU (numpy), Sekunden.

## Versuch
Baustein = Rechteck der Fensteroeffnung auf der Wandebene f01 (w = 0), 4 Parameter u_l, u_r, z_u, z_o (Meter im Fassadenrahmen der Zone).
Fotos = alle Fotos, in denen die Zone im Dreiervergleich dv3 bewertet wurde (19, gleiche Kameras/K-Dateien wie teil_fotoform, entzerrt).
Kantenfeld je Foto und Arm, RICHTUNGSGETRENNT (12 Richtungsfaecher a 15 Grad, Kante zaehlt fuer den Facher, wenn ihre Richtung < 20 Grad abweicht):
- Arm A (heute): Canny(12, 36) nach Gauss-Glaettung sigma = 0,07 m x f / Tiefe (wie foto_diff ~7 cm), Kantenrichtung aus Sobel.
- Arm B: DeepLSD-Segmente (line_detection_params Standard, grad_thresh 3), gerastert mit Segmentrichtung.
Kosten eines Rechtecks = Mittel ueber Fotos des Mittels ueber Kantenproben (alle 2 cm) von min(DT_Facher(Probe), 8 px) / 8. Fit: Koordinatenabstieg
+-0,30 m (2 cm, dann 0,5 cm). Start = eingefrorener Zonenkasten (Bestand).

## Messgroessen (vorher festgelegt)
1. Abstand zur Referenz V3 (Handmodell, Fenstermasse aus Fotopunkten): |Breite_fit - Breite_V3|, |Hoehe_fit - Hoehe_V3|, Mitte u/z.
   Referenz: Oeffnung aus dem V3-Zonenteil (teile/v3/fenster_f01.stl, Dreiervergleich-Rahmen): Zellen 1 cm in (u,z), vorderste Flaeche w;
   Oeffnung = zusammenhaengender Bereich mit w < -0,10 m (Ruecksprung) um die Zonenmitte, Rechteck = Kasten des Bereichs. ANNAHME: V3 ist hier richtig
   (V3 F1 0,867 gegen Kette 0,499, Groesse 'passt' +0,026 m gegen 'zu klein' -0,06 m).
2. Leave-one-out-Streuung: Fit 19x ohne je ein Foto, Standardabweichung je Parameter.
3. Einzugsbereich: 8 Starts (Kasten +-0,10/0,15 m verschoben/vergroessert); Anteil der Starts, die < 1 cm am selben Ergebnis landen.
4. Gegenprobe (Nullkontrolle): Kantenfelder eines FALSCHEN Fotos (Kamera eines anderen Fotos) -> Fit muss deutlich hoehere Kosten haben und weit weg landen;
   Gegenprobe verschobene Wand: Rechteck auf w = +0,5 m statt 0 -> Kosten hoeher.
Entscheid: B besser, wenn (1) Summe der Abstaende zu V3 mind. 2 cm kleiner ODER gleich (< 1 cm Unterschied) bei (2) mind. 30 % kleinerer Streuung,
und (3) Einzugsbereich nicht schlechter. Sonst A behalten. Ein Ergebnis an EINER Zone ist nur Hinweis (weitere Zonen vor jedem Kettenumbau).

## Grenzen
- Eine Zone, ein Bauteiltyp (Rechteck); Bogenfenster/Gewaende nicht abgedeckt.
- Referenz V3 ist Handmodell, nicht Wahrheit; deshalb zusaetzlich Streuung und Einzugsbereich.
- Steingewaende rund um das Fenster liefert parallele Konkurrenzkanten -> beide Arme gleich betroffen.

## Nachtrag nach Skeptiker (unabhaengiger Agent, 30.11.2026) - uebernommen VOR dem Lauf
- V3 ist nicht unabhaengig (sein F1 kam aus Canny-Kanten) und hat selbst +-2,6 cm -> V3 nur noch Zweitreferenz, keine Entscheidung allein daraus.
- HAUPTMASS NEU: Kreuz-Holdout. 4 Fotos (jedes 5.) nie im Fit; der Fit jedes Arms wird auf den Holdout-Fotos in BEIDEN Kantenfeldern (Canny UND DeepLSD)
  bewertet. Ein Arm gewinnt nur, wenn sein Fit in BEIDEN Feldern auf den Holdout-Fotos niedrigere Kosten hat (kein Heimvorteil des eigenen Detektors).
- Neutraler Start: Rechteck mittig in der Zone mit festen Massen 0,8 x 1,2 m (nicht der Bestandskasten); 8 Stoerstarts fuer beide Arme identisch.
- Gleiche Ausschnitte/Aufloesung fuer beide Arme (dieselbe PNG je Foto).
- Kappung metrisch: min(DT, 0,03 m x f / Tiefe) statt 8 px; Fotos mit < 50 % Proben im Bild fallen raus (gemeldet).
- Kontrolle Gewaende/Oeffnung: Kosten des Fit-Rechtecks gegen dasselbe Rechteck +-0,15 m groesser (Gewaende) und eine Fensterbreite seitlich
  verschoben; Abstand muss > Bootstrap-Streuung sein, sonst 'Kante mehrdeutig'.
- Nullkontrolle mit Zahl: falsche Kamera >= 1,5 x Kosten; Suchrand: Fit am Rand von +-0,30 m = Fehlfit (gemeldet).
- Streuung: Bootstrap 100 Ziehungen ueber die Fotos, 90-%-Intervall je Parameter (statt LOO).
- Zweite Zone gleich mit (fenster_f03_2, gleicher Code).
- Nicht uebernommen (Grenze): handgeklickte Ecken (kein Klickwerkzeug im Agentenlauf); Parametergitter je Arm (Zeit) -> beide mit Standardwerten, als Grenze gemeldet.
- Korrektur vor Lauf 2: zweite Zone fenster_f03 statt fenster_f03_2 (f03_2 ist ein 0,13 m breiter Schlitz, Rechteck-Fit verlangt >= 0,2 m); V3-Referenz-Ableitung: Wandflaeche = haeufigste Tiefe, Oeffnung = Ruecksprung ODER Loch im Zonenkasten (erster Lauf fand 2 Zellen); Nullkontrolle 'falsche Kamera' ohne Formgleichheit der Ausschnitte (erster Lauf n = 0).

## Ergebnis (Lauf 2, 30.11.2026, Log /media/oem/rcdaten/tmp/kanten_fit_ab_1130/lauf.log)
- fenster_f01: Canny-Fit Holdout-Kosten 0,794 (Canny-Feld) / 0,815 (DeepLSD-Feld); DeepLSD-Fit 0,919 / 0,844 -> Canny in BEIDEN Feldern besser.
  V3-Abstand Summe Canny 0,40 m, DeepLSD 0,755 m; Einzug Canny 0,75, DeepLSD 0,375. Nullkontrolle falsche Kamera nur Faktor 1,15/1,16 (< 1,5 verlangt).
- fenster_f03: beide Fits am Suchrand (Fehlfit), Holdout gemischt (Canny 0,972/0,858, DeepLSD 0,981/0,830), Nullfaktor 1,05/1,48 -> kein Urteil.
- Entscheid nach Plan: Canny bleibt, DeepLSD NICHT uebernehmen. Grenze: Nullkontrolle verfehlt -> Kostenmass trennt schwach, Ergebnis nur Hinweis.
