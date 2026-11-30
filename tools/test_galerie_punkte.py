#!/usr/bin/env python3
"""test_galerie_punkte.py - synthetisch, CPU, Sekunden (29.11.2026, V3-Rezept Holzgalerie Nord Schwabentor in der Kette).
Befund Stand 032940 (audit/neben_detail_vorbau_f00.jpg): Kette baut die Galerie als geschlossenen Kasten OHNE Streben; Foto 113130 zeigt 6 Kopfstreben unter dem
Boden, 3 Pfosten, offene Bruestung (Wandbild zwischen Holm und Schwelle). Verwandt: test_vorbau_keine_treppe.py, test_galerie_knaggen_pfosten.py, test_vordach_ohne_kasten.py.
  1. galerie_punkte.senken: heller Streifen mit 6 dunklen Balken (+ Rauschen, + eine Doppelkante) -> 6 Senken an den richtigen u (+-4 cm).
  2. galerie_punkte.mehrheit: 5 Fotos (6, 6, 6, 5, 2) -> 6 (3 einig), Lage = Median; nur 2 einig bei min 3 -> keine Zahl.
  3. galerie_punkte.fuss_z: Streben im Putz enden an der Mauerkante, Mauerwerk darunter dunkel -> Fuss an der Kante (+-5 cm), nicht im Mauerwerk.
  4. bauteile.vorbauten_aus_json mit galerie_punkte.json (6 Streben): Schnitt zwischen Strebenfuss und Boden hat 6 Teile (Streben), Bruestungsfeld offen.
  5. ROTE PROBE OHNE_GALERIE_BAUKASTEN=1 (alter Weg, Stand 032940): 0 Streben im Schnitt, Bruestung geschlossen -> das Mass erkennt den Befund.
  6. GALERIE_BRUESTUNG=zu: Bruestung geschlossen (Variante fuer den Foto-F1-Vergleich).
Runde 2 (30.11.2026, Koordinator: Balkenkoepfe, Pfosten am oberen Holm, geschweiftes Vordach unsymmetrisch):
  7. konsole_mass: Frontstreifen mit Boden (dunkel), Kopf 0,30 x 0,34 m je Strebe, Strebe 0,18 m darunter -> Hoehe/Breite +-4 cm; Bau: Schnitt knapp unter dem
     Boden hat 6 Koepfe so breit wie gemessen, ROTE PROBE OHNE_KONSOLE_BAUKASTEN=1 -> Schnitt nur Strebenbreite.
  8. pfosten_am_holm: 5 Fotos, Pfosten an 3 Orten oben UND in der Mitte dunkel, Kopfband nur oben, Gemaeldefigur nur in der Mitte -> genau die 3 Pfosten.
  9. vordach_profil.flaechen / bauteile.vordach_walm mit As_r != As: rechter Walm anders als linker (Schnitt auf halber Hoehe unsymmetrisch); As_r=None = wie bisher."""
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
# 2b. STREBEN JE ORT (30.11.2026, Befund vorbau_f00: 19 Fotos zaehlen 5, 11 zaehlen 6 -> keine Zahl -> keine Streben gebaut)
#     Endstrebe bei 4,5 vor einem dunklen Pfeiler (u >= 4,3): frontal verschmolzen (Lauf breiter als eine Strebe), in 4 Schraegfotos frei; 2 Fotos mit Nachbarhaus
#     im Vordergrund ab u 2,0 (heller, Fensterkanten bei 2,9/3,6); 2 Fotos mit Draht bei 0,3; 9 frontal. Soll: 6 Orte an den richtigen u, Zahl je Foto bleibt uneinig (rote Probe).
def foto(frei, verdeckt=False, draht=False):
    S_ = np.full((40, len(uu)), 200.0) + rng.normal(0, 6, (40, len(uu)))
    S_[:, uu >= (4.62 if frei else 4.3)] = 75.0                       # Pfeiler dunkel; schraeg: Strebe steht frei davor (Putz zwischen Strebe und Pfeiler)
    for u in US: S_[:, np.abs(uu - u) <= 0.09] = 70.0
    if verdeckt:
        S_[:, uu >= 2.0] = 235.0
        for u in (2.9, 3.6): S_[:, np.abs(uu - u) <= 0.06] = 60.0
    if draht: S_[:, np.abs(uu - 0.3) <= 0.03] = 90.0
    return S_
