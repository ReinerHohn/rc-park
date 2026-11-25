#!/usr/bin/env python3
"""test_konsolen_konsistenz.py [--alt] - synthetischer Test (25.11.2026, Kettenlauf 1122zf: Galerie mit 7 statt 6 Konsolen, zwei nur 0,48 m auseinander bei u -0,90 / -0,42;
die Fotos 113608/113206/113130 zeigen an u -0,90 KEINE Konsole - nur die Bodenkante. Das Kantenstueck hatte 19 Punkte aus 3 Fotos, die echten 310-780 aus 14-20).
Verwandt: tools/test_galerie_dichte_kanten.py (Konsolenbreite), tools/ebenen_masse.py konsolen_konsistenz (Regel), tools/holz_tiefe.py streben_messen (Strebe je Konsole).
Pruefungen (Testgeometrie, keine Objektwerte):
  A  Kette ebenen_masse: 6 Konsolen im Raster 1,5 m aus je 15 Fotos + Fehltreffer (40 Punkte, 3 Fotos) 0,45 m neben einer Konsole -> 6 Konsolen, Fehltreffer weg.
     --alt (OHNE_KONSOLEN_KONSISTENZ=1) = alte Regel -> 7 Konsolen -> muss scheitern (rote Probe).
  B  Funktion: Doppeltreffer (zwei belegte Stuecke, Mitten 0,10 m < Konsolenbreite) -> zu EINER Konsole vereinigt.
  C  Funktion: echte unregelmaessige Konsole (0,5 m neben der Nachbarin, aus 15 Fotos belegt) -> bleibt.
  D  Guard: < 4 Stuecke -> unveraendert, 'annahme' im Bericht; ohne ref -> Beleg aus Punktzahl.
CPU, < 5 s."""
import os, sys, json, subprocess, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pfade import temp_ordner
import numpy as np
import ebenen_masse as EM
H = os.path.dirname(os.path.abspath(__file__))
ALT = "--alt" in sys.argv
fehler = []
def pruef(b, t):
    print(("ok    " if b else "FEHLER ") + t, flush=True)
    if not b: fehler.append(t)


rg = np.random.default_rng(3); AUS = 1.2; P, REF = [], []
def pkt(u, z, w, ref): P.extend(np.c_[u, -np.asarray(w, float), z].tolist()); REF.extend(np.broadcast_to(ref, np.shape(np.atleast_1d(u))).tolist())
def linie(u0, u1, z, w, n): pkt(rg.uniform(u0, u1, n), z + rg.normal(0, 0.005, n), w + rg.normal(0, 0.01, n), rg.integers(0, 20, n))
for zl, nn in ((10.0, 9000), (11.0, 5000), (11.2, 9000)): linie(-4.2, 4.2, zl, AUS, nn)              # Kastenunterkante, Holmband
KON = [-3.75, -2.25, -0.75, 0.75, 2.25, 3.75]; BK = 0.25; FEHL = -0.75 - 0.45
for c in KON:                                                                    # Konsolen (z 9,75): zwei Flanken, Punkte aus 15 Fotos
    for s in (-1, 1): pkt(c + s * BK / 2 + rg.normal(0, 0.012, 250), 9.75 + rg.normal(0, 0.005, 250), AUS + rg.normal(0, 0.01, 250), rg.integers(0, 15, 250))
    pkt(c + rg.uniform(-BK / 2, BK / 2, 80), 9.75 + rg.normal(0, 0.005, 80), AUS + rg.normal(0, 0.01, 80), rg.integers(0, 15, 80))     # Unterseite zwischen den Flanken
pkt(FEHL + rg.uniform(-0.1, 0.1, 40), 9.75 + rg.normal(0, 0.005, 40), AUS + rg.normal(0, 0.01, 40), rg.integers(15, 18, 40))   # Fehltreffer (Bodenkante, 3 Fotos)
P = np.array(P); REF = np.array(REF)

