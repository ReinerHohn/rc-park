#!/usr/bin/env python3
"""test_zonen_fotosatz.py - Pruefungen zu tools/zonen_fotosatz.py (18.12.2026): Kamera vor/hinter/neben der Stelle, Mindestgroesse,
Wandnormale (Rueckseite faellt weg), cm je Pixel Original gegen Arbeitsbild, Reihenfolge des Quellsatzes bleibt, leerer Teilsatz = rc 3."""
import os, sys, json, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zonen_fotosatz as ZF
import pfade

F = 0


def pr(ok, text):
    global F
    print(("  ok   " if ok else "  FEHL ") + text)
    if not ok: F += 1


def kam(C, f=2000.0, bild=(4000, 3000)):
    """Kamera am Ort C, Blick entlang +y (Welt): Kamera-x = Welt-x, Kamera-y = -Welt-z, Kamera-z = Welt-y."""
    import numpy as np
    R = np.array([[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]]); t = -R @ np.array(C, float)
    th = np.arccos((np.trace(R) - 1) / 2); r = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]]) / (2 * np.sin(th)) * th
    return dict(rvec=r.tolist(), t=t.tolist(), f_px=f, cx=bild[0] / 2, cy=bild[1] / 2, bild=list(bild))


M = [0.0, 20.0, 10.0]                                                   # Stelle 20 m vor der Kamera im Ursprung, 10 m hoch
s = ZF.sicht(kam([0, 0, 10]), M, 1.0)
pr(s and s["im_bild"] and abs(s["px"] - 200) < 1 and abs(s["cm_px_orig"] - 1.0) < 1e-6, "Kamera 20 m davor: im Bild, 200 px, 1,0 cm je Pixel im Original")
pr(abs(s["cm_px_arbeit"] - 3.125) < 1e-6, "Arbeitsbild 1280 von 4000 px: 3,1 cm je Pixel")
pr(ZF.sicht(kam([0, 40, 10]), M, 1.0) is None, "Stelle hinter der Kamera: None")
pr(not ZF.sicht(kam([100, 0, 10]), M, 1.0)["im_bild"], "Stelle 100 m seitlich: nicht im Bild")
s2 = ZF.sicht(kam([0, 0, 10]), M, 1.0, normale=[0, 1, 0])
pr(s2["winkel_grad"] > 170, f"Wandnormale zeigt von der Kamera weg (Rueckseite): Winkel {s2['winkel_grad']:.0f} Grad")
pr(ZF.sicht(kam([0, 0, 10]), M, 1.0, normale=[0, -1, 0])["winkel_grad"] < 1, "Wandnormale zur Kamera: Winkel 0 Grad")

T = pfade.temp_ordner("zfs_"); kd = os.path.join(T, "k"); os.makedirs(kd)
K = {"vorn": kam([0, 0, 10]), "fern": kam([0, -380, 10]), "seite": kam([100, 0, 10]), "hinten": kam([0, 40, 10]), "vorn2": kam([2, 5, 10])}
for n, k in K.items(): json.dump(dict(kamera=k), open(os.path.join(kd, f"K-{n}.json"), "w"))
satz = os.path.join(T, "satz.json"); json.dump(dict(kamera_liste=["fern", "vorn2", "seite", "ohne_datei", "hinten", "vorn"]), open(satz, "w"))
drin, raus = ZF.waehlen(json.load(open(satz))["kamera_liste"], kd, M, 1.0, normale=[0, -1, 0])
pr([n for n, _ in drin] == ["vorn2", "vorn"], "Teilsatz = vorn2, vorn in der Reihenfolge des Quellsatzes")
pr(raus.get("fern", "").startswith("zu klein") and raus.get("seite") == "nicht im Bild" and raus.get("hinten") == "hinter der Kamera" and raus.get("ohne_datei") == "keine Kameradatei", "jeder Ausschluss mit Grund")
drin, _ = ZF.waehlen(["vorn", "vorn2"], kd, M, 1.0, max_cm_px=0.9)
pr([n for n, _ in drin] == ["vorn2"], "max_cm_px 0,9: nur die nahe Kamera (0,75 cm/px) bleibt")
aus = os.path.join(T, "teil.json"); W = os.path.join(os.path.dirname(os.path.abspath(__file__)), "zonen_fotosatz.py")
r = subprocess.run([sys.executable, "-I", W, satz, "--k_dir", kd, "--mitte", "0,20,10", "--radius", "1", "--normale", "0,-1,0", "--aus", aus], capture_output=True, text=True)
pr(r.returncode == 0 and json.load(open(aus))["kamera_liste"] == ["vorn2", "vorn"] and "2 von 6" in r.stdout, "Aufruf schreibt Teilsatz und Zeile '2 von 6'")
r = subprocess.run([sys.executable, "-I", W, satz, "--k_dir", kd, "--mitte", "0,-900,10", "--radius", "1", "--aus", os.path.join(T, "leer.json")], capture_output=True, text=True)
pr(r.returncode == 3 and not os.path.exists(os.path.join(T, "leer.json")), "kein Foto sieht die Stelle: rc 3, nichts geschrieben")

print(f"{F} Fehler")
sys.exit(1 if F else 0)
