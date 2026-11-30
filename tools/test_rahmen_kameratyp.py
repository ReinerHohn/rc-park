#!/usr/bin/env python3
"""test_rahmen_kameratyp.py - Messrahmen haengt nicht am Kameratyp (30.11.2026, Befund Kette 1130a/1129a, Tauschtest schlitze_wandbild).
Befund: kamera_verfeinern (und kameras_nachtragen) nahmen t der Referenz-Buendelkamera direkt gegen das Modell (Tiefenbild aus dem STL im Modellrahmen,
Strahl ab -R^T t) und schrieben die abgeleitete Kamera OHNE rahmen_verschiebung. Bei T_ != 0 (Schwabentor-Rahmen 015c3015c572: T_ z 0,039) lag sie um T_
neben ihren Buendel-Schwestern; die Werkzeuge lasen den fehlenden Schluessel verschieden (fassade_ortho 0, foto_diff Unterkante STL).
Probe (synthetisch, ohne GPU): Wand-Ebene, Referenzkamera A als Buendelkamera mit T_ = (0, 0, 0.039), Zielkamera B. Punkte heben wie kamera_verfeinern
(Strahl der Referenz, Tiefe am Modell = Schnitt mit der Ebene im Modellrahmen), PnP -> abgeleitete Kamera. Ein fester Punkt muss von der abgeleiteten
Kamera und von B als Buendelkamera (gleicher Rahmen) auf dasselbe Pixel fallen (<= 0,5 px), unter der Projektion beider Werkzeuge (fassade_ortho, foto_diff).
Kontrolle: der alte Weg (t direkt, ohne Schluessel) liegt > 0,5 px daneben (Probe ist empfindlich). Quelltext: beide Schreiber nutzen modellrahmen + Schluessel.
Aufruf: python3 tools/test_rahmen_kameratyp.py (numpy + cv2; < 2 s).
"""
import sys, os, numpy as np, cv2
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import kamera_rahmen as KR
n_ok = 0


def ok(b, t):
    global n_ok
    if not b: print("FEHLER:", t); sys.exit(1)
    n_ok += 1; print("    ok", t)


T = np.array([0.0, 0.0, 0.039])                 # Rahmen 015c3015c572 (1129a)
F, CX, CY = 3000.0, 2000.0, 1500.0


def blick(C, Z):
    """Kamera in C, die auf Z blickt (Modellrahmen) -> (rvec, t)."""
    f = Z - C; f /= np.linalg.norm(f); r = np.cross(f, [0, 0, 1.0]); r /= np.linalg.norm(r); u = np.cross(f, r)
    R = np.stack([r, u, f]); return cv2.Rodrigues(R)[0].ravel(), -R @ C


def proj(R, t, X): p = X @ R.T + t; return np.stack([F * p[:, 0] / p[:, 2] + CX, F * p[:, 1] / p[:, 2] + CY], 1)


def werkzeug(k, X, fallback):
    """Projektion wie die Werkzeuge: X_w = X_modell + T_, T_ = rahmen_verschiebung; fehlt der Schluessel: fassade_ortho 0, foto_diff Unterkante STL (fallback)."""
    Tk = np.asarray(k["rahmen_verschiebung"] if "rahmen_verschiebung" in k else fallback, float)
    return proj(cv2.Rodrigues(np.asarray(k["rvec"], float))[0], np.asarray(k["t"], float), X + Tk)


# Wand x = 0 (Modellrahmen), Kameras davor
rng = np.random.default_rng(3)
W = np.stack([np.zeros(400), rng.uniform(-5, 5, 400), rng.uniform(1, 30, 400)], 1)
ZIEL = np.array([0.0, 0.0, 15.0])
rA, tA = blick(np.array([-40.0, -8.0, 2.0]), ZIEL); RA = cv2.Rodrigues(rA)[0]
rB, tB = blick(np.array([-35.0, 10.0, 1.5]), ZIEL); RB = cv2.Rodrigues(rB)[0]
kA = dict(rvec=rA.tolist(), t=(tA - RA @ T).tolist(), rahmen_verschiebung=T.tolist(), f_px=F, cx=CX, cy=CY)   # Buendelkamera: Werkzeugrahmen, t' = t - R T_
kB = dict(rvec=rB.tolist(), t=(tB - RB @ T).tolist(), rahmen_verschiebung=T.tolist(), f_px=F, cx=CX, cy=CY)
ok(np.abs(werkzeug(kA, W, None) - proj(RA, tA, W)).max() < 1e-6, "Konvention: Buendelkamera im Werkzeugrahmen projiziert die Modellpunkte richtig")


