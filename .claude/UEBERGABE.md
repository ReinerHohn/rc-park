# Übergabe 05.12.2026 09:58
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, Bild vor Zahl, nur gemessene Zeiten (ANNAHME sonst).

## Auftrag
- METHODE (Nutzer 05.12., jetzt ganz oben in CLAUDE.md): „Der Abweichungsfinder muss zum Motor der Schleife werden." Flecken = Arbeitsliste der Auto-Schleife, Summe = Konvergenzmass.
- Reihenfolge (Memory project-reihenfolge-konvergenz-dann-fotoanleitung): Schwabentor ITERATIV (Läufe `--ab dach`) bis druckfähig + Miniatur-Wunderland-Qualität; erst dann EIN Null-Lauf als Methodenprobe; dann Foto-Anleitung; dann neues Objekt.
- HART: „meine Meldung darfst du nicht einbauen … Du darfst nur prüfen, warum es nicht gefunden wurde." Nutzerbeobachtungen nur in verdeckte Liste (VA-1204-7..9, VA-1205-1), nie an Agenten.
- 09:35 „Ja": gemergte, saubere Worktrees ohne --force entfernen, auch automatisch (Memory feedback-worktree-aufraeumen-freigabe). Danach: „merk dir doch mal … Zum 1000. Mal bleiben wir da jetzt wieder hängen." → jetzt fest im Schnelltest.
- 09:45 „Ja, mach" → Nullkontrolle + fester Fotosatz (Agent läuft).
- Nutzer schockiert: „warum haben wir heute Nacht keine einzige Verbesserung bekommen?"

## Erledigt und geprüft (main, gepusht)
- ebf0fb017 CLAUDE.md METHODE ganz oben; b2e9f83a4 Workflow `methoden-review` (.claude/workflows/); Ergebnis Doku/projekt/pipeline/methoden_review_20261205.md (d28e4a4f5).
- d25c722c5 Motor: tools/abweichung_bilanz.py + Auto-Schleife wählt zuerst Fleck-Pakete; Verlauf /media/oem/scan/rc-park_daten/auto_schleife/abweichung_verlauf/schwabentor-1122/verlauf.jsonl.
- 4422b4b01 mergeblocker: Kurzkette-Codestand nur bei kettenrelevanten Pfaden; tools/merge_blocker.py (Index/Logbuch ohne Abbruch).
- TOR84 gebaut (Merge tor84-stufigkeit): rotes Wolken-Veto sperrt Höhenkorrektur; BAUWEISE Zählregel r2 (Korrekturen keine Bauteile) → 69/76 heisst jetzt 60/67, gepaart.
- 9be500175 freier Zweigname; 5ace5b995 + ae1197b48 Finder-Fixes (Horizont-Scheinfleck, versetzt nur dieselbe Kante).
- a07da79f9 tools/worktrees_aufraeumen.sh im Schnelltest vor Doku-Prüfung (Schutz: Prozess darin / jünger 6 h).
- 79c9e68bc schleife-aufraeumen: Schleife räumt eigene Worktrees, Laufausgaben beim Einfrieren kopiert, Neu-Einfrieren bei VERWEIGERT; KET83 gebaut. Tests auf main 0 Fehler.
- Läufe: auto12050327 (S 44,1/80 Flecken), auto12050603 (S 43,0/82); BAUWEISE 60/67; Bestand-Rückschritte nur bekannte (fenster_tuer_f04, oeffnung_bogen_f01 = TOR82). Modell sichtbar NICHT verbessert.
- Stand neu eingefroren: stand_20261205_060307 (geschlossen).

