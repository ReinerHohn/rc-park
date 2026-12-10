#!/usr/bin/env python3
"""test_karten_cache.py - Bildlese-Cache je Prozess (10.12.2026, M2 Laufzeit bauplan_ebenen: 1329 Kartenlesungen fuer 499 Karten).
Pruefungen: 1 aus (Standard) = cv2.imread, nichts gespeichert; 2 an: zweites Lesen = Treffer, BITGLEICH, Rueckgabe ist eine Kopie (Aendern stoert den Cache nicht);
3 neu geschriebene Datei (mtime/Groesse) wird neu gelesen; 4 Obergrenze haelt (LRU), groesse_mb(0) leert; 5 Nutzer: stoer_sicht.roh_maske und
ebenen_bauplan.foto_uebereinstimmung lesen ueber den Cache (Laufzeit: Zaehler steigen), Ergebnis gleich mit Cache aus/an; fehlende Datei -> None.
Exit 0 = bestanden, 1 = Fehler. CPU, < 5 s."""
import os, sys, time
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import numpy as np, cv2
from pfade import temp_ordner
fehler = []
def pruef(b, t):
    print(("ok    " if b else "FEHLER ") + t, flush=True)
    if not b: fehler.append(t)


try: import karten_cache as KC
except ImportError: pruef(False, "tools/karten_cache.py fehlt"); print(f"ERGEBNIS: {len(fehler)} FEHLER"); sys.exit(1)
T = temp_ordner("test_karten_cache_"); rg = np.random.default_rng(3)
P = []
for i in range(4):
    p = os.path.join(T, f"k{i}.png"); cv2.imwrite(p, (rg.random((400, 300)) * 255).astype(np.uint8)); P.append(p)
KC.groesse_mb(0); a = KC.lesen(P[0], 0); pruef(np.array_equal(a, cv2.imread(P[0], 0)) and KC.stand()["eintraege"] == 0, "1. aus: wie cv2.imread, nichts gespeichert")
KC.groesse_mb(1); z0 = dict(KC.stand()); a1 = KC.lesen(P[0], 0); a2 = KC.lesen(P[0], 0); s = KC.stand()
pruef(s["treffer"] - z0["treffer"] == 1 and s["gelesen"] - z0["gelesen"] == 1 and np.array_equal(a1, a2) and np.array_equal(a2, cv2.imread(P[0], 0)), f"2. an: zweites Lesen = Treffer, bitgleich ({s})")
a2[:] = 7; pruef(np.array_equal(KC.lesen(P[0], 0), cv2.imread(P[0], 0)), "2. Rueckgabe ist Kopie (Aendern stoert den Cache nicht)")
time.sleep(0.01); b = (rg.random((400, 300)) * 255).astype(np.uint8); cv2.imwrite(P[0], b); pruef(np.array_equal(KC.lesen(P[0], 0), b), "3. neu geschriebene Datei wird neu gelesen")
for p in P: KC.lesen(p, 0)
pruef(KC.stand()["mb"] <= 1.0 and KC.stand()["eintraege"] <= 8, f"4. Obergrenze 1 MB haelt ({KC.stand()})")
KC.groesse_mb(0); pruef(KC.stand()["eintraege"] == 0 and KC.lesen(os.path.join(T, "fehlt.png"), 0) is None, "4. groesse_mb(0) leert; fehlende Datei -> None")
import stoer_sicht as SS, ebenen_bauplan as EB
M = os.path.join(T, "roh"); os.makedirs(M); m = np.full((200, 150), 255, np.uint8); m[50:80, 20:60] = 0; cv2.imwrite(os.path.join(M, "k1.png"), m)
r_aus = SS.roh_maske(M, "k1.jpg", (400, 300)); K = {"k1.jpg": dict(Rn=np.eye(3).tolist(), tn=[0, 0, 0], f=300.0, cx=150, cy=200, W=300, params=[300, 150, 200, 0.0])}
Pw = np.c_[rg.uniform(-1, 1, (500, 2)), np.full(500, 3.0)]; u_aus = EB.foto_uebereinstimmung(K, Pw, T)
KC.groesse_mb(50); z = dict(KC.stand()); r_an = [SS.roh_maske(M, "k1.jpg", (400, 300)) for _ in range(2)]; u_an = [EB.foto_uebereinstimmung(K, Pw, T) for _ in range(2)]; s = KC.stand()
pruef(all(np.array_equal(r_aus, r) for r in r_an) and u_an[0] == u_aus == u_an[1], f"5. roh_maske / foto_uebereinstimmung mit Cache gleich ({u_aus})")
pruef(s["treffer"] - z["treffer"] >= 2 and s["gelesen"] - z["gelesen"] == 2, f"5. Nutzer lesen ueber den Cache: je Datei 1 x gelesen, Rest Treffer ({s})")
KC.groesse_mb(0)
print(f"ERGEBNIS: {len(fehler)} FEHLER" if fehler else "ERGEBNIS: alles bestanden"); sys.exit(1 if fehler else 0)
