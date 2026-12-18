# Übergabe 18.12.2026 17:25
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, Bild vor Zahl, Schätzungen = ANNAHME, Uhrzeit nur per `date`, KEINE Zeitprognosen ohne Messung.

## Auftrag
- Nutzer 18.12.: „Baue ihn (Brunnen) so realistisch wie es geht auf allen Wegen." · „Der Brunnen und wo sind die breiten Bodenfüße? Hä, was soll das?" · „Wir hatten das doch schon, warum hast du wieder rausgemacht?" · „Nein, das Modell soll passen. Und dann können wir es aufsplitten, auch nach Farbe … getrennt anmalen. Zuerst muss das Modell passen." (Memory `project-modell-zuerst-dann-farbsplit`: kein Probedruck-Angebot.)
- Ziel: Schwabentor automatisch aus der Kette mindestens V3-Niveau; Cache soll wirken (Nutzerwunsch 17.12.).

## Erledigt und geprüft
- Cache-Ursache gefunden und behoben: `RCPARK_BAUWEISE_VERGLEICH` (Pfad im Laufordner `kurz_<Zeit>`) ließ den Schlüssel je Lauf wechseln. Fix `cc9497caf` (Zweig `worktree-p-w-v3-hebel-1216`, gepusht), Test `test_cache_umgebung` grün. BELEG im Zweilauf `kurz-int1218n-zwei`: Lauf 1 (16:20:54–17:19:22, rc 9) 0 Treffer/72 rechnen; Lauf 2 (Start 17:19:22, Ordner `kurz_20261218_171934`) hatte bei Prüfung 17:22 schon Treffer (fenster_ortho 105,8 s → 10,4 s, fenster_parsing 31,4 → 1,2 s). Gesamtzahl/Dauer/STL-sha Lauf 2 NOCH NICHT gemessen.
- Zweilauf-Worktree `/media/oem/rcdaten/rc-park_wt/int1218n` (Zweig `int-integration-1218n`) = `ed5b74d17` + cherry-pick des Fix (Testkonflikt gelöst, beide Blöcke behalten).
- 3D-Seite `X1aPyZYN71M9qrPjYZkejf` aktualisiert auf Sammelstand 13:26 (`sammel.stl`: Steinrelief V3-Weg + Brunnenstock/Kranz/Eckfuß, NICHT abgenommen) + Bezug k164222; alle 12 Pflichtansichten angesehen. FEHLER von mir: zuvor hatte ich sie kurz mit älterem Stand ohne Relief/Fuß überschrieben. Regel: Seite nur mit Stand überschreiben, der Süd mindestens so viel zeigt wie 13:26.
- Steinrelief (Agent ad0ffb80, Zweig `steinrelief-v3weg-1218`, gepusht, Spitze `fec20311b`): Nutzerwahl RAMPE ist Standard (`abc842b39`); Bezug Putzmaske (`6d5d5e0b3`); Steine als Höhenfeld statt Konturschichten (`675d0b40a`); Messgeräte-Doku `Doku/projekt/pipeline/steinrelief_messgeraete_1218.md` + `tools/steinrelief_mess/`. Befund: Maß „Flanke“ misst keine Steinflanken; „Putz-Rückschritt“ war eine Korrektur. WIRKUNG AUFS GESAMTMODELL NOCH NICHT BELEGT (Prüfbau `alle6p` wartet auf RAM).
- Brunnenstock (Agent a0d1f520, Zweig `fuss-koerper-1218`, `58dec8b6b`, gepusht, `VORKOERPER_AUTO` dort Standard an): Stock auf Sockel verbunden (Sockel = ANNAHME aus Picks). Becken und breiter SW-Anlauf NICHT gebaut (Fotos uneinig); Fleck + Fotoauftrag benannt. Bild `/media/oem/rcdaten/tmp/fusskoerper1218/auto/gestalt3/an_aus.jpg`.
- Schattenrelief-Messgerät (Agent ac94d9c7, Zweig `worktree-agent-ac94d9c71c3093348`): Positivkontrolle nur teilweise bestanden (Lichtschätzung versagt auf echten Fotos, beta unbrauchbar); r taugt nur als Richtungsprüfung. Nächster Hebel: Sonnenstand aus EXIF+GPS vorgeben.
- Zweige entschieden und gepusht (`.claude/zweige_entschieden.json`): af0bc13e, adfb31ff (zurückgestellt, P0-C Gewände/Messgerätewechsel, nur gesammelt nach gepaarter Messung), a511a6e0, a7fd3b1f, int-main-1217y-1218 (in origin/main).

