#!/usr/bin/env python3
"""test_fuss_koerper.py - synthetisch, CPU, < 10 s (18.12.2026, P0-C Finder-Luecke M1: Wandbrunnen vor der Suedwand fehlte im Modell).
Prueft tools/fuss_koerper_messen.py (gepickte Fotokanten -> Masse) und bauteile.vorkoerper_aus_json (Prisma vor der Wand, Guard, Schalter):
  F1 Quader vor einer Wand (x = 0, Koerper bei x -0,8..0): senkrechte Kanten aus 3 Kameras -> Lage auf 1 mm, Ausladung = Wandabstand, Hoehe aus 'hoehe'
  F2 ein falscher Pick (+200 px) -> Rueckprojektionsfehler gross -> NICHT gebaut (Fotos uneinig)
  F3 nur 2 Fotos -> NICHT gebaut (< 3 Fotos)
  F4 Halbellipse aus Randpunkt + 3 Tangenten -> a, b auf 3 cm; widerspruechliche Tangente -> NICHT gebaut
  F5 Baustein: OHNE_FUSSKOERPER=1 -> Koerper unveraendert (gleiches Volumen); mit JSON + Volumen; Ausladung > Guard -> nicht gebaut, Beleg 'NICHT GEBAUT'
Exit 0 = alle gruen."""
import os, sys, json, tempfile
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cv2, trimesh
import fuss_koerper_messen as F

T = tempfile.mkdtemp(prefix="test_fusskoerper_")
FAIL = []


def ok(bed, text):
    print(("OK   " if bed else "ROT  ") + text)
    if not bed: FAIL.append(text)


def kamera_schreiben(nr, c, ziel, f=2000.0, W=2000, H=3000):
    c = np.asarray(c, float); z = np.asarray(ziel, float) - c; z /= np.linalg.norm(z)
    x = np.cross(z, [0, 0, 1.0]); x /= np.linalg.norm(x); y = np.cross(z, x)
    R = np.vstack([x, y, z]); rvec = cv2.Rodrigues(R)[0].ravel(); t = -R @ c
    json.dump(dict(kamera=dict(rvec=rvec.tolist(), t=t.tolist(), f_px=f, cx=W / 2, cy=H / 2, k1=0.0, bild=[W, H])), open(os.path.join(T, "K-%s.json" % nr), "w"))


def pix(nr, P):
    return F.projizieren(F.kamera(T, nr), np.asarray(P, float)).tolist()


# Wand x = 0 (Flaeche nach -x), 10 m breit, 6 m hoch, Boden z 0
wand = trimesh.creation.box(extents=(1.0, 10.0, 6.0)); wand.apply_translation((0.5, 0.0, 3.0))
kams = {"k1": (-7.0, 3.0, 1.6), "k2": (-8.0, 0.2, 1.6), "k3": (-6.0, -3.5, 1.6), "k4": (-3.0, 5.0, 1.6)}
for nr, c in kams.items(): kamera_schreiben(nr, c, (-0.5, 0.0, 1.5))

# Quader vorn x = -0,8, y -0,3..0,3, Hoehe 3,2
VL, VR = (-0.8, 0.3), (-0.8, -0.3)
P = dict(senkrecht={"VL": [[n] + pix(n, (*VL, 1.5)) for n in ("k1", "k2", "k3")], "VR": [[n] + pix(n, (*VR, 1.0)) for n in ("k1", "k2", "k3")]},
         hoehen={"OBEN": {"an": "VL", "obs": [[n] + pix(n, (*VL, 3.2)) for n in ("k1", "k3")]}},
         koerper=[dict(name="Stock", formklasse="quader_an_wand", vorn=["VL", "VR"], z0="boden", z1="hoehe:OBEN")])
