#!/usr/bin/env python3
"""test_dichte_diagnose.py - rote Probe fuer das Hinweis-Tor tor_dichte_diagnose (tools/dichte_diagnose.py, Kettenstufe seit 26.11.2026). Synthetisch, CPU, < 5 s.

Geprueft (pycolmap per Attrappe ersetzt, Ausrichtung = Einheit; 16 Zellen 5 m, je 120 Sparse-Punkte mit 10 Kameras):
  ROT   6 Zellen mit Dichtpunkten << Median (Fotos reichen, Dichtrechnung duenn) -> 6 RECHEN-Zellen >= 100 Sparse-Punkte -> rc 3, rechen_stark 6
  NULL  alle Zellen gleich dicht -> rc 0, keine RECHEN-Zelle
  FOTO  Zelle ohne Sparse-Punkte, aber mit Dichtpunkten (>= 1000) und ohne Kameras -> FOTO, nicht RECHEN
Aufruf: python3 -I tools/test_dichte_diagnose.py   (numpy + cv2; Exit 0 = bestanden, 1 = Fehler)
"""
import contextlib, io, json, os, sys, tempfile, types
import numpy as np

H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
F = []


def pruef(b, t):
    print(("  ok    " if b else "  FEHLER ") + t, flush=True)
    if not b: F.append(t)


def attrappe(XYZ):
    """pycolmap-Ersatz: Reconstruction(pfad).points3D = {id: Punkt(xyz, track mit 10 Bildern)}."""
    class Track:
        def __init__(s): s.elements = [types.SimpleNamespace(image_id=k) for k in range(1, 11)]
        def length(s): return len(s.elements)
    pts = {i + 1: types.SimpleNamespace(xyz=np.array(p, float), track=Track()) for i, p in enumerate(XYZ)}
    return types.SimpleNamespace(Reconstruction=lambda pfad: types.SimpleNamespace(points3D=pts))


def lauf(tmp, duenn, leer_dicht=0):
    rng = np.random.default_rng(1)
    od = os.path.join(tmp, "obj"); os.makedirs(os.path.join(od, "messprotokoll"), exist_ok=True); os.makedirs(os.path.join(od, "audit"), exist_ok=True)
    json.dump({"name": "probe"}, open(os.path.join(od, "objekt.json"), "w"))
    json.dump({"transformation": {"s": 1.0, "rvec": [0.0, 0.0, 0.0], "t": [0.0, 0.0, 0.0]}}, open(os.path.join(od, "messprotokoll", "SFM-AUSRICHTUNG-probe.json"), "w"))
    XYZ, D = [], []
    for k, (i, j) in enumerate([(i, j) for i in range(4) for j in range(4)]):
        lo = np.array([i * 5.0 + 0.5, j * 5.0 + 0.5, 1.0]); hi = lo + np.array([4.0, 4.0, 8.0])
        XYZ += list(rng.uniform(lo, hi, (120, 3)))
        D += list(rng.uniform(lo, hi, ((40 if k in duenn else 8000), 3)))
    if leer_dicht:                                                     # Zelle x 20..25, y 0..5: keine Sparse-Punkte, nur Dichtpunkte
        D += list(rng.uniform([20.5, 0.5, 1.0], [24.5, 4.5, 9.0], (leer_dicht, 3)))
    dp = os.path.join(tmp, "dicht.npy"); np.save(dp, np.array(D, np.float32))
    sys.modules["pycolmap"] = attrappe(XYZ)
    import dichte_diagnose as DD
    alt = sys.argv; sys.argv = ["dichte_diagnose.py", os.path.join(od, "objekt.json"), os.path.join(tmp, "sparse"), dp]
    try:
        with contextlib.redirect_stdout(io.StringIO()): rc = DD.main()
    finally: sys.argv = alt
    return rc, json.load(open(os.path.join(od, "audit", "dichte_diagnose.json")))


def main():
    with tempfile.TemporaryDirectory(prefix="dichte_diag_") as tmp:
        rc, J = lauf(os.path.join(tmp, "rot"), duenn={0, 3, 5, 6, 9, 15})
        pruef(rc == 3 and J["rechen_stark"] == 6 and J["zaehlung"]["RECHEN"] == 6, f"ROTE PROBE: 6 duenne Zellen bei genug Sparse/Kameras -> rc 3, RECHEN 6 (rc {rc}, {J['zaehlung']}, stark {J['rechen_stark']})")
        rc, J = lauf(os.path.join(tmp, "null"), duenn=set())
        pruef(rc == 0 and J["zaehlung"]["RECHEN"] == 0 and J["rechen_stark"] == 0, f"NULLKONTROLLE: gleich dichte Zellen -> rc 0 (rc {rc}, {J['zaehlung']})")
        rc, J = lauf(os.path.join(tmp, "foto"), duenn=set(), leer_dicht=2000)
        z = [r for r in J["zellen"] if r["x0"] == 20.0 and r["y0"] == 0.0]
        pruef(rc == 0 and len(z) == 1 and z[0]["urteil"] == "FOTO", f"FOTO: Zelle ohne Sparse/Kameras -> FOTO, kein RECHEN ({z})")
    print("ERGEBNIS: " + ("alle Pruefungen bestanden" if not F else f"{len(F)} FEHLER"))
    return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
