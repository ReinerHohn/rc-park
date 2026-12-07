#!/usr/bin/env python3
"""test_anbau_wandlage_absatz.py - synthetischer Test (07.12.2026, Befund ABW108 Schwabentor-1122: Turmkoerper ueber z 28,5 gestuft (ABW107), aber Reliefplatten,
Uhr und - ueber die Reliefplatte - Ortsteine blieben an der ALTEN (unteren) Wandlage; Abweichungsfinder 45,6 -> 55,7, ortsteine_f00 +7,6).
Klasse: an der Wand haengende Bauteile lesen die Wandlage hoehenabhaengig aus DERSELBEN Quelle wie der gestufte Koerper (schleife_korrekturen 'wandversatz_abschnitt'
aus tools/turm_vektor.abschnitt_korrekturen):
  bauteile.wand_hoehenbaender        Hoehenbaender einer Wand mit konstanter Wandlage (Bruchstellen der Abschnitte; Zuordnung wie wandversatz_fassade)
  fassaden_kette.relief_platte       Reliefplatte je Hoehenband auf der am Koerper gemessenen Flaeche (vorher EINE Flaeche je Wand = Median ueber alle Hoehen)
  fassaden_kette.koerper_flaeche_neigung(z_band=)  Neigung je Band
  bauteile.uhren_aus_json            Wandlage je Uhr (wandversatz_fassade MIT Hoehe der Scheibe) statt je Fassade
Synthetik: Kasten-Turm, Wand +x bei x 0 bis z 10, darueber 0,60 m zurueck (x -0,60; tiefer als die Plattentiefe 0,40 - die Platte darf nicht an -tiefe kleben). Gegenproben: Wand ohne Abschnitt / Anbauteil unter dem Absatz unveraendert.
< 20 s, ohne Daten."""
import os, sys, json, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from manifold3d import Manifold as M

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text)
    if not ok: F.append(text)

ZA, ZK, R = 10.0, 20.0, 0.60                                             # Absatz, Wandkopf, Ruecksprung
from pfade import temp_ordner
TMP = temp_ordner("test_anbau_wl_")
# gestufter Koerper: x -6..0 unten, x -6..-0,4 oben; y -3..3
koerper = M.cube([6.0, 6.0, ZA + 0.001]).translate([-6.0, -3.0, 0.0]) + M.cube([6.0 - R, 6.0, ZK - ZA]).translate([-6.0, -3.0, ZA])
O, N = [0.0, 0.0], [1.0, 0.0]
kp = os.path.join(TMP, "schleife_korrekturen.json")
json.dump(dict(korrekturen=[dict(id="ab_f00", art="wandversatz_abschnitt", fassade="f00", o=O, n=N, w_soll=-R, z0=ZA, z1=ZK + 1.0, angenommen=True,
                                 quelle="tools/turm_vektor.py")]), open(kp, "w"))


def front_x(m, z, y=0.0):
    """aeusserste x des Koerpers m auf Hoehe z bei y (Scheibe 2 cm)."""
    s = m ^ M.cube([40.0, 0.02, 0.02]).translate([-20.0, y - 0.01, z - 0.01])
    if s.is_empty(): return None
    return float(np.asarray(s.bounding_box())[3])


import bauteile as B
# 1. Hoehenbaender
bd = B.wand_hoehenbaender(kp, O, N, 0.0, 19.0) if hasattr(B, "wand_hoehenbaender") else None
pruef(bd is not None and len(bd) == 2 and abs(bd[0][1] - ZA) < 1e-6, f"wand_hoehenbaender: 2 Baender mit Bruchstelle z {ZA} ({bd})")
bd2 = B.wand_hoehenbaender(kp, O, [0.0, 1.0], 0.0, 19.0) if hasattr(B, "wand_hoehenbaender") else None
pruef(bd2 == [(0.0, 19.0)], f"Gegenprobe: Wand anderer Richtung ohne Abschnitt -> ein Band ({bd2})")
bd3 = B.wand_hoehenbaender(kp, [0.0 + 1.5, 0.0], N, 0.0, 19.0) if hasattr(B, "wand_hoehenbaender") else None
pruef(bd3 == [(0.0, 19.0)], f"Gegenprobe: parallele Wand 1,5 m davor (andere Wand) -> ein Band ({bd3})")

