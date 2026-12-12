#!/usr/bin/env python3
"""test_durchfahrt_decke_dicht.py - Deckenhoehe der Durchfahrt aus dem DICHTEN Haufen der Fotomessung, nicht aus dem Median des Rauschens (BL15, 12.12.2026).

Anlass: Kurzkette kurz_20261211_120500, Schwabentor f00: die Rohmessung (audit/durchfahrt_innen_f00_roh.npy) hat die Balkendecke klar bei z 6,8 (Tiefe 0-2 m,
Spitze im Histogramm), dahinter nur breites Rauschen (z 3,8-9,6, Zellen einzeln gestreut). form_urteil nahm den MEDIAN ALLER Zellen 'ueber dem Bogen' ab
der ersten flachen Zeile -> decke 8,012 m (1,2 m zu hoch, Kasten bis in die Hohlschale). Synthetisch ohne Dateien, < 5 s.
  A Decke 6,8 in Tiefe 0-2 m dicht, tiefer Rauschen -> decke 6,8 +- 0,15, stirn_vorn nahe der ersten Zeile.
  B Nur Rauschen (keine Decke) -> keine flache Decke erfunden (ok False oder nicht 'flach').
  C Sauber flache Decke ueber die ganze Tiefe (wie bisher) -> unveraendert Decke +- 0,05.
Aufruf: tools/py tools/test_durchfahrt_decke_dicht.py   rc 0 = gruen."""
import sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import durchfahrt_innen_fotos as DI

F = []
def pruef(ok, text):
    print(("  ok    " if ok else "  FEHLER ") + text)
    if not ok: F.append(text)

X = dict(form="spitz", u=0.0, breite=4.6, kaempfer=3.9, scheitel=6.5)
rng = np.random.default_rng(5)

def szene(dicht_bis, decke=6.8, rausch=0.3):
    us = np.arange(-2.0, 2.0 + 1e-9, DI.ZELLE_M); ws = np.arange(0.05, 9.0, DI.ZELLE_M)
    z = np.full((len(us), len(ws)), DI.UEBER_M * 0 + 3.9); ok = np.zeros(z.shape, bool)
    for j, w in enumerate(ws):
        if w <= dicht_bis:
            m = rng.uniform(size=len(us)) < 0.8; z[m, j] = decke + rng.normal(0, 0.05, m.sum()); ok[m, j] = True
        else:
            m = rng.uniform(size=len(us)) < rausch; z[m, j] = rng.uniform(5.2, 9.4, m.sum()); ok[m, j] = True
    return dict(u=us, w=ws, zstern=z, sicher=ok)

S = szene(2.0, rausch=0.6)
U = DI.form_urteil(S, X)
pruef(U.get("ok") and U.get("art") == "flach" and abs(U["decke"] - 6.8) <= 0.15, f"A Decke aus dem dichten Haufen: {U.get('art')} decke {U.get('decke')} (soll 6,8 +- 0,15; alter Median ~7,5-8,0)")
pruef(U.get("ok") and U.get("stirn_vorn", 9) <= 0.6, f"A stirn_vorn nahe der ersten dichten Zeile: {U.get('stirn_vorn')}")
S = szene(-1.0, rausch=0.35)
U = DI.form_urteil(S, X)
pruef(not (U.get("ok") and U.get("art") == "flach"), f"B nur Rauschen -> keine flache Decke erfunden: {U.get('art')} {U.get('grund')} decke {U.get('decke')}")
S = szene(9.0, decke=7.2)
U = DI.form_urteil(S, X)
pruef(U.get("ok") and U.get("art") == "flach" and abs(U["decke"] - 7.2) <= 0.05, f"C saubere Decke ueber die ganze Tiefe: {U.get('decke')} (soll 7,2 +- 0,05)")
sys.exit(1 if F else 0)
