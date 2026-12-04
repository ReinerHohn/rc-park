#!/usr/bin/env python3
"""test_v3_vergleich.py - Test fuer tools/v3_vergleich.py (04.12.2026), synthetisch (Quader 40x40x100 mm).
1 gleiche Netze -> 0 Flecken, Median 0 (rote Probe gegen Scheinbefunde)
2 Kette um +2 mm in x verschoben, Wolke von der Kette -> Wandversatz Nord -2 / Sued +2, KEINE oertlichen Flecken; Wolkenpassung Kette ~0, Bezug ~2 mm
3 Vorsprung 6x6x3 mm auf der Nordwand bei z 47-53 -> genau ein Fleck 'kette_vorn' Nord, Hoehe 47-53, Flaeche ~36 mm2; West/Ost 'nur_kette'
4 Vorsprung 2x2 mm (4 mm2 < 9 mm2) -> kein Fleck (Rauschgrenze)
5 Vorzeichen: Vorsprung nur im Bezug -> kette_hinten, NICHT kette_vorn
Aufruf: tools/py tools/test_v3_vergleich.py"""
import os, sys
import numpy as np, trimesh
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import v3_vergleich as V

F = 0
def pruef(ok, txt):
    global F
    print(("    ok " if ok else "FEHLER ") + txt); F += 0 if ok else 1

def quader(ext, mitte):
    m = trimesh.creation.box(extents=ext); m.apply_translation(mitte); return m

basis = quader((40, 40, 100), (0, 0, 50))
anz = lambda e: sum(len(s[k]) for s in e.values() for k in ("nur_kette", "nur_bezug", "kette_vorn", "kette_hinten"))

e = V.vergleichen(basis, basis.copy(), W=300, H=600)
pruef(anz(e) == 0 and all(s["median_abw_mm"] == 0 for s in e.values()), f"1 gleiche Netze: {anz(e)} Flecken, Mediane {[s['median_abw_mm'] for s in e.values()]}")

k = basis.copy(); k.apply_translation((2, 0, 0)); X = k.sample(60000)
e = V.vergleichen(basis, k, X, W=300, H=600)
n, s = e["nord"], e["sued"]
pruef(abs(n["versatz_mm"] + 2) < 0.3 and not n["kette_vorn"] and not n["kette_hinten"], f"2 Nord Wandversatz -2 (Kette vorn), keine oertlichen Flecken: {n['versatz_mm']}")
pruef(abs(s["versatz_mm"] - 2) < 0.3, f"2 Sued Wandversatz +2 (Kette hinten): {s['versatz_mm']}")
pruef(any("wandversatz" in z for z in V.zeilen(e)), "2 Zeile 'wandversatz' im Log")
pruef(n["wolke_kette"]["median_abs_mm"] < 0.3 and abs(n["wolke_bezug"]["median_abs_mm"] - 2) < 0.3,
      f"2 Wolkenpassung Nord Kette {n['wolke_kette']['median_abs_mm']} / Bezug {n['wolke_bezug']['median_abs_mm']}")

k = trimesh.util.concatenate([basis, quader((3, 6, 6), (21.5, 0, 50))])
e = V.vergleichen(basis, k, W=300, H=600)
v = e["nord"]["kette_vorn"]
pruef(len(v) == 1 and abs(v[0]["z_mm"][0] - 47) < 1.5 and abs(v[0]["z_mm"][1] - 53) < 1.5 and 25 < v[0]["flaeche_mm2"] < 50,
      f"3 Vorsprung Nord: {v}")
pruef(bool(e["west"]["nur_kette"]) and bool(e["ost"]["nur_kette"]), f"3 Vorsprung West/Ost nur_kette: {len(e['west']['nur_kette'])}/{len(e['ost']['nur_kette'])}")

k = trimesh.util.concatenate([basis, quader((3, 2, 2), (21.5, 0, 50))])
e = V.vergleichen(basis, k, W=300, H=600)
pruef(not e["nord"]["kette_vorn"], f"4 Vorsprung 2x2 mm unter Rauschgrenze: {e['nord']['kette_vorn']}")

b5 = trimesh.util.concatenate([basis, quader((3, 6, 6), (21.5, 0, 50))])   # Vorsprung nur im Bezug -> Kette dort hinten
e = V.vergleichen(b5, basis.copy(), W=300, H=600)
pruef(e["nord"]["kette_hinten"] and not e["nord"]["kette_vorn"], f"5 Ruecksprung Nord -> hinten {len(e['nord']['kette_hinten'])}, vorn {len(e['nord']['kette_vorn'])}")
print("ZEILEN:", V.zeilen(e)[:2])
print(f"test_v3_vergleich: {F} Fehler"); sys.exit(1 if F else 0)
