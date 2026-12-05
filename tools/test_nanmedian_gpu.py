#!/usr/bin/env python3
"""test_nanmedian_gpu.py - tools/nanmedian_gpu.py gegen np.nanmedian(axis=0): Gleichheit inkl. NaN-Orte, OOM-Halbierung, Schalter, Rueckfall (05.12.2026).
Aufruf: tools/py tools/test_nanmedian_gpu.py   rc 0 = alles gruen, rc 1 = rot. Ohne CUDA-Karte: GPU-Teile uebersprungen (laut)."""
import os, sys, io, contextlib
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nanmedian_gpu as NG

F = []
def pruef(ok, was):
    print(("ok   " if ok else "ROT  ") + was)
    if not ok: F.append(was)

def stapel(n, h, w, c, seed, nan_anteil=0.3):
    r = np.random.default_rng(seed); A = np.round(r.uniform(0, 255, (n, h, w, c))).astype(np.float32)
    A[r.random(A.shape) < nan_anteil] = np.nan
    A[:, :3, :5] = np.nan                       # ganze Spalten ohne gueltigen Wert -> NaN erwartet
    return A

def gleich(a, b): return a.dtype == b.dtype and a.shape == b.shape and np.array_equal(a, b, equal_nan=True)

NG.GPU_MIN_ELEM = 1000
try:
    import torch; gpu = torch.cuda.is_available()
except Exception: gpu = False
if not gpu: print("WARNUNG: keine CUDA-Karte - GPU-Teile uebersprungen")
else:
    for n in (1, 2, 3, 5, 6, 7):
        A = stapel(n, 40, 50, 3, n); ref = NG._cpu(A); pruef(gleich(NG.nanmedian0(A), ref), f"n={n}: GPU == np.nanmedian (inkl. NaN-Orte, dtype {ref.dtype})")
    A = stapel(6, 60, 80, 3, 99, nan_anteil=0.0); pruef(gleich(NG.nanmedian0(A), NG._cpu(A)), "ohne NaN gleich")
    A = stapel(6, 60, 80, 3, 7, nan_anteil=0.9); pruef(gleich(NG.nanmedian0(A), NG._cpu(A)), "90 % NaN gleich")
    A = stapel(6, 60, 80, 3, 5); os.environ["RCPARK_TEST_OOM_AB"] = "2048"; NG.BLOCK_MB = 1.0
    o = io.StringIO()
    with contextlib.redirect_stdout(o): r = NG.nanmedian0(A)
    os.environ.pop("RCPARK_TEST_OOM_AB"); pruef("Block halbiert auf" in o.getvalue() and "ab jetzt numpy" not in o.getvalue() and gleich(r, NG._cpu(A)), "OOM -> laute Halbierung, weiter GPU, Ergebnis gleich")
    NG.BLOCK_MB = 16.0
A = stapel(6, 40, 50, 3, 11); NG._T[0] = None; NG.GPU_AN = False
pruef(gleich(NG.nanmedian0(A), NG._cpu(A)), "Schalter aus: numpy"); NG.GPU_AN = True; NG._T[0] = None
B = stapel(6, 10, 10, 3, 3).astype(np.float64); pruef(gleich(NG.nanmedian0(B), NG._cpu(B)), "float64 -> numpy-Weg unveraendert")
print("ALLES GRUEN" if not F else f"{len(F)} ROT"); sys.exit(1 if F else 0)
