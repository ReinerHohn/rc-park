# Übergabe 12.12.2026 10:30
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, BAUWEISE-Zahl + Bild vor Fortschrittssatz (BERICHT-WÄCHTER), Schätzungen = ANNAHME. Nutzer beschimpft gelegentlich: einmal knapp zur Kenntnis nehmen, weiterarbeiten. TOKENS EXTREM SPAREN (GPU darf kosten): Skripte vor LLM, cut/head, Läufe nur per `python3 -I tools/lauf_kurz.py <kurz_ordner>`, Monitor statt Polling, vor jedem Workflow/Agent per Skript prüfen, ob der Befund im aktuellen Stand noch besteht (Memory feedback-tokens-extrem-sparen).

## Auftrag
- Aktives /goal (12.12.): „Verbessere autonom die V3-Hybridmethode von Fotos zum druckbaren H0-Modell … Balkendecke und Wandanschlüsse … Abweichungsfinder als Arbeitsliste … Übernimm eine Verbesserung nach bestandener Prüfung des Gesamtmodells … beste geprüfte STL, Fotovergleich und Handy-3D-Viewer mit schaltbarer Punktwolke bereithalten." Workflow `v3-bauteil` (.claude/workflows/v3-bauteil.js), Skill `v3-hybrid-sparsam` (.agents/skills). Modellnamen gpt-* im Goal gelten für Codex, hier Haiku/Sonnet/Opus.
- Nutzer 11.12.: „Hör auf, Speziallösungen zu machen … was ist mit der generellen V3-Methode?" → Methode statt Einzelfix. Gedruckter „perfekter" Stand = vermutlich `schwab_v3` (ANNAHME, Nutzer hat nicht bestätigt).
- Entscheidungen ✓: Gestalt NUR aus Fotokanten, Objekt SCHWABENTOR rundum, Qualität vor Sparsamkeit bei Bild/gepaarter Messung, Tokens aber extrem sparen.

## Erledigt und geprüft (Belege)
- In main + gepusht: Uhr-Minutenzeiger = längster Fotowert (Süd 1,56→2,04 m; Test rot→grün, `test_uhr_variante` grün; Merge 416ca4269); `tools/lauf_kurz.py`; Schnelltest-Altfehler Doku-Budget (kanten-messen.md 109 Z.) + `test_abweichung_zuordnung` Teil B (Testdatei `tools/testdaten/fassaden_schwabentor_1211.json`, 0 Fehler) + Wissensbaum 0 Lücken; Zweigentscheidungen in `.claude/zweige_entschieden.json`; Aufträge `.claude/auftraege/CODEX_methode_foto_massliste_tor_1211.md` und `…_nachbesserung_1212.md`.
- Workflow-Runde Balkendecke (BL15, `wf_faf54193`): kein Gewinn. Fix „dichter Haufen statt Median" macht die Durchfahrt im Foto schlechter (Kurzkette kurz_20261212_015646, Bestenliste-Zonen-Tor ROT, 101 schlechter/66 besser) → im Integrationszweig per Revert a24a83fed entfernt, Zweig `worktree-wf_faf54193-54a-4` verworfen. Fotolücke: Innenfotos schräg nach oben fehlen (Fotoauftrag im JSON der Runde). Synthetischer „Balken fehlt": Rekonstruktion baut keine Balken, Finder-Art `fehlt_koerper` Standard aus.
- BL11 (Fenster Süd) war veraltet, gebaut → auf „widerlegt" gesetzt. Neuer Befund ABW183: Finder-Cluster West x−9,6 y12–14,4 z12–17 (~520 m² fehlt) ohne Bauteilzuordnung (ungeklärt).
- Codex lieferte `tools/massliste_tor.py` (Zweig `codex-massliste-tor-1211`, 20e0201a6). Kettenlauf kurz_20261212_091928 (main+Codex): neu schlechter 0, Bauweise 63/66, Tor 10/48 rot = 5 Fehlalarme + Süd-Gegenzeiger 0,0 m (echt) + 4 Traufecken z ±8 cm (ungeklärt, Dach oder Tor?).
- Von mir nachgebessert (Zweig `codex-abn-1212`, fd6113838, gepusht, Worktree `/media/oem/rcdaten/rc-park_wt/codex-abn`): Mond-Pfad, Gegenzeiger als Längen-Untergrenze, Süd gegen_r 0,0→1,57 m (Test rot→grün, `test_massliste_tor` + `test_uhr_variante` grün). Am echten Tor noch NICHT bestätigt.

