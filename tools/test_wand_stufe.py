#!/usr/bin/env python3
"""test_wand_stufe.py - synthetisch (< 30 s): STUFENWAND (Ruecksprung ueber einem Gesims) aus Peilpunkten -> Wandprofil '1 Stufe' + Koerper gestuft mit waagrechtem Absatz.
Anlass (13.12.2026, Zweig wand-stufe-1213, Ursache anzug-ursache-1213): Foto-Peilung und Wolke zeigen an Nord/West eher eine Stufe als eine Gerade; tools/wand_anzug.py
konnte nur eine geneigte Ebene (Gerade) bauen. ROT mit dem alten Stand: Gerade/Ebene trifft die Stufenwand oben und unten um > 5 cm nicht.
Prueft: Modellwahl (senkrecht | gerade | 1 Stufe | 2 Stufen) per MSAC-BIC + Occam-Fenster; Bruch NUR auf einer Fotokante (Gesims-Oberkante, linien_auto);
Gegenproben: ohne Fotokante keine Stufe, Kante auf falscher Hoehe keine Stufe, Anzug-Wand bleibt 'gerade', lotrechte Wand 'senkrecht', Sprung unter 0,8 mm H0 keine
Stufe, zwei Kanten + zwei Spruenge = '2 Stufen'; Generator: Wand je Segment auf ihrer Lage, Absatz waagrecht (kein Keil), Gesims/Fenster folgen ihrem Segment,
Manifold gueltig. rc 0 = gruen."""
import os, sys
import numpy as np
T_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T_)
from manifold3d import Manifold as M, CrossSection
import wandebenen as WEB
import wand_anzug as WA

fehler = []
def pruef(ok, txt):
    print(("OK   " if ok else "ROT  ") + txt)
    if not ok: fehler.append(txt)

rng = np.random.default_rng(7)
FOTOS = [f"foto_{i:02d}" for i in range(40)]
def punkte(wf, n=140, z0=1.0, z1=29.0, rausch=0.02, ausreisser=0.08):
    """Peilpunkte wie wandebenen: u, z, w (+ Rauschen, 8 % Ausreisser vor der Wand = Eckquader/Fensterbank), je 3-8 Fotos."""
    P = []
    for _ in range(n):
        u = rng.uniform(-4, 4); z = rng.uniform(z0, z1); w = wf(z) + rng.normal(0, rausch)
        if rng.random() < ausreisser: w += rng.uniform(0.12, 0.4)
        P.append(dict(u=round(u, 3), z=round(z, 3), w=round(w, 4), fotos=list(rng.choice(FOTOS, rng.integers(3, 9), replace=False))))
    return P

GESIMS = [dict(z0=14.2, z1=14.5, u0=-5, u1=5, fotos=40, typ="gesims")]
stufe = lambda z: np.where(np.asarray(z) < 14.5, 0.0, -0.15)
P1 = punkte(stufe)

# --- ROT-Nachweis: Gerade/Ebene (alter Weg) trifft die Stufenwand nicht ---
U, Z, W = (np.array([p[k] for p in P1]) for k in ("u", "z", "w")); E = WEB.ebene_fit(U, Z, W)
d_alt = max(abs(WEB.ebene_w(E, 0.0, z) - float(stufe(z))) for z in (3.0, 13.0, 16.0, 28.0))
pruef(d_alt > 0.05, f"ROT-Nachweis: Ebene (Gerade) weicht von der Stufenwand bis {d_alt:.3f} m ab (> 0,05)")

# --- Modellwahl ---
Pr = WEB.wandprofil(P1, GESIMS)
pruef(Pr["modell"] == "1 Stufe", f"Stufenwand + Gesimskante -> Modell '{Pr['modell']}' (soll '1 Stufe'); BIC {[(k, c.get('bic')) for k, c in Pr['kandidaten'].items()]}")
if Pr.get("brueche"):
    pruef(abs(Pr["brueche"][0] - 14.5) < 1e-6, f"Bruch auf der Gesims-Oberkante z {Pr['brueche'][0]} (Fotokante, kein Raster)")
    pruef(abs(Pr["stufen"][0]["tiefe_m"] + 0.15) < 0.02 and Pr["stufen"][0]["art"] == "Ruecksprung", f"Ruecksprung {Pr['stufen'][0]['tiefe_m']:+.3f} m (soll -0,15)")
    pruef(all(s["fotos"] >= 3 and s["punkte"] >= WEB.PROFIL_MIN_SEG for s in Pr["segmente"]), "je Segment >= 3 Fotos und >= PROFIL_MIN_SEG Punkte")
    pruef(Pr.get("baubar") is True, "mit Fotokanten baubar")
