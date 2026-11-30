#!/usr/bin/env python3
"""Test (25.11.2026, Befund Kette 1122zd Schwabentor; Verwandt: test_vorbau_keine_treppe.py, test_vorbau_pfosten.py, test_vordach_ohne_kasten.py, test_koerper_schleife.py).
Bild audit/neben_eigen__IMG_20261106_113231.jpg: (1) unter der Galerie hing eine Platte, die im Foto nicht existiert = Wolkenrest-Band 'band9' (z 8,9-9,7 m, 0,72 m Ausladung,
6 m lang; die Wolke sah die Streben, koerper_schleife nahm das Band an, bauteile.ringkoerper_aus_wolkenrest baute es); (2) Galerie-Querschnitte waren feste Zahlen
(Pfosten 0,22 / Raehm 0,25 / Knagge 0,12 m) und MIT_KATALOG_GALERIE baute auf Wunsch die Katalog-Galerie - gegen den Nutzerentscheid 24.11. "Alle Masse muessen aus Fotos kommen".
  1. wolke_rest.vorbau_raeume/anteil_im_vorbau: Band unter der Galerie (Strebenfuss) liegt im Vorbau-Raum, Band weit darunter nicht; im_vorbau_markieren nimmt den Kandidaten zurueck.
  2. bauteile.wolkenrest_koerper: Band im Vorbau-Raum NICHT gebaut (Beleg), Band ausserhalb gebaut. ROTE PROBE MIT_WOLKENREST_IM_VORBAU=1 (alter Weg) -> Platte unter der Galerie.
  3. bauteile.holz_querschnitt: gemessener Pfosten (zwei Flanken) -> Breite; nur Konsolen -> Median Konsolen (ANNAHME im Text); nichts -> None.
  4. vorbauten_aus_json: Pfosten ohne eigene Breite bekommt die gemessene Geschwister-Breite (0,18 statt 0,22), Raehm und Knaggen so tief wie der Pfosten (0,18 statt 0,25 / 0,12);
     ohne Messung keine Pfosten (Beleg). ROTE PROBE: Stand vor 25.11. (feste Zahlen) faellt hier durch (von Hand gegen git 16c633f12 geprueft, Bericht im Ast bauteile-kreis/generator).
  5. MIT_KATALOG_GALERIE=1 aendert nichts mehr (Schalter entfernt)."""
import os, sys, json
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
from manifold3d import Manifold as M
import bauteile as B
import wolke_rest as WR
from pfade import temp_ordner

FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)

def mit_env(env, f, *a):
    alt = {k_: os.environ.get(k_) for k_ in env}; os.environ.update(env)
    try: return f(*a)
    finally:
        for k_, v_ in alt.items():
            if v_ is None: os.environ.pop(k_, None)
            else: os.environ[k_] = v_

def schnitt_box(k, x0, x1, y0, y1, z):
    """Ausdehnung (x0, x1, y0, y1) des Hoehenschnitts z im Fenster, None wenn leer."""
    P = [np.asarray(p) for p in k.slice(z).to_polygons()]; P = np.vstack(P) if P else np.zeros((0, 2))
    q = P[(P[:, 0] >= x0) & (P[:, 0] <= x1) & (P[:, 1] >= y0) & (P[:, 1] <= y1)]
    return None if not len(q) else (q[:, 0].min(), q[:, 0].max(), q[:, 1].min(), q[:, 1].max())

def vol_in(k, x0, x1, y0, y1, z0, z1):
    return (k ^ M.cube((x1 - x0, y1 - y0, z1 - z0)).translate((x0, y0, z0))).volume()

td = temp_ordner("test_galerie_querschnitt_")
wand = M.cube((6, 14, 22)).translate((-6, -7, 0))                     # Wandflaeche x = 0, Normale +x
KM = dict(ausladung=1.27, kasten=dict(z_unten=10.8, z_oben=12.0, u0=-3.8, u1=4.1, breite=7.9),
          konsolen=dict(z_unten=10.5, anzahl=3, lage=[[-3.6, -3.3], [0.0, 0.3], [3.0, 3.3]], abstand=3.3), streben=dict(z_fuss=9.0),
          pfosten=[dict(u=-3.45, breite=0.18, punkte=251), dict(u=0.6, breite=None, punkte=43), dict(u=3.9, breite=None, punkte=44)],
          bruestung=dict(holm_unten=11.7, holm_front=1.37, holm_hinten=0.98, schwelle_oben=11.04, knaggen=[dict(u0=-3.47, u1=-3.07, punkte=283)], offen=True))
GRUPPE = dict(u0=-4.0, u1=4.4, z0=10.0, z1=16.4, raster=0.2, w=[[0.0]], koerper=dict(u0=-4.0, u1=4.4, z0=10.0, z1=13.0, w_median=1.2, w_p90=1.3),
              galerie=dict(z_dach=15.9, pfosten=[]), kanten_mass=KM)
