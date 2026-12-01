# Ablaufplaner der Kette (Arbeitspakete + Abhaengigkeiten + Dauer)

> Nutzer 30.11.2026: "alles in einzelne Arbeitspakete aufgliedern, Abhaengigkeiten reinschreiben, und ueber diese Abhaengigkeiten und Dauer kann man so ein
> Spiel spielen, optimieren. Viele kleine Tasks ohne Abhaengigkeiten schickt man zack raus. Wenn sie Abhaengigkeiten haben, muss man so planen, dass man
> immer die Luecken am optimalsten fuellt. Das muss ein Agent machen."

## Ziel
`tools/gesamtkette.py` laeuft nicht mehr als lineares Skript, sondern als **Graph von Arbeitspaketen**, den ein Planer unter den Betriebsmitteln
(16 P-Kerne, 12 E-Kerne, 1 GPU mit <= 6500 MiB buchbar, RAM ~13 GB buchbar) so ausfuehrt, dass CPU und GPU gleichzeitig beschaeftigt sind.
Ergebnis muss bitgleich zum linearen Lauf sein (`tools/lauf_bitgleich.py`).

## Arbeitspaket (Datenform)
`{id, befehl, liest[], schreibt[], dauer_s (gelernt), kerne, gpu_mb, ram_mb, steuert_bau (bool), wichtig_fuer_ergebnis (bool)}`
- **liest/schreibt** aus der Datei-Spur (`RCPARK_STUFEN_SPUR=1` -> `tools/stufen_graph.py`), nie von Hand (28.11. abgebrochen: Werkzeuge aendern Dateien in place).
- **dauer_s/kerne/gpu_mb/ram_mb** gelernt aus `audit/laufzeit.json` + Auslastungsproben der letzten Laeufe (Median), neue Pakete mit Schaetzung + Kennzeichnung.
- **steuert_bau**: Ergebnis entscheidet ueber einen spaeteren Bau (z. B. Uhrwahl) -> muss vor diesem Bau fertig sein. Reine Tore/Hinweise -> duerfen
  auf einem STL-Schnappschuss nebenher laufen (Fliessband CPU-Bau / GPU-Messung, Nutzeridee 30.11.).

## Planer (das "Spiel")
1. Prioritaet = Laenge des restlichen kritischen Pfads (laengste Kette ab diesem Paket); Gleichstand -> mehr Nachfolger zuerst.
2. Listenplanung: sobald ein Paket bereit ist und seine Betriebsmittel frei sind, starten; Luecken mit kleinen unabhaengigen Paketen fuellen
   (CPU-Paket neben GPU-Paket bevorzugt).
3. Vor dem echten Lauf **Simulation** (vorhandener Baustein `tools/kette_grenze.py`: kritischer Pfad, Schranke, Listenplan): Plan-Wandzeit vs. linear vs. Schranke.
4. Ausfuehrung: vorhandener Baustein `tools/jobplan.py` (deps, GPU-Regel, RAM-Reserve, Zustand nach Absturz) bzw. `tools/stufen_parallel.py`.
5. Nach dem Lauf: gemessene Dauern zuruecklernen, Abstand Plan <-> Ist melden (`kette_grenze.py` Urteil "MAXIMAL BESCHLEUNIGT" / "es fehlen X min").

## Grenzen / Risiken (aus stufen_graph.md)
- Python-Code der Kette ZWISCHEN den Stufen (json.dump, notiz) sieht die Spur nicht -> jedes Paket muss seinen Zwischencode selbst tragen; Bitgleich-Lauf je Umbau.
- Zwei Pakete mit gleicher Zwischendatei nie gleichzeitig (CLAUDE.md).
- Mess-Zwischenstaende nur mit Frische-Pruefung (Befund UH1).

