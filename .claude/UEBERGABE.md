# Übergabe 03.12.2026 19:56
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, Bild vor Zahl.

## Auftrag
- /goal (Nutzer): „…synthetische Tests mit … Objekten, deren Kanten wir alle kennen … synthetischen Kameras … Brennweiten … Linseneffekte … unsere Methode damit prüfst, auf Lücken prüfst und am Ende haben wir perfekt bewiesen …, dass unsere Methode funktioniert oder wo die Schwachstellen sind."
- Interview 03.12. abends: Schwachstellen reparieren (Verkürzung, fremde Wolke, Kameralage), Messgröße = Synthetik sagt ECHTE Trefferquote voraus (≤ 10 Punkte), nur objekteigene Verdeckungswolke, RunPod bis 10 USD. Memory `project-ziel-synthetik-vorhersagekraft`.
- Danach (Reihenfolge Nutzer): „Rückrechnung baut Mass" → „Messbarkeitskarte + Fotoauftrag" → „Synthetisches Schwabentor".
- HART 03.12.: „Ja, Mann, die Regel gilt, alles was auf die GPU kann, soll auf die GPU." + „das ist doch das Allerwichtigste" (Memory `feedback-alles-auf-gpu`).
- „ja, Mindestwand-Stufe raus aus der Kette" · „stop druckbarkeit muss weg" · „Ja, bau den Wächter ein" (GPU-Wache → Befund).
- Nutzer will sichtbaren Fortschritt („kommen wir jetzt langsam mal voran").

## Erledigt und geprüft
- Verkürzung von unten (Synthetik T1) in main (ff76165f9), Schalter RCPARK_VERKUERZUNG Standard aus: gemessen/wahr 0,36–0,84 → 0,88–1,07, T1 Treffer 27,8 → 33,3 %, Schleife Gleichstand. Echt NOCH NICHT belegt.
- Rückrechnung baut Mass in main (7e850b22f), Stufe MIT_RUECKRECHNUNG=1 Standard aus: Synthetik R1 konvergiert ≤ 1 cm; echt Schwabentor 0/5 Urteil (Mauerfugen verwerfen bis 97 % der Randpunkte, Nische/Uhr ohne Empfindlichkeit, kein Nullniveau).
- dreiervergleich `--zonen_fest` (2d94ae015): Prüfsatz-Zonen unverändert (sonst Frische-Regel → 25/0 statt 70 Zonen); `--zonen_datei` (Rückrechnung).
- pod_dreiervergleich lehnt zu alten --werkzeug-Stand vor dem Pod ab (914a17485), Test (2b)/(2c) in tools/test_pod_dateiliste.py.
- Mindestwand aus der Kette (0f23ac4ec, nur MIT_MINDESTWAND=1): Bau Schwabentor läuft wieder durch (vorher KNEIFKANTEN-FLUT 23 982). Abnahme rc 1 NUR „Wasserdicht 0" = 1 Kneifkante z 113 mm → Befund KET60. Sichtblatt angesehen: ganzer Turm, keine Brüche.
- Wächter GPU-Wache → Befund (edfd2f495): tools/gpu_wache_befund.py, 2. Meldung derselben Stufe/Werkzeug = Befund GPU-<x> PRIORITÄT 1; Test grün im Schnelltest; neu GPU-bauplan_ebenen, GPU-freiraum_tor.
- Befunde entschieden (1033d2533): KET48/SPWkurzkette1201p/UH1 gebaut; BL6/BL17 widerlegt (Nutzer: Druckbarkeit weg).
- Power-Cap: Regler MAX=115 aktiv (Nutzer per sudo); Temperatur bindet bei ~105 W (94–96 °C), Gewinn ≤ 5 %; Doku rechner-jobs.
- Echt Runde 12: 10/11, falsch 3/245. Neu falsch = `ortsteine_f03_z274-319~u-33w-1z299 'zu klein'`: grob-Pfad nimmt in 10 Fotos die Kante der NÄCHSTEN Ortstein-Lage (0,21–0,24 m höher) = Nachbarteil-Kante (Bild angesehen). Fix-Agent läuft (s. unten).
- 20:00 GPU-Port Synthetik/Kantenmessung gemergt + gepusht (19efe588f): JSON alt/neu bytegleich (selbst per cmp geprüft), befund 552→98 s, T1 100→17 s, Schleife 403→63 s; Tests auf main grün.
- Prüfsatz angleichen: Bestandsaufnahme in schleife-synthetik-realitaet.md (echte Befunde = Arten fehlt/erfunden/bauart/gepaart, nicht 10–30-cm-Versatz) → Agent „synthetischer Prüfsatz gleiche Arten“ sobald Platz.

## Läuft gerade
- Kombi-Pod (Verkürzung + eigene Wolke, feste Zonen, L4 vb6teq3j65tvjc ab 19:12, Bremse 3,5 USD): Job rcpark-podkombi3 · Log /media/oem/scan/rc-park_daten/job_logs/podkombi3.log · Ende `NACHSTART_ENDE rc=` · Auswertung automatisch (Shell-Warter) – sonst selbst: `/media/oem/scan/venv-seg/bin/python -W ignore -I /media/oem/rcdaten/tmp/verkuerzung_0312/pruefsatz_varianten_wt.py /media/oem/rcdaten/tmp/kombi_0312/dv_kombi_pod` + `python3 -I /media/oem/rcdaten/tmp/wolke_eigen_0312/verd_anteil.py <dv>/mess_v3_a.json`. Danach: list-pods prüfen (Pod weg), Vergleich mit 10/11, 3/245; nicht schlechter ⇒ Wolken-Zweig mergen + RCPARK_VERKUERZUNG Standard „an".
- Kombi-Pod dauert wie r12 ~3,4 h → Ende ~22:40; einmaliger Warter (Hintergrund-Bash) wertet danach aus.
- Agent „grob-Nachbarkante“ (Ortsteine-Falschmeldung, Ziel echt 3→2/245), eigener Worktree, ab 20:05.
- GPU-Agent 2 (Kettenstufen: fassaden_kette, uhr_variante, vordach, ebenen_bauplan KET38, bauen_mit_fenstern KET37, dachflaeche, oeffnungen; + LZ1, GPU-bauplan_ebenen, GPU-freiraum_tor), Zweig worktree-agent-a23d6158d7e57c540 (gesichert). Job rcpark-gpustufen-p1.
- Agenten nach /clear nicht mehr ansprechbar: Zweige mit `3d-agent-abnahme` prüfen, Bericht fehlt dann → Commits + Logs unter /media/oem/rcdaten/tmp/gpu_port_0312/ bzw. gpu_stufen_0312/ lesen.

## Offene Zweige
- worktree-agent-a59a0b1c5d5f2d380 – objekteigene Verdeckungswolke (tools/wolke_wahl.py), geprüft, Merge wartet NUR auf Kombi-Pod; Merge-Konflikt nur Doku/projekt/kanten-messen.md.
- worktree-agent-a23d6158d7e57c540 – GPU Kettenstufen (läuft).

## Nächste Schritte
1. Kombi-Pod-Ergebnis lesen (s. oben), Bild + Zahlen an Nutzer, ggf. Wolke mergen + Verkürzung „an" (tools/kante_signiert.py VERKUERZUNG-Standard), Schnelltest, push.
2. GPU-Agenten abnehmen (Gleichheitsbeleg + Laufzeit vorher/nachher), mergen, Befunde KET37/KET38/LZ1/GPU-* setzen.
3. Prüfsatz angleichen: gleiche Fehlergrößen (10/20/30 cm, gleiche Bauteilarten) synthetisch und echt – sonst ist die Vorhersagezahl sinnlos (Synthetik 29–57 % vs echt 91 %).
4. Mauerfugen vs Bauteilkante unterscheiden (Synthetik-Fall „Wand mit Fugen neben dem Bauteil" → Fix → Echtbeleg) – Hebel für die echte Rückrechnung.
5. (erledigt: Ortsteine-Nachbarkante, Agent läuft) – Agentenbericht abnehmen.
6. Agentenplatz frei → Gestaltbefunde BL1–BL5, BL7–BL15, BL19 am heutigen Stand neu prüfen; KET60 (1 Kneifkante); AF1/AW1/KET46; Messbarkeitskarte + Fotoauftrag; synthetisches Schwabentor.

## Entscheidungen des Nutzers
- ✓ GPU zuerst (2 Agenten), Wächter gebaut, Mindestwand raus, Druckbarkeit weg, Power-Cap 115 bleibt (Rückweg: ` MAX=115` aus /etc/systemd/system/cpu_leistung_regler.service.d/temp.conf + daemon-reload + restart, sudo durch Nutzer).
- ✓ Gestaltbefunde am heutigen Stand neu prüfen; GPU-Befunde zum GPU-Agenten; AF1/AW1/KET46 als Agent danach.
- ? 6 verwaiste Ordner in .claude/worktrees (~3,9 GB) + 22 aufräumbare Worktrees – Nutzer noch nicht gefragt (Löschen nur nach „Ja").
- ? zwei alte gestoppte Pods rcpark-beweis-1201/1201b (nicht aus dieser Sitzung) – Nutzer kann sie in der Konsole beenden.

## Fehler und Lehren dieser Sitzung
- Pod „verkuerzung_an = aus" als echten Beleg gemeldet, obwohl der Pod nichts gemessen hatte (alter Werkzeug-Schnappschuss) – korrigiert; jetzt Guard im pod_dreiervergleich (Doku kanten-messen).
- Kombi-Pod 1x mit 25 statt 70 Zonen gestartet und sofort gestoppt (Frische-Regel bildete Prüfsatz-Zonen neu) → --zonen_fest.
- GPU-Umbau 2 Tage liegen gelassen (KET37/38 offen) → Wächter + Memory feedback-alles-auf-gpu.
- Hintergrund-Push nach Schnelltest ohne Ergebnisprüfung gestartet – nur gutgegangen, weil die Fehler bekannt waren.
- `git stash` im Hauptbaum stashte alle 177 fremden Änderungen mit (sauber zurückgeholt) – nie wieder stash im Hauptbaum.

## Wichtige Pfade und Befehle
- Kombi: /media/oem/rcdaten/tmp/kombi_0312/ (pod_pruef_kombi.sh, nachstart.sh, kode/ = merge-tree main+Wolke, vorstufe_lokal.sh).
- Verkürzung: /media/oem/rcdaten/tmp/verkuerzung_0312/ (t1_beweis.txt, Bild scratchpad verkuerzung_vorher_nachher.png); Wolke: /media/oem/rcdaten/tmp/wolke_eigen_0312/; Rückrechnung: /media/oem/rcdaten/tmp/rueckrechnung_0312/.
- Stand Synthetik↔Realität: Doku/projekt/kanten-messen/schleife-synthetik-realitaet.md, synthetik-befund.md.

## Vorsicht
- Max 2 Agenten + 1 Kette; RAM 15 GB (Buchung ≤ 6000–9000 MB); VRAM-Summe ≤ 7000 MiB.
- RunPod: Guthaben ~24 USD, Etappe bisher ~3 USD von 10; nur eigene Pods anfassen.
- Hauptbaum hat ~177 fremde uncommittete Änderungen (kaufhaus_grob3 u. a.) – nie mitcommitten, nie stashen.
