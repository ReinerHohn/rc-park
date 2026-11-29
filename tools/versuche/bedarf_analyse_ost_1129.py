"""Gut-gegen-Schlecht: warum waehlt kantenstufe.waehlen die Ost-/Schlossberg-Fotos nicht? Nur Geometrie/Listen, CPU."""
import sys, os, json, numpy as np, trimesh
sys.path.insert(0, sys.argv[1] + "/tools")
import kantenstufe as KS
KD = "/media/oem/scan/rc-park_daten/schwabentor-1122/kanten"
K = json.load(open(KD + "/kam.json")); WALT = list(json.load(open(KD + "/kam_wahl.json")))
S = trimesh.load(KD + "/messkoerper.stl"); S.apply_scale(0.087)
V = np.asarray(S.sample(4000, seed=0))
wahl, sek = KS.waehlen(K, V, 80)
print("Reproduktion alte Wahl:", len(set(wahl) & set(WALT)), "von", len(WALT), "gleich")
ORD = {"voll": "/media/oem/rcdaten/rc-park_daten_neu/zusatz_20261126_voll/lg", "hybrid": "/media/oem/rcdaten/rc-park_daten_neu/zusatz_20261128_hybrid/lg", "pod": "/media/oem/rcdaten/rc-park_daten_neu/zusatz_20261129_pod/lg"}
st = lambda n: os.path.splitext(os.path.basename(n))[0]
herk = {}
for k, o in ORD.items():
    for n, v in json.load(open(o + "/registrierung.json"))["bilder"].items():
        if v.get("status") == "registriert": herk[st(n)] = k
