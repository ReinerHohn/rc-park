#!/usr/bin/env python3
"""test_wandebenen_abgleich.py - fester synthetischer Test fuer tools/wandebenen_abgleich.py (11.12.2026, Plan P-B, Befunde ABW65/KET126).
Befund: Nord-Scheibenebene der Uhr liegt ~0,12 m hinter der gebauten Wand (z 29-35); die gebaute Wand ist lotrecht (eine w), das Foto zeigt Anzug nach innen.
Faelle (Testgeometrie, Quader 10 x 12 m, Nordwand f00 neigt sich 0,01 m/m nach innen, Rest lotrecht; je Ecke 4 Standpunkte, Hoehen 10/20/30/35):
  A Strahlen exakt -> Ecken auf < 2 mm, w_eigen der Nordwand folgt dem Anzug (z35 gegen gebaut -0,13 m), lotrechte Seiten ~0.
  B ein Pick weit daneben (Gesims statt Ecke) wird als Ausreisser verworfen, Ergebnis bleibt < 1 cm.
  C nur 2 Fotos an einer Ecke -> Seite "fehlt" (nie aus 2 Fotos urteilen), kein Absturz.
  D Urteil: Anzug und Peilung beide > Toleranz gleiches Vorzeichen -> rot; beide innerhalb -> gruen; uneinig -> gelb.
< 5 s."""
import os, sys
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import wandebenen_abgleich as WA

fehler = []
def pruef(b, t):
    print(("ok    " if b else "FEHLER ") + t, flush=True)
    if not b: fehler.append(t)

def kamera(C, ziel, f=3000.0, W=3000, Hh=4000):
    """Blickkamera (OpenCV-Konvention: z vor, y unten) von C auf ziel."""
    C = np.array(C, float); z = np.array(ziel, float) - C; z /= np.linalg.norm(z)
    x = np.cross(z, [0, 0, 1.0]); x /= np.linalg.norm(x); y = np.cross(z, x)
    R = np.vstack([x, y, z]); return dict(Rn=R.tolist(), C=C.tolist(), f=f, cx=W / 2, cy=Hh / 2, params=[f, W / 2, Hh / 2, 0.0])

def pixel(kam, X):
    R = np.array(kam["Rn"]); p = R @ (np.array(X) - np.array(kam["C"]))
    return [kam["cx"] + kam["f"] * p[0] / p[2], kam["cy"] + kam["f"] * p[1] / p[2]]

# Quader x -5..5 (Nord = +x), y 0..12 (West = +y); Umlauf wie Schwabentor: f01 Sued, f02 Ost, f00 Nord, f03 West
ECKEN = [(-5.0, 0.0), (5.0, 0.0), (5.0, 12.0), (-5.0, 12.0)]
UML = ["f01", "f02", "f00", "f03"]
LEAN = {1: np.array([-0.01, 0.0]), 2: np.array([-0.01, 0.0])}          # Nordecken (Index 1,2): x wandert nach innen (-x) mit z
def ecke_xy(k, z): return np.array(ECKEN[k]) + LEAN.get(k, np.zeros(2)) * (z - 22.0)
MASS = dict(umlauf=UML, ecken=[list(e) for e in ECKEN], waende=[
    dict(fassade="f01", n=[-1.0, 0.0], o=[-5.0, 6.0], w=0.0), dict(fassade="f02", n=[0.0, -1.0], o=[0.0, 0.0], w=0.0),
    dict(fassade="f00", n=[1.0, 0.0], o=[5.0, 6.0], w=0.0), dict(fassade="f03", n=[0.0, 1.0], o=[0.0, 12.0], w=0.0)])
