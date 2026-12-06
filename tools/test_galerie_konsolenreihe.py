#!/usr/bin/env python3
"""test_galerie_konsolenreihe.py - fester Test (01.12.2026) fuer ebenen_masse: Kastenkante vs. Konsolenreihe, geteilte Konsolenstuecke, flache Schein-Knagge.
Anlass Bestand-Tor Lauf 1201a (schwabentor-1122): 'EINGANG f00_vb0:punkte_zwischen NICHT GEMESSEN (Bestwert 38517)', Log 'f00_vb0: KASTEN z 10.49..11.95 | keine Konsolen'
(seit Stand 26.11. so; 25.11.: KASTEN z 10.73..11.97 | 6 Konsolen, Unterkante 10.49). Foto eigen__IMG_20261106_113130: 6 Konsolen, 3 Pfosten, offene Bruestung.
Laufwerte 1201a (Kantenstuecke je Linie aus dichter Sweep-Wolke f00_vb0):
  z 10.49  4,30 m belegt, 7 Stuecke 0,40/0,75/0,50/1,35/0,50/0,40/0,40 (Konsolen)   z 10.73  7,70 m, 4 Stuecke, laengstes 4,85 (Schwelle)
  z 11.59  6,60 m, 3 Stuecke                                                         z 11.95  8,40 m, 1 Stueck (Holm)
  1. ROT (alte Regel 'belegt >= 0,5 x laengste'): z 10.49 zaehlt als Kastenlinie -> Kasten ab 10,49, Konsolensuche darunter leer.
  2. konsolenreihe: z 10.49 = Reihe, z 10.73/11.59/11.95 nicht.
  3. stuecke_teilen: 1,35-m-Stueck mit drei Kernen (stark/schwach/schwach), Abstand der schmalen Stuecke 1,56 -> genau 1 Konsole (der starke Kern); schmale Stuecke bleiben.
  4. bruestung: Haufen im Feld, dessen Punkte nur 4 cm hoch streuen (Oberkante Schwelle, 1201a u -0,92..-0,52, 5 Fotos), ist keine Knagge (sonst Schein-Pfosten);
     schraege Knagge (0,45 m hoch) bleibt. ROT mit OHNE_KNAGGE_HOEHE=1.
< 2 s, CPU."""
import os, sys
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import ebenen_masse as EM

F = []
def pruef(ok, t):
    print(("  ok     " if ok else "  FEHLER ") + t)
    if not ok: F.append(t)

def st(*b):                                        # Stuecke aus Breiten, 0,15 m Luecke
    out, x = [], -3.67
    for w_ in b: out.append([round(x, 3), round(x + w_, 3)]); x += w_ + 0.15
    return out

L = [dict(z=10.49, belegt_m=4.30, stuecke=st(0.4, 0.75, 0.5, 1.35, 0.5, 0.4, 0.4)), dict(z=10.73, belegt_m=7.70, stuecke=st(4.85, 1.4, 1.35, 0.1)),
     dict(z=11.59, belegt_m=6.60, stuecke=st(3.3, 0.5, 2.8)), dict(z=11.95, belegt_m=8.40, stuecke=st(8.4))]
bmax = max(l["belegt_m"] for l in L)
alt = [l["z"] for l in L if l["belegt_m"] >= 0.5 * bmax]
pruef(min(alt) == 10.49, f"1. rote Probe: alte Regel nimmt z 10.49 als Kastenunterkante ({alt})")
neu = [l["z"] for l in L if l["belegt_m"] >= 0.5 * bmax and not EM.konsolenreihe(l["stuecke"])]
pruef(min(neu) == 10.73 and 10.49 not in neu, f"2. konsolenreihe: Kasten ab z 10.73 ({neu})")

# 3. Teilen: Kerne bei -0,45 (dicht), 0,13 und 0,57 (duenn) im Stueck -0,62..0,73; schmale Stuecke im Abstand 1,56
rng = np.random.default_rng(1)
u = np.r_[rng.normal(-0.45, 0.05, 600), rng.normal(0.13, 0.03, 60), rng.normal(0.57, 0.05, 120)]
S = [[-3.65, -3.52], [-2.08, -1.83], [-0.62, 0.73], [1.09, 1.29], [2.59, 2.84], [4.16, 4.41]]
T = EM.stuecke_teilen(S, u)
mitte = [r for r in T if r[0] > -0.7 and r[1] < 0.8]
pruef(len(T) == 6 and len(mitte) == 1 and mitte[0][0] < -0.45 < mitte[0][1], f"3. 1,35-m-Stueck -> eine Konsole um -0,45: {[[round(a, 2), round(b, 2)] for a, b in T]}")
pruef(EM.stuecke_teilen([[0.0, 0.5], [1.5, 1.9]], u) == [[0.0, 0.5], [1.5, 1.9]], "3. schmale Stuecke bleiben unveraendert")

