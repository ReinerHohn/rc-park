# Kanten-Waehler (13.12.2026, Plan F, Zweig kanten-waehler-1213)

Werkzeug `tools/kanten_waehler.py` (Test `tools/test_kanten_waehler.py`, Regel VORAB `regel_waehler.md`, eigener Commit vor dem Vergleich mit den Marken). Waehlt unter den Kandidaten einer Peilung (Hauptpunkt + `alternativen`) den Eckpunkt ohne Klick. Kriterien je Kandidat (gleiche Gewichte 1/4, nie getunt): K1 Zwei-Kanten-Test (16-px-Fenster, zwei Richtungen >= 30 Grad), K2 Verdeckungsfreiheit (`ecken_peilung.sicht_frei`, Zweig ecken-verdeckung-1213), K3 Restfehler in Metern (`tor_meter`), K4 Foto-Spreizung (>= 30 Grad). Stimmenzahl ist nur Information. Gestalt nur aus Fotokanten, das STL dient allein der Verdeckung. Kein Eingriff in Kette, Finder, anschlussdach_mass.

## Ergebnis (Fehler zuerst)

Kurz: der Waehler loest das Problem NICHT belastbar. T1 strikt (gewaehlt = Marken-naechster UND <= 0,15 m): 1 von 4 (AUS), 0 von 4 (Verdeckung AN). T2 verfehlt (48 % der Nullstellen "gewaehlt"). Nur K1 traegt (und das nur zur Abgrenzung echt/Null), K2/K4 trennen nicht.

Pruefstein = Codex-Marken (`anschluss_fotomarken.json`, Zweig codex-s0a-1213), nur Wahrheit zum Nachrechnen. Kandidaten aus `n_B/n_L/n_R08/n_SCHLITZ.json`, Kamerastand kurz_20261213_003812, 60 Fotos. Rohwerte: `pruefstein.json`, Bild `bild_waehler.jpg` (gruen = gewaehlt, blau = Marken-Kandidat, rot = Stimmenfavorit).

T1, Verdeckung AUS (Kandidaten aus der Datei): Abstand m = Wahl zu Marken-Triangulation, Rang Waehler / Rang nach Stimmen des Marken-Kandidaten.
- First B: gewaehlt = Marken-Kandidat = Stimmenfavorit (Rang 1/1), Abstand 0,232 m (9,0 px) -> T1 NEIN (naechster Kandidat selbst > 0,15 m).
- Linke Traufe L: Rang 1/1, 0,163 m (8,6 px) -> NEIN (knapp).
- Rechte Traufe R (n_R08): gewaehlt = Marken-Kandidat (Rang 1), Stimmen-Rang 2; Stimmenfavorit (17 Stimmen) im Waehler Rang 2; 0,126 m (7,8 px) -> JA. Aber knapp: Wertung 0,645 gegen 0,634, K1 gleich (0,444 beide), entscheidend allein K3 (0,836 gegen 0,793).
- Schlitzfenster: Rang 1/1, 0,160 m (5,7 px) -> NEIN (knapp).
Bei B, L, Schlitz war der Stimmenfavorit schon der Marken-Kandidat: der Waehler bringt dort nichts, er verschlechtert nichts. Der einzige echte Test ist R.

T1, Verdeckung AN (Peilung mit verdeckungsgeprueftem Fotosatz neu gerechnet, ecken-verdeckung-1213; weniger Fotos: B/L 23, sonst 60): B, L, Schlitz wie oben (Abstaende 0,303 / 0,161 / 0,161 m, Rang 1). R: Waehler waehlt den Stimmenfavoriten (36 Stimmen, 0,777 m / 141,7 px von der Marke = die falsche Stein-Putz-Kante), Marken-Kandidat Rang 2 (Wertung 0,792 gegen 0,819; K3 0,65 gegen 0,80, K2 1,0 gegen 0,95). Das ist der Fehlfall, den der Waehler beheben sollte. Verdeckung AN allein (Peilung nach Stimmen) hat in diesem Lauf ebenfalls den falschen Kandidaten vorn; der Waehler aendert daran nichts.

T2 Kontrolle gegen Zufall (`null_t2.json`, 6 echte + 27 Null-Stellen aus ecken_zufall_1213/stellen.json, Peilung neu, Verdeckung AUS): WERT_MIN = 0,503 (Minimum der gewaehlten Wertung der 6 echten Stellen, vorab). 13 von 27 Nullstellen (48 %) erreichen WERT_MIN -> wuerden faelschlich "gewaehlt". AUC der Wertung echt gegen Null 0,81 (6 gegen 27, duenn). Ein WERT_MIN, der Null sauber haelt, muesste >= 0,725 liegen (hoechste Nullstelle 0,724) und verwirft dann alle 6 echten Stellen (hoechste 0,7236).

T3 Leave-one-out / welches Kriterium traegt: K1 (Zwei-Kanten) ist das einzige mit Trennwirkung (AUC des Maximums je Stelle echt gegen Null 0,90; Nullstellen Median 0,11), K3 schwach (0,68), K2 0,48 und K4 0,50 = keine Trennung (K4 ist bei allen Stellen 1,0: Fotos reichen immer fuer 30 Grad; K2 an 6 echten Stellen nur 0,11-0,39, weil bei Verdeckung AUS viele Fotos von Koerpern verdeckt/streifend sind, im Stimmenvergleich nicht trennend). Leave-one-out Rang des Marken-Kandidaten (`pruefstein.json`): bei R_aus allein mit K3 Rang 1, mit K1 allein Rang 3: die Hoffnung "K1 erkennt Dach-trifft-Wand" bestaetigt sich am Punkt R NICHT. Gewichte wurden nie getunt.

## Nicht geprueft / Grenzen
- Vier Punkte (ein einziger Entscheidungsfall R) = duenner Beleg; kein unabhaengiger Held-out-Satz. Schwellen im `schwellen_register.json` mit Hinweis "aus denselben vier Punkten abgeleitet = Arbeitswert".
- Die Marken-Triangulation hat selbst 7-9 px Restfehler im Foto; der naechste Kandidat liegt an B/L/Schlitz bei 0,16-0,23 m: das 0,15-m-Tor wird vom Kandidatensatz (Peilung) verfehlt, nicht vom Waehler.
- K1 liest das 16-px-Fenster genau an der Projektion; Projektionsfehler > 8 px (Bild 1600 px) bringen die Ecke aus dem Fenster. K2 mit Toleranz 0,3 m; Kandidaten auf der Modellflaeche werden bei diesem STL teils als verdeckt gezaehlt.
- Nicht geprueft: Waehler in der Kette, andere Objekte, Peilung mit Endpunkt-Bedingung.

## Aufruf
`tools/py tools/kanten_waehler.py punkt <n_X.json> <objekt.json> <stl> --aus out.json [--verdeckung_an]`, `... stellen <stellen.json> ...`; Pruefstein `tools/versuche/kanten_waehler_1213/pruefstein.py`, T2 `null_auswerten.py`. Rohdaten unter /media/oem/rcdaten/tmp/kanten_waehler_1213/.
