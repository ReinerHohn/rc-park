#!/usr/bin/env python3
"""test_freiraum_gpu.py - BITGLEICHHEIT freiraum_tor Projektion/Minimumkarte GPU gegen die alte CPU-Fassung (Befund LZ1, 01.12.2026: GPU 0 % in Kette 1201b).

Prueft synthetisch (200 000 Proben, 12 Zufallskameras, Tiefenkarte mit Loechern):
 1. CPU-Projektion == alte Fassung (Xc @ R.T + t, numpy-matmul) - idx, ui, vi, z bitgleich
 2. GPU-Projektion == alte CPU-Fassung (bitgleich; vor dem Fix fehlte projizieren_gpu -> rot)
 3. min_karte_gpu == quellfilter.min_karte (bitgleich)
 4. Standard ist GPU AN (ohne RCPARK_FREIRAUM_GPU=0 waehlt _gpu_geraet die GPU, wenn CUDA da ist)
Ohne CUDA: 2-4 werden uebersprungen (Meldung), 1 gilt immer. Aufruf: tools/py tools/test_freiraum_gpu.py ; rc 0 = gruen, 1 = rot.
"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import freiraum_tor as FT
import quellfilter as QF


def alt_projizieren(Xc, kam, dm):
    Q = Xc @ kam["R"].T + kam["t"]; z = Q[:, 2]; ok = z > 1e-6; idx = np.where(ok)[0]; z = z[ok]
    fx, fy, cx, cy = kam["K"]; u = fx * Q[idx, 0] / z + cx; v = fy * Q[idx, 1] / z + cy
    im = (u >= 0) & (u < kam["W"] - 1) & (v >= 0) & (v < kam["H"] - 1); idx, z, u, v = idx[im], z[im], u[im], v[im]
    sx = dm.shape[1] / kam["W"]; sy = dm.shape[0] / kam["H"]
    ui = np.clip(np.round(u * sx).astype(np.int64), 0, dm.shape[1] - 1); vi = np.clip(np.round(v * sy).astype(np.int64), 0, dm.shape[0] - 1)
    return idx, z, ui, vi


def gleich(a, b):
    return all(x.shape == y.shape and np.array_equal(x, y) for x, y in zip(a, b))


def main():
    rng = np.random.default_rng(7); fehler = []
    Xc = rng.normal(0, 8, (200000, 3)) + np.array([1.0, 2.0, 30.0])
    dm = rng.uniform(5, 60, (480, 640)).astype(np.float32); dm[rng.random(dm.shape) < 0.2] = 0
    kams = []
    for i in range(12):
        a = rng.normal(0, 0.3, 3); th = np.linalg.norm(a); kx = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]]) / max(th, 1e-9)
        R = np.eye(3) + np.sin(th) * kx + (1 - np.cos(th)) * kx @ kx
        kams.append(dict(R=R, t=rng.normal(0, 3, 3), K=(rng.uniform(800, 1500), rng.uniform(800, 1500), 960.0 + rng.normal(), 540.0 + rng.normal()), W=1920, H=1080))
    for k in kams:
        if not gleich(alt_projizieren(Xc, k, dm), FT.projizieren(Xc, k, dm)): fehler.append("CPU-Projektion != alte matmul-Projektion")
    dev = FT._gpu_geraet()
    if dev is None:
        print("HINWEIS: kein CUDA/torch - GPU-Teil uebersprungen")
    else:
        for k in kams:
            if not gleich(alt_projizieren(Xc, k, dm), FT.projizieren_gpu(Xc, k, dm, dev)): fehler.append("GPU-Projektion != CPU")
        if not np.array_equal(QF.min_karte(dm, 1), FT.min_karte_gpu(dm, 1, dev)): fehler.append("min_karte_gpu != min_karte")
        if os.environ.get("RCPARK_FREIRAUM_GPU", "1") != "0" and dev.type != "cuda": fehler.append("Standard nicht GPU")
    for f in sorted(set(fehler)): print("ROT:", f)
    print("test_freiraum_gpu:", "gruen" if not fehler else f"{len(fehler)} Fehler", f"({'GPU' if dev is not None else 'nur CPU'})")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