fotos = [foto(False) for _ in range(9)] + [foto(True) for _ in range(4)] + [foto(False, verdeckt=True) for _ in range(2)] + [foto(False, draht=True) for _ in range(2)]
zahlen = [("f%d" % i, [u0 + s["i"] * px for s in GP.senken(S_)]) for i, S_ in enumerate(fotos)]
m0 = GP.mehrheit(zahlen, 3)
orte, zj = GP.streben_je_ort(fotos)
uo = [u0 + o["i"] * px for o in orte]
pruef(len(uo) == 6 and max(abs(a - b) for a, b in zip(uo, US)) < 0.05, f"2b. streben_je_ort: {len(uo)} Orte {[round(v, 2) for v in uo]}, Soll 6 bei {US} (Zahlen je Foto {[len(z) for _, z in zahlen]})")
pruef(orte and orte[-1]["unbestimmt"] >= 7 and orte[-1]["dunkel"] >= 3, f"2b. Endstrebe vor dem Pfeiler: frontal unbestimmt, schraeg dunkel ({orte[-1] if orte else None})")
pruef(m0 is None or m0.get("anzahl") != 6, f"2b. ROTE PROBE: Mehrheit der Zahl je Foto findet die 6 nicht ({m0 and m0.get('anzahl')})")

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
# 7a. Balkenkoepfe synthetisch
zk = 10.79 - (np.arange(60) + 0.5) * px; Sf = np.full((60, len(uu)), 200.0) + rng.normal(0, 4, (60, len(uu))) + 30 * (zk[:, None] - 9.9)   # Wand, unten heller (Verlauf)
Sf[zk >= 10.49] = 40.0 + rng.normal(0, 4, ((zk >= 10.49).sum(), len(uu)))                       # Schwelle/Boden gleichmaessig dunkel
for u in US:
    Sf[np.ix_((zk < 10.49) & (zk >= 10.19), np.abs(uu - u) <= 0.17)] = 60.0                        # Kopf 0,30 hoch, 0,34 breit
    Sf[np.ix_(zk < 10.19, np.abs(uu - (u - 0.05)) <= 0.09)] = 60.0                                  # Strebe darunter, schraeg -> etwas daneben
km_ = GP.konsole_mass(Sf, [(u - u0) / px for u in US], 10.79)
pruef(km_ is not None and abs(km_["h"] - 0.30) < 0.04 and abs(km_["b"] - 0.34) < 0.06 and abs(km_["z_oben"] - 10.49) < 0.04, f"7. konsole_mass {km_}, Soll h 0,30 b 0,34 z_oben 10,49")
# 8. Pfosten am oberen Holm je Ort
PFU = [-3.2, 0.3, 4.4]; Po, Pm = [], []                                              # Streifenenden (< 0,3 m) zaehlen nicht (Pfeilerkante)
for i_ in range(5):
    po = np.ones(len(uu)) + rng.normal(0, 0.03, len(uu)); pm = np.ones(len(uu)) + rng.normal(0, 0.03, len(uu))
    for u in PFU: po[np.abs(uu - u) <= 0.1] = 0.5; pm[np.abs(uu - u) <= 0.1] = 0.5
    po[np.abs(uu - 1.6) <= 0.15] = 0.55                                                             # Kopfband/Knagge nur oben
    pm[np.abs(uu - 2.6) <= 0.12] = 0.5                                                              # Figur im Wandbild nur in der Mitte
    if i_ == 0: pm[np.abs(uu - (-1.5)) <= 0.05] = 0.4                                               # Draht in einem Foto
    Po.append(po); Pm.append(pm)
