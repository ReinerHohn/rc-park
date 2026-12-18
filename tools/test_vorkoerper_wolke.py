#!/usr/bin/env python3
"""test_vorkoerper_wolke.py - Attrappen fuer tools/vorkoerper_wolke.py (Finder-Luecke M1, P0-C 18.12.2026) + bauteile.vorkoerper_aus_json(schichten).
Ohne GPU, ohne Fotos. Prueft die Lage-Stufe und die Urteilslogik:
  W0 glatte Wand mit Rauschen (Band) -> 0 Kandidaten (Nullkontrolle).
  W1 Kasten 0,6 x 0,8 x 3 m vor der Wand -> genau ein Kandidat je Stufe 1/2, Zone umfasst den Kasten, Art fehlt_koerper bei Beleg.
  W2 ganze Wand 0,35 m versetzt (Sockel/Wandlage) -> Art ebenenversatz, nie fehlt_koerper.
  W3 Koerper reicht bis an das Suchfenster (Nachbarhaus) -> Art offen; W3b Koerper + duenner Ast bis ans Fenster -> nicht offen.
  W4 flache Platte am Boden (Bordstein, 0,1 m hoch) -> kein Kandidat.
  U1 Koerperstimmen nur aus EINER Serie (Fahrrad/Passant) -> nicht belegt; U2 drei Fotos aus zwei Serien -> belegt; U3 Stoerer-Mehrheit -> stoerer.
  S1 vorkoerper_aus_json mit schichten: zwei Stufen -> Volumen = Summe der Prismen, z-Bereich stimmt; S2 Schalter OHNE_FUSSKOERPER=1 -> bitgleich.
Exit 0 = alle gruen.
"""
import os, sys, json, tempfile
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import vorkoerper_wolke as VW

fehler = []
def pruef(name, ok, info=""):
    print(("OK   " if ok else "FEHL ") + name + ("  " + info if info else ""))
    if not ok: fehler.append(name)

rng = np.random.default_rng(1); BAND = 0.25


def wand(n=60000, rausch=0.05):
    """Wand x = 0 (Normale +x), y 0..10, z 0..8; sd = x."""
    P = np.c_[rng.normal(0, rausch, n), rng.uniform(0, 10, n), rng.uniform(0, 8, n)]; return P


def kasten(x0, x1, y0, y1, z0, z1, n=20000):
    """Punkte auf der Oberflaeche eines Quaders (Wolke sieht nur Oberflaechen)."""
    P = np.c_[rng.uniform(x0, x1, n), rng.uniform(y0, y1, n), rng.uniform(z0, z1, n)]
    a = rng.integers(0, 3, n); s = rng.integers(0, 2, n)
    for i, (lo, hi) in enumerate([(x0, x1), (y0, y1), (z0, z1)]): P[a == i, i] = np.where(s[a == i], hi, lo)
    return P


def rand(s): return float(np.mean(s >= VW.OFFEN_ANTEIL * VW.VOR_MAX))


def lauf(P):
    sd = P[:, 0]; vor = sd > BAND; Pv = P[vor]; kl = np.zeros(len(Pv), int)
    return VW.kandidaten(Pv, sd[vor], BAND, kl), sd[vor]


K0, _ = lauf(wand())
pruef("W0 glatte Wand -> 0 Kandidaten", len(K0) == 0, "n=%d" % len(K0))

P1 = np.vstack([wand(), kasten(0.0, 0.8, 4.0, 4.6, 0.0, 3.0)]); K1, sd1 = lauf(P1)
st = {k["stufe"]: k for k in K1}
pruef("W1 Kasten -> je Stufe 1/2 genau ein Kandidat", sum(k["stufe"] == 1 for k in K1) == 1 and sum(k["stufe"] == 2 for k in K1) == 1, str([(k["stufe"], k["voxel"]) for k in K1]))
if 1 in st:
    z = st[1]; ok = z["min"][1] <= 4.05 and z["max"][1] >= 4.55 and z["min"][2] <= 0.1 and z["max"][2] >= 2.9 and z["max"][0] >= 0.75
    pruef("W1 Zone umfasst den Kasten (Lagegrenze)", ok, "min %s max %s" % (z["min"], z["max"]))
    e = dict(grund="belegt", ausladung_p90_m=float(np.percentile(sd1[z["idx"]], 90)))
    pruef("W1 Art fehlt_koerper bei Fotobeleg", VW.art(e, rand(sd1[z["idx"]]), BAND) == "fehlt_koerper", str(e))
    e2 = dict(grund="nicht_belegt", ausladung_p90_m=e["ausladung_p90_m"])
    pruef("W1b ohne Fotobeleg nur kandidat", VW.art(e2, rand(sd1[z["idx"]]), BAND) == "kandidat")

P2 = wand(); P2[:, 0] += 0.35; K2, sd2 = lauf(P2)
arten = {VW.art(dict(grund="belegt", ausladung_p90_m=float(np.percentile(sd2[k["idx"]], 90))), rand(sd2[k["idx"]]), BAND) for k in K2}
pruef("W2 versetzte Wand -> ebenenversatz, nie fehlt_koerper", "fehlt_koerper" not in arten and "ebenenversatz" in arten, str(arten))

