# Übergabe 04.12.2026 19:25
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, Bild vor Zahl.

## Auftrag
- Stehend: „V3 als Maßstab wegmachen … warum hat niemand auf diese roten Meldungen gehört? … Löse das tief und intensiv" (Plan `.claude/auftraege/rote_meldungen_plan.md` M1–M7).
- 18:55: „nicht du sollst es starten, sondern die Kette soll also automatisch starten." → Wahl „Merge nur bei allen Toren grün (Empfohlen)"; 19:05 „Warum maximal 3 Läufe pro Nacht? Nö." (kein Nachtdeckel).
- Tempo: „mir wurde schon so oft versprochen, dass es schneller wird" → Zeit nur gemessen melden (laufzeit_vergleich), keine Versprechen.
- Nutzerbeobachtung 18:50 (NUR verdeckte Liste VA-1204-4..6, nie an Agenten): Reliefs V3 besser; Treppenturm-Dächle-Anschluss an Hauptturm; Balkon unten buggy.
- Ziel: Kette baut automatisch mindestens so gut wie V3 (Bild), nachts selbständig per Auto-Schleife.

## Erledigt und geprüft
- main ccc713bd3/7455bb24d gepusht: Merge integration-1204 (GPU-Stufen, M1/M2/M5 Rot-Sammler, KET73, NaN, M4, BAUWEISE-Lücken) + TOR75-Fix + TOR77-Fix + bau_wirkung-R4-Fix + kurzkette LAUF_START-Fix. Kurzkette 1204p GRÜN, Bauweise 60/72 → 62/73.
- TOR75 (Tür f04) = widerlegt: TOR55-Portal liegt als einziger Stand auf triangulierten Fotokanten (Beweis `modelle/schwabentor-1122/bestand/beweis_tor75_f04_alt_neu_1204.jpg`); Ohren nie gebaut (offen, eigene Bauteil-Runde).
- TOR77 gebaut: Foto-Tor misst Endmodell (`test_fototor_endstand` 12→0 Fehler); 1. Lauf legt End-Bezug an = „nicht beurteilbar".
- bau_wirkung R4 vergleicht jetzt STL + elemente.json (Lauf 1204e war Fehlalarm-Abbruch), Test rot→grün.
- Workflow nach-dem-lauf auf Lauf A gelaufen (14 Agenten): `/media/oem/scan/rc-park_daten/rot_inventar/schwabentor-1122/laeufe/1204b2/vorschlaege_nach_dem_lauf.json` (6/86 Klassen geprüft).
- Befunde neu: TOR75 (widerlegt), KET76 (in_arbeit: 7/8 = Höhenangleich-Zählartefakt), TOR77 (gebaut), TOR78 (93 Bauteile ohne gestalt_quelle, offen).
- Zweig integration-1204b (Worktree /media/oem/rcdaten/rc-park_wt/integration-1204b, gepusht 9f96154c3): Fließband+Parallel vereint (af81365, Schätzung −3..8 min/Lauf, ANNAHME) + TOR78 C/B (ac24870: 6 Druck-Vorgänge rolle, ohne Beleg 94→42 am Stand, STL unverändert ungeprüft) + Doku-Budget bauteile-kreis. Schnelltest: nur „Befund-Status" rot. NICHT in main.
- Zweig auto-schleife (Worktree /media/oem/rcdaten/rc-park_wt/auto_schleife, gepusht 25d07d5fb): `tools/auto_schleife.py` + Test (0 Fehler, Attrappen) + Schnelltest-Zeile + Skill kette-schleife „Automatisch". Ungeprüft am echten Lauf. NICHT in main.
- Balkon-Messung (kuehlung_live): CPU unter Last 76→61 °C, Takt 3153→3393 MHz (+8 %, ANNAHME: Lastmix verschieden); GPU war in Lauf A nie hitzebegrenzt (max 63 °C/89 W).
- Laufzeit Lauf A (1204b2) 111 min: im Mittel 6/28 Threads, GPU 18 % aktiv; endmodell_tor 22,1 min = größter Hebel.

## Läuft gerade
- Lauf C2 `rcpark-kette-schwabentor-1204g` (Start 18:31, main 7455bb24d, RCPARK_STUFEN_CACHE/PARALLEL/BAU_CACHE=1, Duldung TOR63,71,72,75,78 per env) · Log `/media/oem/scan/rc-park_daten/job_logs/kette-schwabentor-1204g.log` · Prüfen `grep -aE "^\[[0-9:]+\] |JOB_ENDE" <log> | tail -2` · ETA ~20:25 (19:15 bei bauplan_loch_gewaende, A brauchte ab da 71 min). Zeitmessung bis 19:00 durch Nebenlast verfälscht.
- Agenten: keine.

