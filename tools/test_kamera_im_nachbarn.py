#!/usr/bin/env python3
"""test_kamera_im_nachbarn.py - Verdecker-Netz der LoD2-Nachbarn, wenn die SfM-Kamera IM Grundriss eines Nachbarn steht (17.12.2026, TOR186/187/102).

Befund (Schwabentor-1122 West f03, Kasten z 34): die schaerfste Aufnahme online_orig__od_03 (12,5 mm/px, Sonne) zeigt den Kasten frei (Bild
crops/online_orig__od_03.jpg im Bericht), fassade_ortho verwarf aber alle Zellen: die Kamera steht laut SfM 1 m hinter der Strassenfront des
LoD2-Nachbarn DEBW_0010007Tvdx (Klotzmodell ohne Arkade/Fenster, Kamerastandort +- 1-2 m), jeder Sichtstrahl traf diese Front nach 1,0 m.
30 von 1071 Messkameras stehen so (2,8 %). KLASSE: ein Verdecker, in dessen Huelle die Kamera steht, kann nicht verdecken - sonst zeigte das Foto
Innenraum statt Turm; LoD2 kennt Arkaden, Durchgaenge, Fenster nicht. Verdeckung durch ANDERE Nachbarn bleibt.

Prueft ohne GPU und ohne Fotos (Attrappe: Wand, Nachbar A um die Kamera, Nachbar B zwischen Kamera und Wand):
  1) nachbarn_um_kamera findet A (Grundriss + unter Dachhoehe), nicht B; Kamera ueber dem Dach oder ausserhalb -> leer
  2) alter Weg (ganzes Netz): alle Strahlen zur Wand verdeckt (das war der Fehler)
  3) neuer Weg (verdecker_fuer_kamera): Wand sichtbar, AUSSER hinter B (echte Verdeckung bleibt), Dreiecksnummern unveraendert
  4) verdecker_saum behaelt die Gebaeudezuordnung je Dreieck
  /media/oem/scan/venv-seg/bin/python -I tools/test_kamera_im_nachbarn.py   -> rc 0 = alles gut
"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trimesh
import fassade_ortho as FO


def kiste(x0, x1, y0, y1, z0, z1):
    b = trimesh.creation.box(extents=[x1 - x0, y1 - y0, z1 - z0]); b.apply_translation([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2]); return b


def main():
    fehler = []
    def pruef(ok, text): print(("OK   " if ok else "FEHL ") + text); ok or fehler.append(text)

    wand = kiste(-5, 5, -2, 0, 0, 20)                                        # eigenes Gebaeude (Messkoerper), Wand bei y = 0, Normale +y
    A = kiste(-3, 3, 8, 12, 0, 6); B = kiste(1, 3, 4, 5, 0, 30)              # A: Kamera steht darin (Arkade/Klotz), B: echter Verdecker rechts
    nb = trimesh.util.concatenate([A, B])
    nb.metadata["gebaeude_je_dreieck"] = np.r_[np.zeros(len(A.faces), int), np.ones(len(B.faces), int)]
    nb.metadata["gebaeude"] = [dict(id="A", boden=[np.array([[-3, 8], [3, 8], [3, 12], [-3, 12.0]])], zmax=6.0),
                               dict(id="B", boden=[np.array([[1, 4], [3, 4], [3, 5], [1, 5.0]])], zmax=30.0)]
    C = np.array([0.0, 9.0, 1.5])
    if not hasattr(FO, "nachbarn_um_kamera") or not hasattr(FO, "verdecker_fuer_kamera"):
        pruef(False, "fassade_ortho kennt nachbarn_um_kamera / verdecker_fuer_kamera nicht (Kamera im LoD2-Nachbarn verdeckt alles)")
        print(f"{len(fehler)} FEHLER"); return 1
    pruef(FO.nachbarn_um_kamera(nb, C) == (0,), f"Kamera im Grundriss von A unter dessen Dach -> {FO.nachbarn_um_kamera(nb, C)}")
    pruef(FO.nachbarn_um_kamera(nb, np.array([0.0, 9.0, 7.0])) == (), "Kamera ueber dem Dach von A -> kein Ausschluss")
    pruef(FO.nachbarn_um_kamera(nb, np.array([0.0, 6.0, 1.5])) == (), "Kamera ausserhalb aller Grundrisse -> kein Ausschluss")

    ma = trimesh.util.concatenate([wand, nb]); off = len(wand.faces)
    xs = np.linspace(-4, 4, 17); P = np.c_[xs, np.full(len(xs), 0.0), np.full(len(xs), 10.0)]
    d = P - C; dist = np.linalg.norm(d, axis=1); d /= dist[:, None]

    def sichtbar(ray_, mesh_):
        q = FO.erster_treffer(ray_, C, d, roh=True); fn = np.asarray(mesh_.face_normals); p0 = np.asarray(mesh_.triangles[:, 0])
        e = np.full(len(q), np.inf); h = q >= 0; nn = fn[q[h]]; e[h] = np.einsum("ij,ij->i", p0[q[h]] - C, nn) / np.einsum("ij,ij->i", d[h], nn)
        return np.abs(e - dist) < 0.10 + 0.002 * dist
    RI = trimesh.ray.ray_pyembree.RayMeshIntersector if hasattr(trimesh.ray, "ray_pyembree") else trimesh.ray.ray_triangle.RayMeshIntersector
    alt = sichtbar(RI(ma), ma)
    pruef(alt.sum() == 0, f"alter Weg: Nachbar A um die Kamera verdeckt {int((~alt).sum())}/{len(alt)} Wandpunkte (der Fehler)")
    cache = {}
    ray_n, mesh_n, um = FO.verdecker_fuer_kamera(ma, nb, off, C, cache, RI)
    neu = sichtbar(ray_n, mesh_n); hinter_B = np.array([FO.erster_treffer(RI(B), C, d[i:i + 1], roh=True)[0] >= 0 for i in range(len(d))])
    pruef(um == (0,) and neu[~hinter_B].all(), f"neuer Weg: Wand frei ausser hinter B ({int(neu.sum())}/{len(neu)} sichtbar, hinter B {int(hinter_B.sum())})")
    pruef(hinter_B.any() and not neu[hinter_B].any(), "echte Verdeckung durch Nachbar B bleibt")
    pruef(len(mesh_n.faces) == len(ma.faces) and np.allclose(mesh_n.face_normals[:off], ma.face_normals[:off]), "Dreiecksnummern/Normalen unveraendert (FN/P0-Felder gelten weiter)")
    r2 = FO.verdecker_fuer_kamera(ma, nb, off, C, cache, RI)
    pruef(r2[0] is ray_n and len(cache) == 1, "Netz je Ausschluss-Menge nur einmal gebaut (Cache)")
    r3 = FO.verdecker_fuer_kamera(ma, nb, off, np.array([0.0, 6.0, 1.5]), cache, RI)
    pruef(r3[0] is None and r3[2] == (), "Kamera ausserhalb: kein eigenes Netz (Aufrufer nimmt das gemeinsame, bitgleich zu vorher)")
    os.environ["RCPARK_KAMERA_IM_NACHBARN"] = "alt"
    pruef(FO.verdecker_fuer_kamera(ma, nb, off, C, {}, RI)[0] is None, "RCPARK_KAMERA_IM_NACHBARN=alt = alter Weg")
    os.environ.pop("RCPARK_KAMERA_IM_NACHBARN")
    os.environ["RCPARK_VERDECKER_SAUM"] = "2"; nbs, s_ = FO.verdecker_saum(nb); os.environ.pop("RCPARK_VERDECKER_SAUM")
    gs = nbs.metadata.get("gebaeude_je_dreieck")
    pruef(s_ == 2.0 and gs is not None and len(gs) == len(nbs.faces) and FO.nachbarn_um_kamera(nbs, C) == (0,), "verdecker_saum behaelt Gebaeude je Dreieck")
    print(f"{len(fehler)} FEHLER" if fehler else "alle Pruefungen bestanden"); return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
