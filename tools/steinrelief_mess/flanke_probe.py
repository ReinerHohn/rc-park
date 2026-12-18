"""Probe: Reliefplatte einer Steindatei als Schichtkontur (kontur_tol) gegen Zellraster (kontur=False) - Dreiecke, Zeit, Neigungsverteilung auf Steinzellen
(Strahlen 1 cm, wie form_mass). Aufruf: flanke_probe.py <tools-ordner> <relief.npz> <u0> <u1> <z0> <z1> <variante> ... (variante: k0.02 | k0.01 | raster)"""
import sys, time, numpy as np, trimesh
sys.path.insert(0, sys.argv[1]); import relief_einsatz as RE
from scipy import ndimage as ndi
f = sys.argv[2]; u0z, u1z, z0z, z1z = (float(x) for x in sys.argv[3:7]); Z = np.load(f)
a = Z["a"][:2]; t = Z["t"][:2]; n = Z["n"][:2]; pxr = float(Z["px"]); H, W = Z["rel"].shape; P = 0.01
uu = np.arange(u0z, u1z, P) + P / 2; zz = np.arange(z1z, z0z, -P) - P / 2; U, ZZ = np.meshgrid(uu, zz)
jr = np.clip(((U - float(Z["u0"])) / pxr).astype(int), 0, W - 1); ir = np.clip((H - 1 - (ZZ - float(Z["z0"])) / pxr).astype(int), 0, H - 1); sid = Z["stein_id"][ir, jr]
O = np.c_[a[0] + U.ravel() * t[0] + 3 * n[0], a[1] + U.ravel() * t[1] + 3 * n[1], ZZ.ravel()]; D = np.tile(np.r_[-n, 0.0], (O.shape[0], 1))
for v in sys.argv[7:]:
    kw = dict(tiefe=0.3, stein_max=(-0.10, 0.15, 0.03))
    if v == "raster": kw["kontur"] = False
    else: kw["kontur_tol"] = float(v[1:])
    t0 = time.time(); m = RE.koerper(f, **kw); dt = time.time() - t0
    me = m.to_mesh(); tm = trimesh.Trimesh(me.vert_properties[:, :3], me.tri_verts, process=False)
    loc, ri, _ = tm.ray.intersects_location(O, D, multiple_hits=False); w = np.full(O.shape[0], np.nan); w[ri] = 3 - np.linalg.norm(loc - O[ri], axis=1); w = w.reshape(U.shape)
    ok = np.isfinite(w); wf = np.where(ok, w, np.nanmedian(w)); gy, gx = np.gradient(wf, P); ng = np.degrees(np.arctan(np.hypot(gx, gy)))
    st = (sid > 0) & ok; rand = st & ~ndi.binary_erosion(sid > 0, np.ones((7, 7))); kern = st & ndi.binary_erosion(sid > 0, np.ones((7, 7)))
    print(f"{v:7s} {dt:5.1f} s, Dreiecke {m.num_tri():8d} | Rand-Neigung median {np.median(ng[rand]):4.1f} Grad | Kern flach<2 {np.mean(ng[kern] < 2):.2f} | Neigung>10 {np.mean(ng[st] > 10):.2f} | Stufen>3mm je m {np.mean(np.abs(np.diff(wf, axis=1))[st[:, 1:]] > 0.003) * 100:.0f}")
