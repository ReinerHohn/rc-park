# Anschlussdach: Traufstirn aus Fotokanten + Klickseite Ecke L (16.12.2026, Planschritt P-B)

Zweig `agent-pb-anschlussdach` (von `int-integration-1216c`).

## Was neu ist
- `tools/anschlussdach_mass.py:traufdicke` misst die Traufstirn per Profilschnitt an jeder Traufecke L/R.
  Die Traufkante läuft waagrecht von der Wand zum Rundkörper. Als Hypothesen dient dieselbe Kante, senkrecht um ±0,5 m verschoben.
  Je Foto wird das beste Paar paralleler Kanten gesucht: Oberkante und Unterkante der Stirn. Ein Foto stützt das Paar nur, wenn dessen Kontrast mindestens das 1,3-Fache des Profil-Medians erreicht.
  Mindestens 3 Fotos müssen einig sein (Ober- und Unterkante je ≤ 3 cm), und ihre Blickrichtungen müssen mindestens 20 Grad gespreizt sein.
  Ergebnis: `traufprofil {L,R: oberkante_z, unterkante_z, dicke, n_fotos, je_foto, ueberstand_wand_m}` in `audit/anschlussdach.json`.
  Mit `ANSCHLUSSDACH_TRAUFDICKE=0` lässt sich die Messung für eine rote Probe abschalten.
- `bauteile.anschlussdach_spaet` legt die Unterseite an der Traufe auf die gemessene Unterkante, mindestens aber auf das Druckmindestmaß.
  Ohne gültige Messung bleibt es beim Druckmindestmaß. Der Beleg nennt dann `annahme=True` und den Grund.
- Der Überstand wird **nicht eigens gemessen**. `ueberstand_wand_m` ist abgeleitet aus |t| der Traufecke minus der halben Sehne des Schafts an der Wand. Beide Werte kommen aus Fotos.
- Test: `tools/test_anschlussdach_traufdicke.py` (im Schnelltest). Er prüft D1 mit 0,25 m und D2 mit 0,15 m Stirn in einer gedrehten Szene: Unterkante auf ±5 cm (Ist 0–3 cm), dazu den Bau. D4 ist die Nullkontrolle ohne Stirn: kein gültiger Wert, Rückfall auf das Druckmindestmaß.

## Grenzen (gemessen)
- Die Stirn lässt sich nur an der **richtigen** Traufecke messen. Die automatisch gepeilte Ecke gleitet längs bis 0,65 m (Grenze LAENGS).
  Synthetisch ergab die gepeilte Ecke R von Szene A z_E 10,80 statt 10,40, die Stirn war dort ungültig. Darum liefert der Test die Ecken als Nutzerwahl (`wahlen/anschlussdach_ecken.json`), wie im echten Ablauf.
- Szene B aus `test_anschlussdach.py` (90 Grad gedreht) mit wahren Ecken als Wahl: Die Ecken-Stufe verwirft sie, weil L nur 1 und R nur 2 stützende Fotos hat. Das ist eine bestehende Schwäche der Stützungsprüfung, nicht der Stirnmessung. D2 nutzt deshalb eine andere gedrehte Szene.
- Echtdaten Schwabentor (`kurz_20261216_004625`, Ecken aus der Klickwahl): L ist mit 2 von 8 stützenden Fotos einig, R mit 2 von 8; beide sind ungültig.
  Die Ecken selbst sind unsicher (Zufallsprobe ok=false, Restfehler 0,1 m). Gebaut wird weiter mit dem Druckmindestmaß. Das STL ist byte-gleich zu vorher (md5 `b26b14708b8b`).

## Klickseite Ecke L
- Geprüft wurden Fotos, die L frei sehen (STL-Sichtprüfung): 74 von 507 im Bild. Das Klickfoto von R (`eigen__IMG_20261106_114114`) sieht L **nicht** frei.
  Gegen L steht es 87,6 Grad zum Klickfoto von L. Die Spreizung ≥ 10 Grad zu R erfüllen daher alle 67 tauglichen Fotos.
  Entscheidend ist die Spreizung zum bisherigen Klickfoto von L (`eigen__eigen__IMG_20261123_153211_usb0`): 65 Fotos liegen bei ≥ 10 Grad.
- Auf der Seite sind 4 Fotos mit Lagebeleg (Kantenschnitt am Kandidaten), Auflösung ok und Spreizung zum Klickfoto von L ≥ 12 Grad:
  `eigen__IMG_20261106_114133` (41,5°), `IMG_20261126_163723` (38,9°), `eigen__eigen__IMG_20261123_153502_298aa66f` (33,9°), `eigen__eigen__IMG_20261123_153522_usb0` (12,6°).
- Erzeugung: `tools/py tools/ecken_klickseite.py --kandidaten /media/oem/rcdaten/tmp/anschlussdach_1213/ecken_peilung/n_L.json --ecke L --objekt <kurzkette>/repo/modelle/schwabentor-1122/objekt.json --stl <kurzkette>/repo/modelle/stl/schwabentor-1122_1-87.stl --fotoliste <4 Fotos> --kamera_bezug kurz_20261216_004625 --aus <seite.html>`
- Rückweg: Export → `tools/ecken_wahl_lesen.py export_L.json --aus …`. Danach mit der bisherigen Wahl zusammenführen: `tools/ecken_wahl_zusammen.py` → `modelle/schwabentor-1122/wahlen/anschlussdach_ecken.json` (nutzer_wahl).
