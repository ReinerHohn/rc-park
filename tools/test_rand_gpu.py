#!/usr/bin/env python3
"""test_rand_gpu.py - kante_signiert.rand_punkte: GPU-Weg (kante_gpu.rand_masken_kern, 07.12.2026 Zweig gpu-hebel-1207) == CPU-Weg BITGLEICH.
Synthetische Tiefenkarten (Wand, steile Laibung, Kasten davor, Ziffer 1 cm vor der Wand, leere Flaechen inf/nan, Verdecker) in allen Kombinationen
innen/knick; verglichen werden ys, xs, ny, nx, ist_innen (np.array_equal). Zusaetzlich Laufzeit CPU/GPU auf einer 2000 x 3000-Karte (nur Anzeige).
Ohne CUDA: uebersprungen (rc 0). Aufruf: tools/py tools/test_rand_gpu.py   rc 0 = gleich, 1 = Abweichung."""
import os, sys, time
os.environ["RCPARK_GPU_WEICHE"] = "gpu"   # Gleichheitstest: GPU-Weg erzwingen (Weiche getrennt in test_gpu_weiche.py)
H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)
import numpy as np
import kante_gpu as KG
import kante_signiert as KS

if KG.geraet() is None:
    print("test_rand_gpu: keine CUDA - uebersprungen"); sys.exit(0)


def szene(H, W, saat):
    r = np.random.default_rng(saat)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float64)
    md = (20.0 + 0.002 * xx + 0.001 * yy).astype(np.float32)                     # Wand, leicht schraeg
    md[:, : W // 10] = np.inf                                                     # Himmel links
    md[H // 3: H // 2, W // 4: W // 2] -= 0.6                                     # Kasten vor der Wand
    md[H // 2: H // 2 + 40, W // 2: W // 2 + 60] -= 0.012                          # Ziffer 1,2 cm davor (unter Schwelle? je nach Tiefe)
    lb = slice(H // 5, H // 5 + 80); md[lb, W // 2 + 100: W // 2 + 130] = 20.0 + 0.08 * (xx[lb, W // 2 + 100: W // 2 + 130] - (W // 2 + 100))   # steile Laibung
    md[r.random((H, W)) < 0.001] = np.nan                                         # Loecher
    fin = np.zeros((H, W), bool); fin[H // 3 - 20: H // 2 + 60, W // 4 - 30: W // 2 + 140] = True
    td = np.where(fin, md, np.inf).astype(np.float32)
    vis = fin.copy(); vis[H // 3: H // 3 + 15, W // 3: W // 3 + 50] = False      # Verdecker
    return fin, vis, td, md


def beide(fin, vis, td, md, innen, knick):
    KS.RAND_GPU_MIN_PX = 0; KS.GPU_MESSUNG = "an"; t0 = time.time(); g = KS._rand_punkte_karte(fin, vis, td, md, innen=innen, knick=knick); tg = time.time() - t0
    KS.GPU_MESSUNG = "aus"; t0 = time.time(); c = KS._rand_punkte_karte(fin, vis, td, md, innen=innen, knick=knick); tc = time.time() - t0
    KS.GPU_MESSUNG = "an"
    return g, c, tg, tc


fehler = []; n_pkt = {}
for saat, (H, W) in enumerate([(240, 320), (300, 500), (61, 97)]):
    sz = szene(H, W, saat)
    for innen in (True, False):
        for knick in (False, True):
            g, c, _, _ = beide(*sz, innen, knick)
            for nm, a, b in zip(("ys", "xs", "ny", "nx", "ist_innen"), g, c):
                if a.dtype != b.dtype or not np.array_equal(a, b): fehler.append(f"{H}x{W} innen={innen} knick={knick}: {nm} verschieden ({len(a)} / {len(b)})")
            n_pkt[(H, W)] = n_pkt.get((H, W), 0) + len(c[0])
    if not n_pkt[(H, W)]: fehler.append(f"{H}x{W}: keine Randpunkte (Szene ungeeignet)")
sz = szene(2000, 3000, 7); beide(*sz, True, False)            # Aufwaermen (CUDA-Kontext)
g, c, tg, tc = beide(*sz, True, False)
if not all(np.array_equal(a, b) for a, b in zip(g, c)): fehler.append("2000x3000: verschieden")
print(f"  Laufzeit 2000 x 3000 (innen): CPU {tc:.3f} s, GPU {tg:.3f} s, {len(c[0])} Randpunkte")
for f in fehler: print("FEHLER", f)
print("test_rand_gpu:", "BESTANDEN (bitgleich)" if not fehler else f"{len(fehler)} FEHLER")
sys.exit(1 if fehler else 0)
