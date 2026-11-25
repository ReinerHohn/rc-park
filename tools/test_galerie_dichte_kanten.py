#!/usr/bin/env python3
"""test_galerie_dichte_kanten.py [--alt] - synthetischer Test (25.11.2026, Nutzerbefund nach Kamerawahl je Zone: "Neu ist schlechter" - dicke Klotz-Pfosten unter
der Galerie und eine breite Platte im Bruestungsfeld, obwohl die Kanten 3-4 x dichter waren).
Verwandt/Vorlaeufer: tools/test_galerie_querschnitt.py (Holzquerschnitt), tools/test_zonen_kameras.py (dichtere Kanten), tools/ebenen_masse.py (Masse aus Kanten).

Ursachen (Probe 1122): (a) ebenen_masse.stuecke nimmt jede 5-cm-Zelle mit >= 5 Punkten -> bei dichten Kanten zaehlt die Streuung neben den Flanken mit, Konsolen
0,40-0,70 statt 0,25-0,35 m, eine Konsole mit Nachbarstreuung zu EINEM 0,70-m-Stueck verschmolzen (Konsole + Strebe = Klotz); (b) Bruestungsfeld 'belegt' ab
festen 3 Punkten je 10 cm -> dichte Streuung + Scheinpunkte aus Steilblicken unter dem Boden (Selbstverdeckung) machten das offene Feld zur Platte.
Szene (Testgeometrie, keine Objektwerte): Wand y = 0, Front 1,2 m davor, Kasten z 10,0-11,2, 5 Konsolen 0,25 m breit (eine mit schwacher Streuwolke daneben),
3 Pfosten, Knaggen an den Pfosten, Scheinpunkte im Feld aus einer Kamera unter dem Boden. Dichte Kanten (600 Punkte je Konsole).
Pruefung: 5 Konsolen, jede <= 0,32 m (Silhouette 0,25 + Rand), keine verschmolzen; Feld offen; kein Knaggen-Stueck > 1,2 m ausser Kopfband.
--alt = alte Regeln (OHNE_KONSOLE_SCHMAL/OHNE_SELBSTVERDECKUNG/OHNE_FELD_RELATIV) -> muss scheitern. CPU, < 5 s."""
import os, sys, json, subprocess, tempfile, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pfade import temp_ordner
import numpy as np
H = os.path.dirname(os.path.abspath(__file__))
ALT = "--alt" in sys.argv
fehler = []
def pruef(b, t):
    print(("ok    " if b else "FEHLER ") + t, flush=True)
    if not b: fehler.append(t)


rg = np.random.default_rng(1); AUS = 1.2; P, REF = [], []
def pkt(u, z, w, ref=0): P.extend(np.c_[u, -np.asarray(w, float), z].tolist()); REF.extend([ref] * len(np.atleast_1d(u)))
def linie(u0, u1, z, w, n): pkt(rg.uniform(u0, u1, n), z + rg.normal(0, 0.005, n), w + rg.normal(0, 0.01, n))
for zl, nn in ((10.0, 9000), (10.2, 6000), (11.0, 5000), (11.1, 5000), (11.2, 9000)): linie(-4.0, 4.0, zl, AUS, nn)     # Kastenunterkante, Schwelle, Holmband
KON = [-3.0, -1.5, 0.0, 1.5, 3.0]; BK = 0.25
for c in KON:                                                                    # Konsolen (z 9,75): zwei dichte Flanken + 10 % Streuung +-0,15 m
    for s in (-1, 1): pkt(c + s * BK / 2 + rg.normal(0, 0.012, 270), 9.75 + rg.normal(0, 0.005, 270), AUS + rg.normal(0, 0.01, 270))
    pkt(c + rg.uniform(-0.28, 0.28, 60), 9.75 + rg.normal(0, 0.005, 60), AUS + rg.normal(0, 0.01, 60))
pkt(1.5 - 0.33 + rg.uniform(-0.08, 0.08, 70), 9.75 + rg.normal(0, 0.005, 70), AUS + rg.normal(0, 0.01, 70))   # schwache Streuwolke neben einer Konsole (Kabel, Schatten)
for c in KON:                                                                    # Streben zwischen Wand und Front unter den Konsolen
    t = rg.uniform(0, 1, 300); pkt(c + rg.normal(0, 0.03, 300), 8.3 + t * 1.4, 0.15 + t * (AUS - 0.4))
