# Übergabe 19.12.2026 11:25
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, Bild vor Zahl, Schätzungen = ANNAHME, Uhrzeit nur per `date`, KEINE Zeitprognosen ohne Messung, nie `pkill -f` mit eigenem Muster, lokales main ist veraltet: immer `origin/main`.

## Auftrag
- Nutzer 18./19.12.: „Ich will jetzt endlich mal Ergebnisse sehen" · „Werden wir das Modell auch mal verbessern?" · „Das Steinrelief ist wieder am Arsch" · Bild 19.12.: rechtes Bogenfenster am Uhrgeschoss Nord (f00) „verschoben", Gesimsband unter dem Uhrgeschoss „nicht durchgehend", an den Bandenden „fehlen die Steinchen" (Eckquader) · „Stopp, erklär mir, wie das passieren konnte" (Rückschritt Steinrelief) → Ja zu 3 Schutzmassnahmen · /feature: „Bauanleitung alpenländische Krippe - Spachteln/Verputzen/Schwärzen/Waschen/Grundieren … ich will geile verputzte Wände … recherchiere Methoden; separates Repo/Skill?"
- Ziel: Kette baut Schwabentor mindestens auf V3-Niveau; Fortschritt nur als BAUWEISE x/N + Bild neben Bestand UND Vorlauf.

## Erledigt und geprüft (Belege)
- Cache: Lauf 4 auf eingefrorenem Code 32/72 Treffer (Lauf 2: 15), STL bitgleich (sha 11b92e5a867c); Laufzeit NICHT kürzer (80 min, Ursache ungemessen). Lauf 3 brach an PLATZ (Root) ab.
- Platz: rcdaten/tmp aufgeräumt (265 Ordner gelöscht, 37 gepackt nach rc-park_archiv/tmp_versuche, Freigabe Nutzer); 9 von Tests gelesene Ordner wiederhergestellt (abw_flaeche, bw_luecken_1204, eckq_finder_1209, m1_null, m1d_finder, portal_0412, rueckrechnung_0312, sued_bogen_1211, synth_echt_0212). Root nur 4,0 GB frei (Worktrees auf Root meiden, nur /media/oem/rcdaten/rc-park_wt/).
- Integration: Zweig `int-integration-1218p` (c326212b1) = main + cache-fliessband/rc0/wanduhr + turmoberteil-ruecksprung(+eckumriss) + eckquader-fotokanten + f03-Phantomtest + Generator-Rumpf-Fix + Cache-Fix 679daa7d8 + Test-Zeitfelder + Gesims-Fix (Linien-Restlauf fa7dc0d57 zurück). Schnelltest 17 Fehler, keiner neu gegen origin/main (22). f07-Fix bewusst NICHT übernommen.
- Kurzkette int1218p (kurz_20261219_015614, 85 min): Gesims f03 wieder da, 3 Phantom-Bänder weg; BAUWEISE 62/63 < Bezug 64 (die 64 zählte 3 Phantom-Bänder); Bezug NICHT geändert (nur mit Nutzerfreigabe). Rot: Fenster f03 West (dz +0,38 m, schon im Lauf 4 vom Abend rot), Relief w05 1,96→0,90 m² (Messgerätewechsel, nicht lockern).
- Steinrelief-Ursache: 5 Baucommits (e983b87f1,f5c66d6d9,abc842b39,6d5d5e0b3,675d0b40a) fehlten in der Kette, weil ich steinrelief-v3weg-1218 fälschlich als „Messgeräte zurückgestellt" eintrug. Eintrag korrigiert. Zweig `steinrelief-oben-1219` (2f6b5c493 = 1218p + 5 Commits). Kurzkette kurz_20261219_092236: Relief links/Torzone tief (blasig), rechter Pfeiler (w03: 0,84→0,00 m²) und alles über dem Erker (z>20) weiter glatt; BAUWEISE 62/63; STL b3223781618f. Ursache oben (Agent, nicht nachgemessen): ab z 10 liegt das Fotostein-Feld mit ebenen Steinstirnen vor dem Netzrelief.
- Agent-Ergebnisse (Zweige, nicht in main, Modell NICHT geändert): `eckquader-fotokanten-1218` (Eckquader f03 NW, 15 Lagen, in 1218p), `eckquader-zonen-1219` (tools/ortsteine.py lagen_nachmessen, 10/10 Tests, Skeptiker ok), `fenster-lage-1219` (Finder-Lagemessung + laute Fotosatz-Fehlermeldung).
- Messbefund Fenster Nord (f00): Lage stimmt, BREITE falsch (links Modell 0,67 vs Foto ~0,63 m; rechts 0,55 vs ~0,61 m); Kanten gemessen (-2,191/1,962), `VERBUND_SEITEN=False` übernimmt sie nicht.
- Neu: `tools/test_zweige_zurueckgestellt_baucode.py` + Ratsche `tools/zweige_zurueckgestellt_baseline.json` (29 Altfälle zurückgestellter Zweige MIT Baucode, nie auf Verlust geprüft; Befund KET207). Commit c2d7fc2d9.
- Fotoaufträge (Süd oben f02, Brunnenbecken, SW-Anlauf): Zweig `fotoauftraege-1218` (docs), Dateien /media/oem/rcdaten/tmp/fotoauftraege_1218/. Zusätzlich benannt, noch NICHT erzeugt: f02 SO-Turmkante z 30,2–30,8 und f03 Wandanfang z 14,2–14,9.
- 3D-Seite: Artifact https://claude.ai/artifact/X1aPyZYN71M9qrPjYZkejf (Stand 19.12. 01:30: Lauf int1218o „ROT" + Vorlauf; veraltet, neuer Bau steht aus). Beobachtungen 19.12. in masstabelle.json beobachtungen_offen (c47efca57).

