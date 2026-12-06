#!/usr/bin/env python3
"""test_traufband_kanten.py - synthetischer Test (Paket A 06.12.2026) fuer tools/traufband_kanten.py:
  A Zwei waagrechte Kanten (Traufkante w +0,97 z 37,71 'unten dunkler', Umgang-Unterkante w +0,05 z 36,01 'unten heller') in 16 Kameras von Strasse
    (h 3 m) und Berg (h 35 m): jede Kamera sieht die Kante verschmiert entlang ihrer Sichtgeraden -> Triangulation trifft z auf 3 cm, w auf 0,15 m, belegt,
    Bootstrap-Streuung vorhanden, beide Hoehengruppen gezaehlt.
  B ROT-Probe: nur Strassenkameras gleicher Blickhoehe -> Tiefe NICHT belegt (Grund 'Blickhoehen streuen zu wenig'), nie geschaetzt.
  C triangulieren: exakte Geraden -> exakter Punkt; alle t gleich -> None.
Werte sind Testgeometrie, kein Objektmass. < 5 s."""
import os, sys
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import traufband_kanten as TK

fehler = []
ws = np.arange(-1.2, 1.6001, 0.05); zs = np.arange(35.0, 39.0001, 0.025)
KANTEN = [(0.97, 37.71, -1), (0.05, 36.01, 1)]


def karten(kams, seed=0):
    rng = np.random.default_rng(seed); A = np.zeros((len(kams), len(ws), len(zs))); info = []
    for c, (D, hz) in enumerate(kams):
        A[c] = rng.normal(0, 1, (len(ws), len(zs)))
        for wt, zt, vz in KANTEN:
            t = (zt - hz) / (D - wt)
            for i, w in enumerate(ws):
                zl = zt - t * (w - wt); A[c, i] += vz * 10 * np.exp(-0.5 * ((zs - zl) / 0.03) ** 2)
        info.append((f"k{c}", D, 0.02, 1.0, hz))
    return A, info


def treffer(K, wt, zt, vz):
    b = [k for k in K if k.get("belegt") and k["vorzeichen"] == vz and abs(k["z"] - zt) < 0.03 and abs(k["w"] - wt) < 0.15]
    return b[0] if b else None


# A gemischte Blickhoehen
kams = [(D, h) for D in (15.0, 25.0, 40.0, 60.0) for h in (3.0, 5.0, 33.0, 38.0)]
A, info = karten(kams)
K = TK.kanten_aus_konsens(A, ws, zs, info)
for wt, zt, vz in KANTEN:
    k = treffer(K, wt, zt, vz)
    if not k: fehler.append(f"A Kante w {wt} z {zt} nicht belegt getroffen: {[(k_.get('z'), k_.get('w'), k_.get('belegt')) for k_ in K if k_['vorzeichen'] == vz][:4]}")
    elif not (k.get("sz_boot") is not None and k.get("z_strasse") and k.get("z_erhoeht")): fehler.append(f"A Kante z {zt}: Bootstrap/Gruppen fehlen {k}")

# B ROT-Probe: nur Strasse, gleiche Hoehe und aehnlicher Abstand -> Tiefe nicht trennbar
A2, info2 = karten([(D, 3.0) for D in (38.0, 39.0, 40.0, 41.0, 42.0, 43.0)], seed=1)
K2 = TK.kanten_aus_konsens(A2, ws, zs, info2)
if any(k.get("belegt") for k in K2): fehler.append(f"B ROT-Probe: nur Strassenblicke, trotzdem belegt {[(k['z'], k['w']) for k in K2 if k.get('belegt')]}")
if not any("streuen zu wenig" in str(k.get("grund", "")) for k in K2): fehler.append(f"B kein Grund 'Blickhoehen streuen zu wenig': {[k.get('grund') for k in K2][:3]}")

# C triangulieren
t = np.array([0.1, 0.5, 0.9, 1.2]); tr = TK.triangulieren(37.71 - t * (0.0 - 0.97), t, 0.0)
if not tr or abs(tr["z"] - 37.71) > 1e-6 or abs(tr["w"] - 0.97) > 1e-6: fehler.append(f"C exakte Triangulation {tr}")
if TK.triangulieren([37.0, 37.0, 37.0], [0.3, 0.3, 0.3], 0.0) is not None: fehler.append("C gleiche Blickhoehe liefert Punkt")

if fehler: print("FEHLER traufband_kanten:", "; ".join(fehler)); sys.exit(1)
print("OK traufband_kanten: 2 Kanten aus 16 Kameras trianguliert (z < 3 cm, w < 0,15 m, Bootstrap + Hoehengruppen); nur Strassenblicke -> Tiefe unbelegt (ROT-Probe); Ausgleich exakt")
