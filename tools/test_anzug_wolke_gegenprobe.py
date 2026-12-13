#!/usr/bin/env python3
"""Test anzug_wolke_gegenprobe: synthetische Wand mit bekannter Neigung (8 mm/m) -> Wolkenmodus-Neigung muss ~8 mm/m sein. rc 0 = ok."""
import os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import anzug_wolke_gegenprobe as A
rng = np.random.default_rng(0); z = rng.uniform(1, 35, 60000); u = rng.uniform(-5, 5, z.size)
w = 0.008 * (z - 18) + rng.normal(0, 0.02, z.size)
P = np.c_[u, w, z]
wand = dict(n=[0.0, 1.0], o=[0.0, 0.0], w=0.0)       # n=+y: u=x, w=y
bands, _ = A.messen(P, wand)
zz = np.array([b[0] for b in bands]); dd = np.array([b[1] for b in bands]); s = A.theil_sen(zz, dd)[0]
ok = s is not None and abs(s - 0.008) < 0.0015
print("Neigung", s, "ok" if ok else "ROT: Wolken-Anzug falsch gemessen"); sys.exit(0 if ok else 1)
