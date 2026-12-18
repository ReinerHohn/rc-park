# Übergabe 18.12.2026 13:45
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, Bild vor Zahl, Schätzungen = ANNAHME, keine Zeitversprechen ohne Messung.

## Auftrag
- Ziel: Schwabentor automatisch aus der Kette, mindestens V3-Niveau; sichtbare Verbesserungen im 3D-Modell.
- Zitate 18.12.: „Relief und ausladende Füße will ich haben und den Brunnen" · „Steine sind viel zu abgeflacht" (Relief = Kernfeature) · „Es soll automatisch erkannt werden" · „kein Spezialwerkzeug. Es muss allgemein erkannt werden" · „Die Lage vom Fuß und Brunnen ist richtig, alles andere ist schlecht, weil es nur Quader sind" · „Das mal ein Main" (= Sammelstand nach main, erledigt).
- Schlusszeile jedes Berichts ZWEIGETEILT: 3D-Seite geändert ja/nein + Kette in main ja/nein, BAUWEISE.

## Erledigt und geprüft
- main `ed5b74d17` (13:36): Sammel Steinrelief V3-Weg + Brunnenstock/Kranz/Eckfuss, auf Nutzerwunsch NICHT abgenommen gemerged. Schalter zurück: `RCPARK_STEIN_V3WEG=0`, `OHNE_FUSSKOERPER=1`. Tests einzeln grün (fuss_koerper, stein_v3weg, vorsprung_kantenparallaxe, quader_raster, ortsteine), Wissensbaum 0 Lücken. Voller Schnelltest NICHT gelaufen.
- 3D-Seite https://claude.ai/artifact/X1aPyZYN71M9qrPjYZkejf Version 1797596972-8cd4: Stände „Relief + Fuss + Brunnen" (Teilbau 13:26) | Kette k164222 | V3. Alle Pflichtansichten angesehen.
- Abnahmen in `masstabelle.json` `beobachtungen_offen` (Relief flach/Kastenprofil, Steine auf Malerei, Fuss/Brunnen Lage ok/Gestalt abgelehnt).
- Befunde: Kette baute Kastenprofil statt Kuppen (Profilschnitt `/media/oem/rcdaten/tmp/steinrelief1218/profil_sued_w06.png`); Quaderkarte hält Malerei für Stein, Scan-Rauheit trennt (Mauerwerk 0,80 cm, Malerei 0,42, Putz ~0,40), Steinzone Süd 53,6 → 25,1 m².

## Läuft gerade (RAM 15 GB = ein schwerer Bau zugleich; Reihenfolge: kurze Bauten, dann Kettenlauf, Messjobs zuletzt)
- Agent ad0ffb804d7ec6f99 Steinrelief (Zweig steinrelief-v3weg-1218, 1ae624b6a): Nullkontrolle V3WEG=0, dann sued9 (Kuppe + Steinzone). Verdacht Überveto Westwand w00. Ablage `/media/oem/rcdaten/tmp/steinrelief1218/`.
- Agent a25506bd869ecc30e Fuss/Brunnen (fuss-koerper-1218): allgemeine Erkennung „Körper vor Modellfläche" im Finder + Gestalt aus Silhouetten → Profilkörper; Positivkontrolle an gebautem Vorkörper. Ablage `/media/oem/rcdaten/tmp/fusskoerper1218/`.
- Agent ac73e587441527751 Turmecke (eckumriss-f00f03-1218): Wanddrehung f03 ~1,4°, oberes Band, danach Finder-Lücke Südgesims (Skill fehlersucher-luecke). Job eckwand-bau5-1218 wartet.
- Agent ac94d9c71c3093348 Messgerät (tools/detail_treue.py): Schattenrelief-Mass + Silhouetten-Rauheit mit Dosen.
- Job `kurz-int1218m` (Worktree `/media/oem/rcdaten/rc-park_wt/int1218m`, Log `/media/oem/scan/rc-park_daten/job_logs/kurz-int1218m.log`): Kurzkette auf main, 65 Stufen, wartet auf RAM. fassaden_kette + mono_messkoerper von der Kurzkette NICHT geprüft → ggf. voller Lauf. Danach Skill lauf-auswerten, handy-3d, Druckprüfung.

## Nächste Schritte
1. `systemctl --user list-units 'rcpark-*'`; Agentenberichte an Bildern prüfen (3d-agent-abnahme), Abnahmebilder sofort an den Nutzer.
2. Kurzkette auswerten (lauf-auswerten): Bild neben Bestand, BAUWEISE, prüfen ob Relief im STL steckt.
3. Gestoppte Messläufe nachholen: `/media/oem/rcdaten/tmp/detaildosen1218/lauf_voll.sh` (6 fehlende 1280er), kamwie1218 (Finder-Kennung 8ca522951619 neu setzen).
4. `python3 -I tools/zweige_inventur.py --kurz`; fertige Agenten-Worktrees entfernen (Root nur ~3,7 GB frei).
5. Drei Hooks als Dateien vorbereiten (Nutzer trägt ein).

## Entscheidungen des Nutzers
- ✓ Steinoberfläche nach V3-Weg (Scan-Relief + Annahmen) erlaubt; Kanten/Masse weiter Fotokanten.
- ✓ Erkennen automatisch und allgemein, kein Spezialwerkzeug/-agent je Bauteil; Picks nur als Kontrollwerte.
- ✓ Sammelstand in main trotz fehlender Abnahme. ✓ Tempo erst ohne Kosten (kein Cloud-Rechner).
- ? Fotos: Südseite oben mit beiden Ecken, Fusslinie + Becken ohne Fahrräder, Füsse NO/NW, Streiflicht.

## Fehler und Lehren dieser Sitzung
- Vereinfachtes Viewer-Netz nicht angesehen → eckige Fenster gezeigt; jetzt `--dreiecke 600000 --max_mb 13`.
- Kennzahl „Spanne je Stein" = V3, Auge sagt flach → Messgrösse traf den Seheindruck nicht (Profilform).
- Ziel „≥ 90 % Quaderkarte belegen" erzeugte Steine auf Malerei. Turmecke-Auftrag ohne wissen_suchen vergeben. Spezial-Wandvergleich beauftragt, vom Nutzer gestoppt.
- „Modell geändert: nein" war missverständlich, solange die 3D-Seite einen Teilbau zeigt (Memory feedback-bericht-modell-geaendert-und-rohdaten).

## Vorsicht
- Fusskörper-Masse in main stammen aus Handpicks (`modelle/schwabentor-1122/fuss_koerper_picks.json`) – Automatik ersetzt sie.
- Voller schnelltest.sh nie neben laufenden Jobs. Agenten nicht doppelt starten. publish_files nur aus dem Scratchpad.
