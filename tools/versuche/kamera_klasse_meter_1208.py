#!/usr/bin/env python3
"""kamera_klasse_meter_1208.py - Versuch 08.12.2026 (Zweig kamera-zeugen-1208): ist die feste Pixelgrenze der SfM-Klasse (kamera_sfm_guete: gut <= 1 px,
schlecht > 2 px Reprojektions-RMS) fuer hochaufgeloeste/gezoomte Handybilder ungerecht? Je Bild der Handy-Zusatznetze (objekt.json zusatzfotos,
sparse_handy/0): rms_px, mittlere Tiefe der beobachteten Punkte (SfM-Einheiten -> Meter ueber den Massstab Kamerazentren SfM gegen K-Datei),
Pixelgroesse auf der Wand gsd_m = Tiefe / f, Fehler auf der Wand rms_m = rms_px * gsd_m. Klassen vorher (px) und nachher (Grenze in Metern).
NUR VORSCHLAG: aendert weder kamera_sfm_guete noch fotokanten_tor.kameras_waehlen (Codehash = Finder-Version).
Aufruf: tools/py tools/versuche/kamera_klasse_meter_1208.py --objekt <objekt.json> --aus <json>
"""
import sys, os, json, glob, argparse, collections
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import kamera_sfm_guete as KG

GRENZEN_M = (0.005, 0.01, 0.02, 0.03, 0.05)


def ordner_messen(sp, kdir):
    cams, pts, spur, im = KG.lesen(sp); g = KG.guete(sp); out = {}; Cs, Cm = [], []
    for name, (q, t, cid, a) in im.items():
        nr = os.path.splitext(name)[0]; mod, w, h, p = cams[cid]; f = float(p[0])
        ok = a["p"] >= 0; ids = [i for i in a["p"][ok] if i in pts]
        if len(ids) < 5: continue
        R = KG.quat_R(q); X = np.array([pts[i] for i in ids]); z = (X @ R.T + np.array(t))[:, 2]; z = z[z > 0]
        C = -R.T @ np.array(t)
        kp = os.path.join(kdir, f"K-{nr}.json")
        if os.path.exists(kp):
            k = json.load(open(kp)).get("kamera") or {}
            if "rvec" in k:
                import cv2
                Rk, _ = cv2.Rodrigues(np.array(k["rvec"], float)); Cs.append(C); Cm.append(-Rk.T @ np.array(k["t"], float))
        out[nr] = dict(rms_px=(g.get(name) or {}).get("rms_px"), klasse_px=(g.get(name) or {}).get("klasse"), tiefe_sfm=float(np.median(z)) if len(z) else None,
                       f_px=f, breite=int(w), hoehe=int(h), hat_k=os.path.exists(kp))
    Cs, Cm = np.array(Cs), np.array(Cm); rng = np.random.default_rng(0); r = []
    for _ in range(4000):
        i, j = rng.integers(0, len(Cs), 2)
        d = np.linalg.norm(Cs[i] - Cs[j])
        if d > 1e-6 and np.linalg.norm(Cm[i] - Cm[j]) > 0.5: r.append(np.linalg.norm(Cm[i] - Cm[j]) / d)
    s = float(np.median(r)) if r else None
    for v in out.values():
        if s and v["tiefe_sfm"] and v["rms_px"] is not None:
            v["tiefe_m"] = v["tiefe_sfm"] * s; v["gsd_m"] = v["tiefe_m"] / v["f_px"]; v["rms_m"] = v["rms_px"] * v["gsd_m"]
    return out, dict(massstab=s, paare=len(r), streuung=(float(np.percentile(r, 90) / np.percentile(r, 10)) if r else None), k_dateien=len(Cs))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--objekt", required=True); ap.add_argument("--aus", required=True); a = ap.parse_args()
    obj = json.load(open(a.objekt)); kdir = os.path.join(os.path.dirname(os.path.abspath(a.objekt)), "messprotokoll"); alle = {}; meta = {}
    for o in obj.get("zusatzfotos", []):
        sp = os.path.join(o, "sparse_handy", "0")
        if not os.path.isfile(os.path.join(sp, "images.bin")): continue
        r, m = ordner_messen(sp, kdir); meta[o] = m; print(o, m, len(r), flush=True)
        for nr, v in r.items(): alle.setdefault(nr, v)                      # erstes Netz gewinnt (wie kameras_zusatz: je Foto ein Eintrag)
    mit_k = {nr: v for nr, v in alle.items() if v["hat_k"] and v.get("rms_m") is not None}
    vor = collections.Counter(v["klasse_px"] for v in mit_k.values())
    rm = np.array([v["rms_m"] for v in mit_k.values()]); rp = np.array([v["rms_px"] for v in mit_k.values()]); gs = np.array([v["gsd_m"] for v in mit_k.values()])
    zus = dict(kameras_mit_k=len(mit_k), vorher_px=dict(vor), rms_px_p10_50_90=np.percentile(rp, [10, 50, 90]).round(3).tolist(),
               gsd_cm_p10_50_90=(100 * np.percentile(gs, [10, 50, 90])).round(2).tolist(), rms_cm_p10_50_90=(100 * np.percentile(rm, [10, 50, 90])).round(2).tolist(),
               korrelation_rms_px_zu_aufloesung=float(np.corrcoef(rp, 1 / gs)[0, 1]),
               je_grenze={f"{100 * g:.1f}cm": int((rm <= g).sum()) for g in GRENZEN_M})
    print(json.dumps(zus, ensure_ascii=False), flush=True)
    json.dump(dict(meta=meta, zusammen=zus, kameras=alle), open(a.aus, "w"), indent=0, default=float)
    return 0


if __name__ == "__main__":
    sys.exit(main())
