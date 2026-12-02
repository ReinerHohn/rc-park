#!/usr/bin/env python3
"""test_gewaende_werkstein.py - KET51 (02.12.2026): Gewaende der Fenster f03/f03_2/f01 kamen in Kette 1201e ZACKIG heraus (Rille 0,07 m entlang der
Farbmasken-Kontur: schraege Zacken, Kerben, Spitzen - Ring aus Zacken im Detailbild). V3 baut Bauteile als Vektor (Baukasten Werkstein); ein Steingewaende
besteht aus Quaderlagen mit lotrechten Stossflaechen und waagrechten Lagerfugen.
Pruefgroessen des Umrisses (2D, Meter): Anteil SCHRAEGER Kantenlaenge (> 1 Grad gegen waagrecht/lotrecht) und Zahl der Kanten KUERZER als das Druckmindestmass
(0,8 mm H0 = 0,07 m; nicht druckbar = Zacke). Werkstein-Umriss: beides 0; Flaeche innerhalb WERKSTEIN_FLAECHE_TOL; Loch bleibt im Umriss.
  1. synthetisch: Ohrengewaende (3 Lagen) + Rauschen 2 cm + Spitze/Kerbe -> Werkstein-Umriss = die 3 Lagen (+-d/2), keine Zacke.
  2. echte Daten tools/testdata/gewaende_umriss_1201e.json (Kette 1201e): f03, f03_2, f01 (und Tuer f04) -> 0 schraeg, 0 kurze Kanten, Flaeche +-15 %, Loch drin.
     ROTE PROBE: der Rohumriss (= alter Bau, RCPARK_GEWAENDE_WERKSTEIN=0) hat schraege Kanten und Zacken.
  3. Guard: selbstschneidender / flaechenloser Umriss -> None (Rohumriss bleibt, Bericht 'werkstein.gebaut' False).
"""
import os, sys, json, math
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); T = os.path.join(os.path.dirname(HIER), "tools"); sys.path.insert(0, T)
import bauteile as BT

D = 0.8 * 87 / 1000.0
FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)


def kanten(P):
    """-> (Anteil schraeger Kantenlaenge, Zahl Kanten < D - 1 mm)."""
    L = schr = 0.0; kurz = 0
    for i in range(len(P)):
        a, b = np.array(P[i], float), np.array(P[(i + 1) % len(P)], float); l = float(np.linalg.norm(b - a))
        if l < 1e-9: continue
        w = math.degrees(math.atan2(abs(b[1] - a[1]), abs(b[0] - a[0]))); L += l
        if min(w, 90 - w) > 1.0: schr += l
        if l < D - 1e-3: kurz += 1
    return schr / max(L, 1e-9), kurz


def flaeche(P):
    return 0.5 * abs(sum(P[i][0] * P[(i + 1) % len(P)][1] - P[(i + 1) % len(P)][0] * P[i][1] for i in range(len(P))))


def innen(P, u, z):
    c = False
    for i in range(len(P)):
        (a, b), (e, f) = P[i], P[(i + 1) % len(P)]
        if (b > z) != (f > z) and u < (e - a) * (z - b) / (f - b) + a: c = not c
    return c


