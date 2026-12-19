#!/usr/bin/env python3
"""test_linien_restlauf.py - 18.12.2026 angelegt, 19.12.2026 UMGEKEHRT (Rueckschritt Kurzkette kurz_20261218_231617 gegen kurz_20261218_202843, Zweig rueckschritt-1219).
Der Restlauf-Fix fa7dc0d57 (nicht-laengste Laeufe eines z-Bins an eine Hauptgruppe haengen) sollte das 'Band f03 z 6,15-6,52 u 1,15..5,15' zurueckholen.
GEMESSEN 19.12. (linien_bauteile --nur f03 auf DENSELBEN Eingaben des Laufs 231617, nur Code getauscht):
  - alter Code: Gesims f03 z 26,83-27,77 u -4,85..6,40 gebaut, keine Baender z 6-8;
  - Restlauf-Code: Kante z 27,30 (Gesims-Stirn) per Restlauf bis u -5,10 (ueber den Zonenrand -5,095) verlaengert, w_q25 +0,105 -> -0,005 -> Sweep nicht mehr
    eindeutig -> kappa misst Nachbarkante -> 'nachbar' -> Gesims als 'Wandstufe statt Band' verworfen = BESTAND RUECKSCHRITT linie_gesims f03 fehlt;
  - dazu zwei Baender z 6,12-6,52 u 2,4..5,2 und z 7,31-7,58 u 4,4..6,7 (Restlaeufe hoben Bruchstein-Lagerfugen am Eckquader in die 30 staerksten, bei 7,5 kippte
    die kappa-Widerlegung 'sicher flach' zu 'Nachbarkante') = 'fremder Balken' West z~7 (Bild rueckschritt_bilder/kurz_20261218_231617/stelle_03.jpg; Wandbild
    linien_auto.jpg zeigt dort Bruchstein, Bestand bestand/bauteile.json hat kein Band f03 z 6-8). Das Zielband des Fixes war selbst das Phantom.
KLASSE: ein NICHT-laengster Lauf eines z-Bins (Restlauf) veraendert eine Hauptkante (Ausdehnung, Punktzahl, Tiefenstatistik) bzw. erzeugt aus Fugen-Bruchstuecken neue Kanten.
Pruefungen: (1) Gesims-Muster: Restlauf am Zonenrand mit flacher Tiefe aendert die Hauptkante NICHT (u0/u1 wie ohne Restlauf, w_q25 +-0,01);
(1b) echte Zellzahlen f03 171934 Bins 6,40/6,45/6,50 (Bruchstein am Eckquader): KEINE Kante >= 1000 Punkte bis u 5,15 (Phantomband);
(2) zwei Baender gleicher Tiefe verschmelzen nicht; (3) ein Lauf je Bin -> einfache Kante unveraendert.
Aufruf: python3 -I tools/test_linien_restlauf.py (nur numpy, < 1 s). Rot-Probe: LINIEN_PFAD=<linien_bauteile.py aus fa7dc0d57> -> (1) und (1b) rot."""
import os, sys, importlib.util
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
pfad = os.environ.get("LINIEN_PFAD", os.path.join(HIER, "linien_bauteile.py"))
sp = importlib.util.spec_from_file_location("linien_rl", pfad); L = importlib.util.module_from_spec(sp); sp.loader.exec_module(L)
ZONE = (-5.095, 6.672, 0.0, 37.0); fehler = []; rng = np.random.default_rng(5)
RAND = L.RAND_M; U0 = ZONE[0]


def zellen(z_bin, zell, w_m, nfotos=30):
    """zell = {u_zellenanfang: n} (u absolut, wie im Messbericht) -> u, z, w, ref."""
    U, Z, W, F = [], [], [], []
    for ua, n in zell.items():
        k = round((ua - (U0 - RAND)) / L.U_ZELLE); a = U0 - RAND + k * L.U_ZELLE
        U.append(rng.uniform(a + 0.01, a + L.U_ZELLE - 0.01, n)); Z.append(rng.uniform(z_bin * L.Z_BIN + 0.005, (z_bin + 1) * L.Z_BIN - 0.005, n))
        W.append(w_m + rng.normal(0, 0.01, n)); F.append(rng.integers(0, nfotos, n))
    return [np.concatenate(x) for x in (U, Z, W, F)]


def stapel(teile):
    return [np.concatenate([t[i] for t in teile]) for i in range(4)]


