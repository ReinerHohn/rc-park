#!/usr/bin/env python3
"""punkt_zonen.py <zonen.json> x,y,z [x,y,z ...] - welche Messzonen (Geometrie aus zonen.json des dreiervergleich-Laufs) enthalten einen Weltpunkt?
(29.11.2026, Befund-Pruefsatz: auto-Beobachtungen des umriss_tor nennen nur einen Punkt.) Nur lesen."""
import sys, json
sys.path.insert(0, __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "..", ".."))


def enthalten(geo, p, rand=0.3):
    x, y, z = p
    if not (geo["z0"] - rand <= z <= geo["z1"] + rand): return False
    if geo.get("art") == "rund":
        return ((x - geo["achse"][0]) ** 2 + (y - geo["achse"][1]) ** 2) ** 0.5 <= geo["r"] + rand
    o, d, n = geo["o"], geo["d"], geo["n"]; rx, ry = x - o[0], y - o[1]
    u = rx * d[0] + ry * d[1]; w = rx * n[0] + ry * n[1]
    return geo["u0"] - rand <= u <= geo["u1"] + rand and geo["w0"] - rand <= w <= geo["w1"] + rand


def zonen_fuer(Z, p): return sorted(z for z, e in Z.items() if (e.get("geo") or e) and enthalten(e.get("geo") or e, p))


if __name__ == "__main__":
    Z = json.load(open(sys.argv[1])); Z = Z.get("zonen", Z)
    for a in sys.argv[2:]:
        p = [float(v) for v in a.split(",")]; print(a, zonen_fuer(Z, p))
