#!/usr/bin/env python3
"""test_durchfahrt_innen.py - Innenform einer Tordurchfahrt: Bogen nur an den Stirnen, innen flache Decke + gerade Waende (26.11.2026). Ohne Dateien, < 30 s.

Anlass Freiraum-Tor Schwabentor (Meldung x-1.8y15.3z6.5, Foto eigen__IMG_20261106_113602): hinter dem Spitzbogen von f00 eine FLACHE Balkendecke (Wolke z ~7,2) und
gerade Waende (u -2,40 / +2,84, Stirnkanten -2,40 / +2,27); das Modell schnitt EIN Spitzbogen-Prisma ueber die ganze Tiefe (bauteile.oeffnungen_aus_json) - die
Gewoelbezwickel standen 0,7-0,9 m im Freiraum. Fix: durchfahrt_pruefen.innen_querschnitt -> x['innen']; oeffnungen_aus_json baut Bogen an den Stirnen + Kasten innen.

Vorgespielt: Turm 11 x 12 m, Torseite f00 (+x), Gegenseite f01 (-x), Spitzbogen b 4,6 / Kaempfer 3,7 / Scheitel 6,6; Stirnen 2,0 / 1,5 m dick.
 A ROT: Wolke mit Decke 7,2 und Waenden u -2,4 / +2,8 -> mit dem alten Prisma liegen Deckenpunkte und Wandpunkte IM Koerper.
 B GRUEN: durchfahrt_pruefen.main traegt innen ein (Decke, Waende, Stirnen auf eine Zelle), Generator: Freiraum frei, Stirnbogen bleibt, z_massiv = Decke + 0,5.
 C RUECKFALL: durchgehendes Gewoelbe (Laibung in jeder Tiefe, keine Decke) / Decke ungesehen -> kein innen, Prisma wie bisher.
 D Einbau: Balken z 5,3 dicht hinter der Stirn verlaengert die Stirn nicht (Flanke) und ist nicht die Decke."""
import sys, os, json, tempfile, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import durchfahrt_pruefen as DP, bauteile as BT
from manifold3d import Manifold as M

fehler = []
def pruef(ok, text):
    print(("    ok   " if ok else "FEHLER  ") + text)
    if not ok: fehler.append(text)

DICKE, ST_V, ST_H, DECKE, UL, UR = 11.0, 2.0, 1.5, 7.2, -2.4, 2.8
X = dict(form="spitz", u=0.0, breite=4.6, kaempfer=3.7, scheitel=6.6, unten=0.0, gebaut=True, durchfahrt=False, tiefe_m=0.6, annahmen=[])
HB = X["breite"] / 2
rng = np.random.default_rng(11)
def P(w, u, z): return np.c_[-np.asarray(w, float), np.asarray(u, float), np.asarray(z, float)]     # f00 bei x = 0, Normale +x: w = -x, u = y

def laibung(w0, w1, n):          # Stirnbogen: Pfosten bis Kaempfer + Bogenlinie, Tiefe w0..w1
    w = rng.uniform(w0, w1, n); s = rng.choice([-1, 1], n); t = rng.uniform(0, 1, n)
    zp = rng.uniform(0.0, X["kaempfer"], n); ab = t * HB; zb = DP._bogen_z("spitz", HB, X["kaempfer"], X["scheitel"], ab)
    pf = rng.uniform(0, 1, n) < 0.4
    return P(w, np.where(pf, s * HB, s * ab) + rng.normal(0, 0.03, n), np.where(pf, zp, zb) + rng.normal(0, 0.03, n))

def wolke(decke=True, waende=True, gewoelbe=False, balken=True):
    T = [laibung(0.0, DICKE, 30000)] if gewoelbe else [laibung(0.0, ST_V, 9000), laibung(DICKE - ST_H, DICKE, 7000)]
    for w_ in (0.0, DICKE):                                                         # Fassaden um den Bogen (ausserhalb der Oeffnung)
        u = rng.uniform(-5, 5, 9000); z = rng.uniform(0, 12, 9000); m = (np.abs(u) > HB) | (z > DP._bogen_z("spitz", HB, X["kaempfer"], X["scheitel"], np.minimum(np.abs(u), HB)))
        T.append(P(np.full(m.sum(), w_) + rng.normal(0, 0.03, m.sum()), u[m], z[m]))
    if decke: n = 6000; T.append(P(rng.uniform(ST_V, DICKE - ST_H, n), rng.uniform(UL, UR, n), DECKE + rng.normal(0, 0.04, n)))
    if waende:
        for u_ in (UL, UR): n = 6000; T.append(P(rng.uniform(ST_V, DICKE - ST_H, n), u_ + rng.normal(0, 0.04, n), rng.uniform(0, DECKE, n)))
    if balken: n = 1500; T.append(P(rng.uniform(ST_V, ST_V + 0.9, n), rng.uniform(UL, UR, n), 5.3 + rng.normal(0, 0.05, n)))   # Einbau dicht hinter der Stirn
    T.append(P(rng.uniform(0, DICKE, 5000), rng.uniform(-5, 5, 5000), rng.uniform(0, 12, 5000)))                              # Streupunkte
    return np.vstack(T)

