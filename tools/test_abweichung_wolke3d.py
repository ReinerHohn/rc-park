#!/usr/bin/env python3
"""test_abweichung_wolke3d.py - 3D-Anteil-Test statt 2D-Wolkenprobe (13.12.2026, Plan A, Doku/projekt/kanten-messen/wolke_foto_widerspruch_1213.md).
Synthetisch (Wand x = 3,4 als Dreiecke; Wolke = Wand + Holzpfosten 1 m davor), CPU, < 5 s. Prueft die echten Funktionen wolke3d_probe + gruppe_werten:
 (1) Wolke auf der Wand (+ Pfosten davor, +-1 cm Rauschen): 'gestuetzt', beide Anteile >= 0,5 (die alte Probe sah hier nur den Pfosten);
 (2) PHANTOMSCHUTZ: Modell 0,25 m und 0,5 m senkrecht zur Wand verschoben -> 'strittig', beide Anteile < 0,5;
 (3) < 1000 Wolkenpunkte im Kasten -> 'keine_aussage' (nicht eben), auch wenn alle auf der Wand liegen;
 (4) gruppe_werten mit Malerei-Probe 'eben': gestuetzt -> farbkante_flach, Schwere 0; verschoben -> strittig, Schwere > 0; wenig Wolke -> keine Aussage,
     Schwere > 0; Schalter WOLKE3D_AN = False -> alte 2D-Probe (strittig bei wolke_m +0,5, Schwere voll);
 (5) Schwellen stehen im Register mit Beleg.
Aufruf: tools/py tools/test_abweichung_wolke3d.py  (rc 0 = gruen; RC_AF_DIR = anderer Ordner mit abweichungsfinder.py, z. B. alter Stand -> rot)"""
import os, sys, json
import numpy as np
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
if os.environ.get("RC_AF_DIR"): sys.path.insert(0, os.environ["RC_AF_DIR"])
import abweichungsfinder as AF
F = 0


def pruef(ok, t):
    global F
    print(("ok    " if ok else "FEHLER ") + t)
    if not ok: F += 1


if not hasattr(AF, "wolke3d_probe"):
    pruef(False, "wolke3d_probe fehlt (alter Stand)"); sys.exit(1)
rng = np.random.default_rng(5)
# Wand x = 3,4: y 10..20, z 10..20 als 2 Dreiecke je 1-m-Platte (gleichmaessig)
tri = []
for y in range(10, 20):
    for z in range(10, 20):
        a, b, c, d = (3.4, y, z), (3.4, y + 1, z), (3.4, y + 1, z + 1), (3.4, y, z + 1)
        tri += [[a, b, c], [a, c, d]]
tri = np.array(tri, float)
wand = np.c_[3.4 + rng.normal(0, 0.01, 60000), rng.uniform(10, 20, 60000), rng.uniform(10, 20, 60000)]
pfosten = np.c_[4.4 + rng.normal(0, 0.03, 8000), rng.uniform(10, 20, 8000), rng.uniform(10, 20, 8000)]
wolke = np.vstack([wand, pfosten]).astype(np.float32)
kasten = [[3.3, 14.0, 14.0], [3.5, 16.0, 16.0]]


def modell(dx): return dict(P=wolke, tri=tri + np.array([dx, 0, 0]))


p0 = AF.wolke3d_probe(kasten, modell(0.0))
pruef(p0["urteil"] == "gestuetzt" and p0["anteil_wolke"] >= 0.5 and p0["anteil_modell"] >= 0.5, f"(1) Wand+Pfosten: {p0['urteil']} {p0['anteil_wolke']}/{p0['anteil_modell']}")
for dx in (0.25, 0.5, -0.25):
    p = AF.wolke3d_probe(kasten, modell(dx))
    pruef(p["urteil"] == "strittig" and p["anteil_wolke"] < 0.5 and p["anteil_modell"] < 0.5, f"(2) Modell {dx:+.2f} m verschoben: {p['urteil']} {p['anteil_wolke']}/{p['anteil_modell']}")
pruef(AF.wolke3d_probe(kasten, modell(0.10))["urteil"] == "gestuetzt", "(2b) 0,10 m (< 0,15) bleibt gestuetzt")
wenig = dict(P=wand[:800].astype(np.float32), tri=tri)
pw = AF.wolke3d_probe(kasten, wenig)
pruef(pw["urteil"] == "keine_aussage" and pw["anteil_wolke"] is None, f"(3) {pw['n_wolke']} Wolkenpunkte: {pw['urteil']}")
# (4) gruppe_werten
P = rng.normal(size=(80, 3)) * 0.6 + np.array([3.4, 15.0, 15.0]); infos = {n: dict(nr=n) for n in range(4)}
alt_bf, alt_fp, alt_w = AF.bildfest_probe, AF.farb_probe, AF.WOLKE3D
AF.bildfest_probe = lambda fl_, infos_, art: (False, {}, [])
AF.farb_probe = lambda fl_, infos_, art: (True, {})


def werte(wo, wm=0.5):
    AF.WOLKE3D = wo
    fl = [dict(nr=n, fl_m2=0.5, teil_m=2.0, abw_m=0.3, wolke_m=wm) for n in range(4)]
    return AF.gruppe_werten("fehlt_kante", fl, [1.0] * 4, P, infos, None, False)[0]


try:
    g, s, k = werte(modell(0.0)), werte(modell(0.25)), werte(wenig)
    pruef(g["art"] == "farbkante_flach" and g["schwere"] == 0.0 and "bestaetigt" in g["farbkante"], f"(4a) gestuetzt trotz wolke_m +0,5: {g['art']} S {g['schwere']} '{g['farbkante']}'")
    pruef(s["art"] == "fehlt_kante" and s["schwere"] > 0 and s["farbkante"].startswith("strittig"), f"(4b) verschoben: {s['art']} S {s['schwere']} '{s['farbkante']}'")
    pruef(k["art"] == "fehlt_kante" and k["schwere"] > 0 and "keine Aussage" in k["farbkante"], f"(4c) wenig Wolke: {k['art']} S {k['schwere']} '{k['farbkante']}'")
    AF.WOLKE3D_AN = False
    o = werte(modell(0.0))
    pruef(o["art"] == "fehlt_kante" and o["farbkante"].startswith("strittig") and "wolke3d" not in o, f"(4d) Schalter aus = alte 2D-Probe: '{o['farbkante']}'")
finally:
    AF.WOLKE3D_AN = True; AF.bildfest_probe, AF.farb_probe, AF.WOLKE3D = alt_bf, alt_fp, alt_w
reg = json.load(open(os.path.join(T, "schwellen_register.json")))["eintraege"]
fehlt = [n for n in ("WOLKE3D_ABST_M", "WOLKE3D_ANTEIL", "WOLKE3D_MIN_PUNKTE", "WOLKE3D_KASTEN_M", "WOLKE3D_RASTER_M") if not (reg.get("tools/abweichungsfinder.py:" + n) or {}).get("beleg")]
pruef(not fehlt, f"(5) Register mit Beleg (fehlt: {fehlt})")
print("FEHLER gesamt:", F)
sys.exit(1 if F else 0)
