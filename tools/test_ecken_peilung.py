"""Test tools/ecken_peilung.py (13.12.2026, synthetisch, < 10 s, rechnet nur CPU).
S1 Ecke zweier 3D-Kanten in 6 verzeichneten Kameras -> gueltig, Punkt <= 0,15 m, Fehler je Foto <= 4 px, Spreizung >= 20 Grad.
S2 Fenster verschoben (Hypothese 1,0 m daneben) -> dieselbe Ecke (Suchfenster = Hypothese, nicht Wahrheit).
N1 Nullkontrolle glatte Wand (Verlauf + Rauschen) -> keine gueltige Ecke.  N2 nur EINE Kante (kein Schnitt) -> keine gueltige Ecke.
N3 zwei Kameras dicht beieinander (Spreizung < 20 Grad) -> ungueltig (Tiefe unbestimmt).
Z1-Z4 Zufalls-Gegenprobe (zufall_erwartung, ZUFALL_Z_MIN) - ecken-zufall-1213.
R1-R4 Richtungs-Konsistenz (ecken-richtung-1213): Zufallsecke aus zwei nicht zusammengehoerigen Kanten (Ecke stimmt in 3D, Kantenrichtungen je Foto beliebig) ungueltig, echte Ecke gueltig, Schalter, Verdeckung."""
import sys, os, math
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ecken_peilung as EP
import anschlussdach_mass as AM

FEHLER = []
def pruefe(ok, text):
    print(("OK    " if ok else "FEHLER ") + text)
    if not ok: FEHLER.append(text)

P = np.array([2.0, -1.0, 10.0]); K1 = -0.05
A = np.array([1.0, 0.3, -0.6]); B = np.array([-0.2, 1.0, -0.4]); A = A / np.linalg.norm(A); B = B / np.linalg.norm(B)


def kamera(az, el=10.0, dist=20.0, ziel=P):
    C = ziel + dist * np.array([math.cos(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(el))])
    f = (ziel - C) / np.linalg.norm(ziel - C); r = np.cross(f, [0, 0, 1.0]); r /= np.linalg.norm(r); d = np.cross(f, r); R = np.stack([r, d, f])
    return dict(rvec=cv2.Rodrigues(R)[0].ravel().tolist(), t=(-R @ C).tolist(), f_px=1500.0, cx=1000.0, cy=750.0, k1=K1, bild=[2000, 1500])


def bild(K, kanten, seed=0):
    rng = np.random.RandomState(seed); yy, xx = np.mgrid[0:1500, 0:2000]
    im = (110 + 25 * xx / 2000.0 + rng.randn(1500, 2000) * 2).astype(np.float32)                    # glatter Verlauf + Rauschen
    pr = AM.projektion(K)[2]
    for a, b in kanten:
        s = np.linspace(0, 1, 60)[:, None]; X = a * (1 - s) + b * s; u, v, _ = pr(X)
        cv2.polylines(im, [np.stack([u, v], 1).astype(np.float32).round().astype(np.int32)], False, 235.0, 3, cv2.LINE_AA)
    return cv2.GaussianBlur(np.clip(im, 0, 255), (0, 0), 1.0).astype(np.uint8)


kams = [kamera(az) for az in (0, 55, 110, 170, 230, 290)]
ecke = [(P, P + 5.0 * A), (P, P + 5.0 * B)]
fotos = [dict(name=f"s{i}", K=K, gray=bild(K, ecke, i)) for i, K in enumerate(kams)]

o = EP.peilen(fotos, P + [0.4, -0.3, 0.2], 1.5)
pruefe(o["gueltig"], f"S1 Ecke gefunden ({o['grund']})")
if o["punkt"]:
    d = float(np.linalg.norm(np.array(o["punkt"]) - P)); pruefe(d <= 0.15, f"S1 Punkt {d:.3f} m von der wahren Ecke (<= 0,15)")
    pruefe(o["n_fotos"] >= 5, f"S1 {o['n_fotos']} Fotos (>= 5 von 6)")
    pruefe(o["spreizung_grad"] >= 20, f"S1 Spreizung {o['spreizung_grad']} Grad")
    ds = [float(np.hypot(*(np.array(AM.projektion(K)[2](np.array(o["punkt"])[None])[:2]).ravel() - np.array(AM.projektion(K)[2](P[None])[:2]).ravel()))) for K in kams]
    pruefe(max(ds) <= 4.0, f"S1 Rueckprojektion gegen wahre Ecke je Foto max {max(ds):.1f} px (<= 4)")
