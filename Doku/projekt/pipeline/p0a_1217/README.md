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

## Teil 2 · Umsetzung (17.12.2026, Zweig `p0a-b-f03-f04-umsetzung-1217`)
Nutzerentscheide 17.12. (A) und (B), beide ausdrücklich bestätigt.

### (A) Bestand Tür f04 zurück auf 0,727
`tools/bestand_ersetzen.py` hat einen neuen Modus `zurueck`. Er holt Zonen unverändert aus einer Sicherung `*.vor_ersetzen_*.json` zurück, ohne neue Messung. Kasten und Fotosatz müssen in Sicherung und Bestand gleich sein.
Wie bei den anderen Modi gibt es eine Sicherung, einen Eintrag in `historie` und die Selbstprüfung „alles andere bytegleich“. Test: `tools/test_bestand_ersetzen.py` Teil 4.
Angewandt auf `fenster_tuer_f04` und `fenster_tuer_f04_3`: F1 0,548 → 0,7272, Werte aus `bestand.vor_ersetzen_2026-12-14_170706.json`. Beleg: diese Datei mit f04.jpg und f04_kanten.jpg. Der Stand davor ist gesichert in `bestand.vor_ersetzen_2026-12-17_112522.json`.

### (B) Annahme-Loch mit unbelegtem Vorsprung-Haufen wird nicht gebaut
Klasse MM90: Ein Loch hat nur ANNAHME-Tiefe, und in ihm liegt ein Vorsprung-Haufen ohne Mehrfoto-Parallaxe-Beleg. Ohne Beleg heißt: Die Parallaxe ist nicht messbar, unsicher (d − 2σ < Druckmaß) oder uneinig mit dem Umriss.
Das gilt jetzt als „Fotos uneinig“. `linien_bauteile.balkenkoepfe` schreibt das Loch nach `linien_auto.json fassaden.<fid>.fenster_nicht_gebaut`, mit Grund und dem Fotoauftrag „OFFEN: Fotoauftrag … aus >=2 Standpunkten mit deutlich verschiedenem Blickwinkel“.
`fassaden_kette.fenster_fuer_bau` baut diese Löcher nicht, sie stehen in `fenster_bau.json fenster_nicht_gebaut`. `foto_auftrag.py` nimmt sie in die Fotoauftragsliste der Kette auf (`wuensche_nicht_gebaut`).
Weiter gebaut wird das Loch in zwei Fällen: Die Parallaxe des Haufens ist GEMESSEN flach, oder im Loch liegt kein Haufen.
Test `tools/test_linien_kopf_statt_loch.py`: vor dem Fix rot (4 Fehler), danach grün. Die Gegenprobe vom 05.12. („unbelegter Haufen widerlegt nichts“) ist für diese Klasse umgekehrt, die Begründung steht im Docstring.
Wirkung auf vier echte Läufe, nachgerechnet aus deren `linien_auto.json`/`fenster_bau.json` (kurz_20261216_182027, _200237, _205319 und kurz_20261217_081022): Jedes Mal fällt genau ein Loch weg, nämlich f03 u 0,67..1,10, z 34,14–35,24. Sonst ändert sich nichts.

### f04 Tür · Ursache in der Kette (nicht gebaut, Vorschlag)
![Wandbild f04](f04_wandbild_kurz0817.jpg)
Das Wandbild der Facette f04 endet bei u ≈ 0,80, weil der Treppenturm rund ist. Die Tür reicht darüber hinaus.
`loch_gewaende` misst die rechte Kante aus den Fotos bei u 1,06 (9/12 Fotos), und zwar **0,13 m hinter der Ebene** (`seite_fotos.rechts.tiefe_kante −0,13`). In der Ebene gemessen streuen die Einzelwerte von 1,07 bis 1,22.
Kein Baustein liest `tiefe_kante`. Loch und Gewändeplatte (−0,08..1,25) werden darum eben in der Facette gebaut und stehen rechts bis 0,13 m vor der echten Wand. Deshalb landet der Rahmen in den Schrägfotos in der weißen Wand.
Die Außenkante oben ist zweigipflig: 2,56–2,59 aus 4 Fotos und 2,65–2,73 aus 5 Fotos. Das sind Sturzbogen und Ohren (TOR75). Gebaut wird ein Rechteck auf 2,72.
Vorschlag:
1. Loch und Gewände auf die gemessene Kantentiefe legen: w je Seite aus `tiefe_kante`, dazwischen dem Turmbogen folgend.
2. Eine zweigipflige Außenkante gilt als „Fotos uneinig“. Die Seiten kommen auf die untere Gruppe, der Sturzbogen nur aus Fotokanten.
Erfolgsmaß: gepaartes Foto-F1 der Zone ≥ 0,727. Nicht umgesetzt, weil das ein Generatorbau mit Kurzkette ist. Eingetragen in `masstabelle.json beobachtungen_offen` (`tuer-f04-flach-auf-rundem-turm-1217`).

## Teil 3 · Tür f04: Kettenfehler behoben (17.12.2026, Zweig `p0a-f04-kantentiefe-1217`)
![Foto | vorher | nachher](f04_teil3_foto_modell.jpg)
Spalten: Foto | Kette `kurz_20261217_102929` (vorher) | Nachbau mit Fix. Gelb sind die Modellkanten auf dem Foto, rot ist der Zonenkasten.

