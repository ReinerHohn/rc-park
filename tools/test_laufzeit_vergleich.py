#!/usr/bin/env python3
"""test_laufzeit_vergleich.py - Test fuer tools/laufzeit_vergleich.py (04.12.2026, Fall endmodell_tor 9,6 -> 19,5 min unbemerkt).
Prueft: Dauer bis zum naechsten Stufenstart, letzte Stufe bis 'Kette Ende', Mitternacht, Zeitsprung ignoriert, Rueckschritt nur bei Faktor UND Minuten.
ROTE PROBE: ohne 'Kette Ende' fehlt die letzte Stufe (muss erkannt werden). Aufruf: python3 -I tools/test_laufzeit_vergleich.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import laufzeit_vergleich as LV

F = 0
def pruef(ok, txt):
    global F
    print(("    ok " if ok else "FEHLER ") + txt); F += 0 if ok else 1

ALT = "[10:00:00] a: x\n[10:10:00] endmodell_tor: x\n[10:20:00] b: x\nKette Ende 10:21\n"
NEU = "[23:50:00] a: x\n[23:55:00] endmodell_tor: x\n[00:15:00] b: x\nnoise\nKette Ende 00:16\n"
A, N = LV.stufenzeiten(ALT), LV.stufenzeiten(NEU)
pruef(A == {"a": 600, "endmodell_tor": 600, "b": 60}, f"Dauer bis naechster Stufe + letzte bis Kette Ende: {A}")
pruef(N["endmodell_tor"] == 1200 and N["a"] == 300, f"ueber Mitternacht: {N}")
z, r = LV.vergleich(A, N)
pruef(r == ["endmodell_tor 10.0 -> 20.0 min"], f"Rueckschritt endmodell_tor erkannt: {r}")
pruef(any(x.startswith("SCHNELLER") and " a " in x for x in z), f"schnellere Stufe gelistet: {z}")
_, r2 = LV.vergleich({"x": 600}, {"x": 840})
pruef(r2 == [], f"+4 min aber Faktor 1.4 < 1.5 -> kein Rueckschritt: {r2}")
_, r3 = LV.vergleich({"x": 20}, {"x": 50})
pruef(r3 == [], f"Faktor 2.5 aber +0.5 min < 1 -> kein Rueckschritt: {r3}")
S = LV.stufenzeiten("[10:00:00] a: x\n[17:00:00] b: x\n[17:01:00] c: x\n")
pruef("a" not in S and S.get("b") == 60, f"Zeitsprung > 6 h ignoriert: {S}")
R = LV.stufenzeiten("[10:00:00] a: x\n[10:05:00] b: x\n")
pruef("b" not in R, f"ROTE PROBE ohne 'Kette Ende': letzte Stufe ohne Dauer: {R}")
print(f"test_laufzeit_vergleich: {F} Fehler"); sys.exit(1 if F else 0)