## Läuft gerade
- Workflow wik3iw4ji (`fensterbreite-und-gesimsband`): 2 Agenten (fensterbreite-1219 Worktree /media/oem/rcdaten/rc-park_wt/fb1219; gesimsband-1219 gb1219) + Skeptiker. Ergebnis kommt als Task-Notification; Zweige liegen auf origin.
- Workflow wdrvg43hh (`feature-putzwaende-recherche`): Recherche verputzte Miniaturwände (Krippenbau) → Datei /media/oem/rcdaten/tmp/feature_putzwaende_1219/recherche.md; Nutzer wollte Antwort „Repo/Skill/was" (Empfehlung dort).
- Job `rcpark-schnell-sr1219` (voller Schnelltest auf Worktree sr1219): Log /media/oem/rcdaten/tmp/schnelltest_sr1219.log, Ende = Zeile `SCHNELLTEST: n Fehler`. Vergleichen mit /tmp-Listen: main 22, 1218p 17.

## Nächste Schritte
1. Schnelltest sr1219 auswerten (Fehlerliste gegen main/1218p; neue Fehler benennen).
2. Beide Workflow-Berichte lesen (Skeptiker!), Bilder ansehen; dann EINEN Integrationszweig bauen: Basis `steinrelief-oben-1219` + `eckquader-zonen-1219` + `fenster-lage-1219` + (wenn belegt) `fensterbreite-1219` + `gesimsband-1219`; Worktree auf rcdaten, Schnelltest, dann Kurzkette (`tools/job_start.sh kurz-… … bash <lauf.sh>` wie /media/oem/rcdaten/tmp/lauf_sr1219.sh, JOB_RAM_MB=9000 JOB_GPU_MB=2500). Ergebnis IMMER: Bestand + Vorlauf + neu nebeneinander (modell_neben_foto.py mit RENDER_CPU=1 aus dem STL der Kurzkette; das audit/neben_eigen__*.jpg kann veraltet sein), BAUWEISE vorher→nachher, Rückschritt-Bilder (tools/ansicht_pflicht.py, jedes Bild mit Read ansehen), dann erst 3D-Seite (`tools/py seg tools/viewer_v2_bauen.py …`, Kopie nach Scratchpad für publish_files) aktualisieren.
3. Rechts-Pfeiler/obere Wand ohne Relief (w03, z>20): Messung Fotostein-Feld vs Netzrelief; kein Messgerätewechsel ohne gepaarte Messung (Wächter w05/w03 nicht lockern).
4. Nutzerfrage OFFEN ?: BAUWEISE-Bezug von 64 auf den ehrlichen Stand 62/63 setzen (Quelle: Bestand hat die 3 Phantom-Bänder nicht, Wandbild zeigt Bruchstein)? Ohne Freigabe nicht ändern.
5. Relief-Prüfung in der Kette (Reliefanteil je Wand vs Bestand, gepaart messen) und „drei Bilder nach jedem Lauf" als feste Regel (Skill lauf-auswerten ergänzen).
6. 29 zurückgestellte Zweige mit Baucode abbauen (je Zweig Dateien lesen, mergen oder BAUCODE-GEPRUEFT eintragen).
7. Fotoaufträge f02 SO-Kante und f03 Wandanfang erzeugen (`python3 -I tools/foto_auftrag.py schwabentor-1122 <ordner> <aus>`); Nutzer muss vor Ort fotografieren.
8. main ist gesperrt (ein Stapel pro Tag); nichts nach main, solange Bestand-Tor/Bauweise rot.

