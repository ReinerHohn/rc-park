#!/usr/bin/env python3
"""test_schweben.py - rote Proben fuer tools/schweben_pruefen.py und die Viewer-Vereinfachung ohne Schweben (Befund 29.11.2026: Laterne schwebt im Viewer 1129b).
Nachgebaut (Meter): Turm 10 x 10 x 30, Dachplateau 2 x 2 bis z 32, Laterne 2,4 x 2,4 z 34..36 auf 4 Pfosten 0,18 m (wie Schwabentor: 2 mm H0).
  V  Laterne auf Pfosten -> nichts schwebt; ohne Pfosten -> 1 schwebendes Teil z ~34..36; Haarfaden-Pfosten 0,02 m -> schwebt (split waere 1 Koerper)
  K  Kruemel unter Druckmindestquerschnitt zaehlt nicht als Teil
  A  viewer_v2_bauen.vereinfachen(V, F, n) auf 150 Dreiecke: Laterne bleibt getragen (ohne Guard loescht die Quadrik die Pfosten)
CPU, < 20 s. Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_schweben.py
"""
import sys, os
import numpy as np, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import schweben_pruefen as SP

F_ = 0


def pruef(ok, text):
    global F_
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F_ += 1


def kasten(x0, y0, z0, x1, y1, z1, unterteilen=0):
    from manifold3d import Manifold
    return Manifold.cube((x1 - x0, y1 - y0, z1 - z0)).translate((x0, y0, z0))


def turm(pfosten=0.18, mit_pfosten=True, kruemel=False):
    teile = [kasten(-5, -5, 0, 5, 5, 30, 3), kasten(-1, -1, 30, 1, 1, 32, 2), kasten(-1.2, -1.2, 34, 1.2, 1.2, 36, 2)]
    if mit_pfosten:
        h = pfosten / 2
        for sx in (-0.8, 0.8):
            for sy in (-0.8, 0.8): teile.append(kasten(sx - h, sy - h, 31.9, sx + h, sy + h, 34.1))
    if kruemel: teile.append(kasten(8, 8, 20, 8.03, 8.03, 20.03))
    k = teile[0]
    for t in teile[1:]: k = k + t
    g = k.to_mesh(); m = trimesh.Trimesh(np.asarray(g.vert_properties)[:, :3], np.asarray(g.tri_verts), process=False)
    m = m.subdivide().subdivide().subdivide()                   # dichtes Netz wie ein STL (Quadrik hat etwas zu vereinfachen)
    return np.asarray(m.vertices, float), np.asarray(m.faces)


def main():
    V, F = turm(); R = SP.schweben(V, F)
    pruef(not R["schwebend"], f"V Laterne auf 4 Pfosten 0,18 m: nichts schwebt ({R['komponenten']} Komponenten)")
    V, F = turm(mit_pfosten=False); R = SP.schweben(V, F)
    pruef(len(R["schwebend"]) == 1 and 33.5 <= R["schwebend"][0]["z0"] <= 34.2 and R["schwebend"][0]["z1"] >= 35.8, f"V ohne Pfosten: schwebt {R['schwebend'][:1]}")
    V, F = turm(pfosten=0.02); R = SP.schweben(V, F)
    pruef(len(R["schwebend"]) == 1, f"V Haarfaden 0,02 m traegt nicht: {len(R['schwebend'])} schwebend")
    V, F = turm(kruemel=True); R = SP.schweben(V, F)
    pruef(not R["schwebend"], "K Kruemel 3 cm zaehlt nicht")
    try:
        import viewer_v2_bauen as VB
        ok_ = hasattr(VB, "vereinfachen")
    except Exception as ex:
        ok_ = False; print("    (viewer_v2_bauen nicht ladbar:", ex, ")")
    if not ok_:
        pruef(False, "A viewer_v2_bauen.vereinfachen fehlt (Viewer-Vereinfachung ohne Schweben-Guard)")
    else:
        V, F = turm(); Vs, Fs, info = VB.vereinfachen(V.astype(np.float32), F.astype(np.int32), 150)
        neu = SP.vergleichen(V, F, Vs, Fs)
        pruef(not neu, f"A Viewer-Netz: Laterne bleibt getragen ({len(Fs)} Dreiecke, {info})")
    print(f"{F_} FEHLER" if F_ else "alle Pruefungen bestanden")
    return 1 if F_ else 0


if __name__ == "__main__":
    sys.exit(main())
