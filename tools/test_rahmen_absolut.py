#!/usr/bin/env python3
"""test_rahmen_absolut.py - Befund TOR80 (04.12.2026): Tore, die Kamerarahmen-Masse gegen absolute Quellen (DOM1-Laser, DGM1, LoD2) halten, muessen den
Rahmenmassstab k aus dem Entscheidungsregister (tools/entscheidungen.json 'massstab') anwenden - k wirkt auf die Hoehe UEBER DEM BODEN (Bodenbezug boden_dgm1).
Lauf 1204g: dach_punkte.laser_tor ohne k -> Median +1,246 m (rot), mit k ~0 -> Punktedach wurde nie gewaehlt.
Synthetisch, ohne Daten (< 2 s):
  A Dach im Kamerarahmen um 1/k zu gross (Hoehe und Grundriss), Laser = Wahrheit -> laser_tor NICHT rot, |Median| klein (vorher ROT).
  B Gegenprobe: Dach (k-korrekt) echt 1,2 m zu hoch -> bleibt ROT.
  C Bodenbezug: Rahmenboden 0,3 m zu tief (boden_dgm1 versatz -0,3) -> nach Bezug gruen; ohne Bezug wuerde das Dach 0,3 m zu tief stehen.
  D viele Varianten in EINEM Test (Dachhoehe 12..45 m, Achse verschoben): Median nach k immer |.| < 0,1.
  E Register: k kommt aus entscheidungen.json (nie hart codiert), abweichendes k bricht ab; Quelltext-Beweis: keine Zahl 0,96../0,97.. in rahmen_absolut.py/dach_punkte.py.
  F Hilfsfunktion: hoehe_absolut/punkte_absolut = Umkehrung von rahmen-Erzeugung (Rundreise)."""
import os, sys, re, json, tempfile
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dach_punkte as DP
import entscheidungen as E

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text)
    if not ok: F.append(text)


K = float(E.wert("massstab", "k"))


