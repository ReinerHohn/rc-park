#!/usr/bin/env python3
"""anschluss_ecken_messen.py ALT.json NEU.json --marken fotomarken.json --mp messprotokoll [--aus out.json]
Restfehler der Anschlussdach-Ecken L/R/First in METERN, ALT (mit Projektion) gegen NEU (ohne Projektion): je Ecke die gebaute Dachecke (E['punkte']) in die Fotos der Codex-Marken
projizieren, Abstand zur Marke in px, Meter am Objekt = px * Entfernung / f_px (tools/tor_meter.py); zusaetzlich 3D-Abstand zur aus den Marken triangulierten Ecke und Tiefe hinter der Wand.
Codex-Marken sind nur TOR (nie Eingabe der Stufe). Aufruf mit venv-seg-Python (-I).
Verwandt: tools/tor_meter.py, tools/anschlussdach_ecken.py (Schalter ANSCHLUSSDACH_OHNE_PROJEKTION), Doku/projekt/pipeline/anschluss_ohne_projektion_1214/README.md."""
import sys, os, json, argparse
import numpy as np
H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)
import tor_meter as TM, fassade_ein_foto as FE, anschlussdach_mass as AM


def messen(J, M, mp):
    E = J["daecher"][0] if "daecher" in J else J; out = {}
    W0 = np.array(E["wand"]["fuss"] + [0.0]); d = np.array(E["wand"]["d"] + [0.0])
    for k, v in M["punkte"].items():
        if k not in E["punkte"]: continue
        P = np.array(E["punkte"][k], float); Ks, px = [], []
        for c in v["kameras"]:
            K = FE.kamera(os.path.join(mp, f"K-{c['foto']}.json")); u, vv, _ = AM.projektion(K)[2](np.array([P]))
            Ks.append(json.load(open(os.path.join(mp, f"K-{c['foto']}.json")))["kamera"]); px.append(float(np.hypot(u[0] - c["markiert_px"][0], vv[0] - c["markiert_px"][1])))
        mm, md, _ = TM.meter_median(Ks, P, px)
        out[k] = dict(punkt=np.round(P, 3).tolist(), px_median=round(float(np.median(px)), 1), meter_median=round(mm, 3), entfernung_m=round(md, 1), n_marken=len(px),
                      abstand_marken_triang_m=round(float(np.linalg.norm(P - np.array(v["trianguliert_m"]))), 3), tiefe_hinter_wand_m=round(float((P - W0) @ d), 3))
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("alt"); ap.add_argument("neu"); ap.add_argument("--marken", required=True); ap.add_argument("--mp", required=True); ap.add_argument("--aus")
    a = ap.parse_args(); M = json.load(open(a.marken)); R = dict(alt=messen(json.load(open(a.alt)), M, a.mp), neu=messen(json.load(open(a.neu)), M, a.mp))
    for k in "LBR":
        if k in R["alt"] and k in R["neu"]:
            x, y = R["alt"][k], R["neu"][k]
            print(f"{k}: ALT {x['meter_median']:.3f} m ({x['px_median']} px, Tiefe {x['tiefe_hinter_wand_m']:+.3f}, 3D-Abstand Marke {x['abstand_marken_triang_m']:.3f})  NEU {y['meter_median']:.3f} m ({y['px_median']} px, Tiefe {y['tiefe_hinter_wand_m']:+.3f}, 3D-Abstand Marke {y['abstand_marken_triang_m']:.3f})")
    if a.aus: json.dump(R, open(a.aus, "w"), indent=1)
