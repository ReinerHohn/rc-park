#!/usr/bin/env python3
"""test_rahmen_fest.py - MESSRAHMEN HAENGT NICHT AM MESSERGEBNIS: Rahmen-Stempel der K-Dateien und Fotowahl unabhaengig vom gerade gebauten STL (29.11.2026, synthetisch, CPU, < 10 s).
Verwandt/Vorlaeufer: tools/test_kamera_rahmen.py (Stempel/Umrechnung), tools/kamera_rahmen.py:verschiebung, tools/kameras_aus_buendel.py, tools/fassaden_kette.py:fotos_fuer_wand.
ANLASS (B1 LOGBUCH_KETTE_LAUFZEIT_2026-11-29): kameras_aus_buendel nahm T_ = -Unterkante des vorhandenen STL (Bau des Vorlaufs) -> Stempel kippte 14/14 Laeufe
e705380bde46 (z 0,028) / 015c3015c572 (z 0,039), Punktzahl w00 1552xxx/1524xxx, Fotowahl konnte kippen.
  1. ROTE PROBE: zwei Bauten mit 1 cm anderer Unterkante (zentrierung achse) -> kameras_aus_buendel schreibt GLEICHEN Stempel, gleiche K-Kameras.
  2. fotos_fuer_wand: gleiche Wahl UND gleiche Punktzahlen fuer beide Bauten; Kameras im Werkzeugrahmen mit T_ != 0 ergeben dieselbe Wahl wie im Modellrahmen.
  3. zentrierung huelle: T_ weiter aus dem STL (Quelle 'stl', unveraendert).
  4. Waechter stempel_wechsel: gleicher Stempel -> keine Zeile; anderer -> Zeile 'RAHMEN-STEMPEL GEWECHSELT'; ohne Vorlauf -> keine Zeile.
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_rahmen_fest.py
"""
import os, sys, json, shutil, subprocess, glob
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import numpy as np
import kamera_rahmen as KR
from pfade import temp_ordner

FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)


def stl_schreiben(p, z_unten_m, massstab=87):
    f = 1000.0 / massstab; V = [(-5, -1, z_unten_m), (5, -1, z_unten_m), (5, 1, 8.0), (-5, 1, 8.0)]
    tri = [(V[0], V[1], V[2]), (V[0], V[2], V[3])]
    with open(p, "w") as o:
        o.write("solid t\n")
        for t in tri: o.write("facet normal 0 0 0\nouter loop\n" + "".join(f"vertex {x * f} {y * f} {z * f}\n" for x, y, z in t) + "endloop\nendfacet\n")
        o.write("endsolid t\n")


def kamera(C, gier_grad):
    g = np.radians(gier_grad); vor = np.array([np.sin(g), np.cos(g), 0.0]); rechts = np.array([np.cos(g), -np.sin(g), 0.0]); unten = np.array([0, 0, -1.0])
    R = np.array([rechts, unten, vor]); t = -R @ np.asarray(C, float)
    return dict(R=R.tolist(), t=t.tolist(), f_px_original=400.0, cx=200.0, cy=150.0, bild_b=400, bild_h=300, k=[0.0])


td = temp_ordner("test_rahmen_fest_")
R0 = os.path.join(td, "repo"); OD = os.path.join(R0, "modelle", "rf_obj"); MP = os.path.join(OD, "messprotokoll"); FO = os.path.join(R0, "fotos")
for d_ in (MP, FO, os.path.join(R0, "modelle", "stl")): os.makedirs(d_)
from PIL import Image
KAM = {"f1": kamera((0, -20, 2), 0), "f2": kamera((3, -18, 2.5), -8), "f3": kamera((-4, -22, 1.8), 10), "f4": kamera((1, -30, 3), 2)}
for n in KAM: Image.new("RGB", (400, 300)).save(os.path.join(FO, n + ".jpg"))
A = dict(verfahren="test", sparse=None, transformation=dict(s=1.0, rvec=[0, 0, 0], t=[0, 0, 0]), kameras=KAM)
AP = os.path.join(MP, "SFM-AUSRICHTUNG-rf_obj.json"); json.dump(A, open(AP, "w"))
OJ = os.path.join(OD, "objekt.json"); STL = os.path.join(R0, "modelle", "stl", "rf_obj_1-87.stl")
PY = sys.executable


