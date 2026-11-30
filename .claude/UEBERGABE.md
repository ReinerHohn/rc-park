# Übergabe 30.11.2026 16:05
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Vorher Skill `sitzungsbeginn`. Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, Bild vor Zahl.

## Auftrag
- Ziel: Kette baut das Schwabentor automatisch mind. so gut wie Handmodell V3 (Plan `modelle/PLAN_HANDMODELL_IN_KETTE.md`), Fehler findet die MASCHINE selbst.
- Nutzer heute: „Stopp, stopp, stopp. Du sollst das automatisch erkennen, die Methode ändern, nicht meine manuellen Hinweise jetzt abarbeiten."
- „Wenn der blinde Prüfer das findet, dann musst du doch auf den hören." → maschinelle Befunde ALLE abarbeiten (bestätigen+bauen oder mit Foto widerlegen).
- „Untersuche, wie wir die Irrfahrt beschleunigen" → Bericht `/media/oem/rcdaten/tmp/irrfahrt_1130/bericht_irrfahrt.md`; Nutzer wählte „Bericht folgen": max. 2 Agenten + 1 Kette, erst Bauweise-Zähler + Kurzkette.
- Letzte Frage (unbeantwortet): „Kannst du mal untersuchen, wie du dich weiter verbessern kannst?" → mein Vorschlag (Antwort steht aus): Agentenstart-Hook (Quelle Maschine, Feld Bauweise vorher→nachher, max 2 Agenten), Befund-Statusdatei mit Test (>24 h ohne Entscheidung = rot), Memory 82→~15 Kernregeln mit Test/Hook, Bericht-Hook (Fortschritt nur mit BAUWEISE-Zahl), Detailbilder vor Übernahme durch Abweichungsfinder.

## Erledigt und geprüft
- Testzweig `integ-1130n` (Worktree `/media/oem/rcdaten/rc-park_wt/integ_1130n`, HEAD 94168b8d2): turm_vektor + oeffnung_bauart (Fenster f03 0,189→0,353, f03_2 0,188→0,391, gepaart dv5) + Schwellen-Register; Schwellen-Tor und 4 gesperrte Tests einzeln grün. Voller Schnelltest danach NICHT gelaufen.
- Bauweise-Zähler `tools/bauweise_bilanz.py` (Agent-Zweig, Commit 75b04246e): 1129 0/124, 1130b 19/125, Teilbau turmkoerper 20/57 (64 Reliefplatten = Steinoberfläche, 29 ungemessen ROT, 7 Katalog, 1 Raster). Kettenstufe vor ERGEBNIS eingebaut, Test grün.
- Gesicherte, NICHT gemergte Agent-Zweige (je Beleg im Bericht):
  - `worktree-agent-a836d550fec5362ac` 2d6a91399: Foto-Messung 3,0x schneller (473→159 s, byte-gleich) → zuerst übernehmen. 143719f0f: DeepLSD verliert gegen Canny (Spur B); `mindestwand`/druck_duenn NICHT abgenommen (Test 10/11).
  - `turm-tuer-galerie-1130`: 3c1dc7592 Tür 0,251→0,462, Galerie 0,536→0,660 (gut); 598de29a8 Schlitzfenster (oben ok, unten zu kurz) + Kappung; 92fa45f64 nimmt in_zone-Rückschritt zurück (Verdachung f00 0,828→0,633). Stand mit Rücknahme ungemessen.
  - `zonen-verdachung-bogen-1130`: Verdachung f01 0,161→0,236 (übernehmen); Bogensteine RÜCKSCHRITT 0,484→0,467 (nicht übernehmen); Durchfahrt-Innenform 6934cb1ec ohne Teilbau (offen).
  - `blind-wand-1130` (05d5fd018, a8be7ad01, db858d051): Fixes Blindbefunde 3/4/5/10/11/12/14, NUR Code+Tests, kein Teilbau, nichts gemessen.
  - `worktree-agent-aaf26ea08fd64abed` (2c3dd26a7, 17b984976, fc0af77a8): drehprofil_koerper (Laterne ohne Kerben, Nadel 0,80 mm), Formtor drehkoerper_profil_tor (meldet auch V3 rot); Befund 16+18 mit Foto widerlegt; 8b/19 offen; kein Teilbau gemessen. Konflikt möglich mit Galerie-Zweig in kegeldach_teile/rund_kappen.
- Blindprüfung: `/media/oem/rcdaten/tmp/blindpruefung_1130/befunde.md` (19 Befunde).
- Memory neu/geändert: feedback-v3-nicht-wahrheit-formklasse, feedback-beobachtung-nur-als-abnahme (HART, Blindprüfer-Ergänzung), immer-maximal-parallel (eingeschränkt), feedback-methoden-agent-dauernd (pausiert).

## Läuft gerade
- Agent „Bauweise-Zähler + Kurzkette" (Zweig im Worktree `.claude/worktrees/agent-a3515199e794d0edf`): baut noch B Kurzkette, C Entscheidungsregister, E kein Durchlass, G Warteschlange. Job `rcpark-kurzkette-1130b` · Log `/media/oem/scan/rc-park_daten/job_logs/kurzkette-1130b.log` · Prüfen `grep JOB_ENDE <log>`.
- Agent „Abweichungsfinder" (Worktree `.claude/worktrees/agent-a9133b26e2688eeaa`, `tools/abweichungsfinder.py`): Lauf 1 wand1 73 Befunde, V3 106; jetzt Abdeckungskarte je Element (ungeprüft = ROT), kleine Teile, Durchgänge. Job `rcpark-abwfinder1130h`. Ausgaben `/media/oem/rcdaten/tmp/abweichungsfinder_1130/`.
- Nach /clear sind diese Agenten NICHT mehr ansprechbar: ihre Zweige/Worktrees prüfen (git log), Ergebnisdateien lesen.

