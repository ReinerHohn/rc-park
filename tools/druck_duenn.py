#!/usr/bin/env python3
"""druck_duenn.py - DRUCKBARKEIT: Stellen duenner als die Mindeststaerke (Standard 0,8 mm im Druck) per Querschnitten (generisch, jedes STL).

Warum (Blindpruefer 30.11.2026, Befund 6): Turm hohl mit 1,2 mm Wand; wo spaeter Fugen/Ruecksprunge einschneiden oder Platten mit Spalt vor der Wand
liegen, bleiben ueber 1800 Querschnitte unter 0,8 mm (Nord-Ost-Ecke, Suedwand), die Zwiebelspitze ~0,4 mm. Der Strahl-Vorcheck (druck_vorcheck.py,
Grenze 0,4 mm, Strahl entlang der Innennormalen) meldet auch jede Kante/Spitze und trennt das nicht.
Mass hier: waagerechte Schnitte (z) und senkrechte Schnitte (x, y) im Abstand --schritt_mm; je Schnittflaeche (shapely) die morphologische Oeffnung
mit Radius min/2: was dabei verschwindet, ist duenner als die Mindeststaerke. Ecken runden dabei nur minimal ab (Flaeche < --min_flaeche_mm2) und
zaehlen nicht. Eine Stelle = Restflaeche >= --min_flaeche_mm2 UND Laenge >= --min_laenge_mm.

Aufruf (venv-seg, shapely):  /media/oem/scan/venv-seg/bin/python -I tools/druck_duenn.py <stl in Druck-mm> [--min_mm 0.8] [--schritt_mm 2]
                              [--json aus.json] [--max_stellen 0]
rc 0 = keine duenne Stelle (bzw. <= --max_stellen), rc 3 = duenne Stellen gefunden (Liste mit Lage), rc 2 = Aufruffehler.
Verwandt: tools/druck_vorcheck.py (Strahl-Dicke, Ueberhang), tools/pruefstand.py wandstaerke, tools/test_druck_duenn.py (synthetisch rot/gruen).
"""
import sys, os, json, argparse
import numpy as np, trimesh


def schnitt_stellen(m, achse, pos, min_mm, min_flaeche, min_laenge):
    """Duenne Stellen eines Schnitts (Ebene senkrecht zur Achse 0/1/2 bei pos). -> Liste dict(flaeche, laenge, mitte[3])."""
    from shapely.geometry import Polygon, MultiPolygon
    from shapely.ops import unary_union
    n = np.zeros(3); n[achse] = 1.0; o = np.zeros(3); o[achse] = pos
    s = m.section(plane_origin=o, plane_normal=n)
    if s is None: return []
    try: p2, T = s.to_2D(normal=n)
    except Exception: return []
    polys = []
    for pg in p2.polygons_full:
        if pg is not None and pg.is_valid and pg.area > 1e-6: polys.append(pg)
    if not polys: return []
    G = unary_union(polys); r = 0.5 * min_mm
    rest = G.difference(G.buffer(-r, join_style=2).buffer(r, join_style=2))
    out = []
    for g in (rest.geoms if hasattr(rest, "geoms") else [rest]):
        if g.is_empty or g.area < min_flaeche: continue
        x0, y0, x1, y1 = g.bounds; L = float(np.hypot(x1 - x0, y1 - y0))
        if L < min_laenge: continue
        c = np.array([g.centroid.x, g.centroid.y, 0.0, 1.0]); w = (T @ c)[:3]
        out.append(dict(flaeche_mm2=round(float(g.area), 3), laenge_mm=round(L, 2), mitte=np.round(w, 1).tolist(), achse="xyz"[achse], pos=round(float(pos), 2)))
    return out


def duenne_stellen(m, min_mm=0.8, schritt_mm=2.0, min_flaeche=0.3, min_laenge=2.0, achsen=(0, 1, 2)):
    """Alle duennen Stellen ueber Schnitte entlang der Achsen. -> Liste dict."""
    S = []
    for a in achsen:
        lo, hi = m.bounds[0, a] + 0.5 * schritt_mm, m.bounds[1, a]
        for p in np.arange(lo, hi, schritt_mm): S += schnitt_stellen(m, a, p, min_mm, min_flaeche, min_laenge)
    return S


def haufen(S, r=10.0):
    """Stellen zu Haufen (Lage +- r mm) zusammenfassen, groesste zuerst."""
    H = []
    for s in sorted(S, key=lambda s: -s["flaeche_mm2"]):
        for h in H:
            if np.linalg.norm(np.asarray(h["mitte"]) - np.asarray(s["mitte"])) < r: h["n"] += 1; h["flaeche_max"] = max(h["flaeche_max"], s["flaeche_mm2"]); break
        else: H.append(dict(mitte=s["mitte"], n=1, flaeche_max=s["flaeche_mm2"], achse=s["achse"]))
    return sorted(H, key=lambda h: -h["n"])


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("stl"); ap.add_argument("--min_mm", type=float, default=0.8); ap.add_argument("--schritt_mm", type=float, default=2.0)
    ap.add_argument("--min_flaeche_mm2", type=float, default=0.3); ap.add_argument("--min_laenge_mm", type=float, default=2.0); ap.add_argument("--json")
    ap.add_argument("--max_stellen", type=int, default=0)
    a = ap.parse_args(argv)
    if not os.path.exists(a.stl): print("STL fehlt:", a.stl); return 2
    m = trimesh.load(a.stl, force="mesh"); S = duenne_stellen(m, a.min_mm, a.schritt_mm, a.min_flaeche_mm2, a.min_laenge_mm); H = haufen(S)
    erg = dict(stl=a.stl, min_mm=a.min_mm, schritt_mm=a.schritt_mm, stellen=len(S), haufen=H[:30])
    if a.json: json.dump(erg, open(a.json, "w"), indent=1)
    print(f"DRUCK-DUENN {a.stl}: {len(S)} duenne Querschnittstellen < {a.min_mm} mm (Schritt {a.schritt_mm} mm), {len(H)} Haufen")
    for h in H[:10]: print(f"  bei {h['mitte']} mm: {h['n']} Schnitte, Flaeche bis {h['flaeche_max']} mm2 (Achse {h['achse']})")
    return 0 if len(S) <= a.max_stellen else 3


if __name__ == "__main__":
    sys.exit(main())
