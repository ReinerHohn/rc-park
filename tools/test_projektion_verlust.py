#!/usr/bin/env python3
"""test_projektion_verlust.py - synthetisch, ohne GPU, < 10 s. T1: Protokoll aendert Ergebnis nicht (rel byte-identisch mit/ohne), T2: JSON enthaelt Trend, Klemmanteil, Betrag; Format; Lesewerkzeug.

Verwandt: tools/projektion_verlust.py, tools/projektion_verlust_lesen.py, tools/relief_einsatz.py, tools/fassaden_kette.py, Doku/projekt/pipeline/projektion_verlust_1214/README.md
"""
import os, sys, json, subprocess, hashlib, numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
fehler = []
def pruef(b, m):
    if not b: fehler.append(m); print("FEHLER", m)

import pfade
td = pfade.temp_ordner('projverlust_')
# Wand y=0 (Normale -y... aussen bei y=-1), geneigte Ebene (5 cm/m in u) + Beule 30 cm (ueber Klemme 0,15) + Vertiefung -20 cm
g = np.arange(0, 4.001, 0.05); V = []; F = []
def punkt(u, z):
    d = 0.05 * u + (0.30 if 1.0 < u < 1.4 and 1.0 < z < 1.4 else 0.0) - (0.20 if 2.5 < u < 2.9 and 2.0 < z < 2.4 else 0.0)
    return [u, -d, z]       # aussen = -y: dd = Abstand vor der Wand
for u in g[:-1]:
    for z in g[:-1]:
        i = len(V); V += [punkt(u, z), punkt(u + .05, z), punkt(u, z + .05), punkt(u + .05, z + .05)]; F += [[i, i + 1, i + 2], [i + 1, i + 3, i + 2]]
netz = os.path.join(td, "netz.npz"); np.savez(netz, V=np.array(V), F=np.array(F))
def lauf(name, ohne):
    aus = os.path.join(td, name + ".npz"); env = dict(os.environ); env.pop("RCPARK_OHNE_PROJEKTION_VERLUST", None)
    if ohne: env["RCPARK_OHNE_PROJEKTION_VERLUST"] = "1"
    r = subprocess.run([sys.executable, "-I", os.path.join(HIER, "relief_einsatz.py"), netz, aus, "--ecke_a", "0", "0", "--ecke_b", "4", "0", "--aussen", "2", "-5", "--feld", "0", "4", "0", "4", "--px", "0.05"],
                       capture_output=True, text=True, env=env, cwd=td)
    return aus, r
a_mit, r1 = lauf("mit", False); a_ohne, r2 = lauf("ohne", True)
pruef(r1.returncode == 0 and r2.returncode == 0, f"relief_einsatz rc {r1.returncode}/{r2.returncode}: {r1.stderr[-200:]}")
if r1.returncode == 0 and r2.returncode == 0:
    A = np.load(a_mit); B = np.load(a_ohne)
    pruef(set(A.files) == set(B.files), "npz-Schluessel unterschiedlich")
    pruef(all(np.array_equal(A[k], B[k]) for k in B.files), "T1 relief_einsatz: Ergebnis nicht identisch")
    pruef(np.asarray(A["rel"]).tobytes() == np.asarray(B["rel"]).tobytes(), "T1 rel nicht byte-identisch")
    pj = os.path.join(td, "mit_projektion_verlust_relief_einsatz.json")
    pruef(os.path.exists(pj), "T2 JSON relief_einsatz fehlt")
    pruef(not os.path.exists(os.path.join(td, "ohne_projektion_verlust_relief_einsatz.json")), "Schalter aus schreibt trotzdem")
    pruef("PROJEKTIONSVERLUST relief_einsatz wand=mit trend_cm_je_m=" in r1.stdout and "klemm_anteil=" in r1.stdout, "T2 Logzeile fehlt: " + r1.stdout[-200:])
    pruef("PROJEKTIONSVERLUST" not in r2.stdout, "Logzeile trotz Schalter")
    if os.path.exists(pj):
        d = json.load(open(pj))
        for k in ("wand", "stufe", "trend_cm_je_m", "trend_hub_m", "offset_m", "klemm_anteil", "klemm_zellen", "klemm_summe_m", "klemm_max_m", "verlust_m"): pruef(k in d, f"T2 Feld {k} fehlt")
        pruef(abs(d.get("trend_cm_je_m", [0, 0])[0] - 5.0) < 1.0, f"T2 Trend u ~5 cm/m erwartet: {d.get('trend_cm_je_m')}")
        pruef(d.get("klemm_zellen", 0) > 0 and 0 < d.get("klemm_anteil", 0) < 0.2 and d.get("klemm_max_m", 0) > 0.05, f"T2 Klemmung der 30-cm-Beule nicht erfasst: {d}")
    # relief_roh auf r0 = mit
    import fassaden_kette as FK
    ro = os.path.join(td, "roh_a.npz"); rn = os.path.join(td, "roh_b.npz")
    os.environ["RCPARK_OHNE_PROJEKTION_VERLUST"] = "1"; FK.relief_roh(a_mit, rn, 0.05)
    del os.environ["RCPARK_OHNE_PROJEKTION_VERLUST"]; FK.relief_roh(a_mit, ro, 0.05)
    X = np.load(ro); Y = np.load(rn)
    pruef(X["rel"].tobytes() == Y["rel"].tobytes() and all(np.array_equal(X[k], Y[k]) for k in Y.files), "T1 relief_roh: Ergebnis nicht identisch")
    pr = os.path.join(td, "roh_a_projektion_verlust_relief_roh.json")
    pruef(os.path.exists(pr) and "vorstand_m" in json.load(open(pr)), "T2 JSON relief_roh fehlt/ohne vorstand")
    # Lesewerkzeug
    r = subprocess.run([sys.executable, "-I", os.path.join(HIER, "projektion_verlust_lesen.py"), td, "--schwelle", "0.05"], capture_output=True, text=True)
    pruef(r.returncode == 0 and "relief_einsatz" in r.stdout and "WARN" in r.stdout, f"Lesewerkzeug: rc {r.returncode} {r.stdout[-300:]} {r.stderr[-200:]}")
print("test_projektion_verlust:", "FEHLER" if fehler else "OK"); sys.exit(1 if fehler else 0)