def vb_datei(g, name="vorbauten_auto.json"):
    f = os.path.join(td, name); json.dump(dict(fassaden=[dict(id="f00", o=[0.0, 0.0], d=[0.0, 1.0], n=[1.0, 0.0], w_wand=0.0, gruppen=[g])]), open(f, "w")); return f

print("1. Vorbau-Raum (wolke_rest)")
vb_datei(GRUPPE)
VR = WR.vorbau_raeume(os.path.join(td, "vorbauten_auto.json"))
pruef(len(VR) == 1 and VR[0]["z0"] <= 8.75 and VR[0]["w1"] >= 1.5, f"ein Raum, Fuss bis Strebenfuss - Rand, Front bis Ausladung + Rand ({[(round(r['z0'], 2), round(r['w1'], 2)) for r in VR]})")
K_IN = [0.0, -3.0, 8.9, 0.8, 3.0, 9.7]; K_AUS = [0.0, -3.0, 3.0, 0.6, 3.0, 3.6]
a_in, _ = WR.anteil_im_vorbau(K_IN, VR); a_aus, _ = WR.anteil_im_vorbau(K_AUS, VR)
pruef(a_in >= 0.9 and a_aus == 0.0, f"Band unter der Galerie {a_in:.2f} im Raum, Band weit darunter {a_aus:.2f}")
H = [dict(id="r00", kandidat=True, form="band", kasten=K_IN), dict(id="r01", kandidat=True, form="band", kasten=K_AUS)]
WR.im_vorbau_markieren(H, VR)
pruef(H[0]["kandidat"] is False and "Vorbau" in H[0].get("grund", "") and H[1]["kandidat"] is True, "Kandidat im Vorbau-Raum zurueckgenommen, der andere bleibt")
pruef(WR.vorbau_raeume(os.path.join(td, "fehlt.json")) == [], "ohne vorbauten_auto.json keine Raeume (Guard)")

print("2. Generator: Wolkenrest im Vorbau-Raum nicht bauen")
KA = os.path.join(td, "koerper_auto.json")
def band(id_, k, a):
    return dict(id=id_, form="band", angenommen=True, punkte=842, kasten=k, mass=dict(c=[-3.0, 0.0], z0=k[2], z1=k[5], ausladung=a, grenzen=[k[0], k[1], k[3], k[4]], rest=0.05))
json.dump(dict(haufen=[band("band9", K_IN, 0.72), band("band0", K_AUS, 0.5)]), open(KA, "w"))
k2, b2 = B.wolkenrest_koerper.__wrapped__(wand, KA, foto_tor=False)              # 29.11.2026: alter Weg ohne Gestalt-Pflicht (mit Pflicht baut er gar nicht mehr)                         # alter Wolkenweg (Gegenprobe; Kette baut Baender nur mit Fotomass, foto_tor=True)
v_in = vol_in(k2, 0.05, 1.0, -2.5, 2.5, 9.0, 9.6); v_aus = vol_in(k2, 0.05, 1.0, -2.5, 2.5, 3.1, 3.5)
pruef(v_in < 1e-6 and v_aus > 0.5, f"unter der Galerie {v_in:.3f} m3 (Soll 0), weit darunter {v_aus:.3f} m3 (gebaut)")
pruef(any("band9" in b_.get("element", "") and "NICHT gebaut" in b_.get("element", "") for b_ in b2), "Beleg 'Wolkenrest-Koerper band9 NICHT gebaut'")
k2r, _ = mit_env({"MIT_WOLKENREST_IM_VORBAU": "1"}, B.wolkenrest_koerper.__wrapped__, wand, KA, 48, False)
v_r = vol_in(k2r, 0.05, 1.0, -2.5, 2.5, 9.0, 9.6)
pruef(v_r > 0.5, f"ROTE PROBE MIT_WOLKENREST_IM_VORBAU=1: Platte unter der Galerie {v_r:.3f} m3 (alter Weg baute sie)")
k2f, b2f = B.wolkenrest_koerper(wand, KA)                                       # Kettenweg foto_tor=True: Vorbau-Ausschluss gilt auch dort
pruef(vol_in(k2f, 0.05, 1.0, -2.5, 2.5, 9.0, 9.6) < 1e-6 and any("band9" in b_.get("element", "") and "NICHT gebaut" in b_.get("element", "") and "Vorbau" in b_.get("element", "") for b_ in b2f),
      "Foto-Tor-Weg: band9 im Vorbau-Raum nicht gebaut, Beleg 'im Raum des Vorbaus'")

