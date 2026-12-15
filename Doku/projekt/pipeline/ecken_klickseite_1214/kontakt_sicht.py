#!/usr/bin/env python3
"""Kontaktbild der Hauptfotos der Seiten L9/B9/R10 (14.12.2026): je Ecke eine Zeile, je Hauptfoto der Ausschnitt der Seite mit den Kandidatenkreisen (Kandidatenmitte = gelb gross, Kandidaten blau 1..n),
Beschriftung Sicht (STL, aus paarung_sicht.json) und Lagebeleg. Aufruf: tools/py .../kontakt_sicht.py [seiten L9 B9 R10] [aus]"""
import sys, os, re, json, base64
import numpy as np, cv2
A = "/media/oem/rcdaten/tmp/klickseite_1214"; HIER = os.path.dirname(os.path.abspath(__file__))
seiten = sys.argv[1].split(",") if len(sys.argv) > 1 else ["L9", "B9", "R10"]; aus = sys.argv[2] if len(sys.argv) > 2 else A + "/kontakt_sicht_L9_B9_R10.jpg"
P = json.load(open(os.path.join(HIER, "paarung_sicht.json"))); T = 330
zeilen = []
for s in seiten:
    t = open(f"{A}/{s}.html", encoding="utf-8").read(); e = json.loads(re.search(r'id="daten">(.*?)</script>', t, re.S).group(1).replace("<\\/", "</"))["ecken"][0]
    st = next(v for v in P.values() if v["seite"] == s)["fotos"]; kac = []
    mitte = np.mean([k["punkt"] for k in e["kandidaten"]], 0)
    for f, z in zip([f for f in e["fotos"] if not f.get("weitere")], st):
        im = cv2.imdecode(np.frombuffer(base64.b64decode(f["b64"]), np.uint8), cv2.IMREAD_COLOR); sc = im.shape[1] / f["w"]; c = cv2.resize(im, (T, int(im.shape[0] * T / im.shape[1]))); k = T / f["w"]
        for i, q in enumerate(f["uv"]):
            x, y = int((q[0] - f["x0"]) * k), int((q[1] - f["y0"]) * k); cv2.circle(c, (x, y), 9, (255, 120, 0), 2); cv2.putText(c, str(i + 1), (x + 8, y - 8), 0, 0.5, (255, 120, 0), 1)
        cv2.rectangle(c, (0, 0), (T, 30), (0, 0, 0), -1); cv2.putText(c, f"{s} {f['name'][-24:]}", (3, 12), 0, 0.4, (255, 255, 255), 1)
        cv2.putText(c, f"sicht {z['sicht']} lage {'ok' if z['lage_ok'] else '-'} ({(f.get('lage') or {}).get('abstand_px')} px)", (3, 26), 0, 0.4, (0, 255, 255), 1); kac.append(c)
    zeilen.append(kac)
b = max(len(z) for z in zeilen); H = max(k.shape[0] for z in zeilen for k in z); rows = []
for z in zeilen:
    z = [cv2.copyMakeBorder(k, 0, H - k.shape[0], 0, 0, cv2.BORDER_CONSTANT) for k in z] + [np.zeros((H, T, 3), np.uint8)] * (b - len(z)); rows.append(np.hstack(z))
cv2.imwrite(aus, np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85]); print(aus, [len(z) for z in zeilen])
