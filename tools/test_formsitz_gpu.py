#!/usr/bin/env python3
"""test_formsitz_gpu.py - Laufzeit-Port 04.12.2026 (konvergenz: formsitz 1,6-2,7 min CPU, CUDA ausgeblendet): formsitz._vorn (robuste vorderste Tiefe je Pixel)
und tiefe_hinten (hinterste Tiefe) rechnen mit RCPARK_FORMSITZ_GPU (Standard an) auf der GPU. Beleg BITGLEICH zum CPU-Weg (np.array_equal, kein Toleranzband):
  1. _vorn mit Zufallspixeln (viele Punkte je Pixel), z absichtlich NICHT monoton zur Reihenfolge (projizierte z weichen von der Sortiertiefe ab), z-Abstaende
     genau am Band (float32-Vergleich wie numpy), k 1/3/5, runden 1/4.
  2. tiefe_vorn/tiefe_hinten an einer Zufallswolke (2 M Punkte, Kamera mit k1, auch Durchblick-Stufen).
  3. Ohne CUDA (oder RCPARK_FORMSITZ_GPU=0): CPU-Weg, gleiche Werte; GPU gewuenscht aber nicht da -> WARNUNG (nie still).
Ohne CUDA-Karte prueft der Test nur 3 (Meldung). Laeuft < 10 s. rc 0 = gleich, 1 = Abweichung (FEHLER-Zeilen)."""
import sys, os
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import formsitz as FS

FEHLER = []
def pruef(ok, txt):
    print(("    ok " if ok else "    FEHLER ") + txt)
    if not ok: FEHLER.append(txt)


def beide(f, *a, **k):
    """f einmal mit GPU-Weg, einmal mit CPU-Weg -> (gpu, cpu)."""
    FS._GPU[0] = None; FS.GPU_AN = True; g = f(*a, **k)
    FS._GPU[0] = False; c = f(*a, **k); FS._GPU[0] = None; return g, c


def main():
    if not hasattr(FS, "_vorn_gpu"):
        print("FEHLER formsitz ohne GPU-Weg (_vorn_gpu fehlt) - Laufzeit-Port 04.12. nicht vorhanden"); return 1
    import torch
    cuda = torch.cuda.is_available(); rng = np.random.default_rng(5)
    if cuda:
        print("1. _vorn GPU gegen CPU (Zufallspixel, z nicht monoton, z genau am Band)")
        for (n, m, k, runden) in ((5000, 200_000, 3, 4), (800, 50_000, 5, 4), (3000, 100_000, 1, 4), (2000, 80_000, 3, 1), (10, 0, 3, 4)):
            pix = rng.integers(0, n, m).astype(np.int64); flaeche = rng.uniform(5, 40, n).astype(np.float32)
            z = flaeche[pix] + rng.normal(0, 0.15, m).astype(np.float32)                         # Flaeche je Pixel + Rauschen
            geist = rng.random(m) < 0.1; z[geist] -= rng.uniform(0.5, 5, int(geist.sum())).astype(np.float32)   # Geisterpunkte davor (werden verworfen)
            o = np.argsort(z, kind="stable"); pix, z = pix[o], z[o]
            z = z + rng.normal(0, 1e-3, m).astype(np.float32) * (rng.random(m) < 0.3)          # nicht monoton (wie projizierte z gegen Sortiertiefe)
            if m:                                                                               # Paare genau band auseinander (float32-Vergleich)
                j = rng.integers(0, m - 1, m // 20); z[j + 1] = z[j] + np.float32(FS.BAND_M); pix[j + 1] = pix[j]
            g, c = beide(FS._vorn, pix, z, n, k, FS.BAND_M, runden)
            pruef(g.dtype == c.dtype and np.array_equal(g, c), f"n {n} Punkte {m} k {k} runden {runden}: gleich ({int(np.isfinite(c).sum())} belegte Pixel)")
        print("1b. nach_tiefe: stabiles GPU-Sortieren == np.argsort(kind='stable') (Gleichstaende, NaN, -0.0)")
        if not hasattr(FS, "_argsort_stabil"): pruef(False, "formsitz ohne _argsort_stabil (GPU-Sortierung 04.12. fehlt)")
        else:
            zz = rng.integers(0, 2000, 3_000_000).astype(np.float32) * np.float32(0.01)          # viele Gleichstaende
            zz[rng.integers(0, len(zz), 500)] = np.nan; zz[rng.integers(0, len(zz), 500)] = -0.0; zz[rng.integers(0, len(zz), 500)] = 0.0
            g, c = beide(FS._argsort_stabil, zz)
            pruef(np.array_equal(g, c), f"_argsort_stabil 3 M Werte mit Gleichstaenden/NaN/-0.0: gleiche Permutation")
            P3 = rng.normal(0, 10, (2_000_000, 3)).astype(np.float32); cam3 = dict(R=np.eye(3), t=np.array([0.0, 0.0, 30.0]))
            g, c = beide(FS.nach_tiefe, P3, cam3)
            pruef(np.array_equal(g, c), "nach_tiefe 2 M Punkte: gleich")
        print("2. tiefe_vorn / tiefe_hinten an einer Zufallswolke (2 M Punkte, k1, Durchblick-Stufen)")
        P = np.c_[rng.uniform(-8, 8, 2_000_000), rng.uniform(5, 25, 2_000_000), rng.uniform(0, 30, 2_000_000)].astype(np.float32)
        P[::3, 1] = 9.0 + rng.normal(0, 0.05, len(P[::3])).astype(np.float32)               # eine Wand + Streuung
        cam = dict(R=np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float), t=np.array([0.0, 15.0, 2.0]), f=900.0, cx=640.0, cy=480.0, W=1280, H=960, k1=-0.02)
        for durch in (None, True):
            g, c = beide(FS.tiefe_vorn, P, cam, durchblick=durch)
            pruef(np.array_equal(g, c), f"tiefe_vorn durchblick={durch}: gleich ({int(np.isfinite(c).sum())} Pixel)")
        Ps = FS.nach_tiefe(P, cam); g, c = beide(FS.tiefe_vorn, FS.verschoben(Ps, (1.3, 0.0, 0.0)), cam, sortiert=True)
        pruef(np.array_equal(g, c), "tiefe_vorn verschoben + sortiert=True (Nullprobe): gleich")
        g, c = beide(FS.tiefe_hinten, P, cam)
        pruef(np.array_equal(g, c), f"tiefe_hinten: gleich ({int(np.isfinite(c).sum())} Pixel)")
    else: print("1./2. KEINE CUDA-Karte sichtbar - GPU-Gleichheit hier nicht pruefbar")
    print("3. GPU gewuenscht, aber nicht da -> WARNUNG + CPU-Weg")
    import io, contextlib
    alt = torch.cuda.is_available; torch.cuda.is_available = lambda: False; FS._GPU[0] = None; buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf): t_ = FS._gpu()
    finally: torch.cuda.is_available = alt; FS._GPU[0] = None
    pruef(t_ is None and "WARNUNG formsitz" in buf.getvalue(), "ohne CUDA: CPU-Weg mit lauter WARNUNG")
    print("ERGEBNIS: " + ("alles gleich" if not FEHLER else f"{len(FEHLER)} FEHLER"))
    return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())
