---
name: kette-schleife
description: Die Agenten-Schleife (Durchbruch 22.11.2026) - Kettenlauf, Nebeneinander-Bild ansehen, je sichtbarem Befund ein opus-Agent im Worktree (nur Code), Merge-Probe, Merge nur bei Schnelltest 0, naechster Lauf. Verwenden bei "Kette verbessern", "Nacht durcharbeiten", "Modell soll aus der Kette besser werden", "Schleife".
---
Grundlage: `0_DURCHBRUCH_AGENTEN_SCHLEIFE.md` (lesen). Nichts am Modell von Hand messen/bauen. Bild schlaegt Zahl.

1. **Lauf** (immer nur EINER): Skill `langer-job`, `tools/job_start.sh kette-<obj>-<n> ... tools/gesamtkette.py <quelle> --ziel <ziel> [--ab fassaden --bis bauplan]`.
   CODESTAND (28.11.2026, 1128e/f liefen aus main OHNE merge-1128, ~2 h): die Kette stempelt HEAD/Zweig/uncommittete tools-Dateien in Log
   (`CODESTAND DES LAUFS`) und Bericht (`code_stand`) und bricht ab (rc 3, `CODESTAND GESPERRT`), wenn der Checkout weder main noch Integrationszweig ist
   oder ein Zweig aus `tools/integrationszweige.txt` fehlt (`tools/kette_codestand.py`; Ueberstimmen nur bewusst `RCPARK_PREFLIGHT_ZWEIG=0`). Neuer Integrationszweig -> sofort in die Liste.
   Einmaligen Hintergrund-Warter auf `JOB_ENDE` setzen (kein wiederkehrender Cron). Waehrend der Kette rechnet niemand sonst.
2. ⛔ **ZUERST Bestand-Vergleich (HART, Nutzer 24.11.) - Ablauf komplett im Skill `lauf-auswerten`:** `audit/neben_*.jpg` + `seiten.jpg` neben die Bestbilder in `modelle/<obj>/bestand/`
   halten (README dort nennt Lauf/Zeit), Bestand-Tor im Log (`BESTAND`) lesen. Ein Bauteil sichtbar schlechter = RUECKSCHRITT: dem Nutzer
   beide Bilder schicken und so benennen, nichts mergen, Ursache-Agent (git bisect gegen den Bestand-Commit). ZUERST `CODESTAND-HINWEIS` im Log lesen
   (bestand_tor `code_hinweis`: "Lauf ohne Commit X des Bestands") - Codestand-Unterschied ist die erste Ursache, vor jeder Bauteil-Suche. Besser = neues Bestbild ablegen.
   **Auswerten:** `grep -a "ERGEBNIS DES LAUFS\|NICHT in Ordnung\|HANDSTAND\|FEHLER" <log> | tail`, Warnungen mit `FEHLER` im Log lesen
   (abgefangene Codefehler!), `journalctl -k --since <start> | grep -ci oom`. `audit/neben_*.jpg` + `seiten.jpg` ANSEHEN, dem Nutzer
   schicken (SendUserFile) mit Fehlerliste (sichtbar!) und Realitaets-% nach Aussehen. Logbuchzeile.
   Befund je Bauteil erst an der DETAILANSICHT bestaetigen: `audit/neben_details.jpg` (Raster) + `audit/neben_detail_<bauteil>.jpg`
   (Kettenstufe `neben_details`, tools/neben_details.py: beste SfM-Kamera je Bauteil, Profilteile zusaetzlich von der Seite; Wahl in
   `audit/neben_details.json`). Ein festes Nebenbild (Steilblick, Gegenlicht) taeuscht ("Vordach flach, Laterne fehlt" 22.11. war falsch).
   Fehlt die Detailansicht: `tools/py tools/neben_details.py modelle/<ziel>/objekt.json` (CPU, ~5 min, < 1 GB bei 1,4 Mio. Dreiecken). SCHWACH im Bild = verdeckt/kein Fotobeleg, nicht bewerten.
