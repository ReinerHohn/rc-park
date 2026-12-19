#!/usr/bin/env python3
"""test_ortsteine_lagen_nachmessen.py - 19.12.2026, Finder-Arbeitsliste zone:ortsteine_f02_z276-360 'fehlt' (Kurzkette 092236; Nutzer: 'die Steinchen fehlen').

Klasse: die Lagenbreite b eines Eckquaders kommt aus der FARBKLASSE; liegt der Stein im Schatten, endet die Klasse 'Stein' am sonnigen Streifen hinter der Ecke
-> b 0,26 m statt ~1,5 m (f02 Wandanfang z 29,7-30,2; Kette baut die Ecke 0,22 m weiter innen -> 4 cm Stein, im Modell fehlt die Lage). Gleiche Klasse an
15 Lagen aller vier Turmseiten (b < 0,5 x kurz). Fix: ortsteine.lagen_nachmessen misst schmale Lagen an der FOTOKANTE (Dunkel->Hell-Sprung Stein/Putz)
als Mehrfoto-Konsens (>= 3 ausgerichtete Einzelfotos auf +-0,12 m gleich) nach; ohne Beleg bleibt die Lage und wird 'unbelegt' vermerkt.
Proben: (a) ROT vorher: Schattenlage b 0,26 -> nachgemessen auf die wahre Breite 1,2 m (+-0,06); (b) nur 2 Fotos -> unveraendert;
(c) echter kurzer Stein (Foto zeigt 0,3 m) -> 'bestaetigt', unveraendert; (d) Fotos uneinig -> 'unbelegt', unveraendert; (e) breite Lagen werden nie angefasst;
(f) echte Daten f02 Wandanfang Kurzkette 092236 (uebersprungen ohne Datenplatte): Lage z 29,69 b 0,26 -> >= 1,0 m.
"""
import os, sys, json, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import ortsteine as OT
F = 0


def pruef(ok, t):
    global F; print(("  ok     " if ok else "  FEHLER ") + t); F += not ok


C = 0.02; Z1 = 40.0; U0 = 0.0; NZ = 300; NS = 200; JK = 10      # Zeile 0 = z 40, 0,3 m je Lage (15 Zeilen)


def wand(seed, wahr, versatz=0):
    """Graubild: ab Spalte JK dunkler Stein (70) der wahren Breite wahr[q] je Lage q, dahinter Putz 200, Lagerfuge 35."""
    rng = np.random.default_rng(seed); h = np.full((NZ, NS), 200.0)
    for q, i in enumerate(range(0, NZ, 15)):
        b = wahr[q]; h[i:i + 15, JK:JK + int(b / C)] = 70; h[i + 14, JK:JK + int(b / C)] = 35
    h = np.clip(h + rng.normal(0, 4, h.shape), 0, 255)
    return OT.verschieben(h, versatz, 0) if versatz else h


def kante(b_klasse):
    """Kante wie aus ende_rechnen: Lagen mit Farbklassen-Breite b_klasse[q]."""
    u_s = U0 + JK * C; st = []
    for q, b in enumerate(b_klasse):
        z_hi = Z1 - q * 15 * C; st.append(dict(z0=round(z_hi - 15 * C, 3), z1=round(z_hi, 3), b=b, teile=[[u_s, round(u_s + b, 3)]]))
    st.sort(key=lambda s: s["z0"])
    return dict(ende="anfang", u_kante=u_s, u_stein=u_s, richtung=1, kurz_m=0.8, lang_m=1.2, tor=dict(bestanden=True), steine=st)


def lage(K, q):
    z_hi = round(Z1 - q * 15 * C, 3); return [s for s in K["steine"] if abs(s["z1"] - z_hi) < 1e-6][0]


N = NZ // 15
wahr = [1.2 if q % 2 == 0 else 0.8 for q in range(N)]
klasse = list(wahr); klasse[6] = 0.26                                          # Lage 6: Schattenstein, Farbklasse sieht nur 0,26 m


