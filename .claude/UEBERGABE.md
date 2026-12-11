# Übergabe 11.12.2026 ~12:00
Weiter mit: „weiter" (oder /uebergabe fortsetzen). Anrede „mein grosser Meister", Deutsch, keine breiten Tabellen, Fehlerliste vor Lob, BAUWEISE-Zahl + Bild vor Fortschrittssatz (BERICHT-WÄCHTER), Schätzungen = ANNAHME. Nutzer beschimpft gelegentlich: einmal knapp zur Kenntnis nehmen, weiterarbeiten. Nachts nicht fragen. **Guthaben knapp (11.12.): höchstens 1-2 Agenten, Sonnet für reines Messen, kurze Berichte, keine Wiederholungsmessungen.**
Volle Analyse (Versuche, Zahlen, Fehler): `Doku/projekt/pipeline/analyse_nacht_1210_1211.md` — ZUERST lesen.

## Auftrag (Nutzerworte 11.12.)
- „Von 0 auf ein Hybridmodell nach V3-Art … oder das aktuelle Modell nach der Methode verbessern, wie wir V3 erstellt haben." „Schau dir an, wie V3 gemacht wurde, diese Methode will ich haben." „Auf alles anwenden." Brunnen weglassen. „Nutzen wir nicht, was wir in 3 Wochen gelernt haben (Wolke, Wandbild, Sweep)?" Ziel unverändert: druckbares Schwabentor H0, rundum, Gestalt NUR aus Fotokanten (Wolke/LoD2/DOM1 nur Veto).
- V3-Bauweise (selbst nachgelesen): `modelle/schwab_v3_gen.py` + `modelle/schwab_v3/MASSNACHWEIS.md`: (1) Wandebene je Seite aus Foto-Peilung (foto_mass --tri2d der Wandecken), (2) Bauteilmasse mit foto_mass AUF der Wandebene aus 2-5 Fotos, (3) Baukasten (z. B. `bauteile.Wand.zifferblatt`). Nicht übernehmen: V3-Rumpf aus LoD2 x 0,933 und Relief aus OpenMVS-Wolke.
- Regel (Memory `feedback-v3-erst-generator-lesen`): vor JEDEM V3-Agentenauftrag den V3-Generator des Bauteils lesen und die Bauweise in den Auftrag schreiben. Auftrag braucht für den Agenten-Wächter: `Quelle: maschinell (...)`, `BAUWEISE vorher: ...`, `Planschritt: P-x`.

## Gemessen (gepaart, restkarte_vergleich.py; Ergebnis aus finder_<tag>/<name>/abweichungen.json, NICHT aus kopierter abweichungen_liste.json)
- Galerie Nord (Zweig worktree-agent-a15d2cc42f9d554bb): GLEICH, kein Rückschritt (Knaggen stehen „A" statt „Y"). Mergebar in eine Sammlung, nicht gemergt.
- Dachfuß (Zweig worktree-agent-aad362c025fe75935, Commit ba82fd9ce): alle 3 Fixvarianten SCHLECHTER, verworfen; Zweig nur Doku/Messprotokolle. Nicht mergen.
- Uhren (Zweig worktree-agent-aefda46ef15489390): erste Fassung Tor ROT. Ursachen: Scheibe nicht auf gemessener Wandebene (Nord ~0,12 m dahinter, z 29-35, Hypothese), Zeiger 0,20 m vor der Scheibe, zeitabhängige Teile im Tor.
- Sammel-Kurzkette kurz_20261211_081808 (`int-integration-1211a`, Nord-Torbogen): ROT, 3 Rückschritt-Regionen am Süd-Torbogen, 11 unvergleichbar (Kamera-Pool 961->963). NICHT gemergt; Nullpaar-Prüfung offen. BAUWEISE 62/66 (Werkzeug im Worktree zählt 63/66).

## Läuft gerade (beide „wartet auf eigene Jobs", melden per SubagentHandback)
- Uhren-Agent `aefda46ef15489390` (opus): V3-Baukasten `zifferblatt` auf gemessene Wandebene, Mitte/Ring aus Wandbild (`fassade_fein`) + Tiefe per Sweep, Zeiger/Sonne/Mond/Nabe im Tor maskieren, dann gepaart messen, Bild Foto|V3|alt|neu. Erwartet: Bericht per SendMessage an main.
- Wandebenen-Abgleich `aec302c47b5aa58ea` (sonnet): Wandebene je Seite (Nord/Süd/West/Ost) bei z 10/20/30/35, eigene Peilung (>= 3 Fotos) gegen Ebenen der Kette (`wandlage_fotokanten`, `daten/ebenen/ebenen.json`) -> `audit/wandebenen_abgleich.json` in seinem Zweig; nur Messen.
- Brunnen-Agent ada79487 abgebrochen; Worktree `.claude/worktrees/agent-ada79487c6d79f2e2` hat 14 ungesicherte Dateien — nicht löschen ohne Nutzer „Ja".

## Nächste Schritte
1. Berichte der zwei Agenten prüfen (3d-agent-abnahme): Bild selbst ansehen, dann Zahlen. Uhr gruen -> Zweig sammeln.
2. Wandebenen-Befund auswerten: weicht eine Seite > ~0,05 m ab, ist das der Hebel für ALLE Bauteile (erst Ebene korrigieren, dann Bauteile).
3. Danach Bauteile nach V3-Muster (Reihenfolge Fleckengröße): Durchfahrt (P-G), Galerie-Anschluss (P-C Rest), Fenster, Laterne (P-D). Workflow (Punktwahl-Agent opus -> Bau -> gepaarter Messjob -> Skeptiker; Messen/Sortieren mit günstigerem Modell) erst, wenn die Uhr das Muster belegt; Nutzer fragte danach, noch nicht gebaut.
4. Gemergte Galerie + gutes Uhrenergebnis -> EINE Kurzkette (Rechenzeit!), dann 3D-HTML (Artifact X1aPyZYN71M9qrPjYZkejf zeigt noch main1206d + Süd-Bogen-Stand) und Bild neben Bestand.
5. GPU-Befunde `GPU-schwabentor-1122_gen.py`, `GPU-ebenen_abweichung.py`: „geduldet bis 2026-12-13" (Nutzerzitat Sparen) -> GPU-Port-Agent (sonnet) bis dahin ansetzen oder Frist begründet verlängern.
6. Neue Fotos vom Nutzer (Brunnen/NO-Fuß, Nord-Vorbau von unten) kommen nach „weiter": Skill 3d-foto-eingang.

## Fehler und Lehren (Details in der Analyse)
- V3 nie gelesen vor den Aufträgen; Bild ist kein Beweis (Dachfuß); falsche Finder-Datei; Root-Platz < 3 GB blockiert Messjobs (vor Agentenstart `df /`); Worktree-Sperre PID 37011 = eigene Sitzung -> `git worktree unlock` + remove erlaubt für eigene gemergte; Agent überschrieb 4 Dateien in `rc-park_wt/eck-1210/tools` (Symlink im Lauf-Repo) — Aufträge: „nur eigene Kopie".

## Pfade
Ketten `/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/`; Messordner der Agenten `/media/oem/rcdaten/tmp/{galerie_pc_1211,pa_1211,uhr_punkte_tor,wandebenen_1211}`; Jobs `tools/job_warten.sh` (JOB_GPU_MB/JOB_RAM_MB); Doku-Worktree `/media/oem/rcdaten/rc-park_wt/doku-1211`. Haupt-Checkout hinter origin/main und schmutzig: nicht mergen, nicht `git add -A`.
