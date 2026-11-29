#!/usr/bin/env python3
"""PostToolUse-Hook (Write/Edit): legt jemand ein neues Tor/Waechter/Guard unter tools/ an
oder haengt in gesamtkette.py eine neue *tor*-Stufe ein, erinnert er an Skill tore-pruefen
(Nutzer 29.11.2026: "Da brauchst du kein Spezialtor" - erst pruefen, ob die allgemeine
Foto-Rueckprojektion es schon zeigt). Blockiert nie, gibt nur Kontext an Claude."""
import json, re, sys

try:
    d = json.load(sys.stdin)
except Exception:
    sys.exit(0)
ti = d.get("tool_input") or {}
pfad = ti.get("file_path") or ""
text = (ti.get("content") or "") + (ti.get("new_string") or "")
muster = re.compile(r"(tor|waechter|wächter|guard|veto)", re.I)
treffer = False
if "/tools/" in pfad and pfad.endswith(".py"):
    name = pfad.rsplit("/", 1)[-1]
    if d.get("tool_name") == "Write" and muster.search(name) and not name.startswith("test_"):
        treffer = True
    if name == "gesamtkette.py" and re.search(r"[\"'][a-z_]*(tor|waechter|guard|veto)[a-z_]*[\"']", ti.get("new_string") or "", re.I):
        treffer = True
if treffer:
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext":
        "HINWEIS (Hook neues_tor_hinweis): Neues Tor/Waechter erkannt. Skill tore-pruefen: Kann die allgemeine "
        "Foto-Rueckprojektion (dreiervergleich/foto_diff/teil_fotoform, Zonen aus abdeckung_bauteile) das schon "
        "zeigen? Dann dort ein FELD ergaenzen statt neues Tor. Neues Tor nur mit benanntem Grund."}}))
sys.exit(0)
