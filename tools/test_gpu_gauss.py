#!/usr/bin/env python3
"""test_gpu_gauss.py - tools/gpu_gauss.gaussian_filter == scipy.ndimage.gaussian_filter BITGLEICH (03.12.2026, Befund LZ1), synthetisch, < 5 s.
Faelle (Triton-Kern UND Tensorweg): float32/float64, 2D/1D, sigma 0,7/2/15 (truncate 3 und 4), Achse kuerzer als der Kern (reflect periodisch), Feld mit Nullen/Maske wie putz_wandbild.nf.
Ohne CUDA: rc 0 mit Hinweis. Aufruf: /media/oem/scan/venv-seg/bin/python -I tools/test_gpu_gauss.py; rc 0 = gruen, 1 = rot."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu_gauss as GG
from scipy import ndimage


def main():
    if GG._geraet() is None: print("test_gpu_gauss: kein CUDA - uebersprungen"); return 0
    rng = np.random.default_rng(7); fehler = []; n = 0
    felder = [(rng.random((300, 220)) * 255).astype(np.float32), rng.normal(size=(180, 260)), (rng.random((7, 400)) * 255).astype(np.float32),
              (rng.random(500) * 9).astype(np.float32)]
    m = (rng.random((300, 220)) > 0.3).astype(np.float32); felder.append(felder[0] * m); felder.append(m)
    wege = ["triton", "tensor"] if GG._triton_kern() is not None else ["tensor"]          # 03.12.2026 (KET37): beide GPU-Wege pruefen (Triton-Kern + Tensor-Rueckfall)
    for weg in wege:
        GG._TRITON[:] = [GG._TRITON[0] if weg == "triton" else None]
        for x in felder:
            for s in (0.7, 2.0, 15.0):
                for tr in (3.0, 4.0):
                    c = ndimage.gaussian_filter(x, s, truncate=tr); g = GG.gaussian_filter(x, s, truncate=tr); n += 1
                    if c.dtype != g.dtype or not np.array_equal(c, g): fehler.append(f"{weg} {x.dtype} {x.shape} sigma {s} truncate {tr}: {np.mean(c != g) * 100:.3f} % ungleich, max {np.abs(c.astype(float) - g).max():.2e}")
    for f in fehler: print("ROT:", f)
    print(f"test_gpu_gauss: {n} Faelle,", "GRUEN" if not fehler else f"{len(fehler)} Fehler")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
