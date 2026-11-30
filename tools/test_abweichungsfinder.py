#!/usr/bin/env python3
"""test_abweichungsfinder.py - BEWEIS (bekannte Wahrheit) fuer tools/abweichungsfinder.py, synthetisch, CPU (embreex, venv-seg), ohne SegFormer.

Wahrheit = Turm (Quader 8 x 8 x 20 m) + Haube (Kegel r 2,5 m, h 4 m) auf dem Dach + Band (Vorsprung 0,4 m bei z 10). "Fotos" aus der Wahrheit gerendert
(Schattierung nach Normale, Himmel blau), Himmelsmaske = leer in der Wahrheit (nicht aus dem Modell). 8 Kameras rundum, unten + erhoeht.
  T1 Nullkontrolle: Modell = Wahrheit -> keine Befunde mit Schwere > 0,5 (Fehlalarm).
  T2 Formklasse/fehlt: Haube fehlt (Dach flach) -> Befund fehlt_umriss oben (z >= 20), >= 3 Fotos.
  T3 zu viel: Turm 2 m hoeher -> Befund zuviel_umriss oben.
  T4 Band fehlt -> Befund fehlt_kante bei z ~10 (Kante im Foto, nicht im Modell).
  T5 Reihenfolge: in T2 steht der Hauben-Befund unter den ersten 3 (kleines Teil nicht untergewichtet).
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_abweichungsfinder.py   (~30 s)
"""
import sys, os, json, math, shutil
import numpy as np, cv2, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fotokanten_tor as FT
import abweichungsfinder as AF

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


def turm(haube=True, hoehe=20.0, band=True):
    T = [trimesh.creation.box(extents=[8, 8, hoehe])]; T[0].apply_translation([0, 0, hoehe / 2])
    if band:
        b = trimesh.creation.box(extents=[8.8, 8.8, 0.6]); b.apply_translation([0, 0, 10.0]); T.append(b)
    if haube:
        k = trimesh.creation.cone(radius=2.5, height=4.0, sections=24); k.apply_translation([0, 0, hoehe]); T.append(k)
    return trimesh.util.concatenate(T)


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
    im[-40:] = (90, 100, 95)                                                                     # Boden unten (Himmelsbereinigung: Bauwerk steht auf dem Boden)
    return cv2.GaussianBlur(im, (3, 3), 0), ~hit & (np.arange(H)[:, None] < H - 40)