TMP = temp_ordner("test_konsolen_konsistenz_"); od = os.path.join(TMP, "obj"); eb = os.path.join(TMP, "ebenen"); os.makedirs(os.path.join(od, "audit")); os.makedirs(os.path.join(eb, "f00_vb0"))
json.dump({"stl": "x.stl"}, open(os.path.join(od, "objekt.json"), "w"))
sw = os.path.join(eb, "f00_vb0", "sweep.npz"); np.savez(sw, P=P.astype(np.float32), s=np.ones(len(P), np.float32), ref=REF, fotos=np.array(["f%02d.jpg" % i for i in range(20)]))
e = dict(id="f00_vb0", art="vorbau", o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, -1.0], w=AUS, w_wand=0.0, zone=[-4.6, 4.6, 8.0, 13.5], band=0.8, sweep=sw, punkte=len(P))
json.dump(dict(ebenen=[e]), open(os.path.join(eb, "ebenen.json"), "w"))
g = dict(u0=-4.2, u1=4.2, z0=10.0, z1=11.2, koerper=dict(u0=-4.2, u1=4.2, z0=10.0, z1=11.2, w_median=AUS), galerie=dict(z_dach=13.2))
json.dump(dict(fassaden=[dict(nr=0, id="f00", o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, -1.0], w_wand=0.0, gruppen=[g])]), open(os.path.join(od, "audit", "vorbauten_auto.json"), "w"))
env = dict(os.environ)
if ALT: env.update(OHNE_KONSOLEN_KONSISTENZ="1")
r = subprocess.run([sys.executable, "-W", "ignore", "-I", os.path.join(H, "ebenen_masse.py"), os.path.join(od, "objekt.json"), eb], capture_output=True, text=True, env=env)
print(r.stdout.strip()[-300:]); km = (json.load(open(os.path.join(od, "audit", "ebenen_masse.json"))) if os.path.exists(os.path.join(od, "audit", "ebenen_masse.json")) else {}).get("f00_vb0", {})
ko = (km.get("konsolen") or {}).get("lage") or []; mi = [0.5 * (a_ + b_) for a_, b_ in ko]
pruef(len(ko) == len(KON), f"A: {len(KON)} Konsolen (erkannt {len(ko)}: {[round(m_, 2) for m_ in mi]})")
pruef(not any(abs(m_ - FEHL) < 0.15 for m_ in mi), f"A: Fehltreffer u {FEHL:.2f} (3 Fotos, 0,45 m neben einer Konsole) nicht als Konsole")
pruef(all(any(abs(m_ - c) < 0.1 for m_ in mi) for c in KON), "A: jede echte Konsole gefunden (+-0,1 m)")
shutil.rmtree(TMP, ignore_errors=True)

if not ALT:
    def szene(mitten, fotos, n=200, breite=0.25):
        uu, rr, roh = [], [], []
        for k_, (c, f_) in enumerate(zip(mitten, fotos)):
            uu.append(c + rg.uniform(-breite / 2, breite / 2, n)); rr.append(rg.integers(100 * k_, 100 * k_ + f_, n)); roh.append((c - breite / 2, c + breite / 2))
        return roh, [list(x) for x in roh], np.concatenate(uu), np.concatenate(rr)
    roh, kern, uu, rr = szene([-3, -1.5, 0.0, 0.1, 1.5, 3.0], [15] * 6)                   # B: Doppeltreffer bei 0,0 / 0,1
    neu, ber = EM.konsolen_konsistenz(roh, kern, uu, rr)
    pruef(len(neu) == 5 and any(a_ <= 0.0 and b_ >= 0.1 for a_, b_ in neu), f"B: Doppeltreffer 0,0/0,1 zu einer Konsole vereinigt ({len(neu)}: {neu})")
    roh, kern, uu, rr = szene([-3, -1.5, 0.0, 0.5, 1.5, 3.0], [15] * 6)                   # C: echte unregelmaessige Konsole bei 0,5 (15 Fotos)
    neu, ber = EM.konsolen_konsistenz(roh, kern, uu, rr)
    pruef(len(neu) == 6, f"C: unregelmaessige Konsole mit Mehrfoto-Beleg bleibt ({len(neu)})")
    roh, kern, uu, rr = szene([-3, -1.5, 0.0, 0.5, 1.5, 3.0], [15, 15, 15, 2, 15, 15])     # C': dieselbe Stelle aus nur 2 Fotos -> weg
    neu, ber = EM.konsolen_konsistenz(roh, kern, uu, rr)
    pruef(len(neu) == 5 and not any(a_ < 0.5 < b_ for a_, b_ in neu), f"C': Ausreisser aus 2 Fotos faellt weg ({len(neu)})")
    roh, kern, uu, rr = szene([-1.5, 0.0, 0.4], [15, 15, 2])                                 # D: < 4 Stuecke -> unveraendert
    neu, ber = EM.konsolen_konsistenz(roh, kern, uu, rr)
    pruef(len(neu) == 3 and "annahme" in ber, "D: < 4 Stuecke -> Eingang unveraendert, ANNAHME im Bericht")
    roh, kern, uu, rr = szene([-3, -1.5, 0.0, 0.45, 1.5, 3.0], [15] * 6)
    m_ = np.ones(len(uu), bool); m_[(uu > 0.3) & (uu < 0.6)] = rg.uniform(0, 1, ((uu > 0.3) & (uu < 0.6)).sum()) < 0.05   # schwach: 5 % der Punkte
    neu, ber = EM.konsolen_konsistenz(roh, kern, uu[m_], None)
    pruef(len(neu) == 5 and ber.get("beleg_art", "").startswith("Punkte"), f"D: ohne ref Beleg aus Punktzahl ({len(neu)}, {ber.get('beleg_art')})")

print("FEHLER:", len(fehler)) if fehler else print("alle Pruefungen bestanden")
sys.exit(1 if fehler else 0)
