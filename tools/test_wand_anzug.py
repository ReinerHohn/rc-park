#!/usr/bin/env python3
"""test_wand_anzug.py - synthetisch (< 5 s): GEPEILTE geneigte Wandebene, Turm senkrecht gebaut -> ROT; mit tools/wand_anzug.py verzogen -> GRUEN.
Prueft (13.12.2026, Planschritt E, ABW67): Wandflaeche auf der Ebene je Hoehe, Ecke = Schnitt der beiden geneigten Ebenen (keine Luecke/kein Ueberstand),
Anbau (Gesims-Kasten) haelt seinen Abstand zur Wand, Fenster neben der Ecke wandert nicht seitlich, Dachpunkt (zurueck) bleibt auf seiner Messung,
Guard (kurze Hoehenspanne -> senkrecht + laute Zeile), Manifold gueltig; Uhr-Rueckschnitt faellt weg (bauteile.uhr_v3_bauen mit dw);
Tor wandebenen vergleicht gegen die GEBAUTE Wand mit Anzug (gebaut_mit_anzug). rc 0 = gruen."""
import os, sys, json
import numpy as np
T_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T_)
from manifold3d import Manifold as M, CrossSection
import wand_anzug as WA

fehler = []
def pruef(ok, txt):
    print(("OK   " if ok else "ROT  ") + txt)
    if not ok: fehler.append(txt)

# Turm 10 x 10 m, Wandkopf 30; Waende: f00 Nord +x (x = 5 + w), f02 Ost -y, f01 Sued -x, f03 West +y. Lotrecht gebaut auf w = 0.
ZK = 30.0
W = [dict(fassade="f00", n=[1.0, 0.0], o=[5.0, 0.0], w=0.0, c=5.0), dict(fassade="f02", n=[0.0, -1.0], o=[0.0, -5.0], w=0.0, c=5.0),
     dict(fassade="f01", n=[-1.0, 0.0], o=[-5.0, 0.0], w=0.0, c=5.0), dict(fassade="f03", n=[0.0, 1.0], o=[0.0, 5.0], w=0.0, c=5.0)]
T = dict(gueltig=True, waende=W, ecken=[[5.0, -5.0], [5.0, 5.0], [-5.0, 5.0], [-5.0, -5.0]], wandkopf=dict(z=ZK))
def ebene(a, cz, zs, n=60): return dict(a=a, b_u=0.0, c_z=cz, z_ref=15.0, u_m=0.0, rms_m=0.03, punkte_in_ebene=n, fotos_in_ebene=80, z_spanne=zs, u_spanne=[-4, 4])
WE = dict(seiten=dict(f00=dict(ebene=ebene(-0.10, -0.008, [1.0, 29.0]), kette_w_gebaut=0.0),
                      f03=dict(ebene=ebene(0.05, -0.010, [2.0, 28.0]), kette_w_gebaut=0.0),
                      f02=dict(ebene=ebene(-0.05, 0.004, [2.0, 10.0]), kette_w_gebaut=0.0),      # wie Ost: nur bis z 10 -> Guard
                      f01=dict(ebene=ebene(0.00, 0.0, [1.0, 29.0], n=5), kette_w_gebaut=0.0)))      # zu wenig Punkte -> Guard
A = dict(zk=ZK, waende=WA.anzug_je_wand(WE, T))
w_soll = lambda f, z: WE["seiten"][f]["ebene"]["a"] + WE["seiten"][f]["ebene"]["c_z"] * (z - 15.0)

pruef(A["waende"]["f00"]["ok"] and A["waende"]["f03"]["ok"], "Guard: f00/f03 aktiv (60 Punkte, Spanne >= 12 m)")
pruef(not A["waende"]["f02"]["ok"] and "Hoehenspanne" in str(A["waende"]["f02"]["grund"]), "Guard: f02 Punkte nur bis z 10 -> senkrecht (" + str(A["waende"]["f02"]["grund"]) + ")")
pruef(not A["waende"]["f01"]["ok"] and "Punkte" in str(A["waende"]["f01"]["grund"]), "Guard: f01 zu wenig Punkte -> senkrecht")

