#!/usr/bin/env python3
"""test_oeffnungen_gpu.py - GPU-Sweep von tools/oeffnungen_wandbild.py (03.12.2026, Befund LZ1) gegen den CPU-Weg, synthetisch, < 5 s.
  1. cv2.remap-Nachbau (INTER_LINEAR lerp+FMA, INTER_NEAREST half-to-even, Null-Rand) BITGLEICH zu cv2.remap (zufaellige Karten mit Rand).
  2. tiefe_sweep GPU vs CPU auf einer Szene mit Nische 0,40 m: gleiche Tiefe (bestes L innen/Ring), Kurven |d| < 1e-5.
Ohne CUDA: rc 0 mit Hinweis (nichts zu pruefen). Aufruf: /media/oem/scan/venv-seg/bin/python -I tools/test_oeffnungen_gpu.py; rc 0 = gruen, 1 = rot."""
import os, sys, tempfile
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import oeffnungen_wandbild as OW


def main():
    dev = OW._gpu_geraet()
    if dev is None: print("test_oeffnungen_gpu: kein CUDA - uebersprungen"); return 0
    import torch
    fehler = []
    rng = np.random.default_rng(3); H, W = 200, 260
    g = (rng.random((H, W)) * 255).astype(np.float32); m = (rng.random((H, W)) > 0.2).astype(np.float32)
    U, Z = np.meshgrid(np.arange(180, dtype=np.float64), np.arange(150, dtype=np.float64))
    for L in (-0.2, 0.33, 1.2):
        mx = (U * 1.3 + L * 61.7 - 20.1).astype(np.float32); my = (Z * 1.2 - L * 23.9 + 7.3).astype(np.float32)
        ref, refn = cv2.remap(g, mx, my, cv2.INTER_LINEAR), cv2.remap(m, mx, my, cv2.INTER_NEAREST)
        Gp = torch.from_numpy(np.pad(g, 1)).to(dev); Mp = torch.from_numpy(np.pad(m, 1)).to(dev); X = torch.from_numpy(mx).to(dev); Y = torch.from_numpy(my).to(dev)
        x0, y0 = torch.floor(X), torch.floor(Y); ax, ay = X - x0, Y - y0
        xi, yi = (x0.long() + 1).clamp(0, W + 1), (y0.long() + 1).clamp(0, H + 1); xi1, yi1 = (x0.long() + 2).clamp(0, W + 1), (y0.long() + 2).clamp(0, H + 1)
        a_ = OW._fma(ax, Gp[yi, xi1] - Gp[yi, xi], Gp[yi, xi]); b_ = OW._fma(ax, Gp[yi1, xi1] - Gp[yi1, xi], Gp[yi1, xi])
        v = OW._fma(ay, b_ - a_, a_).cpu().numpy()
        vn = Mp[(torch.round(Y).long() + 1).clamp(0, H + 1), (torch.round(X).long() + 1).clamp(0, W + 1)].cpu().numpy()
        if not np.array_equal(v, ref): fehler.append(f"remap linear L {L}: {np.mean(v != ref) * 100:.3f} % ungleich")
        if not np.array_equal(vn, refn): fehler.append(f"remap nearest L {L}: {np.mean(vn != refn) * 100:.3f} % ungleich")
    # Szene: Wand 3 x 3 m, 1 cm, Nische u 1..2, z 1..2 um 0,40 m zurueck; 5 Kameras
    zl = 0.01; n_ = 300; r = dict(zelle=zl, u0=0.0, z1=3.0, nu=n_, nz=n_); F = dict(raster=r, o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0])
    T = cv2.GaussianBlur((rng.random((n_ + 200, n_ + 200)) * 255).astype(np.float32), (0, 0), 1.5)
    uu = r["u0"] + (np.arange(n_) + 0.5) * zl; zz = r["z1"] - (np.arange(n_) + 0.5) * zl; UU, ZZ = np.meshgrid(uu, zz)
    nische = (UU > 1.0) & (UU < 2.0) & (ZZ > 1.0) & (ZZ < 2.0); Lw = np.where(nische, 0.40, 0.0)
    Pm = np.array([1.5, 0.0, 1.5]); C = {}
    with tempfile.TemporaryDirectory() as td:
        for k, (dx, dz) in enumerate([(-4, -1), (-2, 2), (0, 0), (2, -2), (4, 1)]):
            c = Pm + np.array([dx, 10.0, dz]); C[f"f{k}"] = c; v_ = c - Pm; ru, rz = v_[0] / v_[1], v_[2] / v_[1]
            mx = ((UU - Lw * ru) - r["u0"]) / zl - 0.5 + 100; my = (r["z1"] - (ZZ - Lw * rz)) / zl - 0.5 + 100
            im = np.clip(cv2.remap(T, mx.astype(np.float32), my.astype(np.float32), cv2.INTER_LINEAR), 1, 255).astype(np.uint8)
            cv2.imwrite(os.path.join(td, f"f{k}.png"), np.dstack([im] * 3))
        Ls = np.arange(-0.2, 1.2 + 1e-9, 0.02); erg = {}
        for gpu in ("0", "1"):
            os.environ["RCPARK_OEFFNUNGEN_GPU"] = gpu; OW._BILDER.clear(); erg[gpu] = OW.tiefe_sweep(F, td, C, (1.0, 2.0, 1.0, 2.0), Ls)
        os.environ.pop("RCPARK_OEFFNUNGEN_GPU", None)
    c_, g_ = erg["0"], erg["1"]
    if c_ is None or g_ is None: fehler.append(f"Sweep ohne Ergebnis (CPU {c_ is None}, GPU {g_ is None})")
    else:
        if abs(c_[0] - 0.40) > 0.021: fehler.append(f"CPU-Tiefe innen {c_[0]:.2f} statt 0,40 (Szene falsch)")
        if (c_[0], c_[1], c_[4]) != (g_[0], g_[1], g_[4]): fehler.append(f"Urteil ungleich CPU {c_[0]:.2f}/{c_[1]:.2f} GPU {g_[0]:.2f}/{g_[1]:.2f}")
        d = max(float(np.nanmax(np.abs(c_[2] - g_[2]))), float(np.nanmax(np.abs(c_[3] - g_[3]))))
        if not d < 1e-5: fehler.append(f"Kurven weichen um {d:.2e} ab (Grenze 1e-5)")
        print(f"Sweep CPU innen {c_[0]:+.2f} Ring {c_[1]:+.2f} | GPU {g_[0]:+.2f} {g_[1]:+.2f} | Kurven max |d| {d:.1e}")
    for f in fehler: print("ROT:", f)
    print("test_oeffnungen_gpu:", "GRUEN" if not fehler else f"{len(fehler)} Fehler")
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
