#!/usr/bin/env python3
"""anschlussdach_an_stl.py BASIS.stl anschlussdach.json --aus NEU.stl [--stl_massstab 87]
Fuegt das Anschlussdach (bauteile.anschlussdach_spaet, letzter, rein additiver Schritt des Generators: koerper + teil) als weiteres Netz an ein fertiges Modell-STL (mm, 1:87).
Zweck: gepaarte Messung ALT/NEU der Anschlussdach-Stufe ohne Neubau des ganzen Modells (ANNAHME: Netz-Anfuegen statt Boolean-Vereinigung, fuer Sicht/Rendering gleich; Modellrahmen = STL-mm * stl_massstab/1000 = Meter).
Aufruf: tools/py tools/anschlussdach_an_stl.py basis.stl anschlussdach.json --aus neu.stl   rc 0 geschrieben, 3 Anschlussdach nicht gebaut (STL = Basis kopiert).
Verwandt: tools/bauteile.py (anschlussdach_spaet), tools/gepaart_messen.sh, tools/anschlussdach_ecken.py."""
import sys, os, argparse, shutil
import numpy as np
H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)

def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("basis"); ap.add_argument("anschlussdach"); ap.add_argument("--aus", required=True); ap.add_argument("--stl_massstab", type=float, default=87.0)
    a = ap.parse_args(argv)
    import trimesh, bauteile as B
    from manifold3d import Manifold, Mesh
    teil, bel = B.anschlussdach_spaet(Manifold(), a.anschlussdach)
    for b in bel: print("BELEG:", str(b.get("element"))[:200])
    if teil.is_empty() or teil.volume() <= 0:
        shutil.copyfile(a.basis, a.aus); print("Anschlussdach nicht gebaut - STL = Basis"); return 3
    m = teil.to_mesh(); tm = trimesh.Trimesh(np.asarray(m.vert_properties)[:, :3] * 1000.0 / a.stl_massstab, np.asarray(m.tri_verts), process=False)
    base = trimesh.load(a.basis, force="mesh")
    u = trimesh.util.concatenate([base, tm]); u.export(a.aus)       # Basis-STL ist nicht wasserdicht (Union scheitert) -> Netze nebeneinander; fuer Foto-Renderung gleichwertig (Innenflaechen unsichtbar)
    print(f"-> {a.aus}: Basis {len(base.faces)} + Teil {len(tm.faces)} -> {len(u.faces)} Dreiecke, Teilvolumen {teil.volume():.3f} m3")
    return 0

if __name__ == "__main__":
    sys.exit(main())
