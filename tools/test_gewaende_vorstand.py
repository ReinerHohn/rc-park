#!/usr/bin/env python3
"""test_gewaende_vorstand.py - Abnahme Fenster r7 (29.11.2026, Runde 8): buendige Rahmung auf der ECHTEN Oberflaeche + Modellbau-Mindestvorstand.
  A Tuer im RUNDEN Turm (Zylinder 0,15 m vor der Facette in der Tuermitte), Rahmung gemessen buendig: loch_gewaende_spaet muss die Tuer trotzdem oeffnen
    (r7: Lochschnitt endete bei ws + 0,03, Zylinder deckte Tuerblatt zu, F1 0,647 -> 0,173).
  B Wand 0,30 m VOR der Fassadenebene (Reliefplatte/gesetzte Wand), buendig: Umriss-Rille und Quaderfugen liegen auf der Vorderflaeche, nicht auf der Ebene
    (r7: nur Haarlinien).
  C RCPARK_GEWAENDE_MINDEST_MM = 0,35: gemessen buendig -> erhaben um genau 0,35 mm x 87 (Vermerk ANNAHME Modellbau-Regel); 0 = rein gemessen; gemessen erhaben bleibt.
Synthetisch, nur CPU, < 10 s. Aufruf mit Modulpfad (ROT-Probe gegen alten Stand): test_gewaende_vorstand.py [<ordner mit bauteile.py>]"""
import os, sys, json, tempfile
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if len(sys.argv) > 1: sys.path.insert(0, sys.argv[1])
from pfade import temp_ordner
import bauteile as BT
from manifold3d import Manifold as M

F = 0


def pruef(ok, txt):
    global F
    print(("  ok    " if ok else "  FEHLER ") + txt); F += 0 if ok else 1


def eintrag(u0, u1, z0, z1, um, malk=None, tiefe=0.3):
    return dict(u0=u0, u1=u1, z0=z0, z1=z1, art="tuer", tiefe=tiefe, stimmen_min=3, loch=dict(u0=u0, u1=u1, z0=z0, z1=z1), bogen=dict(form="gerade", kaempfer=z1, scheitel=z1),
                gewaende=dict(umriss=um, hoehe=0.0, bauart_mess=dict(bauart="buendig"), malkanten=malk or []))


def datei(e):
    d = temp_ordner("test_gew_vor_"); p = os.path.join(d, "fenster_auto.json")
    json.dump({"f9": dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0], fenster=[e])}, open(p, "w")); return p


def tief(k, u, z, w_von=2.0):
    """Erste Oberflaeche w (Strahl von vorn) bei (u, z) ueber bauteile._oberflaeche_w."""
    W = BT.Wand(np.array([0.0, 0.0]), np.array([1.0, 0.0]), aussen=np.array([0.0, 1.0])); r = BT._oberflaeche_w(k, W, [(u, z)]); BT._oberflaeche_w_leeren(); return r[0]


os.environ.pop("RCPARK_GEWAENDE_BAUART", None); os.environ.pop("RCPARK_GEWAENDE_MINDEST_MM", None)
print("A) Tuer im Rundturm, Rahmung buendig")
Rz = 3.0; c = np.array([0.0, 0.15 - Rz])                                                    # Zylinderscheitel w = +0,15 bei u = 0, an den Seiten (u +-1) ~0
zyl = M.cylinder(4.0, Rz, circular_segments=256).translate((c[0], c[1], 0.0))
k = zyl + M.cube((6.0, 2.0, 4.0)).translate((-3.0, -2.0 - Rz + 0.15, 0.0))
um = [[-0.75, 0.5], [0.75, 0.5], [0.75, 2.6], [-0.75, 2.6]]
k2, bel = BT.loch_gewaende_spaet(k, datei(eintrag(-0.5, 0.5, 0.5, 2.3, um)))
w_mitte = tief(k2, 0.0, 1.4)
pruef(w_mitte is not None and w_mitte < -0.1, f"Tuer offen in der Mitte (erste Flaeche w {w_mitte if w_mitte is None else round(w_mitte, 3)} < -0,10; Zylinderscheitel +0,15)")

