#!/usr/bin/env python3
"""test_wand_eckstein.py - synthetischer Test von tools/wand_eckstein.py (13.12.2026, Zweig wand-eckstein-1213).
E1 senkrechte Prismenkanten (Eckstein 0,6 x 0,4 m) aus 6 Ansichten >= 30 Grad: Gipfel der Kantenkarte liegen <= 0,05 m an einer Prismenecke (>= 3 verschiedene Ecken).
E2 Nullkontrolle: gleichmaessige Flaeche mit Rauschen -> kein gueltiger Gipfel (kein Vorsprung gemeldet).
E3 Versatz: echte Kante in Pruefansichten <= 6 px; 0,2 m seitlich verschobene Kante > 12 px.
rc 0 = alle bestanden."""
import sys, os, math
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wand_eckstein as WE

W, H, F = 1600, 1200, 2400.0
ECKEN = np.array([[3.0, 21.2], [3.6, 21.2], [3.6, 21.6], [3.0, 21.6]])
Z0, Z1 = 10.0, 14.0


def kamera(az_grad, abstand=14.0, ziel=(3.3, 21.4, 12.0)):
    ziel = np.array(ziel); a = math.radians(az_grad); C = ziel + np.array([abstand * math.cos(a), abstand * math.sin(a), 0.0])
    f = ziel - C; f /= np.linalg.norm(f); r = np.cross(f, [0, 0, 1.0]); r /= np.linalg.norm(r); d = np.cross(f, r)
    R = np.stack([r, d, f]); rv = cv2.Rodrigues(R)[0].ravel(); t = -R @ C
    return dict(rvec=rv.tolist(), t=t.tolist(), f_px=F, cx=W / 2, cy=H / 2, k1=0.0, bild=[W, H])


def bild(K, rng, prisma=True):
    im = np.full((H, W), 90, np.uint8)
    if prisma:
        R = cv2.Rodrigues(np.array(K["rvec"]))[0]; t = np.array(K["t"]); P = np.array([[x, y, z] for (x, y) in ECKEN for z in (Z0, Z1)])
        p = P @ R.T + t; uv = np.stack([F * p[:, 0] / p[:, 2] + W / 2, F * p[:, 1] / p[:, 2] + H / 2], 1).astype(np.float32)
        cv2.fillConvexPoly(im, cv2.convexHull(uv).astype(np.int32), 200)
    return np.clip(im + rng.normal(0, 3, im.shape), 0, 255).astype(np.uint8)


def main():
    rng = np.random.default_rng(1); fehler = []
    azs = [0, 60, 120, 180, 240, 300]
    fo = [dict(name=f"s{a}", K=kamera(a), gray=None) for a in azs]
    for f in fo: f["gray"] = bild(f["K"], rng)
    res = WE.bestimmen(fo, [3.3, 21.4, 12.0], 0.8, 11.5, 12.5)
    gip = res["gipfel"]; nahe = set()
    for g in gip:
        d = np.hypot(ECKEN[:, 0] - g["x"], ECKEN[:, 1] - g["y"]); j = int(np.argmin(d))
        if d[j] <= 0.05: nahe.add(j)
    if len(nahe) < 3: fehler.append(f"E1: nur {len(nahe)} Ecken getroffen, Gipfel {[(g['x'], g['y']) for g in gip]}")
    fo0 = [dict(name=f"n{a}", K=kamera(a), gray=bild(kamera(a), rng, prisma=False)) for a in azs]
    r0 = WE.bestimmen(fo0, [3.3, 21.4, 12.0], 0.8, 11.5, 12.5)
    if r0["gipfel"]: fehler.append(f"E2: Nullkontrolle meldet {len(r0['gipfel'])} Gipfel")
    if gip:
        g = max(gip, key=lambda q: q["n_stuetz"]); pr = [dict(name=f"p{a}", K=kamera(a), gray=None) for a in (20, 100, 180)]
        for f in pr: f["gray"] = bild(f["K"], rng)
        ok = WE.abstand_zur_kante(pr, (g["x"], g["y"]), 11.5, 12.5); v = WE.abstand_zur_kante(pr, (g["x"], g["y"]), 11.5, 12.5, versatz_m=0.2)
        if not (ok["median_px"] <= 6.0): fehler.append(f"E3: echte Kante {ok['median_px']} px > 6")
        if not (v["median_px"] > 12.0): fehler.append(f"E3: Versatz-Gegenprobe {v['median_px']} px <= 12")
    for f in fehler: print("FEHLER", f)
    print("test_wand_eckstein:", "0 Fehler" if not fehler else f"{len(fehler)} Fehler"); return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
