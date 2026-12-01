#!/usr/bin/env python3
"""test_flaeche_w_lokal.py - Laufzeit-Hebel 01.12.2026: bauteile.flaeche_w schneidet erst EINMAL den Stab w_innen..w_aussen aus dem Koerper und halbiert dann
nur in diesem Stueck (statt ~11 x 'ganzer Koerper ^ Stab'). Prueft: (1) GLEICHE Ergebnisse wie der alte Weg (FLAECHE_W_GANZ=1) an vielen Stellen eines
welligen Koerpers (Treffer, Loch = None, vorstehend = None), (2) der neue Weg ist auf einem grossen Koerper deutlich schneller (< 0,6 x alt).
Aufruf: ~/.venvs/rcpark/bin/python -I tools/test_flaeche_w_lokal.py  (rc 0 = gruen). Synthetisch, ca. 5 s."""
import os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import manifold3d as M
import bauteile as B


def koerper():
    k = M.Manifold.cube((10.0, 4.0, 8.0)).translate((0.0, -4.0, 0.0))            # Wand y = 0 (aussen +y), Platte 4 m tief
    for i in range(12):                                                    # Buckel vor der Wand + Loecher in die Wand
        k = k + M.Manifold.sphere(0.35 + 0.03 * i, 160).translate((0.7 + 0.75 * i, 0.0, 1.0 + 0.5 * i))
        k = k - M.Manifold.cube((0.6, 1.6, 0.6)).translate((0.5 + 0.8 * i, -1.5, 6.5 - 0.3 * i))
    k = k + M.Manifold.sphere(1.3, 200).translate((5.0, 0.0, 4.0)); k.num_tri(); return k


def proben(k, W, pts):
    return [B.flaeche_w(k, W, u, z) for u, z in pts]


def main():
    k = koerper(); W = B.Wand(np.array([0.0, 0.0]), np.array([10.0, 0.0]), aussen=np.array([0.0, 1.0]))
    rng = np.random.default_rng(3); pts = [(float(u), float(z)) for u, z in zip(rng.uniform(0.3, 9.7, 50), rng.uniform(0.3, 7.7, 50))]
    os.environ["FLAECHE_W_GANZ"] = "1"; t = time.time(); alt = proben(k, W, pts); t_alt = time.time() - t
    os.environ.pop("FLAECHE_W_GANZ"); t = time.time(); neu = proben(k, W, pts); t_neu = time.time() - t
    fehl = 0
    if alt != neu: print("FEHL: Ergebnisse weichen ab:", [(p, a, b) for p, a, b in zip(pts, alt, neu) if a != b][:5]); fehl += 1
    n_none = sum(a is None for a in alt)
    if not (0 < n_none < len(alt)): print(f"FEHL: Probe ohne Vielfalt ({n_none} None von {len(alt)})"); fehl += 1
    if not t_neu < 0.6 * t_alt: print(f"FEHL: lokaler Weg nicht schneller ({t_neu:.2f} s vs. alt {t_alt:.2f} s)"); fehl += 1
    print(f"flaeche_w: {len(pts)} Sonden, {n_none} ohne Treffer, alt {t_alt:.2f} s, neu {t_neu:.2f} s, gleich: {alt == neu}")
    return 1 if fehl else 0


if __name__ == "__main__":
    sys.exit(main())
