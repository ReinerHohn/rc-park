#!/usr/bin/env python3
"""test_einpflanz_null_flaeche.py - 03.12.2026 Einpflanz-Test: der Umbau des Gesamt-STL (schleife_einpflanzen._gesamt_bauen) darf KEINE Modellflaeche verlieren
oder verdoppeln. Befund (Pod-Messung Martinstor/Kaufhaus 03.12.): der Null-Bezug (Betrag 0) hatte 279 m2 = 9,6 % (Martinstor) bzw. 117 m2 = 2,4 % (Kaufhaus)
weniger Flaeche als das Original - konvergenz.zerteilen warf die Stuecke grosser Wand-/Dachdreiecke AUSSERHALB des Zonenkastens weg. Folge: Loecher im Dach,
das Ecktuermchen hinter dem Hauptdach wurde in Foto 030 sichtbar (Modellkante im Himmel), unveraenderte Kontrollzonen 'kante fehlt' 2 -> 10 von 18.
Szene (m): Wand x=0 aus 2 grossen Dreiecken (12 x 12 m) + zwei Rundzonen (Zylindermantel r 1 m, z 4-6) VOR der Wand, deren Kasten die Wand schneidet.
Soll: Betrag 0 fuer beide Zonen -> Flaeche Gesamt-STL = Original (+-0,5 %); Wandflaeche ausserhalb der Kaesten bleibt vollstaendig.
Zusatz: Betrag -0,2 an Zone B -> alte Wandstuecke im Kasten B nicht doppelt (Flaeche ausserhalb der Kaesten gleich), Flaechenbilanz-Tor im Werkzeug gruen.
Aufruf: ~/.venvs/rcpark/bin/python -I tests/test_einpflanz_null_flaeche.py   (oder venv-seg; trimesh noetig)  rc 0 = gruen. Laufzeit < 5 s."""
import os, sys, tempfile, argparse
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER); sys.path.insert(0, os.path.join(HIER, "..", "tools"))
import schleife_einpflanzen as E
import konvergenz as KV
MM = 1000.0 / 87


def flaeche(T):
    return float(0.5 * np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1).sum())


def mantel(ax, ay, r, z0, z1, n=32):
    w = np.linspace(0, 2 * np.pi, n + 1); T = []
    for a, b in zip(w[:-1], w[1:]):
        p = [np.array([ax + r * np.cos(a), ay + r * np.sin(a), z0]), np.array([ax + r * np.cos(b), ay + r * np.sin(b), z0]),
             np.array([ax + r * np.cos(b), ay + r * np.sin(b), z1]), np.array([ax + r * np.cos(a), ay + r * np.sin(a), z1])]
        T += [[p[0], p[1], p[2]], [p[0], p[2], p[3]]]
    return np.array(T)


def lauf(td, ein, name):
    wand = np.array([[[0, -6, 0], [0, 6, 0], [0, 6, 12]], [[0, -6, 0], [0, 6, 12], [0, -6, 12]]], float)
    Z = {"za": {"geo": {"art": "rund", "achse": [0.6, -3.0], "r": 1.0, "z0": 4.0, "z1": 6.0}},
         "zb": {"geo": {"art": "rund", "achse": [0.6, 3.0], "r": 1.0, "z0": 4.0, "z1": 6.0}}}
    G = np.concatenate([wand, mantel(0.6, -3.0, 1.0, 4.0, 6.0), mantel(0.6, 3.0, 1.0, 4.0, 6.0)])
    stl = os.path.join(td, f"{name}_orig.stl"); E._schreiben(G * MM, stl)
    tref = os.path.join(td, f"{name}_teile_ref"); os.makedirs(tref, exist_ok=True)
    KV.teile_schreiben(stl, {"stl_massstab": 87, "stl_einheit_mm": True}, Z, tref)
    a = argparse.Namespace(teile_ref=tref, mm_je_m=MM)
    aus = os.path.join(td, f"{name}.stl"); E._gesamt_bauen(a, Z, G, ein, {}, aus, os.path.join(td, f"{name}_teile"))
    return G, E._stl_dreiecke(aus) / MM, None


def main():
    fehler = []
    with tempfile.TemporaryDirectory() as td:
        G, T, K = lauf(td, {"za": ("radius", 0.0), "zb": ("radius", 0.0)}, "null")
        a0, a1 = flaeche(G), flaeche(T); r = a1 / a0
        print(f"Null-Bezug: Flaeche Original {a0:.2f} m2, Gesamt-STL {a1:.2f} m2 ({r:.4f})")
        if abs(r - 1) > 0.005: fehler.append(f"Null-Bezug verliert/verdoppelt Flaeche: {a1:.2f} statt {a0:.2f} m2 ({100 * (r - 1):+.1f} %)")
        G2, T2, K2 = lauf(td, {"za": ("radius", 0.0), "zb": ("radius", -0.2)}, "ein")
        tb = E._stl_dreiecke(os.path.join(td, "ein_teile", "zb.stl")) / MM; tb0 = E._stl_dreiecke(os.path.join(td, "ein_teile_ref", "zb.stl")) / MM
        soll = flaeche(G2) - flaeche(tb0) + flaeche(tb)
        print(f"Zone B -0,20: Gesamt-STL {flaeche(T2):.2f} m2, Soll (Original - Teil vorher + Teil nachher) {soll:.2f} m2")
        if abs(flaeche(T2) / soll - 1) > 0.005: fehler.append(f"Einpflanzung -0,20: Flaeche {flaeche(T2):.2f} statt {soll:.2f} m2 (alte Wandstuecke doppelt oder verloren)")
    if fehler:
        print("FEHLER Einpflanz-Gesamt-STL:\n  " + "\n  ".join(fehler)); return 1
    print("OK Einpflanz-Gesamt-STL: keine Flaeche verloren/verdoppelt (Null-Bezug = Original bis auf Zerlegung)"); return 0


if __name__ == "__main__":
    sys.exit(main())