def main():
    tmp = __import__("pfade").temp_ordner(prefix="abwf_test_")
    try:
        od = os.path.join(tmp, "modelle", "t"); os.makedirs(os.path.join(od, "messprotokoll")); os.makedirs(os.path.join(od, "audit", "himmel_cache"))
        fd = os.path.join(tmp, "daten", "t", "fotos"); os.makedirs(fd); os.makedirs(os.path.join(tmp, "modelle", "stl"))
        obj = dict(name="t", stl="modelle/stl/t.stl", stl_massstab=1000, zentrierung="achse", masstabelle="modelle/t/m.json", fotos_dir="daten/t/fotos",
                   seiten_konvention={"+x": "Nord", "-x": "Sued", "+y": "West", "-y": "Ost"}, rahmen_wand=dict(u0=-4, u1=4, v0=-4, v1=4))
        op = os.path.join(od, "objekt.json"); json.dump(obj, open(op, "w"))
        # Abdeckungskarte (T7): Band ist gebaut und sichtbar, 'Spitze' z 26-28 steht in elemente.json, das Modell hat dort nichts -> UNGEPRUEFT ROT
        json.dump([dict(element="Band z 9.7-10.3", z0=9.7, z1=10.3), dict(element="Spitze z 26-28", z0=26.0, z1=28.0)], open(os.path.join(od, "elemente.json"), "w"))
        wahr = turm()
        for i in range(8):
            az = 2 * math.pi * i / 8 + 0.3; C = [40 * math.cos(az), 40 * math.sin(az), 3.0 + 20 * (i % 2)]
            k = kamera(C); nr = f"k{i}"; json.dump({"kamera": k}, open(os.path.join(od, "messprotokoll", f"K-{nr}.json"), "w"))
            im, sky = foto(wahr, k); cv2.imwrite(os.path.join(fd, f"{nr}.png"), im)
            cv2.imwrite(os.path.join(od, "audit", "himmel_cache", f"umriss_{nr}.png"), sky.astype(np.uint8) * 255)
        def lauf(m, name):
            p = os.path.join(tmp, "modelle", "stl", name + ".stl"); m.export(p)
            rc = AF.main([op, "--stl", p, "--root", tmp, "--aus", os.path.join(tmp, "aus"), "--name", name, "--kameras", "8", "--breite", "800", "--ohne_seg", "--bilder", "2"])
            e = json.load(open(os.path.join(tmp, "aus", name, "abweichungen.json")))
            return rc, e["befunde"]
        # T6 (Befund 30.11.: aus dem Cache gelesene Klassennamen hatten Text-Schluessel -> Stoerer-/Gebaeudemaske leer, fehlt_umriss nie moeglich)
        sd = os.path.join(tmp, "seg"); os.makedirs(sd); json.dump({"1": "building", "4": "tree"}, open(os.path.join(sd, "namen.json"), "w"))
        cv2.imwrite(os.path.join(sd, "k0.png"), np.zeros((4, 4), np.uint8))
        nm = AF.seg_rechnen([{"nr": "k0"}], sd, 800)
        pruef(nm.get(4) == "tree" and all(isinstance(k_, int) for k_ in nm), f"T6 SegFormer-Cache: Klassenschluessel int ({list(nm)[:3]})")
        rc, B = lauf(wahr, "null")
        schwer = [b for b in B if b["schwere"] > 0.5]
        pruef(rc == 0 and not schwer, f"T1 Nullkontrolle: rc {rc}, {len(B)} Befunde, davon Schwere > 0,5: {[(b['art'], b['mitte'], b['schwere']) for b in schwer][:3]}")
        A = {z["element"].split("_")[0]: z for z in json.load(open(os.path.join(tmp, "aus", "null", "abweichungen.json")))["abdeckung"]}
        ba, sp = A.get("band"), A.get("spitze")
        pruef(bool(ba) and ba["fotos_messen"] >= 3 and ba["urteil"] != "UNGEPRUEFT ROT" and bool(sp) and sp["urteil"] == "UNGEPRUEFT ROT"
              and any(b["art"] == "ungeprueft" and b["element"] == sp["element"] for b in B),
              f"T7 Abdeckung: Band {ba and (ba['urteil'], ba['fotos_messen'])}, Spitze {sp and (sp['urteil'], sp['grund'])}")
        rc, B = lauf(turm(haube=False), "ohne_haube"); B = [b for b in B if b["art"] != "ungeprueft"]
        oben = [i for i, b in enumerate(B) if b["art"] == "fehlt_umriss" and b["mitte"][2] >= 19.5 and b["n_fotos"] >= 3]
        pruef(bool(oben), f"T2 Haube fehlt -> fehlt_umriss oben: {[(b['art'], b['mitte'][2], b['n_fotos']) for b in B][:4]}")
        pruef(bool(oben) and oben[0] < 3, f"T5 Hauben-Befund unter den ersten 3 (Rang {oben[0] + 1 if oben else None})")
        rc, B = lauf(turm(hoehe=22.0), "zu_hoch")
        pruef(any(b["art"] == "zuviel_umriss" and b["mitte"][2] >= 19.5 for b in B), f"T3 Turm 2 m zu hoch -> zuviel_umriss oben: {[(b['art'], b['mitte'][2]) for b in B][:4]}")
        rc, B = lauf(turm(band=False), "ohne_band")
        pruef(any(b["art"] in ("fehlt_kante", "versetzt") and 8.5 <= b["mitte"][2] <= 11.5 for b in B), f"T4 Band fehlt -> fehlt_kante z~10: {[(b['art'], b['mitte'][2]) for b in B][:5]}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("ALLE OK" if not F else f"{len(F)} FEHLER"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
