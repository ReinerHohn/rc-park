#!/usr/bin/env python3
"""test_vordach_zuschnitt.py - Laufzeit-Port 04.12.2026 (Kette 1130d/1204a: bauplan_vordach_profil 3,4-5,1 min auf einem Kern): Foto.bewerte/traufe rechnen
mit RCPARK_VORDACH_ZUSCHNITT (Standard an) nur im Rechteck um die Hypothese bzw. in einem Feld statt Einzelaufrufen. Beleg BITGLEICH zum Ganzbild-Weg:
1600 Zufallshypothesen (auch am Bildrand, ganz ausserhalb, Ecken geclippt, ring 4 und 10) in 4 Zufallskameras, jedes Ergebnis == (float-Gleichheit, kein
Toleranzband). Laeuft < 5 s, keine echten Daten. rc 0 = gleich, 1 = Abweichung (FEHLER-Zeilen).
Aufruf: /media/oem/scan/venv-seg/bin/python -I tools/test_vordach_zuschnitt.py"""
import sys, os
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cv2
import vordach_profil as VP


def kamera(C, ziel, f=1600.0, W=1500, H=2000):
    C = np.asarray(C, float); fw = np.asarray(ziel, float) - C; fw /= np.linalg.norm(fw); r = np.cross(fw, [0, 0, 1.0]); r /= np.linalg.norm(r); dn = np.cross(fw, r)
    R = np.stack([r, dn, fw]); return dict(Rn=R.tolist(), tn=(-R @ C).tolist(), C=C.tolist(), f=f, cx=W / 2, cy=H / 2, W=W, H=H, params=[f, W / 2, H / 2, 0.0])


welt = lambda P: np.stack([P[:, 2], P[:, 0], P[:, 1]], 1)


def foto(K, rng, Hb=420, Wb=700, x0=0, y0=0, f=0.5):
    class _F(VP.Foto):
        def __init__(s): s.K = K; s.welt = welt; s.sj = 1.0; s.x0 = x0; s.y0 = y0; s.f = f; s.name = "z"
    F = _F(); im = (rng.random((Hb, Wb)) * 255).astype(np.uint8)
    F.bild = cv2.GaussianBlur(im, (0, 0), 1.5).astype(np.float32); F.streu = float(F.bild.std()) + 1.0; F.ok = True; return F


def main():
    if not hasattr(VP.Foto, "_bewerte_zuschnitt") or not hasattr(VP, "ZUSCHNITT_AN"):
        print("FEHLER vordach_profil ohne Zuschnitt-Weg (Foto._bewerte_zuschnitt / ZUSCHNITT_AN fehlt) - Laufzeit-Port 04.12. nicht vorhanden"); return 1
    import time
    rng = np.random.default_rng(11); n = 0; ungleich = []; arten = dict(wert=0, minus1=0); zeit = dict(ganz=0.0, zuschnitt=0.0)
    for ki, C in enumerate(((22.0, -2.0, 1.6), (30.0, 3.0, 4.0), (15.0, 0.0, 1.6), (40.0, -6.0, 8.0))):
        K = kamera(C, (0.8, 0.0, 17.5))
        x_, y_, _ = VP.Foto.proj_roh(type("k", (), {"K": K})(), welt(np.array([[0.0, 17.5, 0.8]])))   # Bildmitte der Szene -> Ausschnitt drumherum
        F_mitte = foto(K, rng, x0=int(x_[0]) - 700, y0=int(y_[0]) - 420)
        F_ecke = foto(K, rng, x0=int(x_[0]) - 2 * (60 + 300 * (ki % 2)), y0=int(y_[0]) - 2 * (40 + 150 * (ki // 2)))   # Szene am Rand: Polygone ueber den Bildrand (Clip)
        for i_ in range(400):
            F = F_mitte if i_ % 2 else F_ecke
            u0 = rng.uniform(-9, -1); u1 = u0 + rng.uniform(0.5, 12); w_t = rng.uniform(0.5, 4); z_t = rng.uniform(13, 19); z_a = z_t + rng.uniform(-0.5, 5)
            p = dict(u0=u0, u1=u1, w_a=rng.uniform(-0.3, 0.3), w_t=w_t, z_t=z_t, z_a=z_a, c=float(rng.choice(VP.C_GITTER)), As=rng.uniform(0, 3))
            if rng.random() < 0.3: p.update(As_l=rng.uniform(0, 3), As_r=rng.uniform(0, 3))
            ring = int(rng.choice([4, 10])); a_, b_ = 3, max(12, 2 * ring)
            VP.ZUSCHNITT_AN = False; q0 = time.perf_counter(); g0 = F.bewerte(p, ring=ring); t0 = F.traufe(p, a=a_, b=b_, ausserhalb=np.nan)
            VP.ZUSCHNITT_AN = True; q1 = time.perf_counter(); g1 = F.bewerte(p, ring=ring); t1 = F.traufe(p, a=a_, b=b_, ausserhalb=np.nan)
            zeit["ganz"] += q1 - q0; zeit["zuschnitt"] += time.perf_counter() - q1
            n += 1; arten["minus1" if g0 == -1.0 else "wert"] += 1
            if not (g0 == g1 and (t0 == t1 or (t0 != t0 and t1 != t1))): ungleich.append((ki, p, g0, g1, t0, t1))
    fak = zeit["ganz"] / max(zeit["zuschnitt"], 1e-9)
    print(f"{n} Hypothesen ({arten['wert']} mit Wert, {arten['minus1']} verworfen -1), ungleich {len(ungleich)}; Zeit Ganzbild {zeit['ganz']:.2f} s, Zuschnitt {zeit['zuschnitt']:.2f} s (x {fak:.1f})")
    for e in ungleich[:5]: print("FEHLER ungleich:", e)
    if arten["wert"] < 200: print("FEHLER zu wenige Hypothesen mit Wert - Test prueft nichts"); return 1
    if fak < SCHNELLER_MIN: print(f"FEHLER Zuschnitt nicht schneller (x {fak:.1f} < {SCHNELLER_MIN})"); return 1
    return 1 if ungleich else 0


SCHNELLER_MIN = 1.5   # Faktor Ganzbild/Zuschnitt, den der Test mindestens verlangt (Synthetik 700 x 420 px; unter Last schwankt die Zeit, der Faktor kaum)


if __name__ == "__main__":
    sys.exit(main())
