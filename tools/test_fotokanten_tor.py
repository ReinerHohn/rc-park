#!/usr/bin/env python3
"""test_fotokanten_tor.py - BEWEIS (bekannte Wahrheit) fuer tools/fotokanten_tor.py, synthetisch, CPU (embreex, venv-seg), ~20 s.

Wahrheit = Turm (Quader 8 x 8 x 20 m) + Laterne (Quader 2 x 2 x 3 m) direkt auf dem Dach. "Fotos" werden aus der Wahrheit gerendert (Schattierung nach
Normale, Himmel blau), Himmelsmaske = leer in der Wahrheit - also NICHT aus dem zu pruefenden Modell (keine Zirkularitaet). 6 Kameras rundum.
  T1 Identitaet: Modell = Wahrheit -> alle Kantenmasse ~0 px, rc 0 nach --schwelle_setzen/--fortschreiben, erneuter Lauf rc 0 (Nullkontrolle gleich).
  T2 Rot-Probe Lage: Modell 0,5 m seitlich verschoben -> RUECKSCHRITT rc 6.
  T3 Rot-Probe schwebende Laterne: Laterne 1,2 m ueber dem Dach -> Luecke an der Laterne (luecke_cm > 25 cm; Wahrheit: keine) + RUECKSCHRITT in einer Zelle z >= 20 m.
  T4 Rot-Probe zu niedrig: Turm 3 m niedriger -> fehlt_cm (Fotoumriss ueber dem Modell) > 100 cm in einer Dachzelle.
  T5 Gruppennamen aus der Geometrie (Seite + Hoehenband), keine Handzonen; Schwelle mit Herleitung in der Bestwert-Datei.
"""
import sys, os, json, math, tempfile, shutil
import numpy as np, cv2, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fotokanten_tor as FT

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text)
    if not ok: F.append(text)


def turm(laterne_dz=0.0, hoehe=20.0, dx=0.0):
    a = trimesh.creation.box(extents=[8, 8, hoehe]); a.apply_translation([dx, 0, hoehe / 2])
    b = trimesh.creation.box(extents=[2, 2, 3]); b.apply_translation([dx, 0, hoehe + 1.5 + laterne_dz])
    return trimesh.util.concatenate([a, b])


def kamera(C, T=(0, 0, 12.0), f=700.0, W=800, H=600):
    C = np.asarray(C, float); fw = np.asarray(T, float) - C; fw /= np.linalg.norm(fw)
    r = np.cross(fw, [0, 0, 1.0]); r /= np.linalg.norm(r); d = np.cross(fw, r); R = np.vstack([r, d, fw]); t = -R @ C
    return dict(rvec=cv2.Rodrigues(R)[0].ravel().tolist(), t=t.tolist(), f_px=f, cx=W / 2, cy=H / 2, k1=0.0, bild=[W, H], sfm_guete={"klasse": "gut"},
                rahmen_verschiebung=[0, 0, 0])


def foto(mesh, k):
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    R, _ = cv2.Rodrigues(np.array(k["rvec"])); W, H = k["bild"]
    O, D, _ = FT.strahlen(R, np.array(k["t"]), k["f_px"], k["cx"], k["cy"], W, H)
    fid = RayMeshIntersector(mesh).intersects_first(O, D).reshape(H, W); hit = fid >= 0
    n = np.asarray(mesh.face_normals)[fid[hit]]; hell = 60 + 160 * np.abs(n @ np.array([0.5, 0.3, 0.8]) / np.linalg.norm([0.5, 0.3, 0.8]))
    im = np.zeros((H, W, 3), np.uint8); im[:] = (215, 160, 110); im[hit] = hell[:, None].astype(np.uint8)
    im = cv2.GaussianBlur(im, (3, 3), 0); return im, ~hit


