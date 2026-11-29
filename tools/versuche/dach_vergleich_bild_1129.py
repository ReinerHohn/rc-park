#!/usr/bin/env python3
"""dach_vergleich_bild_1129.py <objekt.json> <dach_punkte.json> <aus.jpg> name=STL ... - Bild Foto | <name1> | <name2> ... je Seite (Nord/Sued):
Dachausschnitt des Fotos, darin der Umriss jedes STL (Kamera aus messprotokoll/K-*.json) in Rot; Traufecken (dach_punkte.json) als Kreise im Fotofeld.
Seiten nach objekt.json seiten_konvention (+x Nord, -x Sued). Foto je Seite automatisch: Kamera der Traufecken-Triangulation mit Blickrichtung zur Seite, nah."""
import sys, os, json, glob, numpy as np, cv2, trimesh
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import dach_punkte as DP

oj, pj, aus = sys.argv[1:4]; stls = [a.split("=", 1) for a in sys.argv[4:]]
od = os.path.dirname(os.path.abspath(oj)); E = json.load(open(pj)); A = np.array(E["achse"]); SC = 87.0 / 1000.0
fotos = sorted({f for e in E["ecken"] for f in e.get("fotos", [])})
kams = {}
for f in fotos:
    k = json.load(open(os.path.join(od, "messprotokoll", f"K-{f}.json")))["kamera"]
    if not k.get("bild_datei") and not glob.glob(os.path.join(od, "../../../daten/fotos", glob.escape(f) + ".*")): continue
    R = cv2.Rodrigues(np.array(k["rvec"], float))[0]; t = np.array(k["t"], float)
    kams[f] = dict(R=R, t=t, f=k["f_px"], cx=k["cx"], cy=k["cy"], k1=float(k.get("k1") or 0), C=-R.T @ t, W0=(k.get("bild") or [2 * k["cx"], 2 * k["cy"]])[0], H0=(k.get("bild") or [2 * k["cx"], 2 * k["cy"]])[1],
                   bild=k.get("bild_datei") or glob.glob(os.path.join(od, "../../../daten/fotos", glob.escape(f) + ".*"))[0])
def wahl(sx):
    c = [(np.linalg.norm(k["C"][:2] - A), f) for f, k in kams.items() if sx * (k["C"][0] - A[0]) > 0.8 * np.linalg.norm(k["C"][:2] - A) and np.linalg.norm(k["C"][:2] - A) > 15]
    c = [q for q in c if 35 <= q[0] <= 200] or c; return max(c)[1] if c else None      # weit genug, dass die Dachflaeche gegen den Himmel steht
meshes = [(n, trimesh.load(p)) for n, p in stls]
zeilen = []
for seite, sx in (("Nord", 1), ("Sued", -1)):
    f = wahl(sx)
    if f is None: print("kein Foto fuer", seite); continue
    k = kams[f]; im = cv2.imread(k["bild"]); s = im.shape[1] / k["W0"]
    ec = np.array([e["P"] for e in E["ecken"]]); box = np.array([[A[0] + a, A[1] + b, z] for a in (-9, 9) for b in (-9, 9) for z in (34.0, 52.0)])
    u, v, _ = DP.proj(box, k, s); x0, x1 = int(max(0, u.min())), int(min(im.shape[1], u.max())); y0, y1 = int(max(0, v.min())), int(min(im.shape[0], v.max()))
    feld = [im[y0:y1, x0:x1].copy()]
    ue, ve, _ = DP.proj(ec, k, s)
    for a, b in zip(ue, ve): cv2.circle(feld[0], (int(a - x0), int(b - y0)), 8, (0, 255, 255), 2)
    for n, m in meshes:
        V = m.vertices * SC; uu, vv, zz = DP.proj(V, k, s); tri = np.stack([uu, vv], 1)[m.faces]; ok = (zz[m.faces] > 1).all(1)
        mk = np.zeros(im.shape[:2], np.uint8); cv2.fillPoly(mk, [p.round().astype(np.int32) for p in tri[ok]], 255)
        cs, _ = cv2.findContours(mk, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE); bild = im.copy(); cv2.drawContours(bild, cs, -1, (0, 0, 255), max(2, im.shape[1] // 500))
        feld.append(bild[y0:y1, x0:x1])
    h = 600; feld = [cv2.resize(b, (int(b.shape[1] * h / b.shape[0]), h)) for b in feld]
    for b, t in zip(feld, ["Foto " + f[-22:]] + [n for n, _ in meshes]): cv2.putText(b, f"{seite}: {t}", (8, 28), 0, 0.8, (255, 255, 0), 2)
    zeilen.append(np.hstack(feld))
w = max(z.shape[1] for z in zeilen); cv2.imwrite(aus, np.vstack([np.pad(z, ((0, 0), (0, w - z.shape[1]), (0, 0))) for z in zeilen]), [cv2.IMWRITE_JPEG_QUALITY, 85]); print("->", aus)
