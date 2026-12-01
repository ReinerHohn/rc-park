#!/usr/bin/env python3
"""limap_trichter.py - DIAGNOSE (28.11.2026, LIMAP-Test T1): wo verliert LIMAP eine bekannte Referenzkante (z. B. Gesims)?
Trichter je Referenzkante aus einem fertigen limap_zone.py-Lauf (frontend-Detektionen + undistorted/sparse muessen da sein):
 (1) A-Bilder, in denen die Kante im Bild liegt; (2) 2D-Segmente nahe der projizierten Kante (Winkel <= 3 Grad, senkrecht <= 4 px);
 (3) Paare mit Nachbarbild (Nachbarn wie limap_zone.nachbarn_geo); (4) Epipolar-IoU >= Schwelle; (5) Triangulation ok;
 (6) Sensitivitaet (nicht beide > Schwelle); (7) 3D-Vorschlag mit beiden Endpunkten <= 5 cm / 20 cm von der Referenzgeraden;
 dazu: 3D-Linien im Endmodell nahe der Referenz. Synonyme: LIMAP-Verlust, Vorschlagsstufe, Epipolar-Entartung, Gesims fehlt.
Nur Messung, schreibt nur AUS.json. Venv /media/oem/rcdaten/venv-limap.
Aufruf: limap_trichter.py ZONE.json LAUF_DIR AUS.json [--iou 0.1] [--sens 70] [--detektor deeplsd] [--nb 12]
Verwandt: tools/limap_zone.py (Messversuch je Zone), tools/limap_senkrecht.py (T2) - hier nur Diagnose T1 wo LIMAP eine Referenzkante verliert
"""
import sys, os, json
from pathlib import Path
import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
from limap_zone import nachbarn_geo, abstand_gerade, opt  # noqa: E402


def segmente(lauf, det, img_id):
    p = Path(lauf) / "limap" / "frontend" / "line_detections" / det / "segments" / f"segments_{img_id}.txt"
    return np.loadtxt(p, skiprows=1).reshape(-1, 4) if p.exists() and os.path.getsize(p) else np.zeros((0, 4))


def proj(rec, im, X):
    c = rec.cameras[im.camera_id]; T = im.cam_from_world() if callable(im.cam_from_world) else im.cam_from_world
    Xc = (T.rotation.matrix() @ np.asarray(X, float).T).T + T.translation; z = Xc[:, 2]
    f = c.params; uv = np.c_[f[0] * Xc[:, 0] / z + f[2], f[1] * Xc[:, 1] / z + f[3]]
    return uv, z, (c.width, c.height)


def nahe(seg, p, q, wink=3.0, perp=4.0):
    d = (q - p) / np.linalg.norm(q - p); n = np.array([-d[1], d[0]]); ok = []
    for s in seg:
        a, b = s[:2], s[2:]; v = (b - a) / max(np.linalg.norm(b - a), 1e-9)
        w = np.degrees(np.arccos(min(1.0, abs(float(v @ d)))))
        if w <= wink and abs((a - p) @ n) <= perp and abs((b - p) @ n) <= perp: ok.append(s)
    return np.array(ok).reshape(-1, 4)


