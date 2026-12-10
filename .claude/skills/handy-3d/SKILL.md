---
name: handy-3d
description: RC-Park - die Handy-3D-Seite (three.js, Modellstaende umschaltbar + farbige Punktwolke) nach einem Lauf neu bauen, selbst ansehen und als Artifact aktualisieren. Verwenden nach lauf-auswerten, bei "3D zeigen", "Handy-3D", "Viewer neu", "zeig mir das Modell in 3D". Aufruf: "/handy-3d [lauf-name ...]".
---
Anlass (07.12.2026): Viewer wurde mehrfach von Hand gebaut; `tools/py` waehlt fuer viewer_v2_bauen.py die falsche Umgebung (gen ohne fast_simplification)
-> immer `tools/py seg ...`. Nutzerregel: Zwischenstaende als Bild + 3D-HTML zeigen, 3D-Seite vorher selbst ansehen (Memory feedback-immer-bilder-zeigen).

## 1. Staende sammeln
- Ordner: `D=/media/oem/rcdaten/tmp/viewer_<MMTT>` (neu je Tag; alte Ordner nur nach "Ja" loeschen, sonst `tools/auslagern.sh`).
- Kettenergebnis des Laufs kopieren (der naechste Lauf ueberschreibt es): `cp modelle/stl/schwabentor-1122_1-87.stl $D/<lauf>.stl`
  - VOR dem Kopieren pruefen, dass der STL aus diesem Lauf stammt (`stat -c %y` >= Laufstart, kein laufender Bau).
  - Kurzketten-STL steht im Ausgabeordner `kurz_<zeit>` (im Log genannt).
- Hoechstens 3-4 Staende: neuester Lauf zuerst (= Bezug/Start), dann Vorlauf, ggf. Bestand-Bezug.

## 2. Bauen
```
tools/py seg tools/viewer_v2_bauen.py modelle/schwabentor-1122/objekt.json $D/schwabentor_wolke.html \
  --stand "<lauf>|$D/<lauf>.stl|Kette <lauf>, Commit <kurz-hash>" --stand "<vorlauf>|$D/<vorlauf>.stl|Kette <vorlauf>" \
  --stand_start 0 \   # GANZZAHL (Index des Standes), nicht der Name
  --wolke /media/oem/scan/rc-park_daten/schwabentor-1122/wolke_anzeige/punkte_modell_schwabentor-1122.npy \
  --farben /media/oem/scan/rc-park_daten/schwabentor-1122/wolke_anzeige/punkte_farben_schwabentor-1122.npy \
  --n 250000 --dreiecke 250000 --max_mb 7 --bilder $D/kontrolle
```
Exit 0 = ok (ohne `| tail`/`| cut` pruefen: Pipe verdeckt den rc), 3 = groesser als max_mb (dann --n/--dreiecke senken). Rahmenprobe im Ausgabetext lesen: Versatz Wolke -> Modell auffaellig = melden, nicht zeigen.
Laeuft ein voller Kettenlauf: mit `nice -n 15` starten (Bau bis 2,6 GB RAM).

## 2b. STARTSTAND NUR GRUEN (Pflicht seit 08.12.2026, Nutzer: "Alles total verzogen ... das haettest du merken muessen")
- `--stand_start` zeigt den Stand, den der Nutzer ZUERST sieht. Das darf nur ein Stand sein, dessen Kurzkette/Kette weder `BESTENLISTE RUECKSCHRITT`
  noch ein Bauteil-ROT trug (`grep -E "ROT:|BESTENLISTE" <kurzkette.log>`), sonst der beste bekannte Stand (z. B. main1206d). Rote Staende nur als
  Zusatz, Name beginnt mit "ROT:" und nennt die groesste Region (Bestenliste b01).
- Vor dem Veroeffentlichen mindestens DREI Ansichten des ersten Standes selbst ansehen (Sued, Nord, West; `tools/modell_ansicht.py ... --von/--nach`), nicht nur die Kontrollbilder (Nord+Draufsicht). Besonders die Zone der groessten Bestenlisten-Region (Laufgang/Traufe z 35-38).
- Seite mit mehr als 3 Staenden vermeiden (7-10 MB -> Vereinfachung), `--max_mb 10`.

## 2c. ANSICHTS-PFLICHT (Hook ansicht_waechter, 09.12.2026)
`python3 tools/ansicht_pflicht.py $D/schwabentor_wolke.html --stl <stand1.stl,stand2.stl>` rendert 6 Ansichten je Stand UND (Pflicht `--rueckschritt <Kurzkette-neu> --vorlauf <Kurzkette-Bezug>`) je neu verschlechterter Stelle (Bestenliste +15 m, Finder rest_rueckschritt) ein Bild BEZUG | NEU (tools/rueckschritt_bilder.py) (Sued, Nord, West, Ost, Laufgang SW/NO) und schreibt das Pruefzeichen; ohne es blockiert der Hook publish/edit der 3D-Seite. Jedes Bild mit Read ansehen, im Bericht je Ansicht einen Befund (Anlass: geschlossene Umgang-Ecken uebersehen). Aendert sich die HTML, ist das Zeichen ungueltig.

## 3. Selbst ansehen (Pflicht vor dem Zeigen)
- `$D/kontrolle/*` (Nord + Draufsicht) mit Read ansehen: Modell sichtbar, Wolke deckungsgleich, kein Teil schwebt/fehlt gegenueber dem Lauf-Bild.

## 4. Veroeffentlichen
- Bestehende Seite aktualisieren, keine neue anlegen: Artifact `read` auf https://claude.ai/artifact/X1aPyZYN71M9qrPjYZkejf, dann `publish` mit
  `url` = diese Adresse und `file_path` = `$D/schwabentor_wolke.html`.
- Dem Nutzer: Link + 1 Zeile, welche Staende drin sind und welcher beim Oeffnen sichtbar ist; dazu das Kontrollbild (SendUserFile).
- Neue Adresse (nur falls die alte geloescht wurde) hier im Skill und in `.claude/UEBERGABE.md` eintragen.
