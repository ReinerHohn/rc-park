#!/usr/bin/env python3
"""test_in_oeffnung_summe.py - element_einpassen.in_oeffnung_summe (separables Raster) bitgleich zu wert[in_oeffnung(...)].sum() (05.12.2026, LZ1 oeffnungen_bogen).
Zufallsraster (verschiedene Zellgroessen, Float-Werte), alle Familien, Parameter auch ausserhalb des Rasters / leer. rc 0 = gruen."""
import os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from element_einpassen import in_oeffnung, in_oeffnung_summe
r = np.random.default_rng(5); F = 0; N = 0
for c in (0.02, 0.05, 0.1):
    H, W = int(r.integers(60, 200)), int(r.integers(60, 200)); ys, xs = np.mgrid[0:H, 0:W]; U = 3.0 + (xs + 0.5) * c; Z = 12.0 - (ys + 0.5) * c
    wert = r.normal(0, 1, (H, W)) * (r.random((H, W)) < 0.8)
    for fam in ("rund", "stich", "spitz"):
        for _ in range(300):
            w = float(r.uniform(0.2, 0.9 * W * c)); uc = float(r.uniform(U.min() - 1, U.max() + 1)); zs = float(r.uniform(Z.min() - 1, Z.max())); h = w / 2 if fam == "rund" else float(r.uniform(0.3, 4.0))
            p = [uc, w, zs] + ([] if fam == "rund" else [h]); zb = float(r.uniform(Z.min() - 1, Z.max()))
            a = wert[in_oeffnung(fam, p, zb, U, Z)].sum(); b = in_oeffnung_summe(fam, p, zb, wert, U[0], Z[:, 0]); N += 1
            if not (np.float64(a).tobytes() == np.float64(b).tobytes()): F += 1; print("ROT", fam, c, p, zb, a, b)
print(f"{N} Faelle, {F} abweichend"); print("ALLES GRUEN" if not F else "ROT"); sys.exit(1 if F else 0)
