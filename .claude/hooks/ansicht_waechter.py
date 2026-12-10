#!/usr/bin/env python3
"""PreToolUse (publish_files/publish_version/edit_version der Artefakte): 3D-Seite des Schwabentors nur mit Pruefzeichen von tools/ansicht_pflicht.py
fuer GENAU diese HTML-Datei (Nutzer 09.12.2026: Umgang-Ecken auf der veroeffentlichten Seite uebersehen). Andere Artefakte: durchlassen."""
import sys, json, os, hashlib
ABLAGE = "/media/oem/rcdaten/tmp/ansicht_pflicht"
def sha(b): return hashlib.sha256(b).hexdigest()[:16]
def pruefen(ti):
    htmls = []
    for f in ti.get("files") or []:
        if str(f.get("as", "")).endswith("index.html") and f.get("path") and os.path.exists(f["path"]): htmls.append(open(f["path"], "rb").read())
    if isinstance(ti.get("content"), str): htmls.append(ti["content"].encode())
    for b in htmls:
        if b"Schwabentor" not in b[:200000] and b"schwabentor" not in b[:200000]: continue
        if b"three" not in b[:3000000].lower(): continue
        z = os.path.join(ABLAGE, sha(b) + ".json")
        if os.path.exists(z):
            try:
                if not json.load(open(z)).get("rueckschritt"):
                    return "ANSICHT-WAECHTER: Pruefzeichen ohne Rueckschritt-Stellen. `tools/ansicht_pflicht.py ... --rueckschritt <Kurzkette-neu> --vorlauf <Bezug>` (Bilder BEZUG | NEU je neu verschlechterter Stelle, Finder rest_rueckschritt + Bestenliste) oder --ohne_rueckschritt \"Grund\". Anlass 10.12.2026: Nord-Konsole als Kasten veroeffentlicht, obwohl der Finder sie meldete."
            except Exception: pass
        if not os.path.exists(z):
            return ("ANSICHT-WAECHTER: 3D-Seite ohne Pruefzeichen. Erst `python3 tools/ansicht_pflicht.py <html> --stl <stand1.stl,stand2.stl>` "
                    "(6 Ansichten je Stand: Sued, Nord, West, Ost, Laufgang SW/NO), JEDES Bild mit Read ansehen, je Ansicht einen Befund nennen, dann veroeffentlichen. "
                    "Anlass 09.12.2026: geschlossene Umgang-Ecken auf der veroeffentlichten Seite nicht gesehen.")
    return None
if __name__ == "__main__":
    try: d = json.load(sys.stdin)
    except Exception: sys.exit(0)
    if not str(d.get("tool_name", "")).startswith("mcp__claude-artifacts__"): sys.exit(0)
    m = pruefen(d.get("tool_input") or {})
    if m: print(m, file=sys.stderr); sys.exit(2)
