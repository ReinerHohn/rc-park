# Übergabe 06.12.2026 16:55
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, Bild vor Zahl, Schätzungen = ANNAHME.

## Auftrag
- Ziel: Schwabentor (schwabentor-1122) druckfertig in Miniatur-Wunderland-Qualität aus Fotos; Abweichungsfinder = Motor; Erfolg nur im Bild + Schwere-Summe sinkt.
- Nutzer heute: „Wann werde ich ein brauchbares 3D-HTML bekommen?" · „Wie kommen wir jetzt endlich zum Ziel?" · „Halt, stopp, nein, nicht nur hart übernehmen. Du musst jede Seite für sich korrekt machen." (Memory feedback-jede-seite-eigen-messen) · „ich habe so viele Fotos, hunderte Fotos, du müsstest doch genug Fotos haben" (stimmt: 637/677 eingeordnet, Ost 174 Fotos, alle Wände 100 % ≥3 Fotos → keine Fotoaufträge mehr ohne Zählung).
- Nutzer will: 3D-HTML fürs HANDY (≤ 4 MB, --max_mb 4 --dreiecke 250000 --ohne_dom1), immer zuerst Bild.

## Erledigt und geprüft
- Lauf main1206b (main @67e963891, fertig 15:08, rc 6 wie Vorlauf): BAUWEISE 62/72 (Vorlauf 58/66); Rückschritte TOR96 Galerie-Konsolen f00_vb0, TOR97/99 Gesims f03, TOR98 Torbogen F1. Kopie: /media/oem/rcdaten/tmp/main1206b/audit, STL /media/oem/rcdaten/tmp/viewer_1206/main1206b.stl. Stand eingefroren stand_20261206_133718.
- Ursachen belegt (Bilder angesehen): TOR96/97 = Scharfwahl b41047cb4 (kam_wahl 88→172, Vorrang zonen_satz); Fix Zweig ursache-tor96-97 (Konsolenreihe-Platzregel, wandnaher Anschluss). TOR98 = Messfehler Bestand-Tor (Kasten folgt Wand nicht), Fix ursache-tor98 (kaesten_an_wand); Bild /media/oem/rcdaten/tmp/tor98/tor98_bogen_f00_a_b_bestand.jpg.
- Uhr-Konsolen (konsole-parallaxe): Messung Umriss+Schatten+Sonnenstand je Seite eigen; Nord 0,35/0,37, Süd 0,33/0,30 m; Bestand-Tor „ersetzt durch Kopf mit Beleg"; BAUWEISE-Zählregel r3 (je Kopf). Bilder /media/oem/rcdaten/tmp/konsole_parallaxe/.
- KET101: 6 Köpfe am Foto Phantom (Beweisbilder bestand/beweis_kopf_*_phantom_1206.jpg im Zweig koepfe-mehrheit), Fix Ortstein-Sperre ab u_stein.
- Finder: finder-innen (Innenfotos, Himmel-Veto) + finder-kantentiefe (neue Art, findet Durchfahrt-Decke, 0 neue Flecken sonst); Paket A3 (Rücksprung 1,17–1,25 m, Traufecken-Ebene); endpruefungen-einmal + platzgrenzen.
- ALLES in int-integration-1206c @3c11537e6 (Worktree /media/oem/rcdaten/rc-park_wt/int_1206c, gepusht), NICHT in main. Einzeltests grün.
- Kurzkette d2360ed9e (koepfe-mehrheit): ROT nur BAUWEISE 64/74→58/67 = die 6 belegten Phantome.
- Handy-3D: /media/oem/rcdaten/tmp/viewer_1206/schwabentor_handy.html (3,7 MB; Integration 15:33 + Hauptlauf 15:08; ohne TOR96–98-Fix).

