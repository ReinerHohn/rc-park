"""Variantenprobe 16.12. Schritt 1: Hoehenfelder h(u,z) entlang der Wandnormalen w00 fuer Kette 161602, V3 (ICP in Kettenrahmen), OpenMVS-Netz V3.
Nur CPU (Flaechenabtastung + Maximum je Zelle = vorderste Flaeche). Ausgabe hoehen.npz."""
import sys, json, numpy as np, trimesh
import os
class FK:
    @staticmethod
    def stl_laden(p, massstab):   # wie tools/fotokanten_tor.stl_laden (Binaer-STL)
        with open(p, "rb") as fh:
            fh.seek(80); nn = int(np.frombuffer(fh.read(4), np.uint32)[0])
        assert os.path.getsize(p) == 84 + 50 * nn
        dt = np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])
        T = np.fromfile(p, dtype=dt, offset=84, count=nn)["v"].astype(np.float64).reshape(-1, 3) * massstab
        return trimesh.Trimesh(vertices=T, faces=np.arange(len(T), dtype=np.int64).reshape(-1, 3), process=False, validate=False)
RUN = "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261216_161602/repo"
AUS = "/media/oem/rcdaten/tmp/variantenprobe_1216"
W0 = np.load(RUN + "/modelle/schwabentor-1122/relief/w00_misch.npz")
a, t, n = W0["a"], W0["t"], W0["n"]
PX = 0.01; U0, U1, Z0, Z1 = 0.0, 7.7, 0.0, 12.0; DV, DH = -1.0, 0.6   # Tiefe relativ zur Ebene durch a: -1 m (hinten) .. +0,6 m (vorn)
NU, NZ = int(round((U1 - U0) / PX)), int(round((Z1 - Z0) / PX))
M_ICP = np.load("/media/oem/rcdaten/tmp/abweichung_v3_1211/skripte/icp_v3_roh.npy")


def wandkoord(P):
    d = P[:, :2] - a
    return d @ t, P[:, 2], d @ n


def feld(mesh, name, dicht=0.004):
    T = mesh.triangles; u, z, d = wandkoord(T.reshape(-1, 3)); u = u.reshape(-1, 3); z = z.reshape(-1, 3); d = d.reshape(-1, 3)
    m = (u.max(1) > U0 - .05) & (u.min(1) < U1 + .05) & (z.max(1) > Z0 - .05) & (z.min(1) < Z1 + .05) & (d.max(1) > DV) & (d.min(1) < DH)
    sub = trimesh.Trimesh(vertices=T[m].reshape(-1, 3), faces=np.arange(m.sum() * 3).reshape(-1, 3), process=False)
    nfl = int(sub.area / dicht ** 2)
    print(name, "Dreiecke im Kasten", int(m.sum()), "Flaeche %.1f m2" % sub.area, "Punkte", nfl, flush=True)
    H = np.full((NZ, NU), -np.inf, np.float32)
    for k in range(0, nfl, 4_000_000):
        P, _ = trimesh.sample.sample_surface(sub, min(4_000_000, nfl - k), seed=k)
        pu, pz, pd = wandkoord(P)
        iu = np.floor((pu - U0) / PX).astype(int); iz = np.floor((pz - Z0) / PX).astype(int)
        ok = (iu >= 0) & (iu < NU) & (iz >= 0) & (iz < NZ) & (pd > DV) & (pd < DH)
        np.maximum.at(H, (iz[ok], iu[ok]), pd[ok].astype(np.float32))
    H[~np.isfinite(H)] = np.nan
    print(name, "leer %.3f" % np.isnan(H).mean(), "Median d %.3f" % np.nanmedian(H), flush=True)
    return H


A = feld(FK.stl_laden(RUN + "/modelle/stl/schwabentor-1122_1-87.stl", 0.087), "kette")
v3 = FK.stl_laden("/home/oem/git/rc-park/modelle/stl/schwab_v3_1-87.stl", 0.087); v3.apply_transform(M_ICP)
C = feld(v3, "v3"); del v3
z = np.load("/media/oem/scan/rc-park_daten/schwab_v3/openmvs/mesh_modell_ausschnitt.npz")
net = trimesh.Trimesh(vertices=z["V"].astype(np.float64), faces=z["F"], process=False); net.apply_transform(M_ICP)
M = feld(net, "openmvs")
np.savez_compressed(AUS + "/hoehen.npz", A=A, C=C, M=M, a=a, t=t, n=n, px=PX, u0=U0, z0=Z0, icp=M_ICP)
