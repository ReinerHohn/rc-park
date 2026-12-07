#!/usr/bin/env python3
"""test_wolke_tiefen_freiraum.py - roter Test fuer tools/wolke_tiefen_freiraum.py (synthetisch, ohne pycolmap).

Szene: Wand (Ebene z_welt = 0, 8 x 8 m), davor eine schwebende Phantomplatte (3 x 2 m, 3 m vor der Wand, schraeg) wie das Schwabentor-
"Fake-Dach" 28.11.2026. 12 Kameras sehen die Wand aus 15 m; ihre Tiefenkarten zeigen NUR die Wand (Phantom = Fehltiefe aus anderen Bildern).
2 weitere Kameras "tragen" das Phantom (ihre Tiefenkarte hat dort die Phantomtiefe) - wie die 24 Videoframes.
Erwartet: Phantom >= 90 % weg, Wand <= 1 % weg. Dazu Tauschtest: Reihenfolge der Bilder umgedreht -> gleiches Ergebnis.
Mutation: ohne Durchsicht-Zaehlung (durch=1e9) muss das Phantom bleiben -> Test erkennt das (rot).
"""
import os, sys, tempfile
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wolke_tiefen_freiraum as W


def karte_schreiben(p, d):
    h, w = d.shape
    with open(p, "wb") as f:
        f.write(f"{w}&{h}&1&".encode()); f.write(np.asarray(d, np.float32).reshape(-1).tobytes())   # COLMAP: (w,h) Fortran-Reihenfolge = Zeilen des (h,w)-Bilds hintereinander


def blick(C, ziel):
    z = ziel - C; z /= np.linalg.norm(z); x = np.cross([0, 0, 1.0], z)
    if np.linalg.norm(x) < 1e-6: x = np.array([1.0, 0, 0])
    x /= np.linalg.norm(x); y = np.cross(z, x); R = np.vstack([x, y, z]); return R, -R @ C


def szene(tmp):
    rng = np.random.default_rng(0)
    wand = np.c_[rng.uniform(-4, 4, 60000), np.zeros(60000), rng.uniform(0, 8, 60000)]           # Ebene y = 0
    a = rng.uniform(0, 3, 15000); b = rng.uniform(0, 2, 15000)
    phantom = np.c_[-1.5 + a, -3.0 - 0.5 * b, 4 + b]                                              # 3 m vor der Wand (y < 0), schraeg
    K = np.array([[400.0, 0, 320], [0, 400.0, 240], [0, 0, 1]]); w, h = 640, 480
    bilder = []
    def render(R, t, flaechen):
        ys, xs = np.mgrid[0:h, 0:w]; strahl = np.linalg.inv(K) @ np.vstack([xs.ravel() + .5, ys.ravel() + .5, np.ones(w * h)])
        C = -R.T @ t; dirs = (R.T @ strahl).T; best = np.full(w * h, 0.0)
        for f in flaechen:
            tt = f(C, dirs); ok = np.isfinite(tt) & (tt > 0) & ((best == 0) | (tt < best)); best[ok] = tt[ok]
        return best.reshape(h, w)        # Tiefe entlang z_kamera = t (Strahl mit z=1 normiert)
    def wand_f(C, d):
        t = -C[1] / d[:, 1]; p = C + t[:, None] * d; ok = (np.abs(p[:, 0]) <= 4) & (p[:, 2] >= 0) & (p[:, 2] <= 8); t[~ok] = np.nan; return t
    def phantom_f(C, d):                 # Ebene durch Phantom: Punkte (-1.5+a, -3-0.5b, 4+b) -> Normale senkrecht zu (1,0,0) und (0,-0.5,1)
        n = np.cross([1.0, 0, 0], [0, -0.5, 1]); p0 = np.array([-1.5, -3.0, 4.0]); t = ((p0 - C) @ n) / (d @ n); p = C + t[:, None] * d
        q = p - p0; aa = q[:, 0]; bb = q[:, 2]; ok = (aa >= 0) & (aa <= 3) & (bb >= 0) & (bb <= 2); t[~ok] = np.nan; return t
    for i, ang in enumerate(np.linspace(-50, 50, 12)):
        C = np.array([15 * np.sin(np.radians(ang)), -15 * np.cos(np.radians(ang)), 3 + (i % 3)]); R, t = blick(C, np.array([0, 0, 4.0]))
        p = os.path.join(tmp, f"w{i}.bin"); karte_schreiben(p, render(R, t, [wand_f])); bilder.append((f"wand__{i}", R, t, K, w, h, p))
    for i, ang in enumerate((-3, 3)):
        C = np.array([15 * np.sin(np.radians(ang)), -15 * np.cos(np.radians(ang)), 4.0]); R, t = blick(C, np.array([0, 0, 4.0]))
        p = os.path.join(tmp, f"p{i}.bin"); karte_schreiben(p, render(R, t, [wand_f, phantom_f])); bilder.append((f"video__vf_{i}", R, t, K, w, h, p))
    return wand, phantom, bilder


def lauf(wand, phantom, bilder, durch=W.DURCH):
    X = np.vstack([wand, phantom]); lab = np.r_[np.zeros(len(wand)), np.ones(len(phantom))]
    V, inv, _, _, _ = W.voxelisieren(X, W.VOXEL)
    tr, du, _ = W.stimmen(V, bilder, W.TOL, durch, fenster=W.FENSTER)
    T_, D_ = W.nachbar_summe(V, [tr, du], W.NACHBAR, du > 0)
    roh = (D_ >= np.maximum(W.MIN_DURCH, W.FAKTOR * T_)) & (T_ + D_ >= W.MIN_SICHT)
    frei, _ = W.komponenten(V, roh, W.VOXEL, W.MIN_FLAECHE, tr, du, W.KOMP_FAKTOR)
    weg = frei[inv]
    return weg[lab == 1].mean(), weg[lab == 0].mean()


def main():
    fehler = 0
    with tempfile.TemporaryDirectory() as tmp:
        wand, phantom, bilder = szene(tmp)
        ph, wa = lauf(wand, phantom, bilder); print(f"Phantom weg {ph:.1%}, Wand weg {wa:.2%}")
        if ph < 0.9: print("FEHLER: Phantom nicht erkannt"); fehler += 1
        if wa > 0.01: print("FEHLER: echte Wand entfernt"); fehler += 1
        ph2, wa2 = lauf(wand, phantom, bilder[::-1]); print(f"Tausch (Bildreihenfolge umgedreht): Phantom {ph2:.1%}, Wand {wa2:.2%}")
        if abs(ph2 - ph) > 1e-9 or abs(wa2 - wa) > 1e-9: print("FEHLER: Tauschtest - Ergebnis haengt an der Reihenfolge"); fehler += 1
        phm, _ = lauf(wand, phantom, bilder, durch=1e9); print(f"Mutation ohne Durchsicht: Phantom weg {phm:.1%} (muss < 90 % sein = Test waere rot)")
        if phm >= 0.9: print("FEHLER: Mutation nicht erkannt - Test prueft die Durchsicht nicht"); fehler += 1
    print("OK" if fehler == 0 else f"{fehler} FEHLER"); return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main())
