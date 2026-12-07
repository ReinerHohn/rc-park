#!/usr/bin/env python3
"""test_abweichung_laufzeit.py - Laufzeit-Umbauten im Abweichungsfinder (07.12.2026, Profil Stand 20261207_103053: Finder 371 s, zeitv_maske 33 s,
richtungs_dt 25 s davon np.isin 7 s) sind BITGLEICH zum alten Weg. Synthetisch, CPU, < 5 s.
  1. zeitv_maske mit Achsenkasten-Vorfilter (RCPARK_ZEITV_VORFILTER) == ohne: Maske und ZEITV_PX gleich, Kapseln nah/fern/schraeg/am Kastenrand.
  2. richtungs_dt mit Klassenmasken per Vergleich (RCPARK_RDT_VERGLEICH) == np.isin-Weg: alle 8 Distanzkarten und Klassen gleich (auch leere Klasse).
  3. Vorfilter wirkt: ferne Kapsel rechnet keine Punkte (Zeit nur Anzeige).
Echte Gegenprobe: ganzer Finder alt/neu auf dem Stand (abweichungen.json gleich, Doku/projekt/betrieb/laufzeit-gpu.md).
Aufruf: tools/py tools/test_abweichung_laufzeit.py   rc 0 = gleich, 1 = Abweichung."""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, cv2
import abweichungsfinder as AF

F = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text, flush=True)
    if not ok: F.append(text)

rng = np.random.default_rng(7)
H, W = 700, 900
P3 = np.stack([rng.uniform(-10, 10, (H, W)), rng.uniform(-5, 5, (H, W)), rng.uniform(0, 30, (H, W))], -1).astype(np.float32)
hit = rng.random((H, W)) < 0.8
kaps = [dict(element="uhr", a=np.array([1.0, 0.0, 15.0]), b=np.array([2.5, 0.3, 16.0]), r=0.4),     # nah, schraeg
        dict(element="uhr", a=np.array([0.0, 0.0, 10.0]), b=np.array([0.0, 0.0, 10.0]), r=0.6),     # Kugel (a == b)
        dict(element="fern", a=np.array([50.0, 50.0, 50.0]), b=np.array([51.0, 50.0, 50.0]), r=0.5),  # ausserhalb aller Punkte
        dict(element="rand", a=np.array([-9.9, -4.95, 0.05]), b=np.array([-9.0, -4.0, 1.0]), r=0.05)]  # am Rand der Punktwolke
# Punkte exakt auf der Kastenkante (Abstand r + TOL_M auf einer Achse)
k0 = kaps[0]; rr = k0["r"] + AF.TOL_M
P3[5, 5] = (k0["a"] - np.array([rr, 0, 0])).astype(np.float32); P3[5, 6] = (k0["b"] + np.array([0, 0, rr])).astype(np.float32); hit[5, 5:7] = True

pruef(hasattr(AF, "ZEITV_VORFILTER") and hasattr(AF, "RDT_VERGLEICH"), "Schalter ZEITV_VORFILTER / RDT_VERGLEICH vorhanden (alter Stand: fehlen)")
print("1. zeitv_maske: Vorfilter == voller Weg")
AF.ZEITV[:] = kaps
erg = {}; zeilen = {}; norm0 = np.linalg.norm
for vf in (False, True):
    AF.ZEITV_VORFILTER = vf; AF.ZEITV_PX.clear(); zl = []; t0 = time.time()
    np.linalg.norm = lambda x, *a_, **k_: (zl.append(len(x)), norm0(x, *a_, **k_))[1]
    try: m = AF.zeitv_maske(P3, hit, "f1")
    finally: np.linalg.norm = norm0
    erg[vf] = (m, {k: dict(v) for k, v in AF.ZEITV_PX.items()}, time.time() - t0); zeilen[vf] = sum(zl)
pruef(zeilen[True] * 20 < zeilen[False], f"Vorfilter rechnet Abstaende nur im Kapselkasten: {zeilen[True]} statt {zeilen[False]} Punkte")
pruef(np.array_equal(erg[False][0], erg[True][0]) and erg[False][0].sum() > 100, f"Maske gleich ({int(erg[True][0].sum())} Pixel maskiert)")
pruef(erg[False][1] == erg[True][1], f"ZEITV_PX gleich {erg[True][1]}")
print(f"   Zeit voll {erg[False][2] * 1000:.0f} ms, Vorfilter {erg[True][2] * 1000:.0f} ms")

print("3. ferne Kapsel rechnet nichts")
AF.ZEITV[:] = [kaps[2]]; AF.ZEITV_VORFILTER = True; AF.ZEITV_PX.clear()
m = AF.zeitv_maske(P3, hit, "f1")
pruef(not m.any() and not AF.ZEITV_PX, "fern: leer, keine Zaehlung")
AF.ZEITV[:] = []; AF.ZEITV_PX.clear()

print("2. richtungs_dt: Vergleich == np.isin")
mk = np.zeros((H, W), np.uint8)
for _ in range(60):
    p = rng.integers(0, [W, H], 2); q = p + rng.integers(-200, 200, 2); cv2.line(mk, tuple(int(x) for x in p), tuple(int(x) for x in q), 1, 1)
cv2.circle(mk, (450, 350), 120, 1, 1)
maske = mk.astype(bool); win = AF.richtung(maske)
win[(win >= 90) & (win < 112.5)] = 0.0                                            # eine Klasse leer (Zweig 'sel.any() falsch')
res = {}
for v in (False, True):
    AF.RDT_VERGLEICH = v; t0 = time.time(); res[v] = AF.richtungs_dt(maske, win) + (time.time() - t0,)
gleich = all(np.array_equal(a, b) for a, b in zip(res[False][0], res[True][0])) and np.array_equal(res[False][1], res[True][1])
pruef(gleich, f"8 Distanzkarten + Klassen gleich (Zeit isin {res[False][2] * 1000:.0f} ms, Vergleich {res[True][2] * 1000:.0f} ms)")

print("ERGEBNIS:", "BESTANDEN" if not F else f"{len(F)} FEHLER")
sys.exit(1 if F else 0)
