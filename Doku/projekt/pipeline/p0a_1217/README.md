# P0-A · West f03 / Tür f04 · Fotos entscheiden (17.12.2026)
Verwandt: ../west_rueckschritt_1214/README.md, ../s0a_1213/bericht.md, tools/bauteil_schleife.py (bezug_ueberlagern), tools/kurzkette.py, tools/test_bezug_aus_code_stand.py, tools/bauteil_bestand_waechter.py, tools/linien_bauteile.py (Vorsprung schlägt Loch), MM88.
Zweig `p0a-f03-f04-foto-1217` (ab origin/int-integration-1217s). Nutzerentscheid 17.12.: bei beiden entscheiden die Fotos, nicht der Bestand und nicht der aktuelle Bau.

## Ursache der roten Zeile f03 in der Kurzkette (Klasse, behoben)
Die Kurzkette `kurz_20261217_081022` kopierte `modelle/<ziel>/` samt `bestand/` aus dem eingefrorenen Stand `stand_20261212_102242`. Der Nutzerentscheid vom 14.12. (37011fca7) war darin nicht enthalten. Er hatte das f03-Phantom gestrichen und f04 auf 0,548 gesetzt. Deshalb meldete die Kurzkette das gestrichene Phantom weiter als „fehlt gegenüber Bestand“ (Merge-Sperre). Der Bezug der Kopie war 1c8708f9, der des Code-Stands 02162baf.
Fix: `bauteil_schleife.bezug_ueberlagern` ersetzt in Kurzkette und Teilbau `bestand.json` und `bauteile.json` der Kopie durch die Fassung des Code-Stands und meldet das im Log mit `BESTAND-BEZUG`. Die Zonenliste der Kurzkette kommt ebenfalls aus dem Code-Stand (`BEZUG_CODE`). Test `tools/test_bezug_aus_code_stand.py`: vor dem Fix 3 rote Prüfungen, nach dem Fix grün. Er ist im Schnelltest eingetragen.
Beweis am alten Lauf: Der Bauteil-Wächter lief auf `kurz_20261217_081022/audit` mit dem Code-Bezug. Er meldet nicht mehr „fehlt … MASS GEAENDERT“, sondern `fenster f03 (West, u +0.89, z 34.69, 0.44 x 1.10 m) PHANTOM WIEDER GEBAUT`. Das ist der echte Befund (TOR186).

## f03 West z 34,3 · Fotos einig: Vorsprung, kein Fenster
![f03](f03.jpg)
Spalten: Foto | Bestand-STL 25.11 | Kette `kurz_20261217_081022`. Rot ist der Bestand-Kasten, grün der Kettenkasten.
Drei Fotos aus drei Quellen (od_03, ov_0038, IMG_153445) zeigen einen dunklen, vorstehenden Körper mit Schlagschatten auf der hellen Wand. Ein Fenster gibt es dort nicht. Auf derselben Höhe bei z ≈ 34,3 stehen an Nord und Süd die Balkenköpfe, die die Kette dort bereits per Parallaxe als Vorsprung baut (`fenster_widerlegt`). Das Bestand-STL hat an dieser Stelle praktisch nichts. Die Kette schneidet ein Loch und hat damit das falsche Vorzeichen.
Urteil: Keine der beiden Varianten passt zu den Fotos. Der Bestand-Eintrag ist ein Phantom und seit 14.12. gestrichen, was jetzt auch in der Kurzkette wirkt. Das Kettenloch ist ein Formfehler.
Warum die Kette das Loch baut: `linien_auto.json` f03 verwirft den Kopf-Haufen u 0,93 z 34,63 mit dem Grund „Haufen im Loch ohne Tiefenmessung und ohne Mehrfoto-Parallaxe-Beleg – weder Kopf noch Widerlegung des Lochs“. Das Loch selbst hat nur eine ANNAHME-Tiefe und bleibt trotzdem gebaut.
Vorschlag, nicht umgesetzt: Nach der Regel „Fotos uneinig → nicht bauen“ sollte die Kette ein Annahme-Loch mit unbelegtem Vorsprung-Haufen gar nicht bauen (nicht_gebaut + Fotoauftrag) statt es als Loch zu schneiden. Damit kehrt sich die Gegenprobe in `test_linien_kopf_statt_loch.py` um („unbelegter Haufen widerlegt nichts“). Das ist eine Generatoränderung und braucht deshalb Kurzkette und Abnahme. Fotoauftrag: Westseite z ≈ 34 schräg von Süd-West und Nord-West (Parallaxe des Kopfes). Mindestens 2 Standpunkte mit deutlich verschiedenem Blickwinkel, Kopf und Wand darunter im Bild.

## f04 Tür · Fotos: Kette schlechter, kein Messgerät-Artefakt
![f04](f04.jpg)
![f04 Kanten](f04_kanten.jpg)
Gepaarte Messung mit demselben Code, denselben 8 Fotos und derselben Zone (`bestand_tor --nur_zonen fenster_tuer_f04 --teilbau`, Job p0a-f04b):
- Bestand-STL 25.11: F1 0,710 (gespeichert 0,727, d −0,017, „gleich“). Das Messgerät ist stabil.
- Kette 17.12: F1 0,542. Im vereinigten Bereich 0,727 → 0,621, also auch dort ein Rückschritt. Die Zonengrenze ist nicht die Ursache.
- Präzision im vereinigten Bereich 0,79 → 0,57, Recall 0,71 → 0,68. Die Kette zeichnet Kanten, die im Foto fehlen.
Bild (gelb = Modellkanten auf dem Foto): Der Bestand trifft den Umriss des Türblatts. Die Kette setzt einen rechteckigen Rahmen, der rechts in die weiße Wand ragt und oben über dem Gewände endet. Dazu kommen Laibungslinien und ein Öffnungsrechteck, das nach +u verschoben ist. Den gebogenen Sturz und die Ohren haben beide nicht (TOR75).
Lage: Die Kette liegt näher an der Wolke (0,08 m gegenüber 0,28 m). Die Wolke ist nur Lage-Veto und entscheidet die Form nicht.
Urteil: Die Fotos sprechen gegen den Bestand-Reset vom 14.12. (0,727 → 0,548). Er hat einen Formfehler der Kette zum Bezug gemacht. Empfehlung (Nutzerfreigabe nötig): Zone `fenster_tuer_f04`/`_f04_3` wieder auf `bestand.vor_ersetzen_2026-12-14_170706.json` (0,727) setzen, Beleg in dieser Datei. Danach die Tür per `bauteil-runde` aus Fotokanten bauen: Öffnungslage u, Gewände-Umriss, Sturzbogen.
Achtung: Mit dem Bezug-Fix urteilt die Kurzkette jetzt wie der volle Lauf gegen 0,548. Bleibt der Reset stehen, ist f04 grün, obwohl die Fotos dagegen sprechen.
