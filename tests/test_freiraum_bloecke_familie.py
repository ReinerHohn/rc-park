#!/usr/bin/env python3
"""test_freiraum_bloecke_familie.py - Befund TOR89 (05.12.2026, Lauf auto12050603): freiraum_tor meldete an der UNVERAENDERTEN Wand y~9,5 neue
'ohne_zone'-Bloecke (je 1-2 Bloecke, 6-9 % durchschaut bei Grundrate 2,2 %), dafuer verschwanden andere - die Flaechenproben werden ueber das ganze Netz
gezogen, jede Aenderung irgendwo verschiebt alle Proben. Ursache als KLASSE: jeder Raumblock wurde mit K_SE = 3 Standardfehlern EINZELN getestet, bei
~1000 Bloecken je Lauf sind das ~1000 gleichzeitige Tests -> erwartete Zufallstreffer > 1 je Lauf, an wechselnden Stellen (Flackern).
Fix: Blocktest mit Familienkorrektur ueber die Zahl beobachteter Bloecke (rueckprojektion.k_familie, gleiche Regel wie Einzelteile 30.11.).
Synthetik ohne GPU/Kameras: reine Urteilslogik freiraum_tor.urteilen.
  1 NULL: 1600 Bloecke auf einer Wand, Durchschau rein zufaellig mit Grundrate 2,2 % -> KEIN ohne_zone-Block rot (vorher ~10 Zufallstreffer).
  2 ECHT: Fremdquader-Block 40 % und kleiner Block 25 % (n 100) bleiben ROT, Zone mit echtem Fehler bleibt ROT.
  3 SEED: zwei Seeds derselben Nullwand -> gleiche (leere) ohne_zone-Liste.
"""
import os, sys
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(os.path.dirname(HIER), "tools"))
import freiraum_tor as FT

FEHLER = []


def pruef(ok, text):
    print(("OK  " if ok else "ROT ") + text)
    if not ok: FEHLER.append(text)


P0 = 0.022


def szene(seed, echt=True):
    rng = np.random.default_rng(seed)
    # Wand y = 9,5, x -20..20, z 0..40, ~100 Proben je 1-m-Block
    n = 160000; X = np.c_[rng.uniform(-20, 20, n), np.full(n, 9.5), rng.uniform(0, 40, n)]
    dur = rng.random(n) < P0
    zid = np.full(n, -1, np.int32)
    zonen = [("erker", dict(art="fassade", o=[0.0, 9.5], d=[1.0, 0.0], n=[0.0, 1.0], u0=10.0, u1=14.0, w0=-0.5, w1=1.0, z0=20.0, z1=24.0))]
    zid[(X[:, 0] >= 10) & (X[:, 0] < 14) & (X[:, 2] >= 20) & (X[:, 2] < 24)] = 0
    if echt:
        fq = (X[:, 0] >= 0) & (X[:, 0] < 1) & (X[:, 2] >= 5) & (X[:, 2] < 6); dur[fq] = rng.random(fq.sum()) < 0.40          # Fremdquader
        kl = (X[:, 0] >= -10) & (X[:, 0] < -9) & (X[:, 2] >= 30) & (X[:, 2] < 31); dur[kl] = rng.random(kl.sum()) < 0.25      # kleiner echter Fehler
        ez = (zid == 0) & (X[:, 0] < 11) & (X[:, 2] < 21); dur[ez] = rng.random(ez.sum()) < 0.5                                 # Fehler in der Zone
    nF = np.where(dur, 5, 0); nQ = np.where(dur, 0, 4)
    M = dict(nF={1.0: nF}, nQ={1.0: nQ}, zid=zid, X=X, abstand=0.1)
    return FT.urteilen(M, zonen, 1.0)[1.0]


print("1 NULL (reine Zufallsdurchschau, Grundrate 2,2 %)")
for s in (1, 2):
    U = szene(s, echt=False)
    pruef(not U["ohne_zone"], f"Seed {s}: keine ohne_zone-Bloecke rot ({len(U['ohne_zone'])}: {[e['name'] + ' ' + str(e['durchschaut']) + '/' + str(e['beobachtet']) for e in U['ohne_zone']][:5]})")
    pruef(U["zonen"]["erker"]["urteil"] == "gruen", f"Seed {s}: Zone ohne Fehler gruen ({U['zonen']['erker']['urteil']})")

print("2 ECHT (Fremdquader 40 %, kleiner Fehler 25 %, Zonenfehler)")
U = szene(3, echt=True); oz = U["ohne_zone"]
fq = [e for e in oz if 0 <= e["mitte"][0] < 1 and 5 <= e["mitte"][2] < 6]
kl = [e for e in oz if -10 <= e["mitte"][0] < -9 and 30 <= e["mitte"][2] < 31]
pruef(len(fq) == 1, f"Fremdquader-Block ROT ({[e['name'] for e in fq]})")
pruef(len(kl) == 1, f"kleiner echter Fehler 25 % ROT ({[e['name'] for e in kl]})")
pruef(len(oz) == 2, f"sonst keine Zufallsbloecke ({[e['name'] for e in oz]})")
pruef(U["zonen"]["erker"]["urteil"] == "ROT", f"Zone mit Fehler ROT ({U['zonen']['erker']})")

print("FEHLER: %d" % len(FEHLER) if FEHLER else "ALLE OK")
sys.exit(1 if FEHLER else 0)
