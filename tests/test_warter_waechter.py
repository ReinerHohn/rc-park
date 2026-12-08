#!/usr/bin/env python3
"""Test Warter-Waechter: der Fehler vom 08.12. 11:00 (nohup ... &) muss verweigert, der richtige Aufruf erlaubt werden."""
import importlib.util, os, sys
p = os.path.join(os.path.dirname(__file__), "..", ".claude", "hooks", "warter_waechter.py")
s = importlib.util.spec_from_file_location("ww", p); m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
B = "bash tools/job_warten.sh N /l.log python tools/kurzkette.py lauf X"
F = [("nohup falsch", {"command": "JOB_RAM_MB=1 nohup " + B + " > o 2>&1 &", "run_in_background": False}, True),
     ("ohne Hintergrund", {"command": B}, True),
     ("& trotz Flag", {"command": B + " &", "run_in_background": True}, True),
     ("nohup trotz Flag", {"command": "nohup " + B, "run_in_background": True}, True),
     ("richtig", {"command": "JOB_RAM_MB=1 " + B, "run_in_background": True}, False),
     ("grep frei", {"command": "grep -n job_warten tools/x.sh"}, False),
     ("sed frei", {"command": "sed -n 1,5p tools/job_warten.sh"}, False),
     ("bash -n frei", {"command": "bash -n tools/job_warten.sh"}, False),
     ("anderer Befehl", {"command": "ls -la"}, False)]
bad = 0
for n, ti, soll in F:
    ist = m.pruefen({"tool_input": ti}) is not None
    if ist != soll:
        bad += 1; print("FEHLER", n, "verweigert=", ist, "soll", soll)
print("test_warter_waechter:", "FEHLER %d" % bad if bad else "alle %d gruen" % len(F))
sys.exit(1 if bad else 0)
