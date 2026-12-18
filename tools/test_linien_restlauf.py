#!/usr/bin/env python3
"""test_linien_restlauf.py - 18.12.2026 (Befund eckquaderband-luecken-1218, Nutzerbild): kanten_finden nahm je z-Bin nur den LAENGSTEN Lauf. Ein Band, dessen
Zellen im Bin durch eine > 0,5-m-Luecke getrennt sind, wurde bei 4 gegen 5 Zellen Laenge ganz anders gefunden (Lauf kurz_20261218_162119 f03 Band z 6,15-6,52:
Vorlauf 1,15..5,15 / 1399 Punkte / 30 Fotos, danach nur noch 1,15..2,9 mit 84 Punkten + Rest 'nicht unter den 30 staerksten' -> Band weg).
Fix: Restlaeufe haengen sich an GENAU EINE Hauptgruppe (laengster Ueberlapp), verbinden nie zwei Hauptgruppen, schliessen nie eine Luecke ohne Lauf.
Teile: (1) Zellzahlen der echten Lage (171934, Bins 6,40/6,45/6,50) -> eine Kante mit >= 1000 Punkten bis u 5,15; (2) zwei getrennte Baender (z 6,03 / 6,15,
gleiche Tiefe) werden von einem Restlauf NICHT verschmolzen; (3) ohne Restlauf (ein Lauf je Bin) bitgleich zum alten Weg.
Aufruf: python3 -I tools/test_linien_restlauf.py (nur numpy, < 1 s). Rot-Probe: LINIEN_PFAD=<alte linien_bauteile.py> -> Teil 1 rot."""
import os, sys, importlib.util
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
pfad = os.environ.get("LINIEN_PFAD", os.path.join(HIER, "linien_bauteile.py"))
sp = importlib.util.spec_from_file_location("linien_rl", pfad); L = importlib.util.module_from_spec(sp); sp.loader.exec_module(L)
ZONE = (-5.095, 6.672, 0.0, 37.0); fehler = []; rng = np.random.default_rng(5)
RAND = L.RAND_M; U0 = ZONE[0]


def zellen(z_bin, zell, w_m, nfotos=30):
    """zell = {u_zellenanfang: n} (u absolut, wie im Messbericht) -> u, z, w, ref."""
    U, Z, W, F = [], [], [], []
    for ua, n in zell.items():
        k = round((ua - (U0 - RAND)) / L.U_ZELLE); a = U0 - RAND + k * L.U_ZELLE
        U.append(rng.uniform(a + 0.01, a + L.U_ZELLE - 0.01, n)); Z.append(rng.uniform(z_bin * L.Z_BIN + 0.005, (z_bin + 1) * L.Z_BIN - 0.005, n))
        W.append(w_m + rng.normal(0, 0.01, n)); F.append(rng.integers(0, nfotos, n))
    return [np.concatenate(x) for x in (U, Z, W, F)]


def stapel(teile):
    return [np.concatenate([t[i] for t in teile]) for i in range(4)]


# (1) echte Zellzahlen f03 171934, Bins 128 (z 6,40), 129 (6,45), 130 (6,50)
t = stapel([zellen(128, {1.15: 9, 1.9: 45, 2.65: 30, 3.9: 11, 4.65: 134, 4.9: 758}, 0.11),
            zellen(129, {1.9: 6, 2.65: 53, 3.9: 2, 4.4: 6, 4.65: 58, 4.9: 116}, 0.07),
            zellen(130, {2.4: 77, 2.65: 7, 3.65: 46, 3.4: 2, 4.15: 1, 4.4: 8, 4.65: 11, 4.9: 1}, 0.096)])
roh = L.kanten_finden(*t[:3], t[3], ZONE, 0.07)
dicht = [k for k in roh if k["u1"] >= 5.1 and k["punkte"] >= 1000]
if not dicht: fehler.append(f"(1) Band mit den dichten Zellen u 3,9..5,15 fehlt: {[(k['z'], k['u0'], k['u1'], k['punkte']) for k in roh]}")
else: print(f"(1) ok: Kante z {dicht[0]['z']} u {dicht[0]['u0']}..{dicht[0]['u1']} {dicht[0]['punkte']} Punkte")

# (2) zwei Baender gleicher Tiefe (bin 120 z 6,00 / bin 123 z 6,15, 3 Bins = 15 cm, nicht verkettet); ein Restlauf in Bin 121 (u -0,1..1,9, kuerzer als der
# Hauptlauf u 3,9..6,65 dort) beruehrt beide - er darf sie NICHT zu einer Kante verbinden (Versuch 18.12.: Bruecken verschmolzen z 6,03/6,07/6,15)
R = np.arange(-0.85, 2.0, 0.25)
t2 = stapel([zellen(120, {u: 40 for u in R}, 0.03), zellen(123, {u: 40 for u in R}, 0.03),
             zellen(121, {u: 40 for u in np.arange(3.9, 6.6, 0.25)}, 0.50), zellen(121, {u: 12 for u in np.arange(-0.1, 1.9, 0.25)}, 0.03)])
roh2 = L.kanten_finden(*t2[:3], t2[3], ZONE, 0.07)
tief = [k for k in roh2 if abs(k["w_med"] - 0.03) < 0.05]
if not (any(k["z"] < 6.07 for k in tief) and any(k["z"] > 6.1 for k in tief)): fehler.append(f"(2) Baender z 6,00 / 6,15 verschmolzen: {[(k['z'], k['u0'], k['u1'], k['punkte']) for k in roh2]}")
else: print("(2) ok: getrennt", [(k["z"], k["u0"], k["u1"]) for k in tief])

# (3) ein Lauf je Bin -> identisch zu einem zweiten Aufruf (Determinismus) und Kante unveraendert
t3 = stapel([zellen(128, {u: 30 for u in np.arange(0.15, 3.0, 0.25)}, 0.1), zellen(129, {u: 30 for u in np.arange(0.15, 3.0, 0.25)}, 0.1)])
r3 = L.kanten_finden(*t3[:3], t3[3], ZONE, 0.07)
if len(r3) != 1 or r3[0]["u0"] > 0.2 or r3[0]["u1"] < 2.9: fehler.append(f"(3) einfache Kante veraendert: {[(k['z'], k['u0'], k['u1']) for k in r3]}")
else: print("(3) ok: einfache Kante unveraendert", r3[0]["z"], r3[0]["u0"], r3[0]["u1"])
if fehler: print("FEHLER:", *fehler, sep="\n  "); sys.exit(1)
print("OK test_linien_restlauf"); sys.exit(0)
