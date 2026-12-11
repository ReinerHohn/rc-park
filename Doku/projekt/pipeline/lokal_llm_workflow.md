# Lokales kostenloses Modell + Workflow v3-bauteil (11.12.2026)

Auftrag (Nutzer 11.12.): "Richtet es so ein, dass im Workflow ueberall, wo es geht, kostenlose lokale Modelle verwendet werden." Grund: Guthaben knapp.

## Aufbau
- Modell: Ollama `qwen2.5vl:7b` (Apache-2.0, per HF-API geprueft; Qwen2.5-VL-3B ohne Lizenzangabe, Gemma eigene Lizenz -> nicht benutzt). Dateien auf `/media/oem/rcdaten/ollama` (OLLAMA_MODELS), nie auf Root; ~6 GB Platte, ~6 GB VRAM.
- `tools/lokal_llm.sh status|start|stop|pull`: Server nur bei Bedarf, NIE als Dienst. `start` verweigert, wenn `.gpu_buchung` belegt oder < 6500 MiB VRAM frei (RTX 4060 8 GB: neben Finder-Job mit 2000 MiB passt das Modell nicht).
- `tools/lokal_beschreibe.py`: Fotos nur BESCHREIBEN (sichtbar/Ausrichtung/verdeckt/scharf/Form), nie Masse, nie Gestalt (SPEC_GESTALT_AUS_FOTOKANTEN). Fehler je Foto statt Abbruch. Test `tools/test_lokal_beschreibe.py` (im Schnelltest, ohne Server).
- Workflow `.claude/workflows/v3-bauteil.js` (args `{objekt, bauteile:[{name, planschritt, quelle, bauweise_vorher, hinweis}]}`): Vorab (haiku: Platz/GPU) -> Lesen (sonnet: V3-Bauweise aus schwab_v3_gen.py) -> Fotos (haiku fuehrt Werkzeuge + lokales Modell aus) -> Bauen (opus, Worktree) -> Messen (sonnet fuehrt gepaarten Finder-Job aus) -> EIN Skeptiker (nur wenn gepaart nicht schlechter). Hoechstens 2 Bauteile gleichzeitig.

## Was bewusst NICHT lokal laeuft
Punktwahl, Bau, Urteil ueber Bilder: kleine lokale Modelle verlieren bei ~300 Werkzeugaufrufen den Faden und liefern leise falsche Masse. Sortieren, Schaerfe, Zaehlen, Logpruefung: kostenlose Python-Werkzeuge (schneller/genauer als jedes Modell).

## Offen / ANNAHME
- Qualitaet des lokalen Modells an 20 Uhrenfotos gegen `foto_stoermaske` noch NICHT gemessen (Test steht aus).
- Workflow-Skript noch nie gelaufen (kein node zum Syntaxtest; Fehler zeigt der erste Lauf).