# 4. bruestung synthetisch: Kasten z 10.73..11.95, Ausladung 1.3, Holmband 11.55..11.95, Schwelle 10.73..10.88
def feld(flach_env):
    r = np.random.default_rng(2); U, Z = [], []
    for z0, z1, n in ((11.55, 11.95, 6000), (10.73, 10.88, 4000)):             # Holm, Schwelle (durchgehend)
        U.append(r.uniform(-3.8, 4.4, n)); Z.append(r.uniform(z0, z1, n))
    U.append(r.uniform(-0.92, -0.52, 300)); Z.append(r.uniform(10.90, 10.94, 300))     # flacher Haufen (Schein-Knagge)
    U.append(r.uniform(2.0, 2.4, 300)); Z.append(r.uniform(10.95, 11.45, 300))         # echte Knagge, schraeg/hoch
    U, Z = np.concatenate(U), np.concatenate(Z); W = np.full(len(U), 1.3) + r.normal(0, 0.02, len(U))
    K = dict(z_unten=10.73, z_oben=11.95, u0=-3.82, u1=4.48)
    alt_ = os.environ.get("OHNE_KNAGGE_HOEHE")
    if flach_env: os.environ["OHNE_KNAGGE_HOEHE"] = "1"
    else: os.environ.pop("OHNE_KNAGGE_HOEHE", None)
    try: return EM.bruestung(U, Z, W, 1.3, K, vorn=0.49)
    finally:
        if alt_ is None: os.environ.pop("OHNE_KNAGGE_HOEHE", None)
        else: os.environ["OHNE_KNAGGE_HOEHE"] = alt_

def kn(b): return [(k["u0"], k["u1"]) for k in (b or {}).get("knaggen", [])]
b0, b1 = feld(True), feld(False)
pruef(any(a < -0.6 and e > -0.8 for a, e in kn(b0)), f"4. rote Probe OHNE_KNAGGE_HOEHE=1: flacher Haufen wird Knagge {kn(b0)}")
pruef(not any(a < -0.6 and e > -0.8 for a, e in kn(b1)) and any(a <= 2.1 and e >= 2.3 for a, e in kn(b1)), f"4. flacher Haufen keine Knagge, schraege bleibt {kn(b1)}")
# 5. (06.12.2026 TOR96, Lauf main1206b: 'KASTEN z 10.47..11.95 | keine Konsolen', 1206a: 10.73 + 6 Konsolen). Scharfwahl (b41047cb4) gab der Zone f00_vb0
#    50 statt 25 Kameras aus kam_wahl -> dichtere Kanten, zwei Konsolen mit Pfostenfuss/Kopfband zu 1,40 / 1,25 m verschmolzen; die Konsolenbreiten-Stuecke
#    (0,40/0,50/0,40/0,40 = 1,70 m) waren keine Mehrheit der 4,35 m mehr -> Reihe galt als Kastenkante. Ein Stueck, das schmaler ist als der Mittenabstand der
#    schmalen Stuecke der Linie, traegt hoechstens EIN Einzelteil (dieselbe Platzregel wie stuecke_teilen) - Kastenkanten laufen weit darueber (4,85 / 8,40 m).
#    Laufwerte (u-Lage der Stuecke) aus /media/oem/rcdaten/tmp/tor96/spion3.log; Gegenproben: echte Kastenlinien aus 1206a/1206b/Paarlauf neu.
B = [[-3.67, -3.27], [-2.17, -0.77], [-0.62, 0.63], [0.88, 1.38], [2.53, 2.93], [4.03, 4.43]]
pruef(EM.konsolenreihe(B), "5. Konsolenreihe mit zwei verschmolzenen Stuecken (1,40/1,25 m, schmaler als Mittenabstand 1,6 m) bleibt Reihe (main1206b z 10.47)")
for nm_, L_ in (("1206b z 10.65", st(4.9, 1.35, 1.35, 0.1)), ("1206b z 11.61", st(1.75, 0.1, 0.2, 0.25, 0.55, 1.9, 0.75)), ("Paar neu z 11.49", st(0.25, 1.35, 0.65, 0.35, 3.5)),
                ("Holm", st(8.4)), ("1201a z 10.73", st(4.85, 1.4, 1.35, 0.1)), ("1201a z 11.59", st(3.3, 0.5, 2.8))):
    pruef(not EM.konsolenreihe(L_), f"5. Kastenlinie {nm_} bleibt keine Reihe")
print(f"test_galerie_konsolenreihe: {len(F)} Fehler"); sys.exit(1 if F else 0)
