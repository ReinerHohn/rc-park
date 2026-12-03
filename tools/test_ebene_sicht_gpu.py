#!/usr/bin/env python3
"""test_ebene_sicht_gpu.py - GPU-Wege in tools/ebene_sicht.py (03.12.2026, Befund KET38) BITGLEICH zum CPU-Weg, synthetisch, < 5 s.
  1. _nanmedian0 == np.nanmedian(A, 0) (float32, gerade/ungerade Kamerazahl, NaN-Loecher, ganz leere Spalten).
  2. wolke_veto mit GPU-Vorauswahl == ohne (60 000 Vorn-Punkte, 4 Kameras, Punkte knapp am Zonenrand).
Ohne CUDA: rc 0 mit Hinweis. Aufruf: /media/oem/scan/venv-seg/bin/python -I tools/test_ebene_sicht_gpu.py; rc 0 = gruen, 1 = rot."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ebene_sicht as ES


def main():
    dev = ES._gpu()
    if dev is None: print("test_ebene_sicht_gpu: kein CUDA - uebersprungen"); return 0
    fehler = []; rng = np.random.default_rng(5)
    for N in (1, 2, 5, 8, 37):
        A = (rng.normal(size=(N, 40, 30, 3)) * 50).astype(np.float32); A[rng.random(A.shape) < 0.3] = np.nan; A[:, :3] = np.nan
        A[:, 5, 5, 0] = np.float32(7.25)                                             # lauter gleiche Werte
        import warnings
        with warnings.catch_warnings(): warnings.simplefilter("ignore"); c = np.nanmedian(A, 0)
        g = ES._nanmedian0(A, dev)
        if not (c.dtype == g.dtype and np.array_equal(c, g, equal_nan=True)): fehler.append(f"nanmedian N {N}: {np.mean(~((c == g) | (np.isnan(c) & np.isnan(g)))) * 100:.3f} % ungleich")
    e = dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0], w=0.0, zone=[0.0, 6.0, 0.0, 8.0], band=0.3)
    W = np.c_[rng.uniform(-3, 9, 200000), rng.uniform(-2, 12, 200000), rng.uniform(-1, 10, 200000)].astype(np.float32)
    W[:5000, 0] = rng.choice([0.0, 6.0], 5000) + rng.normal(0, 1e-7, 5000)          # Strahlen knapp am Zonenrand
    Pv, wv = ES.wolke_vorn(e, W, e["band"]); px = 0.02; H, Wd = int(8 / px), int(6 / px)
    if len(Pv) < ES.GPU_MIN_PUNKTE: fehler.append(f"Testwolke zu klein ({len(Pv)})")
    for C in ([3.0, 15.0, 4.0], [-4.0, 20.0, 1.5], [9.0, 13.0, 7.0], [3.0, 11.9, 4.0]):
        k = dict(C=C); r = {}
        for gpu in ("0", "1"):
            os.environ["RCPARK_EBENE_SICHT_GPU"] = gpu; r[gpu] = ES.wolke_veto(k, e, Pv, wv, (H, Wd), px, None)
        os.environ.pop("RCPARK_EBENE_SICHT_GPU", None)
        if not np.array_equal(r["0"], r["1"]): fehler.append(f"wolke_veto Kamera {C}: {int((r['0'] != r['1']).sum())} Zellen ungleich")
        elif not r["0"].any(): fehler.append(f"wolke_veto Kamera {C}: leeres Veto (Test prueft nichts)")
    for f in fehler: print("ROT:", f)
    print("test_ebene_sicht_gpu:", "GRUEN" if not fehler else f"{len(fehler)} Fehler")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