print("3. holz_querschnitt")
q1 = B.holz_querschnitt(KM); q2 = B.holz_querschnitt(dict(KM, pfosten=[dict(u=0.6, breite=None)])); q3 = B.holz_querschnitt(dict(KM, pfosten=[], konsolen=None))
pruef(q1 and abs(q1["breite"] - 0.18) < 1e-9 and abs(q1["tiefe"] - 0.18) < 1e-9 and "zwei Flanken" in q1["quelle"], f"Pfosten mit zwei Flanken -> 0,18 ({q1 and q1['quelle']})")
pruef(q2 and abs(q2["breite"] - 0.3) < 1e-9 and "ANNAHME" in q2["quelle"], f"nur Konsolen -> Median 0,30 mit ANNAHME ({q2 and q2['quelle']})")
pruef(q3 is None, "nichts gemessen -> None (keine Festzahl)")
pruef(B.holz_querschnitt(dict(KM, pfosten=[dict(u=0, breite=2.0)], konsolen=None)) is None, "Guard: 2,0 m ist kein Pfosten -> None")

print("4. Galerie-Querschnitte aus der Messung")
f4 = vb_datei(GRUPPE); k4, b4 = B.vorbauten_aus_json(wand, f4)
wf = 1.27
p_mi = schnitt_box(k4, 0.5, 2.0, 0.2, 1.0, 14.0)                     # Pfosten u 0,6 ohne eigene Breite (Raehm/Holm liegen nicht in z 14)
pruef(p_mi is not None and abs((p_mi[3] - p_mi[2]) - 0.18) < 0.01 and abs((p_mi[1] - p_mi[0]) - 0.18) < 0.01,
      f"Pfosten ohne eigene Breite: {p_mi and round(p_mi[3] - p_mi[2], 3)} breit x {p_mi and round(p_mi[1] - p_mi[0], 3)} tief (Soll 0,18 x 0,18 = Geschwister-Messung, alt 0,22)")
r_ = schnitt_box(k4, 0.5, 2.0, -2.0, 2.0, 16.0)                       # Raehm z_dach 15,9 .. +0,3
pruef(r_ is not None and abs(r_[0] - (wf - 0.18)) < 0.01, f"Raehm-Rueckseite bei x {r_ and round(r_[0], 3)} (Soll {wf - 0.18:.2f} = 0,18 tief, alt {wf - 0.25:.2f})")
kn = schnitt_box(k4, 0.5, 2.0, -3.3, -3.0, 11.2)                       # Knagge im offenen Feld (neben dem Pfosten u -3,45 +- 0,09)
pruef(kn is not None and abs(kn[0] - (wf - 0.18)) < 0.01, f"Knagge-Rueckseite bei x {kn and round(kn[0], 3)} (Soll {wf - 0.18:.2f}, alt {wf - 0.12:.2f})")
txt = json.dumps(b4, ensure_ascii=False)
pruef("Holzquerschnitt" in txt and "0,22 m Standard" not in txt and "0,25 m stark" not in txt and "0,12 m stark" not in txt, "Beleg nennt den Holzquerschnitt, keine Standardzahl")
f4b = vb_datei(dict(GRUPPE, kanten_mass=dict(KM, pfosten=[dict(u=-3.45, breite=None), dict(u=0.6, breite=None)], konsolen=None, streben=None)))
k4b, b4b = B.vorbauten_aus_json(wand, f4b)
pruef(schnitt_box(k4b, 0.5, 2.0, -4.0, 4.0, 14.0) is None and "NICHT gebaut" in json.dumps(b4b, ensure_ascii=False),
      "ohne Querschnittsmessung keine Pfosten/kein Raehm (Beleg 'NICHT gebaut', Fotoauftrag) statt 0,22 m")

print("5. MIT_KATALOG_GALERIE entfernt")
f5 = vb_datei(dict(GRUPPE, kanten_mass=None, galerie=dict(u0=-4.0, u1=4.4, z_boden=10.8, z_holm=12.0, z_dach=15.9, w=1.2, w_wand=-0.05, pfosten=[-3.9, 4.3], streben=6, z_fuss=9.3)))
k5, b5 = B.vorbauten_aus_json(wand, f5); k5k, b5k = mit_env({"MIT_KATALOG_GALERIE": "1"}, B.vorbauten_aus_json, wand, f5)
pruef(abs(k5.volume() - k5k.volume()) < 1e-9 and "Wand.galerie" not in json.dumps(b5k, ensure_ascii=False), f"MIT_KATALOG_GALERIE=1 baut dasselbe ({k5.volume():.3f} / {k5k.volume():.3f} m3), keine Katalog-Galerie")
src = open(os.path.join(HIER, "bauteile.py")).read()
pruef('os.environ.get("MIT_KATALOG_GALERIE")' not in src, "kein Schalter MIT_KATALOG_GALERIE mehr in bauteile.py")

if FEHLER: print("FEHLER test_galerie_querschnitt:", len(FEHLER)); sys.exit(1)
print("    ok test_galerie_querschnitt")
