# Übergabe 12.12.2026 18:40
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, BAUWEISE-Zahl + Bild vor Fortschrittssatz, Schätzungen = ANNAHME. TOKENS EXTREM SPAREN (GPU darf kosten): Skripte vor LLM, cut/head, Läufe nur per `python3 -I tools/lauf_kurz.py <kurz_ordner>`, Warter statt Polling.

## Auftrag
- Aktives /goal (12.12.): V3-Hybridmethode Fotos → druckbares H0-Modell autonom verbessern; Abweichungsfinder als Arbeitsliste; Verbesserung nur nach bestandener Prüfung des Gesamtmodells übernehmen.
- Nutzer 12.12. nachmittags: „Es geht um die Methode. Dass wir die soweit es geht automatisieren und von mir aus noch per Hand ein bisschen was verbessern." · „Machst du wieder Spezialisierung oder verbessern wir die Methode? Kommen wir jetzt endlich mal dahin, wo wir [V3] hingekommen sind?" · „Entscheide du, was uns jetzt am schnellsten voranbringt." · zum Fugen-Workflow: „Ja, wobei ist der Fugenerkenner ein Spezialwerkzeug, aber mach wie du denkst. Ja."
- Ziel in einem Satz: Kette soll sichtbar an schwab_v3 herankommen; dafür allgemeine Methodenlücken schliessen, nicht Uhr-Details.

## Erledigt und geprüft (Belege)
- In main + gepusht (Merge 9bc931cbd): `tools/hoehen_angleich.py` Basis-Rückrechnung nach INHALT (Belege elemente.json) statt Dateizeit. Klasse „Frische per mtime": auf fortgeschriebenem Stand fiel Korrektur −x z 9,99 +0,27 m aus dem Bau. Test rot→grün; Kurzkette `kurz_20261212_140240` neu schlechter 1 → 0. Dazu Kurzkette-Auswertung nebeneinander (greift nur ab JOB_RAM_MB=9000; ob wirklich parallel gelaufen, ungeprüft) und Codex Massliste-Tor/Stand-Fortschreiben (Traufecken grün).
- In main + gepusht (Merge 7d586fa93): Mond-Fotowerte erreichen das Massliste-Tor (`uhren_wandbild.py` Pfad zeiger.mond, laute Zeile MESSPFAD-LUECKE für jedes Mass mit n > Fotowerte; Test 8c). Kurzkette `kurz_20261212_152822`: Massliste 4 → 2 rot von 48, STL unverändert. Doku `Doku/projekt/kanten-messen/massliste_tor_1211.md`.
- Schnelltest (mehrfach, zuletzt Zweig massliste-uneinig): 4 bekannte Fehler, kein neuer (Befund-Status 86, Doku-Worktrees, stufen_bedarf bestand_tor/konvergenz ≥ 4400, Werkzeugkopf lauf_kurz.py – Fix dafür liegt in `massliste-traufe-1212`). Wissensbaum 0 Lücken.
- BAUWEISE unverändert 63/66; am Modell KEIN sichtbarer Fortschritt heute (nur Rückschritt behoben + Prüfer ehrlicher).
- Vergleich Kette gegen schwab_v3 (Reliefanteil > 1,5 cm, eigenes Messskript, Sockel 0–8 m): Nord 43 % gegen 61 %, Süd 34 % gegen 53 %, West 35/39, Ost 3/1; oberhalb 8 m Kette gleich oder besser. Grenze: zählt jedes Relief, kein Fotovergleich.
- Ursache Sockel Nord/Süd-Mitte (w02, w06 = Streifen mit Torbogen) am Bild belegt: QUADER-TOR in `tools/steine_aus_foto.py` erkennt sichtbare Buckelquader nicht (Feld 440 × 288 cm, 0 tragende Lagerfugen), zählt die Toröffnung als Wand (erfundene Steine in der Durchfahrt), Foto-Mehrheit kippt auf „kein Quader" → Wand = Putz. Nur Süd-Mitte genau zerlegt, Nord-Mitte nur Zahlen.

