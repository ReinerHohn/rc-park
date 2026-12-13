"""Test Verdeckungspruefung der Ecken-Fotowahl (tools/ecken_peilung.py sicht_frei, 13.12.2026, synthetisch, < 5 s, CPU; braucht trimesh -> tools/py).
V1 Wand verdeckt den Punkt (Kamera hinter der Wand) -> Foto faellt raus.  V2 zweiter Koerper zwischen Kamera und Punkt -> faellt raus.
V3 freie Kameras bleiben (auch schraeg 45 Grad).  V4 streifender Blick (> 80 Grad zur Wandnormalen) -> faellt raus.
V5 Schalter AUS (Standard) -> fotos_laden filtert nicht (VERDECKUNG_FOTOWAHL False).  V6 Bildrand: Punkt knapp am Rand faellt mit Rand raus, ohne Rand nicht."""
import sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trimesh
import ecken_peilung as EP

FEHLER = []
def pruefe(ok, text):
    print(("OK    " if ok else "FEHLER ") + text)
    if not ok: FEHLER.append(text)

def box(mitte, ext): return trimesh.creation.box(extents=ext, transform=trimesh.transformations.translation_matrix(mitte))
wand = box([-0.25, 0, 5], [0.5, 30, 30])                       # Vorderflaeche x = 0, Normale +x
X = np.array([0.0, 0.0, 5.0]); N = np.array([1.0, 0.0, 0.0])
Cs = np.array([[20, 0, 5], [-20, 0, 5], [20, 0, 5], [0.5, 20, 5], [15, 15, 5]], float)
m1 = wand; ri1 = EP.ray_modell(m1)
g = EP.sicht_frei(ri1, Cs, X, N, 0.3)
pruefe(g[0] == "" and g[4] == "", f"V3 freie Kameras (frontal, 45 Grad) bleiben: {g}")
pruefe(g[1] == "verdeckt", f"V1 Kamera hinter der Wand verdeckt: {g[1]!r}")
pruefe(g[3] == "streifend", f"V4 streifender Blick (88 Grad) faellt raus: {g[3]!r}")
m2 = trimesh.util.concatenate([wand, box([10, 0, 5], [1, 3, 3])]); ri2 = EP.ray_modell(m2)
g2 = EP.sicht_frei(ri2, Cs, X, N, 0.3)
pruefe(g2[0] == "verdeckt" and g2[4] == "", f"V2 Koerper zwischen Kamera und Punkt verdeckt nur die betroffene Kamera: {g2}")
pruefe(EP.VERDECKUNG_FOTOWAHL is False, "V5 Schalter VERDECKUNG_FOTOWAHL Standard AUS")
pruefe(EP.im_bild(1990, 700, 2000, 1500, 0) and not EP.im_bild(1990, 700, 2000, 1500, 40) and EP.im_bild(1000, 700, 2000, 1500, 40), "V6 Bildrand: Punkt 10 px vom Rand nur ohne Rand im Bild")
print("FEHLER:", len(FEHLER)); sys.exit(1 if FEHLER else 0)
