"""Unabhaengiges Tor fuer tools/ecken_peilung.py (13.12.2026): gepeilte Ecke gegen HAND-MARKEN anderer Person/Zeit (Codex-Marken NIE als Eingabe der Peilung, nur hier).
Verwandt: tools/ecken_peilung.py (Werkzeug), tools/anschlussdach_mass.py (Projektion).
Marken-JSON: {"punkte": {NAME: {"kameras": [{"foto": ..., "markiert_px": [u, v]}, ...]}}} (verzeichnete Originalpixel, wie fotomarken.json) ODER Holdout-Form
{"punkte": {NAME: {"marken": {foto: [u, v]}}}}. Aufruf: tools/py tools/ecken_peilung_tor.py <marken.json> <protokoll-ordner> NAME=<peilung.json>[:<grenze_px>] ...
Ausgabe je Punkt (zusaetzlich eine Zeile in Metern, tools/tor_meter.py, ohne Wirkung auf rc): Median/Max Abstand Rueckprojektion <-> Marke in px, GRUEN wenn Median <= Grenze (Standard 15). rc 0 alle gruen, 1 sonst."""
import sys, os, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anschlussdach_mass as AM, fassade_ein_foto as FE, tor_meter as TM


def main(a):
    M = json.load(open(a[0]))["punkte"]; mp = a[1]; rc = 0
    for arg in a[2:]:
        name, rest = arg.split("="); pf, _, gr = rest.partition(":"); gr = float(gr or 15); J = json.load(open(pf)); P = np.array(J["punkt"]) if J.get("punkt") else None
        if P is None: print(f"{name}: keine Peilung ({J.get('grund')}) -> ROT"); rc = 1; continue
        v = M[name]; Ks = []; marken = {c["foto"]: c["markiert_px"] for c in v["kameras"]} if "kameras" in v else v["marken"]; ds = []
        for foto, uv in marken.items():
            K = FE.kamera(os.path.join(mp, f"K-{foto}.json")); u, w, _ = AM.projektion(K)[2](P[None]); ds.append(float(np.hypot(u[0] - uv[0], w[0] - uv[1]))); Ks.append(K)
        ok = np.median(ds) <= gr; rc |= 0 if ok else 1
        print(f"{name}: Median {np.median(ds):.1f} px, Max {max(ds):.1f} px an {len(ds)} Marken (Tor <= {gr:.1f} px) -> {'GRUEN' if ok else 'ROT'}; Fotos der Peilung {J['n_fotos']}, Spreizung {J['spreizung_grad']}")
        mm, md, _ = TM.meter_median(Ks, P, ds)  # ERGAENZUNG (Meter am Objekt, rc unberuehrt)
        print(f"   in Metern: Median {mm:.3f} m bei Entfernung {md:.1f} m (Meter-Tor <= {TM.METER_TOR:.2f} m, nur Arbeitswert) -> {TM.urteil(mm)}")
    return rc


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
