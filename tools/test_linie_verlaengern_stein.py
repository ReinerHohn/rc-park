#!/usr/bin/env python3
"""test_linie_verlaengern_stein.py - Linienband-Ende (TOR128, 08.12.2026), < 5 s, nur CPU.

Aufruf: tools/py tools/test_linie_verlaengern_stein.py   (rc 0 = gruen, rc 1 = Fehler)
Befund Schwabentor Nord f00 (Gesims z 27,47): das Band lief im Modell ueber die Ortsteine (Eckquader-Zone) bis u 5,98, im Foto-Ortho endet die
durchgehende Leiste bei u ~5,05 am Steinfeld. Klasse: linie_verlaengern verlaengerte, solange IRGENDEIN Helligkeitssprung (Quaderlager-/Stossfuge) innerhalb
dz_max der Leistenhoehe lag; ob der Sprung ueber das Fenster DURCHGEHEND ist (wie eine Leiste), wurde nicht geprueft. Fix: Durchgang (durchgang_im_foto)
im Fenster muss >= VERL_DURCHGANG x Durchgang des inneren Referenzstuecks sein.
Proben: (a) Leiste u 0..8 + Steinfeld u 8..12 (Quader 0,25 m breit, zufaellige Helligkeit, Lagerfuge bei Leistenhoehe) -> Ende <= 8,5;
(b) Gegenprobe Leiste laeuft ganz durch -> bis 12; (c) Leiste endet im Foto ohne Steine -> keine Verlaengerung.

09.12.2026 WIDERLEGUNG (Nachmessung Lauf kurz_20261209_121041, echte Einzelorthos): der Schwabentor-Fall oben war KEIN Fehler der Verlaengerung. Das Nord-
gesims laeuft in den Einzelfotos (113106, ov_0029, ov_0034 Rueckprojektion) ueber die Ortsteine bis an die Turmecke; das 'Ende ~5,05' stammte aus dem
MOSAIK ortho_f00_fein.png, das an der Ecke aus verdeckten Fotos (Nachbardach) zusammengesetzt ist. Echte Durchgaenge je 0,5-m-Fenster rechts 0,88-1,0
(Referenz 0,62-1,0), Attrappe (a) 0,0-0,62 - die Attrappe bildete eine falsche Grundwahrheit nach. Probe (d) prueft deshalb mit den ECHTEN Eingaben
(tools/testdaten/tor128_f00_gesims_ende.npz), dass das Band bis an die Ecke laeuft; (e) Nullkontrolle: 'Ortstein-Zone als Bandende' (u_max = 4,399)
wuerde das echte Band kappen -> (d) waere rot. (a)-(c) bleiben als Klassenschutz (schmale Quader, unterbrochene Lagerfuge).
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
D = np.load(os.path.join(H, "testdaten", "tor128_f00_gesims_ende.npz"))
echt = [(str(n), g, c_) for n, g, c_ in zip(D["namen"], D["g"], D["zentren"])]; rast_e = tuple(float(x) for x in D["rast"])
ECKE = 6.147; ORTSTEIN = 4.399                                         # Wandzone rechts und Ortstein-Zonengrenze aus audit/linien_auto.json des Laufs (nur Probe e)
K = dict(z=27.694, u0=-4.52, u1=4.98); L.linie_verlaengern(K, echt, rast_e, -6.021, ECKE)
pruef(5.75 <= K["u1"] <= ECKE, f"(d) ECHT f00 Gesims: Band laeuft im Foto ueber die Ortsteine bis an die Ecke -> u1 {K['u1']} (soll 5,75..{ECKE}), "
      f"{len(echt)} Einzelorthos, rechts {K.get('verlaengert', {}).get('rechts')}")
K = dict(z=27.694, u0=-4.52, u1=4.98); L.linie_verlaengern(K, echt, rast_e, -6.021, ORTSTEIN)
pruef(K["u1"] < 5.75, f"(e) Nullkontrolle: Ortstein-Zone als Bandende kappt das echte Band -> u1 {K['u1']} (Probe d unterscheidet)")
print("FEHLER:" if F else "alle Proben gruen", F or "")
sys.exit(1 if F else 0)
