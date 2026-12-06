#!/usr/bin/env python3
"""test_abweichung_flaeche.py - BEWEIS (bekannte Wahrheit) fuer die FLAECHENPRUEFUNG des Abweichungsfinders (05.12.2026, Coordinator: Abweichungen
OHNE scharfe Fotokante - Vertiefung, Verbeulung, Schattierung - generisch finden, ohne Elementliste, ohne Sonderregel).

Synthetisch, CPU (embreex, venv-seg), ohne SegFormer. Wahrheit = Turm 8 x 8 x 20 m, auf der +x-Seite eine WEICHE MULDE (Kosinusprofil, Tiefe 0,35 m,
Radius 1,4 m, Mitte y 0 z 12, kein Knick > 15 Grad -> keine Modell-/Fotokante), auf der -y-Seite eine gleich grosse FARBSCHEIBE (Albedo 0,5, eben).
Fotos: Lambert mit Umgebungslicht, JE FOTO EINE ANDERE SONNE (Fotos zu verschiedenen Zeiten), sRGB-Gamma. Modell = glatter Quader.
  F1 Mulde (keine scharfe Kante) -> Befund art 'flaeche_normale' an der Mulde (<= 1,5 m), >= 3 Fotos.
  F2 Farbscheibe (Albedo, eben) -> KEIN 'flaeche_normale' an der Scheibe (Albedo erklaert den Rest, Normale nicht).
  F3 Nullkontrolle: Modell = Wahrheit (mit Mulde) -> KEIN 'flaeche_normale' mit Schwere > 0,5 irgendwo.
  F4 gleiche Sonne in allen Fotos -> Farbscheibe weiter KEIN 'flaeche_normale', nichts ausserhalb der Mulde. (Erwartung zuerst 'auch Mulde unbestimmt';
     gemessen: Mulde bleibt sichtbar ueber die Parallaxe der 0,35 m tiefen Flaeche - eine echte Formabweichung, Farbe hat keine Parallaxe.)
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_abweichung_flaeche.py   (~40 s). rc 0 gruen, 1 rot.
"""
import sys, os, json, math, shutil
import numpy as np, cv2, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fotokanten_tor as FT
import abweichungsfinder as AF
from test_abweichungsfinder import kamera

