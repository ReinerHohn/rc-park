#!/usr/bin/env python3
"""test_ebenen_karten_cache.py - ebenen_bauplan.foto_uebereinstimmung merkt die dilatierte Treffermaske je Stabilkarte (07.12.2026, Laufzeit: Profil bauplan_ebenen
Stand 20261207_103053 1232 imread = 17,8 s, dieselben Karten je Zone/Durchgang neu gelesen). Prueft BITGLEICH zum alten Weg (RCPARK_EBENEN_KARTEN_CACHE=0):
gleiche Anteile und Dichten bei Wiederholung, neu geschriebene Karte (anderer Inhalt) wird neu gelesen, fehlende Karte bleibt aussen vor, Cache wird genutzt.
CPU, < 3 s. Aufruf: tools/py tools/test_ebenen_karten_cache.py   rc 0 = gleich."""
import os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, cv2
import ebenen_bauplan as EB

F = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text, flush=True)
    if not ok: F.append(text)

pruef(hasattr(EB, "KARTEN_CACHE"), "Schalter KARTEN_CACHE vorhanden (alter Stand: fehlt)")
rng = np.random.default_rng(7); d = tempfile.mkdtemp(prefix="ebkc_")
K = {}
for i in range(5):
    H, W = 300 + 7 * i, 401 + 3 * i
    cv2.imwrite(os.path.join(d, f"f{i}.png"), (rng.random((H, W)) * 255).astype(np.uint8))
    K[f"f{i}.jpg"] = dict(W=W * 2, H=H * 2, f=500.0, cx=W, cy=H, Rn=np.eye(3).tolist(), tn=[0.0, 0.0, 0.0], params=[0, 0, 0, -0.05 * i])
K["fehlt.jpg"] = dict(K["f0.jpg"])
P = np.c_[rng.uniform(-3, 3, 3000), rng.uniform(-2, 2, 3000), rng.uniform(4, 9, 3000)]
HK = np.array([f"f{i % 5}.jpg" for i in range(3000)])

def lauf(cache, **kw):
    EB.KARTEN_CACHE = cache; dz = {}; r = EB.foto_uebereinstimmung(K, P, d, dichte=dz, **kw); return r, dz

for kw in (dict(), dict(herkunft=HK), dict(hit=0.7)):
    a = lauf(False, **kw); b = lauf(True, **kw); c = lauf(True, **kw)
    pruef(a == b == c and "fehlt.jpg" not in a[0], f"{kw.keys() and list(kw)[0] or 'standard'}: gleich alt/neu/wiederholt ({len(a[0])} Fotos)")
n = len(getattr(EB, "_KARTEN", {}))
pruef(n == 10, f"Cache haelt 10 Eintraege (2 hit-Werte x 5 Karten): {n}")
time.sleep(0.01); cv2.imwrite(os.path.join(d, "f2.png"), np.zeros((307, 407), np.uint8))   # Karte neu geschrieben (anderer Inhalt)
a = lauf(False); b = lauf(True)
pruef(a == b and a[1]["f2.jpg"] == 0.0, f"neu geschriebene Karte neu gelesen (Dichte f2 {b[1].get('f2.jpg')})")
EB.KARTEN_CACHE = True; __import__("shutil").rmtree(d, ignore_errors=True)
print("ERGEBNIS:", "BESTANDEN" if not F else f"{len(F)} FEHLER")
sys.exit(1 if F else 0)
