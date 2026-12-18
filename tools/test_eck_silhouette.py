#!/usr/bin/env python3
"""test_eck_silhouette.py - Null-/Positivkontrolle fuer tools/eck_silhouette.py (18.12.2026, P0-C Eckumriss f00/f03), CPU, ~20 s.

Synthetischer Turm: Quader x in [-6, 0], y in [-6, 0], z 0..20, Ecke (0,0); OBEN (z >= 12) Absatz um A = 0,25 m auf beiden Wandseiten der Ecke
(x <= -A, y <= -A). Stein dunkel mit Rauschen, Himmel hell mit Verlauf. 10 Kameras im Bogen um die Ecke (beide Umriss-Seiten), 0,6-1,0 cm/px.
(1) NULLKONTROLLE: Modell = Wahrheit -> |Median delta| <= 1,5 cm je Band, Eckpunkt unten (0,0) und oben (-A,-A) je <= 2 cm.
(2) POSITIVKONTROLLE (Dosen): Modell ohne Absatz (Quader bis oben) -> oben delta > 0 und Eckpunkt aus den FOTO-Tangenten trotzdem (-A,-A) +-2 cm
    (das Mass kommt aus dem Foto, nicht aus dem Modell); Modell 0,10 m zu gross -> unten delta ~ +0,10..0,14 (Diagonale) erkannt.
(3) Unruhiger Hintergrund (Streifen statt Himmel) -> keine Beobachtung (verworfen, nie falsch gemessen)."""
import sys, os, tempfile, numpy as np, cv2
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import eck_silhouette as ES, flaeche_ortho as FO
import trimesh

A = 0.25; Z_ABSATZ = 12.0; ROT = []


def kamera(C, ziel, f=3000, W=1000, H=1400):
    z = ziel - C; z /= np.linalg.norm(z); x = np.cross(z, [0, 0, 1.0]); x /= np.linalg.norm(x); y = np.cross(z, x)
    R = np.vstack([x, y, z])
    return dict(rvec=cv2.Rodrigues(R)[0].ravel().tolist(), t=(-R @ C).tolist(), f_px=float(f), cx=W / 2, cy=H / 2, k1=0.0)


def kasten(x0, x1, y0, y1, z0, z1):
    b = trimesh.creation.box(extents=[x1 - x0, y1 - y0, z1 - z0]); b.apply_translation([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2]); return b


def turm(absatz, gross=0.0):
    u = kasten(-6, gross, -6, gross, 0, Z_ABSATZ); a = absatz
    o = kasten(-6, gross - a, -6, gross - a, Z_ABSATZ, 20)
    return trimesh.util.concatenate([u, o])


def rendern(cam, mesh, rng, streifen=False):
    W, H = int(cam["cx"] * 2), int(cam["cy"] * 2); R = cv2.Rodrigues(np.array(cam["rvec"]))[0]; C = -R.T @ np.array(cam["t"])
    jj, ii = np.meshgrid(np.arange(W) + 0.5, np.arange(H) + 0.5)
    D = (np.stack([(jj - cam["cx"]) / cam["f_px"], (ii - cam["cy"]) / cam["f_px"], np.ones_like(jj)], -1) @ R).reshape(-1, 3)
    hit = mesh.ray.intersects_any(np.broadcast_to(C, D.shape), D).reshape(H, W)
    img = np.zeros((H, W, 3), np.float32)
    himmel = np.array([235, 215, 200], np.float32) - (ii[..., None] / H) * np.array([10, 10, 5], np.float32)
    if streifen: himmel = himmel * (0.55 + 0.45 * (np.sin(jj / 3.0)[..., None] > 0))
    img[:] = himmel; img[hit] = np.array([60, 70, 110], np.float32)
    img += rng.normal(0, 3, img.shape).astype(np.float32)
    return np.clip(img, 0, 255).astype(np.uint8)


def szene(tmp, wahr, rng, streifen=False):
    cams = {}
    for i, ang in enumerate(np.r_[np.linspace(100, 165, 5), np.linspace(285, 350, 5)]):          # Grundriss-Winkel Ecke -> Kamera (Grad)
        a = np.radians(ang); C = np.array([28 * np.cos(a) + 0.0, 28 * np.sin(a), 1.5]); cam = kamera(C, np.array([0, 0, 12.0]))
        p = os.path.join(tmp, f"k{i}.png"); cv2.imwrite(p, rendern(cam, wahr, rng, streifen)); cams[f"k{i}"] = (cam, p)
    return cams