# Koerper: Prisma + Gesims-Kasten an f00 (z 20-20,4, 0,2 m vor der Wand, u -3..3) + Fenster-Loch in f00 2 m neben der Ecke f03 (y 2,4..3,0, z 10-12)
koerper = M.extrude(CrossSection([T["ecken"]]), ZK)
koerper = koerper + M.cube((0.2, 6.0, 0.4)).translate((5.0 - 0.01, -3.0, 20.0)) - M.cube((0.5, 0.6, 2.0)).translate((4.6, 2.4, 10.0))
dach_soll = np.array([[5.9, 0.0, ZK - 0.05]])                     # absolut gemessene Traufe-Unterkante (unter dem Wandkopf, 0,9 m vor f00)
dach = WA.zurueck(dach_soll, A)

def wand_x(m, y, z):
    """x der aeussersten Flaeche bei (y, z) (Strahl von +x; eigene Dreiecks-Probe, ohne rtree)."""
    me = m.to_mesh(); V = np.asarray(me.vert_properties)[:, :3]; T3 = V[np.asarray(me.tri_verts)]
    a, b, c = T3[:, 0, 1:], T3[:, 1, 1:], T3[:, 2, 1:]; p = np.array([y, z])
    v0, v1, v2 = b - a, c - a, p - a; den = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]; ok = np.abs(den) > 1e-12
    l1 = np.where(ok, (v2[:, 0] * v1[:, 1] - v1[:, 0] * v2[:, 1]) / np.where(ok, den, 1), -1); l2 = np.where(ok, (v0[:, 0] * v2[:, 1] - v2[:, 0] * v0[:, 1]) / np.where(ok, den, 1), -1)
    hit = ok & (l1 >= 0) & (l2 >= 0) & (l1 + l2 <= 1)
    if not hit.any(): return None
    x = T3[hit, 0, 0] + l1[hit] * (T3[hit, 1, 0] - T3[hit, 0, 0]) + l2[hit] * (T3[hit, 2, 0] - T3[hit, 0, 0])
    return float(x.max())

# ROT-Fall: Wand senkrecht gebaut, Ebene gemessen geneigt
d_alt = max(abs(wand_x(koerper, 0.0, z) - (5.0 + w_soll("f00", z))) for z in (5.0, 15.0, 28.0))
pruef(d_alt > 0.05, f"ROT-Nachweis: senkrecht gebaute Wand weicht {d_alt:.3f} m von der gepeilten Ebene ab (> 0,05)")

neu = WA.verziehen(koerper, A)
pruef(neu.status().name == "NoError" and neu.volume() > 0.9 * koerper.volume(), "Manifold nach dem Verziehen gueltig")
for z in (5.0, 15.0, 28.0):
    x = wand_x(neu, 0.0, z); pruef(x is not None and abs(x - (5.0 + w_soll("f00", z))) < 0.005, f"f00 z{z:.0f}: Wand {x:.3f} = Ebene {5.0 + w_soll('f00', z):.3f}")
x = wand_x(neu, 0.0, 20.2); pruef(x is not None and abs(x - (5.0 + w_soll("f00", 20.2) + 0.19)) < 0.005, f"Gesims haelt Abstand 0,19 m zur geneigten Wand ({x:.3f})")
# Ecke f00/f03 am Wandkopf = Schnitt der beiden Ebenen
V = neu.to_mesh().vert_properties[:, :3]; top = V[np.abs(V[:, 2] - ZK) < 1e-6]
ecke = top[np.argmax(top[:, 0] + top[:, 1])]; soll = np.array([5.0 + w_soll("f00", ZK), 5.0 + w_soll("f03", ZK)])
pruef(np.linalg.norm(ecke[:2] - soll) < 0.005, f"Ecke f00/f03 Wandkopf {ecke[:2].round(3)} = Schnitt der Ebenen {soll.round(3)} (keine Luecke/kein Ueberstand)")
# Fenster 2 m neben der Ecke: Laibungskante y 2,4 bleibt (f03 bewegt nur die Eckzone), x folgt f00
fe = V[(np.abs(V[:, 2] - 10.0) < 1e-6) & (np.abs(V[:, 0] - (4.6 + WA.dw(A, "f00", 10.0))) < 0.02)]
pruef(len(fe) > 0 and np.abs(fe[:, 1] - 2.4).min() < 0.02, f"Fenster neben der Ecke: Laibung y 2,4 bleibt ({np.round(fe[:, 1], 3).tolist() if len(fe) else 'fehlt'})")
D = dach + WA.verschiebung(dach, A); pruef(np.abs(D - dach_soll).max() < 0.002, f"Dachpunkt (zurueck + verziehen) auf seiner Messung ({D.round(3).tolist()})")
pruef(np.abs(WA.verschiebung(np.array([[5.0, 0.0, ZK + 1.0]]), A)).max() == 0.0, "ueber dem Wandkopf (Dach/Laterne) unbewegt")
# Guard-Wand f02 unbewegt
pruef(np.abs(WA.verschiebung(np.array([[0.0, -5.0, 20.0]]), A)).max() < 1e-9, "f02 (Guard) Wandmitte unbewegt")

