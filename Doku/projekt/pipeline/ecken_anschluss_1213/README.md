# Ecken-Peilung: allgemeine Fensterregel + Endpunkt-Bedingung (`ecken-anschluss-1213`, 13.12.2026, Plan F)

Vorgaenger: `../ecken_peilung_1213/README.md` (Werkzeug `tools/ecken_peilung.py`). Dieser Zweig = `ecken-peilung-1213` + Fensterregel + Endpunkt-Bedingung. Kein Finder-/Kettenumbau,
`tools/anschlussdach_mass.py` UNVERAENDERT (Aufgabe 3 nicht begonnen, Voraussetzung nicht erfuellt, s. unten). Codex-Marken nur im Tor (`tools/ecken_peilung_tor.py`).

## Fensterregel (VOR dem Tor festgelegt, Commit 6f6c05dd3, Register `tools/schwellen_register.json` FENSTERREGEL)
`ecken_peilung.fenster_aus_hypothese(D, ecke)`: Ellipsoid. x,y = Eckpunkt der Stufe (Traufecke L/R) bzw. Wandfuss (First B); z = Mitte des Hypothesenraums der Stufe
(z_E = Kegel-Traufhoehe bzw. z_B); r_vertikal = halbe Breite dieses Raums (TRAUF_BAND 0,5 bzw. 0,825); r_horizontal = `anschlussdach_mass.POLY_E_LAENGS` (0,6).
Keine neue Zahl, nichts aus Marken oder aus der Sicht auf die Peilung. Aufruf: `tools/py tools/ecken_peilung.py <objekt.json> --hypothese anschlussdach.json --ecke B|L|R`.

## Ergebnis Schwabentor (Kurzkette 20261213_003812, Hypothese echt13, 60 Fotos), Tor gegen Codex-Marken, Fensterregel unveraendert
Erste Messung, keine Nachjustage: First 13,8 px (Tor <= 17,3) GRUEN; links 7,3 px (<= 22,3) GRUEN; rechts 7,0 px (<= 18,6) GRUEN. Bild `bild_regel.jpg` (GRUEN Peilung, ROT Marke).
L, R: Werkzeug meldet GUELTIG (14 bzw. 15 Fotos). Der First-Punkt (1,68 / 21,56 / 14,30; 12 Fotos) wird als "mehrdeutig" gemeldet (zweite Hypothese 10 Fotos 0,74 m entfernt).

## Endpunkt-Bedingung (Kante laeuft von P zur Kegelspitze und ENDET in P) - Ergebnis: loest die Mehrdeutigkeit NICHT
`ende_score`: Evidenz quer minus laengs im Band um die projizierte Kante, innen (P + d 0,25..1,0 m) minus aussen (P - d). Richtung d = P -> Kegelspitze (Kegelgeometrie der Stufe).
Synthetisch (`tools/test_ecken_peilung.py` E1-E5): Kante endet 1,25 / 1,00 / 1,00, Kante laeuft durch 0,005, glatte Wand 0,003, starke Textur 0,006 (Schwelle ENDE_MIN 0,35, VOR dem Echtlauf).
Echt First: beste Hypothese 0,139 (9 Fotos), zweite 0,046 (8 Fotos), beide < 0,35 -> weiter mehrdeutig. Ursache (ANNAHME, nicht geprueft): am First endet die Dachkante an einer Wand,
deren Verlaengerung im Foto Wandkante/Fugen schneidet; die Bandevidenz innen ist schwach (Dachkante ~0,25-1,0 m = nur 20-60 px, verdeckt/Baum). Nicht nachjustiert.

## Nullkontrolle glatte Wand (T4): NICHT bestanden
Punkt (2,93 / 23,87 / 8,79) Rundturm-Putz, Fenster 0,6 / 0,5 (gleiche Regelzahlen): Werkzeug meldet GUELTIG (3,16 / 24,33 / 8,75; 8 Fotos, Median 5,3 px). Vorher war dieselbe Stelle nur durch
"ausserhalb/mehrdeutig" ungueltig (Zufall, siehe Vorgaenger-README Grenze 3). Es fehlt eine Zusatzbedingung gegen Zufallsecken (z. B. Mindestanteil der sehenden Fotos oder Kontrast-Gegenprobe) - offen.

## Holdout (T3)
Schlitzfenster-Ecke (Rundturm, Fenster Kugel 1,0 m aus dem Schaft-Modell, nicht aus der Anschlussdach-Stufe): Median 6,9 px an 3 Marken (<= 15) GRUEN (Marken `../ecken_peilung_1213/holdout_marken.json`).
Dritter Ort Martinstor/Nord-Uhr mit Handmarken aus >= 3 Fotos: NICHT gemacht. Endpunkt-Bedingung am Holdout: nicht gemacht (am First schon nicht aufloesend).

## Plan gepaarte Messung (Aufgabe 3, nur vorbereitet, nicht gestartet)
Erst wenn First eindeutig + T4 gruen: `anschlussdach_mass.py` Schalter `--ecken_peilung` (Ost-Traufecke/Endpunkt der Kehl-Polylinie aus der Peilung statt aus dem Hypothesenraster). Messgeraet-Wechsel
(Klassen-Absicherung 5): Vorher/Nachher auf EINEM STL (Kurzkette 20261213_003812), Ost-Szene + Szenen A/C/P1, Endpunktfehler gegen Foto-Tor, Nullpaar; Bezug erst danach neu setzen.

## Schnelltest gegen Basis (13.12.)
Basis `treppenturm-anschluss-1213` (7a3d44019): 3 Fehler (Befund-Status; Doku-Worktrees 76; stufen_parallel Bedarf >= 4400 MiB). `ecken-peilung-1213` (78ea277d6): dieselben 3 + NEU "Auto-Schleife: freier_zweig vorhandener Zweig HEAD -> neuer Name HEAD".
Ursache (ANNAHME, nicht einzeln wiederholt): der Test-Worktree lief auf detached HEAD (Zweig `ecken-peilung-1213` war im Agenten-Worktree ausgecheckt), der Test liest den Zweignamen "HEAD". Der Schnelltest lief NICHT auf den Commits dieses Zweigs
(6f6c05dd3, 28efd5924, d309ac07f); dort nur `test_ecken_peilung.py` (0 Fehler) und `test_schwellen_beleg.py` (alle bestanden). Offen: voller Schnelltest auf `ecken-anschluss-1213`.