def pruefe(name, ok, txt):
    print(("OK  " if ok else "ROT ") + name + ": " + txt)
    if not ok: ROT.append(name)


def main():
    rng = np.random.default_rng(1); tmp = tempfile.mkdtemp(prefix="ecksil_")
    obj = os.path.join(tmp, "objekt.json"); open(obj, "w").write('{"stl_massstab": 87}')
    wahr = turm(A); cams = szene(tmp, wahr, rng)
    # (1) Nullkontrolle: Modell = Wahrheit
    E = ES.messen(obj, None, (0.0, 0.0), 6, 18, 1.0, mpp_max=0.015, cams=cams, mesh=turm(A), log=lambda *x: None)
    B = E["beobachtungen"]; d_u = [b["delta"] for b in B if b["z"] < Z_ABSATZ - 0.5]; d_o = [b["delta"] for b in B if b["z"] > Z_ABSATZ + 0.5]
    pruefe("null_beob", len(set(b["foto"] for b in B)) >= 8, f"{len(B)} Beobachtungen aus {len(set(b['foto'] for b in B))} Fotos")
    pruefe("null_delta", bool(d_u) and bool(d_o) and abs(np.median(d_u)) <= 0.015 and abs(np.median(d_o)) <= 0.015,
           f"Median delta unten {np.median(d_u) if d_u else None}, oben {np.median(d_o) if d_o else None}")
    eu = ES.eckpunkt(B, (0, 0), 6, Z_ABSATZ - 0.5); eo = ES.eckpunkt(B, (0, 0), Z_ABSATZ + 0.5, 18.1)
    pruefe("null_eckpunkt", eu is not None and eo is not None and np.hypot(eu["x"], eu["y"]) <= 0.02 and np.hypot(eo["x"] + A, eo["y"] + A) <= 0.02,
           f"unten {eu and (eu['x'], eu['y'])}, oben {eo and (eo['x'], eo['y'])} (Soll (0,0) / ({-A},{-A}))")
    # (2) Positivkontrolle: Modell ohne Absatz -> oben delta > 0, Foto-Eckpunkt oben trotzdem (-A,-A)
    E2 = ES.messen(obj, None, (0.0, 0.0), 6, 18, 1.0, mpp_max=0.015, cams=cams, mesh=turm(0.0), log=lambda *x: None)
    B2 = E2["beobachtungen"]; d_o2 = [b["delta"] for b in B2 if b["z"] > Z_ABSATZ + 0.5]
    eo2 = ES.eckpunkt(B2, (0, 0), Z_ABSATZ + 0.5, 18.1)
    pruefe("dosis_absatz", bool(d_o2) and np.median(d_o2) > 0.2 and eo2 is not None and np.hypot(eo2["x"] + A, eo2["y"] + A) <= 0.02,
           f"Median delta oben {np.median(d_o2) if d_o2 else None} (Soll ~{A * 1.41:.2f} diagonal), Foto-Eckpunkt oben {eo2 and (eo2['x'], eo2['y'])}")
    E3 = ES.messen(obj, None, (0.0, 0.0), 6, 11, 1.0, mpp_max=0.015, cams=cams, mesh=turm(A, gross=0.10), log=lambda *x: None)
    d3 = [b["delta"] for b in E3["beobachtungen"]]
    pruefe("dosis_10cm", bool(d3) and 0.08 <= np.median(d3) <= 0.16, f"Modell 0,10 m zu gross: Median delta {np.median(d3) if d3 else None}")
    # (3) unruhiger Hintergrund -> keine Beobachtung
    cams_s = szene(tmp, wahr, rng, streifen=True)
    E4 = ES.messen(obj, None, (0.0, 0.0), 6, 18, 1.0, mpp_max=0.015, cams=cams_s, mesh=turm(A), log=lambda *x: None)
    pruefe("streifen_verworfen", len(E4["beobachtungen"]) == 0 and E4["zaehlung"]["verworfen"] > 0,
           f"{len(E4['beobachtungen'])} Beobachtungen, verworfen {E4['zaehlung']['verworfen']}")
    print("ERGEBNIS: " + ("alle gruen" if not ROT else "ROT " + ", ".join(ROT)))
    sys.exit(1 if ROT else 0)


if __name__ == "__main__":
    main()