3. **Je Befund ein Agent** (hoechstens 2-3 gleichzeitig): `isolation: "worktree"`, `model: "opus"`, `run_in_background: true`.
   PFLICHT VOR DEM AUFTRAG (24.11.: Bildauswahl, Flaechenmass, Brennweite doppelt gebaut): `python3 -I tools/wissen_suchen.py <Befund in
   eigenen Worten>` + `python3 -I tools/werkzeug_aehnlich.py "<Befund>"`; die TOP-5-Zeilen (Vorlaeufer, ✗-Versuche) WOERTLICH in den Auftrag
   unter "Vorarbeit". Neues Werkzeug braucht die Kopfzeile `Verwandt/Vorlaeufer: ...` (Schnelltest prueft). Fehlsuche -> Synonym in
   `tools/wissen_synonyme.json` + Fall in `tools/wissen_wiederfinden.json`.
   Auftrag: EIN Befund mit Bildpfad/Log/Zahlen; Ursache mit Belegen; generisch als Kettenstufe/Werkzeug + Test + Zeile in
   `tools/schnelltest.sh`; `test_undefinierte_namen` vor Commit; keine Handstand-Werte; Objektordner auf main nicht aendern;
   KEINE Rechenlaeufe waehrend der Kette; nur committen im eigenen Zweig, nicht mergen; Bericht nennt Zweig + Spitze, Fehlerliste zuerst, Realitaets-%.
   Nach JEDER Agentenrunde: `python3 -I tools/zweige_inventur.py --kurz` (Zweig in Integrationszweig mergen oder mit Grund in `Doku/projekt/pipeline/zweige_bewusst.md`).
   Agenten fahren NIE den vollen Schnelltest (24.11.: vier parallele Laeufe, Last 137, alle 1 h im selben Selbsttest blockiert) - nur
   betroffene Einzeltests + `test_undefinierte_namen` + `bash -n tools/schnelltest.sh`, `OMP_NUM_THREADS=4`; voller Schnelltest EINMAL in der
   Merge-Probe. Ab 4 Agenten: Arbeitsbaum per `git worktree add` auf /media/oem/scan/rc-park_tmp (Root-Platz, je Baum 650 MB).
   Baut ein Befund auf einem ungemergten Zweig auf: "ZUERST `git merge --no-ff <zweig>`".
4. **Merge-Probe** waehrend die Kette laeuft: `git worktree add -b merge-probe-<x> /media/oem/scan/rc-park_tmp/merge_probe<n> main`,
   Agentenzweige dort mergen, Konflikte loesen (schnelltest.sh: beide Zeilen), Einzeltests der Agenten. NICHT in main mergen,
   solange die Kette laeuft (sie liest tools/ aus main).
5. **Nach Laufende:** vor dem Merge in main: `tools/ketten_probelauf.sh --rev merge-probe-<x>` = 0 (als Job: `JOB_RAM_MB=7000 JOB_GPU_MB=3000
   bash tools/job_start.sh ketten-probe-<x> <log> bash tools/ketten_probelauf.sh --rev merge-probe-<x>`; vorher `--plan`; einmalig `--grundstand`). Er laesst die
   ganze Kette auf kprobe_kaufhaus (60 Fotos) in einer Kopie laufen: Szenario Cache + Szenario verstellte Code-Staende (Fall 1122za). rc 1 = Ablauffehler
   (veralteter Stand, Handanweisung, Absturz, *_beleg) -> nicht mergen; rc 2 = kein Urteil (Lage o. ae.) -> melden;
   rc 4 = MERGE GESPERRT. HART (Nutzer 24.11.: "sichere das hart ab!"): unmittelbar vor `git merge` in main IMMER `bash tools/merge_sperre.sh` = 0 -
   Exit 1 heisst: der letzte Kettenlauf eines Objekts hatte BESTAND RUECKSCHRITT (tools/bestand_tor.py) oder STUFIGKEIT ROT (tools/stufigkeit_tor.py, Bild audit/stufigkeit_<zone>.jpg; Kettenende rc 6, Zone im Log); nicht mergen,
   Zone + Bild `modelle/<objekt>/bestand/` gegen `audit/neben_*.jpg` melden, Befund-Agent. Keine Umgehung. Dann Probe in main mergen, `bash tools/schnelltest.sh` = 0 Fehler, sonst zurueck + melden; `tools/baum_erzeugen.py`;
   `git pull --no-rebase --no-edit && git push`; gemergte saubere Worktrees entfernen (nie --force); gemergten Integrationszweig aus
   `tools/integrationszweige.txt` streichen; `python3 -I tools/zweige_inventur.py --kurz` (rc 3 -> `bash tools/zweige_sichern.sh`). Naechster Lauf (Schritt 1).
   Integrationszweig nie neu von main abzweigen, solange ein aelterer (merge-*/integ-*) offen ist - den aelteren zuerst hineinmergen (Fall merge-1128e ohne merge-1128).