R = F.messen(P, T, wand)
k = R["koerper"][0] if R["koerper"] else None
ok(k is not None and abs(R["grundgroessen"]["senkrecht"]["VL"]["xy"][0] + 0.8) < 1e-3 and abs(R["grundgroessen"]["senkrecht"]["VL"]["xy"][1] - 0.3) < 1e-3, "F1 Lage senkrechte Kante auf 1 mm")
ok(k is not None and abs(k["masse"]["ausladung_m"] - 0.8) < 0.01 and abs(k["z"][1] - 3.2) < 0.01 and abs(k["z"][0]) < 0.01, "F1 Ausladung 0,8 / Hoehe 3,2 / Fuss 0 (%s)" % (k and k["masse"]))
ok(k is not None and k["gestalt_quelle"]["n_fotos"] == 3 and k["gestalt_quelle"]["werkzeug"] == "fuss_koerper_messen", "F1 gestalt_quelle 3 Fotos")

# F2: ein Eckpunkt mit falschem Pick
P2 = dict(punkte={"E": [[n] + pix(n, (-0.8, 0.3, 3.2)) for n in ("k1", "k2", "k3")], "E2": [[n] + pix(n, (-0.8, -0.3, 3.2)) for n in ("k1", "k2", "k3")]},
          koerper=[dict(name="Kranz", formklasse="quader_an_wand", vorn=["E", "E2"], z0="boden", z1="punkte:E,E2")])
P2["punkte"]["E"][1][1] += 200
R2 = F.messen(P2, T, wand)
ok(not R2["koerper"] and "uneinig" in R2["nicht_gebaut"][0]["grund"], "F2 falscher Pick -> nicht gebaut (%s)" % (R2["nicht_gebaut"][:1]))

# F3: nur 2 Fotos
P3 = dict(senkrecht={a: b[:2] for a, b in P["senkrecht"].items()}, hoehen={"OBEN": {"an": "VL", "obs": P["hoehen"]["OBEN"]["obs"][:1]}}, koerper=P["koerper"])
R3 = F.messen(P3, T, wand)
ok(not R3["koerper"] and "Fotos" in R3["nicht_gebaut"][0]["grund"], "F3 2 Fotos -> nicht gebaut")

# F4: Halbellipse a 1,2 (aus der Wand), b 0,9, Mitte (0, 0), Rand z 0,7
a_, b_ = 1.2, 0.9
def tang_pix(nr):
    """Silhouette: Randpunkt, dessen Peilstrahl die Ellipse beruehrt (groesster Winkel links)."""
    c = np.array(kams[nr][:2]); ws = np.linspace(-np.pi / 2, np.pi / 2, 2001); Q = np.c_[-a_ * np.cos(ws), b_ * np.sin(ws)]
    ang = np.arctan2(Q[:, 1] - c[1], Q[:, 0] - c[0]); i = int(np.argmax(ang)); return [nr] + pix(nr, (*Q[i], 0.7))
P4 = dict(punkte={"RAND": [[n] + pix(n, (-a_, 0.0, 0.7)) for n in ("k1", "k2", "k3")]}, tangenten={"T1": tang_pix("k1"), "T2": tang_pix("k3"), "T3": tang_pix("k4")},
          koerper=[dict(name="Becken", formklasse="halbellipse_an_wand", punkte=["RAND"], tangenten=["T1", "T2", "T3"], z0="boden", z1="punkt:RAND")])
R4 = F.messen(P4, T, wand); k4 = R4["koerper"][0] if R4["koerper"] else None
ok(k4 is not None and abs(k4["masse"]["ausladung_m"] - a_) < 0.03 and abs(k4["masse"]["halbbreite_m"] - b_) < 0.03, "F4 Halbellipse a/b auf 3 cm (%s)" % (k4 and {x: y for x, y in k4["masse"].items() if x != "mitte"}))
P4["tangenten"]["T3"][1] -= 300
R4b = F.messen(P4, T, wand)
ok(not R4b["koerper"] and "passt nicht" in R4b["nicht_gebaut"][0]["grund"], "F4 widerspruechliche Tangente -> nicht gebaut")

