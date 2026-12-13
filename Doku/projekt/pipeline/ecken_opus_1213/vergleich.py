#!/usr/bin/env python3
"""Vergleich (NACH eigenem Commit): eigene Triangulation gegen Handmarken (px je Markenfoto, 3D m). Aufruf: vergleich.py handmarken.json klicks_opus.json"""
import sys, os, glob, json, math, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import opus_ecken as O  # noqa: E402
H = json.load(open(sys.argv[1]))["punkte"]; E = O.tri(sys.argv[2]); aus = {}
for p in "BLR":
    X = np.array(E[p]["punkt"]); h = H[p]; T = np.array(h["trianguliert_m"]); r = dict(opus_m=E[p]["punkt"], hand_m=[round(v, 3) for v in T], abstand_3d_m=round(float(np.linalg.norm(X - T)), 3), px={})
    if h.get("automatisch_m"): r["peilung_m"] = h["automatisch_m"]; r["abstand_peilung_3d_m"] = round(float(np.linalg.norm(X - np.array(h["automatisch_m"]))), 3)
    for k in h["kameras"]:
        n = k["foto"]; kf = sorted(glob.glob(os.path.join(O.MP, "K-" + glob.escape(n) + ".json")) + glob.glob(os.path.join(O.MP, "K-*" + glob.escape(n) + ".json")))
        if not kf: r["px"][n] = None; continue
        K = O.FE.kamera(kf[0]); u, v, _ = O.proj(K, X); r["px"][n] = round(math.hypot(u[0] - k["markiert_px"][0], v[0] - k["markiert_px"][1]), 1)
    w = [v for v in r["px"].values() if v is not None]; r["px_median"] = round(float(np.median(w)), 1) if w else None
    aus[p] = r; print(p, json.dumps(r))
json.dump(aus, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "vergleich.json"), "w"), indent=1)