# 2. Reliefplatte je Band
import fassaden_kette as FK
from relief_einsatz import koerper as relief_koerper
px = 0.05; Hh, Ww = int(14.0 / px), int(4.0 / px)        # Bild z 0-14: 2 von 3 Sonden unten (wie Schwabentor z 0-36,4, Absatz 28,5); Ruecksprung 0,60 > Plattentiefe 0,40
npz = os.path.join(TMP, "w_test_voll.npz")
np.savez_compressed(npz, rel=np.zeros((Hh, Ww), np.float32), a=np.array([0.0, -2.0]), t=np.array([0.0, 1.0]), n=np.array([1.0, 0.0]), u0=0.0, z0=0.0, px=px,
                    oeffnung=np.zeros((Hh, Ww), bool), putz_niveau_m=0.0)
fl = FK.flaeche_relief(koerper, npz)
alt = relief_koerper(npz, tiefe=0.4, flaeche=fl, kontur=False) ^ (koerper + koerper.translate((0.8, 0.0, 0.0)))
print(f"     alter Weg (eine Flaeche je Wand {fl:+.3f}): Platte oben x {front_x(alt, 12.0):+.3f}, unten {front_x(alt, 5.0):+.3f}")
if hasattr(FK, "relief_platte"):
    pl, vm = FK.relief_platte(koerper, npz, fl, None, lambda f_, ng_, dt_=0.0: relief_koerper(npz, tiefe=0.4 + dt_, flaeche=f_, flaeche_neigung=ng_, kontur=False), kp)
    pl = pl ^ (koerper + koerper.translate((0.8, 0.0, 0.0)))
    xo, xu = front_x(pl, 12.0), front_x(pl, 5.0)
    print(f"     relief_platte: oben x {xo}, unten {xu}; {vm}")
    pruef(xo is not None and abs(xo - (-R)) < 0.03 and float(np.asarray(pl.bounding_box())[0]) < -R - 0.3, f"Reliefplatte ueber dem Absatz auf der zurueckgesetzten Wand (x {xo}, Soll {-R:+.2f} +- 0,03)")
    pruef(xu is not None and abs(xu - 0.0) < 0.03, f"Reliefplatte unter dem Absatz unveraendert auf der unteren Wand (x {xu}, Soll 0 +- 0,03)")
    k2 = M.cube([6.0, 6.0, ZK]).translate([-6.0, -3.0, 0.0])                      # Gegenprobe: lotrechter Koerper, gleiche Korrektur-Datei -> keine Teilung
    pl2, vm2 = FK.relief_platte(k2, npz, FK.flaeche_relief(k2, npz), None, lambda f_, ng_, dt_=0.0: relief_koerper(npz, tiefe=0.4 + dt_, flaeche=f_, flaeche_neigung=ng_, kontur=False), kp)
    pruef(vm2 is None and abs(front_x(pl2, 12.0) - 0.0) < 0.03, f"Gegenprobe: Koerper ohne Stufe -> eine Platte wie bisher (Vermerk {vm2})")
else:
    pruef(False, "fassaden_kette.relief_platte fehlt (Reliefplatte liest EINE Wandlage je Wand)")
ng = FK.koerper_flaeche_neigung.__code__.co_varnames
pruef("z_band" in ng, "koerper_flaeche_neigung kennt z_band (Neigung je Hoehenband)")

# 3. Uhr je Hoehe (Ring-Zweig ohne Zifferblatt)
uj = os.path.join(TMP, "uhren_auto.json")
json.dump({"f00": dict(o=[0.0, -2.0], d=[0.0, 1.0], n=[1.0, 0.0], uhren=[dict(u=2.0, z=15.0, d_aussen=2.0, d_innen=1.4), dict(u=2.0, z=5.0, d_aussen=2.0, d_innen=1.4)])}, open(uj, "w"))
json.dump(json.load(open(kp)), open(os.path.join(TMP, "schleife_korrekturen.json"), "w"))
ku, bu = B.uhren_aus_json(koerper, uj)
xo, xu = front_x(ku, 15.0 + 0.85, 0.0), front_x(ku, 5.0 + 0.85, 0.0)          # Ring (r 0,7..1,0) oben/unten an der Scheibenmitte
pruef(xo is not None and abs(xo - (-R + 0.10)) < 0.02, f"Uhr ueber dem Absatz: Ring 10 cm vor der zurueckgesetzten Wand (x {xo}, Soll {-R + 0.10:+.2f})")
pruef(xu is not None and abs(xu - 0.10) < 0.02, f"Uhr unter dem Absatz unveraendert (x {xu}, Soll +0,10)")
km = [b for b in bu if "kreis" in b]
pruef(len(km) == 2 and abs(km[0]["kreis"]["mitte"][0] - (-R)) < 0.02, f"Kreis-Beleg der oberen Uhr auf der gesetzten Wand ({[b['kreis']['mitte'] for b in km]})")

print(f"\n{'ALLES OK' if not F else str(len(F)) + ' FEHLER'}")
sys.exit(1 if F else 0)