else: pruefe(False, "S1 kein Punkt")

o2 = EP.peilen(fotos, P + [1.0, 0.0, 0.0], 1.6)
pruefe(o2["gueltig"] and np.linalg.norm(np.array(o2["punkt"]) - P) <= 0.15, f"S2 Fenster 1 m daneben findet dieselbe Ecke ({o2['grund']})")

P2 = P + [6.0, 0.0, -1.0]; ecke2 = [(P2, P2 + 5.0 * A), (P2, P2 + 5.0 * B)]
glatt = [dict(name=f"g{i}", K=K, gray=bild(K, ecke2, i)) for i, K in enumerate(kams)]   # Struktur nur AUSSERHALB des Fensters (Normierung wie im echten Foto)
o3 = EP.peilen(glatt, P, 1.5); pruefe(not o3["gueltig"], f"N1 glatte Wand: keine Ecke ({o3['grund']})")
eine = [dict(name=f"e{i}", K=K, gray=bild(K, [ecke[0]], i)) for i, K in enumerate(kams)]
o4 = EP.peilen(eine, P + 2.5 * A, 0.5); pruefe(not o4["gueltig"], f"N2 nur eine Kante: keine Ecke ({o4['grund']})")
nah = [dict(name=f"n{i}", K=kamera(az), gray=bild(kamera(az), ecke, i)) for i, az in enumerate((0, 6, 12))]
o5 = EP.peilen(nah, P, 1.5); pruefe(not o5["gueltig"], f"N3 Spreizung zu klein: ungueltig ({o5['grund']})")
# F1 Fensterregel (rein aus der Hypothese der Stufe): Mitte Hypothesenraum, Ellipsoid, keine Marken
D = dict(raster=dict(z_B=[12.74, 14.39], z_E=[11.4, 12.4]), wand=dict(fuss=[1.54, 21.33]), punkte=dict(L=[0.33, 21.28, 12.66], R=[3.3, 21.4, 11.4]))
zr, rh, rv = EP.fenster_aus_hypothese(D, "R"); pruefe(abs(zr[2] - 11.9) < 1e-9 and abs(rv - 0.5) < 1e-9 and rh == AM.POLY_E_LAENGS and zr[:2] == [3.3, 21.4], f"F1 Traufecke: z Mitte z_E, r_v TRAUF_BAND, r_h Laengs ({zr}, {rh}, {rv})")
zb, _, rb = EP.fenster_aus_hypothese(D, "B"); pruefe(abs(zb[2] - 13.565) < 1e-9 and abs(rb - 0.825) < 1e-9 and zb[:2] == [1.54, 21.33], f"F1 First: Wandfuss, z Mitte z_B ({zb}, {rb})")
pruefe(EP.im_fenster([3.3, 21.4, 11.9 + 0.45], zr, rh, rv) and not EP.im_fenster([3.3, 21.4, 11.9 - 0.8], zr, rh, rv) and not EP.im_fenster([3.3 + 0.55, 21.4 + 0.55, 11.9], zr, rh, rv), "F1 Ellipsoid: 0,45 m hoch ja, 0,8 m tief nein, 0,78 m horizontal nein")
# F2 Ellipsoid in peilen: gleiche Ecke 0,8 m tiefer (falsche Kante) liegt ausserhalb r_v 0,5 -> nicht gewaehlt
o6 = EP.peilen(fotos, P + [0.0, 0.0, 0.2], 0.6, radius_z=0.5); pruefe(o6["gueltig"] and np.linalg.norm(np.array(o6["punkt"]) - P) <= 0.15, f"F2 Ellipsoid-Fenster findet Ecke ({o6['grund']})")
o7 = EP.peilen(fotos, P + [0.0, 0.0, 1.4], 0.6, radius_z=0.5); pruefe(not o7["gueltig"], f"F2 Ellipsoid 1,4 m ueber der Ecke: keine Ecke im Fenster ({o7['grund']})")
# E Endpunkt-Bedingung: Kante laeuft von P nach P+5A und ENDET in P (E1), Mitte der Kante (E2), glatte Wand (E3), Textur ohne Kante (E4), zweite Geometrie (E5)
def fz(kante, seed, tex=0.0):
    out = []
    for i, K in enumerate(kams):
        im = bild(K, kante, seed + i).astype(np.float32)
        if tex: im = np.clip(im + np.random.RandomState(99 + i).randn(*im.shape) * tex, 0, 255)
        out.append(dict(gray=im.astype(np.uint8), pr=AM.projektion(K)[2]))
    return out
