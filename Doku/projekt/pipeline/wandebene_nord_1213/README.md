# Wandebene Nordwand automatisch (14.12.2026, Zweig wandebene-nord-1213, Planschritt G1)

Nur gemessen, kein Umbau von Kette/Finder/anschlussdach_mass. Regel VOR Schritt 4: `regel_nord.md` (eigener Commit 9806438e5). Bild: `aufriss_grundriss.jpg` (T3).
Werkzeuge: `tools/versuche/wandebene_nord_1213/messen.py` (Kandidaten aus Modell-STL -> Fotowahl mit Verdeckung -> `ecken_peilung.peilen`, r 0,5 m -> Restfehler in m via `tor_meter`) und `auswerten.py` (Ebene, Urteil, Bild).
Modellstand: Kurzkette 20261213_003812 (STL/Kameras/Fotos dort). Rohdaten: `messung_wand|echt|dach|dach2.jsonl`, `ergebnis.json`.

## Urteil: U3 (nach Regel), mit klarem Teilbefund
- Wandpunkte: 36 Fensterrand-Kandidaten (Modell-Ecken der Nordwand, Cluster 0,3 m) -> 11 gueltige Peilungen (>= 4 Fotos, Spreizung >= 30 Grad, Restfehler <= 0,12 m, eindeutig, Zufalls-z), 25 verworfen:
  17 mehrdeutig (zweite Hypothese >= 80 % der Fotos, Fenster mit vielen benachbarten Ecken), 4 "Punkt ausserhalb des Suchfensters", 1 Zufallsecke moeglich, 3 Duplikate benachbarter Fenster (< 0,1 m). 8 Inlier, 3 Ausreisser.
  Je Punkt 14-20 Fotos, Spreizung 66-156 Grad, Restfehler 0,03-0,06 m (Median, tor_meter). Mindestzahl 6 Punkte aus >= 4 Fotos ERFUELLT.
- Ebene (RANSAC, y = a + b*x + c*z, Inlier <= 0,08 m): Streuung 0,023 m (Fit) / 0,033 m (gegen Modellwand), T1 (<= 0,08 m) erfuellt. Abstand Foto-Ebene minus Modellwand (Median ueber 8 Inlier, Plus = weiter nach Norden): **+0,032 m**; Grenze max(0,05; 2 x 0,033) = 0,066 m -> **Ebene = Modellwand (U1 nicht gestuetzt)**.
- Schritt 4 (Traufecken, nur Vergleich, nicht gefittet; Abstand zur Fotoebene, Plus = nach Norden/hinter der Wand): L Peilung +0,016, L Codex -0,031, R Peilung +0,202, R Codex +0,273, First B Codex -0,021 (Peilung B ungueltig: Punkt ausserhalb Fenster; Wetterdach nicht gemessen).
  Gleiches Vorzeichen > 0,05 m nur an 1 (R) bzw. 2 Ecken (R Peilung + R Codex = dieselbe Ecke) -> U2 (>= 3 Ecken L,R,First,Wetterdach) NICHT erfuellt -> **U3**. Es fehlt: First B gepeilt, Wetterdach-Enden, L-Ecke mit Vorzeichen > 0,05.
- Teilbefund (nicht Urteil): die rechte Traufe R liegt 0,20-0,27 m hinter der Fotoebene und 0,10 (Peilung) bis 0,17 m (Codex) hinter der Stufenebene; die linke liegt auf der Ebene (+0,02/-0,03) bzw. 0,10-0,15 hinter der Stufenebene bei x -0,1 (Neigung der Stufenebene, s. u.).

