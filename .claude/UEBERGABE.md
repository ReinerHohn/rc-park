# Übergabe 07.12.2026 08:45
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, Bild vor Zahl, Schätzungen = ANNAHME.

## Auftrag
- Ziel: Schwabentor (schwabentor-1122) druckfertig in Miniatur-Wunderland-Qualität aus Fotos; Abweichungsfinder = Motor; Erfolg nur im Bild + Schwere-Summe sinkt.
- Nutzer 06.12.: „Nein, das Model muss passen. Der Rest danach." · Fixes sammeln, Sammel-Kurzkette, voller Lauf nachts, Stufen-Cache an.
- Nutzer 07.12. ~07:40: „Hey, ich dachte, wir haben durch Caches eine Beschleunigung." / „Verdammt nochmal, du hast versprochen, dass der Cache aktiv" / „Und ab wie viel Uhr sehe ich etwa eine Beschleunigung?" -> Zusage: nächster voller Lauf direkt nach main1207b, gegen ~11:00 Cache-Treffer + Laufzeit AUS DEM LOG melden. „Ja, mach das. Ich bin aber schon ziemlich sauer jetzt."
- Nutzer 07.12.: „Was willst du von mir? Interviewe mich." -> Entscheidungen unten (✓).
- Verdeckte Abnahmeliste (nie an Agenten): ~/.claude/projects/-home-oem-git-rc-park/verdeckt_abnahme_1130.md.