def main():
    import pycolmap
    import limap._limap as L
    T = L._estimators._triangulation; G = L._geometry
    zone = json.load(open(sys.argv[1])); lauf = Path(sys.argv[2]); aus = sys.argv[3]
    iou_th = opt("--iou", 0.1, float); sens_th = opt("--sens", 70.0, float); det = opt("--detektor", "deeplsd"); teil = opt("--teil", "A")
    rec = pycolmap.Reconstruction(str(lauf / "limap" / "undistorted" / "sparse"))
    namen = sorted(zone[teil]); id_von = {im.name: i for i, im in rec.images.items()}
    nb = nachbarn_geo(zone["kameras"], namen, np.array(zone["box_c"]), k=opt("--nb", 12, int))
    Lfin = np.load(lauf / "linien.npy") if (lauf / "linien.npy").exists() else np.zeros((0, 2, 3))
    erg = []; AX = np.array(zone["box_ax"], float)
    for r in zone["ref"]:
        A3, B3 = (np.asarray(x, float) for x in r["P"]); Z = dict(z=r["z"], u0=r["u0"], u1=r["u1"], bilder_sicht=0, bilder_mit_seg=0, seg=0,
                                                                  paare=0, iou_ok=0, tri_ok=0, sens_ok=0, vorschlag_5cm=0, vorschlag_20cm=0,
                                                                  iou_werte=[], sens_werte=[], winkel_epi=[], fehler_cm=[], dz_cm=[], dw_cm=[])
        seg_je = {}
        for n in namen:
            im = rec.images[id_von[n]]; uv, z, (W, H) = proj(rec, im, np.array([A3, B3]))
            if (z < 0.5).any(): continue
            if not ((uv[:, 0] > -0.2 * W).all() and (uv[:, 0] < 1.2 * W).all() and (uv[:, 1] > 0).all() and (uv[:, 1] < H).all()): continue
            Z["bilder_sicht"] += 1; s = nahe(segmente(lauf, det, id_von[n]), uv[0], uv[1]); seg_je[n] = s
            if len(s): Z["bilder_mit_seg"] += 1; Z["seg"] += len(s)
        for i, n in enumerate(namen):
            if n not in seg_je or not len(seg_je[n]): continue
            im1 = rec.images[id_von[n]]
            for j in nb[i]:
                m = namen[j]
                if m not in seg_je or not len(seg_je[m]): continue
                im2 = rec.images[id_von[m]]
                for s1 in seg_je[n]:
                    for s2 in seg_je[m]:
                        Z["paare"] += 1; l1 = G.Line2d(s1[:2], s1[2:]); l2 = G.Line2d(s2[:2], s2[2:])
                        iou = T.compute_epipolar_IoU(l1, im1, l2, im2); Z["iou_werte"].append(iou)
                        if iou < iou_th: continue
                        Z["iou_ok"] += 1; l3 = T.triangulate_line(l1, im1, l2, im2)
                        if l3 is None: continue
                        Z["tri_ok"] += 1; s_a = l3.sensitivity(im1); s_b = l3.sensitivity(im2); Z["sens_werte"].append(min(s_a, s_b))
                        if s_a > sens_th and s_b > sens_th: continue
                        Z["sens_ok"] += 1; P = np.array([np.asarray(l3.start).ravel(), np.asarray(l3.end).ravel()])
                        d = abstand_gerade(P, A3, B3)[0].max(); Z["fehler_cm"].append(round(100 * d, 1))
                        if d <= 0.6:                                  # Versatz der Mitte im Wandrahmen (z = Hoehe, w = Wandnormale), nur nahe Vorschlaege
                            mv = P.mean(0) - A3; Z["dz_cm"].append(100 * float(mv @ AX[1])); Z["dw_cm"].append(100 * float(mv @ AX[2]))
                        Z["vorschlag_5cm"] += int(d <= 0.05); Z["vorschlag_20cm"] += int(d <= 0.20)
        dfin = [abstand_gerade(s, A3, B3)[0].max() for s in Lfin]
        Z["endmodell_5cm"] = int(sum(d <= 0.05 for d in dfin)); Z["endmodell_20cm"] = int(sum(d <= 0.20 for d in dfin))
        for k in ("iou_werte", "sens_werte", "fehler_cm", "dz_cm", "dw_cm"):
            v = np.array(Z[k], float); Z[k] = dict(n=int(len(v)), median=round(float(np.median(v)), 3) if len(v) else None,
                                                    p10=round(float(np.percentile(v, 10)), 3) if len(v) else None, p90=round(float(np.percentile(v, 90)), 3) if len(v) else None)
        Z.pop("winkel_epi"); erg.append(Z)
        print(json.dumps({k: v for k, v in Z.items()}))
    json.dump(dict(lauf=str(lauf), iou_th=iou_th, sens_th=sens_th, kanten=erg), open(aus, "w"), indent=1)


if __name__ == "__main__":
    main()
