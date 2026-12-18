"""Bild Zufallsecke vs echte Ecke (ecken-zufall-1213): je Stelle 4 Fotoausschnitte (Fenster, gruener Kreis = Kandidat der besten Hypothese), Zeile beschriftet mit Urteil + z.
Aufruf: <venv-seg>/python -I tools/versuche/ecken_zufall_1213/bild.py <aus.jpg> <stellen.json> ID [ID ...]"""
import sys, os, json
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import ecken_peilung as EP
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nullverteilung import OBJ
S = {s["id"]: s for s in json.load(open(sys.argv[2]))["stellen"]}; obj = json.load(open(OBJ)); od = os.path.dirname(OBJ); fd = os.path.join(os.path.dirname(os.path.dirname(od)), obj["fotos_dir"])
zeilen = []
for sid in sys.argv[3:]:
    s = S[sid]; fo = EP.fotos_laden(od, fd, s["zentrum"], s["rh"], 60, radius_z=s["rv"], log=lambda *a: None); o = EP.peilen(fo, s["zentrum"], s["rh"], radius_z=s["rv"])
    nm = {f["name"]: f for f in fo}; kach = []
    for q in o["fotos"][:4]:
        g = nm[q["foto"]]["gray"]; u, v = map(int, q["kandidat_px"]); r = 110; H, W = g.shape
        c = cv2.cvtColor(g[max(0, v - r):min(H, v + r), max(0, u - r):min(W, u + r)], cv2.COLOR_GRAY2BGR); c = cv2.resize(c, (220, 220))
        cv2.circle(c, (110, 110), 9, (0, 255, 0), 2); kach.append(c)
    while len(kach) < 4: kach.append(np.zeros((220, 220, 3), np.uint8))
    z = (o.get("zufall") or {}).get("z"); txt = f"{sid} ({s['art'].upper()}): {'GUELTIG' if o['gueltig'] else 'ungueltig'} n={o['n_fotos']} z={z} (Schwelle {EP.ZUFALL_Z_MIN}) - {o['grund'][:48]}"
    kopf = np.full((30, 880, 3), 255, np.uint8); cv2.putText(kopf, txt, (5, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 180) if s["art"] == "null" else (0, 120, 0), 1, cv2.LINE_AA)
    zeilen += [kopf, np.hstack(kach)]
cv2.imwrite(sys.argv[1], np.vstack(zeilen), [cv2.IMWRITE_JPEG_QUALITY, 85]); print(sys.argv[1])
