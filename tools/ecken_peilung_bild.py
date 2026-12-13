"""Bild zur Ecken-Peilung (13.12.2026): je Marken-Foto ein Ausschnitt um die Hand-Marke; GRUEN = Rueckprojektion der gepeilten Ecke, ROT = Hand-Marke (nur Tor).
Verwandt: tools/ecken_peilung.py, tools/ecken_peilung_tor.py (gleiche Marken-JSON).
Aufruf: tools/py tools/ecken_peilung_bild.py <marken.json> <protokoll> <fotoordner> <aus.jpg> NAME=<peilung.json> [...]   (eine Zeile je Name, Spalten = Marken-Fotos)"""
import sys, os, json, glob
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anschlussdach_mass as AM, fassade_ein_foto as FE, pfade


def zelle(K, pfad, P, uv, titel, g=360):
    im = cv2.imread(pfad); u, v, _ = AM.projektion(K)[2](np.asarray(P, float)[None]); u, v = float(u[0]), float(v[0]); cx, cy = (uv[0] + u) / 2, (uv[1] + v) / 2
    x0, y0 = int(max(0, min(im.shape[1] - 2 * g // 1, cx - g))), int(max(0, min(im.shape[0] - 2 * g, cy - g))); c = im[y0:y0 + 2 * g, x0:x0 + 2 * g].copy()
    if c.shape[0] < 2 * g or c.shape[1] < 2 * g: c = cv2.copyMakeBorder(c, 0, 2 * g - c.shape[0], 0, 2 * g - c.shape[1], cv2.BORDER_CONSTANT)
    cv2.circle(c, (int(uv[0] - x0), int(uv[1] - y0)), 14, (0, 0, 255), 3); cv2.circle(c, (int(u - x0), int(v - y0)), 9, (0, 255, 0), 3)
    c = cv2.resize(c, (g, g)); cv2.rectangle(c, (0, 0), (g, 26), (0, 0, 0), -1); cv2.putText(c, titel[:38], (4, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1); return c


def main(a):
    M = json.load(open(a[0]))["punkte"]; mp, fd, aus = a[1], a[2], a[3]; zeilen = []
    for arg in a[4:]:
        name, pf = arg.split("="); J = json.load(open(pf)); P = J["punkt"]; v = M[name]; marken = {c["foto"]: c["markiert_px"] for c in v["kameras"]} if "kameras" in v else v["marken"]; zs = []
        for foto, uv in list(marken.items())[:5]:
            K = FE.kamera(os.path.join(mp, f"K-{foto}.json")); p = sorted(glob.glob(os.path.join(fd, glob.escape(foto) + ".*"))) or list(pfade.foto_aus_k(K) or [])
            zs.append(zelle(K, p[0], P, uv, f"{name} {foto[-22:]}"))
        z = np.hstack(zs); cv2.rectangle(z, (0, 28), (z.shape[1], 52), (30, 30, 30), -1)
        cv2.putText(z, f"{name}: GRUEN = gepeilte Ecke ({J['n_fotos']} Fotos, {J['fehler_px_median']} px), ROT = Hand-Marke (Tor)", (6, 46), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
        zeilen.append(z)
    w = max(z.shape[1] for z in zeilen); zeilen = [cv2.copyMakeBorder(z, 0, 0, 0, w - z.shape[1], cv2.BORDER_CONSTANT) for z in zeilen]
    cv2.imwrite(aus, np.vstack(zeilen), [cv2.IMWRITE_JPEG_QUALITY, 85])


if __name__ == "__main__": main(sys.argv[1:])
