# Tore Beispielbild, Schema, Taste "nicht erkennbar", Kantenpruefung (vorab festgelegt 14.12.2026, VOR dem Test)
Verwandt: tools/ecken_klickseite.py, tools/ecken_beschreibung.json, tools/ecken_kantenpruefung.py, tools/test_ecken_beispiel.py, regel_klick.md, regel_lesbar.md. Planschritt G1.

- T1 tools/test_ecken_beispiel.py erst ROT (vor der Umsetzung), dann GRUEN: je Ecken-Art ein SVG-Schema in tools/ecken_beschreibung.json (Feld schema) und im HTML; Beispielbild (< 400 px breit, eingebettet) oder Hinweis "noch kein Beispiel"; Taste "Ecke nicht erkennbar" im HTML und Export keine_wahl + Grund nicht_erkennbar; ecken_wahl_lesen.py / ecken_wahl_zusammen.py nehmen keine_wahl an (Ecke bleibt ungewaehlt, kein Fehler, im Protokoll sichtbar); Kantenpruefung trennt eine synthetische Kante von einer Wandflaeche.
- T2 Kantenpruefung: gewaehlter R-Kandidat 2 (Positiv, 4 Seitenfotos) = "Kante ja" (Zahlen Z-Wert/Staerke nennen); 200 Zufallspunkte (Seed 1214, im Ausschnitt der Seitenfotos, >= 30 px von jedem Kandidaten) hoechstens 10 % "ja". Schwelle = Arbeitswert, ins Schwellenregister mit Beleg.
- T3 Seiten L3.html, B3.html, R4.html neu (alte bleiben); Firefox-headless-Selbsttest an L3: Screenshot, Beispiel sichtbar, Taste erzeugt Export keine_wahl.
- T4 Schnelltest nur wenn kein anderer laeuft; baum_erzeugen; test_schwellen_beleg, test_eine_fotowahl, test_temp_ordner gruen.
- Befund "Peilpunkt L nicht an Kante" wird vom Agenten NICHT eingetragen, nur berichtet.
