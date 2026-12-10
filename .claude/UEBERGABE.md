# Übergabe 10.12.2026 21:05
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, Bild + BAUWEISE-Zahl vor jedem Fortschrittssatz (BERICHT-WÄCHTER), Schätzungen = ANNAHME. Nutzer ist sehr ungeduldig, beschimpft mich zwischendurch (rassistische Wörter: einmal klar zurückgewiesen, nicht eingehen, weiterarbeiten). Er will SICHTBAREN Fortschritt am Modell (Brunnen + ausladende Füße fehlen).

## Auftrag
- „Ich will einfach möglichst schnell die Methode verbessern, dass wir aus Fotos ein druckbares 3D-Modell bekommen." / „Bekomme ich endlich ein 3D-HTML … ich meine Neues." / „Die GPU wird nicht genutzt. Seit Wochen sage ich's dir." / „Ich werde deswegen Zeit verlieren" (Platzproblem Root) / „Entscheide du, ich habe gar keine Ahnung."
- Streiflicht/Nacht-Dreh: Nutzer will ihn NACHTS machen, wenn belegt; Entscheidung „A" (Regel Gestalt nur aus Fotokanten bleibt, LiDAR/Laser entfallen).
- Stehend: max 2 Agenten + 1 Kette; Agentenaufträge mit „Planschritt: <ID aus /media/oem/rcdaten/tmp/plan_schleife/plan_befunde_2026-12-10.md>", „Quelle: maschine|kette|tor" (NIE das Wort „Nutzerfund" im Auftrag, Wächter blockt), „BAUWEISE vorher:", „Skill geladen:"; nie idle; Kette nicht parallel mit grosser CPU-Last.

## Erledigt und geprüft
- In origin/main gepusht: (1) Merge `5de948b5f` = Zonen-Tor (Klasse b warnt nur), W5-Fixes (test_kette_urteil Fall 8, testgeraet-Kopf), S04 Ortsprobe (Schalter `--koerper_vorn` AUS), Selbst-Wächter-Test; (2) Merge `6c48f89aa` = P-A Umgang-Eckpfosten (Zweig worktree-agent-a5708c0cb7bbbfb9e). Vor (2) selbst gelaufen: test_umgang_eckpfosten, test_schwellen_beleg, test_nullpaar_waechter, test_methodenmaengel_abdeckung alle rc 0, Merge-Probe konfliktfrei, keine Datei > 1 MB. Schnelltest NICHT 0 (Nutzer „machen, was du willst"): 4 Fehler gemessen vor Merge (77 alte Befunde, Doku Worktrees-Zählung, test_abweichung_zuordnung Daten fehlen, kurzkette_ableiten Last-Flake).
- Zweigentscheidung `int-integration-1210l` in `.claude/zweige_entschieden.json` (Commit c52e0c8d5).
- 3D-HTML aktualisiert (Artifact X1aPyZYN71M9qrPjYZkejf, 18:59): Stand 0 main1206d (grün), Stand 1 „ROT: kurz_173934" (Kurzkette int1210n). Alle 6 Ansichten + 2 Rückschrittstellen angesehen: Unterschied klein, Süd-Konsole rechts am Torbogen fehlt im neuen Stand, Brunnen/Füße nirgends.
- Ordner `_schnelltest_kette` (leer) gelöscht auf Nutzerwort „lösch was weg muss". Worktrees-Aufräumer lief 2x (9 entfernt), Root-Platte 4,4 GB frei (war 1,8).

## Wichtige ehrliche Befunde (nicht schönreden)
- **Bauweise „55 → 62 von 66" ist KEIN Gewinn von heute:** Bezug = Stand 07.12. nach aktueller Zählregel (55); jeder Lauf seitdem kommt auf 62. Lauf kurz_20261210_200352 (main-Kette) hat STL `80b549c09df2` = bitgleich mit kurz_20261210_153506. Die STL von kurz_20261210_173934 (`7a6b9e793c1a`, int1210n) war anders; sie enthielt den Eckpfosten-Zweig (jetzt in main) — ob Süd-Konsole-Verlust davon kommt: NICHT geklärt.
- **Bestenlisten-Messung driftet bei gleicher STL** (6 Regionen ×2–4, „Kante neu 678 m") = Klasse messgeraet_wechsel. Der Zonen-Tor-Pfad erkennt es richtig (0 ROT, 30 geerbt). Drift-Agent a3e109594ed8c2412 (S01) untersucht; Bericht fehlt noch.
- **Brunnen/Füße: Ursache NICHT Kameras, NICHT KT_HIT, NICHT Posen** (S04b/c/e, alles gemessen): Trennschärfe Ort 8 0,30 (V0) / 0,43 (NCC 17x17) < 0,5; Ornament-/Bossentextur sättigt den Kantenabgleich (Kantendichte 1,7× Kontrolle). Quellpunkte ohne Modell dahinter (Teil B): Sackgasse. Finder verwirft Ort 8 still als „fotos" (MM77, Hebel 1: lautes „nicht_messbar" noch NICHT gebaut).
- Streiflicht/Nacht: kein Beleg (S04d, Doku `Doku/projekt/kanten-messen/licht_nacht_s04d_1210.md`, Zweig worktree-agent-a7c12fba403f50660). Kein Dreh jetzt; Pilot (1 Standpunkt, 10 min) nur nach Klärung der Drift; Protokoll mit Erfolgs-/Abbruchkriterium liegt vor (Lampe ≥ 1000 lm, Stativ, Glanzkugel, ab 17:15).
- Kurzkette kurz_20261210_200352: ROT (Erfindung ohne Fotobeleg Tordurchfahrt f00 ANNAHME), 52,6 min (Ziel 10), CPU-lastig, GPU 0 %.
- Meine Fehlmeldungen heute: „+7 Bauteile gebaut" (falsch, s. o.); „Kameras sind die Ursache" (widerlegt); Baustein-Vorschlag für Brunnen/Füße = Spezialteil (Nutzer: „hör auf Spezialteile zu bauen", zurückgezogen). `worktrees_aufraeumen.py --help` führt es wirklich aus.

## Läuft gerade
- Agent a1ca6850473825df0 (opus, B6/B8): GPU-Vollerfassung aller CPU-Stufen ohne GPU, dann teuerste Stufe portieren (bitgleich). Bericht fehlt. Worktree .claude/worktrees/agent-a1ca6850473825df0.
- Agent a3e109594ed8c2412 (opus, S01): Bestenlisten-Drift bei gleicher STL; zuletzt „wartet auf eigenen Job". Bericht fehlt.
- Keine Kurzkette läuft (kurz-main1210o beendet rc=5). Prüfen: `ps -eo etimes,args | grep kurzkette`, `systemctl list-units 'rcpark-*' --no-legend`.
- Worktree `/media/oem/rcdaten/rc-park_wt/eck-1210` (Merge-Worktree, Zweig eck-1210, gepusht als main) und `/media/oem/rcdaten/rc-park_wt/merge-1210o` — saubere Merge-Worktrees, dürfen nach Prüfung entfernt werden.

## Nächste Schritte
1. `ReadNotifications`/Agentenberichte abwarten; je Bericht Abnahme (`3d-agent-abnahme`), nach jedem Bericht `python3 -I tools/worktrees_aufraeumen.py` (erlaubt, ohne Rückfrage; NIE `--help` benutzen).
2. Neue Kurzkette auf main MIT dem Eckpfosten-Merge starten (Worktree z. B. eck-1210): `JOB_GPU_MB=2500 JOB_RAM_MB=8300 bash tools/job_warten.sh kurz-main1210p <log> /media/oem/scan/venv-seg/bin/python -I tools/kurzkette.py lauf --ziel schwabentor-1122 --repo <worktree>` mit `run_in_background=true`, KEIN & oder nohup (Hook). Danach STL-sha gegen 80b549c09df2 prüfen: nur wenn anders gibt es etwas Neues zu zeigen → `handy-3d` (Startstand nur grün, `ansicht_pflicht.py`, jedes Bild ansehen, Artifact-Slug f306bdab-1ebd-4696-b2da-0162822a7376 via Kopie nach /tmp/claude-29999/s/…/scratchpad/viewer/index.html publizieren).
3. Drift-Bericht auswerten; Fix verlangt roten Test zuerst, „Messgerät gewechselt, nicht vergleichbar" statt „neu schlechter".
4. Brunnen: Hebel 1 (lautes „nicht_messbar" + Trennschärfe je Ort in den Finder, Schwellen nur mit Register-Eintrag). Brunnen selbst braucht andere Quelle der Gestalt (Fotos), Entscheidung beim Nutzer, erst nach Drift-Klärung.
5. Schnelltest-Rest: Befund-Status (77 alte Befunde, braucht Entscheidung je Klasse, Plan-Agent), Daten `kurz_20261209_154955` (Generatorlauf mit element_ids nach /media/oem/rcdaten/tmp/s3_idrender/repo), Last-Flake `test_kurzkette_ableiten` (Grenze 10 s).
6. Zweig-Inventur `python3 -I tools/zweige_inventur.py --kurz` (rc 3 → `bash tools/zweige_sichern.sh`).

## Entscheidungen des Nutzers
- ✓ „Ja" Integration/Zonen-Tor nach main trotz Schnelltest ≠ 0 („machen, was du willst"); ✓ „Entscheide du" Eckpfosten-Zweig → gemergt; ✓ „A" (Regel Fotokanten bleibt); ✓ Löschen was weg muss (nur leerer Testordner + saubere gesicherte Worktrees).
- ? Agenten-Worktrees von der Root-Platte nach /media/oem/rcdaten verlegen (Empfehlung, braucht Ja).
- ? Nacht-Dreh nur nach Pilot-Ergebnis; Fotoauftrag für Brunnen/Füße (`tools/foto_auftrag_bauart.py`) noch nicht gelaufen.

## Offene Zweige (nicht in main, mit Zweck)
- worktree-agent-a1ca6850473825df0 GPU-Port B6 (läuft); worktree-agent-a3e109594ed8c2412 Drift (läuft).
- s04-1210 → in main als Merge; s04b-1210 (Trennschärfe-Messung S04b), s04c-1210 (S04c NCC-Messung), worktree-agent-a7c12fba403f50660 (S04d Licht/Nacht, nur Doku), worktree-agent-a55123a105f5e8a43 (S04e Posen, Doku + Skripte): reine Mess-/Doku-Zweige, nichts in main nötig außer Doku-Übernahme (Abnahme offen).
- w5b-1210, int-integration-1210o: in main enthalten.

## Fehler und Lehren dieser Sitzung
- Vor „+N Bauteile gebaut" immer STL-sha gegen Vorlauf prüfen; Bauweise-Differenz gegen alten Bezug ist kein Tagesgewinn (Lehre noch NICHT in Wissensbaum, bei nächster Doku-Pflege in `Doku/projekt/kanten-messen/` eintragen).
- Hypothese „Kameras" kostete Agentenstunden; erst Ursache messen, dann bauen. Agent-Wächter blockt Aufträge mit „Nutzerfund".
- Platz: Root-Platte volllaufen lassen verhindert GPU-Jobs (Platztor 3 GB) → Aufräumer nach jedem Agentenbericht.

## Wichtige Pfade und Befehle
- Plan `/media/oem/rcdaten/tmp/plan_schleife/plan_befunde_2026-12-10.md`; Messdaten `/media/oem/rcdaten/tmp/{s04b_brunnen,s04c_trenn,s04d_licht,s04e_pose,viewer_1210}`; Doku `Doku/projekt/kanten-messen/finder_fuss_koerper_1210.md` (S04–S04e), `licht_nacht_s04d_1210.md`, `versucht_1210.md`.
- Kurzketten `/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261210_*` (urteil.md, kurzkette.log); Job-Logs `/media/oem/scan/rc-park_daten/job_logs/`.
- Python immer `tools/py` (z. B. `tools/py seg …` für Viewer).

## Vorsicht
- Haupt-Checkout /home/oem/git/rc-park ist 21 Commits hinter origin/main und hat ~4200 uncommittete Dateien (u. a. `tools/befunde_status.json`, vom Nutzer/Läufen); `git pull` dort kollidiert → Merges NUR in sauberen Worktrees (z. B. /media/oem/rcdaten/rc-park_wt/eck-1210) und `git push origin HEAD:main`. Diese Übergabe-Datei steht im Haupt-Checkout lokal UND wird über einen sauberen Worktree gepusht; bei Pull-Konflikt lokale Fassung verwerfen.
- Nichts löschen ohne ausdrückliches „Ja" (außer saubere gesicherte Worktrees); `befunde_status.json` nicht anfassen.

## Nachtrag 21:15 (Drift-Agent a3e109594ed8c2412 hat berichtet, Zweig gepusht)
- Ursache der 6 „neu schlechter“ bei bitgleicher STL: Messgerät gewechselt (Kamerapool 452→952, `kameras` 161→231, Regionslänge 688→1689 m), Urteil verglich ungepaart. Nullpaar belegt: Messlatte je Gerät stabil.
- Fix auf Zweig `worktree-agent-a3e109594ed8c2412` (Commits 6fada882b, 8622db8e3, gepusht, NICHT in main): `messgeraet_kennung` in bestenliste_tor.py, `messgeraet_paar` in kette_urteil.py → Ampel UNVERGLEICHBAR statt NEU/BESSER; neuer Test test_urteil_messgeraet_gepaart (vorher 10 rot, jetzt 0), MM77 in methodenmaengel.json. Schnelltest auf dem Zweig: 3 Fehler (Befund-Status, Doku-Worktrees, test_abweichung_zuordnung), keiner aus dem Fix. Alt/neu auf 200352 vs 153506: „neu schlechter 6“ → „0, MESSGERAET GEWECHSELT, 6 Regionen nicht vergleichbar“.
- NÄCHSTER SCHRITT 1 (statt Nr. 3 oben): diesen Zweig per `3d-agent-abnahme` prüfen und in sauberem Worktree nach main mergen (Hinweis: MM77 könnte mit einer anderen MM77-Nummer im Brunnen-Zweig kollidieren, `tools/methodenmaengel.json` prüfen). Übergangslücke: Bezug auf neuen Pool neu setzen (wie M1d) NICHT gemacht.
- Damit gilt für die Brunnen-Frage wieder: Messlatte ist verlässlich, ein Pilot (Nachtdreh) wäre bewertbar.