**Ursache (Fotos klären den Widerspruch).** `loch_gewaende.seite_aus_fotos` suchte die Gewände-**Außen**kante in der Sweep-Tiefe der **Loch**kante (`vs + dw`). Bei Seiten mit gemessener Laibung mischt dieser Sweep zwei Ebenen: Fotos, die die Laibung sehen, liegen bei −t. Das `dw` ist dann die Tiefe der Lochkante und nicht die der Gewände-Vorderfläche. Bei f04 lag es rechts bei −0,13 und oben bei +0,29.
In dieser falschen Ebene entstand rechts eine Phantom-Kante bei 1,245, also zwischen der Fase 1,19 und der echten Außenkante 1,35. Oben wurde die Kante zweigipflig (2,59/2,72).
`portal_profil` trianguliert dieselben Kanten in (u, w): rechts 1,182 bei w +0,03 und 1,342 bei w −0,00 (15–16 Fotos, 5–6 Standpunkte), links −0,012 bei w +0,04. Das Portal ist also **eben bei w ≈ 0**. Die „−0,13 m hinter der Ebene“ ist die Laibungsmischung und keine Wandtiefe.
Vorschlag (1) aus Teil 2 („Loch + Gewände auf tiefe_kante legen“) hätte gegen diese Fotokanten gebaut und ist darum nicht umgesetzt.

**Fix (generisch, `tools/loch_gewaende.py`).**
- `aussen_ebene()`: Die Außenkante liegt auf der Wandfläche `vs + w_kante`. Die Sweep-Tiefe gilt nur, wenn der Sweep keine Laibung mischte (t ≤ 0). Das ist der Fall, wenn die ganze Wand hinter der Sehne liegt, wie in Test Teil Q. `AUSSEN_IN_LOCHEBENE=True` stellt den alten Stand her (ROT-Probe).
- `zweigipflig_waehlen()`/`_gruppen()`: Bilden die Einzelfotos zwei Gruppen mit je ≥ `SEITE_MIN_FOTOS` (Abstand > 2 × `SEITE_TOL`), gilt das als „Fotos uneinig“. Die Regel `AUSSEN_ZWEIGIPFLIG` entscheidet dann: Standard `innen` (bis dorthin zeigen alle Fotos Gewände, nichts erfunden), alternativ `aussen` oder `dicht` (alter Stand). Neue Zahlen gibt es keine, nur `SEITE_TOL`/`SEITE_MIN_FOTOS`.
- Auf der Wandfläche ist f04 oben **einig**: 2,776 aus 10/10 Fotos. Die Zweigipfligkeit oben war ein Artefakt der falschen Ebene. Rechts bleiben zwei echte Profilkanten: 1,19 aus 4 Fotos und 1,35 aus 5 Fotos.
Test `tools/test_loch_gewaende_tuer.py` Teil R. Mit dem alten Modul ist er rot (`aussen_ebene` fehlt), die ROT-Proben laufen mit den alten Schaltern.

**Gepaarte Messung.** Offline nachgerechnet wurde der Kettenabschnitt `bauplan_loch_gewaende … portal_profil` plus Generator auf einer Kopie von `kurz_20261217_102929`, mit `seg.sh`/`lg_lauf.py`. Der Nachbau mit altem Code ist bytegleich zum Zweig-Stand (md5 7d5fe6c0).
Zone `fenster_tuer_f04` mit `bestand_tor --nur_zonen … --teilbau`, je Foto über `je_foto.py`, gleiche 7 Fotos:
- vorher: 0,545
- nur Vorschlag (2) in der alten Ebene: 0,571, weiter RÜCKSCHRITT
- Fix (Ebene + Gruppenregel): **0,722**. Der Bestand liegt auf denselben 7 Fotos bei 0,719, Urteil „gleich“ (auf 8 Fotos ist der Bestand 0,727).
Je Foto: 114112 0,39 → 0,94, 153336 0,55 → 0,83, 153337 0,59 → 0,80, 114122 0,61 → 0,74, 153335 0,60 → 0,68, vf_016 0,55 → 0,61. Schlechter wird vf_000 (0,52 → 0,45).
Die Regeln `innen` und `aussen` geben dasselbe STL.
**Wirkweg (ehrlich):** Mit dem korrigierten Umriss findet `portal_profil` keine Fasenkante mehr im Suchband („Fasenkante in der Vorderseite fehlt“). Darum ersetzt das ebene Profil-Portal die Zylinder-Tür nicht mehr, und gebaut wird `zylinder_tuer_spaet` (Tür im Rundkörper, `zylinder_oeffnung_mass`, 12 Fotos, Gewände bis z 2,73).
Der Gewinn kommt also aus der Tür, die dem Turmbogen folgt (Vorschlag 1 im Sinn), und nicht aus einer neuen Bauart. Die Wahl Profil-Portal oder Zylinder-Tür hängt weiter am Suchband von `portal_profil`.
Offen: Das sollte per Messung entschieden werden (beide bauen, Foto-F1 der Zone gepaart), nicht per Zufall der Bandgrenze.
Grenzen:
- Foto 113426 (schräg von links) ist im Nachbau nicht beurteilbar („kein Teil sichtbar ≥ 200 px“). Es fehlt im Mittel, vorher hatte es 0,57.
- Nur f04 ändert sich: Diff der Fensterliste alt/neu betrifft nur `f04` #3.
- BAUWEISE 64/66 vorher und nachher (`bauweise_bilanz --ohne_vergleich` auf beiden Bauten).
