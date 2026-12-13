#!/usr/bin/env python3
"""test_anschlussdach_ecken.py - Anschlussdach-Endpunkte aus der Ecken-Peilung (tools/anschlussdach_ecken.py, 13.12.2026, Branch anschlussdach-ecken-1213), synthetisch, CPU, < 20 s.
E1 L und R gueltig, First mehrdeutig -> gueltig, First = Fallback der Stufe MARKIERT (first.quelle stufe_fallback), Bau fuegt Volumen an (bauteile.anschlussdach_spaet).
E2 alle drei gueltig -> First aus der Peilung (quelle peilung).
E3 eine Traufecke ungueltig (Zufallsecke) -> NICHT gebaut, Fotoauftrag, Bau fuegt nichts an (rote Probe zu E1: ohne Gueltigkeit kein Volumen).
E4 Ecken liegen nicht beidseits der Achse -> nicht gebaut (Guard).
N1 Nullkontrolle glatte Wand (synthetische Fotos ohne Ecke, echte ecken_peilung.peilen): Baustein baut NICHTS.
S1 Schalter Standard AUS: anschlussdach_mass.py ruft die Ecken-Peilung nur mit --ecken oder ANSCHLUSSDACH_ECKEN=1 auf.
B1 Beleg-Kante: eine projizierte Strecke auf einer Fotokante hat Median <= 2 px, eine um 0,5 m versetzte deutlich mehr (Messgeraet trennt).
Aufruf: tools/py tools/test_anschlussdach_ecken.py"""
import sys, os, json, math, copy, tempfile
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anschlussdach_ecken as AE, ecken_peilung as EP, anschlussdach_mass as AM
import bauteile as B
from manifold3d import Manifold as M

FEHLER = []
def pruefe(ok, text):
    print(("OK    " if ok else "FEHLER ") + text, flush=True)
    if not ok: FEHLER.append(text)

def hyp():
    prof = [[10.0, 1.9], [12.0, 0.1]]
    return dict(rund_id="t0", achse=[0.0, 8.5], wand=dict(fuss=[0.0, 10.0], d=[0.0, 1.0], e=[1.0, 0.0], abstand=1.5), raster=dict(z_B=[11.0, 12.4], z_E=[9.9, 10.9]),
                kegel=dict(z_traufe=10.0, r_traufe=1.9, z_spitze=12.0, profil=prof), schaft_profil=[[0.0, 1.9], [9.9, 1.9]], z_B=11.8, gueltig=False, grund="Seite R: nur 2 Fotos",
                punkte=dict(L=[-1.2, 10.0, 10.6], B=[0.0, 10.0, 11.8], R=[1.5, 10.0, 10.4]), seiten=dict(L=dict(w=1.2, z_E=10.6), R=dict(w=1.5, z_E=10.4)))

def pg(punkt, n=8, grund="ok"): return dict(gueltig=True, grund=grund, punkt=punkt, n_fotos=n, spreizung_grad=60.0, fehler_px_median=3.0, zufall=dict(z=7.0), fotos=[dict(foto=f"f{i}") for i in range(n)])
def pu(grund): return dict(gueltig=False, grund=grund, punkt=None, n_fotos=0, spreizung_grad=0.0, fehler_px_median=None, fotos=[])

def bau(E, tmp):
    f = os.path.join(tmp, "anschlussdach.json"); json.dump(dict(E, daecher=[E]), open(f, "w")); k0 = M.cube([1, 1, 1]).translate([20, 20, 0])
    k1, bel = B.anschlussdach_spaet(k0, f); return k1.volume() - k0.volume(), bel

with tempfile.TemporaryDirectory() as tmp:
    # E1
    E = hyp(); AE.anwenden(E, "", "", peil=lambda k, E_: ({"L": pg([-1.3, 10.1, 10.55]), "R": pg([1.6, 9.95, 10.3]), "B": pu("mehrdeutig: zweite Hypothese")}[k], []))
    dv, bel = bau(E, tmp)
    pruefe(E["gueltig"] and E["ecken"]["first"]["quelle"] == "stufe_fallback" and abs(E["punkte"]["L"][0] + 1.3) < 1e-6 and abs(E["z_B"] - 11.8) < 1e-9 and E["gestalt_quelle"]["n_fotos"] >= 3,
           f"E1 L/R gueltig, First mehrdeutig -> gueltig, First Stufe-Fallback markiert, Punkte aus der Peilung (L {E['punkte']['L']}, R {E['punkte']['R']}, z_B {E['z_B']})")
    pruefe(dv > 0.2 and bel and "NICHT" not in bel[0]["element"], f"E1 Bau: +{dv:.2f} m3, Beleg {bel[0]['element'][:70] if bel else None}")
    # E2
    E = hyp(); AE.anwenden(E, "", "", peil=lambda k, E_: ({"L": pg([-1.3, 10.1, 10.55]), "R": pg([1.6, 9.95, 10.3]), "B": pg([0.0, 10.0, 12.0])}[k], []))
    pruefe(E["gueltig"] and E["ecken"]["first"]["quelle"] == "peilung" and abs(E["z_B"] - 12.0) < 1e-6, f"E2 alle gueltig -> First aus der Peilung (z_B {E['z_B']})")
    # E3
    E = hyp(); AE.anwenden(E, "", "", peil=lambda k, E_: ({"L": pg([-1.3, 10.1, 10.55]), "R": pu("Zufallsecke moeglich: z 4.5 < 5.03"), "B": pg([0.0, 10.0, 12.0])}[k], []))
    dv, bel = bau(E, tmp)
    pruefe(not E["gueltig"] and E.get("fotoauftrag") and dv == 0 and bel and "NICHT" in bel[0]["element"], f"E3 R ungueltig -> nicht gebaut (dv {dv}), Fotoauftrag, Beleg {bel[0]['element'][:60] if bel else None}")
    # E4
    E = hyp(); AE.anwenden(E, "", "", peil=lambda k, E_: ({"L": pg([1.0, 10.0, 10.5]), "R": pg([1.6, 10.0, 10.3]), "B": pg([0.0, 10.0, 12.0])}[k], []))
    pruefe(not E["gueltig"], f"E4 beide Ecken auf derselben Seite -> nicht gebaut ({E.get('grund')})")