## Nächste Schritte
1. Ist-Zustand: `systemctl --user list-units 'rcpark-*' --no-legend`; Zweige der zwei Agenten `git -C <worktree> log --oneline -5`.
2. Kurzkette grün? Dann Zweige einzeln durch die Kurzkette in integ-1130n: (a) Laufzeit 2d6a91399, (b) Tür/Galerie 3c1dc7592+598de29a8+92fa45f64, (c) Verdachung f01 (ohne Bogensteine), (d) Dach drehprofil, (e) Wand. Übernahme nur bei BAUWEISE steigt + keine Zone schlechter (`tools/dreiervergleich.py` gepaart).
3. Abweichungsfinder gegen die VERDECKTE Liste zählen: `/home/oem/.claude/projects/-home-oem-git-rc-park/verdeckt_abnahme_1130.md` (ausserhalb Repo) (Lauf 1: klar 3/10, schwach 4/10, Türmchen 0/3). Inhalt NIE in einen Agentenauftrag.
4. Danach EIN voller Kettenlauf 1130c (Bestand-Tor vs 1129a, Bild, 3D-HTML-Artifact https://claude.ai/artifact/513TT1t5FiNKdwY26QCFiR aktualisieren). main pushen erst, wenn der Lauf mind. so gut wie 1129a ist.
5. Selbstverbesserungs-Paket (Hooks/Statusdatei/Memory-Konsolidierung) nach Nutzer-OK als Auftrag an freien Agentenplatz.

## Entscheidungen des Nutzers
- ✓ Max. 2 Agenten + 1 Kette; Methoden-Agent pausiert bis Zähler+Kurzkette stehen.
- ✓ Maßstab = Verkehrsschild k 0,9697 (+ Laser 0,9692); NIE Zollstock verlangen (Stop-Hook).
- ✓ Nutzerhinweise nur als verdeckte Abnahme; Blindprüfer-/Finder-Befunde werden abgearbeitet.
- ✓ Selbstverbesserungs-Paket eingebaut (Commits 81957c173, 1981fb084, 211279264): agenten_waechter, bericht_waechter, tools/befund_status.py (24 h), Memory 82→17. OFFEN: Punkt „Detailbilder vor Übernahme durch Abweichungsfinder“ erst nach Merge des Finders (Skill 3d-agent-abnahme ergänzen).
- ? Gemergte saubere Worktrees entfernen (44 Agent-Worktrees, Root knapp) – braucht ausdrückliches „Ja".
- ? Zweites Gebäude (Martinstor) als Test nach erfolgreichem Kettenlauf.

## Fehler und Lehren dieser Sitzung
- Nutzerhinweise als Bauaufträge weitergegeben (2. Rückfall) → Memory feedback-beobachtung-nur-als-abnahme.
- Blindprüfer-Befund Tonnengewölbe als „klein" liegen gelassen; Torbogen-Bild angesehen und Fehler nicht gesehen.
- V3 als Wahrheit: geteilte Fehler (Türmchen, Galerie, Durchfahrt) unsichtbar → Formtor ohne V3, Memory feedback-v3-nicht-wahrheit-formklasse.
- 6–7 Agenten parallel → Last 112/28, RAM-Buchung voll, Teilbauten nie gestartet.
- Angenommene Maße verschlechtern F1 (Bogenring 0,07-ANNAHMEN), gemessene verbessern.
- Einzelfoto-Urteil führte zu Rückschritt (in_zone, Verdachung f00).

## Wichtige Pfade und Befehle
- Irrfahrt-Bericht: `/media/oem/rcdaten/tmp/irrfahrt_1130/bericht_irrfahrt.md`
- Teilbau-Basis: `/media/oem/rcdaten/rc-park_teilbau/schwabentor-1122/teil_turmkoerper_1130`; Zwischen-STL `/media/oem/rcdaten/tmp/wandzonen_1130/wand1.stl`, `wand3.stl`.
- Messergebnisse: `/media/oem/rcdaten/tmp/{wandzonen_1130/dv5,turm_tuer_1130/dv1,turm_tuer_1130/dv2,zonen_vb_1130/dv2}/ergebnis.txt`.
- Render: `/tmp/claude-29999/-home-oem-git-rc-park/68998d5b-9f08-4fb5-a172-4b555ebc92ac/scratchpad/render4.py <stl> <jpg>` (venv-seg).

## Vorsicht
- Lokaler main 35 Commits voraus, NICHT gepusht (erst nach Kettenlauf ≥ 1129a); integ-1130n ist auf origin gesichert.
- Arbeitsbaum main absichtlich schmutzig (kaufhaus_grob3 u. a.) – nie `git add -A`/`stash` ohne Pfad.
- Verdeckte Liste: ~/.claude/projects/-home-oem-git-rc-park/verdeckt_abnahme_1130.md – nie an Agenten, nie ins Repo.
- Root-Platte knapp (~6 GB); Großes nach /media/oem/rcdaten.
