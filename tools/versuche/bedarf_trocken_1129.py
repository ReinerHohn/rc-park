"""Trockenprobe Bedarfswahl auf den echten 1338 Kameras der Kette 1129b (nur Geometrie/Listen, CPU)."""
import sys, os, json, time, numpy as np, trimesh
sys.path.insert(0, sys.argv[1] + "/tools")
import kantenstufe as KS, bedarf_kamerawahl as BK, foto_nutzung_bilanz as FN
t0 = time.time()
KD = "/media/oem/scan/rc-park_daten/schwabentor-1122/kanten"; OD = "/home/oem/git/rc-park/modelle/schwabentor-1122"
K = json.load(open(KD + "/kam.json")); S = trimesh.load(KD + "/messkoerper.stl"); S.apply_scale(0.087)
V = np.asarray(S.sample(4000, seed=0)); grund = {}; alt, sek = KS.waehlen(K, V, 80, grund)
lk, _ = BK.luecken_laden(OD); vorn = 2.0
Cs = np.array([k["C"] for k in K.values()]); slo, shi = S.bounds
belegt = BK.wolke_belegt(OD + "/sfm/punkte_modell_schwabentor-1122.npy", slo - vorn - BK.DMAX_SWEEP, shi + vorn + BK.DMAX_SWEEP)
t1 = time.time()
B = BK.waehlen(K, S, alt, lk, belegt, rest=vorn + BK.WOLKE_VOXEL, quellen=BK.quellen_laden(json.load(open(OD + "/objekt.json"))))
t2 = time.time()
neu = alt + [f for f in B["neu"] if f not in alt]
print(f"Zeit: Wolke {t1 - t0:.0f} s, Bedarfswahl {t2 - t1:.0f} s; global {len(alt)} -> gesamt {len(neu)} (+{len(B['neu'])}), Refs Bedarf {len(B['refs'])}, fern_m {B['fern_m']}, {B['verdeckung']}")
for z in B["zonen"]:
    print(f"  {z['zone']:14s} frei sehend {z['kandidaten']:4d} (bis 90 m {z['kandidaten_bis_dmax']}), global gewaehlt sehend {z['global_gewaehlt_sehend']:3d}, neu {z['neu']}, Serien {z['serienbilder_uebersprungen']}, {z['grund']}")
st = BK.stamm
ORD = {"voll": "/media/oem/rcdaten/rc-park_daten_neu/zusatz_20261126_voll/lg", "hybrid": "/media/oem/rcdaten/rc-park_daten_neu/zusatz_20261128_hybrid/lg", "pod": "/media/oem/rcdaten/rc-park_daten_neu/zusatz_20261129_pod/lg"}
for h, o in ORD.items():
    reg = {st(n) for n, v in json.load(open(o + "/registrierung.json"))["bilder"].items() if v.get("status") == "registriert"}
    print(f"  {h}: registriert {len(reg)}, gewaehlt vorher {sum(st(f) in reg for f in alt)}, nachher {sum(st(f) in reg for f in neu)}")
# je Wand gewaehlt (frei sehend >= MIN_SICHT) vorher/nachher
for z in B["zonen"]:
    zn = z["zone"]; a_ = sum(B["sicht"].get(f, {}).get(zn, 0) >= BK.MIN_SICHT for f in alt); n_ = sum(B["sicht"].get(f, {}).get(zn, 0) >= BK.MIN_SICHT for f in neu)
    print(f"  Zone {zn}: gewaehlte Kameras mit freier Sicht vorher {a_}, nachher {n_}")
# Abdeckungs-Schaetzung f02-Luecke: Anteil Zonenproben, die >= 3 gewaehlte Kameras frei sehen
Z = [z for z in BK.zonen_bauen(S, lk)]
for z in Z:
    if not z["luecke"] and z["seite"] != "-y": continue
    def abd(sel):
        n = np.zeros(len(z["P"]), int)
        for f in sel:
            k = K[f]; R = np.asarray(k["Rn"]); t = np.asarray(k["tn"]); C = np.asarray(k["C"]); X = z["P"] @ R.T + t; zz = X[:, 2]
            u = k["f"] * X[:, 0] / np.maximum(zz, 0.3) + k["cx"]; v = k["f"] * X[:, 1] / np.maximum(zz, 0.3) + k["cy"]
            D = C - z["P"]; ce = np.einsum("ij,ij->i", D / np.linalg.norm(D, axis=1)[:, None], z["N"])
            im = (zz > 0.5) & (u >= 0) & (u < k["W"]) & (v >= 0) & (v < k["H"]) & (ce > np.cos(np.radians(BK.MAX_EINFALL)))
            if im.any(): ver = belegt.verdeckt(C, z["P"][im], vorn + BK.WOLKE_VOXEL); ii = np.where(im)[0][~ver]; n[ii] += 1
        return float((n >= 3).mean())
    print(f"  Abdeckung {z['name']} (Anteil Proben, die >= 3 GEWAEHLTE Kameras frei sehen): vorher {abd(alt):.3f}, nachher {abd(neu):.3f}, mit ALLEN 1338 {abd(list(K)):.3f}")
# Luecken-Tor
d = "/tmp/claude-29999/-home-oem-git-rc-park/68998d5b-9f08-4fb5-a172-4b555ebc92ac/scratchpad/trocken_kd"; os.makedirs(d, exist_ok=True)
json.dump(dict(B, grund_global=grund), open(d + "/kam_bedarf.json", "w"))
obj = json.load(open(OD + "/objekt.json")); A = json.load(open(KD + "/zusatz/ausrichtung_mit_zusatz.json"))
for nm, sel in (("vorher", alt), ("nachher", neu)):
    json.dump({f: {} for f in sel}, open(d + "/kam_wahl.json", "w")); b, rc = FN.bilanz(obj, A, d)
    print(f"  foto_nutzung {nm}: rc {rc}; " + " | ".join(x[:260] for x in b["fehler"]) + " || Luecken: " + "; ".join(f"{os.path.basename(os.path.dirname(l['ordner']))} sieht {l['sehen_frei']} gewaehlt {l['gewaehlt']} vertreten {l['vertreten']}" for l in b.get("luecken", [])))
pod = sorted(f for f in B["neu"] if "20261129" in f); print("  neu gewaehlte Pod-Fotos:", pod)
json.dump(dict(alt=alt, neu=neu, zonen=B["zonen"]), open(d + "/trocken_ergebnis.json", "w"), indent=1)
