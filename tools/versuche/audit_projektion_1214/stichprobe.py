#!/usr/bin/env python3
"""T1-Stichprobe: 5 zufaellige in gesamtkette.py genannte Stufen-Dateien ohne Treffer von suche.py; zeigt lockere Kandidatenzeilen zum Gegenlesen von Hand. Seed 1214."""
import re, random, os, sys
sys.path.insert(0, os.path.dirname(__file__)); import suche
R = suche.R
k = open(os.path.join(R, "tools", "gesamtkette.py"), encoding="utf-8").read()
names = sorted(set(re.findall(r"\b([a-z][a-z0-9_]+)\.py", k)))
n, out = suche.suche(); hit = {l.split(":")[0] for l in out}
c = [x for x in names if os.path.exists(os.path.join(R, "tools", x + ".py")) and f"tools/{x}.py" not in hit and not x.startswith("test_")]
print("genannt", len(names), "ohne_treffer", len(c)); random.seed(1214); s = random.sample(c, 5); print(s)
for x in s:
    L = open(os.path.join(R, "tools", x + ".py"), encoding="utf-8", errors="replace").read().splitlines()
    print("==", x, len(L))
    for i, l in enumerate(L, 1):
        if re.search(r"np\.dot|clip\(|round\(|wand|ebene|raster|einrast|snap|proj", l, re.I) and not l.strip().startswith(("import", "from", "#")):
            print(i, l.strip()[:150])