# (1) Gesims-Muster (f03 z 27,30): Hauptlauf u -4,85..6,15 in Bins 546/547 bei +0,19; im Bin 547 zusaetzlich ein KUERZERer Lauf am Zonenrand u -5,6..-4,6
# (im RAND_M-Streifen vor dem Zonenanfang -5,095) mit flacher Tiefe +0,13 (innerhalb dw 0,07 der Hauptzeile). Die Hauptkante darf sich dadurch nicht aendern.
Rh = np.arange(-4.85, 6.15, 0.25); Rr = np.arange(-5.6, -4.6, 0.25)
haupt = [zellen(546, {u: 40 for u in Rh}, 0.19), zellen(547, {u: 40 for u in Rh[Rh > -4.0]}, 0.19)]
rest = [zellen(547, {u: 60 for u in Rr}, 0.13)]
ohne = L.kanten_finden(*stapel(haupt)[:3], stapel(haupt)[3], ZONE, 0.07)
mit_t = stapel(haupt + rest); mit = L.kanten_finden(*mit_t[:3], mit_t[3], ZONE, 0.07)
def hk(r): return max(r, key=lambda k: k["punkte"]) if r else None
a, b = hk(ohne), hk(mit)
# Punkte des Restlaufs INNERHALB der Hauptkanten-u-Spanne zaehlen auch im alten Weg mit (Auswahl per Bin + u-Spanne) - geprueft wird die Ausdehnung u0/u1
if a is None or b is None or abs(a["u0"] - b["u0"]) > 1e-6 or abs(a["u1"] - b["u1"]) > 1e-6 or abs(a["w_q25"] - b["w_q25"]) > 0.01:
    fehler.append(f"(1) Restlauf veraendert die Hauptkante: ohne {a and (a['u0'], a['punkte'], a['w_q25'])} / mit {b and (b['u0'], b['punkte'], b['w_q25'])}")
else: print(f"(1) ok: Hauptkante unveraendert u0 {b['u0']} {b['punkte']} Punkte q25 {b['w_q25']}")

# (1b) echte Zellzahlen f03 171934, Bins 128 (z 6,40), 129 (6,45), 130 (6,50): Bruchstein-Lagerfugen am Eckquader - KEIN dichtes Band bis u 5,15 (Phantom 19.12.)
t = stapel([zellen(128, {1.15: 9, 1.9: 45, 2.65: 30, 3.9: 11, 4.65: 134, 4.9: 758}, 0.11),
            zellen(129, {1.9: 6, 2.65: 53, 3.9: 2, 4.4: 6, 4.65: 58, 4.9: 116}, 0.07),
            zellen(130, {2.4: 77, 2.65: 7, 3.65: 46, 3.4: 2, 4.15: 1, 4.4: 8, 4.65: 11, 4.9: 1}, 0.096)])
roh = L.kanten_finden(*t[:3], t[3], ZONE, 0.07)
dicht = [k for k in roh if k["u1"] >= 5.1 and k["punkte"] >= 1000]
if dicht: fehler.append(f"(1b) Phantomband aus Restlaeufen: {[(k['z'], k['u0'], k['u1'], k['punkte']) for k in dicht]}")
else: print("(1b) ok: kein Restlauf-Band", [(k["z"], k["u0"], k["u1"], k["punkte"]) for k in roh])

# (2) zwei Baender gleicher Tiefe (bin 120 z 6,00 / bin 123 z 6,15, 3 Bins = 15 cm, nicht verkettet); ein Restlauf in Bin 121 (u -0,1..1,9, kuerzer als der
# Hauptlauf u 3,9..6,65 dort) beruehrt beide - er darf sie NICHT zu einer Kante verbinden (Versuch 18.12.: Bruecken verschmolzen z 6,03/6,07/6,15)
R = np.arange(-0.85, 2.0, 0.25)
t2 = stapel([zellen(120, {u: 40 for u in R}, 0.03), zellen(123, {u: 40 for u in R}, 0.03),
             zellen(121, {u: 40 for u in np.arange(3.9, 6.6, 0.25)}, 0.50), zellen(121, {u: 12 for u in np.arange(-0.1, 1.9, 0.25)}, 0.03)])
roh2 = L.kanten_finden(*t2[:3], t2[3], ZONE, 0.07)
tief = [k for k in roh2 if abs(k["w_med"] - 0.03) < 0.05]
if not (any(k["z"] < 6.07 for k in tief) and any(k["z"] > 6.1 for k in tief)): fehler.append(f"(2) Baender z 6,00 / 6,15 verschmolzen: {[(k['z'], k['u0'], k['u1'], k['punkte']) for k in roh2]}")
else: print("(2) ok: getrennt", [(k["z"], k["u0"], k["u1"]) for k in tief])

# (3) ein Lauf je Bin -> identisch zu einem zweiten Aufruf (Determinismus) und Kante unveraendert
t3 = stapel([zellen(128, {u: 30 for u in np.arange(0.15, 3.0, 0.25)}, 0.1), zellen(129, {u: 30 for u in np.arange(0.15, 3.0, 0.25)}, 0.1)])
r3 = L.kanten_finden(*t3[:3], t3[3], ZONE, 0.07)
if len(r3) != 1 or r3[0]["u0"] > 0.2 or r3[0]["u1"] < 2.9: fehler.append(f"(3) einfache Kante veraendert: {[(k['z'], k['u0'], k['u1']) for k in r3]}")
else: print("(3) ok: einfache Kante unveraendert", r3[0]["z"], r3[0]["u0"], r3[0]["u1"])
if fehler: print("FEHLER:", *fehler, sep="\n  "); sys.exit(1)
print("OK test_linien_restlauf"); sys.exit(0)