## Zusatz: Stufen-Projektion MIT / OHNE Projektion der rohen Ecken auf die Modellwand (m, Abstand roher Punkt - Stufenebene; Plus = hinter/nordlich der Modellwand)
- OHNE Projektion (roh): L Peilung +0,147, L Codex +0,102, R Peilung +0,102, R Codex +0,165.
- MIT Projektion (anschlussdach_ecken Z.71-104): alle 0,000 (die Normalkomponente wird verworfen, es bleiben (t, z) in der Ebene). Die Stufe schluckt also 0,10-0,17 m Tiefe je Traufecke.
- ANNAHME: Stufenebene y(x) = 21,403 + 0,04*(x - 3,3) (Neigung 0,04 aus der Modell-Nordwandnormalen; Strahl am Modell bei x -0,1 ergab y 21,265, passt). Ohne Neigungsannahme (y = 21,403 konstant) waeren L -0,011/-0,034 und R +0,104/+0,171.
- Die Foto-Ebene der 8 Inlier ist dagegen um -1,5 Grad geneigt (Modell +2,3 Grad), Ebene bei (x 3,0, z 14) y 21,351 gegen Modell 21,423 = -0,07 m (ueber der Grenze 0,066, aber ausserhalb des Medians; Inlier nur x -0,18..3,09, z fast nur 14-16, ein Punkt bei z 8,7: Neigung schwach bestimmt).

## Tore
- T1 Streuung 0,023/0,033 m <= 0,08: ERFUELLT (8 Punkte).
- T2 Nullprobe (6 zufaellige Dachpunkte, Seed 1213, `messen.py dach2`): 0 von 6 gueltig (3 mehrdeutig, 2 ausserhalb Fenster, 1 Zufallsecke) -> kein Fit, nicht U2. BESTANDEN, aber SCHWACH (kein einziger gueltiger Nullpunkt; zeigt nur, dass die Gueltigkeitsregeln Zufallsstellen sperren, nicht dass die Urteilsregel selbst U2 verweigert). Die 6 Dachpunkte der Vorgabe (null_dach00-05, z 39-45) waren zu hoch/verdeckt (0-1 gueltig-sichtbare Fotos), daher der Ersatz dach2 (Dach z 9-25).
- T3 Bild Aufriss + Grundriss: `aufriss_grundriss.jpg` (48 kB). Beschriftung klein (75 dpi); Dreiecke gruen = Peilung L/R/B, Sterne = Codex-Marken.

## Nicht geprueft / ANNAHMEN
- Peilpunkte sind Fensterrand-Ecken (Aussenrand, y >= 21,30), keine reine Wandflaeche: Versatz Rand/Putz bis ~0,05-0,10 m moeglich (vgl. wand-eckstein: Laibung).
- Punktwolke z-Abdeckung duerftig: nur ein Wandpunkt bei z 8,7, keine bei z 9-13 (alle 22 verworfenen Stellen dort mehrdeutig/ausserhalb). Fotoauftrag NUR mit konkreter Liste: scharfe Nahaufnahmen (>= 4, Spreizung >= 30 Grad, schraeg von NO und NW) der Fensterecken bei (x, z) = (-0,1; 10,0), (0,8; 13,1), (1,3; 13,5), (3,0; 13,1), (3,0; 14,2), (3,1; 10,0) sowie des Wetterdach-Endes und des Firstanschlusses (First B ungueltig). Die Mehrdeutigkeit (Nachbarecken im 0,5-m-Fenster) laesst sich auch per kleinerem Fenster r 0,25 m statt neuer Fotos testen (nicht gemacht: anderes Messgeraet als die Stufe).
- Wetterdach-Enden nicht gemessen (Regel U2 nennt 4 Ecken; nur 3 vorhanden, davon B ungueltig).
- Verdeckung gegen das Modell geprueft (Sicht frei), nicht gegen Geruest/Baeume.
- Test rot->gruen nicht noetig (kein Code in tools/ geaendert; nur tools/versuche/ ergaenzt).
- Skill geladen: klassen-absicherung (Klassen 4 Eingabeverlust: je Stelle n_gewaehlt/verworfene Gruende gezaehlt; 5 gepaarte Messung: nicht beruehrt, kein Messgeraet gewechselt), tools-pruefen (py_compile ok, kein tools-Code geaendert, Schnelltest nicht noetig).