F = []
def pruef(ok, text):
    print(("ok     " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)

MULDE = np.array([4.0, 0.0, 12.0]); SCHEIBE = np.array([0.0, -4.0, 12.0]); RM = 1.4


def turm(mulde=True):
    b = trimesh.creation.box(extents=[8, 8, 20]); b.apply_translation([0, 0, 10])
    keep = ~(np.asarray(b.face_normals)[:, 0] > 0.9)                                        # +x-Seite ersetzen durch Gitter
    teile = [trimesh.Trimesh(b.vertices, b.faces[keep], process=False)]
    ys, zs = np.linspace(-4, 4, 81), np.linspace(0, 20, 201); Y, Z = np.meshgrid(ys, zs)
    r = np.hypot(Y - MULDE[1], Z - MULDE[2]); tief = np.where(r < RM, 0.35 * 0.5 * (1 + np.cos(np.pi * r / RM)), 0.0) if mulde else 0 * r
    V = np.stack([4.0 - tief, Y, Z], -1).reshape(-1, 3); nz, ny = len(zs), len(ys); f = []
    for i in range(nz - 1):
        for j in range(ny - 1):
            a, b_, c, d = i * ny + j, i * ny + j + 1, (i + 1) * ny + j, (i + 1) * ny + j + 1
            f += [[a, b_, d], [a, d, c]]
    g = trimesh.Trimesh(V, np.array(f), process=False)
    if (g.face_normals[:, 0] < 0).mean() > 0.5: g.invert()
    teile.append(g)
    return trimesh.util.concatenate(teile)


def foto(mesh, k, sonne):
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    R, _ = cv2.Rodrigues(np.array(k["rvec"])); W, H = k["bild"]
    O, D, _ = FT.strahlen(R, np.array(k["t"]), k["f_px"], k["cx"], k["cy"], W, H)
    fid = RayMeshIntersector(mesh).intersects_first(O, D).reshape(H, W); hit = fid >= 0
    n = np.asarray(mesh.face_normals)[fid[hit]]
    Dh = D.reshape(H, W, 3)[hit]; tt = ((np.asarray(mesh.triangles[:, 0])[fid[hit]] - O[0]) * n).sum(1) / (Dh * n).sum(1); P = O[0] + Dh * tt[:, None]
    alb = np.where((np.abs(P[:, 1] - SCHEIBE[1]) < 0.05) & (np.hypot(P[:, 0] - SCHEIBE[0], P[:, 2] - SCHEIBE[2]) < RM), 0.5, 0.9)
    lin = alb * (0.22 + 0.78 * np.clip(n @ sonne, 0, None))
    im = np.zeros((H, W, 3), np.uint8); im[:] = (215, 160, 110)
    im[hit] = (255 * np.clip(lin, 0, 1) ** (1 / 2.2))[:, None].astype(np.uint8)
    unten = np.zeros((H, W), bool); unten[-40:] = True; im[unten & ~hit] = (90, 100, 95)    # Boden nur neben dem Bauwerk (kein Verdecker auf dem Sockel)
    return cv2.GaussianBlur(im, (3, 3), 0), ~hit & (np.arange(H)[:, None] < H - 40)


def main():
    tmp = __import__("pfade").temp_ordner(prefix="abwfl_test_")
    try:
        od = os.path.join(tmp, "modelle", "t"); os.makedirs(os.path.join(od, "messprotokoll")); os.makedirs(os.path.join(od, "audit", "himmel_cache"))
        fd = os.path.join(tmp, "daten", "t", "fotos"); os.makedirs(fd); os.makedirs(os.path.join(tmp, "modelle", "stl"))
        obj = dict(name="t", stl="modelle/stl/t.stl", stl_massstab=1000, zentrierung="achse", masstabelle="modelle/t/m.json", fotos_dir="daten/t/fotos",
                   seiten_konvention={"+x": "Nord", "-x": "Sued", "+y": "West", "-y": "Ost"}, rahmen_wand=dict(u0=-4, u1=4, v0=-4, v1=4))
        op = os.path.join(od, "objekt.json"); json.dump(obj, open(op, "w"))
        wahr = turm()
        N_K = 16
        def fotos(welt, gleiche_sonne=False):
            for i in range(N_K):
                az = 2 * math.pi * i / N_K + 0.2; C = [30 * math.cos(az), 30 * math.sin(az), 3.0 + 12 * (i % 2)]
                k = kamera(C, T=(0, 0, 11.0)); nr = f"k{i}"; json.dump({"kamera": k}, open(os.path.join(od, "messprotokoll", f"K-{nr}.json"), "w"))
                # Sonne je Foto anders (Aufnahmezeit): Azimut um die Kamera herum +-70 Grad, Hoehe 20..60 Grad
                sa = 0.6 if gleiche_sonne else az + math.radians(70) * math.sin(2.3 * i + 0.5); se = math.radians(35 if gleiche_sonne else 20 + 40 * ((i * 7) % 5) / 4)
                s = np.array([math.cos(se) * math.cos(sa), math.cos(se) * math.sin(sa), math.sin(se)])
                im, sky = foto(welt, k, s); cv2.imwrite(os.path.join(fd, f"{nr}.png"), im)
                cv2.imwrite(os.path.join(od, "audit", "himmel_cache", f"umriss_{nr}.png"), sky.astype(np.uint8) * 255)
        def lauf(m, name):
            p = os.path.join(tmp, "modelle", "stl", name + ".stl"); m.export(p)
            rc = AF.main([op, "--stl", p, "--root", tmp, "--aus", os.path.join(tmp, "aus"), "--name", name, "--kameras", str(N_K), "--breite", "800", "--ohne_seg", "--bilder", "0", "--flaeche"])
            return rc, json.load(open(os.path.join(tmp, "aus", name, "abweichungen.json")))["befunde"]
        def nah(B, Pz, art=None, r=1.5):
            return [b for b in B if b["art"] != "ungeprueft" and (art is None or b["art"] == art) and np.linalg.norm(np.array(b["mitte"]) - Pz) <= r]
        fotos(wahr)
        glatt = trimesh.creation.box(extents=[8, 8, 20]); glatt.apply_translation([0, 0, 10])
        rc, B = lauf(glatt, "glatt")
        print("   Befunde an der Mulde (alle Arten):", [(b["art"], b["mitte"], b["n_fotos"], b["schwere"]) for b in nah(B, MULDE)][:4])
        m_ = nah(B, MULDE, "flaeche_normale")
        pruef(rc == 0 and bool(m_) and m_[0]["n_fotos"] >= 3, f"F1 weiche Mulde ohne Kante -> flaeche_normale: {[(b['mitte'], b['n_fotos'], b['schwere'], b.get('normale_grad')) for b in m_][:3]}")
        s_ = nah(B, SCHEIBE, "flaeche_normale")
        pruef(not s_, f"F2 Farbscheibe (Albedo) -> kein flaeche_normale: {[(b['mitte'], b['schwere'], b.get('normale_grad')) for b in s_][:3]}")
        fl_ = [(b["mitte"], b["schwere"], b.get("normale_grad")) for b in B if b["art"] == "flaeche_normale"]
        print("   alle flaeche_normale (glatt):", fl_[:6])
        rc, B = lauf(wahr, "null")
        z_ = [(b["mitte"], b["schwere"], b.get("normale_grad")) for b in B if b["art"] == "flaeche_normale" and b["schwere"] > 0.5]
        pruef(rc == 0 and not z_, f"F3 Nullkontrolle Modell = Wahrheit -> kein flaeche_normale > 0,5: {z_[:3]}")
        fotos(wahr, gleiche_sonne=True)
        rc, B = lauf(glatt, "eine_sonne")
        e_ = [(b["mitte"], b["schwere"]) for b in B if b["art"] == "flaeche_normale" and np.linalg.norm(np.array(b["mitte"]) - MULDE) > 1.5]
        pruef(rc == 0 and not e_, f"F4 gleiche Sonne in allen Fotos -> kein flaeche_normale an Farbscheibe/sonstwo: {e_[:3]}")
        m4 = nah(B, MULDE, "flaeche_normale")
        print(f"   (Info F4) Mulde bei gleicher Sonne: {[(b['mitte'], b['schwere']) for b in m4]} - wenn gefunden, dann ueber die PARALLAXE "
              "(Muldenrand liegt 0,35 m hinter der Modellflaeche, jede Ansicht bildet ihn auf eine andere Modellstelle ab), nicht ueber das Licht")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("ALLE OK" if not F else f"{len(F)} FEHLER"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
