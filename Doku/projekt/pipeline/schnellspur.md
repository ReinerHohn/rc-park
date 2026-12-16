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
- **Nische-Fix dde6fc79d** (oeffnung_bauart), Basis kurz_20261216_150641: siehe Nachtrag unten.

## Versucht
- 16.12.: Erster Lauf scheiterte, weil `bauen_abnehmen.sh` rc 3 lieferte (Abnahme-Pruefung rot, in der Basis 85x so). Jetzt zaehlt die STL-Frische, rc 3 ist nur ein Hinweis.
- 16.12.: `aenderung_foto_tor` stuerzte NACH der vollen Messung beim JSON-Schreiben ab (`voxel_fein`-Tupel-Schluessel seit ASH 10.12.; auch ket138_beleg-JSON war abgeschnitten). Behoben mit `je_foto_bericht`.
- 16.12.: Ohne Schnitt an den Zwischenbau-Produkten zog ein Fenster-Fix 16 Stufen nach; mit Schnitt sind es 12.

## Offen
- Fugenkorrelation als Richter fuer Mauerwerk/Relief-Fixe.
- Unabhaengige Stufen nebeneinander (Planer/Vorziehen) fuer Fenster-Fixe.
- Nullkontrolle `--null` (Bau-Rauschen) einmal messen.
