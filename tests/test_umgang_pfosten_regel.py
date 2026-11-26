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
a, b, inn, la, lb, _ = U.ecken_trennen([-5.71, -3.77, -2.31, 0.97, 4.51], -5.79, 5.81, U.ecke_zone(3))
if abs(b - 4.51) > 1e-6 or 4.51 in inn or not lb: fehler.append(f"(3) Eckpfosten 4,51 nicht als Ecke: b {b}, innen {inn}")

# (4) 26.11.2026 Schwellen-Tor: ECKZONE AUS DER HYPOTHESE (ecke_zone = 1 / (2 m), halber Pfostenabstand) statt fest 0,15 der Wandlaenge.
# ROTE PROBE: feste 0,15 verschluckt bei dichten Pfosten (8-9 je Wand, Abstand < 0,15 Wandlaenge) den ersten inneren Pfosten als Eckpfosten und macht bei
# wenigen Pfosten mit weit eingerueckter Ecke (Dachueberstand der LoD2-Wand 2 m) den Eckpfosten zum inneren. Werte = Testgeometrie, kein Objektmass.
def synth(n_p, ein_l, ein_r, seed, n_f=4):
    r_ = np.random.default_rng(seed); u0, u1 = -6.0, 6.0; wahr = np.linspace(u0 + ein_l, u1 - ein_r, n_p); out = []
    for i in range(n_f):
        s, k = r_.uniform(-0.3, 0.3), r_.uniform(0.95, 1.03)
        L = [s + k * x for x in wahr]
        if i == 1 and n_p > 3: L.pop(2)                                     # ein Foto verpasst einen inneren Pfosten
        out.append(sorted(L))
    return out, u0, u1
FAELLE4 = [(8, 0.3, 0.4, 11), (9, 0.2, 0.3, 12), (3, 2.0, 2.0, 13), (4, 1.9, 0.3, 14)]
def zaehle4():
    return [(n_p, (lambda r: r and r["anzahl"])(U.pfosten_regelmaessig(*synth(n_p, el, er, sd)))) for n_p, el, er, sd in FAELLE4]
for n_p, got in zaehle4():
    if got != n_p: fehler.append(f"(4) hergeleitete Eckzone: {n_p} Pfosten -> {got}")
_ez = U.ecke_zone; U.ecke_zone = lambda m: 0.15                              # rote Probe: feste Eckzone wie vor dem 26.11.
rot4 = zaehle4(); U.ecke_zone = _ez
if all(got == n_p for n_p, got in rot4): fehler.append(f"(4) rote Probe: feste Eckzone 0,15 zaehlt alle Faelle richtig ({rot4}) - Probe zeigt nichts")
else: print(f"  (4) rote Probe feste Eckzone 0,15: {rot4} (soll {[f[0] for f in FAELLE4]}); hergeleitet richtig")
if not (0 < U.ecke_zone(1) <= 0.5 and U.ecke_zone(0) <= 0.5): fehler.append("(4) Guard ecke_zone ausserhalb 0..0,5")

# (5) 26.11.2026 Schwellen-Tor: ZAEHLFENSTER bis zur gemessenen Zonen-Oberkante z1 statt fest 0,8 m ueber der Schwelle (PFOSTEN_FENSTER entfernt).
# Band: Schwellenbalken 35,0-35,3, niedrige Oeffnung 35,3-35,75 mit 2 Pfosten, Raehm 35,75-36,0 dunkel, darueber Dach. ROTE PROBE: das alte feste Fenster
# (Schwelle + 0,04 .. + 0,84) reicht in Raehm/Dach -> Pfosten nur in rund der Haelfte der Zeilen -> nicht gezaehlt; mit z1 = 35,75 (Raehm-Unterkante) gezaehlt.
Z_ = U.ZELLE; zz5 = np.arange(37.0, 31.4, -Z_); uu5 = np.arange(0.0, 8.0, Z_); ok5 = np.ones((len(zz5), len(uu5)), bool)
g5 = np.full((len(zz5), len(uu5)), 0.8, np.float32); g5[(zz5 >= 35.0) & (zz5 < 35.3)] = 0.15; op5 = (zz5 >= 35.3) & (zz5 < 35.75); g5[op5] = 0.65
g5[(zz5 >= 35.75) & (zz5 < 36.0)] = 0.12; g5[zz5 >= 36.0] = 0.3
for p in (2.8, 5.4): g5[np.ix_(op5, np.abs(uu5 - p) < 0.1)] = 0.08
g5 = g5 + np.random.default_rng(5).normal(0, 0.01, g5.shape).astype(np.float32)
zs5 = U.schwelle_oben(g5, ok5, zz5, 35.0)
n5, L5 = U.pfosten_zaehlen(g5, ok5, zz5, uu5, 35.0, 35.75)
if len(L5) != 2: fehler.append(f"(5) Fenster bis z1: {L5} statt Pfosten bei 2,8 / 5,4")
nr5, Lr5 = U.pfosten_zaehlen(g5, ok5, zz5, uu5, 35.0, (zs5 or 35.3) + 0.04 + 0.8 + 0.04)   # altes festes Fenster nachgestellt
if len(Lr5) == 2: fehler.append(f"(5) rote Probe: festes 0,8-m-Fenster zaehlt die Pfosten auch ({Lr5}) - Probe zeigt nichts")
else: print(f"  (5) rote Probe festes 0,8-m-Fenster: {len(Lr5)} Pfosten innen, Fenster bis z1: {len(L5)}")
if hasattr(U, "PFOSTEN_FENSTER"): fehler.append("(5) PFOSTEN_FENSTER noch im Modul (feste Fensterhoehe)")

