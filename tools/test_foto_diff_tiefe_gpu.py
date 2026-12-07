#!/usr/bin/env python3
"""test_foto_diff_tiefe_gpu.py - foto_diff._tiefe_vorbereiten auf der GPU (07.12.2026: Morphologie 9 x 9, Erosion, medianBlur 5 als max/min-Pooling + Median)
== CPU-Weg (cv2) BITGLEICH: sil, sil_f, dfill (NaN an gleicher Stelle), dmed. Synthetische Rastertiefen mit Loechern, Einzelpixel-Ausreissern, Modell am
Bildrand und ungeraden Groessen; dazu die Weiche (RCPARK_FD_TIEFE_GPU=cpu -> CPU-Weg, gpu -> GPU-Weg, Aufrufzaehlung).
Echte Daten: Stand 20261207_103053, foto_diff im teil_fotoform-Schnellweg alt/neu (Kostenkarten-Hash gleich), Doku/projekt/betrieb/laufzeit-gpu.md.
Ohne CUDA: uebersprungen (rc 0). Aufruf: tools/py tools/test_foto_diff_tiefe_gpu.py   rc 0 = gleich, 1 = Abweichung."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, cv2
import foto_diff as FD

if not FD._cuda():
    print("test_foto_diff_tiefe_gpu: ohne CUDA uebersprungen"); sys.exit(0)
F = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text, flush=True)
    if not ok: F.append(text)

def szene(H, W, seed):
    rng = np.random.default_rng(seed)
    d = np.full((H, W), np.inf, np.float32)
    yy, xx = np.mgrid[0:H, 0:W]
    for _ in range(6):                                                              # schraege Flaechen (Waende/Dach), auch am Bildrand
        y0, x0 = rng.integers(-H // 4, H), rng.integers(-W // 4, W)
        h, w = rng.integers(H // 6, H // 2), rng.integers(W // 6, W // 2)
        m = (yy >= y0) & (yy < y0 + h) & (xx >= x0) & (xx < x0 + w)
        z = (rng.uniform(15, 60) + rng.uniform(-0.01, 0.01) * xx + rng.uniform(-0.01, 0.01) * yy).astype(np.float32)
        d = np.where(m, np.minimum(d, z), d)
    d[rng.random((H, W)) < 0.03] = np.inf                                            # Rasterloecher
    a = rng.random((H, W)) < 0.002; d[a] = d[a] * 0.5                               # Ausreisser
    d[rng.random((H, W)) < 0.002] = np.nan                                           # NaN im Raster (isfinite = False wie inf)
    return d

for (H, W, s) in ((480, 640, 1), (1001, 1333, 2), (37, 1500, 3), (2000, 3000, 4)):
    d = szene(H, W, s)
    os.environ["RCPARK_FD_TIEFE_GPU"] = "cpu"; t0 = time.time(); c = FD._tiefe_vorbereiten(d.copy(), True); tc = time.time() - t0
    os.environ["RCPARK_FD_TIEFE_GPU"] = "gpu"; t0 = time.time(); g = FD._tiefe_vorbereiten(d.copy(), True); tg = time.time() - t0
    gleich = (np.array_equal(c[0], g[0]) and np.array_equal(c[1], g[1]) and c[1].dtype == g[1].dtype and c[2].dtype == g[2].dtype
              and np.array_equal(c[2], g[2], equal_nan=True) and c[3] == g[3])
    pruef(gleich, f"{H} x {W}: sil/sil_f/dfill/dmed gleich (dmed {g[3]:.6f}, NaN {int(np.isnan(g[2]).sum())}), CPU {tc:.3f} s, GPU {tg:.3f} s")

print("Weiche")
n = []; g0 = FD._tiefe_vorbereiten_gpu
FD._tiefe_vorbereiten_gpu = lambda *a, **k: (n.append(1), g0(*a, **k))[1]
d = szene(300, 400, 9)
os.environ["RCPARK_FD_TIEFE_GPU"] = "cpu"; FD._tiefe_vorbereiten(d, True); n_c = len(n)
os.environ["RCPARK_FD_TIEFE_GPU"] = "gpu"; FD._tiefe_vorbereiten(d, True); n_g = len(n) - n_c
FD._tiefe_vorbereiten(d, False); n_f = len(n) - n_c - n_g
FD._tiefe_vorbereiten_gpu = g0
pruef(n_c == 0 and n_g == 1 and n_f == 0, f"cpu -> CPU-Weg ({n_c}), gpu -> GPU-Weg ({n_g}), gpu=False (Punktmodus) -> CPU ({n_f})")
print("ERGEBNIS:", "BESTANDEN" if not F else f"{len(F)} FEHLER")
sys.exit(1 if F else 0)