## Läuft gerade
- Agent „Integration" · Worktree /media/oem/rcdaten/rc-park_wt/integration0512 (Zweig integration-0512): 5 Zweige auto-1204j-1, auto-auto12050327-0/-1, auto-auto12050603-0/-1 (Ortsteine, Putz glatt, Balkenkopf, Finder) mit Kurzkette auf stand_20261205_060307, merged bei GRÜN selbst nach main. Bericht abwarten, Bild prüfen.
- Agent „Nullkontrolle" · Worktree .../konvergenz_rauschen (Zweig konvergenz-rauschen): Rauschband, fester Fotosatz, Strafe ungeprüft, Urteil statt Toleranz 0. NICHT selbst mergen → ich abnehmen.
- Auto-Schleife GESTOPPT (rcpark-auto-schleife-1205b inaktiv, STOP-Datei weg? prüfen: ls /media/oem/scan/rc-park_daten/auto_schleife/STOP).

## Nächste Schritte
000. (05.12. 13:25) Zweig bedarf-real (d6aab8ef3, gepusht, NICHT in int-nachlauf): mono-Deckel 2200, Bedarfsregister selbstaktualisierend, vram_profil. In die NAECHSTE Integration nehmen. Neuer Befund (noch nicht eingetragen, tools/ nicht aendern waehrend Kette): Fliessband verwirft endmodell_tor/konvergenz in allen letzten Laeufen ('Eingabe veraltet: nur_stat audit nach dem Start geaendert', Verzeichnis-mtime) -> Doppelrechnung; naechster Agent. Integration int-nachlauf (Worktree /media/oem/rcdaten/rc-park_wt/int_nachlauf, Schnelltest-Log /tmp/claude-29999/s/906996613185/scratchpad/schnelltest_int2.log) enthaelt schleife-ueberlappung, tor88-zone-pfad, bl12-nordgalerie, lz1-gpu; bei Kettenende: main auf int-nachlauf ziehen, Kurzkette, STOP-Datei loeschen, Kette + neue Schleife starten.
00. (05.12. 12:15, Interview) Auftraege in dieser Reihenfolge, sobald ein Agentenplatz frei ist: (a) Kette/Agenten ueberlappen in tools/auto_schleife.py (Integrationstest waehrend der Kette, Merge+Kurzkette am Kettenende, naechste Kette sofort) (b) Sperre-Selbsthilfe: neue Sperre -> automatischer Ursachen-Agent, Schleife laeuft weiter (c) VRAM/RAM-Bedarf real messen (mono-Deckel 3500 -> ~2000, tor Zwischenspeicher) (d) BL1/BL2 laeuft, LZ1 laeuft, TOR78, k. Ostwand-Fotos des Nutzers heute: /3d-foto-eingang. Kette auto12051152 laeuft seit 11:52 auf main b704ee48b; tor88-zone-pfad, lz1-gpu, bl12-nordgalerie, bl3 gemergt erst NACH Kettenende mergen (Codestand!).
0. (05.12. 10:40, Nutzer) Reihenfolge: TOR88/89 klaeren -> vollen Lauf + Auto-Schleife starten; Agenten BL3 (Ostwand) + BL1/BL2 (Nordgalerie, erst Ist-Pruefung: Konsolen evtl. schon gebaut) -> danach LZ1, TOR78, k.
1. Integrationsbericht prüfen (3d-agent-abnahme): neben_detail Ortsteine/Putz vs Bestand ansehen + schicken; auto-1204j-1 in .claude/zweige_entschieden.json abschliessen.
2. Auto-Schleife neu starten: `rm -f /media/oem/scan/rc-park_daten/auto_schleife/STOP; JOB_RAM_MB=1500 bash tools/job_start.sh auto-schleife-1205c /media/oem/scan/rc-park_daten/job_logs/auto-schleife-1205c.log python3 -I tools/auto_schleife.py lauf --log /media/oem/scan/rc-park_daten/job_logs/kette-schwabentor-auto12050603.log` — vorher Trockenrunde (`--trocken`), dann Monitor LÜCKENLOS erneuern (30-min-Ablauf!).
3. Nullkontrolle abnehmen/mergen; danach alte Läufe neu bewerten (echt oder Rauschen).
4. Platte rcdaten 98 % (55 GB frei): Vorschlag liegt beim Nutzer (siehe Entscheidungen).
5. Befunde nach Läufen eintragen: Fassadenrelief/Kranz-Unterkante aus Wolke (A-Klasse), LoD2-Fallback still (dach_bauen.py:164), Druck ohne k (3,1 % zu gross), wasserdicht-Widerspruch (lose_teile false vs trimesh True), Martinstor-Regression 24572→32614 Dreiecke (3 Agenten sahen es, Ursache offen), TOR82-Zitatzeit korrigieren.