# (6) 26.11.2026 Schwellen-Tor: PFOSTEN_ANTEIL aus den Fotos (anteil_widerspruchsfrei) statt fest 0,6. Spaltenanteile sc wie pfosten_zaehlen: 4 Pfosten
# (sc ~1) gleichmaessig, dazu in JEDEM Feld ein Rueckwandfenster genau in der Feldmitte, 62 % der Fensterhoehe (sc 0,62) - regelmaessig, darum haelt
# pfosten_regelmaessig sie bei niedriger Schwelle fuer Pfosten (halber Abstand -> 7). ROTE PROBE: feste 0,6 -> 7; hergeleitet: 0,55/0,6 widersprechen den
# strengeren Schwellen (7 gegen 4) -> kleinste widerspruchsfreie Schwelle 0,65 -> 4. Zweite Wand ohne Fenster: 4 bei jeder Schwelle. Werte = Testgeometrie.
def sc_wand(posten, fenster, seed, u0=-6.0, u1=6.0):
    r_ = np.random.default_rng(seed); ua = np.arange(u0, u1, U.ZELLE); sc = np.clip(r_.normal(0.05, 0.03, len(ua)), 0, 1)
    s_, k_ = r_.uniform(-0.3, 0.3), r_.uniform(0.97, 1.02)
    for p in posten: sc[np.abs(ua - (s_ + k_ * p)) < 0.06] = r_.uniform(0.85, 1.0)
    for p in fenster: sc[np.abs(ua - (s_ + k_ * p)) < 0.06] = 0.62
    return sc, ua, 0.4
pf6 = np.linspace(-5.6, 5.5, 4); fe6 = (pf6[:-1] + pf6[1:]) / 2
W6 = [(-6.0, 6.0, [sc_wand(pf6, fe6, 60 + i) for i in range(4)]), (-6.0, 6.0, [sc_wand(pf6, [], 70 + i) for i in range(4)])]
A6, q6, a6, v6 = U.anteil_widerspruchsfrei(W6)
fest6 = [(lambda r: r and r["anzahl"])(U.pfosten_regelmaessig([U.senken_lagen(sc, ua, bm, 0.6) for sc, ua, bm in S], u0, u1)) for u0, u1, S in W6]
her6 = [(lambda r: r and r["anzahl"])(U.pfosten_regelmaessig([U.senken_lagen(sc, ua, bm, A6) for sc, ua, bm in S], u0, u1)) for u0, u1, S in W6]
if fest6 == [4, 4]: fehler.append(f"(6) rote Probe: feste 0,6 zaehlt schon richtig {fest6} - Probe zeigt nichts")
if a6 is not None or her6 != [4, 4] or not (0.5 < A6 < 1.0): fehler.append(f"(6) hergeleiteter Anteil {A6} ({a6}) -> {her6} statt [4, 4]; Verlauf {v6}")
else: print(f"  (6) rote Probe feste 0,6: {fest6}; hergeleitet {A6} -> {her6}")
A6b, _, a6b, _ = U.anteil_widerspruchsfrei([(-6.0, 6.0, [])])
if a6b is None or A6b != U.PFOSTEN_ANTEIL: fehler.append(f"(6) ohne abstimmende Fotos muss der Fallback (ANNAHME) greifen, nicht {A6b}")

print("FEHLER:" if fehler else "OK: Umgang-Pfosten aus Regelmaessigkeit (echt 4/4/4, synthetisch 3..6, Eckzone hergeleitet 3..9)")
for f in fehler: print("  -", f)
sys.exit(1 if fehler else 0)
