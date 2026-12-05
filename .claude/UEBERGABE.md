# Übergabe 05.12.2026 13:50
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, Bild vor Zahl, nur gemessene Zeiten (ANNAHME sonst).

## Auftrag
- Ziel: Schwabentor ITERATIV bis druckfähig + Miniatur-Wunderland-Qualität; Abweichungsfinder = Motor der Schleife; Erfolg = SICHTBAR im Nebeneinander-Bild über dem Rauschband (±7,2), sonst „nicht belegt" (Interview 05.12.).
- Nutzer 13:40: „Ich sag immer wieder, du sollst auf GPU portieren und du machst es dann doch nur zur Hälfte. Die Kühlung ist gerade super, also müsstest du Vollgas." → Memory feedback-gpu-port-ganz-oder-bewiesen.
- Nutzer: „Überlege, wie du es maximal beschleunigen kannst. Ich will nicht, dass irgendwas brach[liegt]." → Überlappung Kette/Agenten (Versatz ok), Sperren selbst klären, Ostwand-Fotos heute.
- Hart: Nutzerbeobachtungen nie an Agenten (nur IDs maschineller Befunde); Hook agenten_waechter verlangt Zeilen "Quelle:" + "BAUWEISE vorher:" im Auftrag.

## Erledigt und geprüft (main @1bf19457c + Docs, gepusht)
- Gemergt: integration-0512 (5 Fleck-Zweige), konvergenz-rauschen (Rauschband ±7,22 Schwere/±17 Flecken, gepaarter Restwert, Urteil nur außerhalb Band), tor88-89-ursache (TOR89 widerlegt = Flackern, Bonferroni-Blocktest), bl3-ostwand (steinkante erkennt Nachbardach als Hintergrund; rechte Ostkante weiter vom Tor verworfen IoU 0,54, unter z27 kein Wandbild).
- Nullkontrolle: Nacht-„Fortschritt" 46,7→44,1→43,0 war RAUSCHEN. Modell sichtbar NICHT verbessert; BAUWEISE 60/67 unverändert (nicht neu gemessen).
- Platte rcdaten aufgeräumt (49→223 GB frei, Nutzer Ja); Worktrees ohne --force entfernt (eigene Probekopie int_rauschen mit --force: Fehler, notiert).
- TOR88 geduldet bis 06.12. (Zitat 11:50) → durch Zweig tor88-zone-pfad gegenstandslos (TOR88 gebaut, in Integration).
- Kühlung: Laptop auf Balkon, gemessen bei Volllast CPU 76→55 °C (p50), Spitze 100→73, Takt 3630→3642 MHz (gleich), Lüfter weiter 6000.
- Integration int-nachlauf @78a7cd090 (gepusht, origin/int-nachlauf): enthält schleife-ueberlappung, tor88-zone-pfad, bl12-nordgalerie (BL1/BL2 gebaut, Phantom-Strebe weg), lz1-gpu (draehte-PCA GPU 2,1x; nischen_fenster 122→33 s vektorisiert). Voller Schnelltest: nur „Befund-Status" + lastbedingt leistung_messen (einzeln rc 0); Importprüfung-Fehlalarm in test_umriss_vektor behoben.

## Läuft gerade
- Kette auto12051152 (Dienst rcpark-kette-schwabentor-auto12051152, Log /media/oem/scan/rc-park_daten/job_logs/kette-schwabentor-auto12051152.log, Start 11:52, Codestand main b704ee48b): um 13:41 Stufe neben_details = fast am Ende. Prüfen: `grep '^JOB_ENDE' <log>`.
- Alte Auto-Schleife GESTOPPT (STOP-Datei /media/oem/scan/rc-park_daten/auto_schleife/STOP liegt noch! vor Neustart löschen).
- Agenten (2): gpu-port-a (draehte-Rest, fenster_ortho_fein, loch_gewaende; Worktree /media/oem/rcdaten/rc-park_wt/gpu_port_a) und gpu-port-b (alle übrigen GPU-losen Stufen, Vollerfassung; .../gpu_port_b). Beide Basis origin/int-nachlauf, nicht mergen lassen; Berichte abwarten.
- Monitor Kettenende ist ein 30-min-Monitor: erneuern!

