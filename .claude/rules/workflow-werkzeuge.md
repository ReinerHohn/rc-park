---
paths:
  - ".claude/workflows/**"
  - "tools/gepaart_messen.py"
  - "tools/gepaart_messen.sh"
  - "tools/vorab_check.py"
  - "tools/bild_klein.py"
  - "tools/lokal_llm.sh"
  - "tools/lokal_beschreibe.py"
---
# Workflow v3-bauteil + Sparwerkzeuge (Anleitung nur fuer Coding-Agenten; Stand 11.12.2026)
Menschen-Doku: `Doku/projekt/pipeline/lokal_llm_workflow.md`. Hintergrund/Fehlerliste: `Doku/projekt/pipeline/analyse_nacht_1210_1211.md`.

## Prinzip (Nutzer 11.12.: wenig Tokens, keine Qualitaet verlieren)
Alles, was ein Skript kann, macht ein Skript; ein Agent nur, wo Urteil/Bau noetig ist. Mess- und Platzfragen NIE per Agent von Hand neu bauen.

## Welches Werkzeug wann
- Vor jedem Agentenauftrag/Messjob: `python3 -I tools/vorab_check.py` (eine JSON-Zeile; ok=false -> erst Platz schaffen: eigene gemergte Worktrees mit `git worktree unlock` + `git worktree remove`; nie fremde Sperren brechen).
- Gepaarte Messung alt/neu: `tools/gepaart_messen.sh ALT.stl NEU.stl TAG AUS DATEN [objekt]` (als EIGENER Bash-Aufruf mit run_in_background=true, Warter-Waechter), oder direkt `tools/gepaart_messen.py` im Testmodus `--trocken`. Ergebnis `AUS/gepaart_<TAG>.json` (urteil besser|gleich|schlechter|unvergleichbar). DATEN = Kurzketten-`daten`-Ordner. Cache nur bei gleichem `stl_sha1`.
  Echte Finder-Ausgabe = `AUS/finder_<alt|neu>/liste/abweichungen.json`, NIE die kopierte `audit/abweichungen_liste.json` (veraltet, Fehler 11.12.).
- Bilder fuer die eigene Sicht: `python3 -I tools/bild_klein.py --aus DIR BILD...` (1600 px; Originale bleiben).
- Lokales Modell (kostenlos): `tools/lokal_llm.sh start|stop|status|pull` (Qwen2.5-VL-7B, Apache-2.0, Modelle auf /media/oem/rcdaten/ollama, ~6 GB VRAM, start verweigert bei GPU-Buchung), dann `tools/py tools/lokal_beschreibe.py --bauteil "<Name>" --aus out.json FOTOS`. IMMER danach `lokal_llm.sh stop`.
  NUR das Feld `sichtbar` (ja/nein) ist verlaesslich; ausrichtung/verdeckt/form sind es NICHT (Test 11.12.). Das Modell misst und baut nie.

## Workflow starten
`Workflow({name:'v3-bauteil', args:{objekt:'schwabentor-1122', daten:'<Kurzkette>/daten', bauteile:[{name, planschritt:'P-x', quelle:'maschinell (...)', bauweise_vorher:'62/66', hinweis}]}})` - nur auf ausdruecklichen Nutzerwunsch (Workflow-Regel). Hoechstens 2 Bauteile gleichzeitig. Stufen: Vorab -> Lesen (V3-Bauweise aus `modelle/schwab_v3_gen.py`) -> Fotos -> Bauen (opus, Worktree) -> Messen (ein Skript) -> EIN Skeptiker nur wenn gepaart nicht schlechter. Das Skript wurde noch nie ausgefuehrt (kein node zum Syntaxtest): beim ersten Lauf Fehler erwarten und beheben.

## Unverrueckbar
Gestalt nur aus Fotokanten (SPEC_GESTALT_AUS_FOTOKANTEN); Wolke/LoD2/DOM1 nur Veto. Gepaart schlechter = verwerfen (Bild ist kein Beweis: Dachfuss 11.12.). Zeitabhaengige Teile (Uhrzeiger/Sonne/Mond) im Tor maskieren. Vor V3-Auftraegen den V3-Generator des Bauteils lesen. Nie in fremde Worktrees schreiben.
