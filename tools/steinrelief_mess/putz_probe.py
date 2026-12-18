"""Putz-Gegenprobe: Strahlen auf Putzzellen (Maske 'putz' der _glatt-Datei, sonst Zellen exakt auf dem Putzniveau) gegen vorher/nachher-STL;
geaendert = |Tiefe nachher - vorher| > 2 mm echt (0,02 mm H0). Aufruf: putz_probe.py <relief-ordner> <vorher.stl> <nachher.stl> <wand> ..."""
import sys, os, numpy as np, trimesh
R, A, B = sys.argv[1:4]
ma, mb = trimesh.load(A), trimesh.load(B)
for m in (ma, mb): m.apply_scale(0.087)
for w in sys.argv[4:]:
    f = os.path.join(R, w + "_glatt.npz")
    if not os.path.exists(f): print(w, "keine _glatt-Datei"); continue
    Z = np.load(f); rel = Z["rel"]; H, W = rel.shape; px = float(Z["px"]); a = Z["a"][:2]; t = Z["t"][:2]; n = Z["n"][:2]
    niv = float(Z["putz_niveau_m"]) if "putz_niveau_m" in Z.files else 0.0
    P_ = Z["putz"].astype(bool) if "putz" in Z.files else (np.abs(rel - niv) < 1e-6)
    if "oeffnung" in Z.files: P_ &= ~Z["oeffnung"].astype(bool)
    ii, jj = np.nonzero(P_); rng = np.random.default_rng(0); k = rng.choice(len(ii), min(3000, len(ii)), replace=False) if len(ii) else []
    u = float(Z["u0"]) + (jj[k] + 0.5) * px; z = float(Z["z0"]) + (H - 1 - ii[k] + 0.5) * px
    O = np.c_[a[0] + u * t[0] + 3 * n[0], a[1] + u * t[1] + 3 * n[1], z]; D = np.tile(np.r_[-n, 0.0], (len(u), 1))
    ws = []
    for m in (ma, mb):
        loc, ri, _ = m.ray.intersects_location(O, D, multiple_hits=False); v = np.full(len(u), np.nan); v[ri] = 3 - np.linalg.norm(loc - O[ri], axis=1); ws.append(v)
    d = ws[1] - ws[0]; ok = np.isfinite(d)
    ch = ok & (np.abs(d) > 0.002); print("   z geaendert:", np.round(np.percentile(z[ch], [5, 50, 95]), 1) if ch.any() else "-", " u:", np.round(np.percentile(u[ch], [5, 50, 95]), 1) if ch.any() else "-", " d cm P50/P95:", np.round(np.percentile(np.abs(d[ch]) * 100, [50, 95]), 1) if ch.any() else "-")
    print(f"{w}: Putz {P_.sum() * px * px:.1f} m2, Proben {ok.sum()}, geaendert > 2 mm {int(np.sum(np.abs(d[ok]) > 0.002))} ({np.mean(np.abs(d[ok]) > 0.002) * 100:.2f} %), max {np.nanmax(np.abs(d)) * 100 if ok.any() else 0:.1f} cm")
