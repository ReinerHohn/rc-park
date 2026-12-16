"""Schritt 2: Fassadenfoto w00 (u 0-7,7, z 0-12 m, 1 cm) aus SfM-Fotos: Wandzelle (Tiefe = Kette A) in die besten frontalen Fotos projizieren,
je Zelle Median der Farben (Mehrfoto wie tools/fassade_fein.py, ohne dessen Verdeckungsmaske; ANNAHME: Verdecker werden vom Median unterdrueckt)."""
import json, os, numpy as np, cv2
RUN = "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261216_161602"
AUS = "/media/oem/rcdaten/tmp/variantenprobe_1216"
H = np.load(AUS + "/hoehen.npz"); a, t, n = H["a"], H["t"], H["n"]; px = float(H["px"])
A = H["A"]; A = np.where(np.isnan(A), np.nanmedian(A), A)
NZ, NU = A.shape
U = (np.arange(NU) + 0.5) * px; Z = (np.arange(NZ) + 0.5) * px; UU, ZZ = np.meshgrid(U, Z)
X = a[0] + UU * t[0] + A * n[0]; Y = a[1] + UU * t[1] + A * n[1]
K = json.load(open(RUN + "/daten/kanten/kam.json"))
Pc = np.array([a[0] + 3.85 * t[0], a[1] + 3.85 * t[1], 6.0]); nn = np.array([n[0], n[1], 0])
kand = []
for f, c in K.items():
    if not os.path.exists(RUN + "/repo/daten/schwabentor-1122/fotos/" + f): continue
    C = np.array(c["C"]); v = C - Pc; d = np.linalg.norm(v); cs = v @ nn / d
    if cs < 0.75 or d > 30: continue
    kand.append((cs * c["f"] / d, f))      # Aufloesung auf der Wand x Frontalitaet
kand.sort(reverse=True)
print("Kandidaten", len(kand))
stapel, namen = [], []
for _, f in kand[:40]:
    c = K[f]; R = np.array(c["Rn"]); tt = np.array(c["tn"]); fl = c["f"]; k1 = c["params"][3]
    Xc = R[0, 0] * X + R[0, 1] * Y + R[0, 2] * ZZ + tt[0]; Yc = R[1, 0] * X + R[1, 1] * Y + R[1, 2] * ZZ + tt[1]; Zc = R[2, 0] * X + R[2, 1] * Y + R[2, 2] * ZZ + tt[2]
    x = Xc / np.maximum(Zc, .3); y = Yc / np.maximum(Zc, .3); q = 1 + k1 * (x * x + y * y)
    im = cv2.imread(RUN + "/repo/daten/schwabentor-1122/fotos/" + f); sj = im.shape[1] / float(c["W"])
    mx = ((fl * x * q + c["cx"]) * sj).astype(np.float32); my = ((fl * y * q + c["cy"]) * sj).astype(np.float32)
    drin = (Zc > .3) & (mx >= 0) & (my >= 0) & (mx < im.shape[1] - 1) & (my < im.shape[0] - 1)
    if drin.mean() < 0.5: continue
    b = cv2.remap(im, mx, my, cv2.INTER_LINEAR).astype(np.float32); b[~drin] = np.nan
    stapel.append(b); namen.append(f)
    if len(stapel) >= 9: break
print("Fotos", namen)
S = np.stack(stapel)
# Helligkeit je Foto an den Median angleichen (Belichtung), dann Median
g = np.nanmedian(S.reshape(len(S), -1, 3), axis=1); gm = np.median(g, 0); S = S * (gm / g)[:, None, None, :]
O = np.nanmedian(S, 0); O = np.nan_to_num(O, nan=0).clip(0, 255).astype(np.uint8)[::-1]
cv2.imwrite(AUS + "/foto_w00_z0-12.jpg", O); json.dump(namen, open(AUS + "/foto_w00_quellen.json", "w"))
# bestes Einzelfoto (frontal) ebenfalls entzerrt, fuer die Fugen-Stichprobe
cv2.imwrite(AUS + "/foto_w00_einzel.jpg", np.nan_to_num(stapel[0], nan=0).clip(0, 255).astype(np.uint8)[::-1])
