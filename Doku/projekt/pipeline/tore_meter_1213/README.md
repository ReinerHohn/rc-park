# Meter-Tore fuer die Ecken-Triangulation (13.12.2026, Planschritt F)

Zweig `tore-meter-1213` (von `restfehler-ursache-1213`). Messgeraet-ERGAENZUNG, nichts ersetzt: px-Tore bleiben, dazu je Punkt eine Zeile in Metern am Objekt
`m = px * Entfernung(Kamera, Punkt) / f_px` (f_px aus `K-*.json`), Median je Punkt. Grund: `../restfehler_ursache_1213/README.md` (Pixelrest haengt am Abstand).
Dateien: `tools/tor_meter.py` (Rechnung, `METER_TOR` 0,12 m), `tools/ecken_peilung_tor.py` (+ Meter-Zeile, rc unveraendert), `tools/endpunkt_tor_meter.py`
(Kopie von `anschlussdach_1213/endpunkt_tor.py` mit Argumenten statt festen Pfaden), `tools/test_tor_meter.py` (Schnelltest), `neuberechnung.py` (diese Tabelle).

## Schwelle (Fehler zuerst)
0,12 m ist ein ARBEITSWERT, kein unabhaengiger Beleg: er stammt aus denselben Daten (Punkt-Unschaerfe 0,078-0,13 m), gegen die er hier bewertet wird.
Ein unabhaengiger Beleg waere ein zweiter Standpunkt-Satz (neue Fotos/Klicks anderer Person an anderen Standpunkten). Register `tools/schwellen_register.json`.

## Neuberechnung aus vorhandenen Rohdaten (px, Entfernung, Meter, alt px-Tor, neu Meter-Tor)
Triangulationsrest (rows.json, Tor px <= 8 aus restfehler_ursache T3):
- Claude B: 14,1 px, 21,0 m, 0,085 m; alt rot, neu gruen
- Claude R: 14,7 px, 16,7 m, 0,086 m; alt rot, neu gruen
- Claude L: 30,9 px, 15,5 m, 0,147 m; alt rot, neu ROT (Verdeckungs-T-Stoss, 0,87 m neben Codex-R)
- Codex B: 5,3 px, 37,7 m, 0,102 m; alt gruen, neu gruen
- Codex L: 8,4 px, 33,1 m, 0,081 m; alt rot, neu gruen
- Codex R: 3,5 px, 13,5 m, 0,021 m; alt gruen, neu gruen
- Zusammenfassung: Opus B+R 0,085 m, Codex alle 0,078 m (Auftrag: 0,085-0,094 / 0,078; die 0,094 wurde nicht reproduziert, der Rest je <= 0,01 m)

wand-eckstein T2 (tor_t2.json, Punkte auf Kontur, Grenzen aus der Datei):
- Ecke R: 31,1 px, 13,7 m, 0,157 m; alt rot (18,6), neu ROT
- Ecke L: 7,3 px, 33,2 m, 0,133 m; alt gruen (22,3), neu ROT (knapp ueber 0,12)

Peilung gegen Codex-Marken (ecken_peilung_tor, Peilungen `n_B/n_L/n_R.json`, px-Tor 15):
- First: 9,7 px, 37,6 m, 0,227 m; alt gruen, neu ROT. (Auftrag nennt 13,8 px; mit dieser Datei 9,7 - nicht reproduziert, vermutlich andere Peilungsversion)
- links: 7,3 px, 33,2 m, 0,133 m; alt gruen, neu ROT
- rechts: 7,1 px, 13,6 m, 0,048 m; alt gruen, neu gruen

Rechte Traufe nach Wandprojektion (26,1 px, Tor 18,6 px): der gebaute Punkt steht nicht mehr in den Rohdaten (`echt13/anschlussdach.json` wurde von spaeteren Laeufen
ueberschrieben). ANNAHME-Rekonstruktion: roher R um -0,1 m in y -> 26,6 px, 13,6 m, 0,150 m; alt rot, neu ROT. Nicht exakt reproduziert.
Endpunkt-Tor auf dem heute vorhandenen `echt13/anschlussdach.json` (Stand NACH spaeteren Laeufen, nicht die 13,1/26,1/4,3 der README anschlussdach_ecken_1213):
First 4,3 px / 0,126 m (alt gruen, neu knapp ROT), L 36,2 px / 0,519 m (rot/ROT), R 77,2 px / 0,432 m (rot/ROT).

## Welche Entscheidungen sich aendern
- Claude B und R (Triangulationsrest): rot -> gruen, weil der Pixelrest nur die Naehe der Fotos spiegelt; Codex L ebenso. Das ist die beabsichtigte Wirkung.
- Gruen -> rot: T2 Ecke L (0,133 m), Peilung links (0,133 m) und First (0,227 m): fern fotografiert (33-38 m), 1 px = 1,6-2 cm; die px-Tore (15-22 px) sind dort lax.
  Das Meter-Tor ist an fernen Ecken STRENGER als das px-Tor. Das ist ein Befund, keine Verbesserung der Peilung (Marken sind selbst +-0,08-0,13 m unscharf: Schwelle ist Arbeitswert).
- Unveraendert rot: Claude L (0,147 m), T2 Ecke R (0,157 m), R nach Wandprojektion (~0,15 m).
- Nicht betroffen: Zufallsecken/Nullkontrolle (Zufallsstatistik `ZUFALL_Z_MIN`, hat keine px-Rueckprojektion als Entscheidung), die Falschecke Claude L wird nicht gerettet,
  die Meter-Umstellung macht keine Falschecke gruen. (ANNAHME: Nullkontrollen hier nicht neu gegen Marken gerechnet; sie haben keine Marken.)

## Nicht geprueft
- Kein neuer Messlauf, kein zweiter Standpunkt-Satz (Schwelle bleibt abhaengig). 26,1 px nur rekonstruiert, 13,8 px (First) nicht reproduziert.
- Distanz ist Kamera-Punkt (3D), nicht entlang der Sichtachse; f_px als Mittel beider Achsen (SIMPLE_RADIAL), k1-Verzeichnung am Bildrand nicht in der Umrechnung.
- Kette/Finder/anschlussdach_mass unberuehrt; `ecken_peilung.py` selbst nicht geaendert.
