# Ecken-Peilung: Zufallsecken-Gegenprobe aus der Nullverteilung (`ecken-zufall-1213`, 13.12.2026, Plan F)

Vorgaenger: `../ecken_anschluss_1213/README.md` (Nullkontrolle Rundturm-Putz ROT: GUELTIGE Ecke an glatter Wand). Werkzeug `tools/ecken_peilung.py`.
Kein Eingriff in `anschlussdach_mass.py`, Finder oder Kette. Codex-Marken nur im Tor.

## Stichprobe (Regel vor der Messung, `tools/versuche/ecken_zufall_1213/nullverteilung.py`, Seed 1213)
- Null: 26 Punkte flaechengewichtet auf der STL der Kurzkette 20261213_003812 (Weltrahmen): 18 Wand (|n_z| < 0,3), 8 Dach (n_z >= 0,3), z >= 1,5 m,
  >= 1,0 m von jeder Modellkante (Diederwinkel >= 30 Grad), >= 1,5 m von echten Ecken. Ziehung je Schicht abwechselnd Haelfte A (Herleitung, 13) / B (Holdout, 13)
  + alte rote Stelle (2,93/23,87/8,79) nur im Holdout. Fenster 0,6/0,5 (Fensterregel-Zahlen). Nicht nach Fotos ausgesucht. `stellen.json`.
- Echt (6): First/links/rechts Treppenturm (Fensterregel, Hypothese echt13), Schlitzfenster; 2 Modell-Ecken (>= 3 Modellkanten >= 0,8 m, zufaellig aus 16).
- Merkmale je Stelle (`messung_v3_herleitung.jsonl`): Fotos, Fotos mit Kandidat, Zustimmung n, Spreizung, Median px, Zweit-Hypothese, Eckstaerke,
  Kantenpaar-Mass (Gradientenenergie in den 2 staerksten Richtungen), Sichtfreiheit per Strahl gegen das Modell, Zufallserwartung `zufall_erwartung`.

## Verteilungen (Null A 13 vs echt) - UEBERLAPPEN
- Zustimmung n: Null 5-17, echt 10-15 (AUC 0,83). Anteil zustimmend/mit Kandidat: Null bis 0,36, echt ab 0,23 (AUC 0,61). Kantenpaar AUC 0,65, Fehler-px 0,58, Spreizung 0,59.
- Ursache: ~40 von 60 Fotos haben Kandidaten im Fenster, p je Foto ~0,1 -> Zufall allein liefert ~4 zustimmende Fotos, das Maximum ueber Tausende Starthypothesen 8-17.
- z = (n - erwartet)/streu (erwartet = Summe k_i tol^2 / r_i^2): Null A max 4,94; Marken-belegte Ecken (B/L/R/Schlitz) min 5,12 -> keine Ueberlappung, aber Luecke nur 0,18.
  Modell-Ecken ohne Marken M0/M1: 3,6/2,9 = mitten in der Nullverteilung (AUC alle 6 echt 0,79).
- A-contrario NFA (Startfotos abgezogen, Zahl der Starthypothesen als Mehrfachtest): KEINE echte Ecke signifikant (log10 NFA 0,21-1,98 > 0); trennt synthetisch, real nicht.

## Gewaehlte Groesse + Schwelle (Commit e26b2ef94, VOR dem Tor)
`ZUFALL_Z_MIN = 5,03` = Mitte zwischen max Null A (4,94) und min belegter Ecke (5,12); Register `tools/schwellen_register.json`. Pruefung nach "mehrdeutig".

## Tore
- T1 alle 27 Nullstellen ungueltig (A 13/13, Holdout B 14/14 inkl. rote Stelle z 4,13). ABER Holdout `null_wand11` (-7,75/16,02/14,56) hat z 9,89 und NFA 10^-3,7:
  dort ist ein echtes Fotomerkmal (Wandgemaelde/Figur, `bild_zufall_vs_echt.jpg` Zeile 3); ungueltig nur durch "mehrdeutig". Gemalte Ecken sind fuer die Peilung echte Ecken.
- T2 L/R/Schlitz gueltig (z 5,78/5,98/6,78), First weiter mehrdeutig (wie vorher). Codex-Tor: First 13,8 (<= 17,3), links 7,3 (<= 22,3), rechts 7,0 (<= 18,6), Schlitz 6,9 px.
- T3 `tools/test_ecken_peilung.py` Z1-Z4: auf Basis-Code rot (AttributeError zufall_erwartung), neu 0 Fehler. Z4 synthetische Zufallswand: ungueltig nur durch "mehrdeutig",
  ihr z (5-8) liegt UEBER 5,03 - die z-Schwelle allein faengt dichte Zufallsecken nicht (Grenze).
- T4 `test_schwellen_beleg` alle bestanden.

## Grenzen / Empfehlung
- Trennung echt/Zufall nur ueber z mit 0,18 Abstand an 4 belegten Ecken; nicht robust. Ohne weiteres Merkmal ist eine Ecke nicht sicher von Zufall trennbar.
- Vorschlag: Kandidatendichte senken (Ecke nur, wenn die beiden Kantenrichtungen ueber die Fotos zu EINER 3D-Kantenrichtung triangulieren - Kantenpaar-Konsistenz in 3D),
  dann NFA neu messen. Verdeckung beim Fotos-Laden pruefen (viele Nullstellen sind fuer alle Fotos verdeckt: Sicht 0).
