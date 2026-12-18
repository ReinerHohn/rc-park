#!/usr/bin/env python3
"""test_strahl_gpu_finder.py - P-O 16.12.2026 (Messung: GPU 0 % waehrend der Kette, Finder-Render Embree 0,21-0,61 s je Bild auf 6 CPU-Faeden):
Messgeraet-Schalter RCPARK_STRAHL_GPU im Abweichungsfinder (abweichungsfinder.erster_treffer_bild, Klasse 5 Messgeraetwechsel).
  1. Standard AUS: ohne Env rendert der Finder mit Embree (Zaehler embree, gpu = 0).
  2. RCPARK_STRAHL_GPU=1 + Kanten-Nachpruefung (Standard): Dreiecksnummer je Pixel BITGLEICH zu Embree auf einer Szene mit vielen Dreieckskanten
     (unterteilter Kasten, Kugel, deckungsgleiches Doppel, Kamerablick auf Kanten); rendern() liefert Treffer/Tiefe/Normale/Kosinus gleich.
  3. Roh (RCPARK_STRAHL_GPU_KANTE=0) darf an Kanten abweichen - nur gezaehlt (zeigt, wofuer die Nachpruefung da ist).
  4. Fehler im GPU-Kern -> laute WARNUNG, Embree fuer den Rest des Laufs, Ergebnis gleich.
Ohne CUDA-Karte nur 1. rc 0 = gut."""
import os, sys, io, contextlib
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
FEHLER = []
def pruef(ok, txt):
    print(("    ok " if ok else "    FEHLER ") + txt)
    if not ok: FEHLER.append(txt)


def szene():
    import trimesh
    b = trimesh.creation.box((6, 4, 10)); b = b.subdivide().subdivide().subdivide()
    k = trimesh.creation.icosphere(3, 1.5); k.apply_translation((4, 3, 2))
    d = trimesh.Trimesh(b.vertices[b.faces[:40]].reshape(-1, 3), np.arange(120).reshape(-1, 3), process=False)   # deckungsgleiches Doppel
    m = trimesh.util.concatenate([b, k, d]); return trimesh.Trimesh(m.vertices, m.faces, process=False)


def gitter():
    """Ebene z = 10 aus 0,05-Gitter mit Diagonalen, Kamera im Ursprung mit Blick +z: Pixelstrahlen treffen Gitterlinien/-ecken exakt (Gleichstand zweier
    Dreiecke) - dort waehlen Embree und der GPU-Kern verschieden (Messung: 572-7427 Pixel je Bild)."""
    import trimesh
    n = 120; xs = (np.arange(n + 1) - n / 2) * 0.05; V = np.array([[x, y, 10.0] for y in xs for x in xs]); F = []
    for j in range(n):
        for i in range(n):
            a = j * (n + 1) + i; F += [[a, a + 1, a + n + 2], [a, a + n + 2, a + n + 1]]
    return trimesh.Trimesh(V, np.array(F), process=False), dict(R=np.eye(3), k=dict(t=[0.0, 0.0, 0.0]))


def kameras():
    out = []
    for C, Z in (((14.0, -11.0, 6.0), (0, 0, 2)), ((-9.0, -13.0, 1.5), (1, 1, 3)), ((0.5, -15.0, 0.2), (0.5, 0, 0.2))):
        C = np.array(C); f = np.array(Z, float) - C; f /= np.linalg.norm(f); r = np.cross(f, [0, 0, 1.0]); r /= np.linalg.norm(r); u = np.cross(f, r)
        R = np.stack([r, u, f]); out.append(dict(R=R, k=dict(t=(-R @ C).tolist())))
    return out


def main():
    os.environ.pop("RCPARK_STRAHL_GPU", None); os.environ.pop("RCPARK_STRAHL_GPU_KANTE", None)
    import abweichungsfinder as AF
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    m = szene(); ray = RayMeshIntersector(m); P0 = dict(W=320, H=240, f=300.0, cx=160.0, cy=120.0)
    pruef(not AF.STRAHL_GPU[0] and AF.STRAHL_GPU_KANTE, "Standard: RCPARK_STRAHL_GPU AUS, Kanten-Nachpruefung AN")
    ref = [AF.rendern(c, ray, m, P0) for c in kameras()]
    pruef(AF.STRAHL_STAT["embree"] == 3 and AF.STRAHL_STAT["gpu"] == 0, f"Standard rendert mit Embree ({AF.STRAHL_STAT})")
    import torch
    if not torch.cuda.is_available():
        print("KEINE CUDA-Karte - nur Punkt 1"); print("ROT: %d FEHLER" % len(FEHLER) if FEHLER else "alle Pruefungen bestanden"); return 1 if FEHLER else 0
    AF.STRAHL_GPU[0] = True
    gpu = [AF.rendern(c, ray, m, P0) for c in kameras()]
    pruef(AF.STRAHL_STAT["gpu"] == 3, f"RCPARK_STRAHL_GPU=1 rendert auf der GPU ({AF.STRAHL_STAT})")
    for i, (a, g) in enumerate(zip(ref, gpu)):
        gleich = all(np.array_equal(x, y, equal_nan=True) for x, y in zip(a[:4], g[:4]))
        pruef(gleich and a[0].sum() > 5000, f"Kamera {i}: Treffer/Tiefe/Normale/Kosinus bitgleich zu Embree ({int(a[0].sum())} Trefferpixel)")
    mg, cg = gitter(); rg = RayMeshIntersector(mg); Pg = dict(P0, f=200.0)
    O, D, _ = AF.FK.strahlen(cg["R"], np.zeros(3), 200.0, 160.0, 120.0, 320, 240); fe = np.asarray(rg.intersects_first(O, D)).reshape(240, 320)
    fk = AF.erster_treffer_bild(rg, mg, O, D, 240, 320)
    AF.STRAHL_GPU_KANTE = False; fr = AF.erster_treffer_bild(rg, mg, O, D, 240, 320); AF.STRAHL_GPU_KANTE = True
    pruef(int((fr != fe).sum()) > 100, f"Gitter mit exakten Kantentreffern: roh (RCPARK_STRAHL_GPU_KANTE=0) {int((fr != fe).sum())} Pixel anderes Dreieck (Kern weicht an Kanten ab)")
    pruef(np.array_equal(fk, fe), f"Gitter: mit Kanten-Nachpruefung bitgleich zu Embree ({int((fk != fe).sum())} Pixel anders)")
    a, g = AF.rendern(cg, rg, mg, Pg), None
    AF.STRAHL_GPU[0] = False; e = AF.rendern(cg, rg, mg, Pg); AF.STRAHL_GPU[0] = True
    pruef(all(np.array_equal(x, y, equal_nan=True) for x, y in zip(a[:4], e[:4])), "Gitter: rendern() GPU = Embree (Tiefe, Normale, Kosinus)")
    import strahl_gpu as SG
    alt = SG.erster_treffer
    def kaputt(*a, **k): raise RuntimeError("CUDA out of memory (Test)")
    SG.erster_treffer = kaputt; s = io.StringIO()
    with contextlib.redirect_stdout(s): r2 = AF.rendern(kameras()[1], ray, m, P0)
    SG.erster_treffer = alt
    pruef("WARNUNG STRAHL_GPU" in s.getvalue() and not AF.STRAHL_GPU[0] and np.array_equal(r2[1], ref[1][1], equal_nan=True),
          "GPU-Fehler: laute WARNUNG, Embree fuer den Rest, Ergebnis gleich")
    print("ROT: %d FEHLER" % len(FEHLER) if FEHLER else "alle Pruefungen bestanden"); return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())
