# Übergabe 18.12.2026 18:20
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, Bild vor Zahl, Schätzungen = ANNAHME, Uhrzeit nur per `date`, KEINE Zeitprognosen ohne Messung (kurzkette.log ist NICHT chronologisch: Fliessband parallel, Logzeilen-Abstände ergeben Fehlwerte).

## Auftrag
- Nutzer 18.12.: „Und das war mit dem Cache hast du schon wieder vergessen. Mach das auch noch." · „suche bitte weitere solche Fehler, wie dass wir keinen Cache anlegen, die uns die Geschwindigkeit kosten" · „starten wir nach Lauf 2 gleich Lauf 3 und 4, damit wir mehr Cache-Nutzen haben?" · „Wann kommen wir zu einer Bodenbildung … 3D-Modell fast fotorealistisch" → „Abschlusskante, ja."
- Ziel: Kette schneller (mehr Versuche/Tag), Abschlusskante (messbares Fertig-/Bodenkriterium), Schwabentor mindestens V3-Niveau.

## Erledigt und geprüft
- Zweilauf `kurz-int1218n-zwei` (Worktree `/media/oem/rcdaten/rc-park_wt/int1218n`, Fix cc9497caf) fertig: Lauf 1 16:20:54–17:19:22 (58 min, 0 Treffer/72 gerechnet), Lauf 2 17:19:22–18:10:46 (51 min, 15 Treffer/57 gerechnet; gemessen aus `kurzkette.log`-Zählung STUFEN-CACHE). Haupt-STL `schwabentor-1122_1-87.stl` sha 11b92e5a867c in BEIDEN Läufen = bitgleich (auch uhr_variante vektor.stl, uhr_f01.stl). Beide rc 9 mit denselben 3 Fehlern: `bauplan_oeffnungen_aussen`, `bestand_rueckschritt` (fenster f03 West fehlt ggü. Bestand), `bauweise_ergebnis` ROT (61 < Bezug 64; #122 Rückwand ungemessen) = Rückschritt, NICHT als Fortschritt melden, nicht mergen.
- Workflow-Analyse Cache-Fehltreffer (nur gelesen): (a) 20 Fließband/Vorziehen-Stufen schreiben NIE einen Cache-Eintrag (gesamtkette.py ~Z.291 „keine zweite Spur"), und ihr cmd enthält Zufalls-Temp-Namen `fliessband_vz_*` → Schlüssel je Lauf anders; (b) 21 In-place-Stufen bleiben „unbestätigt" (4 von 29 bestätigt), Eingaben wie `schleife_korrekturen.json` ändern sich; Bestätigung NICHT lockern, Zustandsdateien NICHT aus der Prüfung nehmen (Skeptiker: falscher Treffer = altes Modell ohne Rechnung).
- Cache-Fix gebaut: Zweig `cache-fliessband-1218`, Commit `a1a4c3bf3`, gepusht, NICHT in main. Dateien: tools/stufen_spur_cache.py, tools/vorziehen.py, tools/test_stufen_cache_fliessband.py (neu), tools/schnelltest.sh, Doku/projekt/pipeline/stufen_graph.md. Tests einzeln grün (Skeptiker nachgelaufen). KEIN Echtlauf-Beleg (Tests mit handgebauter Spur); offen: Overlay-lowerdir-Eingaben gehasht? Block-Glieder j>0 ohne Eintrag.
- Abschlusskante-Plan: `/media/oem/rcdaten/tmp/abschlusskante_1218/plan.md`. Kern: absoluter Restwert (Mittel 0,376 m/Foto, Median ~0,25) taugt nicht als Fertig-Schwelle (flach 12.–17.12.; 30 cm falsche Westwand nur +0,025 m); Messgerät gewechselt (Finder 6d876e0a4b0c→8ca522951619, −0,0136 m bei gleichem STL); Positivkontrolle gilt nur fürs alte Gerät a76d78c6053d; Bau-Rauschband nicht belegt (n=1). Bedingungen A–D (gepaarter Delta im Bau-Nullband, kein ROT, keine offenen Flecken, Steigung letzter k=3 gepaarter Schritte im Rauschband), k erst nach ≥5 gepaarten Schritten. Zeitprognose: nicht belegt.
- Zweigbefunde entschieden und gepusht: randzone-eckquader-1218, worktree-agent-ac73e587…, a25506bd…, ad0ffb80… (alle in origin/main, `.claude/zweige_entschieden.json`).

## Läuft gerade
- Workflow `wg7v6nisv` (Zeitfresser-Suche, nur lesen, 2 Richtungen + Skeptiker). Ergebnis kommt als Task-Notification; sonst `journal.jsonl` unter `/home/oem/.claude/projects/-home-oem-git-rc-park/303537ec-ba51-465b-89d0-9b66cedafa8b/subagents/workflows/wf_eb9533c2-ce0/`. Falls nach /clear verloren: Skript `…/workflows/scripts/geschwindigkeitsfresser-suche-wf_eb9533c2-ce0.js` mit `resumeFromRunId wf_eb9533c2-ce0`.
- `rcpark-steinrelief-alle6p` (Agent ad0ffb80, Prüfbau mit Steinrelief V3-Weg; belegt RAM). Messordner `/media/oem/rcdaten/tmp/steinrelief1218/`. Agent meldet per Watcher.
- Lauf 3+4 (eingefrorener Code, ohne Fließband-Fix, misst In-place-Bestätigung in Lauf 3, Treffer in Lauf 4) SOLLTEN automatisch starten: `job_start.sh kurz-int1218n-34` wartete (RAM-Buchung, 9000 MB) als Hintergrund-Bash dieser Sitzung (Task b34x40ddp) und stirbt evtl. mit /clear. PRÜFEN: `systemctl --user list-units 'rcpark-kurz-int1218n-34*'` und `ls /media/oem/scan/rc-park_daten/job_logs/kurz-int1218n-34.log`. Wenn nicht aktiv: neu starten (nur wenn `alle6p` fertig/RAM frei): `RCPARK_GPU_MB=2500 RCPARK_RAM_MB=9000 JOB_GPU_MB=2500 JOB_RAM_MB=9000 bash tools/job_start.sh kurz-int1218n-34 /media/oem/scan/rc-park_daten/job_logs/kurz-int1218n-34.log bash /media/oem/rcdaten/tmp/zweilauf34.sh` (Skript wartet selbst auf JOB_ENDE von Lauf 2, das schon da ist).

## Nächste Schritte
1. Jobstatus Lauf 3/4 prüfen/starten (s. o.). Nach Lauf 3: je Lauf Treffer, Gründe nach Klasse (In-place bestätigt?), Dauer, STL-sha; als CACHE-Zeile melden.
2. `lauf-auswerten` für Lauf 2: `audit/neben_*.jpg` neben `modelle/schwabentor-1122/bestand/` ansehen, BEIDE dem Nutzer schicken (SendUserFile), fenster f03 West einordnen (Rückschritt-Ursache; Lauf 1 hatte ihn auch → Ursache-Agent, nicht mergen).
3. Zeitfresser-Workflow auswerten; Rangliste nach GEMESSENEM Gewinn; Cache-Bilanz am Laufende (Treffer/Rechnungen je Grund) + Test „viele Stufen ohne Eintrag = rot" bauen (Klasse „stiller Beschleuniger wirkt nicht", Skill klassen-absicherung; Nutzer 17.12. wollte Wirksamkeit als Zahl im Lauf).
4. Fließband-Fix: in Integrationsworktree holen, Paarlauf (2 Läufe), Treffer je Grund + `tools/lauf_bitgleich.py`; nur bei bitgleich und ohne Rückschritt nach main (main gesperrt seit 12.12., Sammelwechsel 1x/Tag; Fix cc9497caf ist reines Werkzeug).
5. Abschlusskante: neue Positivkontrolle (8 Dosen wie posk1217 auf Gerät 8ca522951619 + ≥10 Bau-Nullpaare + Placebo, ~320 s/Finderlauf gemessen, Gesamtdauer nicht gemessen) als EIN Job ohne parallele Kette; Zerlegung Restwert-Boden (Kappe 4 m, 1953/5287 unbelegte Zellen, Phantome); V3 mit demselben Gerät messen.
6. Steinrelief `alle6p`: Wahlbild V3 | alle5 | alle6p, relief_lage_tor, Putzprobe, Abnahme. Fotoauftrag erzeugen (Nutzer „ja"): `python3 -I tools/foto_auftrag.py schwabentor-1122 <ordner> <aus>` für Brunnenbecken (4 Schrägansichten Kniehöhe, ohne Fahrräder + Draufsicht Rand) und SW-Anlauf/Süd-Fußlinie.
7. Offen früher: Bestenliste aus kritischem Pfad, Gesims f01, KET198/199, WER200/201, Teller-Krempe, Süd-Uhr, Rückwand #116, Haube-Rückschritt 1217t, Süd-Balken, glatte West/Ost, Codex Maßübergabe Uhr; Farbe/Material je Bauteil (Vorbereitung Farbsplit, erst nach Modellpassung).

## Entscheidungen des Nutzers
- ✓ Abschlusskante bauen (18.12.). ✓ Cache-Fix mit Fließband (18.12.). ✓ Lauf 3 und 4 direkt nach Lauf 2 (18.12., Frage bejaht, von mir mit eingefrorenem Code eingeplant). ✓ Fugenform Rampe; Fotoauftrag erzeugen; Modell zuerst, kein Probedruck, später Farbsplit; Cache zuerst, dann Gesims.
- ? Sockel unter z 1,41 aus Picks (ANNAHME) behalten? ? Bestenliste „nur Hinweis" (nicht umgesetzt). ? Wann Fliessband-Fix nach main (nach Bitgleich-Paarlauf).

## Fehler und Lehren dieser Sitzung
- Cache-Treffer-Zahl falsch eingeordnet: erst „46 von 111", richtig 57 von 72 gestartete Stufen (111 = Prüfstufen am Laufende). Eigene Zeitmessung aus Logzeilen-Abständen war Unsinn (86000 s) → verworfen.
- Fehlende Cache-Einträge (20× „keine zweite Spur" je Lauf) standen im Log, niemand zählte sie; Wirksamkeit als Zahl am Laufende fehlt (Lücke gegenüber Nutzerwunsch 17.12.). Ersten Cache-Fehler (wechselnder Laufordner im Schlüssel) fand erst der Zweilauf.
- Ich nannte den Zweilauf zuerst „Volllauf"; er ist eine Kurzkette (72 Stufen gestartet).
- Skeptiker-Hinweis „STL f669ecd2 2900 Byte größer" stammte von einem Zwischenstand; im Endergebnis beider Läufe ist der STL identisch.
- Hook-Zweigbefunde wiederkehrend: Zweige früher in `zweige_entschieden.json` eintragen.

## Wichtige Pfade und Befehle
- Läufe: `/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261218_162119` (Lauf 1), `…_171934` (Lauf 2). Log `/media/oem/scan/rc-park_daten/job_logs/kurz-int1218n-zwei.log`. Zählung: `grep -c "STUFEN-CACHE.*TREFFER"` / `…rechnen` in `kurzkette.log`; gestartete Stufen `grep -cE "^\[[0-9:]{8}\] [a-z_0-9#]+:"`.
- Cache-Code `tools/stufen_spur_cache.py` (schluessel ~Z.64, suchen ~Z.119, In-place ~Z.207). Fließband `tools/vorziehen.py`, `gesamtkette.py` ~Z.291.
- Workflow-Skripte unter `/home/oem/.claude/projects/-home-oem-git-rc-park/303537ec-ba51-465b-89d0-9b66cedafa8b/workflows/scripts/`. Viewer 3D-Seite `X1aPyZYN71M9qrPjYZkejf` nur mit Stand überschreiben, der Süd mindestens so viel zeigt wie 13:26.

## Vorsicht
- main gesperrt; nichts nach main ohne Prüfung. Schnelltest nie neben laufender Kette. Max 2 Agenten + 1 Kette. Brunnen-/Relief-/Schatten-Zweige NICHT einzeln mergen. Git-Index im Haupt-Checkout geteilt: gezielte Pfade committen, nie `git add -A`. Runpod-Volume ghhv7k1089 kostet im Leerlauf.
