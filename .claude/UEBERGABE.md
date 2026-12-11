# Übergabe 11.12.2026 ~14:00
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, BAUWEISE-Zahl + Bild vor Fortschrittssatz, Schätzungen = ANNAHME. Nutzer beschimpft gelegentlich: einmal knapp zur Kenntnis nehmen, weiterarbeiten. **Guthaben knapp (11.12.): wenig Tokens, ohne Qualitätsverlust; höchstens 1-2 Agenten.**
Volle Analyse: `Doku/projekt/pipeline/analyse_nacht_1210_1211.md`; lokales Modell + Workflow: `Doku/projekt/pipeline/lokal_llm_workflow.md`; Agenten-Anleitung: `.claude/rules/workflow-werkzeuge.md`.

## Auftrag (Nutzerworte 11.12.)
- „Von 0 auf ein Hybridmodell nach V3-Art … oder das aktuelle Modell nach der Methode verbessern." „Schau dir an, wie V3 gemacht wurde, diese Methode will ich haben." „Auf alles anwenden." Brunnen weglassen. Wolke/Wandbild/Sweep (3 Wochen Arbeit) nutzen.
- Dann: „Richtet es so ein, dass im Workflow überall, wo es geht, kostenlose lokale Modelle verwendet werden", „viele Skripte, viel lokaler LLM, so wenig Token wie möglich, keine Qualität verlieren", „Workflow nutzen, aber erst noch schauen, wie wir ihn sparsamer hinbekommen. Alle Hebel sind erlaubt."
- Ziel: druckbares Schwabentor H0, rundum; Gestalt NUR aus Fotokanten (Wolke/LoD2/DOM1 nur Veto).

## Erledigt und geprüft
- V3-Bauweise der Uhr selbst nachgelesen (`modelle/schwab_v3_gen.py` Z. 141-149, 227-228; MASSNACHWEIS Z. 38-47): Wandebene aus Foto-Peilung -> Masse auf der Ebene -> Baukasten `bauteile.Wand.zifferblatt`; Ringhöhen/Uhrzeit sind auch bei V3 ANNAHME. Memory `feedback-v3-erst-generator-lesen`.
- Gemessen (gepaart, `restkarte_vergleich`): Galerie Nord GLEICH (Zweig `worktree-agent-a15d2cc42f9d554bb`, Knaggen stehen), Dachfuß SCHLECHTER x3 verworfen (`…aad362c025fe75935`, nur Doku), Uhren Tor ROT (`…aefda46ef15489390`, Commit cbb97d96d; F1 Nord 0,112->0,189, Süd 0,348->0,266; Finder gesamt 57,56->62,28), Sammel-Kurzkette 081808 ROT (nicht gemergt, Nullpaar offen). Keiner gemergt, BAUWEISE 62/66 (Werkzeug im Worktree 63/66).
- **Hebel gefunden (Wandebenen-Abgleich, Zweig `worktree-agent-aec302c47b5aa58ea`, Commit 179abd570):** Kette baut je Seite EINE lotrechte Wand, gemessen ist ein Anzug. Gemessen-minus-gebaut: Nord z10/20/30/35 = -0,02/-0,09/-0,16/-0,20; West -0,04/-0,10/-0,16/-0,19; Süd -0,04/+0,01/+0,06/+0,09; Ost ~0. Uhr/Galerie/Umgang/Fenster über z~25 schweben Nord/West 0,16-0,20 m. Eigene Peilung nur grobe Gegenprobe (Unsicherheit 0,2-1,2 m).
- Mit Beleg auf origin/main: `tools/lokal_llm.sh`, `lokal_beschreibe.py`, `gepaart_messen.py/.sh`, `vorab_check.py`, `bild_klein.py` + Tests (`test_lokal_beschreibe`, `test_workflow_werkzeuge`, im Schnelltest), Workflow `.claude/workflows/v3-bauteil.js`, Regel `.claude/rules/workflow-werkzeuge.md`, Doku. Qwen2.5-VL-7B (Apache-2.0) auf `/media/oem/rcdaten/ollama` (~6 GB), Server aus.
- Lokaler Test (4 Fotos): NUR `sichtbar` verlässlich; `ausrichtung` falsch ('frontal' für schräg von unten), Oberleitungen übersehen. Nutzung: nur sichtbar-ja/nein-Filter.
- GPU-Befunde `GPU-schwabentor-1122_gen.py`, `GPU-ebenen_abweichung.py`: geduldet bis 2026-12-13 (Nutzerzitat Sparen).
- UNGEPRÜFT: der Workflow `v3-bauteil.js` ist NIE gelaufen (kein node zum Syntaxtest); `tools/v3_bauweise.py` nur von Hand getestet (kein Test, nicht im Schnelltest).

## Läuft gerade
- Wandanzug-Agent `af441c4e80bdb937e` (opus): `turm_vektor` baut w(z) aus dem Fotokanten-Anzug statt lotrechter Wand, Anbauteile lesen die Wandlage in ihrer Höhe, Schalter RCPARK_WANDANZUG=0 = alter Stand. Zweig `worktree-agent-af441c4e80bdb937e` hat schon 1 Commit (nach origin/sicherung-zweige gesichert). Job `gepaart-wandanzug` (Dienst `rcpark-gepaart-wandanzug`, Log `/media/oem/scan/rc-park_daten/job_logs/gepaart-wandanzug.log`, Ende = `JOB_ENDE rc=`), Ergebnis `/media/oem/rcdaten/tmp/wandanzug_1211/mess/gepaart_wandanzug.json`. Bericht kommt per SendMessage/Handback. Prüfen: Log + Ergebnis-JSON (urteil), Bild Nord/West oben (Uhr/Galerie) selbst ansehen.