# alte Bewertung je Kamera nachrechnen (wie waehlen)
mid = V.mean(0); info = {}
for f, k in K.items():
    R = np.array(k["Rn"]); t = np.array(k["tn"]); X = V @ R.T + t; z = X[:, 2]; ok = z > 0.5
    u = k["f"] * X[ok, 0] / z[ok] + k["cx"]; v = k["f"] * X[ok, 1] / z[ok] + k["cy"]
    sicht = float(((u >= 0) & (u < k["W"]) & (v >= 0) & (v < k["H"])).sum()) / len(V); d = float(np.linalg.norm(np.array(k["C"]) - mid))
    az = int((np.degrees(np.arctan2(*(np.array(k["C"])[:2] - mid[:2])[::-1])) % 360) // 30)
    info[f] = dict(sicht=sicht, d=d, az=az * 30, wert=-sicht / max(d, 3) ** 0.5, C=k["C"])
# Rang im Sektor
for a in set(i["az"] for i in info.values()):
    L = sorted([f for f, i in info.items() if i["az"] == a and i["sicht"] >= 0.2 and i["d"] <= 80], key=lambda f: info[f]["wert"])
    for r, f in enumerate(L): info[f]["rang"] = r; info[f]["n_sek"] = len(L)
gew_je_sek = {}
for f in wahl: gew_je_sek[info[f]["az"]] = gew_je_sek.get(info[f]["az"], 0) + 1
print("gewaehlt je Sektor:", dict(sorted(gew_je_sek.items())), "Sektorgroesse:", sek)
# f02 = -y Seite: Probepunkte auf den -y-Flaechen, Zone z 17.72-23.87
n = S.face_normals; sel = np.where((n[:, :2] @ np.array([0, -1.0]) > 0.9) & (abs(n[:, 2]) < 0.3))[0]
sub = S.submesh([sel], append=True); P = np.asarray(sub.sample(800, seed=1)); nrm = np.array([0.0, -1.0, 0.0])
Z = P[(P[:, 2] >= 17.72) & (P[:, 2] <= 23.87)]
print("f02 Probepunkte", len(P), "Zone", len(Z), "z", P[:, 2].min().round(1), P[:, 2].max().round(1))
# Wolke-Veto: Voxel 0,5 m
W = np.load("/home/oem/git/rc-park/modelle/schwabentor-1122/sfm/punkte_modell_schwabentor-1122.npy", mmap_mode="r")
print("Wolke", W.shape)
Wv = np.asarray(W[::4, :3], dtype=np.float32)
q = np.floor(Wv / 0.5).astype(np.int64); q -= q.min(0); dims = q.max(0) + 1
key = (q[:, 0] * dims[1] + q[:, 1]) * dims[2] + q[:, 2]; uk, cnt = np.unique(key, return_counts=True); occ = set(uk[cnt >= 3].tolist())
q0 = np.floor(Wv.min(0) / 0.5).astype(np.int64)
def verdeckt(C, Q, rest=1.0, start=2.0):
    """Anteil Strahlen Kamera->Q, die vor Q (> rest m davor) durch belegte Wolkenvoxel gehen."""
    out = np.zeros(len(Q), bool)
    for i, p in enumerate(Q):
        d = p - C; L = np.linalg.norm(d); s = np.arange(start, L - rest, 0.25)
        if not len(s): continue
        X = C + np.outer(s / L, d); qq = np.floor(X / 0.5).astype(np.int64) - q0
        okk = np.all((qq >= 0) & (qq < dims), 1); kk = (qq[okk, 0] * dims[1] + qq[okk, 1]) * dims[2] + qq[okk, 2]
        out[i] = any(int(x) in occ for x in kk)
    return out
def wandsicht(k, Q):
    R = np.array(k["Rn"]); t = np.array(k["tn"]); C = np.array(k["C"]); X = Q @ R.T + t; z = X[:, 2]
    u = k["f"] * X[:, 0] / np.maximum(z, 0.3) + k["cx"]; v = k["f"] * X[:, 1] / np.maximum(z, 0.3) + k["cy"]
    vor = ((C - Q) @ nrm) > 0.5; dd = (C - Q) / np.linalg.norm(C - Q, axis=1, keepdims=True); ein = np.degrees(np.arccos(np.clip(dd @ nrm, -1, 1)))
    im = (z > 0.5) & (u >= 0) & (u < k["W"]) & (v >= 0) & (v < k["H"]) & vor & (ein < 80)
    return im, ein, z
rows = []
for f, k in sorted(K.items()):
    if herk.get(st(f)) not in ("pod", "hybrid"): continue
    im, ein, z = wandsicht(k, P); imz, einz, zz = wandsicht(k, Z)
    vz = verdeckt(np.array(k["C"]), Z[imz]) if imz.any() and herk[st(f)] == "pod" else np.zeros(0, bool)
    i = info[f]
    rows.append((herk[st(f)], f, round(i["sicht"], 2), round(i["d"], 1), i["az"], i.get("rang", "-"), i.get("n_sek", "-"), f in wahl, round(float(im.mean()), 2), round(float(np.median(ein[im])) if im.any() else -1),
                 round(float(imz.mean()), 2), (round(float(1 - vz.mean()), 2) if len(vz) else None), round(float(np.median(z[im]) / k["f"] * 100), 1) if im.any() else None, [round(c, 1) for c in k["C"]]))
for r in rows:
    if r[0] == "pod": print(*r)
import collections
for h in ("pod", "hybrid"):
    R_ = [r for r in rows if r[0] == h]
    print(h, "n", len(R_), "sicht_ganz<0.2:", sum(r[2] < 0.2 for r in R_), "d>80:", sum(r[3] > 80 for r in R_), "f02-Sicht>=0.1:", sum(r[8] >= 0.1 for r in R_), "Zone-Sicht>=0.1:", sum(r[10] >= 0.1 for r in R_),
          "gewaehlt:", sum(r[7] for r in R_), "Sektoren:", collections.Counter(r[4] for r in R_))
# Gegenprobe: gewaehlte Kameras, die f02 sehen
g = [(f, round(float(wandsicht(K[f], P)[0].mean()), 2), round(float(wandsicht(K[f], Z)[0].mean()), 2)) for f in wahl]
print("alte Wahl, die f02 >= 10 % sehen:", sum(x[1] >= 0.1 for x in g), "; die Zone >= 10 %:", sum(x[2] >= 0.1 for x in g))
print("alle 1338, die f02 >= 10% sehen:", sum(wandsicht(k, P)[0].mean() >= 0.1 for k in K.values()), "; Zone >= 10%:", sum(wandsicht(k, Z)[0].mean() >= 0.1 for k in K.values()))
