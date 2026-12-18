#!/usr/bin/env python3
"""test_anschlussdach_ohne_projektion.py - Schalter ANSCHLUSSDACH_OHNE_PROJEKTION (14.12.2026, Zweig anschluss-ohne-projektion-1214), synthetisch, CPU, < 20 s.
P1 Schalter AUS: Traufecke 0,15 m hinter der Wand wird auf die Wand projiziert (Punkt y = Wand, keine tiefe_ecken).
P2 Schalter AN: Ecke bleibt 0,15 m hinter der Wand (Punkt, tiefe_ecken L 0,15), Dach reicht im Bau mindestens 0,15 m weiter in die Wand als bei AUS.
P3 Schalter AN, Ecken genau auf der Wand: Bau identisch zu AUS.
Aufruf: tools/py tools/test_anschlussdach_ohne_projektion.py
Verwandt: tools/anschlussdach_ecken.py (Schalter), tools/bauteile.py (anschlussdach_spaet), tools/test_anschlussdach_ecken.py."""
import sys, os, json, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anschlussdach_ecken as AE, anschlussdach_mass as AM, bauteile as B

def hyp():
    prof = [[10.0, 1.9], [12.0, 0.1]]
    return dict(rund_id="t0", achse=[0.0, 8.5], wand=dict(fuss=[0.0, 10.0], d=[0.0, 1.0], e=[1.0, 0.0], abstand=1.5), raster=dict(z_B=[11.0, 12.4], z_E=[9.9, 10.9]),
                kegel=dict(z_traufe=10.0, r_traufe=1.9, z_spitze=12.0, profil=prof), schaft_profil=[[0.0, 1.9], [9.9, 1.9]], z_B=11.8, gueltig=False, grund="x",
                punkte=dict(L=[-1.2, 10.0, 10.6], B=[0.0, 10.0, 11.8], R=[1.5, 10.0, 10.4]), seiten=dict(L=dict(w=1.2, z_E=10.6), R=dict(w=1.5, z_E=10.4)))
def pg(punkt, n=8): return dict(gueltig=True, grund="ok", punkt=punkt, n_fotos=n, spreizung_grad=60.0, fehler_px_median=3.0, zufall=dict(z=7.0), fotos=[dict(foto=f"f{i}") for i in range(n)])
def pu(grund): return dict(gueltig=False, grund=grund, punkt=None, n_fotos=0, spreizung_grad=0.0, fehler_px_median=None, fotos=[])
from manifold3d import Manifold as M
FEHLER = []
def pruefe(ok, text):
    print(("OK    " if ok else "FEHLER ") + text, flush=True)
    if not ok: FEHLER.append(text)

def lauf(tiefe, an, tmp):
    E = hyp(); AE.anwenden(E, "", "", ohne_projektion=an, peil=lambda k, E_: ({"L": pg([-1.3, 10.0 + tiefe, 10.55]), "R": pg([1.6, 10.0 + tiefe, 10.3]), "B": pu("mehrdeutig")}[k], []))
    f = os.path.join(tmp, "a.json"); json.dump(dict(E, daecher=[E]), open(f, "w")); k0 = M()     # leerer Koerper = Einzelteil (16.12.: bei Koerper OHNE Wand dahinter schneidet anschlussdach_spaet das Eingreifen ab, test_anschlussdach_luecke L5)
    k1, _ = B.anschlussdach_spaet(k0, f); bb = k1.bounding_box()
    return E, k1.volume() - k0.volume(), bb[4]          # bb = (xmin,ymin,zmin,xmax,ymax,zmax)

with tempfile.TemporaryDirectory() as tmp:
    E0, v0, y0 = lauf(0.15, False, tmp); E1, v1, y1 = lauf(0.15, True, tmp); E2, v2, y2 = lauf(0.0, True, tmp)
    pruefe(E0["gueltig"] and abs(E0["punkte"]["L"][1] - 10.0) < 1e-6 and "tiefe_ecken" not in E0, f"P1 AUS: Ecke projiziert (y {E0['punkte']['L'][1]}), keine tiefe_ecken")
    pruefe(E1["gueltig"] and abs(E1["punkte"]["L"][1] - 10.15) < 1e-6 and abs(E1["tiefe_ecken"]["L"] - 0.15) < 1e-6, f"P2 AN: Ecke bleibt hinter der Wand (y {E1['punkte']['L'][1]}, Tiefe {E1.get('tiefe_ecken')})")
    pruefe(y1 - y0 >= 0.15 - 1e-6 and v1 > v0, f"P2 Bau: AN reicht {y1 - y0:.3f} m weiter in die Wand (>= 0,15), Volumen {v1:.3f} > {v0:.3f}")
    pruefe(abs(v2 - v0) < 1e-6 and abs(y2 - y0) < 1e-6, f"P3 AN bei Ecken auf der Wand = AUS (Volumen {v2:.4f} vs {v0:.4f})")
    E3, v3, y3 = lauf(-0.15, True, tmp); E4, v4, y4 = lauf(-0.15, False, tmp)
    pruefe(E3["tiefe_ecken"]["L"] < -0.14 and v3 < v4 - 0.01, f"P4 AN, Ecke 0,15 m VOR der Wand: Dachfuss endet am Eckpunkt (Volumen {v3:.3f} < AUS {v4:.3f})")
print("FEHLER:", len(FEHLER)); sys.exit(1 if FEHLER else 0)
