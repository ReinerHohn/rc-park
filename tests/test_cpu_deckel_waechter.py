#!/usr/bin/env python3
"""Test cpu_deckel_waechter: der 31-W-Fall vom 28.-30.11. muss Alarm geben, Normalbetrieb nicht."""
import os, sys, importlib.util
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
s = importlib.util.spec_from_file_location("w", os.path.join(R, "tools/cpu_deckel_waechter.py")); w = importlib.util.module_from_spec(s); s.loader.exec_module(w)
F = 0
def p(b, t):
    global F; print(("    ok " if b else "    FEHLER ") + t); F += 0 if b else 1
fall_3011 = dict(watt=31.0, kerne=28, temp=63, pl1=55, pl2=31, regler=True)
p(w.urteil(fall_3011)[0] is not None, "PL2 31 W -> Sofortalarm")
p(w.urteil(dict(fall_3011, pl2=130)) == (None, True), "Grenzen ok, aber 28 Kerne/31 W/63 C -> gedrosselt")
p(w.urteil(dict(watt=85, kerne=28, temp=84, pl1=85, pl2=130, regler=True)) == (None, False), "85 W bei 84 C -> ok")
p(w.urteil(dict(watt=8, kerne=2, temp=45, pl1=85, pl2=130, regler=True)) == (None, False), "Leerlauf -> ok")
p(w.urteil(dict(watt=85, kerne=28, temp=84, pl1=85, pl2=130, regler=False))[0] is not None, "Regler aus -> Alarm")
print("FEHLER" if F else "alle ok", F); sys.exit(1 if F else 0)
