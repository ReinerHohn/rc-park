#!/usr/bin/env python3
"""v3_vergleich.py - Kettenmodell gegen Bezugsmodell (Handmodell V3) je Seite + beide gegen die Punktwolke (04.12.2026).

Anlass (Nutzer 04.12.: "Hast du mal beides gegeneinander verglichen? ... das musst du selber sehen"): der Vergleich V3 <-> Kette lief bisher von Hand
(Seitenbilder ansehen). Dieses Werkzeug macht ihn nach jedem Kettenlauf maschinell, damit jede Abweichung als Befund auftaucht (Skill lauf-auswerten).
V3 ist NICHT die Wahrheit (memory feedback-v3-nicht-wahrheit-formklasse): die Karte zeigt nur, WO nachzusehen ist; entscheiden die Fotos.
Die Wolke ist nur Lage-Gegenprobe (OBERSTE REGEL: nie Quelle der Gestalt).

Je Seite (Nord +x, Sued -x, West +y, Ost -y; Parallelprojektion naeherungsweise, Kamera 20 m entfernt):
  diff_<seite>.jpg     Bezug | Kette | Abweichungskarte (rot Kette vorn, blau Kette hinten, gruen nur Bezug, lila nur Kette; +-3 mm volle Farbe)
  v3_vergleich.json    je Seite: Median |Kette-Bezug| mm, Wolkenpassung beider Modelle (Median |Modell-Wolkenvorderflaeche| mm, Anteil <= 1 mm),
                       Flecken 'nur Bezug' / 'nur Kette' / 'Tiefe' (Flaeche mm2, Rahmen in mm: Breite links->rechts, Hoehe z)
Zeilen fuer das Log: 'V3-ABWEICHUNG <seite> <art>: ...' je Fleck, 'WOLKENPASSUNG <seite>: Bezug x mm, Kette y mm'.

Aufruf: tools/py tools/v3_vergleich.py --bezug modelle/stl/schwab_v3_1-87.stl --kette modelle/stl/schwabentor-1122_1-87.stl \
          [--wolke <punkte_modell_*.npy in m>] [--massstab 87] --aus <ordner>
Test: tools/test_v3_vergleich.py
Verwandt: tools/hand_vergleich.py (V3-Bauweise), tools/rueckprojektion.py, Skill lauf-auswerten Schritt 1b.
"""
import argparse, json, os, sys
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)

SEITEN = {"nord": (1, 0, 0), "sued": (-1, 0, 0), "west": (0, 1, 0), "ost": (0, -1, 0)}
ABSTAND = 20000  # mm (Ganzzahl, keine Schwelle): Kamera 20 m weg = fast parallel


def kamera(blick, mitte, f_px):
    b = np.asarray(blick, float); zc = -b
    xc = np.cross(zc, [0, 0, 1.0]); xc /= np.linalg.norm(xc); yc = np.cross(zc, xc)
    R = np.stack([xc, yc, zc]); t = -R @ (mitte + b * ABSTAND)
    return R, t


def tiefe(netz, R, t, f, W, H):
    import render_kern as RK
    d = np.asarray(RK.dreiecke_rastern(netz, R, t, f, W / 2, H / 2, W, H, nur_tiefe=True)[0], np.float64)
    d[~(np.isfinite(d) & (d > 0))] = np.nan
    return d - ABSTAND


def wolke_tiefe(X, R, t, f, W, H):
    P = X @ R.T + t
    u = np.round(f * P[:, 0] / P[:, 2] + W / 2).astype(int); v = np.round(f * P[:, 1] / P[:, 2] + H / 2).astype(int)
    ok = (u >= 0) & (u < W) & (v >= 0) & (v < H)
    z = np.full((H, W), np.inf); np.minimum.at(z, (v[ok], u[ok]), P[ok, 2] - ABSTAND)
    z[~np.isfinite(z)] = np.nan
    return z


