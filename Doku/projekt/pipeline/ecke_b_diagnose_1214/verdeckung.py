#!/usr/bin/env python3
"""Verdeckung der Ecke B: WER verdeckt? Je Kamera mit B im Bild: erster Modelltreffer auf dem Strahl Kamera -> Hypothesenpunkt, Abstand vor dem Punkt, Treffpunkt.
Nur lesend. Aufruf: tools/py Doku/projekt/pipeline/ecke_b_diagnose_1214/verdeckung.py"""
import sys, os, json
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); WT = os.path.abspath(os.path.join(HIER, "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(WT, "tools")); sys.path.insert(0, HIER)
import diagnose as D, ecken_peilung as EP

modell = D.stl_modell(); X = D.HYP; r = 0.83
bild, _ = EP.sicht_kandidaten(D.OD, D.FD, X, r, D.MP, r, verdeckung=False, log=lambda *a: None)[0], None
Cs = np.array([c[3] for c in bild]); d = X - Cs; L = np.linalg.norm(d, axis=1); d /= L[:, None]
ri = EP.ray_modell(modell); loc, ir, _ = ri.intersects_location(Cs, d, multiple_hits=False)
treffer = {int(i): p for p, i in zip(loc, ir)}
print("Modell: Grenzen", np.round(modell.bounds, 1).tolist(), "Hypothese", np.round(X, 2).tolist())
print("Punkt in Modell (innen)?", bool(modell.contains(X[None])[0]), "| Abstand zur naechsten Flaeche", round(float(abs(__import__('trimesh').proximity.signed_distance(modell, X[None])[0])), 3), "m")
rows = []
for i, c in enumerate(bild):
    if i in treffer:
        p = treffer[i]; vor = float(L[i] - np.linalg.norm(p - Cs[i])); rows.append((vor, c[4], p.round(1).tolist(), np.round(Cs[i], 0).tolist()))
    else: rows.append((0.0, c[4], None, np.round(Cs[i], 0).tolist()))
v = np.array([r_[0] for r_ in rows]); print(f"Kameras im Bild {len(rows)}; ohne Treffer {sum(1 for r_ in rows if r_[2] is None)}; Treffer <= 1.24 m vor X (frei) {int(((v > 0) & (v <= 1.24)).sum())}; Treffer > 1.24 m vor X (verdeckt) {int((v > 1.24).sum())}")
print("Verteilung Abstand Treffer vor X (m): Quantile 10/50/90", np.round(np.percentile(v[v > 1.24], [10, 50, 90]), 1).tolist() if (v > 1.24).any() else "-")
tp = np.array([r_[2] for r_ in rows if r_[2] is not None and r_[0] > 1.24])
if len(tp):
    print("Trefferpunkte der Verdeckung: x", np.round(np.percentile(tp[:, 0], [10, 50, 90]), 1).tolist(), "y", np.round(np.percentile(tp[:, 1], [10, 50, 90]), 1).tolist(), "z", np.round(np.percentile(tp[:, 2], [10, 50, 90]), 1).tolist())
    # Gruppen nach Trefferhoehe relativ zu X
    for lo, hi in [(-99, -2), (-2, -0.5), (-0.5, 0.5), (0.5, 2), (2, 99)]:
        m = (tp[:, 2] - X[2] >= lo) & (tp[:, 2] - X[2] < hi); print(f"  Treffer-z relativ {lo}..{hi} m: {int(m.sum())}")
    for lo, hi in [(0, 2), (2, 5), (5, 10), (10, 99)]:
        vv = v[v > 1.24]; print(f"  Verdecker {lo}..{hi} m vor X: {int(((vv >= lo) & (vv < hi)).sum())}")
json.dump(dict(hyp=X.tolist(), zeilen=[dict(name=a[1], vor_m=round(a[0], 2), treffer=a[2], kamera=a[3]) for a in rows]), open(os.path.join(HIER, "verdeckung.json"), "w"), ensure_ascii=False)
