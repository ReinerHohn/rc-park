#!/usr/bin/env python3
"""tausch_uhr_vektor.py - TAUSCHTEST uhren_wandbild.vektor_mass an einem synthetischen Zifferblatt mit BEKANNTEN Massen (29.11.2026, Nutzerbefund Vektor-Uhr:
Ziffern zu klein, Zeiger reichen nicht in den Ring). Nur lesen/messen - uhren_wandbild.py/uhr_variante.py werden NICHT geaendert (Uhr-Agent).
Aufbau: Ring ri..ra, 12 roemische Ziffern aus Balken (I = b, V/X = wv, Abstand s, radial r0..r1), Minutenzeiger (Breite 5 cm) bis r_zeiger, Sonne am Stundenzeiger.
Tausch: r_zeiger 0,85 ri / 1,00 ri / 1,08 ri (in den Ring) -> gemessene Reichweite; Ziffern mit/ohne Kreislinie am Ziffernrand -> gemessene Hoehe.
"""
import sys, os
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import uhren_wandbild as UW
from bauteile import ROEMISCH

px = 0.01; ra, ri = 1.40, 0.95; N = int(2 * (ra + 0.05) / px); S = 0.5 * N * px
g = (np.arange(N) + 0.5) * px - S; X, Y = np.meshgrid(g, -g); rr = np.hypot(X, Y); th = np.degrees(np.arctan2(X, Y)) % 360
B, WV, SP, R0, R1 = 0.05, 0.12, 0.04, ri + 0.07, ra - 0.07


def zifferblatt(r_zeiger, kreislinie=False):
    G = np.zeros((N, N), bool)
    for n, t in enumerate(ROEMISCH, start=1):
        d = np.radians((th - 30 * n + 180) % 360 - 180); tq = rr * np.sin(d); rq = rr * np.cos(d)
        w = [WV if c in "VX" else B for c in t]; L = sum(w) + SP * (len(w) - 1); x = -L / 2
        for wi in w:
            G |= (tq >= x) & (tq <= x + wi) & (rq >= R0) & (rq <= R1) & (np.cos(d) > 0.5); x += wi + SP
    G |= (rr <= ra) & (rr >= ra - 0.07)                                   # Randwulst
    if kreislinie: G |= (np.abs(rr - (R0 - 0.01)) <= 0.015) | (np.abs(rr - (R1 + 0.01)) <= 0.015)
    mw = np.radians(60.0); a = X * np.sin(mw) + Y * np.cos(mw); p = np.abs(X * np.cos(mw) - Y * np.sin(mw))
    G |= (a >= 0) & (a <= r_zeiger) & (p <= 0.025)                        # Minutenzeiger
    hw = np.radians(300.0); a2 = X * np.sin(hw) + Y * np.cos(hw); p2 = np.abs(X * np.cos(hw) - Y * np.sin(hw))
    G |= (a2 >= 0) & (a2 <= 0.5 * ri) & (p2 <= 0.03); G |= np.hypot(X - 0.5 * ri * np.sin(hw), Y - 0.5 * ri * np.cos(hw)) <= 0.12   # Stundenzeiger + Sonne
    G |= rr <= 0.06                                                       # Nabe
    wr, wf, ho = 0.10, 0.06, 0.07; rel = np.where(G, np.where(rr > ri, wr, wf) + ho, np.where(rr > ri, wr, wf))
    import tempfile; f = os.path.join(tempfile.mkdtemp(prefix="tausch_uhr_", dir="/media/oem/rcdaten/tmp" if os.path.isdir("/media/oem/rcdaten/tmp") else None), "zb.npz")
    np.savez(f, rel=rel, px=px, d_aussen=2 * ra, d_innen=2 * ri, w_ring=wr, w_feld=wf, hoch=ho); return f


print(f"Soll: Ziffer r0 {R0:.3f} r1 {R1:.3f} Hoehe {R1 - R0:.3f}, b {B:.3f} wv {WV:.3f} s {SP:.3f}; ri {ri:.3f}")
for rz in (0.85 * ri, 1.00 * ri, 1.08 * ri):
    V = UW.vektor_mass(zifferblatt(rz))
    print(f"  Zeiger bis {rz:.3f} m ({rz / ri:.2f} ri): gemessen minute_r {V['zeiger']['minute_r']:.3f} ({V['zeiger']['minute_r'] - rz:+.3f}),"
          f" Ziffer Hoehe {V['ziffer']['hoehe']:.3f} b {V['ziffer']['b']:.3f} wv {V['ziffer']['wv']:.3f} s {V['ziffer']['s']:.3f}")
V = UW.vektor_mass(zifferblatt(0.85 * ri, kreislinie=True))
print(f"  mit Kreislinien am Ziffernrand: Ziffer r0 {V['ziffer']['r0']:.3f} r1 {V['ziffer']['r1']:.3f} Hoehe {V['ziffer']['hoehe']:.3f} ({V['ziffer']['hoehe'] - (R1 - R0):+.3f})")