# F5: Baustein
import bauteile as BT
from manifold3d import Manifold as M
wk = M.cube((1.0, 10.0, 6.0)).translate((0.0, -5.0, 0.0)); v0 = wk.volume()
jp = os.path.join(T, "fuss_koerper.json"); json.dump(R, open(jp, "w"))
os.environ["OHNE_FUSSKOERPER"] = "1"; k_aus, b_aus = BT.vorkoerper_aus_json.__wrapped__(wk, jp); os.environ.pop("OHNE_FUSSKOERPER")
ok(abs(k_aus.volume() - v0) < 1e-9 and b_aus == [], "F5 Schalter OHNE_FUSSKOERPER=1 -> unveraendert")
k_an, b_an = BT.vorkoerper_aus_json.__wrapped__(wk, jp)
ok(abs(k_an.volume() - v0 - 0.8 * 0.6 * 3.2) < 0.02, "F5 Prisma vor der Wand: +%.3f m3 (Soll 1,536)" % (k_an.volume() - v0))
R5 = json.loads(json.dumps(R)); R5["koerper"][0]["masse"]["ausladung_m"] = 9.0; json.dump(R5, open(jp, "w"))
k_g, b_g = BT.vorkoerper_aus_json.__wrapped__(wk, jp)
ok(abs(k_g.volume() - v0) < 1e-9 and "NICHT GEBAUT" in b_g[0]["element"], "F5 Guard Ausladung -> nicht gebaut")

# F6: Anlauf (Boeschung) - Fusskante Ecke (-0,4; 0,5) und Nordende (-0,05; -0,6) am Pflaster, Oberkante 2,3 buendig in der Wand
PA = dict(senkrecht={"ECK": [[n] + pix(n, (-0.4, 0.5, 0.3)) for n in ("k1", "k3", "k4")], "NE": [[n] + pix(n, (-0.05, -0.6, 0.3)) for n in ("k1", "k3", "k4")]},
          hoehen={"OB": {"an": "NE", "obs": [[n] + pix(n, (-0.05, -0.6, 2.3)) for n in ("k1", "k3", "k4")]}},
          koerper=[dict(name="Anlauf", formklasse="anlauf_an_wand", vorn=["NE", "ECK"], z0="boden", z1="hoehe:OB")])
RA = F.messen(PA, T, wand); ka = RA["koerper"][0] if RA["koerper"] else None
ok(ka is not None and abs(ka["masse"]["ausladung_m"] - 0.4) < 0.01 and abs(ka["z"][1] - 2.3) < 0.01 and "grundriss_oben" in ka, "F6 Anlauf Ausladung 0,4 / Oberkante 2,3 (%s)" % (ka and ka["masse"]))
json.dump(RA, open(jp, "w")); k_a, _ = BT.vorkoerper_aus_json.__wrapped__(wk, jp)
from scipy.spatial import ConvexHull                         # Soll = konvexe Huelle Fusspunkte + Wandpunkte unten/oben (vor der Wand x <= 0)
v_soll = ConvexHull([(-0.4, 0.5, 0), (-0.05, -0.6, 0), (0, 0.5, 0), (0, -0.6, 0), (0, 0.5, 2.3), (0, -0.6, 2.3)]).volume
ok(abs(k_a.volume() - v0 - v_soll) < 0.02, "F6 Keil vor der Wand +%.3f m3 (Soll %.3f)" % (k_a.volume() - v0, v_soll))
PA["senkrecht"]["ECK"][1][1] += 150
RA2 = F.messen(PA, T, wand)
ok(not RA2["koerper"] and "Streuung" in RA2["nicht_gebaut"][0]["grund"], "F6 uneinige Fusskante -> nicht gebaut (%s)" % (RA2["nicht_gebaut"][:1]))
print("ERGEBNIS:", "alle gruen" if not FAIL else "%d rot" % len(FAIL))
sys.exit(1 if FAIL else 0)