def lauf(Wp):
    A = {"f00": dict(o=[0.0, 0.0], d=[0.0, 1.0], n=[1.0, 0.0], oeffnungen=[dict(X)], fotos=["a"]), "f01": dict(o=[-DICKE, 0.0], d=[0.0, -1.0], n=[-1.0, 0.0], oeffnungen=[], fotos=[])}
    with tempfile.TemporaryDirectory() as td:
        fj, oj, wj = (os.path.join(td, f) for f in ("fassaden.json", "oa.json", "w.npy"))
        json.dump(dict(fassaden=[dict(id="f00", o=[0, 0], d=[0, 1], n=[1, 0]), dict(id="f01", o=[-DICKE, 0], d=[0, -1], n=[-1, 0])]), open(fj, "w")); json.dump(A, open(oj, "w")); np.save(wj, Wp)
        rc = DP.main([fj, oj, "--wolke", wj]); A = json.load(open(oj))
        k, bel, zm = BT.oeffnungen_aus_json(M.cube((DICKE, 12.0, 20.0)).translate((-DICKE, -6.0, 0.0)), oj)
    return rc, A["f00"]["oeffnungen"][0], k, zm

def voll(k, w, u, z, a=0.1): return (k ^ M.cube((a, a, a)).translate((-w - a / 2, u - a / 2, z - a / 2))).volume() > 1e-6
# Freiraum-Sonden: knapp unter der Decke und knapp vor den Waenden, in den ehemaligen Zwickeln (ueber der Bogenlinie)
SONDEN = [(w, u, DECKE - 0.15) for w in (3.0, 5.5, 8.5) for u in (-2.0, 0.0, 2.4)] + [(w, u, 6.0) for w in (3.0, 5.5, 8.5) for u in (UL + 0.15, UR - 0.15)]
def im_koerper(k): return sum(voll(k, *s_) for s_ in SONDEN)

# ---- A: ROT - altes Prisma ueber die ganze Tiefe ----
Wp = wolke()
A0 = {"f00": dict(o=[0.0, 0.0], d=[0.0, 1.0], n=[1.0, 0.0], oeffnungen=[dict(X, durchfahrt=True, gegen="f01", tiefe_m=DICKE + 0.6)])}
with tempfile.TemporaryDirectory() as td:
    oj = os.path.join(td, "oa.json"); json.dump(A0, open(oj, "w")); k_alt, _, zm_alt = BT.oeffnungen_aus_json(M.cube((DICKE, 12.0, 20.0)).translate((-DICKE, -6.0, 0.0)), oj)
n_alt = im_koerper(k_alt)
pruef(n_alt >= 10, f"ROT (altes Prisma): {n_alt}/{len(SONDEN)} Freiraum-Sonden unter Decke/vor den Waenden liegen im Koerper")

# ---- B: GRUEN - innen_querschnitt + Generator ----
rc, x, k, zm = lauf(Wp); I = x.get("innen") or {}
print("    innen:", {q: I.get(q) for q in ("decke", "u_links", "u_rechts", "stirn_vorn", "stirn_hinten")})
pruef(rc == 0 and x.get("durchfahrt") and I, f"Durchfahrt mit innen (rc {rc}, grund {(x.get('beleg_innen') or {}).get('grund')})")
if I:
    pruef(abs(I["decke"] - DECKE) < DP.ZELLE_M, f"Decke {I['decke']:.2f} (Soll {DECKE})")
    pruef(abs(I["u_links"] - UL) < DP.ZELLE_M and abs(I["u_rechts"] - UR) < DP.ZELLE_M, f"Waende {I['u_links']:+.2f} / {I['u_rechts']:+.2f} (Soll {UL} / {UR})")
    pruef(abs(I["stirn_vorn"] - ST_V) <= DP.ZELLE_M + 1e-6 and abs(I["stirn_hinten"] - ST_H) <= DP.ZELLE_M + 1e-6,
          f"Stirnen {I['stirn_vorn']:.2f} / {I['stirn_hinten']:.2f} (Soll {ST_V} / {ST_H}; Balken z 5,3 hinter der Stirn verlaengert sie nicht)")
    pruef(all(h_[0] < DECKE - 1.0 for h_ in x["beleg_innen"]["decke"]["haeufungen"][:-1]) or len(x["beleg_innen"]["decke"]["haeufungen"]) == 1, "Balken z 5,3 nicht die Decke (oberste Haeufung)")
