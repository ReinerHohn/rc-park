#!/usr/bin/env python3
"""test_boden_dgm1.py - fester synthetischer Test fuer tools/boden_dgm1.py (Z-NULL-TOR) und den BELEGTEN Hoehenbezug in tools/hand_vergleich.py (25.11.2026).
Befund 1122zd: hand_vergleich zog den Median der Handabweichungen (+0,41 m) als 'Bezug' ab - zirkulaer, die Kette hiess damit 8/11. Unabhaengig belegt (Strassenboden
gegen DGM1): Kette -0,14, Handrahmen schwab_v3 -0,32 -> nur +0,14 m sind z-Null, 7/11. Faelle:
 1  Wolke 0,40 m unter DGM1, dazu je Zelle ein DICHTERER Autoblock 0,8 m ueber dem Boden -> Versatz -0,40 (unterste Spitze, nicht der Modus), rc 3 (Z-NULL DANEBEN).
 2  Wolke 0,05 m unter DGM1 -> rc 0 PASST.  3  Zellen unter Gebaeuden (DOM1 >> DGM1) zaehlen nicht.  4  zu wenig Zellen -> rc 2 NICHT PRUEFBAR.
 5  paar(): gemeinsame Zellen, Differenz -0,35, DGM1-Fehler faellt heraus.
 6  hand_vergleich: belegter Bezug aus beiden Bodenberichten (nicht der Median der Handwerte), eigenes Urteil; ohne Bodenbericht 'NICHT BELEGT'.
< 5 s, numpy."""
import os, sys, json, tempfile, subprocess
import numpy as np

H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import boden_dgm1 as BD

fehler = []
OBJ = dict(rahmen=dict(mitte_utm=[1000.0, 2000.0], xhat_utm=[1.0, 0.0], yhat_utm=[0.0, 1.0], gelaende=100.0), rahmen_wand=dict(u0=-5, u1=5, v0=-5, v1=5))


def hoehe(E, N, art):
    E, N = np.asarray(E, float), np.asarray(N, float); g = 100.0 + 0.02 * (E - 1000.0)        # leicht geneigtes Gelaende
    if art == "dgm1": return g
    return np.where((np.abs(E - 1000.0) < 6) & (np.abs(N - 2000.0) < 6), g + 20.0, g)       # DOM1: Turm 12 x 12 m, sonst offener Boden


def wolke(dz, auto=True, ring=(6.0, 30.0), rng=np.random.default_rng(1)):
    P = []
    for x in np.arange(-30.5, 31, 1.0):
        for y in np.arange(-30.5, 31, 1.0):
            if not (ring[0] <= np.hypot(x, y) < ring[1]): continue
            n = 60; g = 0.02 * x
            P.append(np.c_[x + rng.uniform(-0.45, 0.45, n), y + rng.uniform(-0.45, 0.45, n), g + dz + rng.normal(0, 0.02, n)])
            if auto: P.append(np.c_[x + rng.uniform(-0.45, 0.45, 2 * n), y + rng.uniform(-0.45, 0.45, 2 * n), g + dz + 0.8 + rng.normal(0, 0.02, 2 * n)])
    P.append(np.c_[np.zeros(500), np.zeros(500), np.full(500, 30.0)])         # Turm (unter Gebaeude, zaehlt nicht)
    return np.vstack(P)


Z1 = BD.zellen(wolke(-0.40), OBJ, hoehe=hoehe); E1, rc1 = BD.bericht(Z1)
if rc1 != 3 or abs(E1["versatz_m"] + 0.40) > 0.03: fehler.append(f"1: Wolke -0,40 m mit Autos -> {E1.get('versatz_m')} rc {rc1} (erwartet -0,40 rc 3)")
Z2 = BD.zellen(wolke(-0.05, auto=False), OBJ, hoehe=hoehe); E2, rc2 = BD.bericht(Z2)
if rc2 != 0 or abs(E2["versatz_m"] + 0.05) > 0.03: fehler.append(f"2: Wolke -0,05 m -> {E2.get('versatz_m')} rc {rc2} (erwartet PASST)")
Z3 = BD.zellen(wolke(-0.05, auto=False, ring=(0.0, 6.0)), OBJ, hoehe=hoehe, ring=(0.0, 6.0))
if any(abs(e - 1000) < 6 and abs(n - 2000) < 6 for e, n, _ in Z3): fehler.append("3: Zelle unter dem Turm (DOM1 >> DGM1) gezaehlt")
E4, rc4 = BD.bericht(Z1[:5])
if rc4 != 2: fehler.append(f"4: 5 Zellen -> rc {rc4} (erwartet 2 NICHT PRUEFBAR)")
p5 = BD.paar(E1, E2)
if not p5 or abs(p5["versatz_m"] + 0.35) > 0.03 or p5["gemeinsame_zellen"] < 100: fehler.append(f"5: paar -> {p5}")

