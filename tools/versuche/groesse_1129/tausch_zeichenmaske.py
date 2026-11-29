#!/usr/bin/env python3
"""tausch_zeichenmaske.py - TAUSCHTEST Schwelle der Zeichenmaske (uhren_wandbild.zeichen_maske, Zeile 89-90) an einem synthetischen Zifferblatt (29.11.2026).
Frage: liegt die Maskenkante an der Fotokante (Gradientenmaximum) oder haengt die Strichbreite von der Schwelle ab (dann ist das Mass ein Masken-Kern, kein Kantenmass)?
Aufbau: Ring ri..ra, darin 12 helle Striche wahrer Breite B auf dunklem Grund, Fotounschaerfe sigma, ein paar Glanzpixel (p99,5 > Strichplateau).
Ausgabe: gemessene Breite (Pixelzahl quer / Strich) je Schwellenfaktor 0,3 / 0,5 (Code) / 0,7 und mit kante_signiert.maske_kantentreu (nach dem Fix).
"""
import sys, os
import numpy as np, cv2
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import uhren_wandbild as UW

px = 0.01; N = 300; S = 0.5 * N * px; g = (np.arange(N) + 0.5) * px - S; X, Y = np.meshgrid(g, -g); rr = np.hypot(X, Y)
ra, ri = 1.4, 0.9; B = float(sys.argv[1]) if len(sys.argv) > 1 else 0.06; sig = float(sys.argv[2]) if len(sys.argv) > 2 else 0.015
th = np.degrees(np.arctan2(X, Y)) % 360
wahr = np.zeros((N, N), bool)
for n in range(12):
    d = np.radians((th - 30 * n + 180) % 360 - 180); tq = rr * np.sin(d)
    wahr |= (np.abs(tq) <= B / 2) & (np.cos(d) > 0) & (rr > ri + 0.08) & (rr < ra - 0.08)
S8 = 8; Xf, Yf = np.meshgrid((np.arange(N * S8) + 0.5) * px / S8 - S, -((np.arange(N * S8) + 0.5) * px / S8 - S)); rf = np.hypot(Xf, Yf); thf = np.degrees(np.arctan2(Xf, Yf)) % 360
wf = np.zeros(rf.shape, np.float32)
for n in range(12):
    d = np.radians((thf - 30 * n + 180) % 360 - 180); wf[(np.abs(rf * np.sin(d)) <= B / 2) & (np.cos(d) > 0) & (rf > ri + 0.08) & (rf < ra - 0.08)] = 1
v = 60 + 120 * cv2.resize(wf, (N, N), interpolation=cv2.INTER_AREA)
v = cv2.GaussianBlur(v, (0, 0), sig / px)
rng = np.random.default_rng(0); gl = (rng.random((N, N)) < 0.004) & wahr; v[gl] = 250            # Glanzpunkte auf den Strichen (p99,5 ueber dem Plateau)
bgr = cv2.cvtColor(np.clip(v, 0, 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)


def breite(m):
    """mittlere Strichbreite = Pixel im Band / (12 x Strichlaenge)"""
    band = (rr > ri + 0.12) & (rr < ra - 0.12); L = (ra - 0.12) - (ri + 0.12)
    return float((m & band).sum() * px * px / (12 * L))


import kante_signiert as KS
print(f"wahre Strichbreite {B:.3f} m, Unschaerfe sigma {sig:.3f} m")
alt = UW.zeichen_maske
for k in (0.3, 0.5, 0.7):
    src = None
    def zm(bgr, rr, ri, ra, rand=0.03, gueltig=None, k=k):
        vv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)[..., 2].astype(np.float32); m = np.zeros(vv.shape, bool)
        for zone in ((rr >= ri + rand) & (rr <= ra - rand), rr <= ri - rand):
            w = vv[zone]; med = float(np.median(w)); hi = float(np.percentile(w, 99.5)) - med; lo = med - float(np.percentile(w, 0.5))
            hell = zone & (vv > med + max(25.0, k * hi)); dunkel = zone & (vv < med - max(25.0, k * lo)); m |= hell if hell.sum() >= dunkel.sum() else dunkel
        return m
    m = zm(bgr, rr, ri, ra) if k != 0.5 else alt(bgr, rr, ri, ra)
    print(f"  Schwellenfaktor {k:.1f}{' (Code, Zeile 90)' if k == 0.5 else ''}: Breite {breite(m):.3f} m ({breite(m) - B:+.3f})")
    if k == 0.5 and hasattr(KS, "maske_kantentreu"):
        mk = KS.maske_kantentreu(m, cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY), r_px=4)
        print(f"  nach kante_signiert.maske_kantentreu: Breite {breite(mk):.3f} m ({breite(mk) - B:+.3f})")
