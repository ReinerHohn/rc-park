#!/usr/bin/env python3
"""Test tools/entscheidungen.py + tools/entscheidungen.json (30.11.2026, Irrfahrt-Bericht 2 C; synthetisch, < 2 s).
  A Register vollstaendig: massstab (k 0,9697 +- 0,0093, Laser 0,9692), rahmen, hoehenbezug, warteschlange - je Quelle + Datum.
  B ROT-Probe: Code, der einen abweichenden Massstab setzt, bricht ab - massstab_pruefen(0,9871) (alter Lauf 1 vom 29.11.), turm_vektor.massstab_probe und
    massstab_schild_tor.pruefen mit einer Normteil-Datei k 0,9871 -> EntscheidungVerletzt. Gleiches k -> laeuft.
  C Jeder Leser der Normteil-Datei (tools/*.py mit 'normteil_massstab.json', ausser dem Messwerkzeug und Tests) prueft gegen das Register.
  D Die eingecheckte modelle/*/audit/normteil_massstab.json passt zum Register (29.11.: dort stand noch k 0,9871 aus Lauf 1)."""
import os, sys, json, glob
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import entscheidungen as EN
from pfade import temp_ordner

F = 0


def pruef(ok, t):
    global F
    print(("OK   " if ok else "FEHLER ") + t); F += 0 if ok else 1


def bricht_ab(fn):
    try: fn(); return False, ""
    except EN.EntscheidungVerletzt as e: return True, str(e)


def main():
    E = EN.laden(); M = E["massstab"]
    pruef(M["k"] == 0.9697 and M["k_unsicherheit"] == 0.0093 and M["laser_k"] == 0.9692 and all(E[n].get("quelle") or E[n].get("beleg") for n in E)
          and all(E[n].get("datum") for n in E) and {"massstab", "rahmen", "hoehenbezug", "warteschlange"} <= set(E), "A Register: Massstab Schild + Laser, Rahmen, Hoehenbezug, Warteschlange mit Quelle + Datum")
    ab, t = bricht_ab(lambda: EN.massstab_pruefen(0.9871, "test")); pruef(ab and "ENTSCHEIDUNG VERLETZT" in t, "B ROT-Probe k 0,9871 bricht ab")
    pruef(not bricht_ab(lambda: EN.massstab_pruefen(0.9697, "test"))[0] and not bricht_ab(lambda: EN.massstab_pruefen(0.97, "test"))[0], "B k 0,9697 / 0,97 (in der Unsicherheit) laeuft")
    d = temp_ordner("test_entsch_"); A = os.path.join(d, "audit"); os.makedirs(A)
    import turm_vektor as TV, massstab_schild_tor as MS
    for k, soll in ((0.9871, True), (0.9697, False)):
        json.dump(dict(gueltig=True, klasse_eindeutig=True, k=k, k_unsicherheit=0.0093), open(os.path.join(A, "normteil_massstab.json"), "w"))
        json.dump(dict(hoehen_laser=[38.0, 39.0], median_modell_minus_laser_m=1.2, tol_m=0.5), open(os.path.join(A, "hoehe_gegen_dom1.json"), "w"))
        a1, _ = bricht_ab(lambda: TV.massstab_probe(d, {})); a2, _ = bricht_ab(lambda: MS.pruefen(d))
        pruef(a1 == soll and a2 == soll, f"B k {k}: turm_vektor.massstab_probe bricht ab {a1}, massstab_schild_tor {a2} (soll {soll})")
    leser = [p for p in glob.glob(os.path.join(T, "*.py")) if "normteil_massstab.json" in open(p, errors="replace").read()
             and not os.path.basename(p).startswith("test_") and os.path.basename(p) not in ("normteil_massstab.py", "entscheidungen.py")]
    ohne = [os.path.basename(p) for p in leser if "massstab_pruefen" not in open(p).read() and "massstab_datei_pruefen" not in open(p).read()]
    pruef(leser and not ohne, f"C {len(leser)} Leser der Normteil-Datei pruefen gegen das Register (ohne: {ohne})")
    R = os.path.dirname(T); falsch = []
    for p in glob.glob(os.path.join(R, "modelle", "*", "audit", "normteil_massstab.json")):
        if bricht_ab(lambda: EN.massstab_datei_pruefen(p, "test"))[0]: falsch.append(os.path.relpath(p, R))
    pruef(not falsch, f"D eingecheckte Normteil-Dateien passen zum Register (abweichend: {falsch})")
    print(f"test_entscheidungen: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
