# Wandkontur / Eckstein an der Ost-Ecke des Treppenturms aus Fotokanten (13.12.2026, Zweig wand-eckstein-1213, Plan E)

Werkzeug `tools/wand_eckstein.py` (Horizontalschnitt aus senkrechten Fotokanten, Mehrfoto-Sweep je Plan-Punkt), Tor T2 `tools/wand_eckstein_tor.py`,
Test `tools/test_wand_eckstein.py` (in schnelltest.sh). Nur Messung + Werkzeug, KEIN Eingriff in Kette/Finder/STL. Kein Merge.
Gestalt nur aus Fotokanten; STL nur Verdeckungs-Veto und Gegenprobe, Codex-Marken (`codex_fotomarken_NUR_TOR.json`, Quelle origin/codex-s0a-1213) nur Tor.
Bild: `horizontalschnitt.png` (Fotokanten-Karte gegen STL-Kontur, z 11,5-12,5 m). Rohdaten: `wand_eckstein_R.json`, `tor_t2.json`.

## Ergebnis: NEGATIV (T1, T2, T3 ROT). Die Methode kann die Kontur hier nicht bestimmen.
- Bestimmung 56 Fotos (Suchfenster 0,8 m um (3,3 / 21,45 / 12,0), je Richtungsfach reihum); Holdout 4 Fotos, vorab per Regel gewaehlt (frei sehend, Blick 45-120 Grad zur Wandnormalen, die schraegsten):
  dl_openverse__ov_0041, eigen__IMG_20261106_113538, eigen__IMG_20261106_110756, eigen__IMG_20261106_111235_2. Holdout nicht zur Bestimmung benutzt.
- Gipfel der Kantenkarte: 12, alle mit 14-17 von 56 stuetzenden Fotos, in einer verschmierten Wolke von ~0,25 m (x 3,06-3,42, y 21,24-21,50), Hauptachse schraeg in Blickrichtung
  (= Tiefe laengs des Sehstrahls schwach bestimmt; die Fotos sehen die Ecke ueberwiegend aus aehnlicher Richtung). Kein scharfer Eckstein.
- T1 ROT: bester Gipfel (3,24 / 21,33) im Holdout 9,39 px (Grenze 6; andere Gipfel 4,1-6,0 px), aber die Versatz-Gegenprobe 0,2 m liefert 1,2 / 4,6 / 5,8 / 8,7 px (Grenze > 12): KEINER der 4 Gipfel
  wird getrennt. Mit der durchgehenden Kantenstaerke (hit) ist die verschobene Linie in den Holdout-Fotos genauso stark (0,85 gegen 0,61): Steinwand = viele senkrechte Kanten, die Evidenz hat dort keine Trennschaerfe.
  Schaerfere Parameter (tol 1,5 px, ev_ref 1,0; NACHTRAEGLICH, nur Erkundung): Holdout 8,9-19 px, Versatz 9-20 px, ebenfalls nicht getrennt.
- T2 ROT: rohe Peilung R auf die Fotokontur-Kette projiziert (3,22 / 21,43 / 11,85): Median 31,1 px zu den vier Codex-Marken (Grenze 18,6; roh 6,98 reproduziert); L unveraendert 7,33 px (Grenze 22,3, nur nachgerechnet, Methode beruehrt L nicht);
  First nicht neu gerechnet (unveraendert, 4,3 px laut Quelle, Grenze 17,3). Abstand rohe R zur Fotokontur 0,169 m.
- T3 ROT: Nullkontrolle null_wand04 (glatte Wand, (-7,69 / 17,06 / 17,51), z 17-18 m, Fenster 0,6 m): Methode meldet 12 Gipfel mit 13-15 stuetzenden Fotos (Echtstelle 14-17); mit den schaerferen Parametern 7-10 (Echtstelle 7-9).
  Kein Unterschied zwischen Ecke und glatter Wand = die Gipfel sind keine Eckdetektion. Ursache (benannt): Steinfugen/Quader liefern senkrechte Kantenstuecke fast ueberall; Tor `HIT_MIN`/`N_STUETZ` ohne Gegenprobe zu schwach.
- T4 gruen (Test rot -> gruen, synthetisch 6 Ansichten, Prisma 0,6 x 0,4 m); Schnelltest + test_schwellen_beleg siehe Bericht.

## Aussage zur Frage "Wand ~0,1 m daneben?"
NICHT BEWIESEN, NICHT WIDERLEGT. Rechnung: Wandebene der Kette an x = 3,37 liegt bei y = 21,403; die rohe Peilung R (y 21,50) liegt 0,097 m dahinter, die Ebenen-Projektion verschiebt R um diese 0,097 m
und kostet 26,1 px (0,097 m x f / Abstand ~ 24 px: reine Folge der Verschiebung, keine eigene Messung). Der Fotokanten-Schwerpunkt der Kontur-Kette liegt bei y ~ 21,43 (Wolke 21,24-21,50), also zwischen Ebene und R; die STL-Kontur der Kurzkette
(Ostkante der Hauptturmwand bei x ~ 3,15, Absatz y 21,38 -> 21,30) liegt 0,03-0,08 m von den vier staerksten Gipfeln, 0,25 m von R (Codex). ANNAHME: Die Traufecke (Dachkante) liegt nicht auf der Steinkante, daher stimmt die Kette-Ebene
fuer die Wand, aber nicht fuer den Dachendpunkt - das erklaert die 26,1 px ebenso gut wie "Wand 0,1 m daneben". Zur Lage des vorspringenden Ecksteins gibt diese Messung KEINE belastbare Aussage.

## Offen / Nicht geprueft
- Fotos mit grosser Spreizung ZUR Ecke (Schraegansichten von Osten) in der Bestimmung: die Fotowahl (`ecken_peilung.fotos_laden`) nimmt je Richtungsfach reihum; ob mehr Ost-Fotos fehlen, ist nicht gezaehlt (Fotoauftrag moeglich).
- Strengere Evidenz (duenne Kanten per Non-Max, Linien-Fit statt Gradient-Dilatation, Verdeckung je Gitterpunkt) nicht versucht (Budget); vor jedem weiteren Versuch erst die Nullkontrolle als Pflicht-Tor rot/gruen setzen.
- Verdeckung nur fuer die Mittellinie je Foto geprueft (Modell-Sehstrahl mit 0,4 m Toleranz), nicht je Gitterpunkt.
- Kameragenauigkeit: Triangulationsreste der Codex-Marken liegen bei 7-11 px; Tore bei 6 px liegen am Rauschen der SfM-Kameras (ANNAHME).

## Empfehlung
Nicht weiter an dieser Auswertung feilen; stattdessen (a) Fotoauftrag Ost-Ecke (Standpunkte Ost/Nordost, >= 45 Grad zur Wandnormalen, Eckkante senkrecht im Bild) und (b) das Stufen-Tor am Anschlussdach so lassen: R bleibt roh (Fotopunkt),
Ebenen-Projektion fuer den Dachendpunkt AUS (sie verschlechtert 4 von 4 Marken-Fotos).