PF = [-3.9, 0.0, 3.9]
for c in PF:                                                                     # Pfosten ueber dem Holm (bis zum Raehm) und Knaggen im Feld
    pkt(c + rg.normal(0, 0.03, 900), rg.uniform(11.4, 13.0, 900), AUS + rg.normal(0, 0.01, 900))
    pkt(c + rg.uniform(-0.25, 0.25, 260), rg.uniform(10.25, 10.95, 260), AUS + rg.normal(0, 0.01, 260))
n_f = 3000; pkt(rg.uniform(-3.4, 3.4, n_f), rg.uniform(10.25, 10.95, n_f), AUS - 0.12 + rg.normal(0, 0.02, n_f), ref=1)   # Scheinpunkte aus dem Steilblick unter dem Boden
pkt(rg.uniform(-3.4, 3.4, 150), rg.uniform(10.25, 10.95, 150), AUS + rg.normal(0, 0.05, 150))                       # duenne echte Streuung im Feld (Gemaelderand)
P = np.array(P); REF = np.array(REF)

TMP = temp_ordner("test_gal_dicht_"); od = os.path.join(TMP, "obj"); eb = os.path.join(TMP, "ebenen"); os.makedirs(os.path.join(od, "audit")); os.makedirs(os.path.join(eb, "f00_vb0"))
json.dump({"stl": "x.stl"}, open(os.path.join(od, "objekt.json"), "w"))
sw = os.path.join(eb, "f00_vb0", "sweep.npz"); np.savez(sw, P=P.astype(np.float32), s=np.ones(len(P), np.float32), ref=REF, fotos=np.array(["front.jpg", "steil.jpg"]))
kam = {"front.jpg": {"C": [0.0, -15.0, 5.0]}, "steil.jpg": {"C": [0.0, -3.4, 1.7]}}; json.dump(kam, open(os.path.join(eb, "f00_vb0", "kam_zone.json"), "w"))
e = dict(id="f00_vb0", art="vorbau", o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, -1.0], w=AUS, w_wand=0.0, zone=[-4.6, 4.6, 8.0, 13.5], band=0.8, sweep=sw, punkte=len(P))
json.dump(dict(ebenen=[e]), open(os.path.join(eb, "ebenen.json"), "w"))
g = dict(u0=-4.0, u1=4.0, z0=10.0, z1=11.2, koerper=dict(u0=-4.0, u1=4.0, z0=10.0, z1=11.2, w_median=AUS), galerie=dict(z_dach=13.2))
json.dump(dict(fassaden=[dict(nr=0, id="f00", o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, -1.0], w_wand=0.0, gruppen=[g])]), open(os.path.join(od, "audit", "vorbauten_auto.json"), "w"))
env = dict(os.environ)
if ALT: env.update(OHNE_KONSOLE_SCHMAL="1", OHNE_SELBSTVERDECKUNG="1", OHNE_FELD_RELATIV="1")
r = subprocess.run([sys.executable, "-W", "ignore", "-I", os.path.join(H, "ebenen_masse.py"), os.path.join(od, "objekt.json"), eb], capture_output=True, text=True, env=env)
print(r.stdout.strip()[-400:]); km = (json.load(open(os.path.join(od, "audit", "ebenen_masse.json"))) if os.path.exists(os.path.join(od, "audit", "ebenen_masse.json")) else {}).get("f00_vb0", {})
ko = (km.get("konsolen") or {}).get("lage") or []; br = [b_ - a_ for a_, b_ in ko]
pruef(len(ko) == 5, f"5 Konsolen erkannt ({len(ko)}: {[[round(a_, 2), round(b_, 2)] for a_, b_ in ko]})")
pruef(bool(br) and max(br) <= BK + 0.07, f"keine Konsole breiter als die Silhouette {BK} m + 0,07 (max {max(br) if br else None:.3f}) - sonst Konsole + Strebe = Klotz")
pruef(bool(br) and min(br) >= 0.15, f"Konsolen nicht zu schmal (min {min(br) if br else 0:.3f} >= 0,15)")
B = km.get("bruestung") or {}
pruef(B.get("offen") is True, f"Bruestungsfeld offen (offen {B.get('offen')}, belegt {B.get('feld_belegt_m')} m) - Scheinpunkte aus dem Steilblick und Streuung machen keine Platte")
pruef(all((k_["u1"] - k_["u0"]) <= 1.2 or k_.get("art") == "kopfband" for k_ in B.get("knaggen") or []), "keine Knagge breiter als 1,2 m (sonst Platte im Feld)")
shutil.rmtree(TMP, ignore_errors=True)
print("FEHLER:", len(fehler)) if fehler else print("alle Pruefungen bestanden")
sys.exit(1 if fehler else 0)
