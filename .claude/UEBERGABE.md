# Übergabe 12.12.2026 19:17
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, BAUWEISE-Zahl + Bild vor Fortschrittssatz, Schätzungen = ANNAHME. TOKENS EXTREM SPAREN (GPU darf kosten): Skripte vor LLM, cut/head, Läufe nur per `python3 -I tools/lauf_kurz.py <kurz_ordner>`, Warter statt Polling.

## Auftrag
- Aktives /goal (12.12.): V3-Hybridmethode Fotos → druckbares H0-Modell autonom verbessern; Abweichungsfinder als Arbeitsliste; nur nach bestandener Prüfung übernehmen.
- Nutzer 12.12. abends: „Ich will ja die Methode verbessern." · zu V3-Werkzeug: „V3 ist halt ein Spezialfall … was machen wir bei einem neuen Teil?" → Finder statt V3 als Massstab, V3 nur Eichung · „Ja, okay, mach halt." (Rangliste + Ursachenstufe) · Treppendach: „Das wäre doch ein klassisches Beispiel für eine Methodenverbesserung." · „Aber um den rot markierten Bereich geht es ja eigentlich." (obere Haube/Spitze, nicht der kleine Anschluss-Kasten).
- Ziel in einem Satz: Methodenlücken allgemein schliessen (Finder sieht Form vor Wand nicht; Fleck ohne Bauteil hat keinen Abnehmer; Drehkörper an Wand), Schleife schneller.

## Erledigt und geprüft
- Kurzkette `kurz_20261212_173145` (main 69425d8f1) ausgewertet: rc 6, 27,8 min, STL BYTEGLEICH zu 140240 (sha 7d467986), neu schlechter 0, rot 2 (Massliste 2/48, Erfindung Tordurchfahrt – beide alt). Bilder + 3D-Seite an Nutzer: https://claude.ai/artifact/X1aPyZYN71M9qrPjYZkejf (Version 1797094965-6143, Stand main 17:31 + Vorlauf). Finder meldet bei gleichem STL 4 rest_rueckschritt (Rauschen, Bilder gleich).
- Laufzeit zerlegt (Doku `Doku/projekt/betrieb/laufzeit-gpu.md`, Commit b7aa44673): 50→20 min = Ableitung nur betroffener Stufen (d68a8f85e) + Auswertung nebeneinander (nur mit JOB_RAM_MB=9000). Sockel ~14 min: Start 2, 4× bauen_abnehmen je 50–60 s, Auswertung 8,5 (Tiefenprobe 330 s). Tiefenprobe-Nullpaar offline 143432=152822 bytegleich bis auf `datum` + `liste_sha1` (roh, mit Laufpfad) → Freigabe würde am Verbraucher scheitern.
- Zweig `massliste-traufe-1212` (nur Kopfzeile lauf_kurz) nach main (01f883cb3), gepusht. Zweige-Inventur 0 gefährdet.
- Zweig `flecken-rangliste-1212` (gepusht, NICHT gemergt): `tools/flecken_rangliste.py` + Test (0 Fehler) + Kurzketten-Stufe + lauf_kurz-Zeilen; von mir ergänzt Seite Innen→seite_aussen (e68fad579). Lauf 173145: 106 Modellflecken, 31 Gruppen; Top 10: 8 mit Stufenurteil, 2 URSACHE UNBEKANNT. Schnelltest im Zweig: 4 Fehler (3 bekannte + `kurzkette_ableiten Rechenzeit 10,2 s < 10 s` = Zeitgrenze unter Last, ungeprüft ob durch Zweig), Ausgabe `/media/oem/rcdaten/tmp/flecken_rangliste/`.
- Befund KET184 eingetragen (Formauftrag ohne Abnehmer, Treppendach-Anschluss, Finder-Befund 8 seit 08.12. = MM35). Auftrag vorbereitet `.claude/auftraege/FLECK_ZU_GESTALT_1212.md` (0aa2f473a).

## Läuft gerade
- nichts (beide Opus-Agenten am Wochenlimit abgebrochen, Reset 13.12. 9:00). Dauerdienste rcpark-handy-1211/leistungsprofil/platz-waechter normal.

