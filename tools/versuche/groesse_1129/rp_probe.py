#!/usr/bin/env python3
"""rp_probe.py <dv-ordner> - die eine Rueckprojektion (tools/rueckprojektion.py) auf einem dreiervergleich-Lauf (k1129a gegen v3_a): Befunde je Modell,
gepaart Kette gegen V3 (29.11.2026, Probe der neuen Urteilslogik an echten Messungen, nur lesen)."""
import sys, os, json, collections
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import rueckprojektion as RP

D = sys.argv[1]; kn = sys.argv[2] if len(sys.argv) > 2 else "k1129a"; vn = sys.argv[3] if len(sys.argv) > 3 else "v3_a"
K = json.load(open(os.path.join(D, f"mess_{kn}.json")))["teile"]; V = json.load(open(os.path.join(D, f"mess_{vn}.json")))["teile"]
UK = {z: RP.bauteil(K[z]) for z in K}; UV = {z: RP.bauteil(V[z]) for z in V}
sk = RP.ausreisser({z: e for z, e in UK.items() if e.get("fehlt") is not None}); sv = RP.ausreisser({z: e for z, e in UV.items() if e.get("fehlt") is not None})
G = {z: RP.gepaart(V.get(z, {}), K[z]) for z in K}
print("gepaart Kette gegen V3:", dict(collections.Counter(g["urteil"] for g in G.values())))
for nm, U, s in ((kn, UK, sk), (vn, UV, sv)):
    print(f"{nm}: Befunde", dict(collections.Counter(b for e in U.values() for b in e["befunde"])), "Ausreisser-Schwellen", s,
          "kein Urteil", sum(e["urteil"] == "kein Urteil" for e in U.values()), "von", len(U))
for z in sorted(G, key=lambda z: G[z].get("d") or 0):
    g = G[z]
    if g["urteil"] in ("schlechter", "besser"):
        print(f"  {z}: Kette {g['urteil']} als V3  F1 {g['alt']:.3f}->{g['neu']:.3f} (d {g['d']:+.3f}, Schwelle {g['schwelle']:+.3f}, {g['n']} Fotos) "
              f"Richtung {g['richtung']}  Befunde Kette {UK[z]['befunde']}")
