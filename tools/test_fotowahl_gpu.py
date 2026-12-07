#!/usr/bin/env python3
"""test_fotowahl_gpu.py - fotowahl.entzerrt: GPU-Weg (_entzerrt_gpu, 07.12.2026 Zweig gpu-hebel-1207) == CPU-Weg BITGLEICH (R, ok) und damit schaerfe()
gleich. Synthetische Kameras (k1 0 und -0,08, frontal/schraeg/nah = Verkleinerungszweig s < 0,8/fern = ohne) auf eine Fassadenzone und eine Volumenzone,
Bild = Rauschen + Kanten. Zusaetzlich Laufzeit CPU/GPU auf einem grossen Zonenraster (nur Anzeige).
Ohne CUDA: uebersprungen (rc 0). Aufruf: tools/py tools/test_fotowahl_gpu.py   rc 0 = gleich, 1 = Abweichung."""
import os, sys, time
os.environ["RCPARK_GPU_WEICHE"] = "gpu"   # Gleichheitstest: GPU-Weg erzwingen (Weiche getrennt in test_gpu_weiche.py)
H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)
import numpy as np, cv2
import fotowahl as FW

if not FW._gpu_an():
    print("test_fotowahl_gpu: keine CUDA - uebersprungen"); sys.exit(0)


def kamera(C, ziel, f, W=4000, H=3000, k1=0.0, name="k"):
    C = np.asarray(C, float); v = np.asarray(ziel, float) - C; ez = v / np.linalg.norm(v)
    ex = np.cross(ez, [0, 0, 1.0]); ex /= np.linalg.norm(ex); ey = np.cross(ez, ex)
    R = np.stack([ex, ey, ez]); t = -R @ C
    return FW.Kam(name, R, t, f, W / 2 + 13.3, H / 2 - 7.1, W, H, k1=k1)


rng = np.random.default_rng(3)
bild = (rng.random((3000, 4000)) * 40 + 100).astype(np.uint8)
for i in range(0, 4000, 97): bild[:, i: i + 3] = 230
for j in range(0, 3000, 71): bild[j: j + 2, :] = 20
zf = FW.zone_fassade(np.array([0.0, 0.0]), np.array([1.0, 0.0]), np.array([0.0, -1.0]), -3.0, 4.0, 2.0, 9.0)
zv = FW.zone_volumen(np.array([[x, y, z] for x in (-1, 2) for y in (1, 3) for z in (0, 12)], float))
kams = [kamera([0.5, -12, 5], [0.5, 0, 5], 3000.0), kamera([6, -9, 2], [0, 0, 6], 2800.0, k1=-0.08), kamera([0.5, -4, 5], [0.5, 0, 5], 3200.0),
        kamera([-2, -40, 8], [0, 0, 5], 3000.0, k1=0.03)]
fehler = []
FW.ENTZERRT_GPU_MIN_PX = 0
for zn, zone in (("fassade", zf), ("volumen", zv)):
    for i, k in enumerate(kams):
        zk = FW._zone_fuer(k, zone); g = FW.geometrie(k, zk)["m_je_px"]
        for px in (g, 2.5 * g, 0.004):
            FW.ENTZERRT_GPU = "an"; Rg, okg = FW.entzerrt(k, zk, bild, px)
            FW.ENTZERRT_GPU = "aus"; Rc, okc = FW.entzerrt(k, zk, bild, px)
            if not (np.array_equal(okg, okc) and Rg.dtype == Rc.dtype and np.array_equal(Rg, Rc)):
                fehler.append(f"{zn} Kamera {i} px {px:.4f}: entzerrt verschieden (ok {int((okg != okc).sum())}, R max {np.abs(Rg - Rc).max() if Rg.shape == Rc.shape else Rg.shape})")
        FW.ENTZERRT_GPU = "an"; sg = FW.schaerfe(k, zk, bild, 3 * g); FW.ENTZERRT_GPU = "aus"; sc = FW.schaerfe(k, zk, bild, 3 * g)
        if sg != sc: fehler.append(f"{zn} Kamera {i}: schaerfe verschieden {sg} / {sc}")
FW.ENTZERRT_GPU = "an"
k = kams[0]; zk = zf; px = 0.0025                                      # grosses Raster 2800 x 2800 = 7,8 Mio Punkte (Wand ueber ganze Breite, wie echte Wandzonen)
FW.entzerrt(k, zk, bild, px)
t0 = time.time(); Rg, okg = FW.entzerrt(k, zk, bild, px); tg = time.time() - t0
FW.ENTZERRT_GPU = "aus"; t0 = time.time(); Rc, okc = FW.entzerrt(k, zk, bild, px); tc = time.time() - t0; FW.ENTZERRT_GPU = "an"
if not (np.array_equal(okg, okc) and np.array_equal(Rg, Rc)): fehler.append("grosses Raster verschieden")
print(f"  Laufzeit entzerrt {okc.shape[0]} x {okc.shape[1]}: CPU {tc:.3f} s, GPU {tg:.3f} s")
for f in fehler: print("FEHLER", f)
print("test_fotowahl_gpu:", "BESTANDEN (bitgleich)" if not fehler else f"{len(fehler)} FEHLER")
sys.exit(1 if fehler else 0)