## Entscheidungen des Nutzers
- ✓ rcdaten/tmp aufräumen (118 GB löschen, 281 GB packen), ✓ 3 Schutzmassnahmen nach Steinrelief (Test zurückgestellte Zweige gebaut; Relief-Prüfung + 3-Bilder-Regel noch offen), ✓ Fotoaufträge erzeugen.
- ? Bezug 64→62/63 (siehe oben), ? Welche Variante für verputzte Wände (A glatt+Handputz, B Mikrostruktur, C hybrid) nach Recherche, ? Reihenfolge Fenster f03 West vs Relief (Relief zuerst gewählt).

## Fehler und Lehren dieser Sitzung (ehrlich)
- Zweig-Entscheidung ohne Dateien zu lesen („Messgeräte") → Kette ohne Steinrelief. Lehre: erst `git show --stat`, dann eintragen (jetzt Test). Bild gegen Bestand UND Vorlauf legen, nie „sauberer" ohne Beleg.
- Aufräumen: Ordner gepackt, die Tests lesen (eq_finder_1209 u. a.); „Repo-Code-Erwähnung" ist KEINE Entwarnung. Vor jedem Packen/Löschen auch tests/ und tools/test_* auf Pfadnennung grep.
- Meldung „Lauf 3 läuft" ohne Ergebnisdatei, „Root sicher" falsch (Lauf 3 PLATZ-Abbruch), Laufzeitprognosen ohne Messung.
- Fenster f03 West seit Lauf 4 rot, von mir nicht weiterverfolgt (Reihenfolge).
- Agent-Hooks: Agent-Tool verlangt `Quelle: <maschinell>`, `BAUWEISE vorher:`, `Planschritt:` und Plan < 24 h; Workflow-Agenten sind davon nicht betroffen. Nutzerhinweise nie als Nutzerhinweis an Agenten: aus Finder-Arbeitsliste/Messung ableiten.
- `neben_eigen__*.jpg` im Kurzketten-Audit war veraltet (zeigte altes Modell); selbst aus dem STL rendern.

## Wichtige Pfade und Befehle
- Kurzketten-Läufe: /media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_<Zeit>/ (kurzkette.log, kurzkette_ergebnis.json, repo/modelle/stl/schwabentor-1122_1-87.stl, audit/). Letzte: 015614 (1218p), 092236 (Relief). Vorlauf-Bild-Ordner: /media/oem/rcdaten/tmp/lauf_o1218/, /media/oem/rcdaten/tmp/sr1219/vergleich_4fach.jpg, Rückschritt-Bilder /media/oem/rcdaten/tmp/rueckschritt_bilder/.
- Integrations-Worktrees (rcdaten): int1218o, int1218p, sr1219, ez1219, fl1219, rs1219, main1218 (Vergleich). Kurzketten-Repos verlinken tools/ per Symlink auf den Worktree: Worktree während/nach Lauf NICHT ändern.
- Viewer-Ordner /media/oem/rcdaten/tmp/viewer_1219/ (schwabentor_wolke.html, 6,7 MB). Schnelltest-Logs /media/oem/rcdaten/tmp/schnelltest_*.log.

## Vorsicht
- Keine Zweige nach main; Bezug/Sollwerte nie lockern; Fix 2 (`29b092da9`, Wandniveau ohne Steinzellen, ändert Generator auf allen Wänden) ist zurückgestellt bis gepaarte Messung.
- Root 4 GB frei; keine Worktrees unter .claude/worktrees (gesperrte alte: agent-a25506bd…, agent-ac73e587…, agent-a649e5c2… mit 273 Änderungen – nicht anfassen).
- Kein voller Schnelltest neben einer laufenden Kette; max. 2 Agenten + 1 Kette.
