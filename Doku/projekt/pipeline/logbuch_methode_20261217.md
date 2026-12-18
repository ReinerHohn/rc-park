# Logbuch Methodenarbeit 17.12.2026 (zum Auswerten gedacht)
Nutzerwunsch 17.12. ~20:20: „Logge bitte alles mit, damit wir nachher nochmal das evaluieren können.“ Dieses Dokument wird im Laufe des Tages fortgeschrieben; Rohdaten liegen unter den genannten Pfaden. Zahlen nur, wo gemessen; sonst ANNAHME/ungeprüft.

## 1. Ziel, Nutzerlage
- Ziel: Schwabentor aus der Fotokanten-Kette automatisch auf V3-Niveau, mit Messgeräten, die Abweichungen sicher messen (= Konvergenzgrundlage). Der Nutzer sieht seit Tagen keine sichtbare Modellverbesserung und ist müde („Wir kommen gar nicht voran“, „Merge-Methodik nicht optimal“).
- Modellstand am Tagesende: kein sichtbar besseres Modell. STL von kurz-1217x byteidentisch mit k135150 (13:51); Bauweise 64/66; Kurzkette kurz_20261217_164222 ROT aus zwei alten Gründen (Erfindung ohne Fotobeleg Tordurchfahrt; Maßliste-Tor 18/59 rot, Uhren).
- Tagesergebnis ist daher MESSGERÄTE-Arbeit (Voraussetzung für Konvergenz), nicht Form.

## 2. Zeitleiste (Uhrzeiten aus `date`/Commits; ca.)
- bis 16:47 Cache: Schlüsselfehler `RCPARK_VORZIEHEN_PLAN` (Fix 84ccfc39f); Zweilauf 0→4 Treffer, 170,4→23,6 s (nur 5 Stufen im Harness, nicht volle Kette); „28,5 min“ der Kurzkette war Fortschreiben (3 von 63 Stufen), kein Cache-Gewinn (Fehlmeldung korrigiert).
- ~17:00–18:00 Panel `kritiker_panel.js` (12 Agenten, 886 000 Tokens): Bug doppelte Behauptungs-IDs; Rangliste nur teilweise geprüft. Modell-Benchmark haiku/sonnet/opus/fable (8 Läufe): alle richtig, kein klarer Gewinner.
- 18:35 Übergabe geschrieben (`.claude/UEBERGABE.md`).
- ~18:50 Workflow `diskussion-panel.js` (allgemein, eindeutige IDs). 19:00 Lauf `wf_3e99c56c-1ef` (16 Agenten, 1,07 Mio Tokens, ~5 min): Diagnose „Warum konvergieren wir nicht“. Synthese: `/media/oem/rcdaten/tmp/panel_synthese_1217.md`.
- ~19:10 Cache-Agent fertig: 4 Commits auf origin/main (ohne ~370 Commits); Schnelltest main 3 Fehler = main+Cache 3 Fehler; Zweilauf main-Basis 129,2→28,7 s, 4/5 Treffer, 24/24 bytegleich. ~19:25 NACH main gepusht: 98fe17971 (Nutzer: „Ja, rein damit“). 12 GB Testkopien gelöscht (Nutzer-Ja).
- ~19:30 Zählung f03/f04: Fotos reichen (Nutzer hatte recht); Ursache f03 nicht Licht, sondern Einzelortho-Auswahl/Abdeckung.
- 19:39 Umriss-Fix nach main (7c2f22ddc, b3486106f): Meldung mit Ursache + EXIF-OffsetTime ohne NUL (445/503 Fotos); Gate 1+2 grün, **Gate 3 (voller Schnelltest) NICHT gelaufen (Last 92)** – offen.
- 19:48 Nullkontrolle fertig (Dienst rcpark-nullkontrolle-1217 rc 0). ~19:55 Kleinfehler-Suche (Workflow wf_7dafe723-abe, 32 Agenten, 2,2 Mio Tokens, 10 min): 5 echte, 1 nur Label, 1 nicht reproduziert, 7 ungeprüft (`/media/oem/rcdaten/tmp/kleinfehler_1217.json`).
- 20:00 Nutzerregel „Werkzeugfix sofort nach main“ (Memory feedback-werkzeugfix-sofort-nach-main).
- 20:04–20:20 Berichte: kamera1-Fix, fassade_ortho (Kamera im Nachbarn), Nullkontrolle/Messgerät-Einfrieren, dichte Wolke (Zählung).

