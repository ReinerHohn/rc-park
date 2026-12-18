#!/usr/bin/env python3
"""Kontaktbild Ecke B aus diagnose.json: Gruppe frei (STL-Sicht frei) oder verdeckt (Modell zwischen Kamera und B, aber Kantenschnitt am Kandidaten).
Kreise: blau = 6 Kandidaten (1..6), gelb gross = Hypothesenpunkt der Stufe (Wandfuss, z_B). Aufruf: tools/py .../kontakt.py frei|verdeckt|rang [N] [ausdatei]"""
import sys, os, json
import numpy as np, cv2
HIER = os.path.dirname(os.path.abspath(__file__)); WT = os.path.abspath(os.path.join(HIER, "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(WT, "tools")); sys.path.insert(0, HIER)
import ecken_klickseite as KS, ecken_peilung as EP, fassade_ein_foto as FE
from ecken_klickseite import projiziere
import diagnose as D

modus = sys.argv[1]; N = int(sys.argv[2]) if len(sys.argv) > 2 else 16; aus = sys.argv[3] if len(sys.argv) > 3 else f"/media/oem/rcdaten/tmp/klickseite_1214/kontakt_B_diagnose_{modus}.jpg"
J = json.load(open(os.path.join(HIER, "diagnose.json")))["fotos"]
if modus == "frei": sel = sorted([j for j in J if j["frei"]], key=lambda j: (not j["lage"], -j["rang"]))[:N]
elif modus == "verdeckt": sel = sorted([j for j in J if (not j["frei"]) and j["lage"]], key=lambda j: -j["rp"])[:N]
else: sel = sorted(J, key=lambda j: -j["rang"])[:N]
kacheln = []
for j in sel:
    n = j["name"]; K = FE.kamera(os.path.join(D.MP, f"K-{n}.json")); import glob
    import pfade
    p = (sorted(glob.glob(os.path.join(D.FD, glob.escape(n) + ".*"))) or sorted(glob.glob(os.path.join(D.FD, glob.escape(n) + "_*"))) or list(pfade.foto_aus_k(K) or []))[0]
    uv = projiziere(K, D.P6); uh = projiziere(K, D.HYP[None])[0]; crop, (x0, y0, x1, y1), _, sf = KS.ausschnitt_bild(K, p, np.vstack([uv, uh[None]]))
    t = 340 / crop.shape[1]; c = cv2.resize(crop, None, fx=t, fy=t)
    for i, q in enumerate(uv):
        cv2.circle(c, (int((q[0] - x0) * sf * t), int((q[1] - y0) * sf * t)), 9, (255, 120, 0), 2); cv2.putText(c, str(i + 1), (int((q[0] - x0) * sf * t) + 8, int((q[1] - y0) * sf * t) - 8), 0, 0.5, (255, 120, 0), 1)
    cv2.circle(c, (int((uh[0] - x0) * sf * t), int((uh[1] - y0) * sf * t)), 16, (0, 255, 255), 2)
    cv2.rectangle(c, (0, 0), (340, 34), (0, 0, 0), -1)
    cv2.putText(c, n[-26:], (3, 13), 0, 0.42, (255, 255, 255), 1); cv2.putText(c, f"az{j['az']} el{j['el']} t{j['tiefe']}m {'FREI' if j['frei'] else 'verdeckt'} lage {'ok' if j['lage'] else '-'}", (3, 29), 0, 0.42, (0, 255, 255), 1)
    kacheln.append(c)
while len(kacheln) % 4: kacheln.append(np.zeros((340, 340, 3), np.uint8))
H = max(k.shape[0] for k in kacheln); kacheln = [cv2.copyMakeBorder(k, 0, H - k.shape[0], 0, 0, cv2.BORDER_CONSTANT) for k in kacheln]
rows = [np.hstack(kacheln[i:i + 4]) for i in range(0, len(kacheln), 4)]; cv2.imwrite(aus, np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85]); print(aus, len(sel), "Fotos")