def flecken(maske, px_mm, ursprung, min_mm2=9.0):
    """Zusammenhaengende Flecken >= min_mm2 (Modell-mm2). ANNAHME min_mm2 9 = 3x3 mm im Modell (26x26 cm echt), kleiner = Rauschen/Fugen.
    Rahmen in mm: s = Breite von links, z = Hoehe ueber Modellunterkante (ursprung = (z oben am Bildrand))."""
    import cv2
    n, lab, st, _ = cv2.connectedComponentsWithStats(maske.astype(np.uint8), connectivity=8)
    aus = []
    for i in range(1, n):
        x, y, w, h, a = st[i]
        flaeche = a / px_mm ** 2
        if flaeche < min_mm2:
            continue
        aus.append({"flaeche_mm2": round(float(flaeche), 1), "s_mm": [round(float(x / px_mm), 1), round(float((x + w) / px_mm), 1)],
                    "z_mm": [round(float(ursprung - (y + h) / px_mm), 1), round(float(ursprung - y / px_mm), 1)]})
    return sorted(aus, key=lambda e: -e["flaeche_mm2"])


def vergleichen(bezug, kette, wolke_mm=None, W=600, H=1300, tief_mm=1.5, min_mm2=9.0, bilder=None):
    """bezug/kette: trimesh-Netze (mm). wolke_mm: (N,3) im selben Rahmen oder None. tief_mm: ANNAHME 1,5 mm Modell (13 cm echt) = sichtbarer Tiefenversatz."""
    lo = np.minimum(bezug.bounds[0], kette.bounds[0]); hi = np.maximum(bezug.bounds[1], kette.bounds[1])
    mitte = (lo + hi) / 2; ext = max(hi[2] - lo[2], 1e-6)
    breite = max(hi[0] - lo[0], hi[1] - lo[1])
    f = ABSTAND * min(H / (ext * 1.04), W / (breite * 1.04)); px_mm = f / ABSTAND
    oben = mitte[2] - lo[2] + (H / 2) / px_mm   # z (ueber Unterkante) am oberen Bildrand
    erg = {}
    for name, b in SEITEN.items():
        R, t = kamera(b, mitte, f)
        a, k = tiefe(bezug, R, t, f, W, H), tiefe(kette, R, t, f, W, H)
        beide = np.isfinite(a) & np.isfinite(k); nurA = np.isfinite(a) & ~np.isfinite(k); nurK = np.isfinite(k) & ~np.isfinite(a)
        dd = np.where(beide, k - a, np.nan)
        versatz = float(np.nanmedian(dd)) if beide.any() else 0.0   # ganze Wand verschoben (Rahmen/Lage) - getrennt melden, Flecken = oertlich
        dr = dd - versatz
        e = {"median_abw_mm": round(float(np.nanmedian(np.abs(dd))), 2) if beide.any() else None, "versatz_mm": round(versatz, 2),
             "nur_bezug": flecken(nurA, px_mm, oben, min_mm2), "nur_kette": flecken(nurK, px_mm, oben, min_mm2),
             "kette_vorn": flecken(beide & (dr < -tief_mm), px_mm, oben, min_mm2), "kette_hinten": flecken(beide & (dr > tief_mm), px_mm, oben, min_mm2)}
        if wolke_mm is not None and len(wolke_mm):
            wz = wolke_tiefe(wolke_mm, R, t, f, W, H)
            for n_, d in (("bezug", a), ("kette", k)):
                r = (d - wz)[np.isfinite(d) & np.isfinite(wz)]; r = r[np.abs(r) < 30]   # ANNAHME 30 mm: weiter weg = andere Flaeche/Rueckseite
                e["wolke_" + n_] = {"median_abs_mm": round(float(np.median(np.abs(r))), 2), "median_mm": round(float(np.median(r)), 2),
                                    "anteil_1mm": round(float(np.mean(np.abs(r) <= 1)), 3), "n": int(r.size)} if r.size else None
        erg[name] = e
        if bilder:
            karte_schreiben(os.path.join(bilder, f"diff_{name}.jpg"), a, k, dr, nurA, nurK, name, versatz)
    return erg