pruef(Pr["punkte_auf_kanten_weg"] >= 0 and Pr["kanten_geprueft"], f"Punkte auf dem Gesims nicht als Wand gezaehlt ({Pr['punkte_auf_kanten_weg']} weg)")

Pr0 = WEB.wandprofil(P1, [])
pruef(not Pr0.get("brueche"), f"Gegenprobe ohne Fotokante: keine Stufe (Modell '{Pr0['modell']}') - nur bauen, was Fotokanten zeigen")
PrR = WEB.wandprofil(P1, None)
pruef(PrR.get("brueche") and abs(PrR["brueche"][0] - 14.5) < 0.6 and PrR.get("baubar") is False, f"Raster-Suche ohne Kantenpruefung findet den Bruch (z {PrR.get('brueche')}), aber baubar=False")
PrF = WEB.wandprofil(P1, [dict(z0=7.7, z1=8.0, u0=-5, u1=5, fotos=30)])
pruef(not PrF.get("brueche"), f"Gegenprobe Kante auf falscher Hoehe (z 8): keine Stufe (Modell '{PrF['modell']}')")
PrA = WEB.wandprofil(punkte(lambda z: 0.10 - 0.01 * np.asarray(z)), GESIMS)
pruef(PrA["modell"] == "gerade" and abs(PrA["c_z"] + 0.01) < 0.002, f"Gegenprobe Anzug-Wand (-10 mm/m) + Gesims: Modell '{PrA['modell']}' c_z {PrA.get('c_z')}")
PrS = WEB.wandprofil(punkte(lambda z: np.zeros_like(np.asarray(z, float)) - 0.05), GESIMS)
pruef(PrS["modell"] == "senkrecht" and abs(PrS["a"] + 0.05) < 0.01, f"Gegenprobe lotrechte Wand + Gesims: Modell '{PrS['modell']}' Lage {PrS.get('a')}")
PrK = WEB.wandprofil(punkte(lambda z: np.where(np.asarray(z) < 14.5, 0.0, -0.04), rausch=0.01), GESIMS)
pruef(not PrK.get("brueche"), f"Gegenprobe Sprung 4 cm (< 0,8 mm H0): keine Stufe (Modell '{PrK['modell']}'; {PrK['kandidaten']['1 Stufe'].get('grund')})")
K2 = GESIMS + [dict(z0=22.0, z1=22.3, u0=-5, u1=5, fotos=25, typ="band")]
Pr2 = WEB.wandprofil(punkte(lambda z: np.select([np.asarray(z) < 14.5, np.asarray(z) < 22.3], [0.0, -0.15], -0.30), n=200), K2)
pruef(Pr2["modell"] == "2 Stufen" and Pr2.get("brueche") == [14.5, 22.3], f"zwei Kanten + zwei Spruenge -> '{Pr2['modell']}' Brueche {Pr2.get('brueche')}")

# --- Generator: Koerper gestuft (wand_anzug.verziehen), Absatz waagrecht ---
ZK = 30.0
Wl = [dict(fassade="f00", n=[1.0, 0.0], o=[5.0, 0.0], w=0.0, c=5.0), dict(fassade="f02", n=[0.0, -1.0], o=[0.0, -5.0], w=0.0, c=5.0),
      dict(fassade="f01", n=[-1.0, 0.0], o=[-5.0, 0.0], w=0.0, c=5.0), dict(fassade="f03", n=[0.0, 1.0], o=[0.0, 5.0], w=0.0, c=5.0)]
TM = dict(gueltig=True, waende=Wl, ecken=[[5.0, -5.0], [5.0, 5.0], [-5.0, 5.0], [-5.0, -5.0]], wandkopf=dict(z=ZK))
WE = dict(seiten=dict(f00=dict(ebene=dict(a=0.0, b_u=0.0, c_z=0.0, z_ref=15.0, u_m=0.0, punkte_in_ebene=140, fotos_in_ebene=40, z_spanne=[1.0, 29.0]), punkte=P1, kette_w_gebaut=0.0)))
A = dict(zk=ZK, waende=WA.anzug_je_wand(WE, TM, dict(f00=GESIMS)))
r = A["waende"]["f00"]
pruef(r.get("ok") and r.get("modell") == "1 Stufe" and r.get("brueche") == [14.5], f"wand_anzug: f00 aktiv als Stufenwand ({r.get('modell')}, {r.get('grund')})")
A_e = dict(zk=ZK, waende=WA.anzug_je_wand(dict(seiten=dict(f00=dict(WE["seiten"]["f00"], punkte=None))), TM))
pruef(A_e["waende"]["f00"].get("modell") == "ebene", "ohne Punkte (alte JSON): Ebene wie bisher")

