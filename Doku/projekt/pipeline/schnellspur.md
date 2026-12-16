# Schnellspur: Vorpruefung eines einzelnen Fixes (P-O, 16.12.2026)

Herkunft: Entscheidung 12.12.2026 "innere Schnellschleife je Bauteil + seltene volle Kette" (Memory project-schnellschleife-12-12).
Werkzeug: `tools/schnellspur.py`, Test `tools/test_schnellspur.py` (im Schnelltest).
**Keine Abnahme.** Die Schnellspur ersetzt weder Kurzkette noch vollen Lauf.

## Gilt
- Aufruf als Job (Skill langer-job):
  `JOB_GPU_MB=2500 JOB_RAM_MB=4300 tools/job_start.sh <name> <log> /media/oem/scan/venv-seg/bin/python -u -I tools/schnellspur.py lauf <zweig|commit> --basis <kurz_dir> [--zone auto|f00|fenster_f00]`.
- Trockenlauf ohne Rechnen: `schnellspur.py plan <zweig> --basis <kurz_dir>`. Er zeigt Stufen, Bau und was NICHT GEPRUEFT wird.
- Basis = ein FERTIGER Kurzlauf (mit `kurzkette_ergebnis.json` und `daten/stufen_befehle.jsonl`). Der Fix darf nicht schon im Basis-Commit enthalten sein, sonst wird verweigert.
- Code = tools/ des Basis-Commits plus der Patch des Fixes (`git diff merge-base..zweig`). Damit ist der Vergleich gepaart: alt = Basis, neu = Basis + nur der Fix.
- Stufen: Die Stufen mit geaendertem direktem Werkzeug laufen. Dazu kommen transitiv ihre Leser und Mitschreiber (Datei-Spur `stufen_spur.jsonl`).
  Ausgaben der Zwischenbauten (STL, elemente.json) tragen die Folge nicht weiter. Danach kommt genau ein Bau.
- Richter: `tools/aenderung_foto_tor.py --kasten`, mit dem Messgeraet aus dem aktuellen Repo. Es laufen nur Kameras, die auf den Zonenkasten blicken.
  Zone `auto` = Kasten der geaenderten Geometrie.
- Urteil: `besser`, `gleich`, `schlechter` oder `unvergleichbar` (rc 0/0/5/3). Bilder Foto|alt|neu liegen in `<aus>/vergleich/bilder/rNN.jpg`.
  Ausgabe unter `/media/oem/rcdaten/rc-park_schnellspur/<ziel>/spur_*`.

## Was sie NICHT prueft (steht auch in jedem Ergebnis)
- Wechselwirkung mit anderen Fixes und Zweigen.
- Die Abnahme-Tore Bestand-Tor, Bestenliste, Handvergleich, Bauweise-Bilanz und Finder-Liste.
- Stufen der Gruppe fassaden (z. B. `fassaden_kette` main) und alles, was nur der volle Lauf rechnet.
- Zwischenbauten: Leser des Zwischen-STL lesen das STL der Basis.
- Hilfsmodule, die eine Stufe nur importiert.
- Einen Messgeraetwechsel und Fotos ausserhalb der Zone.

## Messungen 16.12.2026 (parallel lief Kurzkette int1216j, Last ~7)
- **Mauerwerk-Fix a0581cb7a** (relief_einsatz/fassaden_kette), Basis kurz_20261216_161602:
  - 0 Stufen; Kopie 13-44 s; Bau 120-135 s; Vergleich 675 s mit 210 Kameras (der Fix aendert alle Waende, Kasten = ganzer Turm). Gesamt 14,2 min.
  - Ergebnis: 8 Regionen schlechter (groesste 23,8 m und 13,8 m Kante), 5 besser (groesste 145 m).
  - Das Bild r01 zeigt: Das neue Steinraster erzeugt Modellkanten an Fugen, die das Foto bei dieser Aufloesung nicht zeigt. Fuer Mauerwerk ist der Kantenrichter das falsche Messgeraet (Fugenkorrelation fehlt in der Schnellspur).
  - `fassaden_kette.fotostufe` (Teil des Fixes) war NICHT GEPRUEFT (Gruppe fassaden).
  - ACHTUNG: Der Kasten dieses Laufs kam noch aus der fehlerhaften Zone-auto (siehe Versucht). Nachmessung mit dem echten Abstand: Aenderung x -8,4..3,9, z bis 17,8 m.
