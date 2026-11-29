#!/usr/bin/env python3
"""test_lauf_bitgleich_inhalt.py - lauf_bitgleich --inhalt (29.11.2026): gleicher Inhalt mit anderer Zip-Uhrzeit (.npz) bzw. anderen Zeitfeldern (.json) = gleich;
anderer Inhalt bleibt 'anders' (Gegenprobe); ohne --inhalt melden Bytes weiterhin 'anders' (alter Weg unveraendert). CPU, < 1 s.
Aufruf: python3 -I tools/test_lauf_bitgleich_inhalt.py"""
import os, sys, json, zipfile
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import lauf_bitgleich as LB
from pfade import temp_ordner
F = 0
def pruef(ok, t):
    global F
    print(("    ok    " if ok else "    FEHLER ") + t); F += 0 if ok else 1
def npz(p, inh, dt):
    with zipfile.ZipFile(p, "w") as z: z.writestr(zipfile.ZipInfo("rel.npy", date_time=dt), inh)
d = temp_ordner("test_lbg_inhalt_"); A, B = os.path.join(d, "a"), os.path.join(d, "b"); os.makedirs(A); os.makedirs(B)
npz(os.path.join(A, "w.npz"), b"X" * 99, (2026, 11, 28, 1, 0, 0)); npz(os.path.join(B, "w.npz"), b"X" * 99, (2026, 11, 29, 2, 0, 0))
json.dump(dict(ebenen=[dict(id="f00", punkte=5, sekunden=12)], zeit="a"), open(os.path.join(A, "e.json"), "w")); json.dump(dict(ebenen=[dict(id="f00", punkte=5, sekunden=31)], zeit="b"), open(os.path.join(B, "e.json"), "w"))
npz(os.path.join(A, "k.npz"), b"Y" * 9, (2026, 1, 1, 0, 0, 0)); npz(os.path.join(B, "k.npz"), b"Z" * 9, (2026, 1, 1, 0, 0, 0))
json.dump(dict(punkte=5), open(os.path.join(A, "p.json"), "w")); json.dump(dict(punkte=6), open(os.path.join(B, "p.json"), "w"))
v = LB.ordner_vergleich(A, B, inhalt=True)
pruef("w.npz" not in v["anders"] and "e.json" not in v["anders"], f"1 gleicher Inhalt (Zip-Uhrzeit, Zeitfelder) = gleich ({v['anders']})")
pruef("k.npz" in v["anders"] and "p.json" in v["anders"], "2 Gegenprobe: anderer Inhalt bleibt anders")
v0 = LB.ordner_vergleich(A, B)
pruef({"w.npz", "e.json"} <= set(v0["anders"]), "3 ohne --inhalt: Bytes-Vergleich wie bisher")
print(f"{F} Fehler"); sys.exit(1 if F else 0)
