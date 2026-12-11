# Übergabe 11.12.2026 09:10
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, BAUWEISE-Zahl + Bild vor Fortschrittssatz (BERICHT-WÄCHTER), Schätzungen = ANNAHME. Nutzer beschimpft gelegentlich: einmal knapp zur Kenntnis nehmen, weiterarbeiten. Nachts nicht fragen.

## Auftrag
- „Ich will Durchbruch" / Methode verbessern, aus Fotos druckbares Schwabentor (H0 1:87). Zuletzt: „Gibt es denn kein 3D-HTML über die Nacht?" und „V3, … V3" = V3-Hybrid-Rezept (Agent sieht Fotos wie ein Mensch, wählt Punkte in ≥3 Fotos, foto_mass --tri, Baukasten-Vektor, Rückprojektion).
- Entscheidungen ✓: Agentenarbeit erlaubt, Gestalt NUR aus Fotokanten/triangulierten Fotopunkten, k aus JSON, Objekt SCHWABENTOR, Modell RUNDUM, neue Fotos vor Ort ja (Nutzer meldet sich mit „weiter"), Qualität vor Sparsamkeit, bis 2 Agenten.

## Erledigt und geprüft (alles in origin/main, Tests selbst gelaufen)
- Süd-Torbogen spitz; Tiefenprobe `tools/kanten_tiefenprobe_nah.py` + `tools/tiefenprobe_flecken.py` (Süd-Fleck 65 alt „abweichung 0,197", Teilbau „passt") und als Kettenstufe (MM79); Finder WER177/178 (Restkarte ≥3 Standpunkte, FLACH_M weiches Band, finder_version 4c541f2ce05c; gepaart 55,09→54,89, Nord-Bogen 59,61→57,04); GPU-Wache nach CPU-Zeit (WER179, MM80); bogen_gewaende Einzelfoto-Speicher (WER176, 79→23 s, bytegleich); durchfahrt_innen_fotos GPU-Port (WER180, 76–86→24–30 s, bytegleich); Galerie-Schalter `GALERIE_STREBE_EINE` (Standard aus); Brunnen-Sackgasse S04b–f (Trennschärfe max 0,42 < 0,5); Fotoauftrag rundum + Nord-Vorbau von unten (beide beim Nutzer).
- Kurzkette kurz_20261211_065609 (main): STL 9271c6e9ebfa = Vorlauf (kein Modell geändert), BAUWEISE 62/66, „neu schlechter 0", ROT nur bekannte Erfindung Tordurchfahrt f00. 3D-HTML (Artifact X1aPyZYN71M9qrPjYZkejf) zeigt weiter main1206d + Süd-Bogen-Stand, NICHT neuer (kein Modellsprung).
- Nacht war überwiegend Messgerät/Werkzeug, kein sichtbarer Modellfortschritt.

## Läuft gerade
- Sammel-Kurzkette `kurz-sammel1211a` (Worktree `/media/oem/rcdaten/rc-park_wt/sammel-1211`, Zweig `int-integration-1211a` = main + Nord-Torbogen a95e0859 `gewaende_fotobeleg_ok`, gepusht f3cdd0b54; Ordner `kurz_20261211_081808`, STL-sha 9aad8385ad8d = Modell geändert; Job-Log `/media/oem/scan/rc-park_daten/job_logs/kurz-sammel1211a.log`). Ende = `kurzkette_ergebnis.json`. Nutzt noch ALTEN Finder (vor WER177/178) und alten Port-Code.
- Agent ada79487c6d79f2e2 (opus): Brunnen + Fuß Südwand nach V3-Rezept (P-J). Bericht per Benachrichtigung.
- Wecker 9b92ef77 (09:47) wertet die Kette aus.

## Nächste Schritte
1. Kette auswerten (Skill lauf-auswerten): urteil.md, STL-sha, BAUWEISE vorher 62/66 → nachher (`bauweise_stand.json`), Bild neben Bestand (`audit/neben_*.jpg` + `modelle/schwabentor-1122/bestand/`) dem Nutzer schicken, Fehlerliste vor Lob. Rückschritt → nicht mergen. Sonst `int-integration-1211a` nach main (Merge in `merge-1210o`, `git push origin HEAD:main`), dann Skill handy-3d (Artifact aktualisieren, 3 Ansichten selbst ansehen, Startstand nur grün).
2. Danach Kurzkette mit NEUEM Finder auf main+Nord-Torbogen: `finder_bezug.json` neu einfrieren (`tools/restkarte_vergleich.py bezug modelle/schwabentor-1122 <Lauf>`), Rauschband per Nullpaar (`restkarte_vergleich.py band`), Nullpaar Tiefenprobe-Stufe, Galerie-Variante F (`GALERIE_STREBE_EINE=fotos`) einzeln prüfen.
3. Agent ada79487… abnehmen (3d-agent-abnahme; Finder gepaart, Bild neben Bestand); Nord-Torbogen-Zweig `worktree-agent-a95e0859b86087c96` neu urteilen (+2,15 Rest durch neu sichtbare Durchfahrt-Innenflächen).
4. Nach „weiter" des Nutzers mit neuen Fotos: Skill 3d-foto-eingang, Brunnen/NO-Fuß messen (Erfolg ≥0,5 Trennschärfe).

## Entscheidungen des Nutzers
- offen ?: welche weiteren Bauteile nach V3 (Füße, Rundturm); Fotos vor Ort (Brunnen + NO-Fuß ~10 min, Nord-Vorbau von unten 3 Standpunkte, nur bedeckt).

## Fehler und Lehren
- Fotoauftrag-Bericht: kaum echte Fotolücken, Brunnen = Textursättigung; Schattenkanten sind keine Bauteile (Nord-Vorbau-Rähm z 15,95). V3 wurde nachts nur als Vergleich/Skill, nicht als Hybrid-Bau genutzt (Nutzer erlaubte es) — jetzt gestartet. Mein Satz „GPU belegt, deshalb Nullpaar fehlt" war falsch (nicht warten, job_warten). Hooks lesen den Haupt-Checkout: Zweigentscheidungen dort nachziehen (`git checkout origin/main -- .claude/zweige_entschieden.json`).

## Wichtige Pfade
- Ketten `/media/oem/rcdaten/rc-park_wt/eck-1210` (Kettenstart absoluter Pfad, run_in_background, `job_warten.sh`), Sammel `…/sammel-1211`, Merges `…/merge-1210o`; Ergebnisse `/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/`; Viewer `/media/oem/rcdaten/tmp/viewer_1211`. Root-Platz 3,8 GB (schwankt, bei <3 GB nur saubere gemergte Worktrees räumen).

## Vorsicht
- Haupt-Checkout hinter origin/main (109) und schmutzig: nicht mergen. Sammel-Worktree nicht anfassen, solange die Kette läuft. Befunde: `tools/befunde_status.json` im Haupt-Checkout geändert (nicht committen).

## NACHTRAG 11.12.2026 11:30 (V3-Hybrid-Runde) - Details: Doku/projekt/pipeline/analyse_nacht_1210_1211.md
- Nutzer will V3-BAU (Methode wie schwab_v3 gebaut wurde) auf ALLE Bauteile, Brunnen nicht, Guthaben knapp (1-2 Agenten, Sonnet fuer reines Messen). Vor jedem V3-Auftrag `schwab_v3_gen.py` + MASSNACHWEIS lesen (Memory feedback-v3-erst-generator-lesen).
- Gemessen gepaart: Galerie Nord GLEICH (Zweig worktree-agent-a15d2cc42f9d554bb, kein Rueckschritt, nicht gemergt); Dachfuss SCHLECHTER x3 verworfen (nur Doku/Protokolle, Zweig ...aad362c025fe75935); Uhr Tor ROT (Zweig ...aefda46ef15489390, Ursache Wandebene 0,12 m + Zeigerzeit); Sammel-Kurzkette 081808 ROT (nicht gemergt, Nullpaar offen).
- Laufend: Uhren-Agent aefda46ef15489390 (V3-Baukasten zifferblatt auf gemessene Wandebene, Zeitteile im Tor maskiert), Wandebenen-Abgleich aec302c47b5aa58ea (sonnet, -> audit/wandebenen_abgleich.json).
- Danach: Bauteile nach V3-Muster (Durchfahrt, Galerie-Anschluss, Fenster, Laterne); Workflow erst nach Beleg durch die Uhr.