## Nächste Schritte
1. `flecken-rangliste-1212` abnehmen (3d-agent-abnahme): `cd .claude/worktrees/agent-a3fca24f3c4343ec3; python3 -I tools/test_flecken_rangliste.py`; prüfen ob `kurzkette_ableiten`-Fehler auf main auch kommt (`python3 -I tools/test_kurzkette_ableiten.py` o. ä. im Haupt-Checkout); dann mergen (3d-zweig-einpflegen).
2. `stein-einigkeit-1212` (WIP-Commit d60152a0f, gepusht, UNGEPRÜFT): Agent nach 9:00 per SendMessage fortsetzen ODER selbst: `python3 -I tools/test_stein_einigkeit.py` im Worktree `.claude/worktrees/agent-a42139d0392a5e99e`, Belegbilder `/media/oem/rcdaten/tmp/stein_einigkeit/` (nach_zone_w06.jpg, b_w0*.jpg) ansehen; Testdaten-npz bis 351 KB (< 1 MB ok). Dann Probe-Kurzkette (neuer Worktree von main, `JOB_GPU_MB=2500 JOB_RAM_MB=9000`).
3. Auftrag FLECK_ZU_GESTALT ergänzen um die 2 Punkte des Nutzerbefunds (rote Markierung): (a) Finder prüft Umriss auch VOR WAND (heute nur vor Himmel – obere Treppenhaube/Spitze ohne jeden Befund oberhalb z 13,4; Magenta-Punkt an der Spitze wurde kein Befund, ANNAHME kamerarest_umriss-Regel), roter Test mit Attrappe zuerst (Skill fehlersucher-luecke); (b) Drehkörper, der eine Wand berührt, nicht voll rund annehmen (drehprofil_punkte misst nur gegen Himmel, Wandseite ungemessen; Foto 054: Haube angelehnt, Spitze an der Turmwand). Dann Agent starten (Planschritt-AUSNAHME mit Nutzerzitat 18:10).
4. Laufzeit: liste_sha1 in tiefenprobe_flecken über normalisierten Inhalt + Nullpaar-Probe + Freigabe; danach Tiefenprobe je Fleck übernehmen (grösserer Hebel); prüfen, ob 1× statt 4× bauen geht.
5. 86+ Befunde ohne Entscheidung triagieren; Plan-Datei > 24 h → Skill `plan-schleife` vor weiteren Agenten.

## Entscheidungen des Nutzers
- ✓ Methode statt Speziallösung; V3 nur als Eichung des Finders, nicht als festes Ziel-Werkzeug (12.12. abends). ✓ Rangliste + Ursachenstufe bauen.
- ? Strengeres Massliste-Tor (`massliste-uneinig-1212`) nach main? · ? Mond-Zweig `uhr-mond-1212` · ? Fotoauftrag Süd-Uhr · ? Worktree `/media/oem/rcdaten/rc-park_wt/pick-par1212` löschen (braucht „Ja").

## Fehler und Lehren dieser Sitzung
- Beim Treppendach erst am kleinen Anschluss-Kasten vorbeigeredet; Nutzer meinte die ganze obere Haube (Form vor Wand, ungeprüft). Lehre: Nutzermarkierung zuerst gegen Originalfoto lesen, nicht gegen Finder-Kasten.
- Kurzkette auf main ohne Codeänderung = 28 min für bytegleiches STL; Ergebnisübernahme greift für Finder nicht zuverlässig (diesmal 344 s gerechnet).
- Zwei Opus-Agenten gleichzeitig am Wochenlimit verloren → Zweige sofort WIP-committen + pushen; Teile ohne Agent selbst abschliessen.
- Laufzeit-Lehre steht in `Doku/projekt/betrieb/laufzeit-gpu.md` (Versucht 12.12.).

## Wichtige Pfade und Befehle
- Läufe heute: 140240, 143432, 152822, 173145 unter `/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/`. Viewer-Bau `/media/oem/rcdaten/tmp/viewer_1212/` (Publish nur aus Scratchpad-Kopie möglich).
- Finder-Bild Treppendach: `<kurz_173145>/finder/liste/bilder/b008.jpg`; Fotos `daten/schwabentor-1122/fotos/commons_orig2__054.jpg`, `__188.jpg`.
- Rangliste: `python3 -I tools/flecken_rangliste.py <lauf>/repo/modelle/schwabentor-1122 --lauf <lauf> --json <aus>` (im Zweig).

## Vorsicht
- Haupt-Checkout: `modelle/stl/kaufhaus_grob3_teile/{,lage/}teil_03.stl` (> 1 MB, kein LFS) und `tools/befunde_status.json` (enthält KET184) uncommittet – STL nicht committen.
- Worktrees der zwei Agenten nicht löschen (Fortsetzen per SendMessage möglich). Keine zweite Kette parallel.
- rcdaten 95 % voll (109 GB frei); Root knapp – vor Jobs `python3 -I tools/vorab_check.py`.