6. **Abbruch/melden:** zwei Laeufe hintereinander schlechter (Bild oder Zahl), Schnelltest rot, Platz < 15 GB trotz Aufraeumen,
   Loeschen noetig. Kippelt ein Mass von Lauf zu Lauf: zuerst zirkulaere Messung (misst eine Stufe ihr eigenes Vormodell?) suchen.

## Automatisch (04.12.2026, Nutzer: "die Kette soll automatisch starten"; Merge nur bei allen Toren gruen)
`tools/auto_schleife.py lauf --log <kettenlog>` als Job (`JOB_RAM_MB=1500 bash tools/job_start.sh auto-schleife-<x> <log> python3 -I tools/auto_schleife.py lauf --log <kettenlog>`): wartet auf JOB_ENDE, prueft per `claude -p` (lauf-auswerten + Workflow nach-dem-lauf), startet je bestaetigter Klasse hoechstens 2 Agenten (Worktrees unter /media/oem/rcdaten/rc-park_wt), Merge-Tor (Schnelltest + Kurzkette GRUEN + BAUWEISE nicht schlechter), naechster Lauf; nie Duldung. Stoppen: `python3 -I tools/auto_schleife.py stop`. Bericht `/media/oem/scan/rc-park_daten/auto_schleife/bericht_<tag>.md`. Test `tools/test_auto_schleife.py`.
**Erste Quelle der Auftraege (05.12.2026, Methode CLAUDE.md "Der Abweichungsfinder ist der Motor der Schleife"):** nach JOB_ENDE schreibt `tools/abweichung_bilanz.py` die Konvergenz-Messgroesse fort (Summe Schwere der Flecken aus `audit/abweichungen.json`, je Art/Seite; Verlauf `/media/oem/scan/rc-park_daten/auto_schleife/abweichung_verlauf/<objekt>/verlauf.jsonl`), gleicht jeden Fleck gegen den Vorlauf ab (Art + 3D-Abstand <= BUENDEL_M -> gleich/neu/verschwunden, Spur-id) und buendelt Flecken zu Arbeitspaketen (Lage, Art, Fotos, Element oder 'ohne Bauteil = fehlende Geometrie'). Die Pakete (nach Schwere) bekommen die Agentenplaetze ZUERST (Quelle `abweichungsfinder Fleck <spur>`, maschinell); Tor-Klassen aus nach-dem-lauf nur auf freien Plaetzen. Ein Paket mit 2 Agentenlaeufen, dessen Fleck bleibt, ruht ('erschoepft', im Bericht). Konvergenz darf nicht schlechter werden: die Kurzkette hat keinen Finder -> Urteil im naechsten vollen Lauf, schlechter = Fehlerzeile mit den gemergten Zweigen der Vorrunde. Von Hand: `python3 -I tools/abweichung_bilanz.py fortschreiben --lauf <lauf>` bzw. `zeigen`. Test `tools/test_abweichung_bilanz.py`.