## Entscheidungen des Nutzers
- ✓ Abweichungsfinder = Motor; ✓ Worktree-Aufräumen automatisch; ✓ Nullkontrolle + fester Fotosatz; ✓ Merge nur bei allen Toren grün, kein Nachtdeckel.
- ? Platte rcdaten: (1) tmp-Ordner > 3 Tage (246 Ordner, 375 GB) entfernen, Verwiesenes als tar.zst packen; (2) Kurzketten letzte 3 + verwiesene behalten (~120 GB). Ausdrückliches „Ja" nötig.
- ? TOR78 (Wolke in Steinrelief + Kranz-Unterkante) Duldung endet 06.12. → vorziehen (mein Vorschlag) oder verlängern; sonst sperrt sie die Schleife.
- ? k einmalig nach Ausrichtung anwenden (Druck-STL 3,1 % zu gross) - nicht entschieden.

## Fehler und Lehren dieser Sitzung
- Nacht ohne Modell-Verbesserung: 7 Infrastruktur-Blocker nacheinander (claude -p Abbruch, INDEX-Merge, Doku-Commit = Codestand rot, TOR84-Sperre, Zweignamen-Kollision, Worktree-Zahl im Schnelltest, Stand vom Folgelauf geöffnet). Lehre: vor unbeaufsichtigtem Start Trockenrunde durch den ganzen Merge-Weg; jede Sperre = Selbsthilfe/Befund statt „wartet auf Nutzer". (Wissensbaum: Doku/projekt/pipeline/planer.md)
- Monitor nach 30 min nicht erneuert → Stillstand 08:40–09:20 unbemerkt.
- worktrees_aufraeumen.sh entfernte im ersten Lauf einen frischen Agenten-Worktree (ohne Commit = „gemergt"); Schutz nachgerüstet.
- Erste Fleck-Runden reparierten das Messgerät (3/4 Scheinflecken) - nötig, aber kein Bildgewinn; Summe ohne Rauschband nicht deutbar.

## Wichtige Pfade und Befehle
- Bilanz: `/media/oem/scan/venv-seg/bin/python -I tools/abweichung_bilanz.py zeigen --objekt schwabentor-1122`
- Schleifenlog: /media/oem/scan/rc-park_daten/job_logs/auto-schleife-1205b.log; Berichte /media/oem/scan/rc-park_daten/auto_schleife/bericht_*.md
- Sperre: `python3 -I tools/kurzkette.py sperre --ziel schwabentor-1122`
- 3D-Seite: https://claude.ai/artifact/9bVLvDBkmcbYEkqLEh3JEH (Stand Lauf E); Scratch /tmp/claude-29999/s/104922339658/scratchpad/html3d/
- Verdeckte Liste: /media/oem/scan/rc-park_daten/verdeckte_abnahme/schwabentor-1122.json (nie an Agenten).

## Offene Zweige
- integration-0512 (Agent arbeitet), konvergenz-rauschen (Agent arbeitet).
- auto-1204j-1, auto-auto12050327-0/-1, auto-auto12050603-0/-1 + ihre auto-int-* (gesichert unter origin/sicherung-zweige/): Inhalt im Integrationsagenten.
- Worktrees ekern_1201, mergeblocker, motor: uncommittete Änderungen (motor: fremde martinstor-Dateien) - nicht anfassen, Nutzer fragen.

## Vorsicht
- Untracked `.claude/hooks/rueckschritt_waechter.py` nicht von mir - nicht anfassen.
- Nie tools/ committen, während eine Kette läuft (Finder läuft am Kettenende aus main).
- Max 2 Agenten + 1 Kette (gerade 2 Agenten).
