#!/usr/bin/env python3
"""zonen_detailbild.py - DETAILBILD je Messzone: Foto | Modell A | Modell B | ... aus denselben SfM-Kameras (30.11.2026, Wandzonen-Runde V3-Rezept).
Verwandt: tools/neben_details.py (Renderer rendern/foto_laden/kameras_laden wiederverwendet, nichts dupliziert), tools/versuche/dreiervergleich_1128/dreiervergleich.py
(liefert zonen.json + ergebnis.json; die Fotos je Zone kommen aus dem gepaarten Foto-F1, damit Bild und Zahl dieselben Fotos zeigen).

  tools/py zonen_detailbild.py --objekt modelle/<obj>/objekt.json --zonen <dv>/zonen.json [--ergebnis <dv>/ergebnis.json] --stl v3=A.stl --stl neu=B.stl
        --nur zone1,zone2 [--fotos 2] --aus <ordner>
Je Zone ein Bild <aus>/detail_<zone>.jpg (Zeilen = Fotos, Spalten = Foto, Modelle), Zonenkasten gelb im Foto. Wahl der Fotos: Bildgroesse des Kastens x Blick
frontal (cos Normale) x F1-Sieger-Spanne aus dem ergebnis (Fotos, an denen sich die Modelle unterscheiden, zuerst). Nur CPU.
"""
import os, sys, json, glob, argparse
import numpy as np, cv2
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import neben_details as ND


def kasten_ecken(g, rand=0.6):
    o, d, n = (np.asarray(g[k], float) for k in ("o", "d", "n"))
    u0, u1, z0, z1 = g["u0"] - rand, g["u1"] + rand, g["z0"] - rand, g["z1"] + rand
    return np.array([list(o + u * d + w * n) + [z] for u in (u0, u1) for w in (g.get("w0", -0.3), g.get("w1", 0.3)) for z in (z0, z1)])


def projizieren(K, P):
    R, t, f, cx, cy, C = ND.kamera_matrix(K); X = P @ R.T + t
    return np.c_[f * X[:, 0] / X[:, 2] + cx, f * X[:, 1] / X[:, 2] + cy], X[:, 2]


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--objekt", required=True); ap.add_argument("--zonen", required=True); ap.add_argument("--ergebnis")
    ap.add_argument("--stl", action="append", required=True); ap.add_argument("--nur", required=True); ap.add_argument("--fotos", type=int, default=2)
    ap.add_argument("--aus", required=True); ap.add_argument("--faktor", type=float, default=0.087); ap.add_argument("--hoehe", type=int, default=360); ap.add_argument("--fotos_dir"); ap.add_argument("--nur_fotos", help="Komma-Liste: genau diese Fotos zeigen")
    a = ap.parse_args(argv); os.makedirs(a.aus, exist_ok=True)
    objp = os.path.abspath(a.objekt); od = os.path.dirname(objp); obj = json.load(open(objp)); r0 = os.path.dirname(os.path.dirname(od))
    fd = a.fotos_dir or obj.get("fotos_dir"); fd = fd if os.path.isabs(fd) else os.path.join(r0, fd)
    kams = ND.kameras_laden(od, fd)
    Z = json.load(open(a.zonen))["zonen"]; E = (json.load(open(a.ergebnis)).get("zonen") if a.ergebnis else {}) or {}
    stls = [e.split("=", 1) for e in a.stl]; TT = {}
    for nm, p in stls:
        T_ = ND.stl_laden(p, a.faktor); FN = np.cross(T_[:, 1] - T_[:, 0], T_[:, 2] - T_[:, 0]); FN /= np.maximum(np.linalg.norm(FN, axis=1, keepdims=True), 1e-12)
        TT[nm] = (T_, FN)
    for z in a.nur.split(","):
        g = Z[z]["geo"]; P = kasten_ecken(g); n3 = np.r_[np.asarray(g["n"], float), 0.0]; mitte = P.mean(0)
        kand = list(((E.get(z) or {}).get("modelle") or {}).get(stls[0][0], {}).get("f1_je_foto", {}).keys()) or Z[z].get("fotos") or []
        if a.nur_fotos: kand = [f for f in a.nur_fotos.split(",")]
        wert = []
        for f in kand:
            if f not in kams: continue
            K, pf = kams[f]; px, zz = projizieren(K, P)
            if (zz <= 0.3).any(): continue
            W, H = ND.bildgroesse(K); x0, y0 = px.min(0); x1, y1 = px.max(0)
            if x0 < 0 or y0 < 0 or x1 > W or y1 > H: continue
            C = ND.kamera_matrix(K)[5]; v = mitte - C; v /= np.linalg.norm(v); front = max(0.0, -float(v @ n3))
            gr = min(1.0, max(x1 - x0, y1 - y0) / (0.25 * max(W, H)))
            sp = 0.0
            mods = ((E.get(z) or {}).get("modelle") or {})
            vals = [m.get("f1_je_foto", {}).get(f) for m in mods.values()]; vals = [x for x in vals if x is not None]
            if len(vals) > 1: sp = max(vals) - min(vals)
            wert.append((gr * (0.3 + front) * (0.5 + sp), f))
        wert.sort(reverse=True); zeilen = []
        for _, f in wert[:a.fotos]:
            K, pf = kams[f]; im = ND.foto_laden(pf, K)
            if im is None: continue
            px, _ = projizieren(K, P); W, H = ND.bildgroesse(K)
            k = ND.ausschnitt([*px.min(0), *px.max(0)], W, H, rand=0.05); x0, y0, x1, y1 = k
            s = a.hoehe / (y1 - y0); wh = (max(40, int((x1 - x0) * s)), a.hoehe)
            crop = cv2.resize(im[int(y0):int(y1), int(x0):int(x1)], wh, interpolation=cv2.INTER_AREA)
            pz, _ = projizieren(K, kasten_ecken(g, rand=0.0))
            q = ((pz - [x0, y0]) * s).astype(np.int32); cv2.polylines(crop, [cv2.convexHull(q)], True, (0, 220, 255), 1)
            kacheln = [ND.kachel(crop, f"Foto {f[:28]}", h=a.hoehe)]
            for nm, _p in stls:
                img, _ = ND.rendern(*TT[nm], K, k, s, wh); kacheln.append(ND.kachel(img, f"{nm}  F1 {((E.get(z) or {}).get('modelle') or {}).get(nm, {}).get('f1_je_foto', {}).get(f, float('nan')):.2f}", h=a.hoehe))
            zeilen.append(np.hstack(kacheln))
        if not zeilen: print(f"{z}: kein Foto"); continue
        w = max(r.shape[1] for r in zeilen); zeilen = [np.pad(r, ((0, 4), (0, w - r.shape[1]), (0, 0))) for r in zeilen]
        out = os.path.join(a.aus, f"detail_{z}.jpg"); cv2.imwrite(out, np.vstack(zeilen), [cv2.IMWRITE_JPEG_QUALITY, 85]); print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
