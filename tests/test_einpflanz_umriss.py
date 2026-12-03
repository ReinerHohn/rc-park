#!/usr/bin/env python3
"""test_einpflanz_umriss.py - 03.12.2026 Einpflanz-Test fair: schleife_einpflanzen.umriss_anteil erkennt, wenn eine Einpflanzung den Umriss-Besitzer wechselt
(echt: rund_rund0_dach -0,10 rutschte unter den Mauerradius, die Mauerkrone verdeckte den Dachfuss von unten, 'zu klein' war am Teil nicht messbar).
Szene: Rundmauer r 1,0 m (z 0-2) + Kegeldach mit Traufe r 1,1 m (z 2-3). Dach -0,20 (Traufe 0,9 < Mauer) -> Anteil < UMRISS_MIN (ueberspringen);
Dach +0,10 und -0,05 (Traufe bleibt vor der Mauer) -> Anteil >= UMRISS_MIN (einpflanzen). Laufzeit ~ 5 s, kein trimesh/cv2 noetig.
Aufruf: /media/oem/scan/venv-seg/bin/python -I tests/test_einpflanz_umriss.py   rc 0 = gruen."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import schleife_einpflanzen as E


def mantel(r0, r1, z0, z1, n=48):
    w = np.linspace(0, 2 * np.pi, n + 1); T = []
    for a, b in zip(w[:-1], w[1:]):
        p = [np.array([r0 * np.cos(a), r0 * np.sin(a), z0]), np.array([r0 * np.cos(b), r0 * np.sin(b), z0]),
             np.array([r1 * np.cos(b), r1 * np.sin(b), z1]), np.array([r1 * np.cos(a), r1 * np.sin(a), z1])]
        T += [[p[0], p[1], p[2]], [p[0], p[2], p[3]]]
    return np.array(T)


def main():
    mauer = mantel(1.0, 1.0, 0.0, 2.0); dach = np.concatenate([mantel(1.1, 0.02, 2.0, 3.0), mantel(1.0, 1.1, 2.0, 2.0)])   # Traufe als Ring
    g = dict(achse=[0.0, 0.0])
    fehler = []
    for b, soll in ((-0.20, False), (-0.05, True), (+0.10, True)):
        q, n0, n1, je = E.umriss_anteil(dach, E.teil_radius(dach, g, b), mauer)
        ok = (q >= E.UMRISS_MIN) == soll
        print(f"Dach {b:+.2f}: Anteil {q:.2f} ({n0} -> {n1}) {'einpflanzen' if q >= E.UMRISS_MIN else 'ueberspringen'} - {'ok' if ok else 'FALSCH'}")
        if not ok: fehler.append(f"Dach {b:+.2f}: Anteil {q:.2f}, erwartet {'>=' if soll else '<'} {E.UMRISS_MIN}")
    if fehler:
        print("FEHLER Umriss-Besitzer:\n  " + "\n  ".join(fehler)); return 1
    print("OK Einpflanz-Umriss (Dach unter Mauerradius wird uebersprungen)"); return 0


if __name__ == "__main__":
    sys.exit(main())