# Uhr: gepeilte Ebene, Wand mit Anzug -> kein Rueckschnitt mehr
import bauteile as B
pruef("dw" in B.uhr_v3_bauen.__code__.co_varnames, "bauteile.uhr_v3_bauen kennt die Wandverschiebung dw (Uhr vor dem Verziehen zurueck)")
pruef(hasattr(B, "wand_anzug_anwenden"), "bauteile.wand_anzug_anwenden (Generator-Schritt) vorhanden")
if "dw" in B.uhr_v3_bauen.__code__.co_varnames:
    Wd = B.Wand(np.array([5.0, -5.0]), np.array([5.0, 5.0]), aussen=np.array([6.0, -5.0]))
    U = dict(v3=dict(u=5.0, z=20.0, d_aussen=3.0, d_innen=2.0, w_ebene=w_soll("f00", 20.0), ebene_rms=0.03, n_fotos=5))
    _, b0 = B.uhr_v3_bauen(M.extrude(CrossSection([T["ecken"]]), ZK), Wd, U, 0.0)
    _, b1 = B.uhr_v3_bauen(M.extrude(CrossSection([T["ecken"]]), ZK), Wd, U, 0.0, dw=WA.dw(A, "f00", 20.0))
    pruef(abs(b0["wand_w"]) < 1e-6 and b0["wandkonflikt_m"] > 0.1, f"ohne Anzug: Uhr nur auf der senkrechten Wand moeglich (Konflikt {b0['wandkonflikt_m']}, w {b0['wand_w']})")
    pruef(abs(b1["wandkonflikt_m"]) < 1e-6 and abs(b1["wand_w"] + WA.dw(A, "f00", 20.0) - w_soll("f00", 20.0)) < 1e-6, f"mit Anzug: Uhr um dw zurueck, nach Verziehen auf der Ebene (Konflikt {b1['wandkonflikt_m']})")
    pruef(bool(b1.get("gestalt_quelle")), "Uhr V3 traegt gestalt_quelle (Bilanz: vektor_fotomass statt katalog)")
# Tor wandebenen: Vergleich gegen gebaut MIT Anzug
import wandebenen as WEB
pruef(hasattr(WEB, "gebaut_mit_anzug"), "wandebenen.gebaut_mit_anzug (Tor vergleicht gegen die gebaute geneigte Wand)")
if hasattr(WEB, "gebaut_mit_anzug"):
    g = WEB.gebaut_mit_anzug(A, "f00", 0.0, 28.0); pruef(abs(g - w_soll("f00", 28.0)) < 1e-6, f"gebaut_mit_anzug f00 z28 {g:.3f}")
    g = WEB.gebaut_mit_anzug(A, "f02", 0.0, 28.0); pruef(abs(g) < 1e-9, "gebaut_mit_anzug f02 (Guard) = senkrecht")

# Stufe laeuft in der Kette mit -I (kein tools/ im Pfad): Absturz beim Import = ROT (13.12. Probe mit echten Daten: ModuleNotFoundError wand_anzug)
import subprocess
from pfade import temp_ordner
r_ = subprocess.run([sys.executable, "-I", os.path.join(T_, "wandebenen.py"), "--daten", temp_ordner("wa_"), "--aus", os.path.join(temp_ordner("wa_"), "x.json")], capture_output=True, text=True, cwd="/")
pruef(r_.returncode == 2 and "Traceback" not in r_.stderr, f"wandebenen.py mit -I startet (rc {r_.returncode}, Eingabe fehlt = 2){' ' + r_.stderr[-200:] if r_.returncode != 2 else ''}")
print("test_wand_anzug:", "GRUEN" if not fehler else f"ROT ({len(fehler)})")
sys.exit(1 if fehler else 0)
