"""Tiefenprofil senkrecht (Strahlen 10 cm) an Wand w bei u-Liste, z z0..z1, mehrere STL; plus stein_id/putz/rel aus <w>_mono_q_kb_kg.npz und putz aus <w>_glatt.npz.
Aufruf: spalte.py <relief-ordner> <wand> <u,u,...> <z0> <z1> <stl> [<stl> ...]"""
import sys, numpy as np, trimesh
R, w, us, z0, z1 = sys.argv[1], sys.argv[2], [float(x) for x in sys.argv[3].split(",")], float(sys.argv[4]), float(sys.argv[5])
Q = np.load(f"{R}/{w}_mono_q_kb_kg.npz"); G = np.load(f"{R}/{w}_glatt.npz")
def zelle(Z, u, z):
    H, W = Z["rel"].shape; px = float(Z["px"]); j = int((u - float(Z["u0"])) / px); i = int(H - 1 - (z - float(Z["z0"])) / px)
    return (i, j) if 0 <= i < H and 0 <= j < W else None
a = G["a"][:2]; t = G["t"][:2]; n = G["n"][:2]
ms = [(s.split("/")[-1][:-4], trimesh.load(s)) for s in sys.argv[6:]]
for _, m in ms: m.apply_scale(0.087)
zs = np.arange(z0, z1 + 1e-9, 0.1)
for u in us:
    print(f"u={u}  z | stein putzQ putzG relQcm | " + " ".join(f"{nm[:10]:>10}" for nm, _ in ms))
    O = np.array([[a[0] + u * t[0] + 3 * n[0], a[1] + u * t[1] + 3 * n[1], z] for z in zs]); D = np.tile(np.r_[-n, 0.0], (len(zs), 1))
    cols = []
    for _, m in ms:
        loc, ri, _ = m.ray.intersects_location(O, D, multiple_hits=False); v = np.full(len(zs), np.nan); v[ri] = 3 - np.linalg.norm(loc - O[ri], axis=1); cols.append(v)
    for k, z in enumerate(zs):
        cq = zelle(Q, u, z); cg = zelle(G, u, z)
        sid = int(Q["stein_id"][cq]) if cq and "stein_id" in Q.files else -1
        pq = int(Q["putz"][cq]) if cq and "putz" in Q.files else -1; pg = int(G["putz"][cg]) if cg and "putz" in G.files else -1
        rq = float(Q["rel"][cq]) * 100 if cq else np.nan
        print(f"  {z:5.1f} | {sid:5d} {pq:3d} {pg:3d} {rq:6.1f} | " + " ".join(f"{c[k]*100:10.1f}" for c in cols))
