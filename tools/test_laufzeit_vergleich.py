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

# 06.12.2026 Fliessband-Artefakt (main1206a: endmodell_tor 8,0 -> 23,0 min, in Wahrheit nebenher 13,7 min ohne Wandzeit): die Stufenzeile einer nebenher gerechneten
# Stufe wird erst beim Einsammeln geschrieben, traegt aber den STARTstempel (rueckwaerts) -> die ganze Strecke bis zur naechsten Stufe wurde ihr zugeschlagen.
FB_ALT = ("[10:00:00] a: x\n[10:00:00] b: x\n[10:10:00] c: x\n[10:12:00] d: x\n[10:30:00] endmodell_tor: x\n[10:38:00] e: x\nKette Ende 10:39\n")
FB_NEU = ("[10:00:00] a: x\n[10:00:00] b: x\n[10:10:00] c: x\n[10:12:00] d: x\n[10:00:00] endmodell_tor: strace x\n"
          "    parallel_fliessband_endmodell_tor: {'rc': 0, 'dauer_s': 822, 'gewartet_an_der_stelle_s': 0}\n[10:30:00] e: x\nKette Ende 10:31\n")
W = LV.stufenzeiten(FB_NEU)
pruef(W.get("endmodell_tor", 0) == 0 and W["d"] == 18 * 60 and W["c"] == 120, f"rueckwaerts gestempelte Fliessband-Stufe bekommt keine Wandzeit: {W}")
pruef(LV.nebenher(FB_NEU) == {"endmodell_tor": 822}, f"nebenher-Dauer aus parallel_fliessband_*: {LV.nebenher(FB_NEU)}")
_, r4 = LV.vergleich(LV.stufenzeiten(FB_ALT), W)
pruef(r4 == [] and LV.stufenzeiten(FB_ALT)["endmodell_tor"] == 480, f"kein falscher Rueckschritt endmodell_tor durch Fliessband: {r4}")
M = LV.stufenzeiten("[23:59:00] a: x\n[00:03:00] b: x\nKette Ende 00:04\n")
pruef(M == {"a": 240, "b": 60}, f"Mitternacht bleibt VORWAERTS (kein Fliessband): {M}")
WT = LV.wartezeiten("    FLIESSBAND: stufigkeit_tor wartete 698 s auf endmodell_tor (RAM 5108+5036 > 9500)\n")
pruef(WT == {"endmodell_tor": 698}, f"Wartezeit auf Fliessband: {WT}")
print(f"test_laufzeit_vergleich: {F} Fehler"); sys.exit(1 if F else 0)
