#!/usr/bin/env python3
"""test_warnung_waechter.py (09.12.2026): Stop-Hook .claude/hooks/warnung_waechter.py - blockiert bei GPU-Wache-Warnung ohne Befund / Befund > 24 h 'offen', nicht bei in_arbeit,
nicht bei stop_hook_active, nie bei Fehler."""
import json, os, subprocess, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # pfade.temp_ordner (09.12.: Temp auf der Datenplatte, test_temp_ordner)
D = os.path.dirname(os.path.abspath(__file__)); H = os.path.join(os.path.dirname(D), ".claude", "hooks", "warnung_waechter.py"); fehler = 0
def pruef(ok, t):
    global fehler; print(("ok   " if ok else "FAIL ") + t); fehler += 0 if ok else 1
tmp = __import__("pfade").temp_ordner("test_warnung_waechter_"); jetzt = time.time()
def ts(h): return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(jetzt - h * 3600))
log = os.path.join(tmp, "w.log")
open(log, "w").write("".join(f"{ts(h)} WARNUNG GPU-WACHE: j stufe=- werkzeug=x.py rechnet auf 21 CPU-Kernen ohne GPU (zuordnung=cpu-zeit: x.py 20.0 Kerne) - umstellen\n" for h in (1, 2, 3)))
bf = os.path.join(tmp, "b.json")
def lauf(befunde, stdin="{}", **env):
    json.dump({"befunde": befunde}, open(bf, "w"))
    e = dict(os.environ, GPU_WARN_LOG=log, WARN_BEFUNDE=bf, CLAUDE_PROJECT_DIR=os.path.dirname(D), **env)
    r = subprocess.run([sys.executable, "-I", H], input=stdin, capture_output=True, text=True, env=e, timeout=60); return r.returncode, r.stdout
rc, o = lauf([])
pruef(rc == 0 and '"block"' in o and "x.py" in o, "Warnung ohne Befund -> block")
rc, o = lauf([dict(id="GPU-x", status="offen", erstellt=ts(48)[:16] + "+01:00", text="x.py ohne GPU")])
pruef('"block"' in o, "Befund > 24 h offen -> block")
rc, o = lauf([dict(id="GPU-x", status="in_arbeit", erstellt=ts(48)[:16] + "+01:00", text="x.py ohne GPU")])
pruef(rc == 0 and o.strip() == "", "Befund in_arbeit -> kein Block")
rc, o = lauf([dict(id="GPU-x", status="offen", erstellt=ts(48)[:16] + "+01:00", text="x.py")], stdin='{"stop_hook_active": true}')
pruef(rc == 0 and o.strip() == "", "stop_hook_active -> kein Block (keine Endlosschleife)")
rc, o = lauf([], stdin="kein json")
pruef(rc == 0 and o.strip() == "", "kaputte Eingabe -> kein Block (Fehler blockieren nie)")
print("ERGEBNIS: " + ("GRUEN" if not fehler else f"ROT ({fehler})")); sys.exit(1 if fehler else 0)
