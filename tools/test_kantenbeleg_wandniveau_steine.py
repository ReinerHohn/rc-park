#!/usr/bin/env python3
"""test_kantenbeleg_wandniveau_steine.py - 19.12.2026 (Rueckschritt Kurzkette kurz_20261218_231617, RELIEF w05 'Tiefensprung belegt' 1,96 -> 0,90 m2).
KLASSE: putz_wandbild.relief_kanten_beleg wertet Steinzellen (aus_maske = Quaderraster stein_id) NICHT, nahm sie aber ins WANDNIVEAU (Bezug aller Koerper) auf.
Seit dem V3-Weg (quader_raster 9e461e0ee 'Steinzone vor die Stirn') stehen die Steine im Mittel +0,07 m vor dem Putz (w05: Stein-Median -0,004 -> +0,070,
Wandniveau-Median -0,008 -> +0,049, Nicht-Stein-Zellen unveraendert) -> jeder Putz-/Relief-Koerper lag rechnerisch HINTER dem Wandniveau, belegte Koerper
fielen weg bzw. wurden auf das Steinniveau 'geglaettet'. Ein Bezug darf nur aus den Zellen kommen, die auch bewertet werden.
Fall: Putz 0,0 m, Steinfeld (aus_maske, 60 % der Flaeche) +0,15 m, ein Relief-Koerper 0,5 x 0,5 m bei +0,10 m mit Fotokanten-Tiefe +0,10 im Umriss und 0,0 im
Umfeld -> muss 'belegt' sein (>= 0,2 m2), darf nicht geglaettet werden. Gegenprobe: ohne Steinfeld gleiches Ergebnis (Stein-Ausschluss aendert nichts, wo keine Steine sind).
Aufruf: tools/py tools/test_kantenbeleg_wandniveau_steine.py (< 5 s, nur numpy/scipy)."""
import os, sys, tempfile
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import putz_wandbild as PW

px = 0.02; H, W = 250, 250                                              # 5 x 5 m
fehler = []


def fall(mit_steinen):
    rel = np.full((H, W), 1e-4, np.float32)                              # Putz (nicht exakt 0: 0 = keine Messung)
    aus = np.zeros((H, W), bool)
    if mit_steinen:
        aus[:, :150] = True; rel[aus] = 0.15                             # Steinfeld links, 3 m breit, +0,15 m vor dem Putz
    rel[100:125, 180:205] = 0.10                                         # Koerper 0,5 x 0,5 m im Putz, +0,10 m
    rng = np.random.default_rng(3); K = []
    for _ in range(400):                                                 # Kanten im Koerperumriss (+0,10) und im Umfeld (0,0)
        i, j = rng.integers(100, 125), rng.integers(180, 205); K.append(((j + 0.5) * px, (H - 1 - i + 0.5) * px, 0.10))
        i, j = rng.integers(60, 170), rng.integers(160, 245)
        if not (95 <= i < 130 and 175 <= j < 210): K.append(((j + 0.5) * px, (H - 1 - i + 0.5) * px, 0.0))
    d = tempfile.mkdtemp(); f_in = os.path.join(d, "w99_mono_q.npz"); f_out = os.path.join(d, "w99_mono_q_kb.npz")
    np.savez_compressed(f_in, rel=rel, px=px, u0=0.0, z0=0.0, stein_id=aus.astype(np.int32))
    r = PW.relief_kanten_beleg(f_in, f_out, np.asarray(K), druck_min=0.07, aus_maske=aus if mit_steinen else None)
    neu = np.load(f_out)["rel"]
    return r, float(np.median(neu[100:125, 180:205]))


r1, h1 = fall(True); r0, h0 = fall(False)
print(f"mit Steinfeld: belegt {r1.get('belegt_m2')} m2, flach {r1.get('flach_m2')} m2, Koerper {r1.get('koerper')}, Koerperhoehe nachher {h1:+.3f}")
print(f"ohne Steinfeld: belegt {r0.get('belegt_m2')} m2, flach {r0.get('flach_m2')} m2, Koerperhoehe nachher {h0:+.3f}")
if not (r0.get("belegt_m2", 0) >= 0.2 and abs(h0 - 0.10) < 0.01): fehler.append(f"Gegenprobe ohne Steine: Koerper nicht belegt ({r0})")
if not (r1.get("belegt_m2", 0) >= 0.2): fehler.append(f"Koerper neben Steinfeld nicht belegt: belegt {r1.get('belegt_m2')} m2 (Wandniveau aus Steinzellen?)")
if abs(h1 - 0.10) >= 0.01: fehler.append(f"Koerper neben Steinfeld veraendert: {h1:+.3f} statt +0,100 (auf Steinniveau geglaettet?)")
if fehler: print("FEHLER:", *fehler, sep="\n  "); sys.exit(1)
print("OK test_kantenbeleg_wandniveau_steine"); sys.exit(0)
