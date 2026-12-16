"""P-S 16.12.2026 w05 oben (z > 10 m): Wandbild-Quaderkarte (Mehrfoto, putz_wandbild.glatt_karte) gegen Fotostein-Relief (steine_aus_foto 5c, nur_in = rel > niveau + 1 cm,
fassaden_kette Zeile ~615) je 1-m-Band. Zeigt, wo das Quader-Tor des Raster-Schritts Steine wegwirft (weg_zone) und ob Fotorelief und Wandbild uneinig sind.
Nur CPU, < 1 GB. Aufruf: tools/py tools/versuche/quader_lage_1216/oben_uneinig.py [w05]"""
import sys, os, json, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import quader_raster as QR, putz_wandbild as PW
RUN = os.environ.get("RUN", "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261216_161602")
REL = RUN + "/repo/modelle/schwabentor-1122/relief"; FFN = RUN + "/daten/fassade_fein"
w = sys.argv[1] if len(sys.argv) > 1 else "w05"
Z = dict(np.load(f"{REL}/{w}_foto_q.npz", allow_pickle=True)); Z0 = dict(np.load(f"{REL}/{w}_foto.npz", allow_pickle=True)) if os.path.exists(f"{REL}/{w}_foto.npz") else Z
rel = np.asarray(Z0["rel"], float); H, W = rel.shape; px = float(Z["px"]); niv = float(Z0.get("putz_niveau_m", 0.0))
F = QR._fassade(Z, FFN); R = F["raster"]; c = float(R["zelle"]); o = np.asarray(F["o"], float); d = np.asarray(F["d"], float)
a = np.asarray(Z["a"], float)[:2]; t = np.asarray(Z["t"], float)[:2]; uu = float(Z["u0"]) + (np.arange(W) + 0.5) * px; zz = float(Z["z0"]) + (H - 1 - np.arange(H) + 0.5) * px
uf = (a[None, :] + uu[:, None] * t[None, :] - o) @ d
K = PW.glatt_karte(FFN, F["id"]); kq = K["quader"]; kc = float(K["zelle"])
qi = np.clip(((float(R["z1"]) - zz) / kc).astype(int), 0, kq.shape[0] - 1); qj = np.clip(((uf - float(R["u0"])) / kc).astype(int), 0, kq.shape[1] - 1)
wb = kq[np.ix_(qi, qj)]; fr = rel > niv + 0.01; lab = np.asarray(Z["stein_id"]) > 0
out = []
for z in np.arange(10, min(28, zz.max()), 1.0):
    r = (zz >= z) & (zz < z + 1)
    if not r.any(): continue
    A, B, L = wb[r], fr[r], lab[r]
    out.append(dict(z=f"{z:.0f}-{z + 1:.0f}", wandbild_quader=round(float(A.mean()), 2), fotorelief_erhaben=round(float(B.mean()), 2), beide=round(float((A & B).mean()), 2),
                    nur_wandbild=round(float((A & ~B).mean()), 2), steine_gebaut=round(float(L.mean()), 2), rel_median_cm=round(float(np.median(rel[r])) * 100, 1)))
for x in out: print(json.dumps(x))
