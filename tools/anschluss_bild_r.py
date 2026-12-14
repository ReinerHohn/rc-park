#!/usr/bin/env python3
"""anschluss_bild_r.py ALT.json NEU.json --marken fotomarken.json --mp messprotokoll --fotos FOTODIR --aus bild.jpg [--ecke R]
Foto-Rueckprojektion der Dachkante (Traufkante + Ecke) an einer Ecke, ALT (mit Projektion) links, NEU (ohne) rechts, gleicher Ausschnitt; Dachkante gruen, Codex-Marke rot (nur Tor).
Verwandt: tools/anschluss_ecken_messen.py, tools/anschlussdach_ecken.py (kanten_3d), Doku/projekt/pipeline/anschluss_ohne_projektion_1214/README.md. venv-seg-Python (-I)."""
import sys, os, json, argparse
import numpy as np, cv2
H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)
import anschlussdach_ecken as AE, anschlussdach_mass as AM, fassade_ein_foto as FE

ap = argparse.ArgumentParser(); ap.add_argument("alt"); ap.add_argument("neu"); ap.add_argument("--marken", required=True); ap.add_argument("--mp", required=True)
ap.add_argument("--fotos", required=True); ap.add_argument("--aus", required=True); ap.add_argument("--ecke", default="R"); ap.add_argument("--n", type=int, default=2); a = ap.parse_args()
Ea, En = (json.load(open(p))["daecher"][0] for p in (a.alt, a.neu)); M = json.load(open(a.marken))["punkte"][a.ecke]; zeilen = []
for c in M["kameras"]:
    if len(zeilen) >= a.n: break
    img = cv2.imread(os.path.join(a.fotos, c["foto"] + ".jpg")); K = FE.kamera(os.path.join(a.mp, f"K-{c['foto']}.json"))
    if img is None or K is None: continue
    pr = AM.projektion(K)[2]; mx, my = c["markiert_px"]; r = 170; x0, y0 = int(max(mx - r, 0)), int(max(my - r, 0)); x1, y1 = int(min(mx + r, img.shape[1])), int(min(my + r, img.shape[0]))
    pan = []
    for titel, E in (("ALT: mit Projektion auf die Modellwand", Ea), ("NEU: triangulierte Tiefe (ohne Projektion)", En)):
        o = img[y0:y1, x0:x1].copy(); kt = AE.kanten_3d(E)
        for kn in ("traufe_" + a.ecke,):
            A, B = kt[kn]; u, v, _ = pr(np.array([A, B])); cv2.line(o, (int(u[0] - x0), int(v[0] - y0)), (int(u[1] - x0), int(v[1] - y0)), (0, 255, 0), 2, cv2.LINE_AA)
        u, v, _ = pr(np.array([E["punkte"][a.ecke]])); cv2.circle(o, (int(u[0] - x0), int(v[0] - y0)), 6, (0, 255, 0), 2)
        cv2.drawMarker(o, (int(mx - x0), int(my - y0)), (0, 0, 255), cv2.MARKER_CROSS, 24, 2)
        px = float(np.hypot(u[0] - mx, v[0] - my)); o = cv2.resize(o, None, fx=1.5, fy=1.5)
        cv2.rectangle(o, (0, 0), (o.shape[1], 62), (0, 0, 0), -1); cv2.putText(o, titel, (6, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (255, 255, 255), 2)
        cv2.putText(o, f"Ecke {a.ecke}: {px:.1f} px zur Marke (rot)  Dachkante gruen", (6, 52), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2); pan.append(o)
    zeilen.append(np.hstack(pan))
w = max(z.shape[1] for z in zeilen); zeilen = [cv2.copyMakeBorder(z, 0, 0, 0, w - z.shape[1], cv2.BORDER_CONSTANT) for z in zeilen]
out = np.vstack(zeilen); s = min(1.0, 1500.0 / out.shape[1]); out = cv2.resize(out, None, fx=s, fy=s) if s < 1 else out
q = 85
while True:
    cv2.imwrite(a.aus, out, [cv2.IMWRITE_JPEG_QUALITY, q])
    if os.path.getsize(a.aus) < 480000 or q <= 40: break
    q -= 10
print(a.aus, os.path.getsize(a.aus), "Bytes, Qualitaet", q)
