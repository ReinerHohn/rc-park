"""Putzstufe an der Steinzonen-Oberkante: je Wand Putzzellen (glatt-Maske) im Band [zk-1, zk) gegen [zk, zk+1), gleiche u-Spalten; Stufe = Median(unten) - Median(oben)
(+ = unterer Putz steht vor dem oberen). zk = Oberkante der q-Datei (z0 + H*px). Aufruf: stufe.py <relief-ordner> <wand,wand> <stl> ..."""
import sys, os, numpy as np, trimesh
R = sys.argv[1]; ws = sys.argv[2].split(","); ms = [(s.split("/")[-1][:-4], trimesh.load(s)) for s in sys.argv[3:]]
for _, m in ms: m.apply_scale(0.087)
for w in ws:
    fq = f"{R}/{w}_mono_q_kb_kg.npz"; fg = f"{R}/{w}_glatt.npz"
    if not (os.path.exists(fq) and os.path.exists(fg)): print(w, "fehlt"); continue
    Q = np.load(fq); G = np.load(fg); Hq = Q["rel"].shape[0]; zk = float(Q["z0"]) + Hq * float(Q["px"])
    rel = G["rel"]; H, W = rel.shape; px = float(G["px"]); a = G["a"][:2]; t = G["t"][:2]; n = G["n"][:2]
    P_ = G["putz"].astype(bool) if "putz" in G.files else np.zeros_like(rel, bool)
    if "oeffnung" in G.files: P_ &= ~G["oeffnung"].astype(bool)
    zc = float(G["z0"]) + (H - 1 - np.arange(H) + 0.5) * px
    lo = (zc >= zk - 0.8) & (zc < zk - 0.1); hi = (zc >= zk + 0.1) & (zc < zk + 0.8)
    sp = P_[lo].any(0) & P_[hi].any(0)          # Spalten mit Putz unter UND ueber der Kante
    out = []
    for nm, m in ms:
        med = []
        for band in (lo, hi):
            ii, jj = np.nonzero(P_ & band[:, None] & sp[None, :])
            if len(ii) == 0: med.append(np.nan); continue
            k = np.random.default_rng(0).choice(len(ii), min(1500, len(ii)), replace=False); u = float(G["u0"]) + (jj[k] + 0.5) * px; z = zc[ii[k]]
            O = np.c_[a[0] + u * t[0] + 3 * n[0], a[1] + u * t[1] + 3 * n[1], z]; D = np.tile(np.r_[-n, 0.0], (len(u), 1))
            loc, ri, _ = m.ray.intersects_location(O, D, multiple_hits=False); v = np.full(len(u), np.nan); v[ri] = 3 - np.linalg.norm(loc - O[ri], axis=1)
            med.append(np.nanmedian(v))
        out.append(f"{nm[:11]} {100 * (med[0] - med[1]):+5.1f}")
    print(f"{w} Kante z {zk:.2f}, Spalten {int(sp.sum())}: Stufe cm  " + " | ".join(out))