n_neu = im_koerper(k)
pruef(n_neu == 0, f"GRUEN (Innenform): {n_neu}/{len(SONDEN)} Freiraum-Sonden im Koerper")
pruef(voll(k, 1.0, 0.0, 6.9) and voll(k, 1.0, 2.6, 2.0) and voll(k, DICKE - 0.7, 0.0, 6.9) and voll(k, DICKE - 0.7, -2.55, 2.0),
      "Stirnbogen bleibt: Mauer ueber dem Scheitel und neben dem Pfosten in beiden Stirnen")
pruef(not voll(k, 0.5, 0.0, 3.0) and not voll(k, DICKE - 0.5, 0.0, 3.0) and not voll(k, 5.5, 0.0, 3.0), "Durchfahrt bleibt offen (vorn, Mitte, hinten)")
pruef(voll(k, 5.5, 0.0, DECKE + 0.3) and voll(k, 5.5, UR + 0.2, 3.0), "ueber der Decke und hinter der Innenwand Mauer")
pruef(zm is not None and abs(zm - (I.get("decke", 0) + 0.5)) < 1e-6 and abs(zm_alt - (X["scheitel"] + 0.5)) < 1e-6, f"z_massiv {zm} = Decke + 0,5 (alt {zm_alt} = Scheitel + 0,5)")

# ---- C: RUECKFALL ----
for nm, Wr in (("durchgehendes Gewoelbe (Laibung in jeder Tiefe, keine Decke/Waende)", wolke(decke=False, waende=False, gewoelbe=True, balken=False)),
               ("Decke ungesehen", wolke(decke=False))):
    rc, x, k, zm = lauf(Wr)
    pruef(rc == 0 and x.get("durchfahrt") and "innen" not in x and voll(k, 5.5, 0.0, DECKE - 0.15) and not voll(k, 5.5, 0.0, 6.3) and abs(zm - (X["scheitel"] + 0.5)) < 1e-6,
          f"Rueckfall {nm}: kein innen ({(x.get('beleg_innen') or {}).get('grund')}), Prisma ganze Tiefe")

# ---- E: Gegenseite mit EIGENER (kleinerer) Durchfahrt zurueck: deren Stirnbogen gilt hinten, dieser Bogen wird dort nicht durchgezogen ----
I_E = dict(decke=DECKE, u_links=UL, u_rechts=UR, stirn_vorn=ST_V, stirn_hinten=ST_H, dicke=DICKE)
X01 = dict(X, u=0.0, breite=3.6, kaempfer=3.4, scheitel=5.8, durchfahrt=True, gegen="f00", tiefe_m=DICKE + 0.6)     # f01: u-Achse gespiegelt, Mitte 0
AE = {"f00": dict(o=[0.0, 0.0], d=[0.0, 1.0], n=[1.0, 0.0], oeffnungen=[dict(X, durchfahrt=True, gegen="f01", tiefe_m=DICKE + 0.6, innen=I_E)]),
      "f01": dict(o=[-DICKE, 0.0], d=[0.0, -1.0], n=[-1.0, 0.0], oeffnungen=[X01])}
with tempfile.TemporaryDirectory() as td:
    oj = os.path.join(td, "oa.json"); json.dump(AE, open(oj, "w")); kE, belE, _ = BT.oeffnungen_aus_json(M.cube((DICKE, 12.0, 20.0)).translate((-DICKE, -6.0, 0.0)), oj)
pruef(voll(kE, DICKE - 0.5, 0.0, 6.3) and not voll(kE, DICKE - 0.5, 0.0, 5.0) and not voll(kE, 0.5, 0.0, 6.3) and not voll(kE, 5.5, 0.0, 6.9),
      "Gegenseite mit eigener Durchfahrt: hinten nur deren Bogen (Mauer bei z 6,3 ueber ihrem Scheitel 5,8), vorn und innen offen")
pruef(any("von f01 selbst" in b_["hinweis"] for b_ in belE), "Beleg nennt 'Stirnbogen hinten von f01 selbst'")

print(f"{'FEHLER: ' + str(len(fehler)) if fehler else 'alle Tests bestanden'}")
sys.exit(1 if fehler else 0)
