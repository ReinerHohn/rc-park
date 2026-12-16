#!/usr/bin/env python3
"""test_quader_bossen.py - synthetisch, < 5 s (30.11.2026, Blindpruefung wand1 Befund 4: Sockel-Buckelquader als flaches, regelmaessiges 'Ziegelraster').

Ursache: quader_raster.quader_relief setzte jeden Stein auf den MEDIAN seiner Tiefe (ebene Stirnflaeche) - die im Feinrelief gemessene Woelbung der Bossen
(Sockel Schwabentor: Mitte 2-3 cm ueber dem Rand, 88-93 % der Steine) ging verloren.
Proben: (a) Feld aus gewoelbten Steinen (+3 cm Kissen, Rauschen 1 cm) -> Kissen gebaut, Mitte-Rand im Ergebnis 2-4 cm, Stein-Median unveraendert (mittelwerttreu);
ROT (b) flache Steine (nur Rauschen) -> keine Bossen-Familie, eben wie bisher; ROT (c) nur 6 Steine -> keine Formfamilie; (d) quader_relief(bossen=False) = alter Stand.
"""
import os, sys, numpy as np
from scipy import ndimage as ndi
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import quader_raster as Q
F = 0


def pruef(ok, t):
    global F; print(("  ok     " if ok else "  FEHLER ") + t); F += not ok


def feld(rng, woelb, nx=8, ny=6, px=0.02, sw=0.5, sh=0.3, fuge=0.04):
    W, Hh = int(nx * sw / px), int(ny * sh / px); lab = np.zeros((Hh, W), np.int32); t = rng.normal(0, 0.01, (Hh, W)); k = 0
    for j in range(ny):
        off = (sw / 2 if j % 2 else 0.0)
        for i in range(-1, nx):
            u0, u1 = i * sw + off + fuge / 2, (i + 1) * sw + off - fuge / 2; z0, z1 = j * sh + fuge / 2, (j + 1) * sh - fuge / 2
            a0, a1 = max(0, int(u0 / px)), min(W, int(u1 / px)); b0, b1 = int(z0 / px), int(z1 / px)
            if a1 - a0 < 4: continue
            k += 1; lab[b0:b1, a0:a1] = k; m = lab == k
            dt = ndi.distance_transform_edt(np.pad(m, 1))[1:-1, 1:-1]; r = dt[m].max()
            t[m] += woelb * np.clip(dt[m] / (0.5 * r), 0, 1)
    return t, lab, px


def mitte_rand(h, lab, px):
    d = []
    for k in range(1, lab.max() + 1):
        m = lab == k
        if m.sum() < 30: continue
        dt = ndi.distance_transform_edt(np.pad(m, 1))[1:-1, 1:-1] * px
        d.append(np.median(h[m & (dt >= 0.5 * dt.max())]) - np.median(h[m & (dt <= max(1.5 * px, 0.25 * dt.max()))]))
    return float(np.median(d))


def main():
    rng = np.random.default_rng(4)
    t, lab, px = feld(rng, 0.03)
    k, inf = Q.bossen_kissen(t, lab, px)
    pruef(k is not None and inf.get("gebaut"), f"(a) Bossen-Familie erkannt: {inf}")
    h, qi = Q.quader_relief(t, lab, px, bossen=True)        # 16.12.2026: Netz-Woelbung nur noch ausdruecklich (alter Stand, BOSSEN_NETZ=1); Standard = Fotos (stein_oberflaeche)
    mr = mitte_rand(h, lab, px); med_alt = np.asarray(ndi.median(t, lab, np.arange(1, lab.max() + 1))); med_neu = np.asarray(ndi.mean(np.where(lab > 0, h, 0), lab, np.arange(1, lab.max() + 1)))
    h0, _ = Q.quader_relief(t, lab, px, bossen=False); mr0 = mitte_rand(h0, lab, px)
    D = h - h0; ring = []; mit = []
    for k_ in range(1, lab.max() + 1):
        m = lab == k_
        if m.sum() < 30: continue
        dt = ndi.distance_transform_edt(np.pad(m, 1))[1:-1, 1:-1] * px; mit.append(np.median(D[m & (dt >= 0.5 * dt.max())])); ring.append(np.median(D[m & (dt <= 0.25 * dt.max()) & (D != 0)]))   # Rillenzellen (in beiden Staenden Rillengrund) zaehlen nicht
    zu = float(np.median(np.array(mit) - np.array(ring)))
    pruef(abs(zu - inf["woelbung_median_m"]) <= 0.006, f"(a) Kissen im Ergebnis gegen eben: Mitte - Rand {zu:+.3f} m = gemessene Woelbung {inf['woelbung_median_m']} (gleiche Zonen)")
    pruef(np.abs(np.asarray(ndi.median(np.where(lab > 0, h0, 0), lab, np.arange(1, lab.max() + 1))) - med_alt).max() < 0.03, "ROT (d) bossen=False = alter Stand (Stirnflaeche = Median)")
    tf, labf, _ = feld(rng, 0.0)
    kf, inff = Q.bossen_kissen(tf, labf, px)
    pruef(kf is None and "keine Bossen-Familie" in inff.get("grund", ""), f"ROT (b) flache Steine bleiben eben: {inff.get('grund')}")
    tk, labk, _ = feld(rng, 0.03, nx=2, ny=3)
    kk, infk = Q.bossen_kissen(tk, labk, px)
    pruef(kk is None and "Steine messbar" in infk.get("grund", ""), f"ROT (c) zu wenige Steine -> keine Formfamilie: {infk.get('grund')}")
    print(f"test_quader_bossen: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__": sys.exit(main())
