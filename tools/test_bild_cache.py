#!/usr/bin/env python3
"""test_bild_cache.py - tools/bild_cache.py: Treffer bitgleich zu cv2.imread, Kopie (Veraendern schadet nicht), Datei geaendert/neu geschrieben -> frisch, LRU-Grenze,
kleine Dateien/Fehlendes ungecacht, Schalter 0 (05.12.2026). rc 0 = gruen."""
import os, sys, tempfile, time
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bild_cache as BC
F = []
def pruef(ok, was):
    print(("ok   " if ok else "ROT  ") + was)
    if not ok: F.append(was)
d = tempfile.mkdtemp(prefix="bildcache_", dir=os.environ.get("RCPARK_TMP", "/media/oem/rcdaten/tmp") if os.path.isdir("/media/oem/rcdaten/tmp") else None)
r = np.random.default_rng(1); a = r.integers(0, 255, (900, 700, 3), dtype=np.uint8); pa = os.path.join(d, "a.png"); cv2.imwrite(pa, a)
kl = r.integers(0, 255, (20, 20, 3), dtype=np.uint8); pk = os.path.join(d, "klein.png"); cv2.imwrite(pk, kl)
roh = cv2.imread(pa); grau_roh = cv2.imread(pa, cv2.IMREAD_GRAYSCALE)
BC.MB = 1200.0; pruef(BC.installieren(), "installieren"); pruef(not BC.installieren(), "idempotent")
x1 = cv2.imread(pa); x2 = cv2.imread(pa); s = BC.statistik()
pruef(np.array_equal(x1, roh) and np.array_equal(x2, roh) and s["treffer"] == 1 and s["fehlt"] == 1, f"zweites Lesen = Treffer, bitgleich ({s})")
x2[:] = 7; x3 = cv2.imread(pa); pruef(np.array_equal(x3, roh), "Veraendern der Rueckgabe beschaedigt den Cache nicht (Kopie)")
g1 = cv2.imread(pa, cv2.IMREAD_GRAYSCALE); g2 = cv2.imread(pa, cv2.IMREAD_GRAYSCALE); pruef(np.array_equal(g1, grau_roh) and np.array_equal(g2, grau_roh) and g1.ndim == 2, "flags getrennt (Grau != Farbe)")
time.sleep(0.01); b = 255 - a; cv2.imwrite(pa, b); x4 = cv2.imread(pa); pruef(np.array_equal(x4, b), "nach imwrite frisch (kein veraltetes Bild)")
b2 = a.copy(); b2[0, 0] = 1; _o = BC._ORIG["imwrite"]; _o(pa, b2); os.utime(pa, ns=(10 ** 18, 10 ** 18 + 5)); x5 = cv2.imread(pa); pruef(np.array_equal(x5, b2), "Datei von aussen geaendert (mtime) -> frisch")
n0 = BC.statistik()["treffer"]; cv2.imread(pk); cv2.imread(pk); pruef(BC.statistik()["treffer"] == n0, "kleine Datei nie gecacht"); pruef(cv2.imread(os.path.join(d, "fehlt.png")) is None, "fehlende Datei -> None, kein Absturz")
BC.deinstallieren(); BC.MB = 5.0; BC.installieren(); pa2 = []; 
for i in range(4): p = os.path.join(d, f"g{i}.png"); cv2.imwrite(p, r.integers(0, 255, (900, 700, 3), dtype=np.uint8)); pa2.append(p); cv2.imread(p)
pruef(BC.statistik()["mb"] <= 5.0 + 1e-6 and 1 <= BC.statistik()["eintraege"] < 4, f"LRU-Grenze eingehalten ({BC.statistik()})")
BC.deinstallieren(); BC.MB = 0.0; pruef(not BC.installieren() and cv2.imread(pa) is not None, "Schalter 0 = aus")
import shutil; shutil.rmtree(d, ignore_errors=True)
print("ALLES GRUEN" if not F else f"{len(F)} ROT"); sys.exit(1 if F else 0)
