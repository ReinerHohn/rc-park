#!/usr/bin/env python3
"""test_wand_rahmen.py - synthetisch (< 10 s): RAHMENKIPPUNG ist kein Anzug (Nutzer 13.12.2026: "Modell steht lotrecht fuer den Druck; Rahmenkippung nicht als
Wandneigung bauen; der Fotoabgleich muss die Kippung mitrechnen").
Lot-Tor (tools/lot_wandneigung.py) misst eine gemeinsame Kippung t des Kamerarahmens; eine lotrechte Wand mit Aussennormale n erscheint dort mit Neigung t.n.
ROT im alten Stand: Wandprofil auf den Rohpunkten waehlt 'gerade' mit Anzug = t.n (Kippung als Wandneigung gebaut).
Prueft: (1) Profilwahl im Lotrahmen (lotrechte Wand -> 'senkrecht', Stufe + Kippung -> '1 Stufe', echter Anzug bleibt Anzug); (2) Bau im Kamerarahmen der Kette =
Profil + k (z - z0) (Fotoabgleich ohne Aenderung im selben Rahmen wie die Kameras), auch fuer Waende ohne Peilung; (3) lot_drehung dreht den Kamerarahmen-Koerper
lotrecht (Druck): Wand senkrecht bis 1 mm, Stufe bleibt waagrecht; (4) ohne Lot-Messung alles wie bisher; (5) druckteile_auto kennt --lot. rc 0 = gruen."""
import os, sys, json
import numpy as np
T_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T_)
from manifold3d import Manifold as M, CrossSection
import wand_anzug as WA
from pfade import temp_ordner

fehler = []
def pruef(ok, txt):
    print(("OK   " if ok else "ROT  ") + txt)
    if not ok: fehler.append(txt)

rng = np.random.default_rng(3); FOTOS = [f"f{i:02d}" for i in range(30)]
ZK = 30.0; Z0 = 15.0
TV = (-0.006, -0.004)                                    # Rahmenkippung m/m (Spitze wandert nach -x/-y)
def punkte(w_lot, k, n=140):
    P = []
    for _ in range(n):
        z = rng.uniform(1, 29); P.append(dict(u=round(rng.uniform(-4, 4), 3), z=round(z, 3), w=round(float(w_lot(z)) + k * (z - Z0) + rng.normal(0, 0.015), 4),
                                              fotos=list(rng.choice(FOTOS, 5, replace=False))))
    return P

Wl = [dict(fassade="f00", n=[1.0, 0.0], o=[5.0, 0.0], w=0.0, c=5.0), dict(fassade="f02", n=[0.0, -1.0], o=[0.0, -5.0], w=0.0, c=5.0),
      dict(fassade="f01", n=[-1.0, 0.0], o=[-5.0, 0.0], w=0.0, c=5.0), dict(fassade="f03", n=[0.0, 1.0], o=[0.0, 5.0], w=0.0, c=5.0)]
TM = dict(gueltig=True, waende=Wl, ecken=[[5.0, -5.0], [5.0, 5.0], [-5.0, 5.0], [-5.0, -5.0]], wandkopf=dict(z=ZK))
k = {f: float(np.dot(TV, w["n"])) for f, w in ((w["fassade"], w) for w in Wl)}
GES = [dict(z0=14.2, z1=14.5, u0=-5, u1=5, fotos=30, typ="gesims")]
EB = dict(a=0.0, b_u=0.0, c_z=0.0, z_ref=15.0, u_m=0.0, punkte_in_ebene=140, fotos_in_ebene=30, z_spanne=[1.0, 29.0])
WE = dict(seiten=dict(
    f00=dict(ebene=EB, punkte=punkte(lambda z: -0.05, k["f00"]), kette_w_gebaut=0.0),                                  # lotrecht
    f03=dict(ebene=EB, punkte=punkte(lambda z: np.where(z < 14.5, 0.0, -0.15), k["f03"]), kette_w_gebaut=0.0),           # Stufe
    f01=dict(ebene=EB, punkte=punkte(lambda z: -0.010 * (z - Z0), k["f01"]), kette_w_gebaut=0.0)))                     # echter Anzug -10 mm/m
KA = dict(f03=GES)

# --- ROT-Nachweis: ohne Lotrahmen wird die Kippung zum Anzug ---
A0 = dict(zk=ZK, waende=WA.anzug_je_wand(WE, TM, KA))
r0 = A0["waende"]["f00"]
pruef(r0.get("modell") == "gerade" and abs(r0["c_z"] - k["f00"]) < 0.0015, f"ROT-Nachweis alter Weg: lotrechte Wand f00 als '{r0.get('modell')}' Anzug {r0.get('c_z')} (= Kippung {k['f00']})")