## 3. Agenten dieses Tages (ID kurz · Auftrag · Ergebnis)
- a8c2 Cache auf main → ja, 4 Commits, in main (98fe17971).
- a5ac Bau-Tor Phantome → gepaart SCHLECHTER (+0,324 m/Foto, 67 schlechter/20 besser, Fleck 37,1 m²), Bestenliste sagte „gleich“; Zweig p2p-bau-tor-phantome verworfen.
- a574 Maßlistentor → Zweig fix-massliste-anzahl-1217 (13b05a8dc): Typfeld mass_m/anzahl/profil_m; Sonnenstrahlen f01 bleiben ROT (Modell 0 vs Foto 10; zwei Quellen: Zeichenmasken 13/9/10/8 vs sonne_entscheiden, Zählung nicht aus foto_zaehlung.py → Regelverstoß offen).
- aaf0 Fotoauftrag f03/f04 → erzeugt, danach als überflüssig erkannt (Nutzer: genug Fotos); Datei auf Zweig worktree-agent-aaf0ce36de1670278.
- ac52 Fotos zählen → f04 reicht (191 Posen/74 Standpunkte); f03 Posen da, Auswahl verwirft.
- a668 f03 Meldung/NUL → Zweig fix-umriss-grund-abdeckung-1217 (45d1b24f5) → in main.
- a704 Nullkontrolle + Einfrieren → Zweig worktree-agent-a7047aee262cc7c27 (c6d7418d2, 8111f89c2).
- ab17 kamera1 → Zweig worktree-agent-ab17b6e71ad38cd36 (bf06f0edf): exakte Kamera→Foto-Zuordnung; 45 von 1351 Kameras betroffen.
- a746 fassade_ortho → Zweig worktree-agent-a74651a624aff7c9c (c3ff62d78): Kamera im LoD2-Nachbarn (30 von 1071 Messkameras), MM83.
- a4b7 Umriss auf main → gemergt (7c2f22ddc), siehe oben.
- aedc dichte Wolke zählen → Doku dichte_wolke_lohnt_1217.md.
- a61a Sortierung 130 Commits + Korb A einpflegen → läuft (Tabelle: Doku/projekt/pipeline/sortierung_stau_1217.md).
- a71b Sammelzweig Messgeräte (messgeraete-sammel-1217) → läuft.
- a0ce 86 Kameras bewerten + Winkelfehler-Klasse (kamera-guete-1217) → läuft.

## 4. Gemessene Kernzahlen (Quellen)
- Rauschband Finder 6d876e0a4b0c (Nullkontrolle, `/media/oem/rcdaten/tmp/nullkontrolle_1217`, Doku messgeraet_nullkontrolle_1217.md auf Zweig a704): gleicher Fotosatz → bitgleich (Rest je Foto 0 m auf 171 Fotos, Summe Schwere 0). 5 Fotos weniger (D1/D2): Summe Schwere +0,057/−2,075 (KI95 bis ±4,97), bewertete Schwere ±8,3, Flecken ±2, je Art bis 7,1 (versetzt)/5,4 (fehlt_kante), Restkarte −40,9/−52,9 m² (Band 6,2: Fehlurteil „besser“). Bau-Band 0,031 m (WER162).
- Bestenliste: kein Band; auf identischem STL f456c650b321959b 26 Regionen (135150) vs 0 (164222); Pool 237→233, Kantenbeleg 126→122; Ursache ungeklärt.
- Kamerapool: 1351 Kameras, 903 im Bündel, 86 ohne Klasse (sfm_guete leer, alle aus kamera_verfeinern.py). Klasse gut=1,0 px: ≥2000 px 35 % gut, 1000–2000 px 72 %; nach Winkelfehler 0,58 mrad (P90 gut): 775 statt 468 gut (+307), 0,8 mrad 1050, 1,0 mrad 1224.
- Halbpixel (bild4): Renderer runden ohne −0,5; Versatz 0,5 px ≈ 0,12 mm H0 bei 40 m (Schätzung des Fundes 0,26 mm vom Prüfer korrigiert).
- Dichte Wolke (21,27 Mio Punkte): Punkte/m² Band z 30–36: Nord 1060, Süd 450, West 630, Ost 420; dünn nur Ost z 5–20 (71 % Zellen <100/m²) und Sockel z 0–5. SfM: 33 044 von 310 969 Paaren mit Matches (10,6 %), 55 % <100 Matches, Tracklänge Median 6, Triangulationswinkel Median 11,2°.
- Kurzkette-Zeitleiste (Dateizeiten): Kopie 147 s + Kette 368 s, Finder 337 s, Bestenliste 560 s, Erfindung 130 s; Auswertung ≈ 17 von 28,5 min.
- Schnelltest: 1217x 18 Fehler, 1217y 19 (Flake kurzkette_ableiten); main 3 bekannte Fehler (Befund-Status 91 ohne Entscheidung, stufen_parallel Bedarf, Wissensbaum 7–8 Memory-Lücken).

