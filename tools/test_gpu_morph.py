#!/usr/bin/env python3
"""test_gpu_morph.py - tools/gpu_morph.binary_dilation == scipy.ndimage.binary_dilation BITGLEICH (03.12.2026, Befund KET37), synthetisch, < 5 s.
Faelle: Zufallsmasken (duenn/dicht), einzelne Punkte am Rand, Kasten 1x1..201x201 und rechteckig (k0 != k1), Feld schmaler als der Kasten, float-/int-Eingabe,
dazu Rueckfall-Faelle (Kreuz, gerade Kantenlaenge, iterations 2, border_value 1, 3D) muessen ebenfalls scipy-gleich sein. Ohne CUDA: rc 0 mit Hinweis.
Aufruf: ~/.venvs/rcpark/bin/python -I tools/test_gpu_morph.py; rc 0 = gruen, 1 = rot."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu_morph as GM
from scipy import ndimage


def main():
    if GM._geraet() is None: print("test_gpu_morph: kein CUDA - uebersprungen"); return 0
    rng = np.random.default_rng(11); fehler = []; n = 0
    felder = [rng.random((300, 220)) > 0.995, rng.random((180, 260)) > 0.6, rng.random((7, 400)) > 0.97, np.zeros((50, 60), bool), (rng.random((90, 3)) > 0.9)]
    rand = np.zeros((120, 140), bool); rand[0, 0] = rand[-1, 70] = rand[60, -1] = True; felder.append(rand)
    felder.append((rng.random((100, 100)) > 0.98).astype(np.float32)); felder.append((rng.random((64, 80)) > 0.97).astype(np.int64) * 3)
    for x in felder:
        for ks in ((1, 1), (3, 3), (5, 5), (11, 11), (41, 41), (3, 9), (21, 1)) + (((201, 201),) if x.size <= 3000 else ()):     # 201er Kasten nur auf kleinen Feldern (scipy sonst > 10 s)
            st = np.ones(ks, bool); c = ndimage.binary_dilation(x, st); g = GM.binary_dilation(x, st); n += 1
            if c.dtype != g.dtype or c.shape != g.shape or not np.array_equal(c, g): fehler.append(f"{x.dtype} {x.shape} Kasten {ks}: {np.mean(c != g) * 100:.3f} % ungleich")
    x = felder[1]
    for kw in (dict(structure=None), dict(structure=np.ones((4, 4), bool)), dict(structure=ndimage.generate_binary_structure(2, 1)),
               dict(structure=np.ones((3, 3)), iterations=2), dict(structure=np.ones((3, 3)), border_value=1)):
        c = ndimage.binary_dilation(x, **kw); g = GM.binary_dilation(x, **kw); n += 1
        if not np.array_equal(c, g): fehler.append(f"Rueckfall {list(kw)}: ungleich")
    x3 = rng.random((8, 9, 10)) > 0.9; n += 1
    if not np.array_equal(ndimage.binary_dilation(x3, np.ones((3, 3, 3))), GM.binary_dilation(x3, np.ones((3, 3, 3)))): fehler.append("3D-Rueckfall ungleich")
    for f in fehler: print("ROT:", f)
    print(f"test_gpu_morph: {n} Faelle,", "GRUEN" if not fehler else f"{len(fehler)} Fehler")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
