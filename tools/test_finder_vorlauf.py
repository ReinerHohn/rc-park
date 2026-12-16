#!/usr/bin/env python3
"""test_finder_vorlauf.py - RENDER-VORLAUF im Abweichungsfinder (P-O 16.12.2026: GPU 0 % in der Kette; Strahl-GPU allein nur 362 -> 345 s, weil Render und
Auswertung nacheinander laufen). Ein Hilfsfaden laedt Foto + rendert Modell und Nachbar-Verdecker fuer die naechsten RCPARK_FINDER_VORLAUF Fotos.
  1. Standard: RCPARK_FINDER_VORLAUF=0 -> kein Hilfsfaden, rendern rechnet selbst.
  2. Vorlauf 2: fuer 5 Fotos (Modell + Nachbar) liefert rendern() aus dem Vorlauf (genommen = 10) und BITGLEICH zum Direktweg; foto_arbeit gleich.
  3. Foto ohne Vorlauf (fremdes cam-dict, z. B. ortsprobe/bestenliste) -> rechnet selbst, gleich.
  4. Fehler im Hilfsfaden (Foto fehlt) -> Hauptfaden rechnet selbst, kein Absturz; vorlauf_ende() raeumt auf.
  5. Mit RCPARK_STRAHL_GPU=1 (falls CUDA): Vorlauf + GPU-Render bitgleich (Triton nur unter _GPU_LOCK).
rc 0 = gut."""
import os, sys, tempfile, shutil
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
FEHLER = []
def pruef(ok, txt):
    print(("    ok " if ok else "    FEHLER ") + txt)
    if not ok: FEHLER.append(txt)


def welt(tmp):
    import trimesh, cv2
    b = trimesh.creation.box((6, 4, 10)).subdivide().subdivide(); nb = trimesh.creation.box((3, 3, 6)); nb.apply_translation((-5, -8, 0))
    kams = []
    for i, (C, Z) in enumerate((((14.0, -11.0, 6.0), (0, 0, 2)), ((-9.0, -13.0, 1.5), (1, 1, 3)), ((0.5, -15.0, 0.2), (0.5, 0, 0.2)),
                                 ((12.0, 9.0, 3.0), (0, 0, 3)), ((-13.0, 4.0, 8.0), (0, 0, 1)))):
        C = np.array(C); f = np.array(Z, float) - C; f /= np.linalg.norm(f); r = np.cross(f, [0, 0, 1.0]); r /= np.linalg.norm(r); u = np.cross(f, r)
        R = np.stack([r, u, f]); p = os.path.join(tmp, f"f{i}.jpg")
        cv2.imwrite(p, (np.random.default_rng(i).random((480, 640, 3)) * 255).astype(np.uint8))
        kams.append(dict(nr=f"f{i}", foto=p, R=R, k=dict(t=(-R @ C).tolist(), bild=[640, 480], f_px=600.0, cx=320.0, cy=240.0, k1=0.01)))
    return b, nb, kams


def main():
    for k in ("RCPARK_FINDER_VORLAUF", "RCPARK_STRAHL_GPU"): os.environ.pop(k, None)
    import abweichungsfinder as AF
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    tmp = tempfile.mkdtemp(prefix="test_vorlauf_")
    try:
        m, nb, kams = welt(tmp); ray = RayMeshIntersector(m)
        AF.NACHBAR = dict(mesh=nb, ray=RayMeshIntersector(nb), quelle="test")
        pruef(AF.VORLAUF_N == 2, "Standard RCPARK_FINDER_VORLAUF=2 (Nutzer 16.12.)")
        AF.VORLAUF_N = 0   # Schalter aus (RCPARK_FINDER_VORLAUF=0) = altes Verhalten
        AF.vorlauf_anstossen(kams, 0, 320, ray, m)
        pruef(AF._VL_EX[0] is None, "Schalter 0: kein Hilfsfaden")
        ref = {}
        for c in kams:
            P0 = AF.foto_arbeit(c, 320)[1]; ref[c["nr"]] = (AF._rendern_rechnen(c, ray, m, P0), AF._rendern_rechnen(c, AF.NACHBAR["ray"], nb, P0))

        def durchlauf(gpu):
            AF.VORLAUF_N = 2; AF.VORLAUF_STAT.update(genommen=0, selbst=0, verworfen=0); gleich = True
            for i, c in enumerate(kams):
                AF.vorlauf_anstossen(kams, i, 320, ray, m)
                P0 = AF.foto_arbeit(c, 320)[1]
                a = AF.rendern(c, ray, m, P0); b = AF.rendern(c, AF.NACHBAR["ray"], nb, P0)
                gleich &= all(np.array_equal(x, y, equal_nan=True) for x, y in zip(a[:4] + b[:4], ref[c["nr"]][0][:4] + ref[c["nr"]][1][:4]))
            AF.vorlauf_ende(); return gleich
        g = durchlauf(False)
        pruef(g and AF.VORLAUF_STAT["genommen"] == 10, f"Vorlauf 2: Modell + Nachbar aus dem Hilfsfaden, bitgleich ({AF.VORLAUF_STAT})")
        AF.vorlauf_anstossen(kams, 0, 320, ray, m); fremd = dict(kams[0]); P0 = AF.foto_arbeit(fremd, 320)[1]
        a = AF.rendern(fremd, ray, m, P0); AF.vorlauf_ende()
        pruef(all(np.array_equal(x, y, equal_nan=True) for x, y in zip(a[:4], ref["f0"][0][:4])), "fremdes cam-dict rechnet selbst, gleich")
        kaputt = [dict(c) for c in kams]; kaputt[1]["foto"] = os.path.join(tmp, "fehlt.jpg"); AF.VORLAUF_N = 2
        try:
            for i, c in enumerate(kaputt[:3]):
                AF.vorlauf_anstossen(kaputt, i, 320, ray, m)
                if AF.foto_arbeit(c, 320)[0] is not None: AF.rendern(c, ray, m, AF.foto_arbeit(c, 320)[1])
            AF.vorlauf_ende(); ok_ = AF._VL_EX[0] is None and not AF._VL
        except Exception as e: ok_ = False; print(e)
        pruef(ok_, "fehlendes Foto im Vorlauf: kein Absturz, aufgeraeumt")
        import torch
        if torch.cuda.is_available():
            AF.STRAHL_GPU[0] = True; g = durchlauf(True); AF.STRAHL_GPU[0] = False
            pruef(g and AF.STRAHL_STAT["gpu"] >= 10, f"Vorlauf + GPU-Strahl bitgleich ({AF.VORLAUF_STAT}, {AF.STRAHL_STAT})")
    finally:
        AF.VORLAUF_N = 0; shutil.rmtree(tmp, ignore_errors=True)
    print("ROT: %d FEHLER" % len(FEHLER) if FEHLER else "alle Pruefungen bestanden"); return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())
