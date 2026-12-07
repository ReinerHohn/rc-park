#!/usr/bin/env python3
"""test_wolke_streu_tor.py - roter Test fuer tools/wolke_streu_tor.py (synthetisch, < 5 s, ohne LoD2).

Objekt: rahmen_wand 10 x 6 m, hoehe 20 m. Saubere Wolke (Waende im Rahmen + 1 % Streu) -> gruen; Streuwolke (wie vereint 27.11.: 8 % Punkte weit
ausserhalb) -> ROT ueber die Schwelle; Wolke knapp unter der Schwelle, aber deutlich schlechter als die eingetragene beste Wolke -> ROT ueber die Bestenliste;
--eintragen macht eine bessere gruene Wolke zur neuen Besten. Schwebend aus einem Freiraum-Bericht zaehlt mit.
Mutation: Bestenliste aus (FAKTOR_BESTE riesig) -> der Bestenlisten-Fall muss gruen werden (Test erkennt, dass er die Bestenliste prueft).
"""
import json, os, sys, tempfile
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wolke_streu_tor as T


def wolke(n, streu, rng):
    a = rng.uniform(0, 1, (n, 3)) * [10, 6, 20]                                     # im Rahmen u 0..10, v 0..6, z 0..20
    k = int(n * streu); a[:k, :2] += rng.choice([-1, 1], (k, 2)) * rng.uniform(T.RAND_M + 5, T.RAND_M + 40, (k, 2))
    return a


def main():
    f = 0; rng = np.random.default_rng(0)
    with tempfile.TemporaryDirectory() as d:
        oj = os.path.join(d, "objekt.json"); json.dump({"rahmen_wand": {"u0": 0, "u1": 10, "v0": 0, "v1": 6}, "hoehe_m": 20}, open(oj, "w"))
        reg = os.path.join(d, "beste.json"); fr = os.path.join(d, "frei.json"); json.dump({"rc": 0, "anteil_weg": 0.001}, open(fr, "w"))
        for name, s in (("sauber", 0.01), ("streu", 0.08), ("knapp", 0.024), ("besser", 0.005)): np.save(os.path.join(d, name + ".npy"), wolke(60000, s, rng))
        arg = lambda n, *x: [oj, "--wolke", os.path.join(d, n + ".npy"), "--register", reg, "--freiraum", fr] + list(x)
        rc = T.main(arg("sauber", "--eintragen")); print("sauber rc", rc)
        if rc != 0: print("FEHLER: saubere Wolke rot"); f += 1
        b = json.load(open(reg)).get("beste") or {}
        if b.get("name") != "sauber.npy": print("FEHLER: saubere Wolke nicht als beste eingetragen"); f += 1
        rc = T.main(arg("streu")); print("streu rc", rc)
        if rc != 3: print("FEHLER: Streuwolke (8 %) nicht ROT"); f += 1
        rc = T.main(arg("knapp")); print("knapp (unter Schwelle, 2,4x schlechter als beste) rc", rc)
        if rc != 3: print("FEHLER: Bestenliste greift nicht"); f += 1
        alt = T.FAKTOR_BESTE; T.FAKTOR_BESTE = 1e9
        try:
            rc_m = T.urteil(dict(streu=0.025, aussen=0.024, schwebend=0.001, rand_m=T.RAND_M), b, faktor=T.FAKTOR_BESTE)[0]
        finally: T.FAKTOR_BESTE = alt
        if rc_m: print("FEHLER: Mutation (Bestenliste aus) haette weiter rot gemeldet - Test unterscheidet nicht"); f += 1
        rc = T.main(arg("besser", "--eintragen")); b2 = json.load(open(reg)).get("beste") or {}; print("besser rc", rc, "beste", b2.get("name"))
        if rc != 0 or b2.get("name") != "besser.npy": print("FEHLER: bessere gruene Wolke wird nicht neue Beste"); f += 1
        json.dump({"rc": 0, "anteil_weg": 0.05}, open(fr, "w")); rc = T.main(arg("besser")); print("schwebend 5 % rc", rc)
        if rc != 3: print("FEHLER: schwebender Anteil zaehlt nicht"); f += 1
    print("OK" if f == 0 else f"{f} FEHLER"); return 1 if f else 0


if __name__ == "__main__":
    sys.exit(main())
