#!/usr/bin/env python3
"""test_holz_tiefe.py [--alt] - synthetischer Test (25.11.2026, Befund Galerie-Kamera-Agent: Pfosten-/Raehmtiefe nur ANNAHME min(Breite, Konsolen-Quantil), nie gemessen).
Verwandt: tools/holz_tiefe.py (Messung), bauteile.holz_querschnitt (Bau), tools/test_galerie_querschnitt.py / test_galerie_dichte_kanten.py (Breite aus Kanten).
Szene (Testgeometrie, keine Objektwerte): Wand w = 0, Pfosten Breite 0,12 m, Tiefe 0,24 m (bewusst NICHT quadratisch), Mitte 1,10 m vor der Wand, z 11,5-14,5;
Hintergrund = zufaellige helle Textur je Foto (Gemaelde), Pfosten dunkel, Seitenflaeche heller als die Front (Licht). Kameras 8 m vor dem Pfosten, Augenhoehe 1,6 m
(steil von unten wie am Turm), Blickwinkel -40/-12/0/+10/+30/+50 Grad zur Wandnormalen.
Pruefung: (1) gemessene Tiefe trifft die wahre +-0,03, Breite +-0,02, Guard 'bestimmt'; (2) holz_querschnitt baut mit der gemessenen Tiefe; (3) nur frontale Fotos
-> NICHT bestimmt (Tiefe nicht messbar, Fotoauftrag) statt Scheinwert; (4) ANNAHME Tiefe = Breite (alte Regel, OHNE_HOLZ_TIEFE=1) verfehlt die wahre Tiefe -> mit
--alt muss der Test scheitern. CPU, ~ 5 s."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, cv2
ALT = "--alt" in sys.argv
if ALT: os.environ["OHNE_HOLZ_TIEFE"] = "1"
import holz_tiefe as HT
fehler = []
def pruef(b, t):
    print(("ok    " if b else "FEHLER ") + t, flush=True)
    if not b: fehler.append(t)

B_W, T_W, WC, UC = 0.12, 0.24, 1.10, 0.0; Z0, Z1 = 11.5, 14.5; WV = WC + T_W / 2          # Frontebene = Vorderflaeche (Ausladung)
E = (np.zeros(2), np.array([1.0, 0.0]), np.array([0.0, 1.0]), 0.0)
F, BW, BH = 1400.0, 1500, 2000


def kamera(winkel, dist=8.0, zc=1.6):
    a = math.radians(winkel); C = np.array([UC + dist * math.sin(a), WC + dist * math.cos(a), zc]); T = np.array([UC, WC, 13.0])
    f_ = (T - C) / np.linalg.norm(T - C); r_ = np.cross(f_, [0, 0, 1.0]); r_ /= np.linalg.norm(r_); dn = np.cross(f_, r_)
    R = np.array([r_, dn, f_]); return dict(Rn=R.tolist(), tn=(-R @ C).tolist(), C=C.tolist(), f=F, cx=BW / 2, cy=BH / 2, W=BW, H=BH, params=[F, BW / 2, BH / 2, 0.0])


def bild(K, seed):
    rg = np.random.default_rng(seed); g = cv2.resize(rg.uniform(150, 235, (BH // 40, BW // 40)), (BW, BH), interpolation=cv2.INTER_CUBIC)
    g = g + rg.normal(0, 4, g.shape); im = np.dstack([g, g * 0.92, g * 0.8])
    C = np.array(K["C"]); ecken = lambda pts: np.array([HT.proj(K, HT.welt(E, np.array(u_), w_, z_))[:2] for u_, w_, z_ in pts])
    seite = []
    if C[0] < UC - B_W / 2: seite.append(([(UC - B_W / 2, WC - T_W / 2), (UC - B_W / 2, WC + T_W / 2)], (95, 88, 80)))
    if C[0] > UC + B_W / 2: seite.append(([(UC + B_W / 2, WC - T_W / 2), (UC + B_W / 2, WC + T_W / 2)], (95, 88, 80)))
    seite.append(([(UC - B_W / 2, WC + T_W / 2), (UC + B_W / 2, WC + T_W / 2)], (60, 55, 50)))      # Front zuletzt (naeher)
    for (p0, p1), col in seite:
        P = ecken([(p0[0], p0[1], Z0), (p1[0], p1[1], Z0), (p1[0], p1[1], Z1), (p0[0], p0[1], Z1)])
        cv2.fillPoly(im, [np.round(P * 16).astype(np.int32)], col, lineType=cv2.LINE_AA, shift=4)
    return np.clip(im, 0, 255).astype(np.uint8)


def messe(winkel):
    kams = {"foto_%+03d.jpg" % w_: kamera(w_) for w_ in winkel}; bilder = {nm: bild(K, i) for i, (nm, K) in enumerate(kams.items())}
    return HT.holz_messen(kams, lambda nm: bilder.get(nm), E, UC, WV, np.arange(12.2, 13.8, HT.DZ), senkrecht=True)


r = messe([-40, -12, 0, 10, 30, 50])
print("  gemessen:", {k: r.get(k) for k in ("b", "t", "wc", "form", "n_fotos", "sd_t", "rest_median", "bestimmt", "grund")})
pruef(r.get("bestimmt") is True, "Tiefe aus frontal + schraeg bestimmt (Guard)")
pruef(abs(float(r.get("t", 0)) - T_W) <= 0.03, "gemessene Tiefe %.3f trifft die wahre %.2f (+-0,03)" % (float(r.get("t", 0)), T_W))
pruef(abs(float(r.get("b", 0)) - B_W) <= 0.02, "gemessene Breite %.3f trifft die wahre %.2f (+-0,02)" % (float(r.get("b", 0)), B_W))
r2 = messe([-6, -3, 0, 3, 6])
pruef(not r2.get("bestimmt"), "nur frontale Fotos -> Tiefe NICHT bestimmt (%s)" % r2.get("grund"))
from bauteile import holz_querschnitt
km = dict(pfosten=[dict(u=UC, breite=B_W)], konsolen=dict(lage=[[-0.06, 0.06], [1.44, 1.56]]))
if r.get("bestimmt"):
    r["u"] = UC; r["ergebnis"] = HT.pfosten_zusammen(r, []); km["holz_tiefe"] = dict(pfosten=[r], pfosten_b=r["ergebnis"]["b"], pfosten_t=r["ergebnis"]["t"], pfosten_form=r["form"])
os.environ.pop("MIT_HOLZ_TIEFE_BAU", None); Q0 = holz_querschnitt(km) or {}
pruef(not Q0.get("gemessen"), "Bauschalter standardmaessig AUS (Nutzerbefund 25.11.: Schaft-Kasten zu duenn) - ohne MIT_HOLZ_TIEFE_BAU keine Bauwirkung")
if not ALT: os.environ["MIT_HOLZ_TIEFE_BAU"] = "1"
Q = holz_querschnitt(km) or {}
pruef(abs(float(Q.get("tiefe", 0)) - T_W) <= 0.03, "holz_querschnitt baut Tiefe %.3f (wahr %.2f; ANNAHME Tiefe = Breite gaebe %.2f)" % (float(Q.get("tiefe", 0)), T_W, B_W))
pruef(bool(Q.get("gemessen")), "holz_querschnitt: Tiefe als GEMESSEN belegt (nicht ANNAHME)")
print("FEHLER gesamt: %d" % len(fehler) if fehler else "alle Pruefungen bestanden")
sys.exit(1 if fehler else 0)
