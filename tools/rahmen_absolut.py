#!/usr/bin/env python3
"""rahmen_absolut.py - KAMERARAHMEN -> ABSOLUT fuer Tore, die Kamerarahmen-Masse gegen absolute Quellen halten (DOM1-Laser, DGM1, LoD2). Befund TOR80, 04.12.2026.
WARUM: die Geometrie der Kette bleibt im Kamerarahmen (Foto-Messungen); der Rahmen ist um 1/k zu gross (Entscheidung 30.11.2026, tools/entscheidungen.json
'massstab': k = Norm/gemessen, Schild 0,9697 + Laser 0,9692 unabhaengig). dach_punkte.laser_tor verglich ohne k: Lauf 1204g Median +1,246 m (rot), mit k ~0 ->
das Punktedach wurde nie gewaehlt. Ein Vergleich Kamerarahmen gegen Absolutquelle MUSS hier durch.
  bezug(audit, wer, k=None)        -> dict(k, k_quelle, boden_m, boden_quelle): k NUR aus dem Register (entscheidungen.massstab_pruefen; anderes k = Abbruch),
                                      Bodenbezug = audit/boden_dgm1.json versatz_m (Strassenboden des Rahmens minus DGM1), sonst 0 als sichtbare ANNAHME.
  hoehe_absolut(z, B)              -> k x (z - boden_m): Hoehe ueber dem wahren Boden = z ueber rahmen.gelaende wie DOM1/DGM1 (k wirkt auf die Hoehe UEBER DEM BODEN).
  punkte_absolut(P, B, mitte)      -> Punkte (x, y, z): Grundriss um 'mitte' (Objektachse, an der der Rahmen georeferenziert ist) x k, Hoehe wie hoehe_absolut.
Der Bodenbezug-Hinweis (Kopf tools/hoehe_gegen_dom1.py, 21.11.: +1,62 m sah aus wie Massstab, war zu breites Wolkenprofil): k ist ENTSCHIEDEN; was nach k bleibt,
ist Form oder Lage und wird vom jeweiligen Tor als Rest gemeldet, nie mit einem anderen k weggerechnet.
Test: tools/test_rahmen_absolut.py. Verwandt: tools/entscheidungen.py, tools/massstab_schild_tor.py (d_k), tools/turm_vektor.massstab_probe, tools/boden_dgm1.py.
"""
import os, sys, json, math
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import entscheidungen as E


def bezug(audit=None, wer="?", k=None):
    """Rahmenbezug: k aus dem Register (oder ein gegebenes k, das gegen das Register geprueft wird) + Bodenversatz aus audit/boden_dgm1.json."""
    M = E.laden()["massstab"]
    k = E.massstab_pruefen(M["k"] if k is None else k, f"rahmen_absolut.bezug ({wer})")
    B = dict(k=k, k_quelle=f"tools/entscheidungen.json massstab ({M['datum']}, {M['entschieden_von']})", boden_m=0.0,
             boden_quelle="ANNAHME: Rahmenboden = rahmen.gelaende (audit/boden_dgm1.json fehlt)")
    p = os.path.join(audit, "boden_dgm1.json") if audit else None
    if p and os.path.exists(p):
        try: v = json.load(open(p)).get("versatz_m")
        except Exception as e: v = None; B["boden_quelle"] = f"ANNAHME: Rahmenboden = rahmen.gelaende ({p} unlesbar: {e})"
        if v is not None and math.isfinite(float(v)):
            B.update(boden_m=float(v), boden_quelle=f"boden_dgm1 versatz_m {float(v):+.3f} ({p})")
        elif v is None and "unlesbar" not in B["boden_quelle"]:
            B["boden_quelle"] = f"ANNAHME: Rahmenboden = rahmen.gelaende ({p} ohne versatz_m)"
    return B


def hoehe_absolut(z, B):
    """Kamerarahmen-Hoehe (ueber rahmen.gelaende) -> absolute Hoehe ueber rahmen.gelaende: k x (Hoehe ueber dem Rahmenboden)."""
    z = np.asarray(z, float); r = B["k"] * (z - B["boden_m"])
    return float(r) if r.ndim == 0 else r


def punkte_absolut(P, B, mitte):
    """Punkte (N x 3) im Kamerarahmen -> absolut: xy um mitte x k, z per hoehe_absolut. Verschachtelte Listen (Ringe) bleiben verschachtelt."""
    A = np.asarray(P, float); m = np.asarray(mitte, float)[:2]; aus = A.copy()
    aus[..., :2] = m + B["k"] * (A[..., :2] - m); aus[..., 2] = hoehe_absolut(A[..., 2], B)
    return aus
