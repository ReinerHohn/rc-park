#!/usr/bin/env python3
"""test_vorbau_raehm_kanten.py - synthetisch, CPU, < 10 s (11.12.2026, Abweichungsliste V3 Rang 3 'Nord-Vorbau Oberteil: Rahmenbalken zu massig').

URSACHE: bauteile.vorbauten_aus_json baute den Raehm ab galerie.z_dach (Ebenen-Sweep, Schwabentor Nord 15,94 = Oberkante Wandgemaelde an der WAND, triangulierte
Fotokante w +0,26) bis zur Sweep-Traufe 16,34, darueber 0,20 m Luecke bis zur Vordach-Traufplatte -> ~0,75 m dunkles Band; die Fotos triangulieren die
Raehm-Unterkante an der FRONT bei 16,49 (41 Kameras, w +1,23, sz 0,005).
Geprueft:
  1. raehm_waehlen (tools/vorbau_raehm_kanten.py): Frontkante 16,49 gewaehlt; NICHT die Vordach-Traufkante 16,63 (mehr Kameras, aber naeher an der Traufe als
     an der Front - ROTE PROBE ohne w_traufe waehlt sie), nicht die Wandkante 15,95, nicht die mehrdeutige Kante ohne waagrechten Blick (16,39).
  2. Guard: nichts an der Front -> None + Grund; zu wenige Kameras -> None.
  3. bauteile.raehm_hoehe: Messung -> Unterkante 16,49, Oberkante Vordach-Unterseite (z_t - 0,15 + 0,02); unter Holm + 0,5 / ueber der Traufe / ohne
     Messung -> alter Weg (z_dach, None); Mindesthoehe 0,07 (Druck).
  4. vorbauten_aus_json (Generator): mit vorbau_raehm_kanten.json ist die Front zwischen den Pfosten bei z 16,2 OFFEN und bei z 16,52 Raehm; Pfosten reicht bis
     an den Raehm; ROTE PROBE OHNE_RAEHM_KANTEN=1 = alter Weg (Raehm schon bei z 16,0 -> massiv).
"""
import os, sys, json, numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
from manifold3d import Manifold as M
import bauteile as B
import vorbau_raehm_kanten as VR
from pfade import temp_ordner

FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)

def mit_env(env, f, *a):
    alt = {k_: os.environ.get(k_) for k_ in env}; os.environ.update(env)
    try: return f(*a)
    finally:
        for k_, v_ in alt.items():
            if v_ is None: os.environ.pop(k_, None)
            else: os.environ[k_] = v_

def belegt(k, x0, x1, y0, y1, z, dz=0.01):
    """Volumen des Modells in einer duennen Scheibe um z im Fenster (m3) > 0 = belegt."""
    return (k ^ M.cube((x1 - x0, y1 - y0, 2 * dz)).translate((x0, y0, z - dz))).volume() > 1e-7

# Kanten wie gemessen (Schwabentor f00, Stand kurz_20261210_230349, audit/vorbau_raehm_kanten.json), Front w 1,30, Traufe w 1,55
def kante(z, w, n, vz, md=False, waag=True, sw=0.005):
    k = dict(z=z, w=w, n_kam=n, vorzeichen=vz, belegt=True, sw=sw, sz=0.005, waagrecht=dict(gesehen=waag))
    if md: k["tiefe_mehrdeutig"] = True
    return k
KANTEN = [kante(16.63, 1.55, 43, -1), kante(16.49, 1.225, 41, 1, md=True, waag=True), kante(16.39, 1.12, 38, -1, md=True, waag=False),
          kante(16.36, -0.09, 29, 1), kante(15.95, 0.20, 30, 1, md=True), kante(16.25, 1.77, 31, -1)]

print("1. raehm_waehlen")
b, kand, gr = VR.raehm_waehlen(KANTEN, 1.30, 15.14, 16.69, w_traufe=1.55)
pruef(b is not None and abs(b["z"] - 16.49) < 1e-9 and len(kand) == 1, f"Frontkante 16,49 gewaehlt ({gr})")
b0, _, gr0 = VR.raehm_waehlen(KANTEN, 1.30, 15.14, 16.69, w_traufe=None)
pruef(b0 is not None and abs(b0["z"] - 16.63) < 1e-9, f"ROTE PROBE ohne Traufen-Tiefe: die Vordach-Traufkante 16,63 (43 Kameras) wuerde gewaehlt ({gr0})")
b1, _, _ = VR.raehm_waehlen([k for k in KANTEN if k["z"] != 16.49], 1.30, 15.14, 16.69, w_traufe=1.55)
pruef(b1 is None, "ohne die Frontkante: 16,39 (mehrdeutig, kein waagrechter Blick), Wandkanten, Traufe -> None")

print("2. Guard")
b2, k2, gr2 = VR.raehm_waehlen([kante(16.49, 1.225, 2, 1)], 1.30, 15.14, 16.69, w_traufe=1.55)
pruef(b2 is None and "Kameras" in gr2, f"2 Kameras < MIN_KAM -> None ({gr2[:60]})")
b3, _, _ = VR.raehm_waehlen([kante(14.0, 1.3, 40, 1)], 1.30, 15.14, 16.69, w_traufe=1.55)
pruef(b3 is None, "Kante unter dem Band -> None")

