#!/usr/bin/env python3
"""test_fotowahl_masken_cache.py - fotowahl.masken_lader merkt jede Stoermaske gepackt (07.12.2026, Profil endmodell_tor Stand 20261207_103053: 916 PNG-
Entkodierungen = 22 s, je Zone neu gelesen). Prueft: mit Cache == ohne Cache (bool, Form, auch Groessenanpassung), jede Datei nur EINMAL gelesen,
geaenderte Datei (mtime/Groesse) wird neu gelesen, fehlende Maske / fehlende Kamera -> None, Rueckgabe ist eine eigene Kopie. CPU, < 2 s.
Aufruf: tools/py tools/test_fotowahl_masken_cache.py   rc 0 = bestanden."""
import os, sys, time, tempfile, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, cv2
import fotowahl as FW, pfade as PF

F = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text, flush=True)
    if not ok: F.append(text)

class K:
    def __init__(s, W, H): s.W, s.H = W, H

tmp = __import__("pfade").temp_ordner("fw_masken_")
alt_cache = PF.cache_ordner
try:
    PF.cache_ordner = lambda name: os.path.join(tmp, name)
    sm = os.path.join(tmp, "stoermaske", "obj", "roh"); os.makedirs(sm)
    rng = np.random.default_rng(5)
    for n, (h, w) in (("a", (300, 400)), ("b", (150, 200)), ("c", (301, 399))):
        cv2.imwrite(os.path.join(sm, n + ".png"), (rng.random((h, w)) < 0.7).astype(np.uint8) * 255)
    kams = {"a": K(400, 300), "b": K(400, 300), "c": K(399, 301), "d": K(400, 300)}            # b wird hochskaliert, d ohne Maske
    gelesen = []; im0 = cv2.imread
    cv2.imread = lambda p, *a: (gelesen.append(os.path.basename(p)), im0(p, *a))[1]
    try:
        FW.MASKEN_CACHE = False; L0 = FW.masken_lader(kams, "obj"); ohne = {n: L0(n) for n in "abcd"}
        n_ohne = len(gelesen); gelesen.clear()
        FW.MASKEN_CACHE = True; L1 = FW.masken_lader(kams, "obj")
        mit = {}
        for _ in range(5):
            for n in "abcde": mit[n] = L1(n)
        pruef(sorted(gelesen) == ["a.png", "b.png", "c.png"], f"jede Maske einmal gelesen: {sorted(gelesen)} (25 Abfragen)")
        pruef(all((ohne[n] is None) == (mit[n] is None) for n in "abcd") and mit["e"] is None and mit["d"] is None, "fehlende Maske / Kamera -> None wie vorher")
        pruef(all(np.array_equal(ohne[n], mit[n]) and mit[n].dtype == bool and mit[n].shape == ohne[n].shape for n in "abc"), "Masken gleich (bool, Form, Skalierung)")
        x = L1("a"); x[:] = True; pruef(np.array_equal(L1("a"), ohne["a"]), "Rueckgabe ist eine Kopie (Aenderung durch Aufrufer wirkt nicht zurueck)")
        time.sleep(0.01); neu = (rng.random((300, 400)) < 0.2).astype(np.uint8) * 255; cv2.imwrite(os.path.join(sm, "a.png"), neu); gelesen.clear()
        pruef(np.array_equal(L1("a"), neu == 0) and gelesen == ["a.png"], "geaenderte Datei wird neu gelesen")
    finally:
        cv2.imread = im0
finally:
    PF.cache_ordner = alt_cache; shutil.rmtree(tmp, ignore_errors=True)
print("ERGEBNIS:", "BESTANDEN" if not F else f"{len(F)} FEHLER")
sys.exit(1 if F else 0)