## Läuft gerade
- Agent TOR100/KET102 (Worktree /media/oem/rcdaten/rc-park_wt/tor100_nordbogen, Zweig ursache-tor100): Nordwand-Lage −0,41 vs Bestand +0,03, Bogenscheitel, Grat, Band; Job rcpark-t100-schnelltest. Commit-Zeile sagt: „Wandlage −0,41 belegt (SIFT 8 Fotos), Scheitel = Fase von Band/Rahmen gefüllt" (ungeprüft).
- Agent KET103 (Worktree …/verdachung_f01, Zweig verdachung-f01): f01-„Verdachung" z ~9,7 auf Drachenbild = Phantom?; Job rcpark-ket103-schnelltest.
- Beide Zweige gesichert als origin/sicherung-zweige/*. Berichte kommen an diese Sitzung; nach /clear: Worktree-Commits + `git log` prüfen.

## Nächste Schritte
1. Berichte TOR100 + KET103 prüfen (Bild selbst ansehen), Zweige in int_1206c mergen (Doku-Konflikte: beide Zeilen behalten, Budget kanten-messen.md 110 Zeilen!).
2. Agent „Warum baut die Kette auf Ost aus 174 Fotos fast nichts?" (Nutzer zugesagt) – Quelle: Finder Ost 12 Flecken / seiten.jpg.
3. Kurzkette über int_1206c (alle geänderten Stufen): `JOB_GPU_MB=2500 JOB_RAM_MB=6000 bash tools/job_start.sh kurz-int1206c2 <log> /media/oem/scan/venv-seg/bin/python -I tools/kurzkette.py lauf --ziel schwabentor-1122 --repo /media/oem/rcdaten/rc-park_wt/int_1206c --stufen bauplan_linien,bauplan_dach_punkte,bauplan_turm_massliste,bauplan_turm_massliste_stirn,bauplan_umgang,bauplan_durchfahrt_innen` (+ Stufen der neuen Zweige). Erlaubtes Rot nur BAUWEISE −6 Phantome.
4. Merge int-1206c → main (Skill 3d-zweig-einpflegen), voller Lauf mit RCPARK_KURZKETTE_NOTAUS="6 Phantom-Köpfe belegt, Nutzer 06.12. Bezug bereinigen, bestand/beweis_kopf_*_phantom_1206.jpg"; danach lauf-auswerten, Bestand fortschreiben = neuer Bezug, Handy-3D schicken.
5. Danach Finder-Rauschband neu messen (Finder-Version geändert) + gepaarte GPU-Finder-Messung (Befehl im finder-innen-Bericht, /media/oem/rcdaten/tmp/finder_innen_mess).
6. Methodenänderung (dem Nutzer zugesagt): Kurzkette rechnet jede Stufe mit geändertem Code + Finder; je Lauf 2 schwerste Flecken an Agenten; ein main-Merge pro Tag.

## Entscheidungen des Nutzers
- ✓ Bezug um 6 belegte Phantom-Köpfe bereinigen (Kurzketten-Notaus mit Beleg), neuer Bezug = nächster voller Lauf.
- ✓ Jede Seite aus eigenen Fotos messen, nie Masse einer Seite übernehmen.
- ✓ Duldungen TOR63/71/72/78/82 bis 09.12.; Bestandszonen TOR63/60/75 streichen/neu einfrieren (noch offen auszuführen, braucht Bau-Lock).
- ? Remote Control: Nutzer soll `/remote-control` tippen.

## Fehler und Lehren dieser Sitzung
- Formfamilien-Übernahme Nord→Süd vorgeschlagen, Nutzer widerrief → Memory feedback-jede-seite-eigen-messen.
- Fotoauftrag vorgeschlagen ohne zu zählen; es gibt 637 Fotos → erst abdeckung_meldung.md lesen.
- 12-MB-3D-HTML zweimal geschickt, war vom 13:27 (viewer_staende brach ab: --objekt muss objekt.json sein; nur tail gelesen) → immer mtime/Grösse prüfen.
- Kurzkette (nur Generator) ließ 3 Rückschritte durch → Methodenänderung Nr. 6.
- Kurz 3 Agenten statt max 2 (Folgeauftrag an fertigen Agenten zählt mit).

## Wichtige Pfade und Befehle
- Befunde: TOR96–TOR100, KET101–KET103 in tools/befunde_status.json (in_arbeit). Seitenrender: `tools/py tools/seiten_audit.py <repo>/modelle/schwabentor-1122/objekt.json` (cwd = repo).
- Kurzketten-Ausgaben: /media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261206_*.

## Vorsicht
- Merge nach main gesperrt bis Kurzkette (bzw. Notaus mit Beleg); nie tools/ in main committen, während eine Kette läuft; max 2 Agenten + 1 Kette; nie pkill.
- masstabelle.json im Haupt-Checkout trägt lokale beobachtungen_offen (nicht committen). .claude/settings.json nicht anfassen.