def ableiten(k_ref, neu):
    """Wie kamera_verfeinern.eins: Treffer der Referenz heben (Strahl ab Referenz, Tiefe am MODELL = Ebene x = 0), PnP mit den Pixeln von B."""
    R = cv2.Rodrigues(np.asarray(k_ref["rvec"], float))[0]; t = np.asarray(k_ref["t"], float); C = -R.T @ t
    xb = proj(RA, tA, W)                                                     # Treffer im Referenzfoto (wahre Pixel)
    D = np.stack([(xb[:, 0] - CX) / F, (xb[:, 1] - CY) / F, np.ones(len(xb))], 1) @ R
    d = -C[0] / D[:, 0]; X = C + d[:, None] * D                              # Tiefe am Modell (Ebene x = 0)
    xa = proj(RB, tB, W)                                                     # dieselben Treffer im nachzuziehenden Foto
    Km = np.array([[F, 0, CX], [0, F, CY], [0, 0, 1.0]]); okp, r, tt = cv2.solvePnP(X, xa, Km, None, flags=cv2.SOLVEPNP_ITERATIVE)
    k = dict(rvec=r.ravel().tolist(), t=tt.ravel().tolist(), f_px=F, cx=CX, cy=CY)
    if neu: k["rahmen_verschiebung"] = [0.0, 0.0, 0.0]
    return k


X0 = np.array([[0.0, 1.3, 34.3]])                                         # fester Punkt (Hoehe der Schlitze f01 z 34,3)
soll = werkzeug(kB, X0, None)                                              # B als Buendel-Schwester
k_neu = ableiten(KR.modellrahmen(kA), neu=True)
for nm, fb in (("fassade_ortho", [0, 0, 0]), ("foto_diff", T)):
    d = float(np.linalg.norm(werkzeug(k_neu, X0, fb) - soll))
    ok(d <= 0.5, f"abgeleitete Kamera = Buendel-Schwester am festen Punkt ({nm}): {d:.3f} px <= 0,5")
k_alt = ableiten(kA, neu=False)
d_alt = [float(np.linalg.norm(werkzeug(k_alt, X0, fb) - soll)) for fb in ([0, 0, 0], T)]
ok(max(d_alt) > 0.5, f"Kontrolle alter Weg (t direkt, ohne Schluessel): {d_alt[0]:.2f} px (fassade_ortho) / {d_alt[1]:.2f} px (foto_diff) - Probe empfindlich")
ok(KR.modellrahmen(dict(rvec=[0.1, 0.2, 0.3], t=[1, 2, 3])) == dict(rvec=[0.1, 0.2, 0.3], t=[1, 2, 3]), "alte Kamera ohne Schluessel bleibt unveraendert (Rahmen unbekannt)")
m0 = KR.modellrahmen(dict(kA, standort=(-RA.T @ np.asarray(kA["t"])).tolist()))
ok(np.allclose(m0["standort"], -RA.T @ tA) and m0["rahmen_verschiebung"] == [0.0, 0.0, 0.0], "Standort im Modellrahmen, Schluessel [0,0,0]")
for f_, muss in (("kamera_verfeinern.py", ("KR.modellrahmen(", "rahmen_verschiebung=[0.0, 0.0, 0.0]")), ("kameras_nachtragen.py", ("KR.modellrahmen(", "rahmen_verschiebung=[0.0, 0.0, 0.0]"))):
    q = open(os.path.join(HIER, f_)).read()
    ok(all(m in q for m in muss), f"{f_}: Referenzen im Modellrahmen + Ergebnis mit rahmen_verschiebung")
print(f"ALLE {n_ok} PROBEN BESTANDEN")
