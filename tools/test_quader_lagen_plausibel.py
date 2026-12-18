#!/usr/bin/env python3
"""Test quader_raster.raster_segmentieren: Lagenhoehe plausibel (16.12.2026, P-S w05 Suedpfeiler z 0-1 m: Kette baute hohe schmale Steine, Foto zeigt liegende Quader).
URSACHE (Klasse): die Lagerfugen-Schwelle ist EINE Prominenz-Schwelle ueber das ganze Feld (12 m Wand). Am Sockel (verschmutzt, Moos, wenig Kontrast) liegt die echte
Lagerfuge z 0,62 knapp unter der Schwelle -> zwei Lagen verschmelzen zu einer 0,74 m hohen Lage (> schicht max 0,70), die Stossfugen-Suche in der ueberhohen Lage findet
Texturspitzen alle 0,2-0,5 m -> hochkant-schmale 'Steine'.
Erwartet nach Fix: ueberhohe Lage (> schicht max 0,70) wird an der staerksten Spitze des Zeilenprofils geteilt (halbe Schwelle, beide Teile >= schicht min);
Steine der Sockellagen liegend (Breite >= Hoehe im Median). Gegenproben: ohne Spitze in der ueberhohen Lage wird NICHTS erfunden; eine echte duenne Lage (0,20 m,
wie w05 z 11,37-11,57 im Foto) bleibt (verworfene Idee 'zu duenne Lagen verschmelzen' haette sie geloescht). Schattenlinie z 1,70 (Bosse) bleibt offen.
Gegenprobe 2 (w07 Brunnen): Lage hoeher als 1,3 x schicht max (Stein-Tor baute dort nichts) wird NICHT geteilt - sonst Steine auf dem Brunnen vor der Wand.
Synthetisch, numpy/scipy, < 10 s. Aufruf: ~/.venvs/rcpark/bin/python -I tools/test_quader_lagen_plausibel.py (rc 0 = ok)"""
import sys, os, numpy as np
from scipy import ndimage as ndi
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import quader_raster as Q

C = 0.01; HM, BM = 6.0, 3.5
LAGER = [0.28, 0.62, 1.03, 1.52, 2.22, 2.65, 3.10, 3.52, 3.95, 4.45, 4.85, 5.30, 5.50, 5.95]    # wie w05 unten gemessen (Foto); 5,30-5,50 echte 0,20-m-Lage (w05 z 11,37-11,57)


def wand(rng, schwach=0.55, schatten=0.9, ohne_062=False, weg=()):
    nz, nu = int(HM / C), int(BM / C); zz = HM - (np.arange(nz) + 0.5) * C; a = rng.normal(0, 0.35, (nz, nu))
    a += ndi.gaussian_filter(rng.normal(0, 1.0, (nz, nu)), (1.5, 6)) * 1.2                     # Steintextur: liegende Schlieren
    for zl in LAGER:
        if (ohne_062 and abs(zl - 0.62) < 1e-6) or any(abs(zl - x) < 1e-6 for x in weg): continue
        r = int(round((HM - zl) / C)); s = schwach if abs(zl - 0.62) < 1e-6 else 2.4
        a[r - 1:r + 1] += s
    r = int(round((HM - 1.70) / C)); a[r - 1:r + 1, : int(0.8 * nu)] += schatten                 # Bossen-Schatten: falsche Linie ueber den groessten Teil der Breite
    grenzen = [0.0] + LAGER + [HM]
    for z0, z1 in zip(grenzen[:-1], grenzen[1:]):
        x = rng.uniform(0, 0.4)
        while x < BM:
            j = int(x / C)
            if j < nu: a[(zz >= z0) & (zz < z1), max(j - 1, 0):j + 1] += 2.4                       # Stossfugen alle 0,6-1,1 m (liegende Quader)
            x += rng.uniform(0.6, 1.1)
    return a.astype(np.float32), np.ones((nz, nu), bool), zz