Fe = fz([(P, P + 5.0 * A)], 0); idx = list(range(len(kams)))
s1, n1 = EP.ende_score(Fe, idx, P, A); pruefe(s1 is not None and s1 >= EP.ENDE_MIN, f"E1 Kante endet im Punkt: Endpunkt-Evidenz {s1} >= {EP.ENDE_MIN}")
s2, _ = EP.ende_score(Fe, idx, P + 2.0 * A, A); pruefe(s2 is not None and s2 < EP.ENDE_MIN, f"E2 Kante laeuft durch (Mitte): Evidenz {s2} < {EP.ENDE_MIN}")
s3, _ = EP.ende_score(fz([], 0), idx, P, A); pruefe(s3 is None or s3 < EP.ENDE_MIN, f"E3 glatte Wand: kein Endpunkt ({s3})")
s4, _ = EP.ende_score(fz([], 0, tex=25.0), idx, P, A); pruefe(s4 is None or s4 < EP.ENDE_MIN, f"E4 starke Textur ohne Kante: kein Endpunkt ({s4})")
s4b, _ = EP.ende_score(fz([(P, P + 5.0 * A)], 0, tex=25.0), idx, P, A); pruefe(s4b is not None and s4b >= EP.ENDE_MIN, f"E4b Kante endet im Punkt auch mit Wandtextur ({s4b})")
P3 = np.array([-3.0, 2.0, 8.0]); Bq = np.array([0.2, -1.0, 0.5]); Bq /= np.linalg.norm(Bq); kams2 = [kamera(az, el=25.0, dist=15.0, ziel=P3) for az in (20, 90, 160, 250, 320)]
Fz = [dict(gray=bild(K, [(P3, P3 + 4.0 * Bq)], i), pr=AM.projektion(K)[2]) for i, K in enumerate(kams2)]
s5, _ = EP.ende_score(Fz, list(range(5)), P3, Bq); s5m, _ = EP.ende_score(Fz, list(range(5)), P3 + 2.0 * Bq, Bq); pruefe(s5 is not None and s5 >= EP.ENDE_MIN and s5m < EP.ENDE_MIN, f"E5 zweite Geometrie: Ende {s5} ja, Mitte {s5m} nein")
# Z Zufalls-Gegenprobe (ecken-zufall-1213): Zufallserwartung, Gate verdrahtet, echte Ecke deutlich ueber Zufall, Zufallswand ohne gueltige Ecke
Fz_ = [dict(cand=np.zeros((k, 2)), rp=80.0) for k in (10, 10, 5, 0)]; zf = EP.zufall_erwartung(Fz_, 6, 8.0, 100)
pruefe(abs(zf["erwartet"] - 0.25) < 1e-6 and abs(zf["z"] - (6 - 0.25) / zf["streu"]) < 0.2 and zf["n_saat"] == 100, f"Z1 Zufallserwartung Summe k*tol^2/r^2 ({zf})")
pruefe(o.get("zufall") is not None and o["zufall"]["z"] >= EP.ZUFALL_Z_MIN and o["gueltig"], f"Z2 echte Ecke S1: Zustimmung deutlich ueber Zufall ({o.get('zufall')})")
_alt = EP.ZUFALL_Z_MIN; EP.ZUFALL_Z_MIN = 1e9; oz = EP.peilen(fotos, P + [0.4, -0.3, 0.2], 1.5); EP.ZUFALL_Z_MIN = _alt
pruefe(not oz["gueltig"] and oz["grund"].startswith("Zufallsecke"), f"Z3 Gate verdrahtet: Schwelle unerreichbar -> ungueltig 'Zufallsecke' ({oz['grund'][:50]})")
def zbild(K, seed, n=8):
    rng = np.random.RandomState(seed); im = bild(K, [], seed).astype(np.float32); u, v, _ = AM.projektion(K)[2](P[None])
    for _ in range(n):                                                                       # Zufallsecken je Foto unabhaengig (keine 3D-Ecke)
        a = rng.rand() * 2 * np.pi; rr = 120 * np.sqrt(rng.rand()); x, y = u[0] + rr * np.cos(a), v[0] + rr * np.sin(a); b = rng.rand() * np.pi
        for w in (b, b + np.pi / 2): cv2.line(im, (int(x), int(y)), (int(x + 25 * np.cos(w)), int(y + 25 * np.sin(w))), 235.0, 3, cv2.LINE_AA)
    return cv2.GaussianBlur(np.clip(im, 0, 255), (0, 0), 1.0).astype(np.uint8)