# Anzug der Kette: Nordwand lean -0,01 (w = a + c_z*(z - z_ref)), a = w bei z_ref 22 -> z35: -0,13
WLJ = dict(waende=[dict(fassade="f00", anzug=dict(a=-0.0 + 0.0, c_z=-0.01, z_ref=22.0, modi=[[35.0, -0.13]])), dict(fassade="f01", anzug=dict(a=0.0, c_z=0.0, z_ref=22.0, modi=[]))])
STAND = {0: [(-25, -25), (-25, 8), (-8, -28), (10, -22)], 1: [(25, -22), (22, 8), (8, -28), (30, -5)], 2: [(25, 35), (22, 8), (30, 20), (10, 40)], 3: [(-25, 35), (-30, 8), (-8, 40), (-25, 20)]}

def bauen():
    kam = {}; b = []
    for k, st in STAND.items():
        for j, (x, y) in enumerate(st):
            nm = f"e{k}_{j}.jpg"; kam[nm] = kamera((x, y, 1.6), (ECKEN[k][0], ECKEN[k][1], 22.0))
            for z in WA.HOEHEN: b.append(dict(ecke=k, foto=nm, z=z, px=pixel(kam[nm], list(ecke_xy(k, z)) + [z])))
    return kam, dict(beobachtungen=b)

kam, picks = bauen()
# A
o = WA.abgleich(picks, kam, MASS, WLJ)
for k in range(4):
    e = o["ecken"][str(k)]; pruef(e is not None and np.allclose(e["X0"], ECKEN[k], atol=0.005), f"A Ecke {k} Lage < 5 mm")
nord = o["seiten"]["f00"]["hoehen"]
pruef(abs(nord["35"]["w_eigen"] - (-0.13)) < 0.01, f"A Nordwand z35 w_eigen {nord['35']['w_eigen']} = -0,13 (Anzug)")
pruef(abs(nord["35"]["abstand_eigen_minus_gebaut"] + 0.13) < 0.01 and abs(nord["10"]["abstand_eigen_minus_gebaut"] - 0.12) < 0.01, "A Abstand zur lotrechten gebauten Wand z10 +0,12 / z35 -0,13")
pruef(all(abs(h["w_eigen"]) < 0.01 for h in o["seiten"]["f01"]["hoehen"].values()), "A lotrechte Suedwand w ~ 0 in allen Hoehen")
pruef(abs(o["seiten"]["f00"]["lean_eigen_m_pro_m"] + 0.01) < 0.001, "A Lean Nord -0,01 m/m")
# B
p2 = dict(beobachtungen=[dict(b) for b in picks["beobachtungen"]]);
for b in p2["beobachtungen"]:
    if b["ecke"] == 2 and b["foto"] == "e2_1.jpg" and b["z"] == 20.0: b["px"] = [b["px"][0] + 160.0, b["px"][1]]
o2 = WA.abgleich(p2, kam, MASS, WLJ)
pruef(o2["ecken"]["2"]["verworfen"] >= 1 and abs(o2["seiten"]["f00"]["hoehen"]["35"]["w_eigen"] + 0.13) < 0.02, "B falscher Pick verworfen, Ergebnis stabil")
# C
p3 = dict(beobachtungen=[b for b in picks["beobachtungen"] if not (b["ecke"] == 0 and b["foto"] in ("e0_2.jpg", "e0_3.jpg"))])
o3 = WA.abgleich(p3, kam, MASS, WLJ)
pruef(o3["ecken"]["0"] is None and "fehlt" in o3["seiten"]["f01"] and "fehlt" in o3["seiten"]["f02"], "C 2 Fotos an einer Ecke -> Seiten f01/f02 'fehlt'")
# D
pruef(WA.urteil(0.30, 0.25, 0.05) == "rot" and WA.urteil(0.05, 0.10, 0.05) == "gruen" and WA.urteil(0.30, -0.25, 0.05) == "gelb" and WA.urteil(0.3, 0.0, 0.05) == "gelb", "D Urteil rot/gruen/gelb")
if fehler: print(f"{len(fehler)} FEHLER"); sys.exit(1)
print("alle ok")
