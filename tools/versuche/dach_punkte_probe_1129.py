#!/usr/bin/env python3
"""dach_punkte_probe_1129.py <stand.stl> <dach_punkte.json> <aus.stl> - PROBE (29.11.2026): Kettenstand-STL mit ausgetauschtem Dach fuer die Foto-F1-Messung.
Ersetzt im STL alles ab der Traufstirn (Traufecke - 0,25 m) ausserhalb des Grundrisses des obersten Rings durch das Punktedach (Ringe aus tools/dach_punkte.py,
Hull je Ringpaar wie bauteile.zeltdach_aus_punkten) + Dachkopf (oberste Flaeche bis zur Achse, bauteile.dach_spitze). Innerhalb des obersten Rings bleiben Dachkern und
Laterne des Stands. Kein Ersatz fuer den Generatorweg (bauteile.dach_aus_profil), nur damit die Rueckprojektion ohne Teilbau (Kette laeuft) messbar ist.
Massstab: STL in mm bei 1:87 (objekt.json stl_massstab), Rahmen = Objektrahmen."""
import sys, os, json, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import trimesh
from manifold3d import Manifold as M, Mesh
import bauteile as B

stl, pj, aus = sys.argv[1:4]; SC = 87.0 / 1000.0
E = json.load(open(pj)); RG = [np.asarray(r, float) for r in E["ringe"]]
m = trimesh.load(stl); alt = M(Mesh(vert_properties=np.asarray(m.vertices * SC, np.float32), tri_verts=np.asarray(m.faces, np.uint32)))
print("Stand", alt.bounding_box(), "Koerper", len(alt.decompose()))
z_cut = float(min(r[2] for r in RG[0])) - 0.25; lo, hi = np.array(alt.bounding_box()[:3]), np.array(alt.bounding_box()[3:])
weg = M.cube((hi[0] - lo[0] + 20, hi[1] - lo[1] + 20, hi[2] - z_cut + 5)).translate((lo[0] - 10, lo[1] - 10, z_cut))
top = RG[-1]; kern = M.hull_points(np.vstack([np.c_[top[:, :2], np.full(4, z_cut - 1)], np.c_[top[:, :2], np.full(4, hi[2] + 2)]]).tolist())
neu = alt - (weg - kern)
teile = [M.hull_points(np.vstack([np.c_[RG[0][:, :2], np.full(4, z_cut - 0.02)], RG[0]]).tolist())]           # Traufstirn (Ecke -> 0,25 m darunter)
teile += [M.hull_points(np.vstack([a, b]).tolist()) for a, b in zip(RG[:-1], RG[1:])]
sp, sp_h = B.dach_spitze([r.tolist() for r in RG], hi[2]); print(sp_h)
if sp is not None: teile.append(M.hull_points(np.vstack([top, [sp]]).tolist()))
for t in teile: neu = neu + t
mm = neu.to_mesh(); vt = np.asarray(mm.vert_properties)[:, :3] / SC
trimesh.Trimesh(vt, np.asarray(mm.tri_verts), process=False).export(aus)
print("->", aus, "Koerper", len(neu.decompose()), "Volumen m3 alt/neu", round(alt.volume(), 1), round(neu.volume(), 1))
