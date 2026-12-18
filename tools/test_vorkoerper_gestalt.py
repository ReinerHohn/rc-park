#!/usr/bin/env python3
"""test_vorkoerper_gestalt.py - Attrappen fuer tools/vorkoerper_gestalt.py (P0-C Stufe 2, 18.12.2026). Ohne GPU, ohne Fotos.
  G1 Stufenkoerper (Schaft 0,6 breit / Kranz 1,0 breit, 4 cm Rauschen) als Voxelhuelle -> Schichtgrenze am Sprung (+-1 Voxel), Breiten +-5 cm.
  G2 Huelle, die bis an den Zonenrand reicht (Becken ohne begrenzende Fotos) -> Scheiben nicht belegt (zonengrenze), keine Schicht.
  G3 verstreute Einzelvoxel (zerfallene Huelle) -> nicht belegt; schmale geschlossene Figur (0,15 m) bleibt.
  G4 huelle_regel: 1 Veto bei 3 innen ok, 3 Vetos bei 9 innen weg, 2 Richtungen weg.
  G5 richtungs_wahl: reihum je 30-Grad-Sektor, Serienbilder (< 0,5 m) nur einmal.
  G6 Halbkreis im Grundriss -> form 'huelle', Rechteck -> 'kasten'.
Exit 0 = alle gruen.
"""
import os, sys
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import vorkoerper_gestalt as VG

fehler = []
def pruef(name, ok, info=""):
    print(("OK   " if ok else "FEHL ") + name + ("  " + info if info else "")); (None if ok else fehler.append(name))

rng = np.random.default_rng(0); vox = VG.VOX


def gitter(lo, hi):
    gx, gy, gz = (np.arange(l + vox / 2, h, vox) for l, h in zip(lo, hi))
    return np.stack(np.meshgrid(gx, gy, gz, indexing="ij"), -1).reshape(-1, 3), gz


def lauf(V, voll, zs):
    o = np.zeros(3); n = np.array([1.0, 0, 0]); t = np.array([0, 1.0, 0])
    U = V @ n; Vv = V @ t
    um, v0, v1, nv, teile = VG.scheiben_profil(V, voll, U, Vv, zs)
    seg = VG.schichten_aus_profil(zs, um, v0, v1)
    S = VG.schicht_polygone(zs, um, v0, v1, seg, o, n, t, vox, UV=np.c_[U, Vv], teile=teile)
    return S, um, v0, v1


# G1 Stufenkoerper: Wand bei x=0, Koerper x 0..0,8 (Schaft) bzw. 0..1,0 (Kranz) - Zone x -0,1..1,5, y -1..1, z 0..3
V, zs = gitter((-0.1, -1.0, 0.0), (1.5, 1.0, 3.0))
z = V[:, 2]; schaft = (z < 2.0) & (V[:, 0] < 0.8 + rng.normal(0, 0.02, len(V))) & (np.abs(V[:, 1]) < 0.3 + rng.normal(0, 0.02, len(V)))
kranz = (z >= 2.0) & (z < 2.4) & (V[:, 0] < 1.0) & (np.abs(V[:, 1]) < 0.5)
voll = (schaft | kranz) & (V[:, 0] > 0)
S, um, v0, v1 = lauf(V, voll, zs)
gr = [s["z"][0] for s in S]
pruef("G1 Schichtgrenze am Sprung z 2,0", any(abs(g - 2.0) <= vox + 1e-6 for g in gr), str([s["z"] for s in S]))
sch = [s for s in S if s["z"][1] <= 2.0 + vox]
br = [s["v_unten"][1] - s["v_unten"][0] for s in sch]
pruef("G1 Schaftbreite 0,6 +- 0,05", bool(br) and all(abs(b - 0.6) < 0.05 for b in br), str(np.round(br, 3)))
kr = [s for s in S if s["z"][0] >= 2.0 - vox and s["z"][1] <= 2.4 + vox]
pruef("G1 Kranz Ausladung 1,0 +- 0,05", bool(kr) and all(abs(s["u"][0] - 1.0) < 0.05 for s in kr), str([s["u"] for s in kr]))
pruef("G1 Kranz kasten", bool(kr) and all(s["form"] == "kasten" for s in kr))

# G2 Huelle fuellt die Zone nach vorn (u bis Zonenrand)
voll2 = (V[:, 0] > 0) & (z < 1.0)
S2, um2, _, _ = lauf(V, voll2, zs)
pruef("G2 Zonenrand -> keine Schicht", len(S2) == 0, str([s["z"] for s in S2]))

