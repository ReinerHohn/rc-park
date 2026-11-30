# Übergabe 30.11.2026 17:45
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Vorher Skill `sitzungsbeginn`. Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, Bild vor Zahl.

## Auftrag
- Hauptziel unverändert: Kette baut Schwabentor automatisch mind. so gut wie V3 (`modelle/PLAN_HANDMODELL_IN_KETTE.md`), Fehler findet die MASCHINE.
- Nutzer heute: „Ja, den Selbstverbesserungsassistent bitte einbauen." → erledigt (s. u.).
- „Wir brauchen einen Wächter, der merkt, wenn die CPU-Grenze wieder runterrutscht." → erledigt.
- „Wir müssen deutlich schneller werden." / „Gehst du den großen Brocken jetzt endlich mal an?" / „GPU wird gar nicht genutzt".
- „wie so eine CPU-Pipeline die einzelnen Schritte stapeln, dass wenn die CPU was macht, kann die GPU schon was am nächsten Schritt machen"
- „alles in einzelne Arbeitspakete aufgliedern, Abhängigkeiten reinschreiben … Lücken am optimalsten füllen. Das muss ein Agent machen." → Spez `Doku/projekt/pipeline/planer.md`.
- Meine Schätzung an den Nutzer: Kette 188 → realistisch 100–115 min (CPU-Fix −30, Generator −18, Dach −5, Planer/Fließband −20…−35, UH1 +3); Schranke ~45 min (kette_grenze, RAM bindend).

## Erledigt und geprüft
- Selbstverbesserung (81957c173, 1981fb084, 211279264, 2de364e65): `.claude/hooks/agenten_waechter.py` (PreToolUse Agent: Quelle maschinell, BAUWEISE vorher, Skill geladen, max 3, Leck verdeckte Liste; live verweigert getestet), `bericht_waechter.py` (Stop), `tools/befund_status.py` + `tools/befunde_status.json` (24 h-Frist, Schnelltest), `tests/test_selbst_waechter.py` grün. Memory MEMORY.md 82→17 Zeilen, Rest in archiv_index.md.
- CPU-Deckel: MSR-PL2 stand seit 28.11. 23:38 auf 31 W (Paket exakt 31,0 W, 63 °C, Lüfter 0). Regler prüft jetzt PL2 (806934d25); Nutzer hat sudo ausgeführt; gemessen 85 W, 83 °C. Untersuchung `modelle/CPU_LEISTUNG.md` §7 (wahrscheinlich hp-wmi AC-Ereignis → Werkswerte; WMI 0x29 vertauscht PL1/PL2 – gemessen). Wächter `tools/cpu_deckel_waechter.py` als User-Dienst `cpu-deckel-waechter` + UserPromptSubmit-Hook `cpu_warnung_hinweis.py` + `hpwmi_pruefen.sh` PL2-Prüfung (01b186388, f9319a3c0). Wirkung: Stufen-Median gedeckelt ×1,22; Kurzkette 19,5 → 9,0 min (Log kurzkette-1130c).
- Abweichungsfinder Runde 2 auf main per cherry-pick (9f64d22b9, 1166adbb7), NICHT der ganze Zweig (enthielt ungeprüftes integ-1130n). Test ALLE OK. Verdeckte Liste Lauf 2: klar 2/10, schwach 3/10 (kein Gewinn) – Zählung in der verdeckten Datei.
- Generatorprofil (Messkopie `/media/oem/rcdaten/tmp/genprofil_1130`, `zeilenzeit.py`, `gen_c.log`): Bau 213 s = stl_schreiben 99 (manifold TBB 975 %, kneifkanten nur ~15 s), anbauen/Relief-Vorbereitung 67 (jeder Bau neu, zwischenstand() nie genutzt), aushoehlen 20, linien 15.
- Befunde neu: LZ1 (GPU 72 % ungenutzt, in_arbeit), UH1 (Uhr-Variante entscheidet seit 29.11. 21:25 auf veralteter Messung – bestätigt: F1 0.1736/0.1938 identisch in 1129d/1130a/1130b), AF1 (Finder ohne Bauteilnamen, Vordergrund-Verdeckung), AW1 (Wächter zählt per SendMessage wieder aufgenommene/wartende Agenten nicht).
- Agent-Zweig `worktree-agent-a45104f3f74e5e8d6` (GPU/LZ1, ungemergt): Dachstufe bitgleich 3,4–3,8× (c6eb18175), uhr_variante --stand_ist_raster (d07c020ab), laufzeit_bericht GPU-ANTEIL ROT (78bfa05fc), Logbuch (d12d0f9e5). Voller Schnelltest dort NICHT gelaufen.