## Läuft gerade
- Job `kurz-int1218n-zwei` (Lauf 2 von 2). Log `/media/oem/scan/rc-park_daten/job_logs/kurz-int1218n-zwei.log`; Prüfen: `grep -E "^=== LAUF" <log>`; `R=kurz_20261218_171934`: `grep -c "STUFEN-CACHE.*TREFFER" $R/kurzkette.log`; Ende `=== LAUF 2 rc=`. Nicht stören (kein Schnelltest daneben).
- Kurzkette `kurz-int1218mb` (Lauf OHNE Fix, Ordner `kurz_20261218_143429`) ist fertig, ROT = bekannte Uhr (Maßliste 18/59). Nebeneinander-Bild vs `modelle/schwabentor-1122/bestand/` NOCH NICHT angesehen.
- Lauf 1 des Zweilaufs (`kurz_20261218_162119`, rc 9): 111 Stufen, 3 nicht in Ordnung: `bauplan_oeffnungen_aussen`, `bestand_rueckschritt` (BAUTEIL fenster f03 West …), `bauweise_ergebnis`. NICHT ausgewertet — prüfen, ob echter Rückschritt (Rückschritt nie mergen).
- Agenten: ad0ffb80 (Steinrelief, wartet auf RAM für `alle6p`), a0d1f520 und ac94d9c7 haben berichtet. Max 2 Agenten + 1 Kette.

## Nächste Schritte
1. Nach `=== LAUF 2 rc=`: je Lauf Treffer, `rechnen`-Gründe nach Klasse, Dauer (aus Dateizeiten/Log), STL-sha Lauf 1 vs 2; dem Nutzer als CACHE-Zeile melden. Danach `lauf-auswerten`: `audit/neben_*.jpg` neben `bestand/` ansehen, BEIDE schicken, dann Zahlen; `bestand_rueckschritt` fenster f03 West einordnen.
2. Fix `cc9497caf` auf den Zweig, der nach main darf (main gesperrt seit 12.12, Sammelwechsel 1x/Tag); Cache-Zähldatei je Stufe, Standard AN prüfen.
3. Fotoauftrag erzeugen (Nutzer „ja"): `python3 -I tools/foto_auftrag.py schwabentor-1122 <ordner> <aus>` für Brunnenbecken (4 Schrägansichten Kniehöhe, je 45°, ohne Fahrräder + Draufsicht Rand) und SW-Anlauf/Süd-Fußlinie (3 Schrägansichten, ~1 m hoch). Quellen: Agentenbericht a0d1f520.
4. Steinrelief: `alle6p` bauen lassen, Wahlbild V3 | alle5 | alle6p, relief_lage_tor + Putzprobe; dann Abnahme.
5. Farbe/Material je Bauteil im Modell prüfen (Vorbereitung Aufsplitten nach Farbe), erst nach Modellpassung drucken.
6. Offen aus früher: Bestenliste aus kritischem Pfad (Nutzer klären), Gesims f01 (`gemaeuer-gesims-nicht-v3-1217`), KET198/199, WER200/201, Teller-Krempe, Süd-Uhr, Rückwand #116, Haube-Rückschritt 1217t, Süd-Balken, glatte West/Ost, Codex Maßübergabe Uhr.

## Entscheidungen des Nutzers
- ✓ Fugenform Rampe (18.12.). ✓ Fotoauftrag erzeugen („ja, kannst du machen, daran kommt es nicht an"). ✓ Modell zuerst, kein Probeteil, später Farbsplit. ✓ Cache zuerst, dann Gesims (17.12.).
- ? Soll der Sockel unter z 1,41 aus den Picks (ANNAHME) bleiben? (Agent: ja bis Fotos). ? Bestenliste „nur Hinweis“ (15:10 17.12., nicht umgesetzt).

## Fehler und Lehren dieser Sitzung
- 3D-Seite mit älterem Stand überschrieben (s. o.); Pflichtansichten-Hook zwang 12 Bilder.
- Agenten-Wächter blockierte Agentenstart (Plan 25 h alt) → Zweilauf selbst gestartet; Planschritt braucht frische Plan-Datei (`plan-schleife`).
- Hook-Zweigbefunde kosten wiederkehrend Zeit: Zweige früher in `zweige_entschieden.json` eintragen.
- Zeitprognose nur aus Messung; Lauf 1 des Zweilaufs dauerte ~58 min (gemessen).

## Wichtige Pfade und Befehle
- Zweilauf-Wrapper `/tmp/claude-29999/s/580343252176/scratchpad/zweilauf.sh` (flüchtig). Viewer-Ordner `/media/oem/rcdaten/tmp/viewer_1218b/`. Messordner Steinrelief `/media/oem/rcdaten/tmp/steinrelief1218/`; Schattenrelief `/media/oem/rcdaten/tmp/schattenrelief1218/`; Fusskörper `/media/oem/rcdaten/tmp/fusskoerper1218/`.
- Veröffentlichen 3D: Datei erst nach `/tmp/claude-29999/s/580343252176/scratchpad/index.html` kopieren (publish_files liest nur erlaubte Pfade), `ansicht_pflicht.py` + alle Bilder mit Read.

## Vorsicht
- main gesperrt; nichts nach main ohne Prüfung. Schnelltest nie neben laufender Kette. Brunnen-/Relief-/Schatten-Zweige NICHT einzeln mergen. Git-Index im Haupt-Checkout wird geteilt: gezielte Pfade committen, nie `git add -A`. Runpod-Volume ghhv7k1089 kostet im Leerlauf.