## Verlauf
- 30.11. · Spezifikation nach Nutzerwunsch; Bausteine vorhanden (kette_grenze Simulation, jobplan Ausfuehrung, stufen_parallel Gruppen, Datei-Spur) → ⏳ Agent nach Spur-Lauf
- 30.11. · Phase 1 Simulation `tools/ablaufplaner.py` (Pakete aus Bericht/laufzeit.json + Auslastung + stufen_bedarf.json; Abhaengigkeit Spur > Code-Gruppe stufen_parallel.GRAPH > ANNAHME Kandidat stufen_graph.json > ANNAHME linear; Listenplanung kritischer Restpfad, 28 Kerne / 6500 MiB / 13000 MiB, Zwischendatei-Sperre; Schranke aus kette_grenze; Test `tools/test_ablaufplaner.py` mit roten Proben + 4 Mutanten rot) → ✓ gebaut, ⏳ Phase 2 · Lauf 1130b (ohne Spur): `PLANER: linear 188.8 min, Plan 183.9 min, Schranke 45.4 min, Gewinn 4.9 min (davon sicher belegt: 0.0 min, ANNAHME: 4.9 min)` - sicher 0, weil mono 2 x 3500 > 6500 MiB und tor (bestand_tor/konvergenz) in 1130b nicht direkt aufeinander folgt; 96 von 123 Stufen ANNAHME linear · Lehre: ohne Datei-Spur bringt der Planer nichts Belegtes; Schranke 45 min (RAM-Flaeche bindend) zeigt den Rahmen erst mit Spur.
- 01.12. · Planer mit Spur spurA (124 Stufen, alle mit Spur; bedingter Lesezugriff konvergenz <- neben_details.json aus `stufen_graph.json` 'bedingt_liest'; sicher = nur gemessener Bedarf, 38 ANNAHME-Pakete laufen allein) → ✓ `PLANER: linear 132.1 min, Plan 111.3 min, Schranke 97.8 min, Gewinn 20.7 min (davon sicher belegt: 9.7 min, ANNAHME: 11.0 min)`; steuert_bau aus der Spur (RAW transitiv bis zur Stufe, die modelle/stl/*.stl schreibt): bestand_tor/endmodell_tor/konvergenz NEIN, fassaden_kette/bauplan_dachflaeche_foto/bauplan_uhren_variante JA · FLIESSBAND `tools/fliessband.py` + `gesamtkette.fliessband_start` (Schalter `RCPARK_FLIESSBAND=1`, Standard aus): endmodell_tor ab vor neben_details, konvergenz ab nach bestand_tor nebenher auf Schnappschuss (STL-Kopie, --aus/--bestand in den Schnappschuss), eingesammelt an der alten Stelle; verworfen (-> linear nachgerechnet) bei Absturz/OOM/frische_schluessel anders/gelesener Datei nach Start geaendert (strace-Lesemenge); Hauptstufe wartet bei VRAM-Summe > min(Buchung, 6500) oder ungemessenem Bedarf · Simulation dieser Regel auf spurA: `linear 132.1 min, mit Fliessband 127.5 min, gespart 4.5 min` (stufigkeit_tor wartet 434 s RAM 5108+5036 > 9500, tauschtest wartet 670 s ungemessen) · bestand_tor nicht im Fliessband: freiraum_tor/tauschtest/schwellen_beleg lesen direkt danach seine Ausgaben · ⏳ Bitgleich-Lauf ohne/mit Schalter (kette_probe_ns.sh) · Lehre: ohne gemessenen Bedarf kurzer Stufen (tauschtest, schwellen_beleg, quellen_waechter, bestand_diff) bricht das Fliessband an der ersten ungemessenen Stufe ab.
- 01.12. mittags · Nutzer: Planer + Fliessband in Kette 1201c STANDARD AN → ✓ `fliessband.an()`: ungesetzt = an (Hauptschalter `RCPARK_PLANER`, Standard 1; `RCPARK_PLANER=0` oder `RCPARK_FLIESSBAND=0` aus, `RCPARK_FLIESSBAND=1` gewinnt); Kette druckt beim Start `PLANER: an ...` bzw. Grund (Notiz `parallel_planer`) · Beleg Bitgleich nur Dummy-Kurzkette `tools/test_planer_schalter.py` (linear vs Fliessband: Ordner `lauf_bitgleich --inhalt` gleich, Stufenfolge+rc gleich, rote Probe Mutant -> 'anders'); voller Bitgleich-Lauf fbB (Fliessband an) gegen fbA (04:52, linear, Code cefc3a8da) NICHT gelaufen (Kette 1201b belegte den Rechner) · Simulation spurA: linear 132.1 min, Fliessband 127.5 min (-4.5), Planer-Plan 111.3 min (sicher 9.7 + ANNAHME 11.0), Schranke 97.8 min (kritischer Pfad bindend) · Gilt: real im Echtbetrieb wirkt NUR das Fliessband (endmodell_tor, konvergenz); die Listenplanung (Plan 111 min) ist weiterhin nur Simulation - Ausfuehrung ausser der Reihe fehlt · Lehre: 145 min vs Schranke 45 min ist mit Fliessband allein nicht erreichbar; der kritische Pfad (bauplan_*-Folge, je Stufe liest/schreibt objekt.json) bindet.

## Offen (Phase 2)
- Voller Bitgleich-Lauf Fliessband (fbB mit Standard an gegen fbA) - Schalter ist seit 01.12. mittags schon AN (Nutzer), Beleg bisher nur Dummy-Kurzkette; Bedarf der kurzen ungemessenen Stufen messen (Proben ~10 s verfehlen sie) - erst dann laeuft konvergenz ueber tauschtest..quellen_waechter weiter.
- Gesamtkette Stufen als Pakete (Zwischencode in die Pakete), Ausfuehrung ueber jobplan/stufen_parallel, Bitgleich-Lauf (`tools/lauf_bitgleich.py`) gegen linear - der sichere Plan (9.7 min) braucht dafuer Ausfuehrung ausserhalb der linearen Reihenfolge.
- wichtig_fuer_ergebnis je Paket noch leer; RAM/Kerne von 38 Paketen ANNAHME (zu kurz fuer Proben); Kerne = maschinenweite Spitze (konservativ).
