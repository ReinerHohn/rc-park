#!/usr/bin/env python3
"""test_geraet_cpu_begruendet.py - Quelltext-Pruefung (10.12.2026, Befund WER170, Nutzerregel 03.12.: alles was auf die GPU kann, auf die GPU).

Regel: in tools/test_*.py steht kein festes `--geraet cpu` ohne Begruendung. Erlaubt ist
  (a) das Geraet kommt aus testgeraet.geraet() (GPU wenn da, sonst CPU), oder
  (b) die Zeile (oder eine der 3 davor) traegt `GERAET-CPU: <Begruendung >= 20 Zeichen>` UND die Datei begrenzt die Rechenfaeden
      (testgeraet.env_cpu bzw. OMP_NUM_THREADS und OPENBLAS_NUM_THREADS).
Dazu: testgeraet.geraet()/env_cpu() verhalten sich wie beschrieben; die GPU-Wache nimmt rcpark-schnelltest-* aus (gpu_wache_befund.AUSNAHMEN-Regel).
Aufruf: tools/py tools/test_geraet_cpu_begruendet.py; rc 0 = bestanden, 1 = Verstoss."""
import os, re, sys, glob

H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
F = []
def pruef(ok, t):
    print(("ok   " if ok else "FEHL ") + t)
    if not ok: F.append(t)

MUSTER = re.compile(r"""--geraet["']?\s*,?\s*["']cpu["']|--geraet\s+cpu""")
BEGR = re.compile(r"GERAET-CPU:\s*(\S.{19,})")
n_feste = 0
for p in sorted(glob.glob(os.path.join(H, "test_*.py"))):
    if os.path.basename(p) == os.path.basename(__file__): continue
    L = open(p, errors="replace").read().splitlines()
    treffer = [i for i, l in enumerate(L) if MUSTER.search(l)]
    for i in treffer:
        n_feste += 1
        nah = "\n".join(L[max(0, i - 3): i + 1])
        pruef(bool(BEGR.search(nah)), f"{os.path.basename(p)}:{i + 1} festes --geraet cpu hat GERAET-CPU-Begruendung")
        txt = "\n".join(L)
        pruef("env_cpu" in txt or ("OMP_NUM_THREADS" in txt and "OPENBLAS_NUM_THREADS" in txt), f"{os.path.basename(p)} begrenzt die Rechenfaeden (CPU bleibt Pruefling)")
for p in sorted(glob.glob(os.path.join(H, "test_*.py"))):   # jede GERAET-CPU-Begruendung (auch ohne --geraet-Aufruf) verlangt Faedenbegrenzung
    if os.path.basename(p) == os.path.basename(__file__): continue
    txt = open(p, errors="replace").read()
    if "GERAET-CPU:" in txt: pruef("OPENBLAS_NUM_THREADS" in txt or "env_cpu" in txt, f"{os.path.basename(p)}: GERAET-CPU-Begruendung + Faedenbegrenzung")
print(f"({n_feste} feste --geraet-cpu-Stellen in tools/test_*.py)")

import testgeraet as TG
os.environ.pop("RCPARK_TEST_GERAET", None)
os.environ["CUDA_VISIBLE_DEVICES"] = ""; pruef(TG.geraet() == "cpu", "CUDA_VISIBLE_DEVICES= -> cpu")
os.environ.pop("CUDA_VISIBLE_DEVICES"); os.environ["RCPARK_TEST_GERAET"] = "cpu"; pruef(TG.geraet() == "cpu", "RCPARK_TEST_GERAET=cpu erzwingt cpu")
os.environ["RCPARK_TEST_GERAET"] = "cuda"; pruef(TG.geraet() == "cuda", "RCPARK_TEST_GERAET=cuda erzwingt cuda")
e = TG.env_cpu({"OMP_NUM_THREADS": "8"}); pruef(e["OMP_NUM_THREADS"] == "2" and e["OPENBLAS_NUM_THREADS"] == "2", "env_cpu begrenzt auf 2 Faeden")
e = TG.env_cpu({"OMP_NUM_THREADS": "1"}); pruef(e["OMP_NUM_THREADS"] == "1", "env_cpu erhoeht nie (1 bleibt 1)")

import gpu_wache_befund as GB
pruef(GB.schluessel("rcpark-schnelltest-wer146", "-", "kanten_tiefe_sweep_flaeche.py") is None, "GPU-Wache: Einheit rcpark-schnelltest-wer146 (Werkzeug des Tests) ergibt keinen Befundschluessel")
pruef(GB.schluessel("rcpark-uhrvar-schnelltest", "-", "kantenstufe.py") is None, "GPU-Wache: auch rcpark-<x>-schnelltest ausgenommen")
pruef(GB.schluessel("rcpark-kette-x", "-", "kantenstufe.py") == "kantenstufe.py", "GPU-Wache: Kettenwerkzeug bleibt Schluessel")
wache = open(os.path.join(H, "gpu_wache.sh")).read()
pruef("*schnelltest*" in wache and "exit 0" in wache.split("*schnelltest*", 1)[1][:80], "gpu_wache.sh beendet sich fuer Einheiten mit 'schnelltest' im Namen ohne Warnung")
print("0 Fehler" if not F else f"{len(F)} Fehler"); sys.exit(1 if F else 0)