print("3. raehm_hoehe")
RK = dict(raehm_unten=16.49, wahl=dict(n_kam=41, w=1.225, sz=0.005)); VP = dict(z_t=16.69, w_t=1.2); V = dict(z_traufe=16.34)
zr, zt, t = B.raehm_hoehe(RK, 15.94, 11.97, VP, V)
pruef(abs(zr - 16.49) < 1e-9 and abs(zt - (16.69 - B.VORDACH_DACHHAUT + 0.02)) < 1e-9 and "Frontkante" in t, f"Messung -> Raehm {zr:.2f}-{zt:.2f} ({t[:70]})")
pruef(B.raehm_hoehe(None, 15.94, 11.97, VP, V) == (15.94, None, ""), "ohne Messung -> alter Weg (z_dach, None)")
zr_, zt_, t_ = B.raehm_hoehe(dict(raehm_unten=12.1), 15.94, 11.97, VP, V)
pruef(zr_ == 15.94 and zt_ is None and "Guard" in t_, "Unterkante unter Holm + 0,5 -> verworfen, alter Weg")
zr_, zt_, _ = B.raehm_hoehe(dict(raehm_unten=16.8), 15.94, 11.97, VP, V)
pruef(zr_ == 15.94 and zt_ is None, "Unterkante ueber der Vordach-Traufe -> verworfen, alter Weg")
zr_, zt_, _ = B.raehm_hoehe(dict(raehm_unten=16.55), 15.94, 11.97, VP, V)
pruef(abs((zt_ - zr_) - B.RAEHM_MIN_M) < 1e-9, f"Mindesthoehe {B.RAEHM_MIN_M} m (Druck): {zr_:.3f}-{zt_:.3f}")

print("4. Generator vorbauten_aus_json")
td = temp_ordner("test_vorbau_raehm_kanten_")
wand = M.cube((6, 14, 24)).translate((-6, -7, 0))
KM = dict(ausladung=1.30, kasten=dict(z_unten=10.65, z_oben=11.97, u0=-3.8, u1=4.4, breite=8.2),
          pfosten=[dict(u=-3.5, breite=0.26, punkte=200), dict(u=0.4, breite=None, punkte=50), dict(u=4.2, breite=None, punkte=50)])
G = dict(u0=-4.0, u1=4.6, z0=10.0, z1=20.0, raster=0.2, w=[[0.0]], koerper=dict(u0=-4.0, u1=4.6, z0=10.0, z1=13.0, w_median=1.2, w_p90=1.3),
         galerie=dict(z_dach=15.94, pfosten=[], vordach=dict(z_traufe=16.34, z_anschluss=20.25)), kanten_mass=KM)
f = os.path.join(td, "vorbauten_auto.json"); json.dump(dict(fassaden=[dict(id="f00", o=[0.0, 0.0], d=[0.0, 1.0], n=[1.0, 0.0], w_wand=0.0, gruppen=[G])]), open(f, "w"))
json.dump(dict(fassaden=[dict(id="f00", gruppe=0, profil=True, u0=-4.2, u1=4.9, w_t=1.55, z_t=16.69, z_a=20.25, c=2.0, As=1.8, familie="geschweift")]),
          open(os.path.join(td, "vordach_profil.json"), "w"))
json.dump(dict(fassaden=[dict(id="f00", gruppe=0, raehm_unten=16.49, wahl=dict(n_kam=41, w=1.225, sz=0.005))]), open(os.path.join(td, "vorbau_raehm_kanten.json"), "w"))
k4, b4 = B.vorbauten_aus_json(wand, f)
feld = (0.9, 1.35, -1.5, -0.5)                                       # Front zwischen Pfosten u -3,5 und 0,4 (Raehm 0,26 tief: x 1,04..1,30)
pruef(not belegt(k4, *feld, 16.2), "z 16,20 an der Front zwischen den Pfosten OFFEN (Foto: Wandgemaelde sichtbar)")
pruef(belegt(k4, 1.1, 1.29, -1.5, -0.5, 16.52), "z 16,52 Raehm an der Front")
pruef(belegt(k4, 1.0, 1.35, 0.25, 0.55, 16.4), "Pfosten u 0,4 reicht bis an den Raehm (z 16,40 belegt)")
pruef("Frontkante" in json.dumps(b4, ensure_ascii=False), "Beleg nennt die triangulierte Frontkante")
k4r, _ = mit_env({"OHNE_RAEHM_KANTEN": "1"}, B.vorbauten_aus_json, wand, f)
pruef(belegt(k4r, *feld, 16.0) and not belegt(k4, *feld, 16.0), "ROTE PROBE OHNE_RAEHM_KANTEN=1: Raehm schon bei z 16,00 (alter Weg, massiv); neu offen")

print("ERGEBNIS:", "alle ok" if not FEHLER else f"{len(FEHLER)} FEHLER")
sys.exit(1 if FEHLER else 0)
