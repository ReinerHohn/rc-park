#!/usr/bin/env python3
"""test_dichte_diagnose.py - ROTE PROBE fuer das Hinweis-Tor tools/dichte_diagnose.py (Kettenstufe tor_dichte_diagnose{}, rc 3 = >= 5 RECHEN-Zellen
mit >= 100 Sparse-Punkten). Anlass 28.11.2026: Integration integ-main-1128 - die Stufe kam auf main (26.11.) ohne Inventar-Eintrag/Wirkprobe in die Kette
(tools/test_tor_wirkung.py A rot). Synthetisch, CPU, ~5 s. Python: /media/oem/scan/venv-colmap/bin/python -I (pycolmap + cv2).

Aufbau: 6 x 6 Zellen zu 5 m um 0/0, je Zelle 120 Sparse-Punkte (Spur 3 aus 10 Bildern -> K = 10 >= k_min 8), Ausrichtung = Identitaet, dichte Wolke
gleichmaessig 6000 Punkte je Zelle. Proben:
  1 Nullkontrolle: volle dichte Wolke -> rc 0, 0 RECHEN
  2 ROTE PROBE: 6 Zellen ohne Dichtpunkte (Fotos reichen, Dichtrechnung fehlt) -> rc 3, genau diese 6 Zellen RECHEN, rechen_stark 6
  3 Grenze: 4 leere Zellen (< 5) -> rc 0, aber 4 RECHEN-Zellen im Bericht (Hinweis unter der Torgrenze bleibt sichtbar)
  4 FOTO statt RECHEN: Zusatzzelle mit 10 Punkten aus 3 Bildern ohne Dichtpunkte -> FOTO, zaehlt nicht fuer das Tor
Exit 0 = bestanden, 1 = Fehler.
"""
import json, os, subprocess, sys, tempfile
import numpy as np

H = os.path.dirname(os.path.abspath(__file__)); PYC = "/media/oem/scan/venv-colmap/bin/python"
F = []


def pruef(b, t):
    print(("  ok    " if b else "  FEHLER ") + t, flush=True)
    if not b: F.append(t)


def bauen(d, leer, foto_zelle=False):
    import pycolmap
    rng = np.random.default_rng(7); Z = 5.0; zellen = [(i, j) for i in range(-3, 3) for j in range(-3, 3)]
    P, TR = [], []
    for (i, j) in zellen:
        for k in range(120):
            P.append([(i + rng.random()) * Z, (j + rng.random()) * Z, 5.0]); n = len(P) - 1; TR.append([n % 10 + 1, (n + 3) % 10 + 1, (n + 7) % 10 + 1])
    if foto_zelle:
        for k in range(10): P.append([20 + rng.random() * Z, 0 + rng.random() * Z, 5.0]); TR.append([1, 2, 3])
    P = np.array(P); W_ = 1000
    rec = pycolmap.Reconstruction(); rec.add_camera_with_trivial_rig(pycolmap.Camera(model="SIMPLE_PINHOLE", width=W_, height=W_, params=[800, W_ / 2, W_ / 2], camera_id=1))
    for b in range(1, 11):
        rec.add_image_with_trivial_frame(pycolmap.Image(name=f"b{b:02d}.jpg", keypoints=np.full((len(P), 2), 500.0), camera_id=1, image_id=b), pycolmap.Rigid3d())
    for n, (x, tr) in enumerate(zip(P, TR)):
        tk = pycolmap.Track()
        for b in tr: tk.add_element(b, n)
        rec.add_point3D(x, tk, np.zeros(3, np.uint8))
    sp = os.path.join(d, "sparse"); os.makedirs(sp); rec.write(sp)
    D = []
    for (i, j) in zellen:
        if (i, j) in leer: continue
        D.append(np.c_[(i + rng.random(6000)) * Z, (j + rng.random(6000)) * Z, np.full(6000, 5.0)])
    np.save(os.path.join(d, "dicht.npy"), np.vstack(D).astype(np.float32))
    os.makedirs(os.path.join(d, "messprotokoll")); os.makedirs(os.path.join(d, "audit"))
    json.dump(dict(transformation=dict(s=1.0, rvec=[0.0, 0.0, 0.0], t=[0.0, 0.0, 0.0])), open(os.path.join(d, "messprotokoll", "SFM-AUSRICHTUNG-probe.json"), "w"))
    json.dump(dict(name="probe"), open(os.path.join(d, "objekt.json"), "w"))


def lauf(d):
    r = subprocess.run([PYC, "-I", os.path.join(H, "dichte_diagnose.py"), os.path.join(d, "objekt.json"), os.path.join(d, "sparse"), os.path.join(d, "dicht.npy")],
                       capture_output=True, text=True, timeout=300)
    j = os.path.join(d, "audit", "dichte_diagnose.json")
    return r.returncode, (json.load(open(j)) if os.path.exists(j) else {}), (r.stdout + r.stderr)[-400:]


def main():
    leer6 = {(-3, -3), (-2, -3), (-1, -3), (0, -3), (1, -3), (2, -3)}
    with tempfile.TemporaryDirectory(prefix="test_dichte_diagnose_") as td:
        f = {}
        for name, leer, fz in (("null", set(), False), ("rot", leer6, False), ("grenze", set(list(sorted(leer6))[:4]), False), ("foto", set(), True)):
            d = os.path.join(td, name); os.makedirs(d); bauen(d, leer, fz); f[name] = lauf(d)
        rc, J, o = f["null"]; z = J.get("zaehlung", {})
        pruef(rc == 0 and z.get("RECHEN") == 0 and z.get("OK") == 36, f"1 Nullkontrolle volle Wolke: rc {rc}, {z} {'' if rc == 0 else o}")
        rc, J, o = f["rot"]; z = J.get("zaehlung", {}); rz = {(int(c["x0"] // 5), int(c["y0"] // 5)) for c in J.get("zellen", []) if c["urteil"] == "RECHEN"}
        pruef(rc == 3 and rz == leer6 and J.get("rechen_stark") == 6, f"2 ROTE PROBE 6 Zellen ohne Dichtpunkte: rc {rc} (Soll 3), RECHEN {sorted(rz)}, rechen_stark {J.get('rechen_stark')}")
        rc, J, o = f["grenze"]; z = J.get("zaehlung", {})
        pruef(rc == 0 and z.get("RECHEN") == 4 and J.get("rechen_stark") == 4, f"3 Grenze 4 leere Zellen (< 5): rc {rc} (Soll 0), RECHEN {z.get('RECHEN')} im Bericht")
        rc, J, o = f["foto"]; z = J.get("zaehlung", {})
        pruef(rc == 0 and z.get("FOTO") == 1 and z.get("RECHEN") == 0, f"4 Zelle mit 10 Punkten aus 3 Bildern ohne Dichte = FOTO, nicht RECHEN: rc {rc}, {z}")
    print("FEHLER:", len(F)); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
