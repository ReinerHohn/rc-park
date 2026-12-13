# Rueckgabe Claude: Ecken-Erkennung blind (13.12.2026)

Gegenstueck zu `rueckgabe_codex.json` (gleiches Format), Auftrag `PROTOKOLL.md` (Zweig int-stein1212b), Teile A, B, C; D weggelassen.
Daten: `rueckgabe_claude.json`. Regel (Teil C) vorab committet: `regel_claude.md`, Commit 6da2d50c8 (vor allen Urteilen).
Kameras: K-Dateien der Kurzkette `kurz_20261213_003812`. Triangulation: `tools/foto_mass.py --tri` (Protokolle M-eckeC-003 bis -011 im
messprotokoll der Kurzkette; M-eckeC-001/-002 sind verworfene Vorlaeufe).

## Fehler zuerst
- Teil B Ziel verfehlt: nur 2 von 6 verlangten Ecken bestehen die eigene, vorab festgelegte Regel (>= 4 Fotos, Restfehler <= 8 px):
  `fenster_uhr_ol` (Restfehler 1,0/1,3/2,5/4,8 px) und `fenster_uhr_or` (3,6/7,3/2,7/5,2 px). Beide gehoeren zum selben Bauteil
  (Fenster unter der Uhr, Westseite). 7 weitere Ecken sind mit Marken und Punkt in der JSON, aber als verworfen bzw. unvollstaendig gekennzeichnet.
- Die drei Traufecken des Hauptdachs: Restfehler 10 bis 45 px, obwohl jede Marke im Ausschnitt auf der Spitze sitzt (Bild
  `claude_B_ecken_marken.jpg`, rot = Marke, blau = Rueckprojektion). Ursache nicht geklaert. ANNAHME: Die Traufecke ist kein scharfer Punkt
  (Ueberstand mit Brett-/Ziegelkante, Schneefanggitter; von unten sieht man die Unterkante, von vorn die Ziegelkante), oder die Kameras
  der Fernaufnahmen (od_02/03, ov_0035/38) haben in 37 m Hoehe einen Restfehler. Fenster-Ecken mit denselben Kameras (ov_0035, od_02) liegen bei <= 7 px,
  das spricht eher fuer die erste Erklaerung.
- Teil A: Fotowahl ueber `ecken_peilung.fotos_laden`, das NICHT auf Verdeckung prueft. Viele Ausschnitte zeigen deshalb andere Dinge
  (Nachbarhaus, Baum, Uhr statt Dach); bei Stellen in der Durchfahrt sind die Fotos uneinig im Inhalt. 5 Stellen darum "nicht beurteilbar" (null).
- Blindheit nur teilweise: Die Stellen-Ids in `stellen.json` tragen die Klasse im Namen (null_*/echt_*), die Klasse war also vorher bekannt.
  Beim Lesen von `tools/ecken_peilung.py` (Funktion fotos_laden) war die Kommentarzeile zu ZUFALL_Z_MIN sichtbar (Schwelle aus Haelfte A, keine Werte je Stelle).
  Gesperrte Dateien (ecken_*_1213-Zahlen, *tor*.json, holdout_marken, klicks_opus*, rueckgabe_codex) wurden nicht gelesen.

## Teil A (27 Stellen, Haelfte B zuerst, dann A)
- Ergebnis: 22 x "Ecke nein", 5 x nicht beurteilbar (null_wand02, 06, 13, 15, 16), 0 x "Ecke ja".
- Haeufige Gruende: glatter Putz/Quaderflaeche; gerade durchlaufende Kante (Bogenrand, Traufkante, Grenze Werkstein/Putz) ohne Endpunkt;
  Wandmalerei (Georgsbild, Uhr); Zuganker/Kabel/Laterne vor der Wand; Schlagschatten.
- Grenzfaelle: null_dach05 (Fenster reicht in einem Foto an den Fuss des Dachreiter-Pfostens), null_wand07/10/12 (unsicher, dunkel).
- Bildbeispiel: `claude_A_beispiel_dach07_rotalt.jpg` (je Zeile eine Stelle, 4 Fotos, Kreis = Fenster).

## Teil B (neue Ecken, nicht Treppenturm-Dach)
- gilt: fenster_uhr_ol [-7,756; 15,555; 24,449] m, 4 Fotos, Schnittwinkel bis 77 Grad, +-0,08 m.
- gilt: fenster_uhr_or [-7,675; 14,634; 24,478] m, 4 Fotos, +-0,11 m. Breite der Oeffnung ol-or 0,92 m (Weltrahmen der Kette).
- verworfen (> 8 px): traufe_xmym, traufe_xpym, traufe_xmyp, wetterdach_l (nur 3 Fotos), wetterdach_r (28,5 px in commons_025), fenster_uhr_ul (13,5 px).
- unvollstaendig (3 Fotos): fenster_uhr_ur (3,8/5,0/7,9 px). Untere Fensterecken sind in od_02 vom Baum verdeckt.

## Teil C
Siehe `regel_claude.md` (Ecke = Zusammenlauf/Ende von Koerperkanten, ortsfest ueber Blickrichtungen; ausgeschlossen: Malerei, Fuge,
Ast/Gegenstand, Schatten, Verdeckungsstoss; Firstende = Endpunkt, der in >= 3 Fotos auf dieselbe 3D-Lage trianguliert).

## Nicht geprueft
- Kein Vergleich mit Codex, Opus-Klicks, Peilung oder Tor (blind). Keine AUC gerechnet.
- Die 6 echt_*-Stellen wurden nicht beurteilt (nicht Teil der 27).
- Ursache der Traufecken-Restfehler nicht untersucht (kein zweiter Kamerasatz, keine Nachmessung an anderen Traufpunkten).
- Freie Sicht nur per Auge im Ausschnitt geprueft, keine Verdeckungsrechnung.
- ANNAHME: Haelften-Zuordnung aus der Ziehungsregel in stellen.json (je Schicht abwechselnd A/B, ungerade Nummern = B; rot_alt = Holdout B).