def wahres_dach(zt, hoch, H=6.0, mitte=(0.0, 0.0)):
    m = np.array(mitte, float); eck = [np.array([m[0] + sx * H, m[1] + sy * H, zt]) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    return DP.ringe(eck, m, [(1.0, zt), (0.6, zt + 0.45 * hoch), (0.25, zt + hoch)])


def in_kamerarahmen(ringe_, k, boden=0.0):
    """Wahrheit -> Kamerarahmen: alles um 1/k zu gross (um die Achse bzw. den Boden), Rahmenboden um 'boden' versetzt (boden_dgm1 versatz_m)."""
    A = np.asarray(ringe_[0], float)[:, :2].mean(0)
    return [[[A[0] + (x - A[0]) / k, A[1] + (y - A[1]) / k, z / k + boden] for x, y, z in R] for R in ringe_]


def laser(ringe_, mitte=(0.0, 0.0)):
    lp = [(x, y, DP.dach_hoehe(ringe_, x, y)) for x in np.arange(mitte[0] - 6.5, mitte[0] + 6.6, 1.0) for y in np.arange(mitte[1] - 6.5, mitte[1] + 6.6, 1.0)]
    return [q for q in lp if q[2] is not None]


def main():
    try:
        import rahmen_absolut as RA
    except Exception as e:
        pruef(False, f"tools/rahmen_absolut.py fehlt/kaputt ({e}) - gemeinsame Hilfsfunktion Kamerarahmen -> Absolut"); RA = None
    W = wahres_dach(30.0, 7.0); lp = laser(W)
    B0 = RA.bezug(None, "test A") if RA else None
    # A: Dach um 1/k zu gross, Laser wahr -> nicht rot
    a = DP.laser_tor(in_kamerarahmen(W, K), lp, bezug=B0) if RA else DP.laser_tor(in_kamerarahmen(W, K), lp)
    pruef(not a["rot"] and a.get("median_m") is not None and abs(a["median_m"]) < 0.1, f"A Kamerarahmen 1/k zu gross, Laser wahr -> gruen, |Median| < 0,1 ({a})")
    pruef(a.get("k") == K and a.get("median_ohne_k_m") is not None and a["median_ohne_k_m"] > 0.5, f"A Bericht nennt k {a.get('k')} und Median ohne k {a.get('median_ohne_k_m')}")
    # B: Gegenprobe - echt 1,2 m zu hoch (k-korrekt) -> rot
    Wh = [[[x, y, z + 1.2] for x, y, z in R] for R in W]
    b = DP.laser_tor(in_kamerarahmen(Wh, K), lp, bezug=B0) if RA else DP.laser_tor(in_kamerarahmen(Wh, K), lp)
    pruef(b["rot"] and abs(b["median_m"] - 1.2) < 0.15, f"B Gegenprobe: Dach echt 1,2 m zu hoch -> ROT ({b})")
    if RA is None: print(f"{len(F)} FEHLER"); return 1
    # C: Bodenbezug aus boden_dgm1.json
    with tempfile.TemporaryDirectory() as au:
        json.dump(dict(werkzeug="boden_dgm1.py", urteil="ROT", versatz_m=-0.3, n=200), open(os.path.join(au, "boden_dgm1.json"), "w"))
        Bc = RA.bezug(au, "test C"); c = DP.laser_tor(in_kamerarahmen(W, K, boden=-0.3), lp, bezug=Bc); c0 = DP.laser_tor(in_kamerarahmen(W, K, boden=-0.3), lp, bezug=B0)
        pruef(Bc["boden_m"] == -0.3 and "boden_dgm1" in Bc["boden_quelle"], f"C Bodenbezug gelesen: {Bc['boden_m']} ({Bc['boden_quelle'][:60]})")
        pruef(abs(c["median_m"]) < 0.1 and c0["median_m"] < -0.2, f"C mit Bodenbezug {c['median_m']} m, ohne {c0['median_m']} m")
    pruef(B0["boden_m"] == 0.0 and B0["boden_quelle"].startswith("ANNAHME"), f"C ohne boden_dgm1.json: Boden 0 als ANNAHME sichtbar ({B0['boden_quelle'][:70]})")
    # D: viele Varianten
    schlecht = []
    for zt in (12.0, 20.0, 30.0, 38.0, 45.0):
        for mitte in ((0.0, 0.0), (-2.2, 15.3), (40.0, -25.0)):
            Wv = wahres_dach(zt, 6.0, mitte=mitte); r = DP.laser_tor(in_kamerarahmen(Wv, K), laser(Wv, mitte), bezug=B0)
            if r["rot"] or abs(r["median_m"]) >= 0.1: schlecht.append((zt, mitte, r["median_m"]))
    pruef(not schlecht, f"D 15 Varianten (Traufe 12..45 m, 3 Achslagen): alle |Median| < 0,1 nach k ({schlecht})")
    # E: Register, kein hartes k
    pruef(abs(B0["k"] - K) < 1e-12 and "entscheidungen" in B0["k_quelle"], f"E k aus dem Register: {B0['k']} ({B0['k_quelle'][:60]})")
    with tempfile.TemporaryDirectory() as t:
        R = json.load(open(E.REGISTER)); R["entscheidungen"]["massstab"]["k"] = 1.05; p = os.path.join(t, "reg.json"); json.dump(R, open(p, "w"))
        os.environ["RCPARK_ENTSCHEIDUNGEN"] = p
        try: RA.bezug(None, "test E", k=K); pruef(False, "E anderes k als Register muss abbrechen")
        except E.EntscheidungVerletzt: pruef(True, "E k abweichend vom Register -> EntscheidungVerletzt")
        finally: os.environ.pop("RCPARK_ENTSCHEIDUNGEN", None)
    for f in ("rahmen_absolut.py", "dach_punkte.py"):
        src = "\n".join(l.split("#")[0] for l in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), f)) if not l.lstrip().startswith(("#",)))
        src = re.sub(r'"""[\s\S]*?"""', "", src)
        pruef(not re.search(r"0[.,]9[5-8]\d", src), f"E Quelltext {f}: kein hart codiertes k")
    # F: Rundreise
    P = np.array([[1.0, 2.0, 30.0], [-3.0, 4.0, 0.5]]); Bx = dict(B0, boden_m=-0.2)
    Pr = np.array([[0.0 + x / K, 0.0 + y / K, z / K - 0.2] for x, y, z in P]); Pa = RA.punkte_absolut(Pr, Bx, mitte=(0.0, 0.0))
    pruef(np.allclose(Pa, P, atol=1e-9), f"F punkte_absolut ist die Umkehrung der Rahmen-Erzeugung ({np.round(Pa - P, 6).tolist()})")
    pruef(abs(RA.hoehe_absolut(30.0 / K - 0.2, Bx) - 30.0) < 1e-9, "F hoehe_absolut: Hoehe ueber Boden x k")
    print("ALLE OK" if not F else f"{len(F)} FEHLER"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
