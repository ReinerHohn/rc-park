#!/usr/bin/env python3
"""test_probe_norm.py - wiederverwendung_probe.abdruck: Zeitfelder auch verschachtelt normalisiert, Ergebnisfelder NICHT (15.12.2026, H2: bestenliste_tor.json
zonen_tor.zone.sekunden {belegung, gesamt} = Wanduhr liess das Nullpaar ROT werden, obwohl alle Ergebnisse gleich waren). Ohne GPU, < 1 s."""
import os, sys, json
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import wiederverwendung_probe as W, pfade
F = []
def pruef(b, t):
    print(("OK   " if b else "ROT  ") + t)
    if not b: F.append(t)
d = pfade.temp_ordner("test_probe_norm_")
def schreib(n, o): os.makedirs(os.path.join(d, n), exist_ok=True); json.dump(o, open(os.path.join(d, n, "x.json"), "w"), indent=1)
basis = dict(rot=[1, 2], zeit="2026-12-15 16:23:37", laufzeit_s=84.5, zonen_tor=dict(zone=dict(sekunden=dict(belegung=18.77, gesamt=19.43), urteil="gruen")))
schreib("a", basis)
b = json.loads(json.dumps(basis)); b["zeit"] = "2026-12-15 16:25:02"; b["laufzeit_s"] = 78.8; b["zonen_tor"]["zone"]["sekunden"] = dict(belegung=18.92, gesamt=19.59); schreib("b", b)
c = json.loads(json.dumps(basis)); c["zonen_tor"]["zone"]["urteil"] = "rot"; schreib("c", c)
e = json.loads(json.dumps(basis)); e["rot"] = [1, 3]; schreib("e", e)
pruef(W.vergleich(os.path.join(d, "a"), os.path.join(d, "b"))[0] == [], "nur Zeitfelder (auch verschachtelt sekunden{...}) verschieden -> gleich")
pruef(W.vergleich(os.path.join(d, "a"), os.path.join(d, "c"))[0] == ["x.json"], "Ergebnisfeld verschachtelt verschieden -> abweichend")
pruef(W.vergleich(os.path.join(d, "a"), os.path.join(d, "e"))[0] == ["x.json"], "Ergebnisliste verschieden -> abweichend")
print(f"test_probe_norm: {'ALLES OK' if not F else str(len(F)) + ' ROT'}"); sys.exit(1 if F else 0)