## Läuft gerade
- Agent (opus, Worktree `.claude/worktrees/agent-a42139d0392a5e99e`, Zweig `stein-einigkeit-1212`): Stein-Urteil aus Mehrfoto-Einigkeit statt Lagerfugen-Annahme, Öffnung aussparen, Test rot→grün, Belegbilder nach `/media/oem/rcdaten/tmp/stein_einigkeit/`. Prüfen: `git log --oneline main..stein-einigkeit-1212 | head`; Bericht kommt als Agenten-Meldung. Danach: Skill `3d-agent-abnahme`, Kurzkette auf Probe-Merge, gepaart gegen kurz-main1212, Bild Sockel Nord/Süd ansehen + schicken, nur bei neu schlechter 0 mergen.
- Job `rcpark-kurz-main1212` (Start ~18:05, Kurzkette auf main-Stand 69425d8f1, Repo `/media/oem/rcdaten/rc-park_wt/mond-messpfad`): Log `/media/oem/scan/rc-park_daten/logs/kurz-main1212.log`; Prüfen `systemctl --user is-active rcpark-kurz-main1212.service`, dann `python3 -I tools/lauf_kurz.py $(ls -dt /media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_2026* | head -1)`. Zweck: Vergleichsbasis für die Stein-Erkennung (erwartet Massliste 2 rot, neu schlechter 0; Mond wieder alter Stand, weil Mond-Zweig nicht in main).

## Nächste Schritte
1. Kurzkette kurz-main1212 auswerten (Befehl oben), Bild `neben_details.jpg`/`seiten.jpg` ansehen.
2. Agentenbericht `stein-einigkeit-1212` abnehmen (3d-agent-abnahme): Test selbst laufen lassen, Belegbilder w02/w06 ansehen, Steinzahlen der anderen Wände. Dann Probe-Merge in `/media/oem/rcdaten/rc-park_wt/pick-par1212` (vorher `git merge --ff-only main` geht nicht, dort liegt der Mond-Zweig → neuen Worktree von main nehmen) + Kurzkette (`JOB_GPU_MB=2500 JOB_RAM_MB=9000 bash tools/job_start.sh kurz-<X> <log> /media/oem/scan/venv-seg/bin/python -I tools/kurzkette.py lauf --ziel schwabentor-1122 --repo <worktree>`). ACHTUNG: Kurzkette verwendet Vorstufen wieder – prüfen, ob die Fassadenstufe (fassaden_kette) dabei überhaupt neu läuft; sonst volle Kette/Teilbau nötig.
3. Reliefanteil erneut messen: `~/.venvs/rcpark/bin/python -I <skript> <ketten-stl> modelle/stl/schwab_v3_1-87.stl` – Skript gesichert unter `/media/oem/rcdaten/tmp/stein_einigkeit/relief_vgl.py` (dort auch `kette_gegen_v3.jpg`, `w06_t0_k.jpg`); 8 Mio. Flächenpunkte, je Seite Tiefenkarte 5 cm, Hochpass Median 1 m, Anteil > 1,5 cm je Höhenband. Noch kein `tools/`-Werkzeug mit Test.
4. Danach nächster sichtbarer Abstand zu V3 (Vergleichsbild): Nord-Bogenfenster flach, West oberstes Fenster unförmig, Nord-Vordach flacher, Uhr-Zifferblatt unruhig.
5. 86 Befunde ohne Entscheidung triagieren (`python3 -I tools/befund_status.py --pruefen`); Plan-Datei ist älter als 24 h → vor weiteren Agenten Skill `plan-schleife` (Agenten-Wächter verlangt Planschritt).

