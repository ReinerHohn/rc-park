#!/usr/bin/env python3
"""Grobe 3D-Lage einer Schlitzfenster-Ecke NUR zur Kamerawahl (nicht als Messung): Strahl aus einem Foto
geschnitten mit dem Treppenturm-Zylinder (Mitte/Radius aus abdeckung_zonen.json Sonderstelle Treppenturm)."""
import sys, os, json, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import opus_ecken as O  # noqa: E402
n, u, v = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]); cx, cy, r = 1.51, 22.82, 1.62
C, d = O.strahl(O.kam(n), u, v)
a = d[0] ** 2 + d[1] ** 2; b = 2 * (d[0] * (C[0] - cx) + d[1] * (C[1] - cy)); c = (C[0] - cx) ** 2 + (C[1] - cy) ** 2 - r * r
t = (-b - np.sqrt(b * b - 4 * a * c)) / (2 * a); P = C + t * d
print(" ".join(f"{x:.3f}" for x in P))
