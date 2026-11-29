#!/usr/bin/env python3
"""test_galerie_punkte.py - synthetisch, CPU, Sekunden (29.11.2026, V3-Rezept Holzgalerie Nord Schwabentor in der Kette).
Befund Stand 032940 (audit/neben_detail_vorbau_f00.jpg): Kette baut die Galerie als geschlossenen Kasten OHNE Streben; Foto 113130 zeigt 6 Kopfstreben unter dem
Boden, 3 Pfosten, offene Bruestung (Wandbild zwischen Holm und Schwelle). Verwandt: test_vorbau_keine_treppe.py, test_galerie_knaggen_pfosten.py, test_vordach_ohne_kasten.py.
  1. galerie_punkte.senken: heller Streifen mit 6 dunklen Balken (+ Rauschen, + eine Doppelkante) -> 6 Senken an den richtigen u (+-4 cm).
  2. galerie_punkte.mehrheit: 5 Fotos (6, 6, 6, 5, 2) -> 6 (3 einig), Lage = Median; nur 2 einig bei min 3 -> keine Zahl.
  3. galerie_punkte.fuss_z: Streben im Putz enden an der Mauerkante, Mauerwerk darunter dunkel -> Fuss an der Kante (+-5 cm), nicht im Mauerwerk.
  4. bauteile.vorbauten_aus_json mit galerie_punkte.json (6 Streben): Schnitt zwischen Strebenfuss und Boden hat 6 Teile (Streben), Bruestungsfeld offen.
  5. ROTE PROBE OHNE_GALERIE_BAUKASTEN=1 (alter Weg, Stand 032940): 0 Streben im Schnitt, Bruestung geschlossen -> das Mass erkennt den Befund.
  6. GALERIE_BRUESTUNG=zu: Bruestung geschlossen (Variante fuer den Foto-F1-Vergleich)."""
import os, sys, json, shutil
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
from manifold3d import Manifold as M
import trimesh
import bauteile as B
import galerie_punkte as GP
from pfade import temp_ordner

FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)

rng = np.random.default_rng(3)
# 1. Senken
US = [-3.5, -2.0, -0.5, 1.05, 2.6, 4.5]; u0, u1 = -3.7, 5.1; px = GP.PX
uu = np.arange(u0, u1, px); S = np.full((40, len(uu)), 200.0) + rng.normal(0, 6, (40, len(uu)))
for u in US: S[:, np.abs(uu - u) <= 0.09] = 70.0
S[:, np.abs(uu - (-0.5 + 0.17)) <= 0.02] = 120.0                 # Doppelkante neben einer Strebe (Schatten) - darf keine 7. Strebe werden
ss = GP.senken(S); su = [u0 + s["i"] * px for s in ss]
pruef(len(su) == 6 and max(abs(a - b) for a, b in zip(su, US)) < 0.04, f"1. senken: {len(su)} Streben bei {[round(v, 2) for v in su]}, Soll 6 bei {US}")
# 2. Mehrheit
je = [("a", US), ("b", [u + 0.02 for u in US]), ("c", [u - 0.01 for u in US]), ("d", US[:5]), ("e", US[:2])]
m = GP.mehrheit(je, 3)
pruef(m["anzahl"] == 6 and m["einig"] == 3 and abs(m["u"][2] - US[2]) < 0.015 and m["fotos"] == ["a", "b", "c"], f"2. mehrheit: {m['anzahl']} aus {m['einig']} Fotos")
m2 = GP.mehrheit(je[:2] + [("d", US[:5]), ("e", US[:2])], 3)
pruef(m2["anzahl"] is None, f"2. nur 2 einig bei min 3 -> keine Zahl ({m2})")
# 3. Strebenfuss
z_oben = 10.4; zz = z_oben - (np.arange(120) + 0.5) * px                 # 2,4 m Wandstreifen
Sw = np.full((120, len(uu)), 210.0) + rng.normal(0, 5, (120, len(uu))); kante = 8.9
Sw[zz < kante] = 90.0 + rng.normal(0, 25, ((zz < kante).sum(), len(uu)))     # Mauerwerk dunkel, unruhig
for u in US: Sw[np.ix_(zz >= kante, np.abs(uu - u) <= 0.09)] = 70.0
zf = GP.fuss_z(Sw, [(u - u0) / px for u in US], z_oben)
pruef(zf is not None and abs(zf - kante) < 0.05, f"3. fuss_z {zf}, Soll {kante} (Mauerkante)")

