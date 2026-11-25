#!/usr/bin/env python3
"""test_relief_vorbau_parallaxe.py - rote Probe fuer putz_wandbild.relief_vorbau_flach (25.11.2026, Lauf 1122zf neben_detail_vorbau_f00: Wand hinter der
Holzgalerie wellig mit Brocken, unruhige Flaeche ueber dem Vordach; Foto + Handbau: glatte Wand mit flachem Wandgemaelde).

URSACHE (Beleg 1122zf w02_voll: 8,87 m2 'Tiefensprung belegt'): jede Wandkante >= 2,5 cm vor/hinter dem ZONEN-Median zaehlte als Beleg - ohne Obergrenze,
Dichte je Umriss, Fotozahl, und ohne Pruefung, ob der Koerper das Netzabbild eines Vorbauteils (Galerie-Holm/-Boden) oder die Dachflaeche des Vordachs ist;
unter 5 cm blieb das Netzrelief wellig. Synthetisch (Wand rel 0,10, Zone u 0..12, z 0..10, Vordach-Abdeckung z 7..10):
  A Parallaxe-Brocken: 2 m2 0,15 vor der Wand, 30 Umrisskanten 0,15 vor der Wand (duenn)         -> Wandebene
  B Galerie-Holm: Band 0,15 vor der Wand, dichte Wandkanten UND dichte Vorbaukanten dort          -> Wandebene (alt: belegt = ROT)
  C unter dem Vordach (z 8..9.5, dach-Maske vordach_abdeckung): dichte Kanten aus 6 Fotos       -> Wandebene (Regression Vordach-Agent)
  D Kanten aus EINEM Referenzfoto                                                                -> Wandebene (alt: belegt = ROT)
  E Wellen 3 cm (unter 'band') in der Zone                                                       -> Ebene, Streuung < 5 mm (alt: wellig = ROT)
  F echter Block 0,15 vor der Wand, Umrisskanten dicht, 6 Fotos, keine Vorbaukanten               -> bleibt
  G Kanten weit vor der Wand (Vorbau 1 m davor ausserhalb des Bands) ziehen die Bezugsebene nicht -> F bleibt, A flach
  H ausserhalb der Zone unveraendert; Guard: Wand im Vorbauraum 0,4 m gestuft -> keine Ebene (alter Weg)
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_relief_vorbau_parallaxe.py
"""
import os, sys
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import putz_wandbild as PW
from pfade import temp_ordner

F = []


def pruef(ok, text):
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F.append(text)


td = temp_ordner("test_vorbau_parallaxe_")
px = 0.05; H, W = 280, 320                                       # 16 x 14 m, u0 = 0, z0 = 0
jj, ii = np.meshgrid(np.arange(W), np.arange(H)); uu = (jj + 0.5) * px; zz = (H - 1 - ii + 0.5) * px
rng = np.random.default_rng(7)
rel = np.full((H, W), 0.10, np.float32)
zone = (uu <= 12) & (zz <= 10)
welle = zone & (zz < 7) & ~((uu > 9) & (zz > 4)); rel[welle] += (0.03 * np.sin(uu[welle] * 3.0) * np.cos(zz[welle] * 2.5)).astype(np.float32)
A = (np.abs(uu - 2.0) < 0.7) & (np.abs(zz - 2.0) < 0.7)
B = (np.abs(zz - 5.0) < 0.12) & (uu > 4.0) & (uu < 8.0)
C = (np.abs(uu - 3.0) < 1.0) & (zz > 8.0) & (zz < 9.5)
D = (np.abs(uu - 6.0) < 0.6) & (np.abs(zz - 2.0) < 0.6)
Fb = (np.abs(uu - 10.0) < 0.6) & (np.abs(zz - 5.5) < 0.6)
aussen = (uu - 14.5) ** 2 + (zz - 4) ** 2 < 0.7 ** 2
for m_ in (A, B, C, D, Fb, aussen): rel[m_] += 0.15
Z = dict(rel=rel, px=px, u0=0.0, z0=0.0, a=np.array([0.0, 0.0, 0.0]), t=np.array([0.0, 1.0, 0.0]), n=np.array([1.0, 0.0, 0.0]), oeffnung=np.zeros((H, W), bool))
f_in = os.path.join(td, "w_voll.npz"); np.savez_compressed(f_in, **Z)


def umriss(cu, cz, hu, hz, n, w, refs):
    out = []
    for _ in range(n):
        s_ = rng.uniform(-1, 1)
        if rng.random() < 0.5: p = (cu + rng.choice([-hu, hu]), cz + s_ * hz)
        else: p = (cu + s_ * hu, cz + rng.choice([-hz, hz]))
        out.append((p[0], p[1], w + rng.normal(0, 0.01), float(rng.choice(refs))))
    return out


