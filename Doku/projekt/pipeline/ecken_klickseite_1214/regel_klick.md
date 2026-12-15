# Tore Klickseite Ecken (vorab festgelegt 14.12.2026, VOR dem Realtest)
Verwandt: tools/ecken_klickseite.py, tools/ecken_wahl_lesen.py, Zweig origin/codex-s0a-1213 (Doku/projekt/pipeline/s0a_1213/, klickvergleich.py, anschluss_fotomarken.json).

Realtest: rechte Traufe R, n_R08.json (6 Kandidaten), Kameras kurz_20261213_003812, die vier Codex-Marken als SIMULIERTE Klicks.
- T1: 4 von 4 simulierten Einzelklicks waehlen den richtigen Kandidaten (Nr. 2, zweite Hypothese mit 14 Stimmen) UND der Median-Abstand der gewaehlten Projektion zur Marke ist <= 10 px (Originalpixel).
- T2 Gegenprobe: 20 Zufallsklicks (Seed 1214, je >= 30 px von jedem Kandidaten im Foto entfernt, im Bild) waehlen KEINEN Kandidaten (Schwellenabstand 25 px, sonst "kein Kandidat").
- T3: Export-JSON laesst sich durch tools/ecken_wahl_lesen.py einlesen (Ecken-Datei, gewaehlt=true).
- Zusatz: Zwei-Klick-Regel liefert dieselbe Wahl wie der Einzelklick (Kandidat 2).
Schwelle 25 px: ARBEITSWERT, Beleg Codex 6,46 px (richtig) / 144 px (falsch) Median; Eintrag in tools/schwellen_register.json.
Ehrlichkeit: Marken sind die Handmarken, aus denen Codex' Referenz stammt; Klick am Nutzer-Auge kann streuen. Browsertest nur soweit Firefox headless laeuft.