def main():
    tmp = __import__("pfade").temp_ordner(prefix="fktor_test_")
    try:
        od = os.path.join(tmp, "modelle", "t"); os.makedirs(os.path.join(od, "messprotokoll")); os.makedirs(os.path.join(od, "audit", "himmel_cache"))
        fd = os.path.join(tmp, "daten", "t", "fotos"); os.makedirs(fd); os.makedirs(os.path.join(tmp, "modelle", "stl"))
        obj = dict(name="t", stl="modelle/stl/t.stl", stl_massstab=1000, zentrierung="achse", masstabelle="modelle/t/m.json", fotos_dir="daten/t/fotos",
                   seiten_konvention={"+x": "Nord", "-x": "Sued", "+y": "West", "-y": "Ost"}, rahmen_wand=dict(u0=-4, u1=4, v0=-4, v1=4))
        op = os.path.join(od, "objekt.json"); json.dump(obj, open(op, "w"))
        wahr = turm()
        for i in range(6):
            az = 2 * math.pi * i / 6 + 0.3; C = [40 * math.cos(az), 40 * math.sin(az), 3.0 + 25 * (i % 2)]               # unten + erhoeht (Spalt unter der Laterne sieht nur die erhoehte)
            k = kamera(C); nr = f"k{i}"; json.dump({"kamera": k}, open(os.path.join(od, "messprotokoll", f"K-{nr}.json"), "w"))
            im, sky = foto(wahr, k); cv2.imwrite(os.path.join(fd, f"{nr}.png"), im)
            cv2.imwrite(os.path.join(od, "audit", "himmel_cache", f"umriss_{nr}.png"), sky.astype(np.uint8) * 255)
        best = os.path.join(tmp, "best.json")
        def lauf(m, *zus):
            p = os.path.join(tmp, "modelle", "stl", "m.stl"); m.export(p); aus = os.path.join(tmp, "aus.json")
            rc = FT.main([op, "--stl", p, "--root", tmp, "--best", best, "--aus", aus, "--kameras", "6", "--breite", "800", "--min_px", "8", "--min_kam", "3", *zus])
            return rc, json.load(open(aus))
        rc, e = lauf(wahr, "--schwelle_setzen", "--fortschreiben")
        med = [r["wert_px"] for g in e["gruppen"].values() for m_, r in g["masse"].items() if m_ in ("kanten_cm", "umriss_cm")]
        pruef(len(med) > 5 and np.median(med) < 1.5, f"T1 Identitaet: Median Kanten/Umriss {np.median(med) if med else None} px < 1,5 ({len(med)} Werte)")
        b = json.load(open(best))
        pruef("schwelle" in b and all("herleitung" in v for v in b["schwelle"].values()), "T5 Schwelle mit Herleitung in der Bestwert-Datei")
        namen = list(e["gruppen"])
        pruef(all(n.split()[0] in ("Nord", "Sued", "West", "Ost") and " z" in n for n in namen), f"T5 Gruppennamen aus Seite + Hoehenband ({namen[:2]})")
        rc, e = lauf(wahr)
        lu0 = [g["masse"]["luecke_cm"]["wert"] for g in e["gruppen"].values() if "luecke_cm" in g["masse"]]
        pruef(not any(v > 10 for v in lu0), f"T3 Gegenprobe: Wahrheit ohne Luecke > 10 cm ({lu0[:3]})")
        pruef(rc == 0 and not e["rueckschritt"], f"T1 Nullkontrolle: Wahrheit gegen eigenen Bestwert rc {rc}, Rueckschritte {len(e['rueckschritt'])}")
        rc, e = lauf(turm(dx=0.5))
        pruef(rc == FT.RC_RUECK and len(e["rueckschritt"]) >= 2, f"T2 Rot-Probe 0,5 m seitlich: rc {rc} (6 erwartet), {len(e['rueckschritt'])} Zellen schlechter")
        rc, e = lauf(turm(laterne_dz=1.2))
        lu = [(n, g["masse"]["luecke_cm"]["wert"]) for n, g in e["gruppen"].items() if "luecke_cm" in g["masse"]]
        pruef(any(v > 25 for _, v in lu), f"T3 schwebende Laterne (Spalt 1,2 m, von unten teils verdeckt): Luecke > 25 cm gemessen {lu[:3]}")
        pruef(any(float(r["gruppe"].split(" z")[1].split("-")[0]) >= 20 for r in e["rueckschritt"]), f"T3 Rueckschritt oben (z>=20): {[r['gruppe'] for r in e['rueckschritt']][:4]}")
        rc, e = lauf(turm(hoehe=17.0))
        fe = [(n, g["masse"]["fehlt_cm"]["wert"]) for n, g in e["gruppen"].items() if "fehlt_cm" in g["masse"]]
        pruef(any(v > 100 for _, v in fe), f"T4 zu niedrig (3 m): fehlende Form gemessen {fe[:3]}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("ALLE OK" if not F else f"{len(F)} FEHLER"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