def bau(z_unten, zentrierung="achse"):
    """Ein 'Bau' = STL mit Unterkante z_unten; dann fototor_kameras wie in der Kette. -> (stempel_id, T_, K-Kameras {name: kamera})."""
    json.dump(dict(name="rf_obj", stl="modelle/stl/rf_obj_1-87.stl", stl_massstab=87, zentrierung=zentrierung, fotos_dir="fotos"), open(OJ, "w"))
    stl_schreiben(STL, z_unten)
    r = subprocess.run([PY, "-W", "ignore", "-I", os.path.join(HIER, "kameras_aus_buendel.py"), OJ, "--ausrichtung", AP, "--fotos", FO], capture_output=True, text=True, cwd=R0)
    if r.returncode != 0: print(r.stdout[-800:], r.stderr[-800:])
    st = KR.aktuell(MP) or {}
    K = {os.path.basename(p)[2:-5]: json.load(open(p))["kamera"] for p in glob.glob(os.path.join(MP, "K-*.json"))}
    return st.get("id"), st.get("T_"), K, r.stdout


import fassaden_kette as FK
WAND = dict(a=[-5, 0], b=[5, 0], n=np.array([0.0, -1.0]), z0=0.0, z1=8.0)
wahl = lambda: FK.fotos_fuer_wand(OD, WAND["a"], WAND["b"], WAND["n"], WAND["z0"], WAND["z1"], k=3)

# 1. zwei Bauten, 1 cm andere Unterkante
id1, T1, K1, out1 = bau(-0.028); w1 = wahl()
id2, T2, K2, out2 = bau(-0.038); w2 = wahl()
pruef(id1 is not None and id1 == id2, f"1. ROTE PROBE gleicher Rahmen-Stempel trotz 1 cm anderer STL-Unterkante: {id1} / {id2} (T_ {T1} / {T2})")
dk = max(float(np.max(np.abs(np.array(K1[n]["t"]) - np.array(K2[n]["t"])))) for n in K1) if K1 and set(K1) == set(K2) else None
pruef(len(K1) == 4 and dk is not None and dk < 1e-9, f"1. K-Kameras beider Bauten gleich (max |dt| {dk})")
# 2. Fotowahl
pruef(w1[0] == w2[0] and len(w1[0]) == 3, f"2. gleiche Fotowahl {w1[0]} / {w2[0]}")
pruef([round(e[0], 9) for e in w1[1]] == [round(e[0], 9) for e in w2[1]], "2. gleiche Punktzahlen der Fotowahl")
# Werkzeugrahmen mit T_ != 0: K-Dateien kuenstlich um T_ verschoben (wie der alte Rahmen) -> fotos_fuer_wand rechnet zurueck, gleiche Wahl/Punktzahl
for p in glob.glob(os.path.join(MP, "K-*.json")):
    d = json.load(open(p)); k = d["kamera"]; Rm = np.array(KAM[os.path.basename(p)[2:-5]]["R"]); T_ = np.array([0.0, 0.0, 0.039])
    k["t"] = (np.array(k["t"]) - Rm @ T_).tolist(); k["rahmen_verschiebung"] = T_.tolist(); json.dump(d, open(p, "w"))
w3 = wahl()
pruef(w3[0] == w1[0] and [round(e[0], 6) for e in w3[1]] == [round(e[0], 6) for e in w1[1]], f"2. Kamera im Werkzeugrahmen T_ z 0,039: Wahl {w3[0]} = Modellrahmen (Wandpunkte umgerechnet)")
# 3. huelle unveraendert
T_h, q_h = KR.verschiebung(dict(zentrierung="huelle"), np.array([[0, 0, -0.03], [2, 4, 8.0]]))
pruef(q_h == "stl" and np.allclose(T_h, [-1, -2, 0.03]), f"3. zentrierung huelle: T_ aus dem STL {T_h.tolist()} ({q_h})")
T_a, q_a = KR.verschiebung(dict(zentrierung="achse"), np.array([[0, 0, -0.03], [2, 4, 8.0]]))
pruef(q_a == "fest_ausrichtung" and np.allclose(T_a, 0), f"3. zentrierung achse: T_ fest {T_a.tolist()} ({q_a})")
# 4. Waechter
S = [dict(stufe="LAUF_START"), dict(stufe="rahmen_stempel", ok=True, rahmen="aaa"), dict(stufe="x")]
pruef(KR.stempel_wechsel(S, "aaa") == ("aaa", None), "4. gleicher Stempel wie Vorlauf -> keine Zeile")
v_, z_ = KR.stempel_wechsel(S, "bbb")
pruef(v_ == "aaa" and z_ and z_.startswith("RAHMEN-STEMPEL GEWECHSELT aaa -> bbb"), f"4. Wechsel -> laute Zeile ({(z_ or '')[:50]})")
pruef(KR.stempel_wechsel([dict(stufe="x")], "bbb") == (None, None), "4. ohne Vorlauf -> keine Zeile")

print(f"test_rahmen_fest: {'ALLES OK' if not FEHLER else str(len(FEHLER)) + ' FEHLER'}")
shutil.rmtree(td, ignore_errors=True)
sys.exit(1 if FEHLER else 0)