print("B) Wand 0,30 m vor der Ebene, buendig: Rillen auf der Vorderflaeche")
k = M.cube((6.0, 1.3, 4.0)).translate((-3.0, -1.0, 0.0))                                  # Vorderflaeche w = +0,30
um = [[-0.9, 0.3], [0.9, 0.3], [0.9, 2.6], [-0.9, 2.6]]
malk = [dict(art="malkante", p0=[-0.9, 1.5], p1=[-0.5, 1.5], breite=0.07, fotos=5, geprueft=6)]
k2, _ = BT.loch_gewaende_spaet(k, datei(eintrag(-0.5, 0.5, 0.5, 2.3, um, malk)))
w_rille = tief(k2, -0.87, 1.4); w_fuge = tief(k2, -0.7, 1.5); w_stein = tief(k2, -0.7, 1.2)
pruef(w_stein is not None and abs(w_stein - 0.30) < 0.01, f"Stein buendig auf der Wandflaeche (w {w_stein})")
pruef(w_rille is not None and w_rille < 0.30 - 0.05, f"Umriss-Rille auf der Vorderflaeche sichtbar (w {w_rille} < 0,25)")
pruef(w_fuge is not None and w_fuge < 0.30 - 0.05, f"Quaderfuge als Rille auf der Vorderflaeche (w {w_fuge} < 0,25)")

print("C) Modellbau-Mindestvorstand")
gf = getattr(BT, "gewaende_form", None)
pruef(gf is not None, "bauteile.gewaende_form vorhanden")
if gf:
    pruef(gf(dict(bauart_mess=dict(bauart="buendig")), 0.0696)[:2] == ("buendig", 0.0), "Standard 0: gemessen buendig bleibt buendig (rein gemessen)")
    os.environ["RCPARK_GEWAENDE_MINDEST_MM"] = "0.35"; a_, h_, v_ = gf(dict(bauart_mess=dict(bauart="buendig")), 0.0696)
    pruef(a_ == "erhaben" and abs(h_ - 0.35 * 87 / 1000) < 1e-9 and "ANNAHME Modellbau-Regel" in v_ and "gemessen buendig" in v_, f"0,35 mm: erhaben {h_:.4f} m, Vermerk '{v_}'")
    a2, h2, v2 = gf(dict(bauart_mess=dict(bauart="erhaben"), hoehe=0.1), 0.0696)
    pruef(a2 == "erhaben" and h2 == 0.1 and not v2, "gemessen erhaben bleibt Messung (kein Multiplikator, kein Vermerk)")
    k = M.cube((6.0, 1.0, 4.0)).translate((-3.0, -1.0, 0.0)); um = [[-0.9, 0.3], [0.9, 0.3], [0.9, 2.6], [-0.9, 2.6]]
    p = datei(eintrag(-0.5, 0.5, 0.5, 2.3, um, malk)); J = json.load(open(p))
    k2, bel = BT.fenster_aus_json(k, p); w_pl = tief(k2, -0.7, 1.2); w_f = tief(k2, -0.7, 1.5)
    pruef(w_pl is not None and abs(w_pl - 0.35 * 87 / 1000) < 0.003, f"Rahmung tritt um genau 0,35 mm x 87 = 0,030 m vor (w {w_pl})")
    pruef(w_f is not None and w_f < (w_pl or 0) - 0.05, f"Quaderfuge als Rille IN der Platte (w {w_f})")
    os.environ.pop("RCPARK_GEWAENDE_MINDEST_MM", None)
print("D) Lochscheitel nicht ueber dem Rahmen (f03 oben r7: 18,58 -> 19,26, Umriss bis 19,12)")
try:
    import laibung_aus_fotos as LA
    um3 = [[0.23, 17.48], [1.66, 17.48], [1.66, 19.12], [0.23, 19.12]]
    q = dict(u0=0.87, u1=0.98, z0=17.83, z1=18.58, bogen=dict(form="gerade", kaempfer=18.58, scheitel=18.58), gewaende=dict(umriss=um3))
    ae = LA.hoehen_anwenden(q, dict(scheitel=dict(z=19.256)))
    pruef(abs(q["z1"] - 18.58) < 1e-9 and any(a_[0] == "scheitel_verworfen" for a_ in ae), f"Scheitel ueber dem Umriss verworfen (z1 {q['z1']}, {ae})")
    q2 = dict(u0=0.87, u1=0.98, z0=17.83, z1=18.58, bogen=dict(form="gerade", kaempfer=18.58, scheitel=18.58), gewaende=dict(umriss=um3))
    LA.hoehen_anwenden(q2, dict(scheitel=dict(z=18.70)))
    pruef(abs(q2["z1"] - 18.70) < 1e-9, f"Scheitel im Rahmen wird uebernommen (z1 {q2['z1']})")
except Exception as ex: pruef(False, f"laibung_aus_fotos: {ex}")
print(f"test_gewaende_vorstand: {F} Fehler"); sys.exit(1 if F else 0)