## Nächste Schritte
1. Wandanzug-Bericht prüfen (3d-agent-abnahme): gepaart besser/gleich -> Zweig sammeln; schlechter -> verwerfen mit Ursache (Dachfuß-Lehre: Bild ist kein Beweis). Danach Uhr (Zweig …aefda46ef15489390) auf der Anzug-Wand erneut messen: Nord-Versatz Scheibe/Wand sollte verschwinden, Zeiger-/Sonne-/Mond-Maskierung ist schon im Zweig.
2. Workflow sparsamer umbauen (Plan, noch NICHT umgesetzt): statt 6 Agenten je Bauteil nur 2 (Bau-Agent besitzt die Messschleife, bis 2 Runden; ein Skeptiker nur bei nicht-schlechter). Vorab-Check, V3-Bauweise (`python3 -I tools/v3_bauweise.py <Stichwort>`, uncommittet im Worktree `/media/oem/rcdaten/rc-park_wt/doku-1211`, vor Nutzung committen + Test), Fotos und Messung laufen als Befehle im Bau-Agenten. Begründung: jeder Agent bekommt die lange CLAUDE.md; Mess-Agent verliert Kontext zwischen Runden.
3. Danach Workflow zum ersten Mal wirklich laufen lassen (Nutzer: „Workflow nutzen"), erstes Bauteil Tordurchfahrt P-G (Befunde BL15, BL4, BL10, ABW68, TOR150, KET127; flache Balkendecke statt Tonne, Buckelquader). Aufruf per `scriptPath` auf `…/doku-1211/.claude/workflows/v3-bauteil.js` (Haupt-Checkout hat die Datei nicht), args `{objekt:'schwabentor-1122', daten:'/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261211_065609/daten', bauteile:[...]}`. Fehler beim ersten Lauf erwarten.
4. Gute Teile (Galerie gleich, Uhr nach Anzug, Wandanzug) in EINE Sammlung, EINE Kurzkette (Rechenzeit), dann 3D-HTML (Artifact X1aPyZYN71M9qrPjYZkejf zeigt noch main1206d + Süd-Bogen) + Bild neben Bestand.
5. GPU-Port der zwei geduldeten Werkzeuge (sonnet) bis 13.12. oder Frist begründet verlängern.
6. Uhren: Wandbild neu auswerten (Kette misst d 5,04/4,98 m, Fotopunkte 5,14/5,13 m -> Goldmaske zu klein); Ziffern einzeln wie V3 nachziehen.

## Entscheidungen des Nutzers
- ✓ V3-Methode als Bauweg (Hybrid), Brunnen weglassen, Qwen2.5-VL-7B auf rcdaten laden, Workflow mit lokalem Modell + Skripten bauen, Workflow danach nutzen.
- ? Ob die V3-Uhr direkt als Vorlage übernommen werden darf (Regel Gestalt-aus-Fotokanten verbietet es; Nutzer hat nicht entschieden).
- ? Brunnen-Worktree `agent-ada79487c6d79f2e2` (14 ungesicherte Dateien, Zweig gesichert): löschen nur nach „Ja".
- ? Neue Fotos vom Nutzer (Brunnen/NO-Fuß, Nord-Vorbau von unten; Obergeschoss-Ecken z 20-35 aus >= 3 Standpunkten >= 25 m, Tele) kommen nach „weiter" (Skill 3d-foto-eingang).

## Fehler und Lehren dieser Sitzung (Details in der Analyse)
- V3 vor den Aufträgen nie gelesen; Bild ist kein Beweis (Dachfuß); Finder-Skript kopierte alte `abweichungen_liste.json`; Root < 3 GB blockierte Jobs; Worktree-Sperre PID 37011 war die EIGENE Sitzung; Agent überschrieb 4 Dateien in `eck-1210/tools` (restauriert); lokales Modell zu schwach für Ausrichtung; zu hohe Zeitschätzungen ohne Nachsehen; Chart-Werkzeug sinnlos aufgerufen.
- Lehren im Memory `feedback-v3-erst-generator-lesen`, Wissensbaum `Doku/projekt/pipeline/analyse_nacht_1210_1211.md`.

## Wichtige Pfade und Befehle
- Messordner `/media/oem/rcdaten/tmp/{galerie_pc_1211,pa_1211,uhr_punkte_tor,wandebenen_1211,wandanzug_1211,lokal_test}`; Kurzketten `/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/`.
- Gepaart messen: `bash tools/gepaart_messen.sh ALT.stl NEU.stl TAG AUS DATEN` (eigener Bash-Aufruf, run_in_background=true). Platz: `python3 -I tools/vorab_check.py`. Lokales Modell: `tools/lokal_llm.sh start|stop`.
- Doku-/Merge-Worktree `/media/oem/rcdaten/rc-park_wt/doku-1211` (von origin/main, push `git push origin HEAD:main`). Root ~4,9 GB frei, rcdaten ~8,3 GB frei (beides knapp).

## Vorsicht
- Haupt-Checkout hinter origin/main und schmutzig: nicht mergen, nicht `git add -A`. Keine fremden Worktrees beschreiben. Ungemergte Zweige: Galerie, Dachfuß (nur Doku), Uhren, Wandebenen (Messwerkzeug + audit-JSON), Wandanzug, int-integration-1211a (rot), Brunnen. Schnelltest hat bekannte fremde Fehler (Befund-Status, Doku-Budget kanten-messen.md, test_abweichung_zuordnung, Platz) — vor Push nicht neu gelaufen.
