#!/usr/bin/env python3
"""Roter Test (26.11.2026, Lauf 1122zl): Umgang-Pfosten je Wand aus der REGELMAESSIGKEIT statt fester 0,25-m-Haeufungen.

Fotozaehlung (foto_zaehlung Z-Protokolle, /media/oem/rcdaten/tmp/pfosten_zaehlung): Umgang 4 Pfosten je Seite inkl. Ecken an allen Waenden.
Kette 1122zl (pfosten_konsens, Rand 8 %): f00 4, f01 3 (Lagen 2,01 / 1,53 zwischen den Fotos 0,48 m auseinander), f02 5 (Rueckwand-Fenster u -3,8
in allen Fotos + Eckpfosten u 4,5 innerhalb des Rands, LoD2-Wand bis 5,8).
(1) ECHTE Senkenlisten je Foto aus dem Lauf (tools/umgang_aus_fotos.py, rand 0, nur Fotos mit Durchblick und Zone) -> je Wand 4.
(2) Synthetisch, ohne feste Zahl: 3/4/5/6 Pfosten mit Versatz +-0,9 m und Massstab 0,88..1,05 je Foto, ein Fenster an fester Stelle in jedem Foto,
    einzelne verpasste Pfosten -> richtige Zahl.
(3) ecken_trennen: Eckpfosten u 4,51 bei LoD2-Wandende 5,81 ist Ecke, nicht innen.
"""
import os, sys, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import umgang_aus_fotos as U

fehler = []
# (1) echte Listen (Lauf 1122zl-Stand, Merge-Probe 34; u der LoD2-Wand)
ECHT = {
    "f00": ((-6.02, 6.15), [[-1.84, 0.56, 1.3], [-1.7, 2.0, 6.04], [-1.72, 1.98], [-1.72, 2.0, 6.04], [-1.72, 1.98], [-1.72, 2.0, 6.04]]),
    "f01": ((-6.05, 5.98), [[-5.17, -2.63, -1.23, 2.01, 5.87], [-6.03, -5.53, -2.13, 1.53, 5.39]]),
    "f02": ((-5.79, 5.81), [[-5.77, -3.85, 1.17, 1.79, 4.51], [-5.45, 4.47], [-5.71, -3.77, -2.31, 0.97, 4.51], [-5.45, -3.45, 1.35, 4.71]]),
}
for wid, ((u0, u1), listen) in ECHT.items():
    r = U.pfosten_regelmaessig(listen, u0, u1)
    alt = U.pfosten_konsens([[x for x in L if u0 + 0.08 * (u1 - u0) < x < u1 - 0.08 * (u1 - u0)] for L in listen])
    print(f"  {wid}: neu {r and r['anzahl']} (innen {r and r['lagen_u']}), alt pfosten_konsens {None if alt is None else len(alt) + 2}")
    if r is None or r["anzahl"] != 4: fehler.append(f"(1) {wid}: {r and r['anzahl']} statt Fotozaehlung 4")

# (2) synthetisch: Zahl folgt den Daten, keine feste 4
rng = np.random.default_rng(7)
for n_p in (3, 4, 5, 6):
    u0, u1 = -6.0, 6.0; wahr = np.linspace(u0 + 0.5, u1 - 0.7, n_p)        # Eckpfosten etwas vor den LoD2-Wandenden
    fenster = wahr[0] + 0.55 * (wahr[1] - wahr[0])                          # Rueckwand-Fenster zwischen Ecke und erstem Pfosten, in JEDEM Foto
    listen = []
    for i in range(4):
        s, k = rng.uniform(-0.9, 0.9), rng.uniform(0.88, 1.05)
        L = [s + k * x for x in wahr] + [s + k * fenster]
        if i == 1 and n_p > 2: L.pop(1 + i % max(1, n_p - 2))            # ein Foto verpasst einen inneren Pfosten
        listen.append(sorted(L))
    r = U.pfosten_regelmaessig(listen, u0, u1)
    if r is None or r["anzahl"] != n_p: fehler.append(f"(2) synthetisch {n_p} Pfosten -> {r and r['anzahl']} (Bewertung {r and r['bewertung']})")

# (3) Eckpfosten vor dem LoD2-Wandende
a, b, inn, la, lb = U.ecken_trennen([-5.71, -3.77, -2.31, 0.97, 4.51], -5.79, 5.81)
if abs(b - 4.51) > 1e-6 or 4.51 in inn or not lb: fehler.append(f"(3) Eckpfosten 4,51 nicht als Ecke: b {b}, innen {inn}")

print("FEHLER:" if fehler else "OK: Umgang-Pfosten aus Regelmaessigkeit (echt 4/4/4, synthetisch 3..6)")
for f in fehler: print("  -", f)
sys.exit(1 if fehler else 0)