def lagerfugen(fuge, stein, zz):
    return [round(float(zz[k]), 2) for k in np.where(fuge.sum(1) > 0.5 * stein.sum(1))[0]]


def main():
    fe = []
    for seed in (1, 2, 3):
        rng = np.random.default_rng(seed); a, stein, zz = wand(rng)
        lab, fuge, info = Q.raster_segmentieren(a, stein, C)
        L = lagerfugen(fuge, stein, zz); print(f"    seed {seed}: Lagerfugen z<2,4: {[x for x in L if x < 2.4]}")
        if not any(abs(x - 0.62) <= 0.04 for x in L): fe.append(f"seed {seed}: Sockel-Lagerfuge z 0,62 fehlt (Lage 0,28-1,03 = 0,75 m > schicht max) - {[x for x in L if x < 1.2]}")
        if not any(abs(x - 5.50) <= 0.03 for x in L): fe.append(f"seed {seed}: echte duenne Lage 5,30-5,50 (0,20 m, wie w05 z 11,37-11,57) verschmolzen - {[x for x in L if x > 5]}")
        hb, wb = [], []
        for s_ in ndi.find_objects(lab):
            if s_ is None: continue
            zc = zz[(s_[0].start + s_[0].stop) // 2]
            if 0.28 < zc < 1.03: hb.append((s_[0].stop - s_[0].start) * C); wb.append((s_[1].stop - s_[1].start) * C)
        if not hb: fe.append(f"seed {seed}: keine Steine z 0,28-1,03")
        elif np.median(np.array(wb) / np.array(hb)) < 1.0 or max(hb) > 0.70:
            fe.append(f"seed {seed}: Sockelsteine hochkant (Median Breite/Hoehe {np.median(np.array(wb) / np.array(hb)):.2f}, max Hoehe {max(hb):.2f} m)")
    # Gegenprobe: echte Fuge 0,62 fehlt im 'Foto' ganz -> keine erfundene Lagerfuge im Sockel (nur Spitzen, die das Profil zeigt)
    rng = np.random.default_rng(5); a, stein, zz = wand(rng, ohne_062=True)
    lab, fuge, info = Q.raster_segmentieren(a, stein, C); L = lagerfugen(fuge, stein, zz); neu = [x for x in L if 0.36 < x < 0.95]
    print(f"    Gegenprobe ohne Fuge 0,62: Lagerfugen 0,36-0,95: {neu}")
    if neu: fe.append(f"Gegenprobe: Lagerfuge im Sockel erfunden, obwohl das Foto dort keine zeigt ({neu})")
    # Gegenprobe 2 (w07 Brunnen 16.12.): Lage 0,28-1,52 m (1,24 m > 1,3 x schicht max, Stein-Tor baut dort nichts) mit schwacher Spitze 0,62 -> KEINE Nachsuche, keine Steine
    rng = np.random.default_rng(7); a, stein, zz = wand(rng, schwach=0.3, weg=(1.03,))
    lab, fuge, info = Q.raster_segmentieren(a, stein, C); L = lagerfugen(fuge, stein, zz); neu = [x for x in L if 0.36 < x < 1.45]
    zl = np.array([zz[(s_[0].start + s_[0].stop) // 2] for s_ in ndi.find_objects(lab) if s_ is not None]); n_ = int(((zl > 0.3) & (zl < 1.5)).sum())
    print(f"    Gegenprobe Lage 1,24 m: Lagerfugen 0,36-1,45: {neu}, Steine darin {n_}")
    if neu or n_: fe.append(f"Gegenprobe 2: in einer Lage > 1,3 x schicht max Lagerfuge/Steine erfunden ({neu}, {n_} Steine) - alter Stand baute dort nichts (w07 Brunnen)")
    for f in fe: print("FEHLER", f)
    print("ok" if not fe else f"{len(fe)} FEHLER"); return 1 if fe else 0


if __name__ == "__main__":
    sys.exit(main())
