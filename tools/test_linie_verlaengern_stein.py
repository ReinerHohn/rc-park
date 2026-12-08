#!/usr/bin/env python3
"""test_linie_verlaengern_stein.py - Linienband-Ende (TOR128, 08.12.2026), < 5 s, nur CPU.

Aufruf: tools/py tools/test_linie_verlaengern_stein.py   (rc 0 = gruen, rc 1 = Fehler)
Befund Schwabentor Nord f00 (Gesims z 27,47): das Band lief im Modell ueber die Ortsteine (Eckquader-Zone) bis u 5,98, im Foto-Ortho endet die
durchgehende Leiste bei u ~5,05 am Steinfeld. Klasse: linie_verlaengern verlaengerte, solange IRGENDEIN Helligkeitssprung (Quaderlager-/Stossfuge) innerhalb
dz_max der Leistenhoehe lag; ob der Sprung ueber das Fenster DURCHGEHEND ist (wie eine Leiste), wurde nicht geprueft. Fix: Durchgang (durchgang_im_foto)
im Fenster muss >= VERL_DURCHGANG x Durchgang des inneren Referenzstuecks sein.
Proben: (a) Leiste u 0..8 + Steinfeld u 8..12 (Quader 0,25 m breit, zufaellige Helligkeit, Lagerfuge bei Leistenhoehe) -> Ende <= 8,5;
(b) Gegenprobe Leiste laeuft ganz durch -> bis 12; (c) Leiste endet im Foto ohne Steine -> keine Verlaengerung.
"""
import sys, os, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import linien_bauteile as L
F = 0


def pruef(ok, t):
    global F; print(("  ok     " if ok else "  FEHLER ") + t); F += not ok


c = 0.01; rast = (0.0, 12.0, c); ZK = 9.97


def bild(rng, band_bis=12.0, steine_ab=None):
    g = np.full((1200, 1200), 170, np.uint8); i = int((12.0 - ZK - 0.03) / c)
    if steine_ab is not None:
        j0 = int(steine_ab / c)
        for jj in range(j0, 1200, 25):                         # Quader 0,25 m breit, je Quader eigene Helligkeit, Lagerfuge bei der Leistenhoehe +-0,03
            g[:, jj:jj + 25] = rng.integers(70, 200)
            g[i + 3 - rng.integers(0, 6) - 4:i + 3 - rng.integers(0, 6) + 4, jj:jj + 25] = rng.integers(40, 220)
            for z0 in (9.4, 10.5, 8.8): g[int((12.0 - z0) / c):int((12.0 - z0) / c) + 3, jj:jj + 25] = rng.integers(30, 230)
    g[i:i + 8, :int(band_bis / c)] = 60
    return np.clip(g.astype(int) + rng.integers(-5, 6, g.shape), 1, 255).astype(np.uint8)


def lauf(**kw):
    rng = np.random.default_rng(7); fotos = [(f"k{n}", bild(rng, **kw), np.array([6.0, -20.0, 0.0])) for n in range(4)]
    K = dict(z=ZK, u0=3.0, u1=6.0); L.linie_verlaengern(K, fotos, rast, 0.0, 12.0); return K


K = lauf(band_bis=8.0, steine_ab=8.0)
pruef(K["u1"] <= 8.5, f"(a) Leiste endet bei u 8 am Steinfeld -> Ende nicht ueber die Steine: u1 {K['u1']} (soll <= 8,5)")
K = lauf(band_bis=12.0)
pruef(K["u1"] >= 11.7, f"(b) Gegenprobe: Leiste laeuft bis zur Wandkante durch -> u1 {K['u1']} (soll >= 11,7)")
K = lauf(band_bis=8.0)
pruef(K["u1"] <= 8.5, f"(c) Leiste endet im Foto (glatte Wand dahinter) -> u1 {K['u1']} (soll <= 8,5)")
print("FEHLER:" if F else "alle Proben gruen", F or "")
sys.exit(1 if F else 0)
