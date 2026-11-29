#!/usr/bin/env python3
"""fit_roh.py - Nachrechnung der Tuermchenhaube (drehprofil_punkte.punkte_haube) aus den Rohsilhouetten eines Teilbaus, ohne Fotos (29.11.2026).
Aufruf: fit_roh.py <rund_huelle_roh_<id>.json> <koerper_auto.json> <aus.json> [--id rund0]
Liest die Fotos der Huelle (Block 'huelle'.fotos) und deren Achse/Traufe als Suchmitte; schreibt den Block 'haube_punkte'."""
import sys, os, json, argparse
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import drehprofil_punkte as DP


def arr(v): return np.array([np.nan if x is None else float(x) for x in v], float)


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("roh"); ap.add_argument("koerper"); ap.add_argument("aus"); ap.add_argument("--id", default="rund0"); a = ap.parse_args(argv)
    R = json.load(open(a.roh)); zs = np.array(R[-1]["zs"])
    H = [h for h in json.load(open(a.koerper))["haufen"] if h.get("id") == a.id][0]; E = H["huelle"]
    beob = [dict(B, zg=zs.copy(), l=arr(B["l"]), r=arr(B["r"]), A0=np.array(B["A0"])) for B in R[:-1] if B["nr"] in E["fotos"]]
    print(len(beob), "Fotos; Huelle Traufe", E["z_traufe"], E["r_traufe"], "Spitze", E["z_spitze"], E["familie"], "Achse", E["achse"])
    erg = DP.punkte_haube(beob, np.array(E["achse"]), E["z_traufe"], E["r_traufe"], r_schaft=E.get("r_schaft_dach"), log=print)
    print(json.dumps({k: v for k, v in erg.items() if k in ("gueltig", "grund", "familie", "querschnitt", "aufsatz", "sektoren", "fotos_weg", "r_halbe_hoehe", "r_gerade")}, ensure_ascii=False))
    for k, v in (erg.get("punkte") or {}).items(): print(" ", k, v["wert"], "Fotos", v["n"], "MAD", v["mad"])
    for q in erg.get("profil_punkte") or []: print("  Profilpunkt", q)
    print("Huellenprofil:", E.get("dach_profil"))
    json.dump(erg, open(a.aus, "w"), indent=1, ensure_ascii=False, default=float)
    return 0 if erg.get("gueltig") else 4


if __name__ == "__main__":
    sys.exit(main())
