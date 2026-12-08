#!/usr/bin/env python3
"""leerlauf_waechter.py - Stop-Hook: Zugende blockieren, wenn der Rechner seit >= 10 min leer ist (Nutzer 08.12.2026: "daran bleiben wir immer wieder haengen").
Verwandt: tools/leerlauf_messen.py (Messung, `zeile` rc 1 = Leerlauf), .claude/hooks/job_fehler_waechter.py (gleiches Hook-Muster).
Exit 2 + stderr = Claude sieht die Zeile und muss einen Job/Agenten starten statt zu enden. Schleifenschutz: hoechstens eine Sperre je 15 min (State-Datei),
stop_hook_active in der Eingabe erlaubt das Ende. Test: RCPARK_LLW_ZEILE (Datei mit 'rc|text'), RCPARK_LLW_STATE."""
import os, sys, json, time, subprocess
STATE = os.environ.get("RCPARK_LLW_STATE", "/media/oem/scan/rc-park_daten/leerlauf_waechter.json")
PAUSE_S = 15 * 60
HIER = os.path.dirname(os.path.abspath(__file__))
try:
    ein = json.loads(sys.stdin.read() or "{}")
except Exception:
    ein = {}
if ein.get("stop_hook_active"):
    sys.exit(0)
f = os.environ.get("RCPARK_LLW_ZEILE")
if f:
    rc, _, text = open(f).read().strip().partition("|"); rc = int(rc)
else:
    try:
        r = subprocess.run([sys.executable, "-I", os.path.join(HIER, "..", "..", "tools", "leerlauf_messen.py"), "zeile"], capture_output=True, text=True, timeout=30)
        rc, text = r.returncode, (r.stdout or "").strip().splitlines()[-1] if r.stdout.strip() else ""
    except Exception:
        sys.exit(0)
if rc != 1:
    sys.exit(0)
try:
    letzte = json.load(open(STATE)).get("t", 0)
except Exception:
    letzte = 0
if time.time() - letzte < PAUSE_S:
    sys.exit(0)
try:
    os.makedirs(os.path.dirname(STATE), exist_ok=True); json.dump({"t": time.time(), "text": text}, open(STATE, "w"))
except Exception:
    pass
sys.stderr.write("LEERLAUF: " + text + "\nCPU und GPU stehen. Nicht beenden: naechsten Job (job_warten.sh, run_in_background) oder Agenten starten; geht nichts (Platz/Sperre), Grund in /media/oem/scan/rc-park_daten/nachtfragen.md eintragen und eine ausfuehrbare Arbeit ohne Platzbedarf waehlen.\n")
sys.exit(2)
