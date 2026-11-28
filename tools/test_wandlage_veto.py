#!/usr/bin/env python3
"""test_wandlage_veto.py - fester synthetischer Test (28.11.2026, Audit Schwabentor: "Wand f03: belastbare Fotokanten +0,094 m werden blockiert, weil die Wolke
nicht bestaetigt = Veto wirkt formgebend") fuer tools/wandlage_fotokanten.entscheiden / kanten_beleg.
Befund (gemessen an /media/oem/rcdaten/rc-park_daten/schwabentor-1122/ebenen, trocken): (1) +0,094 war der Wert der GENEIGTEN RANSAC-Ebene am Bezugspunkt z ~ 0
(c_z -0,0079/m, 1,5 Grad), der lotrechte Kanten-Median ist -0,048 - die Wand liegt nach den Fotokanten schon auf der LoD2-Ebene; (2) die Regel "Wolke gleiche Seite"
lehnte ab, sobald die Wolke genau auf der alten Ebene lag (0 x w = 0), auch innerhalb der Toleranz, und "keine Wolke" war Ablehnung.
Faelle:
  G Fotokanten belastbar, KEINE Wolke -> uebernommen (keine Aussage = kein Veto). Rot-Probe alte Regel: abgelehnt.
  H Fotokanten -0,10, Wolke +0,000 (alte Ebene, 0,10 < tol) -> uebernommen. Rot-Probe alte Regel: abgelehnt ("bestaetigt nicht").
  I Wolke widerspricht (Fotokanten -0,30, Wolke 0,00, Abstand > tol) -> NICHT uebernommen, Grund "Wolke widerspricht".
  J geneigte Ebene wie f03 (+0,094 am Boden, c_z -0,0079, Punkte z 0..36): lotrechte Lage = Kanten-Median ~ -0,05 -> nicht verschoben, Grund Versatz unter min,
    NICHT die Wolke; mit dem Bezugswert waere +0,094 gesetzt worden (Rot-Probe).
  K Fotokanten schwach (Streuung > tol) -> nicht uebernommen, auch wenn die Wolke passt (Wolke macht keine Form).
Verwandt: tools/test_wandlage_fotokanten.py (Ablauf, Korrekturdatei, Bau), tools/wandlage_fotokanten.py. Vorlaeufer: keiner. Werte sind Testgeometrie. < 5 s.
"""
import os, sys
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
from pfade import temp_ordner
import wandlage_fotokanten as WL

fehler = []
def pruef(b, t):
    print(("ok    " if b else "FEHLER ") + t, flush=True)
    if not b: fehler.append(t)

T = temp_ordner("test_wandlage_veto_"); rng = np.random.default_rng(11)


def ebene(name, w, n_=3000, streu=0.02, c_z=0.0, z1=10.0):
    """Wand +x bei o (0,0), d (0,1), n (1,0); Punkte auf w + c_z*z."""
    u = rng.uniform(-3.5, 3.5, n_); z = rng.uniform(0.2, z1 - 0.2, n_); ww = w + c_z * z + rng.normal(0, streu, n_)
    sw = os.path.join(T, name + ".npz"); np.savez(sw, P=np.c_[ww, u, z])
    return dict(id=name, fassade=name, art="wand", o=[0.0, 0.0], d=[0.0, 1.0], n=[1.0, 0.0], w=w, zone=[-4.0, 4.0, 0.0, z1], sweep=sw, punkte=n_, auf_ebene_anteil=0.95,
                neigung=dict(a=w, b_u=0.0, c_z=c_z, u_ref=0.0, z_ref=0.0))


def alt_regel(w, w_wolke, tol=0.15, w_alt=0.0):
    """Wolken-Bedingung bis 28.11.2026 (Rot-Probe)."""
    return w_wolke is not None and (w_wolke - w_alt) * (w - w_alt) > 0 and abs(w_wolke - w) <= tol


e = ebene("G", -0.30); E = WL.entscheiden(e, None)
pruef(E["uebernommen"] and abs(E["neu_w"] + 0.30) < 0.01 and "keine Aussage" in E["grund"], f"G ohne Wolke uebernommen: {E['uebernommen']} {E['neu_w']} ({E['grund']})")
pruef(not alt_regel(-0.30, None), "G Rot-Probe: alte Regel lehnte ohne Wolke ab")

e = ebene("H", -0.10); E = WL.entscheiden(e, 0.0)
pruef(E["uebernommen"] and abs(E["neu_w"] + 0.10) < 0.01, f"H Wolke auf alter Ebene, Abstand 0,10 < tol -> uebernommen: {E['uebernommen']} ({E['grund']})")
pruef(not alt_regel(-0.10, 0.0), "H Rot-Probe: alte Regel 'bestaetigt nicht' blockierte")

e = ebene("I", -0.30); E = WL.entscheiden(e, 0.0)
pruef(not E["uebernommen"] and E["neu_w"] == 0.0 and "Wolke widerspricht" in E["grund"], f"I Wolke widerspricht (0,30 > tol) -> Veto: {E['grund']}")

e = ebene("J", 0.094, n_=6000, c_z=-0.0079, z1=36.0); n_, an, st, w_lot = WL.kanten_beleg(e)
pruef(abs(w_lot - (0.094 - 0.0079 * 18.0)) < 0.03, f"J lotrechte Lage = Kanten-Median {w_lot:+.3f} (Soll ~ {0.094 - 0.0079 * 18:+.3f}), nicht Bezugswert +0,094")
E = WL.entscheiden(e, 0.0)
pruef(not E["uebernommen"] and "unter" in E["grund"] and "Wolke" not in E["grund"], f"J nicht verschoben wegen Fotokanten selbst (Versatz unter min), nicht wegen Wolke: {E['grund']}")
kb_ = WL.kanten_beleg; WL.kanten_beleg = lambda e_, tol=0.15: kb_(e_, tol)[:3] + (float(e_["w"]),)      # Rot-Probe: alter Wert = Ebene am Bezugspunkt
E_alt = WL.entscheiden(e, None); WL.kanten_beleg = kb_
pruef(E_alt["uebernommen"] and abs(E_alt["neu_w"] - 0.094) < 1e-6, f"J Rot-Probe: mit dem Bezugswert waere die Wand {E_alt['neu_w']:+.3f} gesetzt worden (Kanten liegen bei {w_lot:+.3f})")

e = ebene("K", -0.30, streu=0.30); E = WL.entscheiden(e, -0.30)
pruef(not E["uebernommen"] and "Streuung" in E["grund"], f"K schwache Fotokanten -> nicht uebernommen trotz passender Wolke: {E['grund']}")

print("FEHLER:" if fehler else "ALLE PRUEFUNGEN BESTANDEN", *fehler, sep="\n  "); sys.exit(1 if fehler else 0)
