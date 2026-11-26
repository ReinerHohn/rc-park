#!/usr/bin/env python3
"""test_grenze.py - Test tools/grenze.py (Grenzabstand, 25.11.2026). Faelle aus dem Befund (Testwerte, keine Objektmasse):
  1 Konsole 0,1499999 gegen 0,15 bei Unsicherheit 0,01 -> UNENTSCHIEDEN (fester Vergleich haette 'NEIN' gesagt), nie gruen.
  2 deutlich darueber / darunter -> JA / NEIN; genau auf der Schwelle mit Unsicherheit 0 -> NEIN (wie 'wert > schwelle').
  3 NaN/None-Wert -> UNENTSCHIEDEN; Unsicherheit None/negativ/NaN -> ValueError (nie stillschweigend 0).
  4 gruen(): UNENTSCHIEDEN ist weder fuer gruen_bei 'JA' noch 'NEIN' gruen.
  5 k-Faktor verbreitert das Band; abstand() in Unsicherheiten."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grenze as G

F = []
def pruef(b, t):
    print(("ok    " if b else "FEHLER ") + t)
    if not b: F.append(t)

pruef(G.urteil(0.1499999, 0.15, 0.01) == G.UNENTSCHIEDEN, "1 Konsole 0,1499999 gegen 0,15 (+-0,01) -> UNENTSCHIEDEN")
pruef(not G.gruen(G.urteil(0.1499999, 0.15, 0.01), "NEIN") and not G.gruen(G.urteil(0.1499999, 0.15, 0.01), "JA"), "1 Grenzfall ist nie gruen")
pruef(G.urteil(0.33, 0.40, 0.02) == G.NEIN and G.urteil(0.33, 0.40, 0.05) == G.NEIN and G.urteil(0.33, 0.40, 0.08) == G.UNENTSCHIEDEN, "Torbogen 33 % gegen 40 %: NEIN bis +-7 %, darueber UNENTSCHIEDEN")
pruef(G.urteil(2.3, 2.0, 0.5) == G.UNENTSCHIEDEN and G.urteil(1.8, 2.0, 0.5) == G.UNENTSCHIEDEN, "Teil 1 1,8-2,3 % gegen 2 % (+-0,5) -> beide UNENTSCHIEDEN")
pruef(G.urteil(1.0, 0.5, 0.1) == G.JA and G.urteil(0.1, 0.5, 0.1) == G.NEIN, "2 deutlich ueber/unter -> JA/NEIN")
pruef(G.urteil(0.5, 0.5, 0.0) == G.NEIN and G.urteil(0.5000001, 0.5, 0.0) == G.JA, "2 Unsicherheit 0 = fester Vergleich 'wert > schwelle'")
pruef(G.urteil(float("nan"), 0.5, 0.1) == G.UNENTSCHIEDEN and G.urteil(None, 0.5, 0.1) == G.UNENTSCHIEDEN, "3 ohne Wert -> UNENTSCHIEDEN")
fehl = 0
for u in (None, -0.1, float("nan"), float("inf"), "x"):
    try: G.urteil(1.0, 0.5, u)
    except ValueError: fehl += 1
pruef(fehl == 5, f"3 Unsicherheit None/negativ/NaN/inf/Text -> ValueError ({fehl}/5)")
pruef(G.gruen(G.JA, "JA") and G.gruen(G.NEIN, "NEIN") and not G.gruen(G.UNENTSCHIEDEN, "JA") and not G.gruen(G.UNENTSCHIEDEN, "NEIN"), "4 gruen() nur beim gruenen Urteil")
pruef(G.urteil(0.62, 0.5, 0.05, k=2.0) == G.JA and G.urteil(0.58, 0.5, 0.05, k=2.0) == G.UNENTSCHIEDEN, "5 k = 2 verbreitert das Band")
pruef(abs(G.abstand(0.6, 0.5, 0.05) - 2.0) < 1e-9 and G.abstand(None, 0.5, 0.1) is None and math.isinf(G.abstand(0.6, 0.5, 0.0)), "5 abstand() in Unsicherheiten")
print("FEHLER:", len(F)); sys.exit(1 if F else 0)
