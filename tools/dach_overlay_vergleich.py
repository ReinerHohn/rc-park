#!/usr/bin/env python3
"""dach_overlay_vergleich.py - Pruefbild Foto | Dachflaeche alt/neu (25.11.2026, Befund Kette 1122zd Turmdach zerstueckelt).
Verwandt/Vorlaeufer: tools/dachflaeche_aus_umriss.py bild() (Himmelskante je Foto), tools/neben_details.py (Kette, ganzes STL).
Baut aus zwei dach_profil.json-Staenden die Dachflaeche genau wie bauteile.dach_aus_profil (traufe_einbauen + flaeche_aus_foto inkl. DOM1-Veto), projiziert
sie mit den SfM-Kameras in Fotos und zeichnet den Umriss: rot = Stand A (alt), gruen = Stand B (neu). Daneben der Profilschnitt (Halbbreite je Seite ueber z).
Aufruf: dach_overlay_vergleich.py <objekt.json> <profil_alt.json> <profil_neu.json> <aus.jpg> [--fotos F1,F2,...] [--root R]"""
import sys, os, json, argparse, numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bauteile as BT, flaeche_ortho as FO


def flaeche(pf):
    D = json.load(open(pf)); P, _, _ = BT.traufe_einbauen([list(p) for p in D["scheiben"]], D); fl, bel = BT.flaeche_aus_foto(P, D)
    return D, (fl[1] if fl else []), bel


def umriss(img, c, sb, rs, farbe):
    """Grate (Eckpolylinien Traufe -> Fuss) und Ringe projizieren; keine gefuellte Huelle (die hintere Traufkante ist im Foto vom Turm verdeckt)."""
    w = max(2, img.shape[1] // 600)
    Q = [np.round(FO.projektion(r, c)[0] * sb).astype(np.int32) for r in rs]
    for i in range(4): cv2.polylines(img, [np.array([q[i] for q in Q], np.int32)], False, farbe, w)
    for q in Q: cv2.polylines(img, [q], True, farbe, 1)


def schnitt(Ds, H=420, W=420):
    im = np.full((H, W, 3), 255, np.uint8); z0 = min(float(r[0, 2]) for _, rs, _ in Ds for r in rs) - 0.5; z1 = max(float(r[0, 2]) for _, rs, _ in Ds for r in rs) + 0.5
    X = lambda w: int(10 + w / 8.0 * (W - 20)); Y = lambda z: int(H - 10 - (z - z0) / (z1 - z0) * (H - 40))
    for (D, rs, _), col in zip(Ds, ((0, 0, 255), (0, 160, 0))):
        o, d = np.array(D["o"]), np.array(D["d"])
        pts = [(X(abs(float(np.min((r[:, :2] - o) @ d)))), Y(float(r[0, 2]))) for r in rs]
        cv2.polylines(im, [np.array(pts, np.int32)], False, col, 2)
        for p in pts: cv2.circle(im, p, 3, col, -1)
    cv2.putText(im, "Profilschnitt Seite -d (rot alt, gruen neu)", (5, 18), 0, 0.45, (0, 0, 0), 1)
    return im


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("alt"); ap.add_argument("neu"); ap.add_argument("aus"); ap.add_argument("--fotos"); ap.add_argument("--root"); ap.add_argument("--hoehe", type=int, default=420)
    a = ap.parse_args()
    if a.root: FO.ROOT = a.root
    Ds = [flaeche(a.alt), flaeche(a.neu)]
    for D, rs, bel in Ds: print(len(rs), "Ringe;", bel[0]["element"][:160] if bel else "-", "|", (bel[0].get("hinweis") or "")[-160:] if bel else "")
    fotos = a.fotos.split(",") if a.fotos else None; _, cams = FO.kameras_laden(a.objekt, fotos); kach = []
    for nr in (fotos or list(cams)[:4]):
        if nr not in cams: print("keine Kamera", nr); continue
        c, pf = cams[nr]; img = cv2.imread(pf); sb = img.shape[1] / (c["bild"][0] if c.get("bild") else c["cx"] * 2)
        roh = img.copy(); umriss(img, c, sb, Ds[0][1], (0, 0, 255)); umriss(img, c, sb, Ds[1][1], (0, 200, 0))
        A = Ds[1][1][-1][:, :3].mean(0); q, _, _ = FO.projektion(np.vstack([r for r in Ds[1][1]] + [r for r in Ds[0][1]]), c); q *= sb
        x0, y0 = np.maximum(q.min(0) - 0.25 * np.ptp(q, 0), 0).astype(int); x1, y1 = np.minimum(q.max(0) + 0.25 * np.ptp(q, 0), [img.shape[1], img.shape[0]]).astype(int)
        for k_ in (roh[y0:y1, x0:x1], img[y0:y1, x0:x1]):
            k_ = cv2.resize(k_, (max(1, int(k_.shape[1] * a.hoehe / max(k_.shape[0], 1))), a.hoehe)); kach.append(k_)
        cv2.putText(kach[-2], nr[-26:], (4, 16), 0, 0.5, (255, 0, 255), 1)
    kach.append(schnitt(Ds, H=a.hoehe, W=a.hoehe)); cv2.imwrite(a.aus, np.hstack(kach), [cv2.IMWRITE_JPEG_QUALITY, 85]); print("Bild:", a.aus)


if __name__ == "__main__": main()
