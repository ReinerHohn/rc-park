"""Waagrechte Strahllinie 1 cm an Wand (Ebene aus npz) bei z, u0..u1: Tiefe je STL, Anteil exakt flacher Schritte (|dz| < 0,3 mm) und Lauflaengen flacher Strecken.
Aufruf: linie.py <relief.npz> <z> <u0> <u1> <stl> [<stl> ...]"""
import sys, numpy as np, trimesh
Z = np.load(sys.argv[1]); z, u0, u1 = (float(x) for x in sys.argv[2:5]); a = Z["a"][:2]; t = Z["t"][:2]; n = Z["n"][:2]
u = np.arange(u0, u1, 0.01); O = np.c_[a[0] + u * t[0] + 3 * n[0], a[1] + u * t[1] + 3 * n[1], np.full(len(u), z)]; D = np.tile(np.r_[-n, 0.0], (len(u), 1))
for p in sys.argv[5:]:
    m = trimesh.load(p); m.apply_scale(0.087); loc, ri, _ = m.ray.intersects_location(O, D, multiple_hits=False)
    v = np.full(len(u), np.nan); v[ri] = 3 - np.linalg.norm(loc - O[ri], axis=1); d = np.abs(np.diff(v))
    fl = d < 0.0003; runs = np.diff(np.flatnonzero(np.diff(np.r_[0, fl.astype(int), 0]))) [::2]
    print(f"{p.split('/')[-1][:14]:14s} flach {fl.mean():.2f}, laengste flache Strecken cm {sorted(runs)[-5:]}, Tiefe P5/50/95 cm {np.round(np.nanpercentile(v,[5,50,95])*100,1)}")
    print("   ", " ".join(f"{x*100:.1f}" for x in v[:80:2]))
