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
# 30.11.2026 Sued f01 'Verdachung' als 1,2-m-Platte (Kette 1130, audit/linien_auto.json): Kanten 17,604 flach (Bild), 18,016 kappa 0,125 (gemalte Inschrift
# 'Friburgi' + Heiligenschein, Durchgang 0,38 in 9 Fotos), 18,732 kappa 0,096 (Unterkante Kupferleiste, Durchgang 0,91), 18,831 flach (Leiste am Wandanschluss).
# Foto mit eingezeichneten Hoehen: /media/oem/rcdaten/tmp/zonen_vb_1130/linien_f01.jpg. Soll: keine Platte 17,6-18,8, nur die Leiste um 18,7-18,9.
def k2(z, u0, u1, n, med, q25, q75, d=None, s=None, nk=None, dg=None):
    K = dict(z=z, u0=u0, u1=u1, fotos=n, punkte=100, w_med=med, w_q25=q25, w_q75=q75, kappa=(dict(d=d, d_wand=d, streuung=s, fotos=nk) if d is not None else {}))
    if dg is not None: K["durchgang"] = dg; K["durchgang_fotos"] = nk
    return K
KK = [k2(17.604, -0.55, 3.45, 36, 0.014, -0.014, 0.11, -0.054, 0.018, 22, 0.43), k2(18.016, -0.55, 3.7, 57, -0.044, -0.139, 0.063, 0.162, 0.021, 11, 0.38),
      k2(18.732, -2.55, 3.45, 31, 0.151, -0.012, 0.252, 0.096, 0.024, 22, 0.91), k2(18.831, -2.55, 3.7, 62, 0.046, 0.008, 0.078, -0.032, 0.023, 21, 0.93)]
for K in KK: L.ausladung_entscheiden(K, DMIN)
if KK[1]["zustand"] == "vor": fehler.append(f"f01 z 18,016 (gemalte Inschrift, Durchgang 0,38) wird als vorstehend gebaut ({KK[1]['ausladung_aus']})")
if KK[2]["zustand"] != "vor": fehler.append(f"f01 z 18,732 (Kupferleiste, Durchgang 0,91) verloren ({KK[2]['ausladung_aus']})")
BB = [L.bauteil_aus_profil(P_, 12.0, [], DMIN) for P_ in L.profile_bilden(KK, DMIN)]
for B_ in BB:
    if B_["z1"] - B_["z0"] > 0.4: fehler.append(f"f01: Linien-Bauteil z {B_['z0']}-{B_['z1']} ({B_['z1'] - B_['z0']:.2f} m hoch) statt duenner Leiste")
if not any(18.6 <= B_["z0"] <= 18.8 and B_["z1"] <= 19.0 for B_ in BB): fehler.append(f"f01: Leiste um z 18,73 nicht gebaut ({[(B_['z0'], B_['z1']) for B_ in BB]})")
# Durchgang am Bild: durchgehender Sprung (Leiste) gegen Buchstabenreihe (gleicher Zeilenmedian-Sprung, nur an Buchstaben)
if not hasattr(L, "durchgang_im_foto"): fehler.append("durchgang_im_foto fehlt (Durchgaengigkeit der Kante je Foto wird nicht gemessen)")
else:
    rast = (0.0, 2.0, 0.01); g1 = np.full((200, 400), 200, np.uint8); g1[100:] = 90                     # Leiste: Kante bei z 1,0 ueber die ganze Breite
    g2 = np.full((200, 400), 200, np.uint8)
    for j in range(0, 400, 40): g2[100:115, j:j + 14] = 60                                          # Schriftzeile: Buchstaben 14 cm, Luecken 26 cm
    d1 = L.durchgang_im_foto(g1, rast, 0.0, 4.0, 1.0); d2 = L.durchgang_im_foto(g2, rast, 0.0, 4.0, 1.0)
    if d1 is None or d1 < 0.9: fehler.append(f"durchgehende Kante Durchgang {d1} (erwartet >= 0,9)")
    if d2 is None or d2 >= L.DURCHGANG_MIN: fehler.append(f"Buchstabenreihe Durchgang {d2} (erwartet < {L.DURCHGANG_MIN})")
for f in fehler: print("FEHLER", f)
print(f"{len(fehler)} Fehler"); sys.exit(1 if fehler else 0)
