#!/usr/bin/env python3
"""Test bauteile.splitter_entfernen (18.12.2026, P0-C Runde 3): Null-Volumen-Splitter entfernen OHNE Manifold.decompose().
Ursache OOM Schwabentor (gedrehte Turmwaende): decompose braucht Speicher ~ Komponenten x Dreiecke (Pruefkoerper 330k Dreiecke: 800 Splitter +290 MB,
5000 Splitter > 6 GB -> std::bad_alloc). Pruefung mit harter Speichergrenze (RLIMIT_AS 2 GB) im Kindprozess: 180k Dreiecke + 3000 Splitter muessen durchgehen,
Volumen/Hauptteile bleiben, alle Splitter weg; ohne Splitter Koerper unveraendert (gleiches Objekt)."""
import os, sys, subprocess, json
HIER = os.path.dirname(os.path.abspath(__file__))
KIND = r'''
import sys, json, resource
resource.setrlimit(resource.RLIMIT_CORE, (0, 0)); resource.setrlimit(resource.RLIMIT_AS, (2 * 1024 ** 3, 2 * 1024 ** 3))
sys.path.insert(0, sys.argv[1])
import manifold3d
from manifold3d import Manifold as M
from bauteile import splitter_entfernen
b = M.sphere(10.0, 600) + M.cube((3, 3, 3)).translate((30, 0, 0))
kl = M.batch_boolean([M.cube((0.01, 0.01, 0.01)).translate((40 + 0.05 * (i % 400), 0.05 * (i // 400), 0)) for i in range(3000)], manifold3d.OpType.Add)
k2, nk, ns = splitter_entfernen(b + kl)
k3, nk3, ns3 = splitter_entfernen(b)
print(json.dumps(dict(nk=nk, ns=ns, vol=k2.volume(), soll=b.volume(), teile=len(k2.decompose()), gleich=k3 is b, ns3=ns3)))
'''
def main():
    r = subprocess.run([sys.executable, "-I", "-c", KIND, HIER], capture_output=True, text=True, timeout=600, env=dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1"))
    if r.returncode != 0: print("FEHLER: Kindprozess rc", r.returncode, r.stderr[-400:]); return 1
    e = json.loads(r.stdout.strip().splitlines()[-1]); n = 0
    for ok, t in ((e["ns"] == 3000 and e["nk"] == 3002, f"3000 Splitter erkannt ({e['nk']} Komponenten, {e['ns']} entfernt) unter 2 GB Speichergrenze"),
                  (abs(e["vol"] - e["soll"]) < 1e-6 * e["soll"] and e["teile"] == 2, f"Volumen bleibt ({e['vol']:.3f} = {e['soll']:.3f}), 2 echte Teile bleiben"),
                  (e["gleich"] and e["ns3"] == 0, "ohne Splitter: Koerper unveraendert")):
        print(("    ok " if ok else "FEHLER: ") + t); n += 0 if ok else 1
    print("alle Splitter-Pruefungen bestanden" if not n else f"{n} FEHLER"); return 1 if n else 0
if __name__ == "__main__": sys.exit(main())