- **Nische-Fix dde6fc79d** (oeffnung_bauart), Basis kurz_20261216_150641 (Commit = Elternteil des Fixes, der Lauf, in dem der Fehler gesehen wurde):
  - Lauf 1 (ohne In-Place-Regel): 12 Stufen 719 s + Bau 122 s, Kopie 15 s, Vergleich 509 s (210 Kameras, falscher Kasten). Gesamt 22,8 min.
  - Urteil 'gleich', 0 von 204 Fotos sahen eine Aenderung.
  - Ursache: Die Nische f00 rechts blieb bei 1,279..2,639. `oeffnung_bauart` lief auf der fenster_auto.json NACH dem Basislauf, die schon fehlerhaft war; `nischen_fenster` lief nicht neu.
  - Behoben durch die In-Place-Regel. Damit laufen 17 Stufen.
  - Teuerste Stufen: uhren_variante 337 s, rund_umriss 109 s, linien 75 s, portal_profil 61 s.
  - Lauf 2 (mit In-Place-Regel, parallel liefen 2 schwere Jobs anderer Agenten): 17 Stufen + Bau 875 s (Bau 153 s), Kopie 14 s, Kasten 21 s, Vergleich 576 s (210 Kameras). Gesamt 24,8 min.
  - Die Nische f00 rechts ist jetzt 1,279..3,399, wie im Fix verlangt.
  - Urteil 'schlechter': 1 Region schlechter (z 23,65 m, 8 Fotos gegen 3, 0,99 m, innere Fensterkante), 3 Regionen besser (groesste z 25,6 m, 9 Fotos gegen 4, 1,76 m: Nischenbogen).
  - Das Bild r01 zeigt den Nischenbogen im neuen Modell so wie im Foto. Rot sind nur kurze Stuecke an der inneren Fensterlaibung.
## Warum nicht unter 10 min (Messung, nicht Schaetzung)
- Der Vergleich dauert 9,5-11 min, weil die Aenderung jedes Mal ueber den halben bis ganzen Turm streut und so alle 210 Kameras auf den Kasten blicken (Kastenmitte im Bild).
  Je Kamera werden 2 STLs gerendert, das kostet etwa 2,7 s.
- Ein Fenster-Fix zieht ueber die In-Place-Kette von fenster_auto.json 17 Stufen nach, die nacheinander etwa 12 min brauchen. uhren_variante allein braucht 5,6 min.
- Ein Generator-Fix allein (0 Stufen) braucht bis zum Vergleich 2,5 min: Kopie 15-45 s plus Bau 2-2,5 min.
- Hebel (offen): Kamerazahl deckeln (`--kameras`, Rauschen dann neu messen), unabhaengige Stufen nebeneinander (vorziehen), uhren_variante nur bei Uhr-Bezug.

## Versucht
- 16.12.: Erster Lauf scheiterte, weil `bauen_abnehmen.sh` rc 3 lieferte (Abnahme-Pruefung rot, in der Basis 85x so). Jetzt zaehlt die STL-Frische, rc 3 ist nur ein Hinweis.
- 16.12.: `aenderung_foto_tor` stuerzte NACH der vollen Messung beim JSON-Schreiben ab (`voxel_fein`-Tupel-Schluessel seit ASH 10.12.; auch ket138_beleg-JSON war abgeschnitten). Behoben mit `je_foto_bericht`.
- 16.12.: Ohne Schnitt an den Zwischenbau-Produkten zog ein Fenster-Fix 16 Stufen nach; mit Schnitt sind es 12.
- 16.12.: Zone 'auto' mass den Abstand zwischen Stichproben beider STLs. Bei 15 cm Stichprobenabstand galt so der ganze Turm als geaendert (210 Kameras).
  Jetzt: Kandidaten-Dreiecke (nur in einem STL) und echter Oberflaechenabstand (`trimesh closest_point`, braucht rtree = venv-seg). Messung: Nische 18,9 s, Mauerwerk 26,9 s.
- 16.12.: In-Place-Kette. Eine direkte Stufe mit `lesen_vor_schreiben` (Spur) braucht ihre Datei aus dem Eingangsstand, und die frueheren spielbaren In-Place-Schreiber laufen mit (Fixpunkt).
  Ohne das prueft die Schnellspur einen Fix gegen eine Datei, in der der Fehler schon steckt.

## Offen
- Fugenkorrelation als Richter fuer Mauerwerk/Relief-Fixe.
- Unabhaengige Stufen nebeneinander (Planer/Vorziehen) fuer Fenster-Fixe.
- Nullkontrolle `--null` (Bau-Rauschen) einmal messen.