def main():
    rng = np.random.default_rng(3)
    print("1. synthetisch: Ohrengewaende")
    # Lagen: unten 0..0,4 breit -0,2..1,2; Mitte 0,4..1,6 -0,05..1,05; oben 1,6..2,0 -0,3..1,3 (Ohren)
    soll = [(-0.2, 1.2, 0.0, 0.4), (-0.05, 1.05, 0.4, 1.6), (-0.3, 1.3, 1.6, 2.0)]
    P = [[-0.2, 0.0], [1.2, 0.0], [1.2, 0.4], [1.05, 0.4], [1.05, 1.6], [1.3, 1.6], [1.3, 2.0], [-0.3, 2.0], [-0.3, 1.6], [-0.05, 1.6], [-0.05, 0.4], [-0.2, 0.4]]
    dicht = []                                                               # Kontur wie aus der Farbmaske: dicht, verrauscht, eine Spitze, eine Kerbe
    for i in range(len(P)):
        a, b = np.array(P[i]), np.array(P[(i + 1) % len(P)])
        for t in np.linspace(0, 1, 8, endpoint=False): dicht.append(list(a + t * (b - a) + rng.normal(0, 0.01, 2)))
    dicht.insert(40, [1.45, 1.0]); dicht.insert(70, [0.5, 1.95])
    s0, k0 = kanten(dicht)
    Q, ber = BT.werkstein_umriss(dicht, D)
    pruef(Q is not None, f"Werkstein-Umriss gebaut: {ber}")
    if Q:
        s1, k1 = kanten(Q)
        pruef(s0 > 0.3 and k0 > 10, f"ROTE PROBE Rohkontur zackig: schraeg {s0:.0%}, {k0} Kanten < {D:.2f} m")
        pruef(s1 == 0 and k1 == 0, f"Werkstein: schraeg {s1:.0%}, {k1} kurze Kanten, {len(Q)} Punkte")
        uu = sorted({round(p[0], 2) for p in Q}); zz = sorted({round(p[1], 2) for p in Q})
        pruef(len(uu) <= 6 and len(zz) <= 4, f"3 Lagen: u-Werte {uu}, z-Werte {zz}")
        pruef(all(any(abs(x - s) <= D / 2 for x in uu) for s in (-0.3, -0.2, -0.05, 1.05, 1.2, 1.3)), "Ohren-Kanten +-d/2 getroffen")
        pruef(abs(flaeche(Q) - flaeche(P)) < 0.05 * flaeche(P), f"Flaeche {flaeche(P):.3f} -> {flaeche(Q):.3f}")

    print("2. echte Daten Kette 1201e")
    E = json.load(open(os.path.join(T, "testdata", "gewaende_umriss_1201e.json")))["eintraege"]
    for e in E:
        R = e["umriss"]; s0, k0 = kanten(R)
        G = BT.gewaende_vektor(dict(umriss=R), D); Q = G["umriss"]; s1, k1 = kanten(Q)
        mitte = (0.5 * (e["u0"] + e["u1"]), 0.5 * (e["z0"] + e["z1"]))
        pruef(G.get("werkstein", {}).get("gebaut") and s1 == 0 and k1 == 0, f"{e['zone']}: Werkstein schraeg {s1:.0%}, {k1} kurze Kanten ({len(R)} -> {len(Q)} Punkte); roh schraeg {s0:.0%}, {k0} kurz")
        pruef(s0 > 0 or k0 > 0, f"{e['zone']}: ROTE PROBE Rohumriss (alter Bau) zackig")
        pruef(abs(flaeche(Q) - flaeche(R)) <= BT.WERKSTEIN_FLAECHE_TOL * flaeche(R) and innen(Q, *mitte), f"{e['zone']}: Flaeche {flaeche(R):.2f} -> {flaeche(Q):.2f} m2, Lochmitte im Umriss")
    os.environ["RCPARK_GEWAENDE_WERKSTEIN"] = "0"
    pruef(BT.gewaende_vektor(dict(umriss=E[0]["umriss"]), D)["umriss"] == E[0]["umriss"], "RCPARK_GEWAENDE_WERKSTEIN=0 -> Rohumriss (alter Bau)")
    del os.environ["RCPARK_GEWAENDE_WERKSTEIN"]

    print("3. Guard")
    G = BT.gewaende_vektor(dict(umriss=[[0, 0], [1, 1], [1, 0], [0, 1]]), D)            # Schleife (Achter): Flaeche 0 mit NonZero? -> entartet oder Guard
    pruef(G["umriss"] == [[0, 0], [1, 1], [1, 0], [0, 1]] or G.get("werkstein", {}).get("gebaut"), f"Achter-Umriss: Rohumriss behalten oder sauber gebaut ({G.get('werkstein')})")
    G = BT.gewaende_vektor(dict(umriss=[[0, 0], [1, 0], [2, 0]]), D)
    pruef(G["umriss"] == [[0, 0], [1, 0], [2, 0]] and not G.get("werkstein", {}).get("gebaut", False), f"flaechenlos -> Rohumriss, Bericht {G.get('werkstein')}")
    print(f"test_gewaende_werkstein: {'FEHLER ' + str(len(FEHLER)) if FEHLER else 'alle ok'}")
    return 1 if FEHLER else 0


if __name__ == "__main__": sys.exit(main())