## Erledigt und geprüft
- main @dcc030401 gepusht. Nachts: Merge int-integration-1207c (AF3-Finder, Kegeldach-Zonen, Südecke, Spitze, Uhren Vektor-Beleg, af-west TOR104 + fassade_fein Fotowahl + Schlitz-Lage) und ket107-kurzkette-absturz.
- Sammel-Kurzkette kurz_20261207_054008: BAUWEISE 57/64 -> 60/65; einziges ROT = Tor-Messfehler West-Schlitz (TOR105, Bild /media/oem/rcdaten/tmp/afwest/f03_oben_lage.jpg).
- CACHE-FEHLER gefunden + behoben: job_start.sh (systemd-run) reichte RCPARK_STUFEN_CACHE nie durch -> Cache in KEINEM vollen Lauf aktiv (auch 1206d). Fix 625b243da + tools/test_job_start_env.py (Schnelltest). Belegt: Unit-Environment enthält RCPARK_STUFEN_CACHE=1, Log main1207b hat STUFEN-CACHE-Zeilen (105 um 08:42).
- Befunde: TOR98/100/104/105/KET107 gebaut; KET108 offen; ABW107/108 in Arbeit (2 flache Versuche); TOR97/99/102/106 in Arbeit (Bestand-Reset freigegeben).
- Handy-3D mit Punktwolke: https://claude.ai/artifact/X1aPyZYN71M9qrPjYZkejf (Stand 1207c + main1206d). Viewer bauen mit /media/oem/scan/venv-seg/bin/python -I (tools/py wählt falsche Umgebung).
- Platte: 29 alte Kurzkopien gepackt (archiv_kurz_*.tar.zst, geprüft); Hilfs-Worktree abw108_basis gelöscht (Nutzer „Ja").

## Läuft gerade
- Voller Lauf main1207b (Start 08:01, Cache LERNT nur) · Log /media/oem/scan/rc-park_daten/job_logs/kette-schwabentor-main1207b.log · Prüfen `grep JOB_ENDE <log>` · Ende ~09:25 (ANNAHME) · Warter-Task meldet Ende.
- Agent „Bestand West-Phantome zurücksetzen" (Zweig bestand-west-phantom, Worktree /media/oem/rcdaten/rc-park_wt/bestand_west_phantom): bis Laufende nur Code; danach ändert er bestand/*.json im Haupt-Checkout (NICHT committen, macht Hauptsitzung).
- Agent „Absatz neue Methode" ABW109 (Zweig abw109-absatz-gesims, Worktree /media/oem/rcdaten/rc-park_wt/abw109): bis Laufende nur Code, danach eigene Kurzkette + Finder.

## Nächste Schritte
1. Nach JOB_ENDE main1207b: lauf-auswerten (neben_details vs bestand/ zuerst, SendUserFile), Stand einfrieren, Artifact neu bauen.
2. Bestand-Reset-Agent abwarten/prüfen (3d-agent-abnahme), bestand/*.json committen; dann `RCPARK_KURZKETTE_NOTAUS=x python3 -I tools/kurzkette.py sperre /home/oem/git/rc-park` -> muss ohne Duldung durchgehen.
3. SOFORT nächsten vollen Lauf mit Cache (Zusage an Nutzer): `RCPARK_STUFEN_CACHE=1 RCPARK_STUFEN_SPUR=1 RCPARK_KURZKETTE_NOTAUS="<Grund>" JOB_GPU_MB=4000 JOB_RAM_MB=10000 bash tools/job_start.sh kette-schwabentor-main1207c /media/oem/scan/rc-park_daten/job_logs/kette-schwabentor-main1207c.log /media/oem/scan/venv-seg/bin/python -I tools/gesamtkette.py schwab_auto --ziel schwabentor-1122 --ab dach --bis vergleich` (falls Sperre noch Befunde zeigt: Nutzer fragen, Duldung gilt je Lauf). Prüfen: `systemctl --user show rcpark-kette-schwabentor-main1207c -p Environment`.
4. Danach dem Nutzer: Zahl der Cache-TREFFER (`grep -c "STUFEN-CACHE.*Treffer\|PASST" <log>` - genaues Muster im Log nachsehen) + Laufzeit vs. 85 min (`python3 -I tools/laufzeit_vergleich.py <main1207b.log> <main1207c.log>`).
5. ABW109-Ergebnis prüfen; Merge nur bei Finder-Summe < 45,6 und Bild ohne Rückschritt.

## Entscheidungen des Nutzers
- ✓ 07.12. „Ja, Lauf prüft" (Duldung TOR96/97/99/102 nur für main1207b).
- ✓ 07.12. „Ja, Bestand setzen" West-Gesims f03 (Beweis bestand/beweis_gesims_f03_kappa_phantom_1206.jpg).
- ✓ 07.12. „Ja, alle drei" ortsteine_f03_z274-323, fenster_f03_u11_z228-242, balkenkopf_f03_z220-224 zurücksetzen.
- ✓ 07.12. Absatz: „Neue Methode" (Bruchstelle an Gesims-OK je Wand, nur stufen wenn Silhouette+Sweep einig).
- ✓ 07.12. abw108_basis löschen (erledigt).
- ? TOR96 Galerie-Konsolen f00_vb0: ohne Beleg - Ergebnis main1207b abwarten.

## Offene Zweige
- abw107-absatz, abw108-anbau-wandlage: Absatz-Versuche, flach, NICHT mergen (Basis für abw109).
- abw109-absatz-gesims, bestand-west-phantom: Agenten laufen.
- int-integration-1207a/1207b: verworfen (in .claude/zweige_entschieden.json).

## Fehler und Lehren dieser Sitzung
- Cache als aktiv gemeldet ohne Log-Beleg (Nutzer zu Recht sauer) -> Memory feedback-zyklus-zu-lang-sammeln Nachtrag 07.12., Wissensbaum Doku/projekt/betrieb/rechner-jobs.md Versucht 07.12.
- af-west vorschnell beschuldigt; Gegenprobe 1207b widerlegte -> erst Gegenprobe.
- Kurzkette eines Zweigs ohne fenster_ortho/_fein prüft fassade_fein nicht -> Sammel-Kurzkette immer mit Fenster-Stufen.
- befund_status.py neu --status gebaut setzt Status nicht (blieb offen) -> danach `setzen` nutzen.

## Wichtige Pfade und Befehle
- Sammel-Stufenliste: bauplan_bogen_gewaende,bauplan_gewaende_vorderseite,bauplan_grundkoerper,bauplan_hoehen,bauplan_laibung,bauplan_linien,bauplan_loch_gewaende,bauplan_oeffnung_bauart,bauplan_oeffnungen_durchfahrt,bauplan_oeffnungen_wandbild,bauplan_ortsteine,bauplan_portal_profil,bauplan_schlitze,bauplan_sohlbank,bauplan_wandlage,fenster_fein,fenster_ortho,fenster_ortho_fein,oeffnungen_bogen,oeffnungen_durchfahrt,bauplan_uhren,bauplan_uhren_variante,fenster_bauen_liste
- Viewer: `/media/oem/scan/venv-seg/bin/python -I tools/viewer_v2_bauen.py modelle/schwabentor-1122/objekt.json /media/oem/rcdaten/tmp/viewer_1206/schwabentor_wolke.html --stand "NAME|STL|HERKUNFT" ... --wolke <npy> --farben <npy> --n 250000 --dreiecke 250000 --max_mb 7`, dann Artifact publish gleicher file_path.

## Vorsicht
- Lokale beobachtungen_offen in modelle/schwabentor-1122/masstabelle.json nie committen.
- modelle/INDEX.md, tools/INDEX.md, tools/index/test.md lokal neu erzeugt, nicht committet.
- Während main1207b läuft: kein Bau/Kurzkette im Haupt-Checkout (Bau-Sperre).
- Nie git add -A, nie pkill, Löschen nur nach „Ja", Hooks nur Nutzer.