## Läuft gerade
- Kurzkette `rcpark-kurz-codex1212b` (Basis `codex-abn-1212`), Log `/media/oem/scan/rc-park_daten/job_logs/kurz-codex1212b.log`, ~50 min ab ca. 10:25; Ergebnis neuester Ordner in `/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/`. Prüfen: `systemctl --user is-active rcpark-kurz-codex1212b`; danach `python3 -I tools/lauf_kurz.py <ordner>` und `audit/massliste.json`.
- Monitor b2ucf8gb3 wartet auf JOB_ENDE (läuft nur in dieser Sitzung; nach /clear selbst prüfen).
- Agent ada79487c6d79f2e2 (Brunnen/Fuß Süd, V3) hat nie berichtet; Zweig zurückgestellt.

## Nachtrag 12.12. 14:45 (nach /clear)
- In main + gepusht (Merge 9bc931cbd, Zweig pick-par1212): `hoehen_angleich.py` Basis-Rückrechnung nach INHALT (Belege elemente.json: seite/z_vorher/dz) statt Dateizeit; Klasse „Frische per mtime": fortgeschriebener Stand hatte JSON jünger als STL → Korrektur −x z 9,99 +0,27 m fiel aus dem Bau (Kurzkette 123534, Region NEU West x−8,1 y20,6 z7,8). Beleg: Kurzkette `kurz_20261212_140240` neu schlechter 0, Bestenliste nicht mehr rot, Test rot→grün + Gegenprobe „BASIS UNKLAR". Dazu Kurzkette-Auswertung nebeneinander (nur ab JOB_RAM_MB=9000; ob 140240 wirklich parallel lief, nicht nachgesehen: `auswertung_parallel.json`) und Codex Massliste-Tor/Stand-Fortschreiben (Traufecken grün, 8→4 rot).
- Schnelltest: 4 bekannte Fehler (Befund-Status 86, Doku-Worktrees, stufen_bedarf bestand_tor/konvergenz >= 4400, Werkzeugkopf lauf_kurz.py – Fix liegt im Zweig `massliste-traufe-1212`).
- Offen: Massliste 4 rot = Mond beider Uhren (0 Fotowerte) → Zweig `uhr-mond-1212` (Codex, 13:33, gesichert unter origin/sicherung-zweige/) abnehmen statt neu bauen; Urteil 140240 „nicht vergleichbar" (Baustufen ungleich zum Vorlauf); Martinstor-Regression (9 Dateien, laut Agent) ungeprüft; Schritte 3–5 unten unverändert.

