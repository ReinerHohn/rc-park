#!/usr/bin/env python3
"""test_klassen_cache.py - ortsteine.klassen mit Plattencache (05.12.2026, LZ1: schlitze/ortsteine rechnen dieselben Orthos doppelt): Treffer bitgleich zum frischen Rechnen,
verschiedene Pixel/Form -> verschiedener Eintrag, kaputter Eintrag wird ersetzt, Schalter 0, Ordner nicht anlegbar -> laute Warnung + gleiches Ergebnis, Aufraeumen. < 10 s. rc 0 = gruen."""
import os, sys, tempfile, io, contextlib, shutil
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
tmp = tempfile.mkdtemp(prefix="klcache_", dir="/media/oem/rcdaten/tmp" if os.path.isdir("/media/oem/rcdaten/tmp") else None)
os.environ["RCPARK_KLASSEN_CACHE_DIR"] = tmp
import ortsteine as O
F = []
def pruef(ok, was):
    print(("ok   " if ok else "ROT  ") + was)
    if not ok: F.append(was)
r = np.random.default_rng(3); a = np.zeros((300, 400, 3), np.uint8); a[:, :200] = [150, 90, 70]; a[:, 200:] = [200, 200, 200]; a = np.clip(a.astype(int) + r.integers(-12, 12, a.shape), 0, 255).astype(np.uint8)
O._KL_AN = False; ref = O.klassen(a); O._KL_AN = True
k1 = O.klassen(a); pruef(np.array_equal(k1, ref) and k1.dtype == np.uint8 and O._KL["fehlt"] == 1 and len(os.listdir(tmp)) == 1, f"erster Aufruf rechnet + legt Eintrag an, Ergebnis == ohne Cache ({O._KL})")
k2 = O.klassen(a); pruef(np.array_equal(k2, ref) and k2.dtype == np.uint8 and O._KL["treffer"] == 1 and k2.flags.writeable, "zweiter Aufruf = Treffer, bitgleich, beschreibbar")
b = a.copy(); b[0, 0] = [1, 2, 3]; O.klassen(b); O.klassen(a[:, :399].copy()); pruef(len(os.listdir(tmp)) == 3, "anderes Pixel / andere Form = eigener Eintrag")
f = [os.path.join(tmp, x) for x in os.listdir(tmp) if x.startswith(O._kl_pfad(a).split("/")[-1][:20])][0]; open(f, "wb").write(b"kaputt"); k3 = O.klassen(a); pruef(np.array_equal(k3, ref), "kaputter Eintrag -> neu gerechnet, Ergebnis gleich")
k4 = O.klassen(a); pruef(np.array_equal(k4, ref) and O._KL["treffer"] == 2, "Eintrag danach repariert (Treffer)")
O._KL_AN = False; n0 = len(os.listdir(tmp)); O.klassen(r.integers(0, 255, (50, 50, 3), dtype=np.uint8)); pruef(len(os.listdir(tmp)) == n0, "Schalter 0: kein Cache"); O._KL_AN = True
O._KL["dir"] = None; os.environ["RCPARK_KLASSEN_CACHE_DIR"] = "/proc/nicht_anlegbar/x"; o = io.StringIO()
with contextlib.redirect_stdout(o): k5 = O.klassen(a)
pruef(np.array_equal(k5, ref) and "WARNUNG ortsteine: Klassen-Cache-Ordner" in o.getvalue(), "Ordner nicht anlegbar: laute Warnung, gleiches Ergebnis")
O._KL["dir"] = tmp; O._kl_aufraeumen(tmp, max_gb=0.0000001); pruef(len(os.listdir(tmp)) <= 1, "Aufraeumen entfernt Aelteste")
shutil.rmtree(tmp, ignore_errors=True); print("ALLES GRUEN" if not F else f"{len(F)} ROT"); sys.exit(1 if F else 0)
