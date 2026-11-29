#!/usr/bin/env python3
"""einzelteile_probe.py <stl> <zonen.json> <zone> [...] - zerfaellt eine Messzone im STL in zusammenhaengende Einzelteile? (29.11.2026, Coordinator:
Zonen je Einzelteil - Ziffer, Zeiger, Konsole, Traufkasten je Seite). Zaehlt Komponenten und ihre Groesse. Nur lesen."""
import sys, os, json, tempfile
import numpy as np, trimesh
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import konvergenz as KV

stl, zj = sys.argv[1], sys.argv[2]; Z = json.load(open(zj)); Z = Z.get("zonen", Z)
obj = json.load(open("/home/oem/git/rc-park/modelle/schwabentor-1122/objekt.json"))
with tempfile.TemporaryDirectory(dir="/media/oem/rcdaten/tmp") as td:
    KV.teile_schreiben(stl, obj, {z: dict(geo=Z[z]["geo"]) for z in sys.argv[3:]}, td)
    for z in sys.argv[3:]:
        p = os.path.join(td, z + ".stl")
        if not os.path.exists(p): print(z, "leer"); continue
        m = trimesh.load(p, force="mesh"); m.merge_vertices(); m.apply_scale(0.087)
        K = m.split(only_watertight=False); ex = sorted((float(np.ptp(k.vertices, 0).max()) for k in K), reverse=True)
        print(f"{z}: {len(m.faces)} Dreiecke, {len(K)} Komponenten, groesste Ausdehnung (m) {[round(e, 2) for e in ex[:12]]}, >= 0,07 m: {sum(e >= 0.07 for e in ex)}")