koerper = M.extrude(CrossSection([TM["ecken"]]), ZK)
koerper = koerper + M.cube((0.2, 6.0, 0.4)).translate((5.0 - 0.01, -3.0, 20.0)) - M.cube((0.5, 0.6, 2.0)).translate((4.6, 2.4, 10.0)) - M.cube((0.5, 0.6, 2.0)).translate((4.6, -1.0, 24.0))

def wand_x(m, y, z):
    """x der aeussersten Flaeche bei (y, z) (Strahl von +x; Dreiecks-Probe ohne rtree)."""
    me = m.to_mesh(); V = np.asarray(me.vert_properties)[:, :3]; T3 = V[np.asarray(me.tri_verts)]
    a, b, c = T3[:, 0, 1:], T3[:, 1, 1:], T3[:, 2, 1:]; p = np.array([y, z])
    v0, v1, v2 = b - a, c - a, p - a; den = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]; ok = np.abs(den) > 1e-12
    l1 = np.where(ok, (v2[:, 0] * v1[:, 1] - v1[:, 0] * v2[:, 1]) / np.where(ok, den, 1), -1); l2 = np.where(ok, (v0[:, 0] * v2[:, 1] - v2[:, 0] * v0[:, 1]) / np.where(ok, den, 1), -1)
    hit = ok & (l1 >= 0) & (l2 >= 0) & (l1 + l2 <= 1)
    if not hit.any(): return None
    x = T3[hit, 0, 0] + l1[hit] * (T3[hit, 1, 0] - T3[hit, 0, 0]) + l2[hit] * (T3[hit, 2, 0] - T3[hit, 0, 0])
    return float(x.max())

lu, lo = r["lagen"]
neu_alt = WA.verziehen(koerper, A_e)          # alter Weg (Ebene, hier lotrecht) - ROT gegen die Stufe
pruef(abs(wand_x(neu_alt, 0.0, 25.0) - (5.0 + lo)) > 0.05, f"ROT-Nachweis Generator: Ebenen-Weg baut z 25 bei {wand_x(neu_alt, 0.0, 25.0):.3f} statt {5.0 + lo:.3f}")
neu = WA.verziehen(koerper, A)
pruef(neu.status().name == "NoError" and neu.volume() > 0.9 * koerper.volume() and len(neu.decompose()) == 1, "Manifold nach dem Stufen-Verziehen gueltig, ein Koerper")
for z, soll in ((3.0, lu), (14.3, lu), (14.7, lo), (28.0, lo)):
    x = wand_x(neu, 0.0, z); pruef(x is not None and abs(x - (5.0 + soll)) < 0.003, f"f00 z{z}: Wand {x:.3f} = Segmentlage {5.0 + soll:.3f}")
x1, x2 = wand_x(neu, -4.0, 14.49), wand_x(neu, -4.0, 14.51)
pruef(abs(x1 - (5.0 + lu)) < 0.003 and abs(x2 - (5.0 + lo)) < 0.003, f"Absatz waagrecht: 1 cm unter/ueber dem Bruch {x1:.3f} / {x2:.3f} (kein Keil)")
x = wand_x(neu, 0.0, 20.2); pruef(x is not None and abs(x - (5.0 + lo + 0.19)) < 0.003, f"Gesims im oberen Segment haelt Abstand 0,19 m zur Wand ({x:.3f})")
x = wand_x(neu, -0.7, 25.0); pruef(x is not None and abs(x - (5.0 + lo - 0.4)) < 0.003, f"Fenster im oberen Segment folgt seiner Wand ({x:.3f}, soll {5.0 + lo - 0.4:.3f})")
x = wand_x(neu, 2.7, 11.0); pruef(x is not None and abs(x - (5.0 + lu - 0.4)) < 0.003, f"Fenster im unteren Segment bleibt auf der unteren Lage ({x:.3f})")
pruef(abs(WA.dw(A, "f00", 10.0) - lu) < 1e-9 and abs(WA.dw(A, "f00", 20.0) - lo) < 1e-9, "dw(z) = Segmentlage (Uhr/Traufpunkte rechnen mit derselben Funktion zurueck)")
q = WA.zurueck(np.array([[5.0 + lo + 0.3, 0.0, 20.0]]), A); pruef(abs((q + WA.verschiebung(q, A))[0, 0] - (5.0 + lo + 0.3)) < 1e-6, "zurueck() ueber dem Bruch exakt")

print("test_wand_stufe: " + ("GRUEN" if not fehler else f"ROT ({len(fehler)})"))
sys.exit(1 if fehler else 0)