d = temp_ordner("test_wand_rahmen_"); os.makedirs(os.path.join(d, "audit"), exist_ok=True)
json.dump(dict(rc=0, t_cm_m=[TV[0] * 100, TV[1] * 100], betrag_cm_m=0.72, sigma_cm_m=0.2, anzug_cm_m=0.0), open(os.path.join(d, "audit", "lot_wandneigung.json"), "w"))
LOT = WA.lot_laden(d) if hasattr(WA, "lot_laden") else None
pruef(LOT is not None and abs(LOT["t"][0] - TV[0]) < 1e-9, f"lot_laden liest t (m/m) aus audit/lot_wandneigung.json: {LOT}")
A = dict(zk=ZK, waende=WA.anzug_je_wand(WE, TM, KA, LOT) if LOT else {})
R = A["waende"]
if R:
    pruef(R["f00"].get("modell") == "senkrecht" and abs(R["f00"]["a"] + 0.05) < 0.01, f"f00 lotrechte Wand im Lotrahmen 'senkrecht' (Lage {R['f00'].get('a')}), Kippung k {R['f00'].get('rahmen_k')}")
    pruef(R["f03"].get("modell") == "1 Stufe" and R["f03"].get("brueche") == [14.5], f"f03 Stufe + Kippung -> '{R['f03'].get('modell')}' Bruch {R['f03'].get('brueche')}")
    pruef(R["f01"].get("modell") == "gerade" and abs(R["f01"]["c_z"] + 0.010) < 0.002, f"f01 echter Anzug bleibt: '{R['f01'].get('modell')}' {R['f01'].get('c_z')}")
    pruef(not R["f02"].get("ok") and abs(R["f02"].get("rahmen_k", 0) - k["f02"]) < 1e-9, f"f02 ohne Peilung: nur Rahmenkippung {R['f02'].get('rahmen_k')}")
    for f in ("f00", "f02"):
        for z in (2.0, 28.0):
            soll = (float(R[f]["a"]) if R[f].get("ok") else 0.0) + k[f] * (z - Z0)
            pruef(abs(WA.dw(A, f, z) - soll) < 1e-6, f"Bau im Kamerarahmen {f} z{z:.0f}: dw {WA.dw(A, f, z):+.4f} = Profil + Kippung {soll:+.4f}")

    koerper = M.extrude(CrossSection([TM["ecken"]]), ZK)
    neu = WA.verziehen(koerper, A)
    V = np.asarray(neu.to_mesh().vert_properties)[:, :3]
    def xmax(Vv, z, tol=0.02): s = np.abs(Vv[:, 2] - z) < tol; return float(Vv[s, 0].max()) if s.any() else None
    pruef(abs(xmax(V, 0.0) - (5.0 + R["f00"]["a"] + k["f00"] * (0 - Z0))) < 0.003 and abs(xmax(V, ZK) - (5.0 + R["f00"]["a"] + k["f00"] * (ZK - Z0))) < 0.003,
          f"Koerper im Kamerarahmen: f00 lehnt mit der Kippung ({xmax(V, 0.0):.3f} -> {xmax(V, ZK):.3f})")
    Rl = WA.lot_drehung(LOT); Vl = V @ Rl.T
    ec = (V[:, 0] > 4.0) & (V[:, 1] > 0.0); e0 = ec & (V[:, 2] < 0.01); e1 = ec & (V[:, 2] > ZK - 0.01)     # Ecke f00/f03: unten und oben (gleiche Ecke)
    x0, x1 = float(Vl[e0, 0].mean()), float(Vl[e1, 0].mean())
    pruef(abs(x0 - x1) < 0.001, f"lot_drehung: f00 im Lotrahmen senkrecht (Ecke x {x0:.4f} unten / {x1:.4f} oben)")
    a_ = np.array([TV[0], TV[1], 1.0]); a_ /= np.linalg.norm(a_); pruef(np.allclose(Rl @ a_, [0, 0, 1], atol=1e-9), "lot_drehung bildet die gekippte Rahmenachse auf die Lotachse ab")

os.environ["RCPARK_RAHMEN_KIPPUNG"] = "aus"
pruef(not hasattr(WA, "lot_laden") or WA.lot_laden(d) is None, "RCPARK_RAHMEN_KIPPUNG=aus -> keine Kippung (Vergleichsvariante)")
os.environ.pop("RCPARK_RAHMEN_KIPPUNG")
pruef("--lot" in open(os.path.join(T_, "druckteile_auto.py")).read(), "druckteile_auto --lot: Druck lotrecht")

print("test_wand_rahmen: " + ("GRUEN" if not fehler else f"ROT ({len(fehler)})"))
sys.exit(1 if fehler else 0)