with tempfile.TemporaryDirectory() as T:            # 6: hand_vergleich - Hoehen der Kette 0,5 m ueber der Hand, belegter Bezug 0,35 m (Boeden -0,05 / -0,40)
    os.makedirs(os.path.join(T, "audit")); oj = os.path.join(T, "objekt.json"); json.dump({}, open(oj, "w"))
    json.dump(dict(quelle="test", bauteile=[dict(bauteil="treppenturm", masse=dict(radius=1.5, traufe=11.0), toleranz_m=0.2),
                                            dict(bauteil="laterne", masse=dict(spitze_z=50.0, krempe_z=47.5), toleranz_m=0.2)]), open(os.path.join(T, "referenz_hand.json"), "w"))
    json.dump(dict(haufen=[dict(punkte=100, form="rund", kreis=dict(x=0, y=0, r=1.5), kasten=[0, 0, 1, 1, 1, 11.5])]), open(os.path.join(T, "audit", "koerper_auto.json"), "w"))
    sch = [[37.0 + 0.5 * i, -1.0, 1.0, -1.0, 1.0, 100] for i in range(28)]
    json.dump(dict(scheiben=sch, wand_halb=[5.0, 5.0], schritt=0.5, spitze_foto=dict(gueltig=True, spitze_z=50.5, krempe_z=48.0)), open(os.path.join(T, "audit", "dach_profil.json"), "w"))
    def lauf(*extra):
        r = subprocess.run([sys.executable, os.path.join(H, "hand_vergleich.py"), oj, *extra], capture_output=True, text=True)
        return r.stdout + r.stderr, json.load(open(os.path.join(T, "audit", "hand_vergleich.json")))
    out0, J0 = lauf()
    if J0.get("hoehenbezug_belegt") is not None or "HOEHENBEZUG NICHT BELEGT" not in out0: fehler.append("6a: ohne Bodenbericht muss 'NICHT BELEGT' stehen, kein belegter Bezug")
    json.dump(E2, open(os.path.join(T, "audit", "boden_dgm1.json"), "w")); rf = os.path.join(T, "boden_ref.json"); json.dump(E1, open(rf, "w"))
    out1, J1 = lauf("--boden-referenz", rf); hb = J1.get("hoehenbezug_belegt") or {}
    if abs((hb.get("wert_m") or 0) - 0.35) > 0.03: fehler.append(f"6b: belegter Bezug {hb.get('wert_m')} statt +0,35 (Kette -0,05 minus Referenz -0,40)")
    if J1.get("passt") != 0: fehler.append(f"6c: absolut muessen beide FALSCH sein (Hoehen +0,5 m), passt {J1.get('passt')}")
    if J1.get("passt_bezug_belegt") != 2: fehler.append(f"6d: mit belegtem Bezug 0,35 (Rest 0,15 <= 0,2) muessen beide passen: {J1.get('urteile_bezug_belegt')}")
    if "HOEHENBEZUG BELEGT" not in out1: fehler.append("6e: Logzeile HOEHENBEZUG BELEGT fehlt")

if fehler: print("FEHLER test_boden_dgm1:\n  " + "\n  ".join(fehler)); sys.exit(1)
print("OK test_boden_dgm1: Z-Null-Tor (unterste Bodenspitze trotz Autos, Gebaeudezellen raus, nicht pruefbar), Paar, belegter Hoehenbezug im Handvergleich"); sys.exit(0)
