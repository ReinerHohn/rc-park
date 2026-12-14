# Tore Zufallsprobe der Klickwahl (vorab festgelegt 14.12.2026, VOR dem Test, Plan G1)
Verwandt: tools/anschlussdach_ecken.py, tools/ecken_peilung.py (ZUFALL_Z_MIN, zufall_erwartung), tools/test_ecken_zufall.py, tools/tor_meter.py, regel_fotozahl.md, regel_wahl.md, README.md.

Problem (Bericht klickwahl-fotozahl-1214): der Zaehler 'stuetzende Fotos' (>= 3) trennt den gewaehlten Punkt kaum von Zufallspunkten (R: 16 von 60; um 0,6 m verschoben 5/9/9).
Regel: am gewaehlten Punkt n stuetzende Fotos (wie stuetzende_fotos, METER_TOR 0,12 m) gegen die Zahl stuetzender Fotos an >= 200 gleichverteilten Zufallspunkten im Suchfenster (fester Seed 1214; gewaehlter Punkt und Punkte <= 0,12 m davon ausgenommen). z = (n - Mittel) / Streu (Streu >= 1 Foto), Schwelle ecken_peilung.ZUFALL_Z_MIN (5,03), nicht neu erfunden.
Ecke 'gueltig' nur bei n >= 3 UND z >= ZUFALL_Z_MIN - ABER: trennt z den gewaehlten Punkt nicht sicher von den Gegenpunkten, bleibt es Warnung (Feld zufall_warnung, Ecke bleibt gueltig), kein Hartverbot (Auftrag). Protokoll ecken.ecke.<E>.zufall = {n, erwartet, streu, z, z_min, n_punkte, max_zufall, ok}.
ANNAHME: Zufallspunkte in der Kugel 0,5 x 0,8 m (Kandidatenfenster 0,8 m wie die Zaehlung am Punkt; ein groesseres Fenster kuerzt die Kandidatenliste N_KAND und aenderte n) - 'im selben Suchfenster' nur innere Kugel; Sicht/Verdeckung je Zufallspunkt wird nicht neu gerechnet (Fotoauswahl vom gewaehlten Punkt).

- T1: Schalter ANSCHLUSSDACH_ECKEN_WAHL AUS -> Stufendatei byte-identisch (md5 alt/neu, 4 Faelle wie regel_wahl.md).
- T2: tools/test_ecken_zufall.py erst ROT, dann gruen (synthetisch: echter Punkt mit klarer Ueberzahl besteht, Zufallspunkt ohne Ueberzahl faellt durch, Seed deterministisch, Ausschluss 0,12 m, z nutzt ZUFALL_Z_MIN).
- T3: Realfall R (ecken_gewaehlt_R_klick.json, n_R08.json): z fuer gewaehlten Punkt, die um 0,6 m verschobenen Punkte und die falsche Kandidatin (Hauptpunkt 17 Stimmen); trennt z nicht sicher -> ehrlich melden, Warnung statt Hartverbot.
- T4: schnelltest nur wenn keiner laeuft; baum_erzeugen; Verwandt-Kopfzeile; test_schwellen_beleg (neue Schwellen im Register), test_eine_fotowahl, temp_ordner gruen.
Hinweis: eine erste Erkundungsmessung zu T3 lief beim Entwurf der Zaehlung (vor diesem Commit, Codeentwurf noch nicht committet); T3-Zahlen stehen im README.
