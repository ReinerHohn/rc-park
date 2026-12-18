#!/usr/bin/env python3
"""test_relief_platte_lage.py - Relief-PLATTE auf der gebauten Wand (18.12.2026, P0-C, Befund eck_silhouette_r3: f00-Relief 0,14-0,24 m vor dem Turmkoerper).
KLASSE: Oberflaechenplatte haengt an der npz-Wandebene statt an der GEBAUTEN Flaeche. relief_einsatz.koerper klemmt die Oberflaeche auf >= -tiefe (Plattentiefe
ab der npz-Ebene a); liegt die gebaute Wand (flaeche) tiefer als -tiefe (Wand nach innen versetzt/gedreht: Eck-Silhouetten, Wandversatz), schwebt die Platte
bei -tiefe vor der Wand (Schwabentor f00: npz-Ebene 0,53-0,57 m vor dem Koerper, tiefe 0,4 -> Platte 0,13-0,19 m vor der Wand, vorher_bau = r3 an derselben Stelle).
Prueft fassaden_kette.relief_platte + relief_lage_tor synthetisch: Wand 0,10 m hinter der Ebene (Kontrolle, wie bisher), 0,55 m (verschoben), gedreht 0,45-0,65 m,
und mit Hoehenbaendern (Absatz). Je Fall Median(Plattenvorderkante - Koerperflaeche) <= Steinhoehe (P95 rel-niv) + Sockel + 2 cm; das Tor meldet die
alte Lage (Platte ohne Fix) ROT."""
import os, sys, json, tempfile
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
from manifold3d import Manifold as M
import fassaden_kette as FK, relief_einsatz as RE

TIEFE = 0.4


def npz_bauen(d, name="w99.npz", amp=0.03, z1=6.0, steine=False):
    px = 0.05; H, W = int(z1 / px), 100; rng = np.random.default_rng(1)
    rel = np.round(amp * (rng.random((H, W)) > 0.5), 3)              # Steinflaechen 0 / +amp (Relief ueber dem Putz)
    p = os.path.join(d, name); ex = {}
    if steine: ex["stein_id"] = (rng.random((H, W)) > 0.3).astype(np.int32)   # (b) Steinzellen fuer die V3-Klemme (quader_raster/relief_einsatz, Zweig steinrelief-v3weg)
    np.savez(p, rel=rel.astype(np.float32), a=np.array([0.0, 0.0]), t=np.array([0.0, 1.0]), n=np.array([1.0, 0.0]), u0=np.float64(0.0), z0=np.float64(0.0),
             px=np.float64(px), putz_niveau_m=np.float64(0.0), **ex)
    return p


def wand(w0, m=0.0, z_abs=None, w_oben=None):
    """Koerper hinter der Ebene x = 0: Vorderflaeche x = w0 + m * u (u = y, 0..5 m); ab z_abs Vorderflaeche w_oben (Absatz)."""
    def kasten(wv, za, zb):
        return M.hull_points([[wv + m * y, y, z] for y in (-1.0, 6.0) for z in (za, zb)] + [[-6.0, y, z] for y in (-1.0, 6.0) for z in (za, zb)])
    if z_abs is None: return kasten(w0, -1.0, 8.0)
    return kasten(w0, -1.0, z_abs) + kasten(w_oben, z_abs, 8.0)


def korrekturen(d, z_abs, w_oben):
    p = os.path.join(d, "korr.json")
    json.dump(dict(korrekturen=[dict(id="ab_x", art="wandversatz_abschnitt", fassade="fx", o=[0.0, 2.5], n=[1.0, 0.0], w_soll=w_oben, z0=z_abs, z1=8.0, angenommen=True)]), open(p, "w"))
    return p


def fall(d, name, basis, kj=None, alt=False, stein_max=None):
    npz = npz_bauen(d, steine=stein_max is not None)
    Z = np.load(npz); hh, ww = Z["rel"].shape; px = float(Z["px"])
    fl = FK.koerper_flaeche(basis, Z["a"], Z["t"], Z["n"], [(fu * ww * px, fz * hh * px) for fu in (0.3, 0.5, 0.7) for fz in (0.3, 0.6, 0.9)])
    ng, _ = FK.koerper_flaeche_neigung(basis, npz)
    bauen = lambda f_, n_, dt_=0.0: RE.koerper(npz, flaeche=f_, flaeche_neigung=n_, tiefe=TIEFE + dt_, kontur=False, stein_max=stein_max)
    if alt: pl = bauen(fl, ng)                                        # alter Stand: Platte ohne Lage-Tiefe (Aufruf wie vor dem Fix bei einem Band)
    else: pl, _ = FK.relief_platte(basis, npz, fl, ng, bauen, kj, tiefe=TIEFE)
    tor = FK.relief_lage_tor(basis, pl, npz, kj)
    return fl, tor


def main():
    fehler = 0
    def ok(b, t):
        nonlocal fehler; print(("    ok " if b else "FEHLER: ") + t); fehler += 0 if b else 1
    with tempfile.TemporaryDirectory(prefix="test_relief_platte_lage_") as d:
        for name, basis, kj in (("Kontrolle 0,10 m", wand(-0.10), None), ("verschoben 0,55 m", wand(-0.55), None),
                                ("gedreht 0,45..0,65 m", wand(-0.45, m=-0.04), None),
                                ("Absatz -0,30 / -0,58 ab z 3", wand(-0.30, z_abs=3.0, w_oben=-0.58), "korr")):
            kj_ = korrekturen(d, 3.0, -0.58) if kj else None
            fl, tor = fall(d, name, basis, kj_)
            dm = max(b_["d_m"] for b_ in tor["baender"] if b_["d_m"] is not None)
            ok(tor["ok"] and dm <= tor["grenze_m"], f"{name}: Platte auf der Wand (fl {fl:+.3f}, max Median Vorderkante-Wand je Band {dm:+.3f} <= {tor['grenze_m']:.3f})")
        # (a) Bezug = gebaute Wand ist UNABHAENGIG von (b) der Steintiefe relativ dazu (V3-Klemme, Steinzone vor der Stirn): gleiche Wand, mit Klemme
        fl, tor = fall(d, "V3-Klemme", wand(-0.55), None, stein_max=(-0.10, 0.15, 0.07))
        dm = max(b_["d_m"] for b_ in tor["baender"] if b_["d_m"] is not None)
        ok(tor["ok"] and dm <= tor["grenze_m"], f"(a) mit Steinklemme (b): Platte auf der verschobenen Wand ({dm:+.3f} <= {tor['grenze_m']:.3f})")
        fl, tor = fall(d, "alt", wand(-0.55), None, alt=True)
        dm = max(b_["d_m"] for b_ in tor["baender"] if b_["d_m"] is not None)
        ok(not tor["ok"] and dm > 0.1, f"Tor meldet alte Lage ROT (Platte ohne Lage-Tiefe: {dm:+.3f} m vor der Wand, Grenze {tor['grenze_m']:.3f})")
    print("alle Relief-Lage-Pruefungen bestanden" if not fehler else f"{fehler} FEHLER"); return 1 if fehler else 0


if __name__ == "__main__": sys.exit(main())