L8 = GP.pfosten_am_holm(Po, Pm); u8 = [u0 + e["i"] * px for e in L8]
pruef(len(u8) == 3 and max(abs(a - b) for a, b in zip(u8, PFU)) < 0.05, f"8. pfosten_am_holm: {[round(v, 2) for v in u8]}, Soll {PFU}")
KN = dict(h=0.30, b=0.34, z_oben=10.49, h_mad=0.03, b_mad=0.03, fotos=12, gemessen=True)
GPJ = dict(fassaden=[dict(id="f00", gruppe=0, streben=dict(anzahl=6, u=US, mad=[0.01] * 6, einig=16, fotos_gut=30, z_fuss=8.85, z_fuss_mad=0.04, konsole=KN))])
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
    z_k = 10.49 - 0.15                                                   # mitten im Balkenkopf
    n7, a7 = teile_im_schnitt(k4, z_k); k7, b7 = bau({"OHNE_KONSOLE_BAUKASTEN": "1"}); n7r, a7r = teile_im_schnitt(k7, z_k)
    pruef(n7 == 6 and a7 > 2.5 * a7r, f"7. Balkenkoepfe: {n7} Teile, Flaeche {a7:.2f} m2 im Schnitt z {z_k:.2f}; ROTE PROBE ohne Koepfe {n7r} Teile {a7r:.2f} m2")
    pruef("Balkenkoepfe" in json.dumps(b4, ensure_ascii=False) and "Balkenkoepfe" not in json.dumps(b7, ensure_ascii=False), "7. Beleg nennt die Balkenkoepfe (nur mit)")
    tm = als_trimesh(k4); dicke = None
    pruef(tm.is_watertight, "4. Koerper geschlossen (druckbar)")
finally:
    shutil.rmtree(td, ignore_errors=True)
# 9. Vordach unsymmetrisch
import vordach_profil as VP
p9 = dict(u0=-4.0, u1=5.0, w_a=0.0, w_t=1.4, z_t=16.6, z_a=20.2, c=1.0, As=1.2)
Q0 = np.array(VP.flaechen(p9)); Q1 = np.array(VP.flaechen(dict(p9, As_l=1.2, As_r=0.4)))
pruef(np.allclose(Q0, np.array(VP.flaechen(dict(p9, As_l=1.2, As_r=1.2)))), "9. flaechen: As_l = As_r = As wie bisher")
pruef(abs(Q1[:, :, 0].max() - Q0[:, :, 0].max()) < 1e-9 and Q1[-3, 2, 0] > Q0[-3, 2, 0] + 0.5, "9. flaechen: rechter Walm mit As_r 0,4 reicht oben weiter nach rechts")
W9 = B.Wand(np.array([0.0, 0.0]), np.array([0.0, 1.0]), aussen=np.array([1.0, 0.0]))
v_s = B.vordach_walm(W9, -4.0, 5.0, 0.0, 1.4, 16.6, 20.2, c=1.0, As=1.2); v_a = B.vordach_walm(W9, -4.0, 5.0, 0.0, 1.4, 16.6, 20.2, c=1.0, As=1.2, As_r=0.4)
def u_bereich(m, z):
    t = m.to_mesh(); V = np.asarray(t.vert_properties)[:, :3]; cs = m.slice(z).to_polygons(); P = np.vstack([np.asarray(c) for c in cs]); return P[:, 1].min(), P[:, 1].max()
s_ = u_bereich(v_s, 19.5); a_ = u_bereich(v_a, 19.5)
pruef(abs(s_[0] - a_[0]) < 0.02 and a_[1] > s_[1] + 0.3, f"9. vordach_walm As_r: Schnitt z 19,5 u {s_[0]:.2f}..{s_[1]:.2f} (symm.) gegen {a_[0]:.2f}..{a_[1]:.2f} (rechts weiter)")
pruef(v_a.volume() > v_s.volume() and als_trimesh(v_a).is_watertight, "9. vordach_walm As_r: groesser und geschlossen")
if FEHLER: print("FEHLER test_galerie_punkte:", len(FEHLER)); sys.exit(1)
print("    ok test_galerie_punkte")
