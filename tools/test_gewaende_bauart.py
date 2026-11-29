#!/usr/bin/env python3
"""test_gewaende_bauart.py - Bauart der Rahmung (29.11.2026, Nutzer: 'was den Realismus erhoeht' -> Messung entscheidet): RCPARK_GEWAENDE_BAUART
Standard 'auto' (gewaende_bauart_messen: erhaben nur mit gemessenem Vorstand, sonst buendig + Malkante), 'erhaben'/'buendig' fest fuer A/B.
Synthetisch: Wandblock, Gewaende-Umriss mit Quaderstufen, Rille liegt im Block, ganz innerhalb des Umrisses, Tiefe = Rille. Nur CPU, < 2 s."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bauteile as BT

F = 0


def pruef(ok, txt):
    global F
    print(("  ok    " if ok else "  FEHLER ") + txt); F += 0 if ok else 1


import loch_gewaende as LG
os.environ.pop("RCPARK_GEWAENDE_BAUART", None)
pruef(BT.gewaende_bauart() == "auto", "Standard = auto (Messung entscheidet, Nutzer 29.11.)")
os.environ["RCPARK_GEWAENDE_BAUART"] = "Buendig"; pruef(BT.gewaende_bauart() == "buendig", "buendig fest per Schalter (A/B)")
pruef(BT.gewaende_bauart_fuer(dict(bauart_mess=dict(bauart="erhaben"))) == "buendig", "fester Wert schlaegt die Messung (A/B)")
os.environ["RCPARK_GEWAENDE_BAUART"] = "erhaben"; pruef(BT.gewaende_bauart_fuer(dict(bauart_mess=dict(bauart="buendig"))) == "erhaben", "erhaben fest per Schalter (A/B)")
os.environ["RCPARK_GEWAENDE_BAUART"] = "irgendwas"; pruef(BT.gewaende_bauart() == "auto", "unbekannter Wert -> auto")
os.environ.pop("RCPARK_GEWAENDE_BAUART", None)


def npz_(vor, streu=0.0, gut_g=True):
    """Sweep 4 cm: Wand w = 0, Gewaende-Umriss (0,55..1,35 x 0,8..2,2, Quaderstufe) w = vor (+ Streuung), Loch 0,89..1,01 x 1,0..2,0 w = -0,3."""
    c = 0.04; u0, z1 = -1.0, 3.0; W_, H_ = 100, 75; w = np.zeros((H_, W_)); uu = u0 + (np.arange(W_) + 0.5) * c; zz = z1 - (np.arange(H_) + 0.5) * c
    U, Z = np.meshgrid(uu, zz); g = (U >= 0.55) & (U <= 1.35) & (Z >= 0.8) & (Z <= 2.2) & ~((U > 1.25) & (Z > 1.4))
    rng = np.random.default_rng(3); w[g] = vor + (rng.normal(0, streu, g.sum()) if streu else 0.0)
    w[(U > 0.89) & (U < 1.01) & (Z > 1.0) & (Z < 2.0)] = -0.3; gut = np.ones_like(w, bool)
    if not gut_g: gut[g] = False
    return dict(w=w, gut=gut, u0=u0, z1=z1, zelle=c)
UM = [[0.55, 0.8], [1.35, 0.8], [1.35, 1.4], [1.25, 1.4], [1.25, 2.2], [0.55, 2.2]]; LO = dict(u0=0.89, u1=1.01, z0=1.0, z1=2.0)
m0 = LG.gewaende_bauart_messen(npz_(0.0), UM, LO); pruef(m0["bauart"] == "buendig", f"buendige Rahmung -> buendig/Malkante: {m0}")
pruef(BT.gewaende_bauart_fuer(dict(bauart_mess=m0)) == "buendig", "auto baut buendig")
m3 = LG.gewaende_bauart_messen(npz_(0.03), UM, LO); pruef(m3["bauart"] == "erhaben" and abs(m3["tiefe"] - 0.03) <= 0.005, f"3 cm vorstehend -> erhaben ~3 cm: {m3}")
pruef(BT.gewaende_bauart_fuer(dict(bauart_mess=m3)) == "erhaben", "auto baut erhaben")
mu = LG.gewaende_bauart_messen(npz_(0.03, streu=0.15), UM, LO); pruef(mu["bauart"] == "unbelegt" and "nicht belegt" in mu["grund"], f"uneinig -> Tiefe nicht belegt: {mu.get('grund')}")
pruef(BT.gewaende_bauart_fuer(dict(bauart_mess=mu)) == "buendig", "auto: nicht belegt -> buendig + Vermerk")
mg = LG.gewaende_bauart_messen(npz_(0.03, gut_g=False), UM, LO); pruef(mg["bauart"] == "unbelegt", f"keine guten Zellen -> nicht belegt: {mg.get('grund')}")
pruef(BT.gewaende_bauart_fuer({}) == "buendig", "alter Eintrag ohne Messung -> buendig (Tiefe nicht belegt)")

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
# Runde 7 (Kontrollbild zeigte die Loch-Oberkante gerade): ein Eintrag mit Stichbogen schneidet einen BOGEN, keinen Kasten (Scheitel oben, Ecken bleiben stehen)
ob = dict(u0=0.0, u1=1.0, z1=2.14, bogen=dict(form="stich", kaempfer=2.0, scheitel=2.14))
pz = BT._umriss_prisma(W, ob, 1.0, -0.3, 0.05); bbz = np.asarray(pz.bounding_box(), float).ravel()
kasten = 1.0 * 1.14 * 0.35; bogen_soll = 1.0 * 1.0 * 0.35 + (2 / 3) * 1.0 * 0.14 * 0.35
pruef(abs(bbz[5] - 2.14) < 0.005 and abs(pz.volume() - bogen_soll) < 0.15 * (kasten - bogen_soll + 1e-9) + 0.002 and pz.volume() < kasten - 0.005,
      f"Stichbogen-Oeffnung: Scheitel {bbz[5]:.3f}, Volumen {pz.volume():.4f} ~ Bogen {bogen_soll:.4f} < Kasten {kasten:.4f}")
print(f"test_gewaende_bauart: {F} Fehler"); sys.exit(1 if F else 0)
