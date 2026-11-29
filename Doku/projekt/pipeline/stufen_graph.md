# Stufen-Graph der Gesamtkette, Parallelgruppen, Bau-Cache, Laufzeit (Unterast)  ← [pipeline](../pipeline.md) ← [PROJEKT.md](../../../PROJEKT.md)
> Maschinenlesbar: [stufen_graph.json](stufen_graph.json). Werkzeuge: `tools/stufen_parallel.py` (Gruppen + Graph von Hand), `tools/datei_spur.py` (strace-Spur),
> `tools/stufen_graph.py` (Graph aus der Spur), `tools/bau_cache.py` (Bau nur bei geaenderten Eingaben), `tools/lauf_bitgleich.py` (zwei Laeufe vergleichen),
> `tools/laufzeit_bericht.py`, `tools/auslastung_messen.py`. Format: Datum · Was → ✓/✗/⏳ · Ergebnis · Lehre.

## Gilt
- Messung 28.11. (Laeufe kette-schwabentor-integ-1128a..d, 164 min Rechenzeit): ~2 % GPU, sonst CPU, meist einfaedig (1-8 von 28 Threads). Groesste Posten: Bauen 28,9 min in 12 Bauten, bestand_tor 14,6, fassaden_kette 11,7, konvergenz 11,5, wolke_vereinigen 9,7, ebenen_bauplan 8,5.
- Die Kette ist ueberwiegend eine echte Datenkette (jede Stufe liest die Datei der vorigen, Bauten schreiben das STL fuer fast alle Folgestufen). Parallel nur Stufen mit disjunkten Ausgaben und ohne Lesen einer Ausgabe der anderen (Regel: nie zwei Laeufe mit gleicher Zwischendatei).
- Jede Parallelgruppe und der Bau-Cache stehen hinter einem Schalter, Standard AUS, bis ein Bitgleich-Lauf (`tools/lauf_bitgleich.py`, gleiche Ausgabedateien per sha1, gleiche Stufenfolge im Bericht) sie belegt.
- Gruppen (Stand 28.11.): `tor` = bestand_tor + konvergenz (ANNAHME Ersparnis ~11 min); `ende` = malplan + bestand_tor + konvergenz (greift praktisch nie); `mono` = mono_<wand> mit Breite nach VRAM-Buchung (je Wand 3500 MiB Obergrenze -> 2 gleichzeitig nur mit Kettenbuchung RCPARK_GPU_MB >= 7000; ANNAHME Ersparnis ~2,5 min).
- 12 Bauten in 1128a..d: a/b/c brachen ab und begannen von vorn -> `bauen` + `bauen_mit_fotodach` je dreimal; b und c wiederholten (ANNAHME: gleiche Eingaben) 4 Bauten = ~11 min. Innerhalb EINES Laufs hat jeder Bau neue Eingaben (Dreieckszahlen verschieden) - der Bau-Cache spart dort nichts, nur bei Wiederholung/Neustart/Probelauf.
- Bau-Cache (`RCPARK_BAU_CACHE=1`, `tools/bauen_abnehmen.sh` statt `eval "$GEN"`): Schluessel = jede Datei, die der Generator samt Importen, Kindprozessen und C-Bibliotheken liest/prueft/sucht/listet (strace -f), + Befehl + Umgebung (ohne fluechtige). Treffer -> Ausgaben zurueck (neue mtime), Pruefstand/Tore/bau_wirkung unveraendert. Ein Hand-Schluessel (objekt.json + masstabelle + Generator) waere zu schmal: der Generator liest ~20 audit-JSONs, Relief, bauteile.py, dach_bauen.py ...

## Versucht
- 28.11. · Parallelgruppe Endstufen (malplan + bestand_tor + konvergenz) → ⏳ gebaut, Bitgleichheit offen · greift in vollen Laeufen nie (bestand_tor ueberholt stufigkeit_tor/bestand_diff); Nachtrag Gruppe `tor` · Lehre: Gruppe nur an der Stelle, an der keine Zwischenstufe ueberholt wird.
- 28.11. · Abhaengigkeitsgraph von Hand fuer alle ~150 `lauf()`-Aufrufe → ✗ abgebrochen · Werkzeuge aendern Dateien in place (fenster_auto.json, objekt.json), Ordner-Globs, Kindprozesse - von Hand nicht verlaesslich. Ersatz: Datei-Spur je Stufe (`RCPARK_STUFEN_SPUR=1`) -> `tools/stufen_graph.py` (RAW/WAW/WAR/BERICHT, Ideal-Wandzeit, Gruppen aufeinanderfolgender unabhaengiger Stufen).
- 28.11. · Gruppe `mono` (gesamtkette.mono_waende, Breite nach Budget in stufen_parallel.ausfuehren) → ⏳ Mini-Test gruen (gleiche FK/Dateien/Stufenfolge aus/an/Budget zu klein), echter Lauf offen.
- 28.11. · Bau-Cache per strace-Spur → ⏳ Mini-Test gruen (Treffer; Inhalt, Kindprozess-Datei, Import, neue vorher fehlende Datei, neue Datei im gelisteten Ordner, Umgebung -> neu; rc != 0 / Lesen+Ueberschreiben -> kein Eintrag), echter Generator offen (Spur-Kosten, Trefferquote).

## Offen
- Phase 2 (Maschine frei, Probelauf-Arbeitskopie): (1) Lauf ohne Schalter mit `RCPARK_STUFEN_SPUR=1` -> `tools/stufen_graph.py <daten>/stufen_spur.jsonl` = echter Graph + Kandidaten; (2) Lauf mit `RCPARK_STUFEN_PARALLEL=1` + Buchung 7000 MiB -> `tools/lauf_bitgleich.py --ordner ... --bericht ...`; (3) zweimal derselbe Bau mit `RCPARK_BAU_CACHE=1` -> Treffer + gleiches STL + Zeit (Spur-Aufschlag messen).
- Kandidaten aus dem Code (ungeprueft, Liste in stufen_graph.json): Dachfoto-Stufen (traufe/dachflaeche/laterne, 273 s), ortsteine/umgang/uhren, draehte neben neben_details.
- Groesster ungenutzter Hebel: STUFEN-Cache nach Neustart (c und d rechneten bauplan_oeffnungen_aussen 243+214 s und bauplan_ebenen 268+242 s doppelt, a/b/c je wolken_vereinen ~5 min) - derselbe Spur-Schluessel wie beim Bau-Cache je Stufe.
- `bauen` und `bauen_mit_fotodach` laufen mit voller Abnahme (nicht ueber `bauen()` mit Zwischenbau) - ~30 s je Bau; Umstellung aendert Zwischenstaende in audit/ (Pruefstand-Ausgaben), daher erst nach Spur.
- Restrisiko der Spur: Python-Code der Kette ZWISCHEN den Stufen (json.dump in gesamtkette.py) ist nicht in der Spur -> jede neue Gruppe braucht den Bitgleich-Lauf.
