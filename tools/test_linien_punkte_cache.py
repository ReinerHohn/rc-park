#!/usr/bin/env python3
"""test_linien_punkte_cache.py - linien_bauteile.stoer_im_ortho rechnet die Wandpunkte der Ortho-Zellen je Wand einmal statt je Foto (07.12.2026, Laufzeit: Profil
bauplan_linien Stand 20261207_103053 np.stack 12,6 s in 127 Aufrufen, je Foto dieselben Punkte). Prueft BITGLEICH zum alten Weg (RCPARK_LINIEN_PUNKTE_CACHE=0) fuer
gerade Wand, Versatz, Messflaeche mit Anzug, Wechsel der Wand/Zeilen; Stoermaske im Ortho gleich. CPU, < 3 s. Aufruf: tools/py tools/test_linien_punkte_cache.py   rc 0 = gleich."""
import os, sys, json, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, cv2
import linien_bauteile as LB

F_ = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text, flush=True)
    if not ok: F_.append(text)

pruef(hasattr(LB, "PUNKTE_CACHE"), "Schalter PUNKTE_CACHE vorhanden (alter Stand: fehlt)")
d = __import__("pfade").temp_ordner("lbpc_"); od = os.path.join(d, "obj"); mp = os.path.join(od, "messprotokoll"); roh = os.path.join(d, "roh"); os.makedirs(mp); os.makedirs(roh)
rng = np.random.default_rng(3); objekt = os.path.join(od, "objekt.json"); json.dump({}, open(objekt, "w"))
for i, nm in enumerate(("a", "b", "c")):
    R = cv2.Rodrigues(np.array([0.05 * i, 0.1 - 0.03 * i, 0.02]))[0]; C = np.array([2.0 * i - 2, -25.0, 8.0])
    rv = cv2.Rodrigues(np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float) @ R)[0].ravel()
    K = dict(rvec=rv.tolist(), t=(-(cv2.Rodrigues(rv)[0]) @ C).tolist(), f_px=1500.0, cx=1000.0, cy=750.0, k1=-0.03)
    json.dump({"kamera": K}, open(os.path.join(mp, f"K-{nm}.json"), "w"))
    cv2.imwrite(os.path.join(roh, nm + ".png"), np.where(rng.random((1500, 2000)) < 0.3, 0, 255).astype(np.uint8))
import fassade_ein_foto as FE
FE.kamera = lambda kf: json.load(open(kf))["kamera"]                    # Rahmenpruefung (kamera_rahmen) gehoert nicht zu diesem Test
W0 = dict(o=[-6.0, 0.0], d=[1.0, 0.0], n=[0.0, -1.0])
W1 = dict(o=[-5.0, 0.3], d=[0.995, 0.0998], n=[0.0998, -0.995], messflaeche=dict(versatz=0.1, anzug=dict(a=0.05, c_z=0.01, z_ref=5.0)))
faelle = [(W0, (-6.0, 20.0, 0.02), (900, 600), 100, 400, 0.0), (W0, (-6.0, 20.0, 0.02), (900, 600), 100, 400, 0.15), (W0, (-6.0, 20.0, 0.02), (900, 600), 0, 900, 0.0)]
import wandbild_daten as WD
try: WD.messflaeche_w(W1, np.array([1.0, 2.0])); faelle.append((W1, (-5.0, 18.0, 0.025), (700, 480), 50, 300, 0.1))
except Exception as e: print("    (Anzug-Fall ausgelassen:", type(e).__name__, ")")
import stoer_sicht as SS
SS.modus = lambda: "an"
for (F, rast, shape, i0, i1, vs) in faelle:
    LB.PUNKTE_CACHE = False; alt = [LB.stoer_im_ortho(objekt, nm, F, rast, shape, i0, i1, vs, ordner=roh) for nm in ("a", "b", "c")]
    LB.PUNKTE_CACHE = True; neu = [LB.stoer_im_ortho(objekt, nm, F, rast, shape, i0, i1, vs, ordner=roh) for nm in ("a", "b", "c")]
    gl = all((x is None and y is None) or (x is not None and y is not None and np.array_equal(x, y)) for x, y in zip(alt, neu))
    pruef(gl and any(x is not None and x.any() for x in neu), f"Wand {'Anzug' if 'messflaeche' in F else 'gerade'} Zeilen {i0}..{i1} Versatz {vs}: gleich ({[int(x.sum()) if x is not None else None for x in neu]} Stoerzellen)")
pruef(len(getattr(LB, "_PUNKTE", {})) == 1, "Cache haelt nur die letzte Wand")
LB.PUNKTE_CACHE = True; __import__("shutil").rmtree(d, ignore_errors=True)
print("ERGEBNIS:", "BESTANDEN" if not F_ else f"{len(F_)} FEHLER")
sys.exit(1 if F_ else 0)
