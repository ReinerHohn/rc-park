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
