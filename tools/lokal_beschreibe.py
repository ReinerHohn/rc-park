#!/usr/bin/env python3
"""lokal_beschreibe.py - Fotos mit dem KOSTENLOSEN lokalen Vision-Modell beschreiben (Ollama, Qwen2.5-VL-7B Apache-2.0; 11.12.2026, Nutzer: im Workflow
ueberall lokal, wo es geht). Verwandt: tools/lokal_llm.sh (start/stop, nur bei freier GPU), .claude/workflows/v3-bauteil.js, tools/foto_stoermaske.py.
Aufgabe NUR beschreiben/vorsortieren (sichtbar? frontal/schraeg/von unten? verdeckt? Form), NIE Masse, nie Gestalt: Masse kommen aus Fotokanten
(modelle/SPEC_GESTALT_AUS_FOTOKANTEN.md). Ergebnis = Vorschlag fuer die Fotowahl, der Bau-Agent sieht die Bilder selbst.
Aufruf: tools/py tools/lokal_beschreibe.py --bauteil "Uhr Nord" --aus out.json foto1.jpg foto2.jpg ...   (--trocken: nur Prompt/Schema, ohne Server)
Ausgabe-JSON: {modell, bauteil, fotos: [{foto, sichtbar, ausrichtung, verdeckt, scharf, form, notiz} | {foto, fehler}]}. Fehler je Foto statt Abbruch (nie still)."""
import os, sys, json, base64, argparse, urllib.request

HOST = os.environ.get("OLLAMA_HOST", "127.0.0.1:11434")
MODELL = os.environ.get("LOKAL_MODELL", "qwen2.5vl:7b")
FELDER = {"sichtbar": "ja|nein|teilweise", "ausrichtung": "frontal|schraeg|von_unten|von_oben|unklar", "verdeckt": "nein|wenig|stark",
          "scharf": "ja|nein|unklar", "form": "kurze Formbeschreibung des Bauteils (max 12 Woerter)", "notiz": "was stoert (Licht, Bildrand, Geruest ...), max 12 Woerter"}


def prompt(bauteil):
    return (f"Du siehst ein Foto vom Schwabentor Freiburg. Beschreibe NUR das Bauteil '{bauteil}'. Antworte ausschliesslich als JSON mit den Feldern "
            + ", ".join(f'"{k}" ({v})' for k, v in FELDER.items()) + ". Keine Masse schaetzen, nichts erfinden; unsicher -> \"unklar\".")


def parse(text):
    """Antwort -> dict mit allen Feldern; wirft ValueError, wenn kein gueltiges JSON-Objekt (Aufrufer meldet Fehler je Foto)."""
    t = text.strip()
    if t.startswith("```"): t = t.strip("`").split("\n", 1)[-1].rsplit("```", 1)[0]
    a, b = t.find("{"), t.rfind("}")
    if a < 0 or b < a: raise ValueError("kein JSON-Objekt in der Antwort")
    d = json.loads(t[a:b + 1])
    if not isinstance(d, dict): raise ValueError("JSON ist kein Objekt")
    return {k: d.get(k, "unklar") for k in FELDER}


def frage(foto, bauteil, timeout=180):
    b64 = base64.b64encode(open(foto, "rb").read()).decode()
    body = json.dumps({"model": MODELL, "stream": False, "format": "json", "options": {"temperature": 0},
                       "messages": [{"role": "user", "content": prompt(bauteil), "images": [b64]}]}).encode()
    r = urllib.request.Request(f"http://{HOST}/api/chat", body, {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r, timeout=timeout))["message"]["content"]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("fotos", nargs="*"); ap.add_argument("--bauteil", required=True)
    ap.add_argument("--aus", default=None); ap.add_argument("--trocken", action="store_true"); a = ap.parse_args()
    if a.trocken: print(prompt(a.bauteil)); return 0
    out = {"modell": MODELL, "bauteil": a.bauteil, "fotos": []}; fehler = 0
    for f in a.fotos:
        try: out["fotos"].append(dict(foto=f, **parse(frage(f, a.bauteil))))
        except Exception as e: fehler += 1; out["fotos"].append({"foto": f, "fehler": f"{type(e).__name__}: {e}"[:200]})
    out["fehler"] = fehler
    s = json.dumps(out, ensure_ascii=False, indent=1)
    (open(a.aus, "w").write(s) if a.aus else print(s))
    print(f"lokal_beschreibe: {len(a.fotos) - fehler}/{len(a.fotos)} Fotos beschrieben, {fehler} Fehler", file=sys.stderr)
    return 0 if fehler < len(a.fotos) or not a.fotos else 4


if __name__ == "__main__": sys.exit(main())
