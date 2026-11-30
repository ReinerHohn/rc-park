#!/usr/bin/env python3
"""Test tools/massstab_schild_tor.py (30.11.2026, < 1 s, synthetisch): Schild k 0,97, Laser 39 m.
  A Modell traegt k (Dach 39/0,97 im Rahmen, Bericht mit massstab_quelle Normteil-Schild) -> rc 0.
  B ROT-Probe: Modell ohne k (Dach = Laser im Rahmen, k wuerde es 1,17 m senken) -> rc 3.
  C ROT-Probe: Bericht ohne massstab_quelle -> rc 3.  D Eingabe fehlt -> rc 2."""
import os, sys, json, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import massstab_schild_tor as MS

F = 0


def pruef(ok, t):
    global F
    print(("OK   " if ok else "FEHL ") + t); F += 0 if ok else 1


def lage(d, modell_minus_laser, quelle=True, k=0.97):
    A = os.path.join(d, "audit"); os.makedirs(A, exist_ok=True)
    json.dump(dict(gueltig=True, klasse_eindeutig=True, k=k, k_unsicherheit=0.01), open(os.path.join(A, "normteil_massstab.json"), "w"))
    json.dump(dict(hoehen_laser=[38.0, 39.0, 40.0], median_modell_minus_laser_m=modell_minus_laser), open(os.path.join(A, "hoehe_gegen_dom1.json"), "w"))
    json.dump(dict(massstab=dict(k=k, massstab_quelle="Normteil-Schild (test)") if quelle else {}, wandkopf=dict(z=36.0)), open(os.path.join(A, "turm_massliste.json"), "w"))


def main():
    for name, dz, q, soll in (("A traegt k", 39.0 / 0.97 - 39.0, True, 0), ("B ROT ohne k", 0.0, True, 3), ("C ROT ohne Quelle", 39.0 / 0.97 - 39.0, False, 3)):
        with tempfile.TemporaryDirectory() as d:
            lage(d, dz, q); E = MS.pruefen(d)
            pruef(E["rc"] == soll, f"{name}: rc {E['rc']} (soll {soll}), mit k {E.get('modell_minus_laser_mit_k_m')} m")
    with tempfile.TemporaryDirectory() as d:
        pruef(MS.pruefen(d)["rc"] == 2, "D Eingabe fehlt -> rc 2")
    print("ERGEBNIS:", "alle bestanden" if F == 0 else f"{F} FEHLER"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