# G3 verstreut (unten) + schmale Figur (oben)
voll3 = np.zeros(len(V), bool); unten = np.nonzero((z < 1.0) & (V[:, 0] > 0) & (V[:, 0] < 1.2))[0]
voll3[rng.choice(unten, size=len(unten) // 40, replace=False)] = True
fig = (z >= 1.5) & (z < 2.5) & (V[:, 0] > 0) & (V[:, 0] < 0.3) & (np.abs(V[:, 1]) < 0.075)
voll3 |= fig
S3, um3, _, _ = lauf(V, voll3, zs)
pruef("G3 verstreut nicht belegt", np.all(~np.isfinite(um3[zs < 1.0])), "%d belegt" % np.isfinite(um3[zs < 1.0]).sum())
pruef("G3 schmale Figur bleibt", any(s["z"][0] < 1.6 and s["z"][1] > 2.4 for s in S3) or (len(S3) and min(s["z"][0] for s in S3) < 1.6 and max(s["z"][1] for s in S3) > 2.4),
      str([s["z"] for s in S3]))

# G4 Huellregel
r = VG.huelle_regel(np.array([3, 9, 9, 5]), np.array([1, 3, 1, 0]), np.array([3, 3, 3, 2]))
pruef("G4 huelle_regel", r.tolist() == [True, False, True, False], str(r.tolist()))

# G5 Richtungswahl
kand = [(5.0, "a", 10.0, np.array([0, 0, 0.])), (5.1, "a2", 12.0, np.array([0.2, 0, 0.])), (6.0, "b", 100.0, np.array([5, 0, 0.])),
        (7.0, "c", 200.0, np.array([9, 0, 0.])), (5.5, "d", 15.0, np.array([3, 3, 0.]))]
w = [k[1] for k in VG.richtungs_wahl(kand, n=3)]
pruef("G5 reihum je Sektor, Serie einmal", sorted(w) == ["a", "b", "c"], str(w))
# G5b Stoerer zuerst: im selben Sektor schlaegt die stoerfreie ferne Kamera die nahe mit Fahrrad davor (Rang = Stoerstufe x 1000 + Abstand)
kb = [(1 * 1000.0 + 2.0, "nah_stoer", 10.0, np.array([0, 0, 0.])), (0 * 1000.0 + 9.0, "fern_frei", 14.0, np.array([5, 0, 0.]))]
w5 = [k[1] for k in VG.richtungs_wahl(kb, n=1)]
pruef("G5b stoerfreie Kamera vor naher mit Stoerer", w5 == ["fern_frei"], str(w5))
import cv2 as _cv, tempfile as _tf
with _tf.TemporaryDirectory() as td5:
    m5 = np.full((200, 200), 255, np.uint8); m5[:, :100] = 0; _cv.imwrite(os.path.join(td5, "m.png"), m5)
    K5 = dict(f_px=100.0, cx=100.0, cy=100.0, rvec=[0, 0, 0], t=[0, 0, 0], k1=0.0, k2=0.0)
    try:
        st5 = VG.stoer_in_zone(os.path.join(td5, "m.png"), K5, np.array([[x, y, 5.0] for x in (-4, 4) for y in (-4, 4)]))
        pruef("G5c Stoeranteil in der Zone (halbe Maske = 0,5)", abs(st5 - 0.5) < 0.05, "%.3f" % st5)
    except Exception as ex:
        pruef("G5c Stoeranteil in der Zone", False, repr(ex)[:200])

# G6 Halbkreis im Grundriss (Becken) - Zone gross genug, Radius 0,8
V6, zs6 = gitter((-0.1, -1.5, 0.0), (1.5, 1.5, 0.6))
voll6 = (V6[:, 0] > 0) & (V6[:, 0] ** 2 + V6[:, 1] ** 2 < 0.8 ** 2)
S6, _, _, _ = lauf(V6, voll6, zs6)
pruef("G6 Halbkreis -> form huelle", bool(S6) and all(s["form"] == "huelle" for s in S6), str([s.get("form") for s in S6]))
voll6b = (V6[:, 0] > 0) & (V6[:, 0] < 0.8) & (np.abs(V6[:, 1]) < 0.6)
S6b, _, _, _ = lauf(V6, voll6b, zs6)
pruef("G6 Rechteck -> form kasten", bool(S6b) and all(s["form"] == "kasten" for s in S6b), str([s.get("form") for s in S6b]))

# G7 Schalter VORKOERPER_AUTO (bauteile.vorkoerper_aus_json): aus = bitgleich zum Pick-Stand, an = Pick-Koerper aus 'ersetzt' raus, Auto-Koerper rein
try:
    import json, tempfile, bauteile as B
    with tempfile.TemporaryDirectory() as td:
        gq = dict(id="t", art="foto", werkzeug="fuss_koerper_messen", n_fotos=3, fotos=["a", "b", "c"])
        pk = [dict(name="Stock", z=[0.0, 1.0], grundriss=[[0, 0], [1, 0], [1, 1], [0, 1]], masse=dict(ausladung_m=1.0), gestalt_quelle=gq),
              dict(name="Anlauf", z=[0.0, 0.5], grundriss=[[5, 0], [6, 0], [6, 1], [5, 1]], masse=dict(ausladung_m=1.0), gestalt_quelle=gq)]
        json.dump(dict(koerper=pk), open(os.path.join(td, "fuss_koerper.json"), "w"))
        ak = dict(name="Stock auto", ersetzt=["Stock"], z=[0.0, 2.0], grundriss=[[0, 0], [0.5, 0], [0.5, 0.5], [0, 0.5]], masse=dict(ausladung_m=0.5),
                  schichten=[dict(z=[0.0, 2.0], unten=[[0, 0], [0.5, 0], [0.5, 0.5], [0, 0.5]], oben=[[0, 0], [0.5, 0], [0.5, 0.5], [0, 0.5]])],
                  gestalt_quelle=dict(gq, werkzeug="vorkoerper_gestalt"))
        json.dump(dict(koerper=[ak]), open(os.path.join(td, "vorkoerper_gestalt_t.json"), "w"))
        leer = B.M.cube((0.1, 0.1, 0.1)).translate((50, 50, 50)); p = os.path.join(td, "fuss_koerper.json")
        os.environ["VORKOERPER_AUTO"] = "0"; k0, b0 = B.vorkoerper_aus_json(leer, p); del os.environ["VORKOERPER_AUTO"]
        k_std, _ = B.vorkoerper_aus_json(leer, p)
        pruef("G7 Standard (ohne Variable) = Schalter an", abs(k_std.volume() - leer.volume() - 1.0) < 1e-6, "%.4f" % (k_std.volume() - leer.volume()))
        pruef("G7 Schalter aus: Picks (1,0 + 0,5 m3)", abs(k0.volume() - leer.volume() - 1.5) < 1e-6, "%.4f" % (k0.volume() - leer.volume()))
        os.environ["VORKOERPER_AUTO"] = "1"; k1, b1 = B.vorkoerper_aus_json(leer, p); del os.environ["VORKOERPER_AUTO"]
        pruef("G7 Schalter an: Stock ersetzt (0,5 + 0,5 m3)", abs(k1.volume() - leer.volume() - 1.0) < 1e-6, "%.4f" % (k1.volume() - leer.volume()))
        pruef("G7 Beleg nennt Ersatz und Werkzeug", any("ersetzt" in b["element"] for b in b1) and any("vorkoerper_gestalt" in str(b.get("quelle")) for b in b1))
        # G8 Pick-Rest: Auto-Koerper erst ab z 0,5 -> Pick-Stock 0..0,5 bleibt (ANNAHME): 0,5 (Rest) + 0,375 (Auto) + 0,5 (Anlauf)
        ak2 = dict(ak, z=[0.5, 2.0], schichten=[dict(ak["schichten"][0], z=[0.5, 2.0])])
        json.dump(dict(koerper=[ak2]), open(os.path.join(td, "vorkoerper_gestalt_t.json"), "w"))
        os.environ["VORKOERPER_AUTO"] = "1"; k2, b2 = B.vorkoerper_aus_json(leer, p); del os.environ["VORKOERPER_AUTO"]
        pruef("G8 Pick-Rest unter dem Auto-Koerper bleibt (1,375 m3)", abs(k2.volume() - leer.volume() - 1.375) < 1e-6, "%.4f" % (k2.volume() - leer.volume()))
        pruef("G8 Pick-Rest als ANNAHME belegt", any("ANNAHME" in str(b.get("quelle")) and "Pick-Rest" in b["element"] for b in b2))
except ImportError as ex:
    pruef("G7 bauteile importierbar", False, str(ex))

print("ERGEBNIS: %d Fehler" % len(fehler)); sys.exit(1 if fehler else 0)
