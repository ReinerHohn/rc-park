# Übergabe 07.12.2026 06:35
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, Bild vor Zahl, Schätzungen = ANNAHME.

## Auftrag
- Ziel: Schwabentor (schwabentor-1122) druckfertig in Miniatur-Wunderland-Qualität aus Fotos; Abweichungsfinder = Motor; Erfolg nur im Bild + Schwere-Summe sinkt.
- Nutzer 06.12.: „Nein, das Model muss passen. Der Rest danach." · Fixes sammeln, Sammel-Kurzkette, voller Lauf nachts, Stufen-Cache an (RCPARK_STUFEN_CACHE=1).
- Nutzer 06.12. nachts: „Also ich will schlafen, mach weiter." / „Du arbeitest bitte die Nacht" · „die Punktwolke will ich auch im HTML sehen".
- Verdeckte Abnahmeliste (nie an Agenten): ~/.claude/projects/-home-oem-git-rc-park/verdeckt_abnahme_1130.md.

## Erledigt und geprüft (Nacht 06./07.12.)
- main @2d8e2b228 gepusht. Merge int-integration-1207c (AF3-Finder, Kegeldach-Zonen, Südecke, Spitze, Uhren gestalt_quelle Vektor, af-west: TOR104 West-Schlitz + fassade_fein Fotowahl + Schlitz-Lage) und ket107-kurzkette-absturz.
- Sammel-Kurzkette kurz_20261207_054008 (1207c): BAUWEISE 57/64 -> 60/65. Einziges ROT fenster f03 z34.31 = Tor-Messfehler (Fotomessung 5 Fotos: neue Lage z 34,10-35,20 richtig, Bild /media/oem/rcdaten/tmp/afwest/f03_oben_lage.jpg) -> TOR105.
- Ursache Fensterverlust 1207a/b: fenster_ortho/_fein neu gerechnet -> fassade_fein nahm nur 6 Fotos (Gleichstand warf oberes Foto raus); Fix af-west 5f3dc4c93.
- Befunde: TOR98, TOR100, TOR104, KET107 gebaut; TOR105 gebaut (Messfehler); KET108 neu offen (gesamtkette STL-Frische nur nach Stufe bauen); ABW108 in Arbeit; KET106 in Arbeit.
- Uhren: Geometrie praktisch unverändert, nur Beleg vektor_fotomass (+2 BAUWEISE). Süd-Uhr f01 nur 3 gute Fotos (Minimum).
- Finder AF3: Summe 47,36 -> 43,68 (teils Umetikettierung; Kamerarest = Art kamerarest_umriss Schwere 0). Georgsbild-Fleck bleibt; kantentiefe-Fleck West z14,9 (Äste vor Wand) unbeabsichtigt weg.
- Handy-3D mit Punktwolke: https://claude.ai/artifact/X1aPyZYN71M9qrPjYZkejf (Stand 1207c + main1206d), Datei /media/oem/rcdaten/tmp/viewer_1206/schwabentor_wolke.html.
- Platte: 29 alte Kurzkopien gepackt (tar+zstd, geprüft) unter /media/oem/rcdaten/rc-park_kurzkette/archiv_kurz_*.tar.zst; rcdaten ~41 GB frei.

## Läuft gerade
- nichts (keine Kette, keine Agenten-Jobs).

## Nächste Schritte
1. Voller Lauf auf main 2d8e2b228 mit Cache — Langlauf-Sperre blockiert wegen offener TOR96/97/99 (Galerie-Konsolen vb0, West-Gesims f03) und TOR102 (endmodell West f03). Nur mit Nutzer-Duldung: `RCPARK_STUFEN_CACHE=1 RCPARK_STUFEN_SPUR=1 RCPARK_KURZKETTE_NOTAUS="Sammelstand 1207c" RCPARK_RUECKSCHRITT_GEDULDET="TOR96,TOR97,TOR99,TOR102|<Nutzerzitat>" JOB_GPU_MB=4000 JOB_RAM_MB=10000 bash tools/job_start.sh kette-schwabentor-main1207a /media/oem/scan/rc-park_daten/job_logs/kette-schwabentor-main1207a.log /media/oem/scan/venv-seg/bin/python -I tools/gesamtkette.py schwab_auto --ziel schwabentor-1122 --ab dach --bis vergleich`
2. Danach lauf-auswerten (Bild zuerst), Stand einfrieren, Artifact neu bauen (viewer_v2_bauen mit venv-seg, nicht tools/py).
3. Absatz (ABW107/108): 2 flache Versuche -> Methode wechseln (Bruchstelle an Gesims-OK 27,5-27,8 binden; f01 nur stufen, wenn Silhouette UND Sweep einig; Anzug f00). Zweige abw107-absatz / abw108-anbau-wandlage NICHT mergen.
4. Offene Finder-Punkte: Georgsbild Störer-Ausschluss (Äste = SegFormer building), --kam_teil mit --kameras_wie reparieren (Rauschband).
5. KET108 (gesamtkette STL-Frische je bauen_mit_*).

## Entscheidungen des Nutzers
- ✓ 06.12. „Ja, Lauf prüft" (Duldung galt nur für main1206d).
- ? Duldung TOR96/97/99/102 für den nächsten vollen Lauf.
- ? Phantom-Bestand West f03 zurücksetzen (balkenkopf_f03_z220-224, ortsteine_f03_z274-323, fenster_f03_u11_z228-242; Beweisbilder af-west).
- ? Bestand fenster_f03_2 auf neue Lage z 34,1-35,2 setzen (Bild f03_oben_lage.jpg).
- ? Worktree /media/oem/rcdaten/rc-park_wt/abw108_basis (13 Martinstor-Regressionsdateien geändert) entfernen.

## Fehler und Lehren dieser Sitzung
- Kurzkette eines Zweigs ohne fenster_ortho/_fein prüft fassade_fein-Änderungen nicht -> Sammel-Kurzkette immer mit voller Fenster-Stufenliste (Liste in Schritt 1 der Nacht: siehe kurz_20261207_054008/kurzkette_ergebnis.json).
- Ich habe af-west vorschnell beschuldigt; Gegenprobe 1207b widerlegte das. Erst Gegenprobe, dann Ursache-Agent.
- Stufenname fassade_fein gibt es nicht (läuft in fenster_ortho_fein) -> Lauf verweigert.
- Kurzkette meldete GRÜN trotz Generator-Absturz (KET107, jetzt gefixt).

## Wichtige Pfade und Befehle
- Sammel-Kurzkette: `JOB_GPU_MB=2500 JOB_RAM_MB=6000 bash tools/job_start.sh <name> <log> /media/oem/scan/venv-seg/bin/python -I <worktree>/tools/kurzkette.py lauf --ziel schwabentor-1122 --repo <worktree> --stufen <liste>`
- Stand eingefroren: stand_20261206_220430 (Lauf main1206d).

## Vorsicht
- Lokale beobachtungen_offen in modelle/schwabentor-1122/masstabelle.json nie committen (Kopie scratchpad masstabelle_lokal_0620.json).
- modelle/INDEX.md, tools/INDEX.md, tools/index/test.md lokal neu erzeugt, nicht committet.
- Nie git add -A, nie pkill, Löschen nur nach „Ja", Hooks nur Nutzer.