## Nächste Schritte
1. SOFORT bei JOB_ENDE der Kette: (a) Bild `audit/neben_*.jpg` neben `modelle/schwabentor-1122/bestand/` ansehen + dem Nutzer SENDEN, BAUWEISE vorher→nachher (`tools/bauweise_bilanz.py`), Urteil gegen Rauschband (`tools/abweichung_bilanz.py zeigen --objekt schwabentor-1122`). Erst Bild, dann Zahl. (b) Skill lauf-auswerten.
2. main auf Integration ziehen (kein tools/-Commit während einer Kette, jetzt erlaubt): `cd /home/oem/git/rc-park && git fetch -q && git merge --no-ff origin/int-nachlauf` (Konflikte nur befunde_status.json möglich: TOR88 gebaut, BL1/BL2 gebaut, TOR89 widerlegt behalten), `python3 -I tools/wissensbaum_luecken.py`, push.
3. Kurzkette zum neuen Commit: `JOB_RAM_MB=6000 JOB_GPU_MB=2500 bash tools/job_start.sh kurzkette-main-<x> /media/oem/scan/rc-park_daten/job_logs/kurzkette-main-<x>.log python3 -I tools/kurzkette.py lauf --repo /home/oem/git/rc-park`, Monitor auf JOB_ENDE.
4. `rm -f /media/oem/scan/rc-park_daten/auto_schleife/STOP`, dann Kette + NEUE Schleife (schleife-ueberlappung): Kette wie Wächter-Skript /tmp/claude-29999/s/906996613185/scratchpad/wachter.sh (job_start mit env RCPARK_STUFEN_CACHE=1 RCPARK_STUFEN_PARALLEL=1 RCPARK_BAU_CACHE=1 MIT_FOTO_SUCHE=1 MIT_FOTO_SUCHE_UEBERNAHME=1, `gesamtkette.py schwab_auto --ziel schwabentor-1122 --ab dach --bis vergleich`, JOB_RAM_MB=11000 JOB_GPU_MB=6500), danach `JOB_RAM_MB=1500 bash tools/job_start.sh auto-schleife-1205d <log> python3 -I tools/auto_schleife.py lauf --log <Kettenlog>`. Ersten echten Lauf der neuen Schleife BEOBACHTEN (nur mit Attrappen getestet).
5. Zweig bedarf-real (d6aab8ef3, gepusht; mono-Deckel 2200, Bedarfsregister selbstaktualisierend, vram_profil) in die NÄCHSTE Integration; Zweige gpu-port-a/-b nach Bericht prüfen (Skill 3d-agent-abnahme), in eine Integrationskopie, Schnelltest nice 15 während der Kette, Merge nur am Kettenende.
6. Neuer Befund eintragen (tools/ nicht ändern während Kette; befunde_status.json ist tools/!): Fließband verwirft endmodell_tor/konvergenz in allen letzten Läufen („Eingabe veraltet: nur_stat audit nach dem Start geändert", Verzeichnis-mtime) → Doppelrechnung; Agentenauftrag. Weitere: Sperre-Selbsthilfe (neue Sperre → automatischer Ursachen-Agent, Schleife läuft weiter), Doku-Prüfung zählt Worktrees <6 h als aufräumbar (check.py vs. worktrees_aufraeumen.sh), TOR78 echt bauen (Duldung endet 06.12.!), Massstab k einmalig anwenden, LoD2-Fallback still (dach_bauen.py:164), Martinstor-Regression Dreiecke.
7. Ostwand-Fotos des Nutzers (heute zugesagt): Skill /3d-foto-eingang. Anleitung+Lageplan wurden gesendet (Ost = schmale Seitenwand ohne Torbogen, Blick nach Westen; Foto1 obere Hälfte z27-37 ohne Schatten auf Eckquadern, Foto2 unter z27 aus 5-10 m Höhe).

## Entscheidungen des Nutzers
- ✓ Versatz 1 Lauf ok; ✓ Erfolgsmass sichtbar im Bild; ✓ Sperren selbst klären, nie warten (Duldung nur mit Zitat); ✓ Ostwand-Fotos heute; ✓ Platte aufräumen; ✓ TOR78 vorziehen (echt bauen); ✓ k einmalig anwenden.
- ? Root nur 4,0 GB frei (92 %): 6 saubere gemergte, aber „gesperrte" Harness-Worktrees unter /home/oem/git/rc-park/.claude/worktrees (agent-af81…, ac24…, ac25…, afb0…, ggf. ac2c…, a0c5…; ~680 MB je, ~4 GB) entfernen? Braucht Ja (Unlock + remove ohne --force). Neue Agenten OHNE isolation:"worktree" starten (legt 680 MB auf Root ab).
- ? Lüfter läuft bei 51 °C weiter auf 6000 U/min: Dienst luefter_adaptiv ändern? Nicht ohne Nutzerwort.

## Fehler und Lehren dieser Sitzung
- „Fortschritt" aus Rauschen gemeldet, GPU-Port halb, auf Sperren gewartet statt Ursache zu klären, Monitor 3x nach 30 min ablaufen lassen, `--force` bei eigener Probekopie, Balkon-Vergleich anfangs zu glatt behauptet (Takt-3%-Aussage unbelegt). Lehren in Memory feedback-gpu-port-ganz-oder-bewiesen, project-entscheidungen-1205-platte-tor78-k, Doku/projekt/betrieb/platten-git.md.
- Messbefund: Kette nutzt GPU nur ~21 % der Zeit (>30 W), CPU ~10 von 28 Kernen; Zyklus 156 min bei Kette 86-101 min (Leerlauf in Agentenzeit) → Überlappung.

## Wichtige Pfade und Befehle
- 3D-Seite alt: https://claude.ai/artifact/9bVLvDBkmcbYEkqLEh3JEH (Stand Lauf E); neue 3D-HTML erst nach Kettenende: `python3 tools/viewer_staende.py --stand "<Name>=<stl>=<Notiz>"` (Cache /media/oem/rcdaten/tmp/viewer_staende/cache).
- Kühlmessung: /media/oem/scan/rc-park_daten/kuehlung_live.jsonl (Marke 11:15 Balkon). GPU-Messung: nvidia-smi je Minute.
- Rauschband: tools/abweichung_rauschen.json; Bilanz `tools/abweichung_bilanz.py`. Verdeckte Liste NIE lesen/weitergeben.
- Schnelltest ~14 min (803-1177 s), Kurzkette ~4,8 min, Kette 86-106 min.

## Vorsicht
- Untracked `.claude/hooks/rueckschritt_waechter.py` und M .claude/settings.json nicht von mir - nicht anfassen.
- Nie tools/ in /home/oem/git/rc-park committen, während eine Kette läuft; nie pkill; max 2 Agenten + 1 Kette.
- Worktrees ekern_1201, mergeblocker, motor, rundbogen_*, teil_arbeit: uncommittete Änderungen - nicht anfassen. tor88_mess (489 MB) liegt noch, Löschen erst nach Ja.