## Nächste Schritte
1. Kette fertig? `python3 -I tools/lauf_kurz.py $(ls -dt /media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_2026* | head -1)`. Erwartet: neu schlechter 0; Massliste nur noch 4 Traufecken rot (Mond/Gegenzeiger grün). Dann Bilder `neben_details.jpg`/`seiten.jpg` + Uhr-Detail ansehen und dem Nutzer schicken (SendUserFile), erst dann Zahlen.
2. Traufecken klären (Dach oder Tor?): `tools/dach_punkte.py`, `modelle/schwabentor-1122/bestand/dach_punkte_schnitt_1129.png`; Codex-Auftrag Nachbesserung Punkt 4. Erst danach `codex-massliste-tor-1211` + `codex-abn-1212` nach main (3d-agent-abnahme / 3d-zweig-einpflegen; Schnelltest-Befund-Status ist bekannt rot).
3. 85 Befunde ohne Entscheidung in `tools/befunde_status.json` triagieren (`python3 -I tools/befund_status.py --pruefen`; `setzen <ID> --status widerlegt|gebaut --beleg …`), damit Schnelltest 0 wird. Dateiänderung im Haupt-Checkout dort ist uncommittet (nicht blind committen).
4. ABW183 per Skript einem Bauteil zuordnen (Element-IDs: STL + `.schritte.npz`, Test-Muster `tools/test_abweichung_zuordnung.py`; nackter `tools/py` scheitert bei cv2 → `/media/oem/scan/venv-seg/bin/python -I`), dann erst Workflow `v3-bauteil` (args {objekt, daten=Kurzkette/daten, bauteile}).
5. Handy-3D mit Punktwolke (Skill `handy-3d`) erst nach echtem Modellfortschritt aktualisieren. Nord-Uhr minute_r 1,77 m (Fotos liefern nicht mehr) offen.

## Entscheidungen des Nutzers
- ✓ Uhr-Fix trotz Schnelltest-Befund-Status nach main (12.12.). ✓ Ordner 081808 löschen (12.12.), 5 älteste Kurzketten (11.12.).
- ✗ `schwab_v3` ist NICHT perfekt (Nutzer 12.12.). ✓ Codex bekommt den Nachbesserungsauftrag (`.claude/auftraege/CODEX_massliste_tor_nachbesserung_1212.md`); ich nehme nur ab. ? CLAUDE.md kürzen (nur Vorschlag).

## Fehler und Lehren dieser Sitzung
- Workflow BL11 kostete ~390k Agent-Tokens für einen veralteten Befund → Gültigkeit vorab per Skript (Memory feedback-tokens-extrem-sparen, Zeile in Doku/projekt/betrieb.md).
- Ich meldete fälschlich „neu schlechter = Fenster f03"; richtig: Bogensteine Rahmenstufe (f03 war Bestand-Tor und alt). Messgerät (Kamera-Pool) wechselt von Lauf zu Lauf (961/962/963/959) → Rückschrittsurteil nur gepaart; Befund für sich.
- Kurzkette verweigert bei < 20,7 GB frei auf rcdaten (zweimal) → vor Start `df`; Löschen von Kurzketten braucht Nutzer-Ja (Hook blockt sonst).
- Worktree-Löschen: nur saubere, mit pgrep geprüft; 3 Agenten-Worktrees (aefda…, aec302…, aad362…) entfernt, Zweige auf origin.

## Wichtige Pfade und Befehle
- Beste geprüfte Basis: Kurzkette `kurz_20261212_015646` (STL darin `repo/modelle/stl/schwabentor-1122_1-87.stl`, ohne Balkendecken-Fix). Archiv-Ergebnisse `/media/oem/rcdaten/rc-park_kurzkette/archiv_ergebnisse_schwabentor-1122/`.
- Sammel-Worktree `/media/oem/rcdaten/rc-park_wt/sammel-1211` (Zweig int-integration-1211a = main-Stand + Uhr-Fix + Nord-Torbogen, BL15 reverted). Alte Workflow-Worktrees `.claude/worktrees/wf_*`.
- Kette starten: `JOB_GPU_MB=2500 JOB_RAM_MB=8300 bash tools/job_start.sh kurz-<X> <log> /media/oem/scan/venv-seg/bin/python -I tools/kurzkette.py lauf --ziel schwabentor-1122 --repo <worktree>`.

## Vorsicht
- Haupt-Checkout: nur `modelle/stl/kaufhaus_grob3_teile/{,lage/}teil_03.stl` (>1 MB, kein LFS) uncommittet — nicht committen (in .gitignore aufnehmen? offen) und `tools/befunde_status.json`. Worktree `codex-abn` nicht anfassen, solange die Kette läuft.
- Root-Platz knapp (~5 GB): vor Jobs `python3 -I tools/vorab_check.py`.