# 4.-6. Bau
def als_trimesh(m):
    t = m.to_mesh(); return trimesh.Trimesh(np.asarray(t.vert_properties)[:, :3], np.asarray(t.tri_verts), process=False)
def teile_im_schnitt(km, z, x0=0.05):
    """Waagerechter Schnitt (manifold slice) vor der Wand (x > x0): Zahl der Teile, Flaeche."""
    vor = km ^ M.cube((20, 40, 40)).translate((x0, -20, -10)); cs = vor.slice(z)
    teile = [c for c in cs.decompose() if c.area() > 1e-4]
    return len(teile), float(sum(c.area() for c in teile))

KASTEN = dict(z_unten=10.49, z_oben=11.95, u0=-3.67, u1=5.13, breite=8.8)
G = dict(u0=-3.82, u1=4.7, z_boden=10.62, z_holm=12.62, z_dach=16.02, w=0.85, w_wand=0.0, pfosten=[-3.71, 4.59], streben=6, z_fuss=9.45,
         vordach=dict(z_traufe=16.42, w_traufe=0.92, z_anschluss=20.21, u0=-3.82, u1=4.7))
KM = dict(ausladung=1.31, kasten=KASTEN, pfosten=[dict(u=-3.54, breite=0.2), dict(u=0.34, breite=0.2)], linien=[])
GRP = dict(u0=-3.82, u1=4.7, z0=9.86, z1=20.42, raster=0.2, w=[[0.0]], koerper=dict(u0=-3.82, u1=4.7, z0=9.86, z1=13.1, w_median=1.2), galerie=G, kanten_mass=KM)
GPJ = dict(fassaden=[dict(id="f00", gruppe=0, streben=dict(anzahl=6, u=US, mad=[0.01] * 6, einig=16, fotos_gut=30, z_fuss=8.85, z_fuss_mad=0.04))])
td = temp_ordner("test_galerie_punkte_")
try:
    wand = M.cube((6, 14, 22)).translate((-6, -7, 0))
    f = os.path.join(td, "vorbauten_auto.json"); json.dump(dict(fassaden=[dict(id="f00", o=[0.0, 0.0], d=[0.0, 1.0], n=[1.0, 0.0], w_wand=0.0, gruppen=[GRP])]), open(f, "w"))
    json.dump(GPJ, open(os.path.join(td, "galerie_punkte.json"), "w"))
    def bau(env=None):
        alt = {k_: os.environ.get(k_) for k_ in (env or {})}; os.environ.update(env or {})
        try: return B.vorbauten_aus_json(wand, f)
        finally:
            for k_, v_ in alt.items():
                if v_ is None: os.environ.pop(k_, None)
                else: os.environ[k_] = v_
    z_st = 0.5 * (8.85 + 0.35 + 10.49)                                   # unter dem Boden, ueber dem Strebenfuss-Klotz
    z_br = 11.2                                                          # Bruestungsfeld zwischen Schwelle (bis 10,84) und Holm (ab 11,75)
    k4, b4 = bau()
    n4, _ = teile_im_schnitt(k4, z_st); _, a4 = teile_im_schnitt(k4, z_br)
    pruef(n4 == 6, f"4. Baukasten: {n4} Streben im Schnitt z {z_st:.2f}, Soll 6")
    pruef("Wand.galerie" in json.dumps(b4, ensure_ascii=False), "4. Beleg nennt den Baustein Wand.galerie")
    k5, b5 = bau({"OHNE_GALERIE_BAUKASTEN": "1"})
    n5, _ = teile_im_schnitt(k5, z_st); _, a5 = teile_im_schnitt(k5, z_br)
    pruef(n5 == 0, f"5. ROTE PROBE alter Weg: {n5} Streben (Soll 0 = Befund 032940)")
    pruef(a4 < 0.5 * a5, f"4./5. Bruestungsfeld offen: Schnittflaeche z {z_br} neu {a4:.2f} m2 gegen alt (geschlossener Kasten) {a5:.2f} m2")
    k6, _ = bau({"GALERIE_BRUESTUNG": "zu"}); _, a6 = teile_im_schnitt(k6, z_br)
    pruef(a6 > 2 * a4, f"6. GALERIE_BRUESTUNG=zu: Feld geschlossen ({a6:.2f} m2 gegen offen {a4:.2f} m2)")
    tm = als_trimesh(k4); dicke = None
    pruef(tm.is_watertight, "4. Koerper geschlossen (druckbar)")
finally:
    shutil.rmtree(td, ignore_errors=True)
if FEHLER: print("FEHLER test_galerie_punkte:", len(FEHLER)); sys.exit(1)
print("    ok test_galerie_punkte")