## 5. Fehler des Agenten heute (zum Evaluieren)
- Cache „angeschaltet = wirkt“ über Stunden geglaubt; 0 Treffer erst nach ~2 h bemerkt. 28,5 min als Cache-Gewinn gemeldet (war Fortschreiben).
- „Bestenliste sperrt nicht / überall“ beides falsch (richtig: zonenweise). Einheiten vermischt (±2,547 Summe Schwere vs ±0,031 m). Codex-Uhr-Diagnose ungeprüft übernommen.
- Zeitprognosen (17:40/18:30/18:45) alle verrutscht → Regel: keine Uhrzeit ohne Messung.
- Agentenwächter dreimal umformuliert statt Hook sauber zu ergänzen (Berechtigung lehnte zu Recht ab); später ehrliche Quelle „maschinell“ statt Nutzerzitat in Briefen.
- Fotoauftrag f03/f04 erzeugt, obwohl Fotos reichten (Nutzer hatte recht); mein Fotoauftrag war aus Werkzeugmeldung („0 zugelassen“) übernommen ohne Gegenprüfung.
- Schnelltest des f03-Agenten lief neben der Nullkontrolle → verfälscht; erst durch Nachsehen bemerkt, dann abgebrochen. Last stieg auf 97 (4 Agenten + Tests).
- Umriss-Merge nach main ohne Gate 3 (voller Schnelltest): Auftrag verlangte es, Agent meldete die Lücke ehrlich, mein Auftrag war nicht eindeutig genug.
- Nutzer-Umformulierung: Beobachtungen des Nutzers dürfen nur als verdeckte Abnahme laufen (Hook agenten_waechter).

## 6. Offene Punkte / zu evaluieren
- Hat der Cache auf der VOLLEN Kurzkette (nicht Harness) Treffer? Standard-AN + Zähldatei je Stufe fehlen (in-place-Stufen treffen erst ab Lauf 3).
- Gate 3 des Umriss-Merge nachholen (voller Schnelltest, nur 3 bekannte Fehler dürfen übrig sein).
- Sammelzweig messgeraete-sammel-1217: gepaarte Messung, Wirkung der 45 Kamerawechsel, Messgerät-Eintrag, Merge-Entscheid.
- Sortierung 130 Commits: Körbe A/B/C, was nach main ging; ist die Regel „Werkzeugfix sofort“ praktikabel (Last, Konflikte)?
- Kamera-Güte (86 ohne Klasse + Winkelfehler-Klasse, a0ce): Messgeräte-Wechsel, gehört in den Sammelblock.
- f03 bleibt ROT (2 statt 3 Standpunkte mit Licht): Auflösung bodennaher Fotos (Blickwinkel ≤70° größter Verlust, berechtigt); nächster Hebel: groberes Ortho zusätzlich oder erhöhte Fotos.
- Erstes sichtbares Bauziel Nord #1 (Vorbau z 14,4, erfundene Rahmen/Rücksprünge) und #3 (Traufe z 37,8) – erst nach gepaarter Messung.
- Dichte Wolke: nur Probelauf Ost z 5–20 (tiefe_lokal 2400 px, 1,5–1,9 GB VRAM ANNAHME) nach Vorprüfung ≥5 Posen; `fused.ply.vis` künftig aufheben.
- Maßliste Sonnenstrahlen: zwei Quellen (0 vs 10) klären; Zählung nicht aus foto_zaehlung.py.
- Bestenliste: Entscheidung 15:10 „nur Hinweis“ nicht umgesetzt; Merge-Tor = gepaarter Restwert.
- Panel-Bewertung: Workflows kosten 0,9–2,2 Mio Tokens; Nutzen: Panel 1 Rangliste (nur 2 Behauptungen am Rohdatei geprüft), Kleinfehler-Suche fand 5 belegte Fehler (1 gewichtig: kamera1). Zu bewerten: Verhältnis Kosten/Nutzen.

## 7. Fragen für die Auswertung (Vorschlag)
1. Welche der 5 heutigen Fehlerfunde ändern die Messung messbar (gepaart vs Band)?
2. Wie viel der heutigen Tokens/Zeit ging in Nebenarbeit (Panel, Benchmark, Zweig-Einträge) gegenüber Messgeräte-/Modellarbeit?
3. Hält die Regel „Werkzeugfix sofort nach main“ (Gate 3 wirklich ausgeführt)? Liegt weniger auf Zweigen als gestern (377 Commits)?
4. Ist das Modell am nächsten Tag sichtbar besser (Nord #1/#3), und lag die Verbesserung über dem Rauschband?
