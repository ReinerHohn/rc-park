# Übergabe 11.12.2026 01:40
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, Bild + BAUWEISE-Zahl vor jedem Fortschrittssatz (BERICHT-WÄCHTER), Schätzungen = ANNAHME. Nutzer ist ungeduldig und beschimpft mich zwischendurch (rassistische Wörter: einmal klar zurückweisen, nicht eingehen, weiterarbeiten). Er schläft jetzt: NACHTS NICHT FRAGEN, selbst entscheiden, nie idle.

## Auftrag
- „Ich will einfach möglichst schnell die Methode verbessern, dass wir aus Fotos ein druckbares 3D-Modell bekommen." / „Ich will Durchbruch." / „Tu alles, damit du autonom arbeiten kannst, weil ich gehe jetzt schlafen."
- 11.12. Entscheid: Agentenarbeit ist AUSDRÜCKLICH ERLAUBT („Agent schaut sich das wie ein Mensch an, dann können wir das so machen, so viel automatisch ohne LLM wie geht, aber Agentenarbeit ist nicht verboten"). Gestalt weiter NUR aus Fotokanten; Punktwolke nur Gegenprobe/Lage; V3 ist Vergleich, NICHT Wahrheit und nicht ganz maßstabsgetreu; KEINE hartcodierten Faktoren (Maßstab k aus JSON `massstab_quelle`, V3→Kette Skala aus Daten schätzen).
- Kaufhaus war nur ein BEISPIEL (Wert eines Modells ~1000 €). Objekt bleibt SCHWABENTOR („wir bleiben beim Schwabentor").
- Interview 11.12. ✓: Modell RUNDUM gut; neue Fotos vor Ort JA in den nächsten Tagen (Brunnen, ausladende Füße, Lücken); Qualität vor Sparsamkeit (starke Agenten, bis 2 gleichzeitig, auch nachts). Memory `project-entscheidungen-1211-rundum-fotos-qualitaet`.

## Erledigt und geprüft
- In origin/main gepusht (Tests selbst gelaufen, 0 Fehler): Drift-Fix S01 `698b75464` (Messgerät-Kennung, UNVERGLEICHBAR statt „neu schlechter"); B6 `e01308564` (Laufzeit umgang_eckbeleg 302→212 s, rund_huelle ~70→25 s, oeffnungen_wandbild ~82→37 s, `morph_gpu`; Bytegleichheit nur per Tests belegt); B1 `993401019` (Ergebnis-Wiederverwendung, Konflikte kurzkette.py selbst gelöst, 9 Tests grün; echter Beleg steht aus); mehrere Zweigentscheidungen in `.claude/zweige_entschieden.json`.
- Kurzkette kurz_20261210_230349 (gültig, absoluter Pfad): „neu schlechter 0, geerbt 20, besser 11", ROT nur „Erfindung ohne Fotobeleg Tordurchfahrt f00" (bekannt), STL-sha `7a6b9e793c1a` (= Eckpfosten-Stand, ≠ alter main `80b549c09df2`). Frühere Kette 212542 war UNGÜLTIG (Orchestrator-Code aus Haupt-Checkout) → „Rückschritt durch Eckpfosten" ist widerlegt.
- Methoden-Review (wf_216efbca-c04, nur gelesen): 10 Spitzenvorschläge widerlegt/eingeschränkt; Ursache der Sättigung bei Brunnen/Füßen = Textur (Kantendichte 1,7×), NICHT Posen. Gestalt-Commits nur ~3 %. Aussichtsreichster Hebel: Gradienten-RICHTUNG statt Kantenstärke an 3 Fotos (ungeprüft, ANNAHME).
- Rundturm P-J (Agent a77657e7680655cf9, Zweig `worktree-agent-a77657e7680655cf9`, NICHT gemergt, nur Doku+Messprotokolle): Turm fehlt NICHT, „weißer Streifen" = Verdeckung + Abkappungs-Schattierung; echte Abweichung ~20 cm am Anschluss zur Hauptturmwand (Ursache offen). Meine Annahme „Rundturm = größte Lücke" war FALSCH. Fotowahl-Falle: `fotowahl` prüft SfM-Klasse nicht (5 von 6 Fotos „grob").

## Läuft gerade
- Kurzkette `kurz-main1211a` → Ordner `/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261211_011933` (Worktree-Code eck-1210, absoluter Pfad), gestartet 01:19, Ende ~02:10 (ANNAHME). Prüfen: `ps -eo etimes,args | grep '[k]urzkette.py lauf'`, `kurzkette_ergebnis.json`, `urteil.md`, kein „KURZKETTE CODE nicht aus dem Repo"; STL-sha MUSS `7a6b9e793c1a` bleiben (Bytegleich B6/B1), Laufzeit < 50 min, Finder-Zeile `wiederverwendung`.
- Agent afab775d79e823e44 (opus): Abweichungsliste Kette gegen V3 aus gleicher Kamera, V3 per Skala/Lage in Kettenkoordinaten (Faktor aus Daten, nicht hartcodiert), TOP 8 sichtbar größte Formunterschiede mit Bild. Doku-Ziel `Doku/projekt/kanten-messen/abweichungsliste_v3_1211.md`.
- Agent a914426daee9a86de (opus): Fotoauftrag rundum (Brunnen, Füße, verdeckte Seiten): `Doku/projekt/kanten-messen/fotoauftrag_rundum_1211.md` + `modelle/schwabentor-1122/fotoauftrag_rundum_1211.json` + Karte.
- Einmaliger Wecker 03:07 (CronCreate, nur Sitzung; stirbt bei Sitzungsende).

## Nächste Schritte
1. Berichte der zwei Agenten abnehmen (`3d-agent-abnahme`; Bild selbst ansehen), Zweige entscheiden (über sauberen Worktree `/media/oem/rcdaten/rc-park_wt/merge-1210o`, danach im Haupt-Checkout `git checkout origin/main -- .claude/zweige_entschieden.json`).
2. Fotoauftrag-Checkliste dem Nutzer schicken (SendUserFile) und im Chat kurz erklären; er macht den Dreh in den nächsten Tagen, danach Skill `3d-foto-eingang`.
3. Aus der TOP-8-Liste bis zu 2 Bau-Agenten (opus, Worktree, Skills v3-rezept/bauteil-runde) für Teile, die mit vorhandenen Fotos gehen; Teile ohne Foto nur als Fotoauftrag. Auftrag mit „Planschritt: P-J …", „Quelle: maschine" (nie „Nutzerfund"), „BAUWEISE vorher:", „Skill geladen:".
4. Kettenergebnis (kurz-main1211a) prüfen → danach `handy-3d` (neues 3D-HTML, Artifact X1aPyZYN71M9qrPjYZkejf aktualisieren), Bild neben V3 (`modelle/schwabentor-1122/bestand/ZIEL_handstand_schwab_v3__neben_113029.jpg`), Fehlerliste vor Lob.
5. Brunnen/Füße: Hebel 1 (lautes „nicht_messbar" + Trennschärfe je Ort im Finder, MM77, Schwelle nur mit Register) und Gradienten-Richtungs-Messung an 3 Fotos (Skill `versuch-messen`).
6. `python3 -I tools/worktrees_aufraeumen.py` nach jedem Agentenbericht (Platz Root war 3,6 GB, jetzt 6,9 GB frei; GPU-Platztor 3 GB), `python3 -I tools/zweige_inventur.py --kurz`.

## Entscheidungen des Nutzers
- ✓ Agentenarbeit erlaubt; ✓ rundum; ✓ neue Fotos ja; ✓ Qualität vor Sparsamkeit; ✓ Schwabentor (nicht Kaufhaus); ✓ Rundturm-Agent anfangs „Ja".
- ? Termin des Fotodrehs; ? Agenten-Worktrees von Root nach /media/oem/rcdaten verlegen (Empfehlung, braucht Ja).

## Fehler und Lehren dieser Sitzung
- Kette ungültig gestartet (2×): der Job-Starter läuft im Haupt-Checkout → IMMER absoluten Pfad `$W/tools/kurzkette.py` UND `--repo $W`; danach in `kurzkette_ergebnis.json` auf „KURZKETTE CODE nicht aus dem Repo" prüfen. `pkill -f` mit Muster der eigenen Befehlszeile hat meinen zweiten Start getötet (verboten).
- Falsche Vermutung aus einem Bild (Rundturm) und Vergleich gegen den falschen Bestand (24.11. statt V3/bester Stand): erst belegen (Agent-Diagnose mit Kantenüberlagerung), dann bauen.
- Hook „ZWEIG NICHT ENTSCHIEDEN" liest den Haupt-Checkout: Eintrag über sauberen Worktree pushen UND die Datei im Haupt-Checkout per `git checkout origin/main -- .claude/zweige_entschieden.json` nachziehen.
- Der Warter-Wächter blockiert jeden Bash-Befehl, dessen Text das Wort des Kettenstart-Warters enthält: Texte darüber nicht in Befehlen mitschicken (Write-Tool nutzen).
- Lehren stehen in `Doku/projekt/kanten-messen/versucht_1210.md` (Zeile 11.12.) und Memory; Wissensbaum-Pflege `doku-pflege` bei nächster Gelegenheit.

## Wichtige Pfade und Befehle
- Plan `/media/oem/rcdaten/tmp/plan_schleife/plan_befunde_2026-12-10.md` (P-J Rundturm eingetragen); Rundturm-Bilder `/media/oem/rcdaten/tmp/pj_rundturm_1211/`.
- Kettenstart: Skript `tools/job_warten.sh` aus dem Worktree `W=/media/oem/rcdaten/rc-park_wt/eck-1210`, Argumente `<name> <log> /media/oem/scan/venv-seg/bin/python -I $W/tools/kurzkette.py lauf --ziel schwabentor-1122 --repo $W`, Umgebung `JOB_GPU_MB=2500 JOB_RAM_MB=8300`, als EIGENER Bash-Aufruf mit `run_in_background=true` (kein `&`/nohup).

## Vorsicht
- Haupt-Checkout /home/oem/git/rc-park ist weit hinter origin/main mit ~4200 uncommitteten Dateien: Merges NUR in sauberen Worktrees (`eck-1210` für Ketten, `merge-1210o` für Merges), `git push origin HEAD:main`. `tools/befunde_status.json` nicht anfassen.
- Nichts löschen ohne „Ja" (außer saubere gemergte Worktrees); keine Hooks ändern; Nacht nicht fragen.
