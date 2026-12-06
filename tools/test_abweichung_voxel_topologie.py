#!/usr/bin/env python3
"""Voxel-Nachbarschaft darf getrennte Fotokomponenten nicht zu einem Befund verkleben."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import abweichungsfinder as AF


def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: raise SystemExit(1)


def lauf(ueberlappung=False):
    vox = 0.5 * AF.BUENDEL_M
    lo = np.array([-AF.UMRISS_BAND_M, -AF.UMRISS_BAND_M, 0.0])
    start = np.array([3, 3, 3])
    # Zwei zusammenhaengende Linien liegen in direkt benachbarten Voxelreihen.
    a = [start + [0, 0, 0], start + [1, 0, 0]]
    b = [start + [2, 0, 0], start + [3, 0, 0]]
    if ueberlappung: b = [a[-1].copy(), start + [2, 0, 0]]  # gemeinsames Konsens-Voxel ist ein legitimer Uebergang
    Fs, infos = [], {}
    for prefix, punkte in (("a", a), ("b", b)):
        for i in range(AF.MIN_FOTOS):
            nr = f"{prefix}{i}"
            P = lo + (np.asarray(punkte, float) + 0.5) * vox
            Fs.append(dict(nr=nr, P=P.astype(np.float32)))
            infos[nr] = {"nr": nr}
    bounds = np.array([[0.0, 0.0, 0.0], [5.0, 5.0, 5.0]])
    return AF.voxel_gruppen(Fs, infos, bounds, strahl=False)


g = lauf(False)
pruef(len(g) == 2, f"getrennte, nur 26-benachbarte Komponenten bleiben getrennt (Gruppen={len(g)})")
pruef(sorted(len(x[0]) for x in g) == [3, 3], "jede Gruppe hat genau die drei tragenden Fotokomponenten")
g = lauf(True)
pruef(len(g) == 1 and len(g[0][0]) == 6, "gemeinsames >=3-Foto-Konsensvoxel verbindet echte Komponenten")
print("ALLE OK")