def karte_schreiben(pfad, a, k, dd, nurA, nurK, name, versatz=0.0):
    """dd = oertliche Abweichung NACH Abzug des Wandversatzes (Kette - Bezug, >0 Kette hinten)."""
    import cv2
    def schatt(d):
        s = np.clip(0.6 - 3.0 * (np.nan_to_num(np.gradient(d, axis=1)) + np.nan_to_num(np.gradient(d, axis=0))), 0, 1)
        return cv2.cvtColor(np.where(np.isfinite(d), 40 + 200 * s, 235).astype(np.uint8), cv2.COLOR_GRAY2BGR)
    H, W = a.shape; hm = np.full((H, W, 3), 235, np.uint8); beide = np.isfinite(dd)
    x = np.clip(np.nan_to_num(dd) / 3.0, -1, 1)
    bgr = np.stack([np.where(x > 0, 255, 255 * (1 + x)), np.where(x > 0, 255 * (1 - x), 255 * (1 + x)), np.where(x > 0, 255 * (1 - x), 255)], -1)
    hm[beide] = bgr[beide].astype(np.uint8); hm[nurA] = (0, 160, 0); hm[nurK] = (200, 0, 200)
    A, K = schatt(a), schatt(k)
    for im, txt in ((A, "Bezug " + name), (K, "Kette " + name), (hm, f"ohne Versatz {versatz:+.1f} mm: rot Kette vorn, blau hinten, gruen nur Bezug, lila nur Kette")):
        cv2.putText(im, txt, (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 0), 2)
    cv2.imwrite(pfad, np.hstack([A, K, hm]), [cv2.IMWRITE_JPEG_QUALITY, 85])


def zeilen(erg, max_je_seite=6):
    z = []
    for s, e in erg.items():
        if e.get("wolke_bezug") and e.get("wolke_kette"):
            z.append(f"WOLKENPASSUNG {s}: Bezug {e['wolke_bezug']['median_abs_mm']} mm, Kette {e['wolke_kette']['median_abs_mm']} mm "
                     f"(<= 1 mm: {e['wolke_bezug']['anteil_1mm']:.0%} / {e['wolke_kette']['anteil_1mm']:.0%})")
        if abs(e.get("versatz_mm") or 0) >= 1.0:   # ANNAHME 1 mm Modell (9 cm echt): darunter Rahmen-/Messrauschen
            z.append(f"V3-ABWEICHUNG {s} wandversatz: Kette {'hinter' if e['versatz_mm'] > 0 else 'vor'} Bezug um {abs(e['versatz_mm'])} mm (Wolkenpassung entscheidet, wer richtig liegt)")
        alle = sorted(((fl["flaeche_mm2"], art, fl) for art in ("nur_kette", "nur_bezug", "kette_vorn", "kette_hinten") for fl in e[art]), key=lambda x: -x[0])
        for _, art, fl in alle[:max_je_seite]:
            z.append(f"V3-ABWEICHUNG {s} {art}: {fl['flaeche_mm2']} mm2, Breite {fl['s_mm'][0]}-{fl['s_mm'][1]} mm (vom Bildrand), Hoehe {fl['z_mm'][0]}-{fl['z_mm'][1]} mm")
        if len(alle) > max_je_seite:
            z.append(f"V3-ABWEICHUNG {s}: {len(alle) - max_je_seite} kleinere Flecken nur in v3_vergleich.json")
    return z


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bezug", required=True); ap.add_argument("--kette", required=True)
    ap.add_argument("--wolke"); ap.add_argument("--massstab", type=float, default=87.0); ap.add_argument("--aus", required=True)
    a = ap.parse_args()
    import trimesh
    os.makedirs(a.aus, exist_ok=True)
    B, K = trimesh.load(a.bezug), trimesh.load(a.kette)
    X = None
    if a.wolke:
        X = np.load(a.wolke).astype(np.float64) * (1000.0 / a.massstab)
        lo = np.minimum(B.bounds[0], K.bounds[0]) - 25; hi = np.maximum(B.bounds[1], K.bounds[1]) + 25
        X = X[np.all((X >= lo) & (X <= hi), axis=1)]
    erg = vergleichen(B, K, X, bilder=a.aus)
    json.dump({"bezug": a.bezug, "kette": a.kette, "wolke": a.wolke, "seiten": erg}, open(os.path.join(a.aus, "v3_vergleich.json"), "w"), indent=1, ensure_ascii=False)
    for z in zeilen(erg):
        print(z)
    print(f"V3-VERGLEICH: {sum(len(e[k]) for e in erg.values() for k in ('nur_kette','nur_bezug','kette_vorn','kette_hinten'))} Flecken -> {a.aus}")


if __name__ == "__main__":
    main()