kz = [kamera(az) for az in np.linspace(0, 330, 12)]; oz2 = EP.peilen([dict(name=f"z{i}", K=K, gray=zbild(K, 200 + i)) for i, K in enumerate(kz)], P, 1.5)
pruefe(not oz2["gueltig"] and oz2.get("zufall") is not None, f"Z4 glatte Wand mit Zufallsecken (12 Fotos, je 8 Winkel unabhaengig): keine gueltige Ecke ({oz2['grund'][:60]}; zufall {oz2.get('zufall')})")
# R Richtungs-Konsistenz (ecken-richtung-1213): Ecke liegt in allen Fotos an derselben 3D-Stelle, aber die zwei Kantenrichtungen je Foto sind unabhaengig (keine 3D-Kanten dahinter)
def rbild(K, seed):
    rng = np.random.RandomState(seed); im = bild(K, [], seed).astype(np.float32); u, v, _ = AM.projektion(K)[2](P[None]); b = rng.rand() * np.pi; w2 = b + math.radians(40 + 100 * rng.rand())
    for w in (b, w2): cv2.line(im, (int(u[0]), int(v[0])), (int(u[0] + 70 * math.cos(w)), int(v[0] + 70 * math.sin(w))), 235.0, 3, cv2.LINE_AA)
    return cv2.GaussianBlur(np.clip(im, 0, 255), (0, 0), 1.0).astype(np.uint8)
rf_ = [dict(name=f"r{i}", K=K, gray=rbild(K, 300 + i)) for i, K in enumerate(kams)]
EP.RICHTUNG_PRUEFEN = False; orr0 = EP.peilen(rf_, P + [0.4, -0.3, 0.2], 1.5); EP.RICHTUNG_PRUEFEN = True; orr = EP.peilen(rf_, P + [0.4, -0.3, 0.2], 1.5)
pruefe(not orr["gueltig"] and orr.get("richtung") is not None and orr["richtung"]["n_beide"] < EP.RICHT_MIN_FOTOS, f"R1 Zufallsecke (Ecke in 3D konsistent, Richtungen je Foto zufaellig): ungueltig ({orr['grund'][:70]}; {orr.get('richtung')})")
_mf = EP.RICHT_MIN_FOTOS; EP.RICHT_MIN_FOTOS = 4; EP.RICHTUNG_PRUEFEN = True; o = EP.peilen(fotos, P + [0.4, -0.3, 0.2], 1.5); EP.RICHTUNG_PRUEFEN = False; EP.RICHT_MIN_FOTOS = _mf   # synthetisch 4 von 6 (Verzeichnung, 1 Foto ohne zweite Richtung); Messschwelle 5 gilt fuer Echtfotos
pruefe(o["gueltig"] and o["richtung"]["n_beide"] >= 4 and o["richtung"]["n_beide"] > orr["richtung"]["n_beide"] and o["richtung"]["winkel_d1d2"] is not None, f"R2 echte Ecke S1: beide 3D-Richtungen aus >= 4 Fotos und mehr als die Zufallsecke R1 ({o['richtung']})")
EP.RICHTUNG_PRUEFEN = False
pruefe(not orr0["grund"].startswith("Richtungen"), f"R3 Schalter aus = alter Pfad (kein Richtungsgrund: {orr0['grund'][:60]})")
class _Ray:                                                                                  # Attrappe: Strahlen der Kameras 0 und 1 treffen vor dem Punkt eine Flaeche
    def intersects_location(self, C, d, multiple_hits=False): return np.array([np.asarray(C[i]) + 2.0 * d[i] for i in (0, 1)]), np.array([0, 1]), None
Cs = [AM.projektion(K)[0].T @ -AM.projektion(K)[1] for K in kams]; fr = EP.verdeckt_frei(_Ray(), Cs, P, 0.6)
pruefe(int((~fr).sum()) == 2 and bool(fr[2:].all()), f"R4 Verdeckungsprobe: {int((~fr).sum())} von {len(kams)} Fotos verdeckt (Kameras 0,1), Rest frei")
print(f"test_ecken_peilung: {len(FEHLER)} Fehler"); sys.exit(1 if FEHLER else 0)
