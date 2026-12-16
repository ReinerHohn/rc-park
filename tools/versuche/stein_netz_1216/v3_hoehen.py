"""P-S 16.12.2026 Steinflaechen-Netz: Hoehenfeld des Handmodells V3 im 2-cm-Raster einer Kettenwand (relief/<w>_misch.npz der Kette 161602).
V3-STL (1:87) per Aehnlichkeits-ICP der Variantenprobe (abweichung_v3_1211/skripte/icp_v3_roh.npy) in den Kettenrahmen, Flaechenabtastung,
je Zelle die vorderste Flaeche entlang der Wandnormalen (wie tools/versuche/variantenprobe_1216 vp1). Nur CPU, je Wand < 2 min, < 1,5 GB.
Aufruf: tools/py tools/versuche/stein_netz_1216/v3_hoehen.py w00 3 9 [w05 0 6 ...]  -> /media/oem/rcdaten/tmp/stein_netz_1216/<w>_v3_z<z0>-<z1>.npy"""
import sys, os, numpy as np, trimesh
RUN = "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261216_161602/repo/modelle/schwabentor-1122/relief"
AUS = "/media/oem/rcdaten/tmp/stein_netz_1216"
V3 = "/home/oem/git/rc-park/modelle/stl/schwab_v3_1-87.stl"
M_ICP = np.load("/media/oem/rcdaten/tmp/abweichung_v3_1211/skripte/icp_v3_roh.npy")
DV, DH = -1.0, 0.8                      # Tiefe relativ zur Ebene durch a (m), vorderste Flaeche in diesem Band


def stl_laden(p, massstab=0.087):
    with open(p, "rb") as fh:
        fh.seek(80); nn = int(np.frombuffer(fh.read(4), np.uint32)[0])
    dt = np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
    return np.fromfile(p, dtype=dt, offset=84, count=nn)["v"].astype(np.float64).reshape(-1, 3) * massstab


def feld(T, Z, z0_, z1_, dicht=0.004):
    a, t, n = np.asarray(Z["a"], float)[:2], np.asarray(Z["t"], float)[:2], np.asarray(Z["n"], float)[:2]
    H, W = Z["rel"].shape; px = float(Z["px"]); u0 = float(Z["u0"]); zb = float(Z["z0"])
    d = T[:, :2] - a; u = (d @ t).reshape(-1, 3); z = T[:, 2].reshape(-1, 3); w = (d @ n).reshape(-1, 3)
    m = (u.max(1) > u0 - .05) & (u.min(1) < u0 + W * px + .05) & (z.max(1) > z0_ - .05) & (z.min(1) < z1_ + .05) & (w.max(1) > DV) & (w.min(1) < DH)
    sub = trimesh.Trimesh(vertices=T.reshape(-1, 3, 3)[m].reshape(-1, 3), faces=np.arange(m.sum() * 3).reshape(-1, 3), process=False)
    nfl = int(sub.area / dicht ** 2); Hf = np.full((H, W), -np.inf, np.float32)
    for k in range(0, nfl, 3_000_000):
        P, _ = trimesh.sample.sample_surface(sub, min(3_000_000, nfl - k), seed=k)
        dd = P[:, :2] - a; pu = dd @ t; pz = P[:, 2]; pw = dd @ n
        j = np.floor((pu - u0) / px).astype(int); i = (H - 1 - np.floor((pz - zb) / px)).astype(int)
        ok = (j >= 0) & (j < W) & (i >= 0) & (i < H) & (pw > DV) & (pw < DH) & (pz >= z0_ - 0.05) & (pz <= z1_ + 0.05)
        np.maximum.at(Hf, (i[ok], j[ok]), pw[ok].astype(np.float32))
    Hf[~np.isfinite(Hf)] = np.nan
    return Hf, int(m.sum())


if __name__ == "__main__":
    T = stl_laden(V3); T = (np.c_[T, np.ones(len(T))] @ M_ICP.T)[:, :3]
    a_ = sys.argv[1:]
    for k in range(0, len(a_), 3):
        w, z0_, z1_ = a_[k], float(a_[k + 1]), float(a_[k + 2]); Z = np.load(f"{RUN}/{w}_misch.npz")
        Hf, nd = feld(T, Z, z0_, z1_); np.save(f"{AUS}/{w}_v3_z{z0_:g}-{z1_:g}.npy", Hf)
        print(w, "Dreiecke", nd, "leer im Fenster %.3f" % np.isnan(Hf[int(Hf.shape[0] - 1 - z1_ / float(Z['px'])):int(Hf.shape[0] - 1 - z0_ / float(Z['px']))]).mean(), flush=True)
