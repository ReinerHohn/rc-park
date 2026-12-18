#!/usr/bin/env python3
"""Tests fuer tools/schattenrelief.py und die Dosen 'hoehe'/'placebo' in tools/detail_dosen.py (synthetisch, ohne Fotos, ohne GPU)."""
import os, sys, math, datetime as dt
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import schattenrelief as SR, detail_dosen as DD

FEHLER = []
def pruefe(ok, text):
    print(("OK   " if ok else "FEHL ") + text)
    if not ok: FEHLER.append(text)


def welle(H=200, W=200, amp=1.0):
    """Wand +x-Normale mit Buckeln (Hoehe h(y,z)), Normale aus dem Gradienten."""
    y, z = np.meshgrid(np.arange(W), np.arange(H)); h = amp * 3.0 * np.sin(y / 9.0) * np.cos(z / 11.0)
    gy, gz = np.gradient(h); n = np.stack([np.ones_like(h), -gy, -gz], -1); return (n / np.linalg.norm(n, axis=-1, keepdims=True)).astype(np.float32)


# 1 Sonnenstand: Freiburg 21.06. 11:30 UTC (Mittag Ortszeit ~13:30 MESZ) -> Sueden, hoch
az, el = SR.sonnenstand(dt.datetime(2026, 6, 21, 11, 30), 47.99, 7.85)
pruefe(150 < az < 210 and 60 < el < 68, f"Sonnenstand Mittsommer Freiburg az {az:.0f} el {el:.0f}")
az, el = SR.sonnenstand(dt.datetime(2026, 12, 18, 11, 30), 47.99, 7.85)
pruefe(170 < az < 200 and 15 < el < 21, f"Sonnenstand Dezember az {az:.0f} el {el:.0f}")
# 2 Weltrahmen: +x Nord, +y West
pruefe(np.allclose(SR.welt_licht(0, 0), [1, 0, 0], atol=1e-9) and np.allclose(SR.welt_licht(90, 0), [0, -1, 0], atol=1e-9), "welt_licht: Nord=+x, Ost=-y")
# 3 Kontrast einer konstanten Flaeche = 0
m = np.ones((100, 100), bool); c = SR.kontrast(np.full((100, 100), 0.5, np.float32), m, 5.0)
pruefe(float(np.abs(c).max()) < 1e-5, "Kontrast konstant = 0")
# 4 Lichtschaetzung findet die Lichtrichtung (Wand zeigt nach Nord = +x, Licht aus az 0 el 35 mit Seitenanteil az 30)
n = welle(); Lw = SR.welt_licht(30, 35); S = SR.schattierung(n, Lw); me = np.ones(S.shape, bool)
cf = SR.kontrast(S, me, 8.0); a_, e_, r_ = SR.licht_schaetzen(n, cf, me, 8.0, step=1)
w = math.degrees(math.acos(float(np.clip(SR.welt_licht(a_, e_) @ Lw, -1, 1))))
pruefe(r_ > 0.95 and w <= 12, f"Lichtschaetzung trifft (az {a_} el {e_}, Fehler {w:.0f} Grad, rho {r_:.3f})")
# 5 beta ~ 1/s: Modell mit halber Relief-Hoehe gegen 'Foto' mit voller -> beta > 1, r > 0; volle Hoehe -> beta ~ 1
def kenn(amp_m):
    cm = SR.kontrast(SR.schattierung(welle(amp=amp_m), Lw), me, 8.0); Eff, Emm, Efm = float((cf * cf).sum()), float((cm * cm).sum()), float((cf * cm).sum())
    return SR.kennwerte(dict(Eff=Eff, Emm=Emm, Efm=Efm))
k25, k100, k150 = kenn(0.25), kenn(1.0), kenn(1.5)
pruefe(k25["beta"] > 2.5 and k25["r"] > 0.9 and abs(k100["beta"] - 1) < 1e-3 and abs(k100["r"]) < 1e-3 and k150["beta"] < 0.8,
       f"beta/r monoton (25 %: beta {k25['beta']:.2f} r {k25['r']:.2f}; 100 %: {k100['beta']:.2f}; 150 %: {k150['beta']:.2f})")
# 6 Albedo-Rauschen: r steigt, beta bleibt ~1
rng = np.random.default_rng(1); cfa = SR.kontrast(S * (1 + 0.2 * rng.standard_normal(S.shape).astype(np.float32)), me, 8.0); cm = SR.kontrast(S, me, 8.0)
ka = SR.kennwerte(dict(Eff=float((cfa * cfa).sum()), Emm=float((cm * cm).sum()), Efm=float((cfa * cm).sum())))
pruefe(ka["r"] > 0.05 and abs(ka["beta"] - 1) < 0.1, f"Albedo-Rauschen: r {ka['r']:+.2f} (>0), beta {ka['beta']:.2f} (~1)")
# 7 Rauheit: gezackte Kontur rauer als gerade
X = np.zeros((200, 200), bool); X[:, :100] = True; R = np.ones_like(X)
Y = X.copy()
for i in range(200): Y[i, 100:100 + (6 if (i // 4) % 2 else 0)] = True
f, fs = SR.rauheit(Y, R, 6.0); g, gs = SR.rauheit(X, R, 6.0)
pruefe(f / fs > 1.5 and abs(g / gs - 1) < 0.05, f"Rauheit gezackt {f / fs:.2f} > gerade {g / gs:.2f}")
# 8 Dosis hoehe: Stirn/Fuge skaliert um die Ebene, ausserhalb unveraendert; placebo geometrisch gleich
o, d, nn = np.zeros(2), np.array([0.0, 1.0]), np.array([1.0, 0.0])
yy, zz = np.meshgrid(np.linspace(-2, 2, 41), np.linspace(0, 4, 41)); ww = 0.05 * np.sign(np.sin(yy * 5)) * (np.abs(yy) < 1.5)
V = np.stack([ww.ravel(), yy.ravel(), zz.ravel()], 1); F = []
for i in range(40):
    for j in range(40):
        a0 = i * 41 + j; F += [[a0, a0 + 41, a0 + 1], [a0 + 1, a0 + 41, a0 + 42]]
F = np.array(F)
W, k, e, sd = DD.hoehe_skalieren(V, F, o, d, nn, (-1.0, 1.0), (1.0, 3.0), 50, e=0.0)
ins = (np.abs(V[:, 1]) < 1.0) & (V[:, 2] > 1.0) & (V[:, 2] < 3.0)
pruefe(np.allclose(W[ins, 0], 0.5 * V[ins, 0]) and np.allclose(W[~ins], V[~ins]) and k == int(ins.sum()), "Dosis hoehe 50 %: Relief halbiert, ausserhalb gleich")
W2, F2, k2 = DD.placebo_teilen(V, F, o, d, nn, (-1.0, 1.0), (1.0, 3.0))
A1 = np.linalg.norm(np.cross(V[F][:, 1] - V[F][:, 0], V[F][:, 2] - V[F][:, 0]), axis=1).sum()
A2 = np.linalg.norm(np.cross(W2[F2][:, 1] - W2[F2][:, 0], W2[F2][:, 2] - W2[F2][:, 0]), axis=1).sum()
pruefe(k2 > 0 and len(F2) == len(F) + 3 * k2 and abs(A1 - A2) < 1e-9 * A1, f"Placebo: {k2} Dreiecke geteilt, Flaeche gleich")
print(f"\n{'ALLE OK' if not FEHLER else str(len(FEHLER)) + ' FEHLER'}")
sys.exit(1 if FEHLER else 0)