K = [(rng.uniform(0, 12), rng.uniform(0, 10), rng.normal(0.0, 0.01), float(rng.integers(0, 20))) for _ in range(6000)]   # Wandebene (gemalt)
K += [(rng.uniform(0, 12), rng.uniform(0, 7), 0.48 + rng.normal(0, 0.01), float(rng.integers(0, 20))) for _ in range(1500)]  # Vorbau am Bandrand (Parallaxe-Haufen, schwaecher als die Wand wie 1122zf)
K += umriss(2.0, 2.0, 0.7, 0.7, 30, 0.15, range(6))             # A: duenn
K += umriss(6.0, 5.0, 2.0, 0.12, 400, 0.15, range(6))           # B: Holm - dichte Wandkanten
K += umriss(3.0, 8.75, 1.0, 0.75, 400, 0.15, range(6))          # C: unter dem Vordach
K += umriss(6.0, 2.0, 0.6, 0.6, 300, 0.15, [4])                 # D: ein Foto
K += umriss(10.0, 5.5, 0.6, 0.6, 300, 0.15, range(6))           # F: echt
K = np.array(K)
KV = np.array([(rng.uniform(4.0, 8.0), 5.0 + rng.normal(0, 0.05), 1.2) for _ in range(1500)])   # Vorbau-Ebene: Holm an seiner wahren (u, z)
zonen = [(0.0, 12.0, 0.0, 10.0)]
DACH = (uu <= 12.0) & (zz >= 7.0) & (zz <= 10.0)                        # vordach_abdeckung (Vordach-Agent, merge-probe-34)


def lauf(name, alt, kanten=K, zon=zonen, f=f_in):
    if alt: os.environ["OHNE_VORBAU_EBENE"] = "1"
    else: os.environ.pop("OHNE_VORBAU_EBENE", None)
    fo = os.path.join(td, name + ".npz"); inf = PW.relief_vorbau_flach(f, fo, zon, kanten, kanten_vb=KV, dach=DACH); os.environ.pop("OHNE_VORBAU_EBENE", None)
    return np.load(fo)["rel"], inf


def eben(N, m_): return float(np.abs(N[m_] - 0.10).max()) < 0.02


N, inf = lauf("neu", False); print("      ", {k: v for k, v in inf.items() if k != "koerper"})
pruef(eben(N, A), "A Parallaxe-Brocken (30 duenne Umrisskanten) -> Wandebene")
pruef(eben(N, B), "B Galerie-Holm (Vorbaukanten dort) -> Wandebene")
pruef(eben(N, C), "C unter dem Vordach (Traufe..Anschluss) -> Wandebene")
pruef(eben(N, D), "D Kanten aus einem Referenzfoto -> Wandebene")
pruef(float(np.std(N[welle & ~ (A | B | C | D | Fb)])) < 0.005, f"E Wellen unter 'band' -> Ebene (Streuung {np.std(N[welle & ~(A | B | C | D | Fb)]) * 1000:.1f} mm)")
pruef(float(np.median(N[Fb])) > 0.22, "F echter Block (dicht, 6 Fotos, Wandtiefe passt) bleibt")
pruef(bool(inf.get("ebene")), "Ebene angenommen (Guard gruen)")
pruef(np.abs(N[aussen] - rel[aussen]).max() < 1e-6, "H ausserhalb der Zone unveraendert")
# ROTE PROBE: alter Beleg (21.11.) haelt die Brocken fuer belegt -> der Test muss den alten Stand erkennen
No, info = lauf("alt", True)
rot = [n for n, m_ in (("A", A), ("B", B), ("C", C), ("D", D)) if not eben(No, m_)]
pruef("B" in rot and "D" in rot, f"ROTE PROBE: alter Beleg (OHNE_VORBAU_EBENE=1) baut die Brocken hinter der Galerie {rot} (erwartet B Holm-Abbild und D Ein-Foto-Kanten)")
pruef(float(np.std(No[welle & ~(A | B | C | D | Fb)])) > 0.01, "ROTE PROBE: alter Weg laesst die Wellen stehen")
# 3-Spalten-Kanten (ohne ref) bleiben gueltig: F bleibt, A flach
N3, _ = lauf("drei", False, kanten=K[:, :3])
pruef(float(np.median(N3[Fb])) > 0.22 and eben(N3, A), "Kanten ohne ref-Spalte: F bleibt, A flach")
# Guard: Wand im Vorbauraum gestuft (untere Haelfte 0,4 m zurueck) -> keine Ebene
rel2 = rel.copy(); rel2[zone & (zz < 4.5)] -= 0.40; Z2 = dict(Z, rel=rel2); f2 = os.path.join(td, "w_stufe.npz"); np.savez_compressed(f2, **Z2)
N2, inf2 = lauf("stufe", False, f=f2)
pruef(not inf2.get("ebene") and float(np.median(N2[zone & (zz < 3) & (uu > 7) & (uu < 9)])) < -0.2, f"Guard: gestufte Wand -> keine Ebene (p90 {inf2.get('ebene_p90_cm')} cm), Stufe bleibt")
print("FEHLER: %d" % len(F) if F else "alle Pruefungen bestanden")
sys.exit(1 if F else 0)