## Nächste Schritte
1. Nach JOB_ENDE C2: Skill `lauf-auswerten` (Bild neben Bestand + V3-Vergleich schicken, BAUWEISE, `python3 -I tools/laufzeit_vergleich.py <log 1204b2> <log 1204g>`, endmodell_tor-Zeit gegen 22,1 min, Balkon-Vergleich aus kuehlung_live.jsonl).
2. 3D-Seite https://claude.ai/artifact/9bVLvDBkmcbYEkqLEh3JEH mit C2-STL aktualisieren (vorher selbst ansehen).
3. Merge nach main: `git merge integration-1204b` dann `git merge auto-schleife`, baum_erzeugen auf main, Einzeltests (test_auto_schleife, test_fliessband_parallel, test_gestalt_vorgang_beleg, test_bau_wirkung), commit + push.
4. TOR78 als geduldet bis 06.12. eintragen: `python3 -I tools/befund_status.py setzen TOR78 --status geduldet --bis 2026-12-06 --zitat 'Nutzer 04.12.2026 18:31 "Ja, dulden bis 06.12. (Empfohlen)"'` (bisher nur env). Danach Kurzkette (EIGENE Befehlszeile, ohne das Wort gesamtkette).
5. Lauf D starten (Startbefehl unten) und Auto-Schleife scharf: `JOB_RAM_MB=1500 bash tools/job_start.sh auto-schleife-1204 /media/oem/scan/rc-park_daten/job_logs/auto-schleife-1204.log python3 -I tools/auto_schleife.py lauf --log <log Lauf D>`; 2-min-Prüfung; Morgenbericht `/media/oem/scan/rc-park_daten/auto_schleife/bericht_<tag>.md`.
6. Danach (Auto-Schleife bzw. Agent): TOR78 Teil A Reliefplatten aus Fotokanten statt Wolkennetz; TOR71 Freiraum Balkon/Vorbau f00; TOR72 Treppenturm-Kanten; Portal-Ohren; endmodell_tor beschleunigen (13 Kerne, GPU 39 %); Bauplan-Stufen entkoppeln (eigene Ausgabedateien).

## Entscheidungen des Nutzers
- ✓ 16:40 „Ursache-Agent + Lauf B parallel"; 16:55 „Ja, B stoppen, sofort C"; 17:35 TOR77 „Fix erst mergen"; 18:31 TOR78 „Ja, dulden bis 06.12."; 18:55 Auto-Schleife „Merge nur bei allen Toren grün"; 19:05 kein Nachtdeckel.
- ✓ 15:15 Worktrees nach Merge entfernen (sauber + in main, ohne --force); balkenkopf_f03 „Ja, streichen" (noch offen: historie-Eintrag, TOR60); stand_20261201_221443 gelöscht.
- ✓ TOR63/71/72 geduldet (14:05 „Dulden, Lauf A starten") – nur per env, nicht als Status.
- ? Bestand-Zone f04 neu einfrieren (nur mit Nutzerfreigabe, Agent-Empfehlung nach TOR75).
- ? Agenten-Wächter: Ablauf-/Werkzeugaufträge aus Nutzerwunsch werden abgelehnt (Quelle Nutzer) – Ausnahme für Prozessaufträge nur der Nutzer (Hook).

## Fehler und Lehren dieser Sitzung
- Lauf C viermal neu gestartet: zu kleine Buchung (9500/2500), pgrep-Selbsttreffer, R4-Fehlalarm, Platte voll durch Agenten-Worktrees → Lehren in `Doku/projekt/betrieb/rechner-jobs.md` (04.12., 3 Zeilen).
- Commits mitten in Kurzketten → Kurzkette ROT „Codestand geändert": während Kurz-/Langlauf nicht committen.
- Kurzketten-Rot-Inventar nahm t0 statt LAUF_START (eigener Fehler, behoben + Test H2).
- Parallelgruppen als Tempo-Hebel angekündigt, gemessen wirkungslos (Gruppen passen nicht in Buchung). Zeit nur nach Messung melden.
- Stand 091442 wurde durch Lauf 1204b2 geöffnet (überschriebene foto_suche/fs_*.jpg) – Nebenbefund, nicht behoben.
- Nebenlast (Schnelltests/Agenten) während Kette verfälscht deren Zeitmessung.

## Wichtige Pfade und Befehle
- Startbefehl Kette: `JOB_GPU_MB=6500 JOB_RAM_MB=11000 bash tools/job_start.sh kette-schwabentor-<x> <log> env RCPARK_RUECKSCHRITT_GEDULDET="<IDs|Zitat>" RCPARK_STUFEN_CACHE=1 RCPARK_STUFEN_PARALLEL=1 RCPARK_BAU_CACHE=1 MIT_FOTO_SUCHE=1 MIT_FOTO_SUCHE_UEBERNAHME=1 /media/oem/scan/venv-seg/bin/python -I tools/gesamtkette.py schwab_auto --ziel schwabentor-1122 --ab dach --bis vergleich`
- Kurzkette: `JOB_RAM_MB=6000 JOB_GPU_MB=2500 bash tools/job_start.sh kurzkette-<x> <log> env RCPARK_RUECKSCHRITT_GEDULDET=... python3 -I tools/kurzkette.py lauf --repo /home/oem/git/rc-park`
- Eingefrorener Stand (Lauf A): `/media/oem/rcdaten/rc-park_teilbau/schwabentor-1122/stand_20261204_144043`.
- Verdeckte Abnahmeliste (NIE an Agenten): `/media/oem/scan/rc-park_daten/verdeckte_abnahme/schwabentor-1122.json` (VA-1204-1..6).
- Temperatur/Leistung laufend: `/media/oem/scan/rc-park_daten/kuehlung_live.jsonl` (3 s).
- Laptop steht auf dem überdachten Balkon (0 °C): warm/laufend hereinholen; USB-SSD rcdaten warm halten.

## Vorsicht
- Root-Platte 6,3 GB frei: neue Agenten-Worktrees NUR unter /media/oem/rcdaten/rc-park_wt; gesperrte Worktrees (ac2542029, afb045d39, afa07c734) nicht anfassen.
- Während C2 nichts nach main mergen, keine Rechenlast daneben.
- Hooks/settings nur Nutzer; Duldungen nur mit Nutzerzitat; `.claude/settings.json` ist lokal geändert (nicht von mir, nicht committen).
