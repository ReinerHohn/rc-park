#!/usr/bin/env python3
"""ecken_linienschnitt_bild.py - Kontaktbild der Linienschnitt-Kandidaten (14.12.2026, Plan G1): je Ecke eine Zeile, je Foto ein Ausschnitt um das Suchfenster.
Gelbe nummerierte Kreise = Linienschnitt-Kandidaten (1 = Hauptpunkt), blaue Rauten 'P1..' = Peilungs-Kandidaten (Vergleich), gruene Linien = die beiden Kantenlinien des Hauptpunkts im Foto.
Aufruf: tools/py tools/ecken_linienschnitt_bild.py --objekt <objekt.json> --ecke L=<linienschnitt_L.json>:<n_L.json> [--ecke B=...] --aus kontakt.jpg [--fotos_je 4]
Verwandt: tools/ecken_linienschnitt.py, tools/ecken_klickseite.py (fotos_aus_namen, projiziere)"""
import sys, os, json, argparse
import numpy as np, cv2
H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)
import ecken_klickseite as KS

HALB = 170   # Originalpixel Halbbreite des Ausschnitts (Fenster ~ 300 px); Darstellung, keine Messschwelle


def zeile(name, ls, peil, objekt, n_fotos):
    od = os.path.dirname(os.path.abspath(objekt)); obj = json.load(open(objekt)); fd = os.path.join(os.path.dirname(os.path.dirname(od)), obj["fotos_dir"])
    L = json.load(open(ls)); P = json.load(open(peil)); zen = np.array(L["suchfenster"]["zentrum"], float)
    kand = ([L["punkt"]] if L.get("punkt") else []) + [a["punkt"] for a in L.get("alternativen", [])]; pk = KS.kandidaten_lesen(peil, name)[name]["kandidaten"]
    namen = [f["foto"] for f in L.get("fotos", [])][:n_fotos]; kiste = []
    if not namen: return None
    ff = KS.fotos_aus_namen(os.path.join(od, "messprotokoll"), fd, namen)
    for f, fl in zip(ff, L["fotos"][:n_fotos]):
        im = cv2.imread(f["pfad"]); s = im.shape[1] / float((f["K"].get("bild") or [2 * f["K"]["cx"]])[0])
        uv0 = KS.projiziere(f["K"], zen[None])[0] * s; x0 = int(np.clip(uv0[0] - HALB, 0, im.shape[1] - 2 * HALB)); y0 = int(np.clip(uv0[1] - HALB, 0, im.shape[0] - 2 * HALB))
        c = im[y0:y0 + 2 * HALB, x0:x0 + 2 * HALB].copy()
        for k in (0, 1):
            ln = np.array(fl["linie_a_px" if k == 0 else "linie_b_px"], float).reshape(2, 2) * s - [x0, y0]
            cv2.line(c, tuple(int(v) for v in ln[0]), tuple(int(v) for v in ln[1]), (0, 200, 0), 1, cv2.LINE_AA)
        for i, p in enumerate(KS.projiziere(f["K"], np.array([q["punkt"] for q in pk], float)) * s - [x0, y0]):
            cv2.drawMarker(c, (int(p[0]), int(p[1])), (255, 120, 0), cv2.MARKER_DIAMOND, 14, 1, cv2.LINE_AA); cv2.putText(c, f"P{i + 1}", (int(p[0]) + 8, int(p[1]) - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 120, 0), 1, cv2.LINE_AA)
        for i, p in enumerate(KS.projiziere(f["K"], np.array(kand, float)) * s - [x0, y0]):
            cv2.circle(c, (int(p[0]), int(p[1])), 9, (0, 255, 255), 2, cv2.LINE_AA); cv2.putText(c, str(i + 1), (int(p[0]) + 10, int(p[1]) + 4), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2, cv2.LINE_AA)
        cv2.putText(c, f"{name} {f['name'][-24:]}", (4, 14), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1, cv2.LINE_AA); kiste.append(cv2.resize(c, (340, 340)))
    return np.hstack(kiste + [np.zeros((340, 340, 3), np.uint8)] * (n_fotos - len(kiste)))


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--objekt", required=True); ap.add_argument("--ecke", action="append", required=True, help="NAME=linienschnitt.json:peilung.json"); ap.add_argument("--aus", required=True)
    ap.add_argument("--fotos_je", type=int, default=4); a = ap.parse_args(argv); z = []
    for e in a.ecke:
        n, r = e.split("=", 1); ls, pe = r.split(":"); zz = zeile(n, ls, pe, a.objekt, a.fotos_je)
        if zz is not None: z.append(zz)
    if not z: print("KONTAKTBILD: keine Zeile (keine gueltigen Linienschnitt-Dateien)"); return 3
    cv2.imwrite(a.aus, np.vstack(z), [cv2.IMWRITE_JPEG_QUALITY, 88]); print("KONTAKTBILD", a.aus); return 0


if __name__ == "__main__":
    sys.exit(main())
