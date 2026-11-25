#!/usr/bin/env python3
"""test_py_umgebung.py - rote Probe fuer die Umgebungswahl von tools/py (25.11.2026).

ANLASS: tools/py tools/test_hoehen_angleich.py -> gen (~/.venvs/rcpark, kein cv2) -> rc 1 'numpy.core.multiarray'; mit venv-seg rc 0.
URSACHE: die Import-Heuristik las nur das Werkzeug selbst (import numpy, trimesh -> gen); cv2 kommt nur ueber das LOKALE Modul
test_hoehensitz (from test_hoehensitz import ...) bzw. hoehen_angleich (import cv2 in einer Funktion).
FIX (generisch): lokale Module (Nachbardateien im Werkzeugordner) transitiv mitlesen; sie heben nur nach seg (Obermenge von gen), nie nach col/gen.
Synthetisch (temporaerer Ordner, PY_ZEIGEN=1, nichts wird ausgefuehrt):
  1 werkzeug: import trimesh + from hilfe import x; hilfe: import cv2           -> seg   (alt: gen = ROT)
  2 werkzeug: import trimesh + import leer; leer: nur numpy                     -> gen
  3 werkzeug: import trimesh + import lazy; lazy: def f(): import pycolmap      -> gen   (lokales pycolmap hebt nicht nach col)
  4 werkzeug: import pycolmap                                                   -> col
  5 Kette a -> b -> c, c: import torch                                          -> seg   (transitiv)
  6 Zyklus a <-> b, nur numpy                                                    -> seg (Vorgabe), kein Haengen
  7 echtes Werkzeug tools/test_hoehen_angleich.py                               -> seg
Aufruf: python3 -I tools/test_py_umgebung.py  (rc 0 = alles gruen). Alt pruefen: PY_STARTER=<pfad> python3 -I tools/test_py_umgebung.py
"""
import os, sys, subprocess, tempfile, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pfade import temp_ordner

HIER = os.path.dirname(os.path.abspath(__file__))
STARTER = os.environ.get("PY_STARTER") or os.path.join(HIER, "py")
F = 0


def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F += 1


def wahl(pfad):
    r = subprocess.run(["bash", STARTER, pfad], env=dict(os.environ, PY_ZEIGEN="1"), capture_output=True, text=True, timeout=30)
    return r.stdout.strip()


def main():
    d = temp_ordner("test_py_umgebung_")
    try:
        def schreib(n, txt):
            p = os.path.join(d, n); open(p, "w").write(txt); return p
        schreib("hilfe.py", "import cv2\nx = 1\n")
        schreib("leer.py", "import numpy as np\n")
        schreib("lazy.py", "def f():\n    import pycolmap\n    return pycolmap\n")
        schreib("c.py", "import torch\n")
        schreib("b.py", "import c\n")
        schreib("z1.py", "import numpy\nimport z2\n")
        schreib("z2.py", "import z1\n")
        faelle = [("w1.py", "import numpy as np, trimesh\nfrom hilfe import x\n", "seg", "trimesh + lokales Modul mit cv2"),
                  ("w2.py", "import trimesh\nimport leer\n", "gen", "trimesh + lokales Modul ohne Spezialimport"),
                  ("w3.py", "import trimesh\nimport lazy\n", "gen", "lokales pycolmap in Funktion hebt nicht nach col"),
                  ("w4.py", "import pycolmap\n", "col", "pycolmap im Werkzeug selbst"),
                  ("w5.py", "import trimesh\nimport b\n", "seg", "transitiv a -> b -> c (torch)"),
                  ("w6.py", "import z1\n", "seg", "Zyklus z1 <-> z2 endet (Vorgabe seg)")]
        for n, txt, soll, was in faelle:
            ist = wahl(schreib(n, txt)); pruef(ist == soll, f"{was}: {ist or '(leer)'} (soll {soll})")
        ist = wahl(os.path.join(HIER, "test_hoehen_angleich.py"))
        pruef(ist == "seg", f"tools/test_hoehen_angleich.py: {ist} (soll seg; cv2 nur ueber test_hoehensitz/hoehen_angleich)")
    finally:
        shutil.rmtree(d, ignore_errors=True)
    print("ERGEBNIS:", "alle Pruefungen bestanden" if F == 0 else f"{F} FEHLER")
    return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
