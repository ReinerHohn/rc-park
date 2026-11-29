#!/usr/bin/env python3
"""test_linien_kappa_uebertragen.py - kappa gegen Sweep + Uebertragung nie groesser als an der Quelle belegt (29.11.2026, Schwabentor Nord-"Balken" 0,75 m).

Werte aus audit/linien_auto.json der Ketten 1129a/1129b (Fall f00 z 5,755 und die vier echten kappa-Kanten). LINIEN_PFAD=<alte Datei> prueft eine andere Fassung.
Verwandt: tools/linien_bauteile.py (ausladung_entscheiden, ausladung_belegt, ausladung_uebertragen)."""
import os, sys, copy, importlib.util
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
pfad = os.environ.get("LINIEN_PFAD", os.path.join(HIER, "linien_bauteile.py"))
sp = importlib.util.spec_from_file_location("linien_t", pfad); L = importlib.util.module_from_spec(sp); sp.loader.exec_module(L)
DMIN = 0.07; fehler = []
def kante(z, med, q25, q75, n, d, s, nk):
    return dict(z=z, u0=-6.02, u1=-1.52, fotos=n, w_med=med, w_q25=q25, w_q75=q75, kappa=dict(d=d, d_wand=d, streuung=s, z=z, fotos=nk, spanne=0.8))
# Fehlkante (Foto: glatte Quader am Bogenansatz, kein Balken)
K = kante(5.755, 0.058, -0.028, 0.131, 24, 0.752, 0.148, 28); L.ausladung_entscheiden(K, DMIN)
if K["zustand"] != "unbestimmt": fehler.append(f"Nord z 5,755: kappa 0,752 gegen Sweep-IQR 0,159 wird gebaut ({K['zustand']}, {K.get('ausladung')})")
# echte kappa-Kanten beider Laeufe muessen bleiben
for z, med, q25, q75, n, d, s, nk in ((27.93, -0.173, -0.19, -0.114, 15, 0.137, 0.066, 15), (18.02, -0.044, -0.161, 0.064, 12, 0.147, 0.023, 12),
                                       (27.91, -0.165, -0.184, -0.045, 16, 0.15, 0.031, 16), (17.92, 0.002, -0.155, 0.089, 13, 0.129, 0.025, 13)):
    K = kante(z, med, q25, q75, n, d, s, nk); L.ausladung_entscheiden(K, DMIN)
    if K["zustand"] != "vor": fehler.append(f"echte kappa-Kante z {z} verloren ({K['ausladung_aus']})")
# Uebertragung: Quelle per kappa 0,752 +- 0,148 belegt -> Ziel hoechstens 0,604, Audit sagt 'uebertragen'
Kq = dict(z=5.755, u0=-6.02, u1=-1.52, fotos=24, aus="kappa (28 Fotos, +-0.148)", kappa=dict(d=0.742, d_wand=0.752, streuung=0.148, z=5.647, fotos=28))
B = dict(typ="band", z0=5.541, z1=6.134, u0=-6.02, u1=-1.52, ausladung=0.752, profil=[[5.541, 0.0], [5.755, 0.752], [6.134, 0.752]], kanten=[Kq])
waende = {"f00": dict(bauteile=[B], unbestimmt=[]), "f01": dict(bauteile=[], unbestimmt=[dict(z=5.92, u0=0.95, u1=5.95, fotos=9)])}
L.ausladung_uebertragen(copy.deepcopy(waende) and waende, DMIN)
T = waende["f01"]["bauteile"]
if not T: fehler.append("keine Uebertragung nach f01 (erwartet: mit gekappter Ausladung)")
else:
    t = T[0]; pmax = max(p[1] for p in t["profil"])
    if t["ausladung"] > 0.752 - 0.148 + 1e-6 or pmax > 0.752 - 0.148 + 1e-6: fehler.append(f"uebertragen {t['ausladung']} / Profil {pmax} > an der Quelle belegt 0,604")
    if "uebertragen" not in str(t.get("ausladung_aus", "")): fehler.append(f"Audit sagt nicht 'uebertragen': {t.get('ausladung_aus')}")
# Quelle mit Sweep-Median: unveraendert uebertragen
Bs = dict(typ="band", z0=2.162, z1=2.413, u0=3.48, u1=4.48, ausladung=0.181, profil=[[2.162, 0.0], [2.413, 0.181]], kanten=[dict(z=2.3, aus="Sweep-Median (14 Fotos, q25 +0.05)")])
w2 = {"f00": dict(bauteile=[Bs], unbestimmt=[]), "f03": dict(bauteile=[], unbestimmt=[dict(z=2.3, u0=1.9, u1=3.65, fotos=7)])}
L.ausladung_uebertragen(w2, DMIN)
if not w2["f03"]["bauteile"] or abs(w2["f03"]["bauteile"][0]["ausladung"] - 0.181) > 1e-6: fehler.append("Sweep-belegte Quelle wird nicht mehr 1:1 uebertragen")
# kappa mit springender Kante: die Hoehen je Foto aus der 1129b-Probe (zwei Lagerfugen 5,50 / 6,00; nahe Fotos oben, ferne gemischt) -> kein kappa
import numpy as np
beob = [(53.2, 5.986), (54.2, 5.52), (26.0, 5.532), (75.5, 5.508), (75.5, 5.508), (75.5, 5.976), (75.5, 5.504), (75.6, 5.974), (55.2, 5.97), (55.3, 5.983),
        (41.3, 5.513), (41.1, 5.506), (35.2, 5.505), (21.4, 5.987), (21.5, 5.993), (8.4, 6.014), (8.5, 6.013), (10.7, 5.996), (10.7, 6.012), (10.6, 5.999),
        (10.6, 6.005), (19.6, 6.005), (58.0, 5.505), (62.8, 5.533)]
echt = [(cw, 5.6 + 0.15 * (5.6 - 1.4) / cw + 0.01 * ((i % 3) - 1)) for i, (cw, _) in enumerate(beob)]          # echte Ausladung 0,15 m, 1 cm Rauschen
F0 = dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0])
for name, B_, soll in (("springende Kante", beob, False), ("echte Kante 0,15 m", echt, True)):
    tab = {}; fotos = []
    for i, (cw, zb) in enumerate(B_):
        g = np.zeros((2, 2), np.uint8); g[0, 0] = i + 1; tab[i + 1] = zb; fotos.append((f"p{i}", g, np.array([0.0, cw, 1.4])))
    alt_k = L.kante_im_foto; L.kante_im_foto = lambda g, rast, u0, u1, z, such=0.3: (tab[int(g[0, 0])], 10.0, 1.0)
    try:
        K = dict(z=5.755, u0=-6.0, u1=-1.5); L.ausladung_kappa(fotos, (0.0, 10.0, 0.01), [K], F0, 0.0, None)
    finally: L.kante_im_foto = alt_k
    hat = "d" in K["kappa"]
    if hat != soll: fehler.append(f"kappa {name}: {'gemessen' if hat else 'verworfen'} ({K['kappa']}) - erwartet {'gemessen' if soll else 'verworfen'}")
    elif hat and abs(K["kappa"]["d"] - 0.15) > 0.03: fehler.append(f"kappa echte Kante d {K['kappa']['d']} statt 0,15")
for f in fehler: print("FEHLER", f)
print(f"{len(fehler)} Fehler"); sys.exit(1 if fehler else 0)
