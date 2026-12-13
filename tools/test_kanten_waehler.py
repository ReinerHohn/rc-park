"""Test tools/kanten_waehler.py (13.12.2026, synthetisch, CPU, < 30 s). Verwandt: tools/test_ecken_peilung.py (gleiche synthetische Kameras).
W1 Zwei-Kanten-Test: Bildausschnitt mit Ecke (zwei Kanten 70 Grad) besteht, durchlaufende Kante und glatte Flaeche nicht.
W2 Ende zu Ende: 6 verzeichnete Kameras, Wahrheitsecke P (zwei Kanten enden) gegen Kandidat Q auf einer langen durchlaufenden Kante -> P Rang 1, K1(P) > K1(Q).
W3 Rangfolge/Gueltigkeit: waehle() mit wert_min, rang_mit() (Leave-one-out), Stimmenzahl aendert den Rang NICHT (Stimmenfavorit mit schlechter Wertung verliert).
W4 Kandidat auf glatter Wand: K1 = 0, Wertung unter der der Ecke."""
import sys, os, math
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
FEHLER = []
def pruefe(ok, text):
    print(("OK    " if ok else "FEHLER ") + text)
    if not ok: FEHLER.append(text)

import kanten_waehler as KW
import anschlussdach_mass as AM

# W1 Bildausschnitte
def patch(kanten):
    im = np.full((300, 400), 90, np.float32); np.random.RandomState(1).randn(300, 400); im += np.random.RandomState(2).randn(300, 400) * 2
    for a, b in kanten: cv2.line(im, a, b, 230.0, 3, cv2.LINE_AA)
    return cv2.GaussianBlur(im, (0, 0), 1.0).astype(np.uint8)
ecke = patch([((200, 150), (330, 60)), ((200, 150), (330, 240))]); linie = patch([((20, 150), (380, 150))]); glatt = patch([])
ok_e, i_e = KW.zwei_kanten(KW.felder(ecke), 200, 150); ok_l, i_l = KW.zwei_kanten(KW.felder(linie), 200, 150); ok_g, i_g = KW.zwei_kanten(KW.felder(glatt), 200, 150)
pruefe(ok_e, f"W1 Ecke besteht ({i_e})"); pruefe(not ok_l, f"W1 durchlaufende Kante besteht nicht ({i_l})"); pruefe(not ok_g, f"W1 glatte Flaeche besteht nicht ({i_g})")

# W2 Ende zu Ende
P = np.array([2.0, -1.0, 10.0]); K1 = -0.05
A = np.array([1.0, 0.3, -0.6]); B = np.array([-0.2, 1.0, -0.4]); A = A / np.linalg.norm(A); B = B / np.linalg.norm(B)
C3 = np.array([1.0, -0.5, 0.2]); C3 = C3 / np.linalg.norm(C3); Q = P + np.array([-0.3, 0.2, 1.2])
def kamera(az, el=10.0, dist=20.0, ziel=P):
    C = ziel + dist * np.array([math.cos(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(el))])
    f = (ziel - C) / np.linalg.norm(ziel - C); r = np.cross(f, [0, 0, 1.0]); r /= np.linalg.norm(r); d = np.cross(f, r); R = np.stack([r, d, f])
    return dict(rvec=cv2.Rodrigues(R)[0].ravel().tolist(), t=(-R @ C).tolist(), f_px=1500.0, cx=1000.0, cy=750.0, k1=K1, bild=[2000, 1500])
def bild(K, kanten, seed=0):
    rng = np.random.RandomState(seed); yy, xx = np.mgrid[0:1500, 0:2000]; im = (110 + 25 * xx / 2000.0 + rng.randn(1500, 2000) * 2).astype(np.float32); pr = AM.projektion(K)[2]
    for a, b in kanten:
        s = np.linspace(0, 1, 60)[:, None]; X = a * (1 - s) + b * s; u, v, _ = pr(X)
        cv2.polylines(im, [np.stack([u, v], 1).astype(np.float32).round().astype(np.int32)], False, 235.0, 3, cv2.LINE_AA)
    return cv2.GaussianBlur(np.clip(im, 0, 255), (0, 0), 1.0).astype(np.uint8)
kanten = [(P, P + 5.0 * A), (P, P + 5.0 * B), (Q - 8 * C3, Q + 8 * C3)]
fotos = [dict(name=f"s{i}", K=K, gray=bild(K, kanten, i)) for i, K in enumerate([kamera(az) for az in (0, 55, 110, 170, 230, 290)])]
Pg = P + np.array([4.0, 0.0, -2.0])                                                                          # glatte Stelle (Struktur nur ausserhalb)
L = KW.bewerten([P, Q, Pg], fotos, P + [0.2, 0.1, 0.5], 1.6)
pruefe(L[0]["rang"] == 1, f"W2 Wahrheitsecke Rang 1 (Wertungen {[o['wertung'] for o in L]})")
pruefe(L[0]["k1"] > L[1]["k1"] + 0.3, f"W2 K1(Ecke) {L[0]['k1']} > K1(durchlaufende Kante) {L[1]['k1']} + 0,3")
pruefe(L[2]["k1"] == 0.0 and L[2]["wertung"] < L[0]["wertung"], f"W4 glatte Wand K1 {L[2]['k1']}, Wertung {L[2]['wertung']} < Ecke {L[0]['wertung']}")
pruefe(L[0]["spreizung_grad"] >= 30 and L[0]["k4"] == 1.0, f"W2 Spreizung {L[0]['spreizung_grad']} Grad, K4 1")

# W3 Rang unabhaengig von Stimmen, Gueltigkeit, Leave-one-out
fk = [dict(punkt=[0, 0, 0], stimmen=17, k1=0.1, k2=1, k3=0.5, k4=1, wertung=0.4, rang=2), dict(punkt=[1, 0, 0], stimmen=14, k1=0.9, k2=1, k3=0.5, k4=1, wertung=0.6, rang=1)]
pruefe(KW.waehle(fk)["stimmen"] == 14, "W3 Wahl ist nicht der Stimmenfavorit (17 Stimmen, K1 0,1)")
pruefe(KW.waehle(fk, wert_min=0.7) is None and KW.waehle(fk, wert_min=0.5) is not None and KW.waehle([]) is None, "W3 wert_min und leere Liste")
pruefe(KW.rang_mit(fk, (0, 1, 0, 0)) == [1, 2] and KW.rang_mit(fk, (1, 0, 0, 0)) == [2, 1], "W3 Leave-one-out: nur K2 -> Gleichstand Eingabereihenfolge, nur K1 -> Ecke Rang 1")
pruefe(abs(sum(KW.GEWICHTE) - 1.0) < 1e-9 and len(set(KW.GEWICHTE)) == 1, "W3 Gewichte gleich und Summe 1")
print("FEHLER:", len(FEHLER)); sys.exit(1 if FEHLER else 0)