P3 = np.vstack([wand(), kasten(0.0, 3.9, 1.0, 3.0, 0.0, 6.0, 40000)]); K3, sd3 = lauf(P3)
a3 = [VW.art(dict(grund="belegt", ausladung_p90_m=float(np.percentile(sd3[k["idx"]], 90))), rand(sd3[k["idx"]]), BAND) for k in K3 if k["stufe"] == 1]
pruef("W3 Koerper bis ans Suchfenster -> offen", a3 == ["offen"], str(a3))

P3b = np.vstack([wand(), kasten(0.0, 1.0, 1.0, 3.0, 0.0, 6.0, 40000), kasten(1.0, 3.9, 1.9, 2.1, 3.0, 3.2, 300)]); K3b, sd3b = lauf(P3b)
a3b = [VW.art(dict(grund="belegt", ausladung_p90_m=float(np.percentile(sd3b[k["idx"]], 90))), rand(sd3b[k["idx"]]), BAND) for k in K3b if k["stufe"] == 1]
pruef("W3b Koerper mit duennem Anhaengsel bis ans Fenster (Laterne/Ast) -> nicht offen", "offen" not in a3b and "fehlt_koerper" in a3b, str(a3b))

P4 = np.vstack([wand(), kasten(0.0, 1.5, 2.0, 8.0, 0.0, 0.1, 20000)]); K4, _ = lauf(P4)
pruef("W4 flache Bodenplatte -> kein Kandidat", len(K4) == 0, "n=%d" % len(K4))

def stimmen(foto, serie, k, m, frei=50, stoer=0): return dict(foto=foto, serie=serie, frei=frei, stoer=stoer, koerper=k, modell=m)
u1 = VW.urteil([stimmen("a1", "20261106", 40, 2), stimmen("a2", "20261106", 35, 1), stimmen("a3", "20261106", 30, 0), stimmen("b1", "20261123", 2, 30)])
pruef("U1 Koerper nur in einer Serie -> nicht belegt", u1["grund"] != "belegt", str(u1["grund"]))
u2 = VW.urteil([stimmen("a1", "20261106", 40, 2), stimmen("a2", "20261106", 35, 1), stimmen("b1", "20261123", 30, 3)])
pruef("U2 drei Fotos aus zwei Serien -> belegt", u2["grund"] == "belegt", str(u2))
u3 = VW.urteil([stimmen("a%d" % i, "s%d" % i, 30, 0, frei=2, stoer=20) for i in range(4)])
pruef("U3 Stoerer-Mehrheit -> stoerer", u3["grund"] == "stoerer", u3["grund"])
pruef("U4 Serie aus Dateiname", VW.serie("eigen__IMG_20261123_153556_usb0") == "20261123" and VW.serie("commons_orig2__004") == "commons_orig2__004")

# --- S: bauteile.vorkoerper_aus_json mit schichten (Profilkoerper) ---
try:
    import bauteile as B
    with tempfile.TemporaryDirectory() as td:
        sch = [dict(z=[0.0, 1.0], unten=[[0, 0], [1, 0], [1, 1], [0, 1]], oben=[[0, 0], [1, 0], [1, 1], [0, 1]]),
               dict(z=[1.0, 1.5], unten=[[0, 0], [2, 0], [2, 1], [0, 1]], oben=[[0, 0], [2, 0], [2, 1], [0, 1]])]
        J = dict(koerper=[dict(name="t", z=[0.0, 1.5], grundriss=sch[0]["unten"], schichten=sch, masse=dict(ausladung_m=0.0),
                                 gestalt_quelle=dict(id="test:schichten", art="foto", werkzeug="fuss_koerper_messen", n_fotos=3, fotos=["a", "b", "c"]))])
        p = os.path.join(td, "k.json"); json.dump(J, open(p, "w"))
        leer = B.M.cube((0.1, 0.1, 0.1)).translate((50, 50, 50))
        k, bel = B.vorkoerper_aus_json(leer, p)
        v = k.volume() - leer.volume(); bb = k.bounding_box()
        pruef("S1 schichten -> Volumen 1,0 + 1,0 m3", abs(v - 2.0) < 1e-6, "V %.4f" % v)
        pruef("S1 z-Bereich 0..1,5", abs(bb[2]) < 1e-9 and abs(min(bb[5], 1.5) - 1.5) < 1e-9, str(bb))
        os.environ["OHNE_FUSSKOERPER"] = "1"; k2, b2 = B.vorkoerper_aus_json(leer, p); del os.environ["OHNE_FUSSKOERPER"]
        pruef("S2 Schalter aus -> bitgleich", k2.volume() == leer.volume() and b2 == [])
except ImportError as ex:
    pruef("S bauteile importierbar (Generator-Umgebung)", False, str(ex))

print("ERGEBNIS: %d Fehler" % len(fehler)); sys.exit(1 if fehler else 0)
