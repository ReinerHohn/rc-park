#!/usr/bin/env python3
"""test_gewaende_bauart.py - Schalter RCPARK_GEWAENDE_BAUART (29.11.2026, offene Nutzerfrage: Sandstein-Rahmung erhaben oder buendig?).
Standard 'erhaben' = bisheriges Verhalten; 'buendig' = gravierte Malkante (Rille Druckmindestmass) entlang des Gewaende-Umrisses statt Relief.
Synthetisch: Wandblock, Gewaende-Umriss mit Quaderstufen, Rille liegt im Block, ganz innerhalb des Umrisses, Tiefe = Rille. Nur CPU, < 2 s."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bauteile as BT

F = 0


def pruef(ok, txt):
    global F
    print(("  ok    " if ok else "  FEHLER ") + txt); F += 0 if ok else 1


os.environ.pop("RCPARK_GEWAENDE_BAUART", None)
pruef(BT.gewaende_bauart() == "erhaben", "Standard = erhaben (heutiges Verhalten)")
os.environ["RCPARK_GEWAENDE_BAUART"] = "Buendig"; pruef(BT.gewaende_bauart() == "buendig", "buendig per Schalter")
os.environ["RCPARK_GEWAENDE_BAUART"] = "irgendwas"; pruef(BT.gewaende_bauart() == "erhaben", "unbekannter Wert -> erhaben (kein stilles Umbauen)")
os.environ.pop("RCPARK_GEWAENDE_BAUART", None)

o = np.array([0.0, 0.0]); W = BT.Wand(o, o + np.array([1.0, 0.0]), aussen=o + np.array([0.0, 1.0]))
block = W.kasten(-1.0, 2.5, 0.0, 3.0, -1.0, 0.0)                              # Wand 1 m dick hinter der Ebene w = 0
um = [[0.55, 0.8], [1.35, 0.8], [1.35, 1.4], [1.25, 1.4], [1.25, 2.2], [0.55, 2.2]]   # Gewaende mit Quaderstufe rechts
r = 0.07; g = BT.gewaende_malkante(W, um, r)
pruef(g is not None and g.volume() > 0, "Rille gebaut")
if g is not None:
    v0 = block.volume(); v1 = (block - g).volume(); umfang = sum(np.hypot(*(np.array(um[(i + 1) % len(um)]) - np.array(um[i]))) for i in range(len(um)))
    soll = umfang * r * r
    pruef(0.6 * soll < v0 - v1 < 1.2 * soll, f"abgetragenes Volumen {v0 - v1:.4f} m3 ~ Umfang x Rille^2 {soll:.4f} (Rille {r} breit, {r} tief)")
    bb = np.asarray(g.bounding_box(), float).ravel(); pts = np.array(um)          # (xmin, ymin, zmin, xmax, ymax, zmax)
    pruef(bb[2] >= pts[:, 1].min() - 1e-6 and bb[5] <= pts[:, 1].max() + 1e-6, f"Rille ganz innerhalb des Umrisses (z {bb[2]:.2f}..{bb[5]:.2f})")
pruef(BT.gewaende_malkante(W, um[:2], r) is None, "Guard: Umriss < 3 Punkte -> keine Rille")
print(f"test_gewaende_bauart: {F} Fehler"); sys.exit(1 if F else 0)