## Entscheidungen des Nutzers
- ✓ Methode statt Speziallösung; ich entscheide, was am schnellsten voranbringt (12.12.). ✓ Workflow/Agent für die Stein-Erkennung („Ja").
- ? Strengeres Massliste-Tor (Zweig `massliste-uneinig-1212`, gepusht, Schnelltest 4 bekannte Fehler): uneinige Fotos = rot statt grün; Trockenlauf 18 statt 2 von 48 rot (Zeiger/Sonne/Mond beider Uhren). Nach main?
- ? Mond-Zweig `uhr-mond-1212` (Sichel/Abstand, gesichert unter origin/sicherung-zweige/): nur 1 Fotowert + Augenschein sprechen dafür. Jetzt mergen oder erst nach Fotos?
- ? Fotoauftrag Süd-Uhr: 3 Fotos zu einer Uhrzeit, in der der Minutenzeiger klar neben dem Mond steht (jetzt nur 1 freies Foto).
- ? Worktree `/media/oem/rcdaten/rc-park_wt/pick-par1212` löschen (braucht „Ja").

## Fehler und Lehren dieser Sitzung
- Drei Stunden an Uhr/Mond festgebissen (Detail von wenigen mm im Druck) statt an den sichtbaren Abständen zu V3 → erst Vergleichsbild Kette|V3 + Messung, dann Bauteil wählen.
- Fehlmeldungen von mir, alle korrigiert: „f03 fehlt = Messeffekt" war ungeprüft (echte Ursache: Höhenkorrektur weg); „Sockel = Bruchstein" (Foto zeigt regelmässige Buckelquader); „Tor scheitert knapp an Schwelle" (Erkenner findet fast keine Fugen); „Messraster 2,3 cm, 18 rote teils Artefakt" (Raster ist 1 cm, 18 stimmt).
- Verworfen: Mond „frei" per Streifenberührung statt 25° (liess weniger Fotos zu); Messraster-Term im strengen Tor (wirkungslos).
- BAUWEISE 63/66 täuscht (zählt Vektor-Bauweise, nicht Fotoähnlichkeit) – Bild und Reliefmessung gegen V3 sagen mehr.
- Kennzeichen „nicht vergleichbar"/„Messgerät gewechselt" im Urteil ernst nehmen: Rückschritt nur gepaart beurteilen.
- Agenten-Wächter verlangt im Auftrag: `Quelle:` (maschinell), `BAUWEISE vorher:`, `Planschritt:` (Plan ≤ 24 h, sonst AUSNAHME mit Nutzerzitat + Datum).

## Wichtige Pfade und Befehle
- Läufe heute: 140240 (Höhen-Fix), 143432 (Mond-Zweig, nicht gemergt), 152822 (Messpfad-Fix, Probe mit Mond-Zweig), kurz-main1212 (läuft). Ordner `/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_<zeit>/`.
- Zweige: `pick-par1212` (main + Mond-Zweig + Messpfad, Probe), `mond-messpfad-1212` (= main), `massliste-uneinig-1212` (strenges Tor), `stein-einigkeit-1212` (Agent), `kurz-parallel-1212` (in main enthalten).
- Diagnose Quader-Tor: `cd <kurz>/repo; TOR_DEBUG=1 /media/oem/scan/venv-seg/bin/python -W ignore -I tools/steine_aus_foto.py modelle/schwabentor-1122/relief/w06.npz <aus>.npz - 0 - --foto auto --objekt modelle/schwabentor-1122/objekt.json --stl modelle/stl/schwabentor-1122_1-87.stl --feld 0.1 4.5 0 8.95 --px 0.03 --nah 0 --streng` (`--tor 0` schreibt Bild Foto|Fugen).
- Offene Fragen an den Nutzer stehen auch in `/media/oem/scan/rc-park_daten/nachtfragen.md`.

## Vorsicht
- Haupt-Checkout: `modelle/stl/kaufhaus_grob3_teile/{,lage/}teil_03.stl` (> 1 MB, kein LFS) und `tools/befunde_status.json` uncommittet – nicht committen.
- Worktree des Agenten und `/media/oem/rcdaten/rc-park_wt/mond-messpfad` nicht anfassen, solange Agent bzw. Kette laufen. Keine zweite Kette parallel.
- Root-Platz knapp (4,8 GB): vor Jobs `python3 -I tools/vorab_check.py`. Löschen nur nach ausdrücklichem „Ja".
