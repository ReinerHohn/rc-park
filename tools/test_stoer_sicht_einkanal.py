#!/usr/bin/env python3
"""test_stoer_sicht_einkanal.py - stoer_sicht.maske_entzerren entzerrt die Stoermaske einkanalig (07.12.2026; vorher GRAY2BGR + undistort von 3 gleichen
Kanaelen, Kanal 0 genutzt; Profil endmodell_tor Stand 20261207_103053: undistort 16,5 s, davon maske_entzerren 5,7 s). Prueft BITGLEICH zum alten Weg
(RCPARK_STOERMASKE_EINKANAL=0) fuer k1 +-, ungerade Groessen, k1 = 0 / fehlend (unveraendert), und dass der neue Weg einkanalig rechnet. CPU, < 3 s.
Aufruf: tools/py tools/test_stoer_sicht_einkanal.py   rc 0 = gleich."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, cv2
import stoer_sicht as SS

F = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text, flush=True)
    if not ok: F.append(text)

rng = np.random.default_rng(4)
pruef(hasattr(SS, "EINKANAL"), "Schalter EINKANAL vorhanden (alter Stand: fehlt)")
for (H, W, kk) in ((3000, 4000, dict(f_px=3000.0, cx=2003.3, cy=1498.2, k1=-0.08)), (2999, 4001, dict(f_px=2800.0, k1=0.11)),
                   (1080, 1920, dict(f_px=1500.0, cx=950.0, cy=545.0, k1=-0.2)), (600, 800, dict(f_px=900.0, k1=0.0)), (600, 800, dict(f_px=900.0)), (600, 800, {})):
    roh = cv2.resize((rng.random((H // 13 + 1, W // 13 + 1)) < 0.4).astype(np.uint8), (W, H), interpolation=cv2.INTER_NEAREST).astype(bool)
    SS.EINKANAL = False; a = SS.maske_entzerren(roh, kk)
    kan = []; u0 = cv2.undistort
    cv2.undistort = lambda im, *x, **y: (kan.append(im.ndim), u0(im, *x, **y))[1]
    try: SS.EINKANAL = True; b = SS.maske_entzerren(roh, kk)
    finally: cv2.undistort = u0
    pruef(a.dtype == b.dtype == bool and np.array_equal(a, b) and kan in ([], [2]), f"{H} x {W} k1 {kk.get('k1')}: gleich ({int(a.sum())} Stoerpixel), undistort-Aufrufe ndim {kan}")
SS.EINKANAL = True
print("ERGEBNIS:", "BESTANDEN" if not F else f"{len(F)} FEHLER")
sys.exit(1 if F else 0)