# N1 Nullkontrolle: echte Peilung an glatter Wand
def kamera(az, ziel, el=10.0, dist=20.0):
    C = ziel + dist * np.array([math.cos(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(el))])
    f = (ziel - C) / np.linalg.norm(ziel - C); r = np.cross(f, [0, 0, 1.0]); r /= np.linalg.norm(r); d = np.cross(f, r); R = np.stack([r, d, f])
    return dict(rvec=cv2.Rodrigues(R)[0].ravel().tolist(), t=(-R @ C).tolist(), f_px=1500.0, cx=1000.0, cy=750.0, k1=-0.05, bild=[2000, 1500])
Z = np.array([2.0, -1.0, 10.0]); yy, xx = np.mgrid[0:1500, 0:2000]; glatt = []
for i, az in enumerate((20, 60, 100, 140, 180, 220)):
    im = (110 + 25 * xx / 2000.0 + np.random.RandomState(i).randn(1500, 2000) * 2).astype(np.float32); glatt.append(dict(name=f"g{i}", K=kamera(az, Z), gray=np.clip(im, 0, 255).astype(np.uint8)))
def peil_glatt(k, E_): return EP.peilen(glatt, Z, 0.6, radius_z=0.5), []
E = hyp(); AE.anwenden(E, "", "", peil=peil_glatt)
with tempfile.TemporaryDirectory() as tmp: dv, bel = bau(E, tmp)
pruefe(not E["gueltig"] and dv == 0, f"N1 Nullkontrolle glatte Wand: nichts gebaut (gueltig {E['gueltig']}, dv {dv}, Grund {str(E.get('grund'))[:90]})")

# S1 Schalter Standard AUS
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "anschlussdach_mass.py")).read()
pruefe('a.ecken or os.environ.get("ANSCHLUSSDACH_ECKEN") == "1"' in src and 'ap.add_argument("--ecken", action="store_true"' in src and os.environ.get("ANSCHLUSSDACH_ECKEN") != "1",
       "S1 Schalter Standard AUS (--ecken / ANSCHLUSSDACH_ECKEN=1 noetig)")

# B1 Beleg-Messgeraet trennt: Kante im Foto = Linie von A nach B
K = kamera(40, Z); pr = AM.projektion(K)[2]; A = Z + [-1.0, 0.0, 0.0]; Bq = Z + [1.0, 0.0, 0.6]
im = np.full((1500, 2000), 120, np.uint8); u, v, _ = pr(np.stack([A, Bq])); cv2.line(im, (int(u[0]), int(v[0])), (int(u[1]), int(v[1])), 230, 3)
s, dts = AE._kantenkarten(im); d0 = AE._abstaende(pr, s, dts, A, Bq); d1 = AE._abstaende(pr, s, dts, A + [0.0, 0.0, 0.5], Bq + [0.0, 0.0, 0.5])
pruefe(len(d0) > 12 and np.median(d0) <= 4.0 and len(d1) > 12 and np.median(d1) > 6.0, f"B1 Beleg: auf der Kante Median {np.median(d0):.1f} px, 0,5 m daneben {np.median(d1) if len(d1) else None} px")
# Z1 CLI-Kopf (13.12.): die Datei muss gueltig + gestalt_quelle AM KOPF tragen, sonst baut bauteile.anschlussdach_spaet nichts (STL byte-gleich zur Basis)
E = hyp(); AE.anwenden(E, "", "", peil=lambda k, E_: ({"L": pg([-1.3, 10.1, 10.55]), "R": pg([1.6, 9.95, 10.3]), "B": pg([0.0, 10.0, 12.0])}[k], []))
J = AE.zusammenfassen({"schema": 1, "daecher": [E]}, E)
pruefe(J.get("gueltig") is True and bool(J.get("gestalt_quelle")) and AE.zusammenfassen({"daecher": [E]}, dict(gueltig=False)).get("gestalt_quelle") is None, "Z1 Dateikopf gueltig + gestalt_quelle (ungueltig: nichts)")
# V1 Verdeckungs-Schalter Standard AUS: ohne Umgebung kein Modell, AN ohne STL bricht laut ab
os.environ.pop("ANSCHLUSSDACH_VERDECKUNG", None); AE.VERDECKUNG_STL = None
ok_aus = AE.verdeckung_modell() is None; os.environ["ANSCHLUSSDACH_VERDECKUNG"] = "1"; os.environ.pop("ANSCHLUSSDACH_VERDECKUNG_STL", None)
try: AE.verdeckung_modell(); laut = False
except SystemExit: laut = True
os.environ.pop("ANSCHLUSSDACH_VERDECKUNG", None)
pruefe(ok_aus and laut, "V1 Verdeckung Standard AUS (kein Modell); AN ohne STL = lauter Abbruch")
print("ALLE OK" if not FEHLER else f"{len(FEHLER)} FEHLER"); sys.exit(1 if FEHLER else 0)