## Läuft gerade
- Job `rcpark-kurzsammel-1130` · Log `/media/oem/scan/rc-park_daten/job_logs/kurzsammel-1130.log` · Prüfen `grep -E '^SAMMEL|JOB_ENDE' <log>`. Stand 17:40: a_laufzeit BLEIBT, b_tuer_galerie BLEIBT (vorbau_f00 +0,144, f04_3 +0,017), c_verdachung BLEIBT (kein Urteil – Messung sieht Verdachung nicht, vor Zählung prüfen); d Dach, e Wand offen.
- Agent Kurzkette (Worktree `.claude/worktrees/agent-a3515199e794d0edf`): Sammel-Kurzkette, danach Fließband CPU-Bau/GPU-Messung in `kurzkette.py sammel`.
- Agent GPU/UH1 (`.claude/worktrees/agent-a45104f3f74e5e8d6`): UH1 als Klasse (Frische-Prüfung per Eingabe-Hash für alle Mess-Caches).
- Agent Parallelisierung (`.claude/worktrees/agent-a85885589ae8d8f03`): wartet auf Kettenplatz für Spur-Lauf (RCPARK_STUFEN_SPUR=1) → Paketliste für Planer; dazu Generator-Cache Relief-Vorbereitung + Vektorisierung aushoehlen/linien + Fließband asynchrone Tore. Keine neuen Ad-hoc-Gruppen.
- Nach /clear sind Agenten nicht ansprechbar → Zweige per `git log`, Berichte/Ergebnisdateien lesen.

## Nächste Schritte
1. `grep -E '^SAMMEL|JOB_ENDE' /media/oem/scan/rc-park_daten/job_logs/kurzsammel-1130.log` – grüne Zweige (Skill 3d-agent-abnahme → 3d-zweig-einpflegen) nach main; Nebeneinander-Bild an Nutzer.
2. Ersten freien Agentenplatz: PLANER-Agent nach `Doku/projekt/pipeline/planer.md` (Datengrundlage = Spur-Lauf des Parallel-Agenten). Danach AF1, AW1, Kurzketten-Rückschritte (Tür Nord f04 „zu gross“ in schlitze_wandbild, f01 Süd, f03 West, linie_band f00).
3. GPU-Zweig a45104 + UH1-Fix abnehmen (Gleichheitsbeleg, Schnelltest), dann mergen.
4. Voller Kettenlauf mit allen Beschleunigungen (Bestand-Tor vs 1129a, Bild, 3D-HTML https://claude.ai/artifact/513TT1t5FiNKdwY26QCFiR); Laufzeit vs 1130b und vs Schätzung melden. main erst danach pushen.
5. Befund-Frist: BL* (13:30) werden morgen 13:30 rot → vorher entscheiden (gebaut+Messung / widerlegt+Foto).

## Entscheidungen des Nutzers
- ✓ Selbstverbesserungs-Paket eingebaut. ✓ 3 Agenten + 1 Kette (nach CPU-Fix, 16:45). ✓ Ablaufplaner als Agent. ✓ Fließband CPU/GPU. ✓ Kein GPU-Zwang für Bildmasken (Kernverteilung ok).
- ✓ ollama-Dienst abgeschaltet (30.11., disable --now); CUDA-12-Libs in /usr/local/lib/ollama bleiben (global_mapper_lauf.py).
- ? Linger für cpu-deckel-waechter (`sudo loginctl enable-linger oem`) – optional.
- ✓ 26 gemergte saubere Worktrees + Zweige entfernt (30.11.); offen: 4 gemergte mit uncommitteten Aenderungen.

## Fehler und Lehren dieser Sitzung
- CPU 2 Tage auf 31 W: Regler prüfte nur PL1 → Lehre: Ergebnis (Watt unter Last) messen, nicht Einstellung (CPU_LEISTUNG.md §7, Memory cpu-leistung-limit-25w).
- Mess-Cache ohne Frische-Prüfung (UH1) blieb 2 Tage unbemerkt; Klasse in Arbeit.
- Mein befund_status hatte `--id` dokumentiert, nicht gebaut (behoben a4d83fba1). Agenten-Wächter zählte falsch (AW1). Erst-Profil schrieb lazy manifold-Zeit kneifkanten zu (korrigiert mit Zeilenzeit).
- Agent-Zweige können ungeprüfte Fremdcommits tragen (Finder enthielt integ-1130n) → nur eigene Commits cherry-picken.

## Wichtige Pfade und Befehle
- Befunde: `python3 -I tools/befund_status.py liste|--pruefen|setzen <ID> --status gebaut|widerlegt --beleg ...`
- Agentenzählung: `python3 .claude/hooks/agenten_waechter.py liste|eintragen <id> <typ>|leeren`
- CPU: `python3 -I tools/cpu_deckel_waechter.py --einmal`; Warnlog `/media/oem/scan/rc-park_daten/cpu_warnungen.log`.
- Schranke: `python3 -I tools/kette_grenze.py --bericht /media/oem/scan/rc-park_daten/schwabentor-1122/gesamtkette_bericht.json --auslastung .../auslastung/kette-schwabentor-main-1130b.jsonl`
- Kurzkette Bilder: `/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261130_155744/repo/modelle/schwabentor-1122/audit/neben_details.jpg`

## Vorsicht
- main 53+ Commits voraus, NICHT gepusht (Regel der Vorsitzung: erst nach Kettenlauf ≥ 1129a); Agent-Zweige ungepusht.
- Arbeitsbaum main absichtlich schmutzig (kaufhaus_grob3, martinstor) – nie `git add -A`/stash ohne Pfad.
- Verdeckte Liste `~/.claude/projects/-home-oem-git-rc-park/verdeckt_abnahme_1130.md` – nie an Agenten (Hook prüft Leck).
- Root-Platte ~6,6 GB frei (Grenze 15) – Großes nach /media/oem/rcdaten.
- Messkopie genprofil_1130 (1,5 GB) nach Auswertung löschen oder auslagern.