def lauf(n_fotos=4, wahr_=wahr, klasse_=klasse, uneinig=False):
    h0 = wand(0, wahr_); fotos = []
    for q in range(n_fotos):
        w_ = [b + (0.35 * q if uneinig else 0.0) for b in wahr_]
        hq = wand(10 + q, w_, versatz=q % 2); fotos.append((hq, np.ones_like(hq, bool)))
    K = kante(klasse_)
    erg = OT.lagen_nachmessen(K, h0, np.ones_like(h0, bool), fotos, C, U0, Z1)
    return K, erg


# --- (a) Schattenlage wird an der Fotokante nachgemessen ---
K, erg = lauf()
s6 = lage(K, 6)
pruef(abs(s6["b"] - 1.2) <= 0.06, f"(a) Lage 6 b {s6['b']} (Farbklasse 0,26, wahr 1,2 +-0,06)")
pruef(s6.get("b_farbklasse") == 0.26 and "Fotokante" in s6.get("quelle_b", ""), "(a) alte Breite + Quelle vermerkt")
pruef(abs(s6["teile"][-1][1] - s6["teile"][0][0] - s6["b"]) < 0.02 and s6["teile"][0][0] == K["u_stein"], f"(a) Teilsteine decken die neue Breite ({s6['teile']})")
pruef(len(erg) == 1 and erg[0]["ergebnis"] == "nachgemessen" and erg[0]["fotos_median"] >= 3, f"(a) Pruefliste {erg}")
pruef(K.get("lagen_nachgemessen") == erg, "(a) Kante traegt lagen_nachgemessen")
# --- (b) nur 2 Fotos ---
K, erg = lauf(n_fotos=2)
pruef(lage(K, 6)["b"] == 0.26 and erg == [], "(b) nur 2 Fotos -> unveraendert, nichts gemessen")
# --- (c) echter kurzer Stein ---
w2 = list(wahr); w2[6] = 0.3; K, erg = lauf(wahr_=w2, klasse_=[b if q != 6 else 0.3 for q, b in enumerate(wahr)])
pruef(lage(K, 6)["b"] == 0.3 and erg and erg[0]["ergebnis"] == "bestaetigt", f"(c) echter kurzer Stein bleibt 0,3 ({erg})")
# --- (d) Fotos uneinig ---
K, erg = lauf(uneinig=True)
pruef(lage(K, 6)["b"] == 0.26 and erg and erg[0]["ergebnis"] == "unbelegt", f"(d) uneinige Fotos -> unbelegt, unveraendert ({erg and erg[0]['ergebnis']})")
# --- (e) breite Lagen unberuehrt ---
K, erg = lauf()
pruef(all(lage(K, q)["b"] == wahr[q] for q in range(N) if q != 6), "(e) alle anderen Lagen unveraendert")
# --- (f) echte Daten f02 Wandanfang (Kurzkette 092236) ---
D = "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261219_092236/daten"
if os.path.exists(os.path.join(D, "fassade_fein", "fassaden.json")) and os.environ.get("OHNE_ECHTDATEN") != "1":
    FF = json.load(open(os.path.join(D, "fassade_fein", "fassaden.json")))["fassaden"]; Fa = [x for x in FF if x["id"] == "f02"][0]
    e = OT.fassade_ortsteine(Fa, os.path.join(D, "fassade_fein"), os.path.join(D, "fassade"))
    Ka = [K for K in e["kanten"] if K["ende"] == "anfang"]
    s = [x for K in Ka for x in K["steine"] if abs(x["z0"] - 29.688) < 0.02]
    pruef(bool(s) and s[0]["b"] >= 1.0, f"(f) echt f02 Wandanfang Lage z 29,69: b {s and s[0]['b']} (vorher 0,26, soll >= 1,0)")
else: print("  (f) uebersprungen: keine Datenplatte")
print(f"test_ortsteine_lagen_nachmessen: {'OK' if F == 0 else str(F) + ' FEHLER'}")
sys.exit(1 if F else 0)
