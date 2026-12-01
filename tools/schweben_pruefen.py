#!/usr/bin/env python3
"""schweben_pruefen.py <netz.stl> [--massstab 87] [--tor] [--json AUS] - SCHWEBENDE TEILE: traegt jedes Teil auf seinen Traeger? (29.11.2026, Befund 1129b)

Befund (Nutzer 16:25, 3D-Viewer 'Schwabentor 3D, Version 2', Stand 1129b): Laterne schwebt ueber der Dachspitze, Dach wirkt abgeschnitten. Gut-gegen-Schlecht
(/media/oem/rcdaten/tmp/agent_traufe_1129/laterne.jpg): im STL (1129a UND 1129b) steht die Laterne auf 4 Pfosten 0,18 m (H0 2,0 mm) z 46,0..47,9 auf dem
Dachplateau - verbunden. Die Quadrik-Vereinfachung des Viewers (fast_simplification, 630k -> 150k Dreiecke) loescht die duennen Pfosten und kappt die
Dachspitze (z 46,8 -> 44,4) -> Laterne schwebt NUR in der Anzeige. 'Ein Koerper laut split' (lose_teile.py) misst das nicht, weil (a) das STL korrekt ist
und (b) der Viewer gar nicht geprueft wurde; ein Haarfaden wuerde split ebenfalls bestehen.
Fehlerklasse: "Aufsatz und Traeger werden unabhaengig gesetzt/vereinfacht -> Luecke/Schweben".

VERFAHREN (generisch, ohne Bauteilnamen): Hoehenscheiben im Abstand dz; je Scheibe die Querschnitts-Polygone; zwei Polygone benachbarter Scheiben sind
VERBUNDEN, wenn ihre Ueberlappung im Grundriss >= A_MIN ist. Zusammenhangskomponenten dieses Graphen = druckbar zusammenhaengende Teile. Eine Komponente (ausser der groessten) ist SCHWEBEND,
wenn unter ihrem Fuss (unterste Scheibe) Material einer anderen Komponente liegt (Aufsatz ohne Verbindung zum Traeger); steht nichts darunter, ist es ein eigenes
Teil auf dem Boden (lose_teile.py). Teile duenner als eine Scheibe zaehlen nicht.
Schwellen HERGELEITET aus dem Druckmindestmass d = MINMM x SCALE (0,8 mm x 87 = 0,07 m; wie bauteile DRUCK_MIN): dz = d (feiner ist am Druck nicht aufloesbar),
A_MIN = d^2 (kleinster druckbarer Querschnitt; duenner = Haarfaden, traegt nicht). Teile kleiner als A_MIN in jeder Scheibe (Kruemel) zaehlen nicht.
vergleichen(V0,F0,V1,F1): Schweben, das erst im zweiten Netz (z. B. Viewer-Vereinfachung) entsteht.
Exit 0 = nichts schwebt, 4 = schwebende Teile (mit --tor), 1 = Aufruf/Datei falsch. CPU, Schwabentor 630k Dreiecke ~1 min.
Aufruf: /media/oem/scan/venv-seg/bin/python -I tools/schweben_pruefen.py modelle/stl/schwabentor-1122_1-87.stl --tor
Verwandt: tools/lose_teile.py (Koerperzahl split), tools/viewer_v2_bauen.py (Vereinfachung), bauteile.laterne_sitz.
"""
import sys, os, json, argparse
import numpy as np


def druck_min():
    """HERGELEITET: Druckmindestmass in Modellmetern (MINMM x SCALE / 1000, wie bauteile DRUCK_MIN)."""
    return float(os.environ.get("MINMM", "0.8")) * float(os.environ.get("SCALE", "87")) / 1000.0


def scheiben(V, F, dz):
    """Hoehenscheiben -> Liste (z, [shapely Polygon])."""
    import trimesh
    from shapely.geometry import Polygon
    m = trimesh.Trimesh(np.asarray(V, float), np.asarray(F, np.int64), process=False)
    z0, z1 = float(m.bounds[0, 2]), float(m.bounds[1, 2])
    zs = np.arange(z0 + 0.5 * dz, z1, dz)
    if not len(zs): return []
    secs = m.section_multiplane(plane_origin=[0, 0, 0], plane_normal=[0, 0, 1], heights=zs)
    out = []
    for z, s in zip(zs, secs):
        polys = []
        if s is not None:
            try:
                for p in s.polygons_full:
                    if p is not None and p.area > 0: polys.append(p.buffer(0))
            except Exception:
                pass
        out.append((float(z), polys))
    return out


def schweben(V, F, dz=None, a_min=None):
    """Schwebende Teile eines Netzes (Modellmeter). Liefert dict(dz, a_min, komponenten, schwebend=[dict(z0, z1, flaeche_max, mitte)])."""
    d = druck_min(); dz = dz or d; a_min = a_min if a_min is not None else d * d
    S = scheiben(V, F, dz)
    knoten = []; idx = []                                     # (scheibe, polygon)
    for i, (z, ps) in enumerate(S):
        idx.append([])
        for p in ps:
            if p.area < a_min: continue                       # Kruemel: zaehlt nicht
            idx[-1].append(len(knoten)); knoten.append((i, p))
    par = list(range(len(knoten)))
    def f(x):
        while par[x] != x: par[x] = par[par[x]]; x = par[x]
        return x
    for i in range(1, len(S)):
        for a in idx[i - 1]:
            pa = knoten[a][1]
            for b in idx[i]:
                pb = knoten[b][1]
                if not pa.bounds or not pb.bounds: continue
                if pa.bounds[2] < pb.bounds[0] or pb.bounds[2] < pa.bounds[0] or pa.bounds[3] < pb.bounds[1] or pb.bounds[3] < pa.bounds[1]: continue
                if pa.intersection(pb).area >= a_min: par[f(a)] = f(b)
    gruppen = {}
    for k in range(len(knoten)): gruppen.setdefault(f(k), []).append(k)
    if not gruppen: return dict(dz=dz, a_min=a_min, komponenten=0, schwebend=[])
    haupt = max(gruppen, key=lambda g: sum(knoten[k][1].area for k in gruppen[g]))
    from shapely.ops import unary_union
    sw = []
    for g, ks in gruppen.items():
        if g == haupt: continue
        si = sorted(set(knoten[k][0] for k in ks))
        if len(si) < 2: continue                              # duenner als eine Scheibe (< Druckmindestmass): eigenes Teil nicht druckbar, kein Aufsatz
        fuss = unary_union([knoten[k][1] for k in ks if knoten[k][0] == si[0]])
        unter = [knoten[k][1] for h, kk in gruppen.items() if h != g for k in kk if knoten[k][0] < si[0]]
        if not any(fuss.intersection(p).area >= a_min for p in unter if p.bounds[0] <= fuss.bounds[2] and fuss.bounds[0] <= p.bounds[2]
                   and p.bounds[1] <= fuss.bounds[3] and fuss.bounds[1] <= p.bounds[3]):
            continue                                          # nichts darunter: steht auf eigenem Fundament (Boden) - lose Teile prueft lose_teile.py
        zi = [S[i][0] for i in si]; pm = max((knoten[k][1] for k in ks), key=lambda p: p.area)
        sw.append(dict(z0=round(min(zi) - 0.5 * dz, 2), z1=round(max(zi) + 0.5 * dz, 2), flaeche_max=round(float(pm.area), 4),
                       mitte=[round(float(pm.centroid.x), 2), round(float(pm.centroid.y), 2)]))
    return dict(dz=round(dz, 4), a_min=round(a_min, 5), komponenten=len(gruppen), schwebend=sorted(sw, key=lambda s: -s["flaeche_max"]))


def vergleichen(V0, F0, V1, F1, a=None, **kw):
    """Schweben, das erst im zweiten Netz entsteht (Vereinfachung/Umbau): Liste der neuen schwebenden Teile (z-Bereich nicht schon im ersten schwebend).
    a = schon berechnetes schweben(V0, F0) (01.12.: Viewer rechnete es je Verdopplung/Stufe neu, ~Minuten je 2,7-Mio-Netz); None = hier rechnen."""
    a = a if a is not None else schweben(V0, F0, **kw); b = schweben(V1, F1, **kw)
    alt = [(s["z0"], s["z1"]) for s in a["schwebend"]]
    return [s for s in b["schwebend"] if not any(z0 - 0.2 <= s["z0"] <= z1 + 0.2 for z0, z1 in alt)]


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("stl"); ap.add_argument("--massstab", type=float, default=float(os.environ.get("SCALE", "87")))
    ap.add_argument("--tor", action="store_true"); ap.add_argument("--json"); a = ap.parse_args(argv)
    if not os.path.exists(a.stl): print(f"FEHLT: {a.stl}"); return 1
    import trimesh
    m = trimesh.load(a.stl, process=False); m.merge_vertices()
    V = np.asarray(m.vertices, float) * a.massstab / 1000.0
    R = schweben(V, np.asarray(m.faces))
    if a.json: json.dump(R, open(a.json, "w"), indent=1)
    if R["schwebend"]:
        for s in R["schwebend"][:6]:
            print(f"SCHWEBEN ROT: Teil z {s['z0']:.2f}..{s['z1']:.2f} m bei {s['mitte']} (groesster Querschnitt {s['flaeche_max']:.3f} m2) traegt nicht auf - "
                  f"Verbindung < Druckmindestquerschnitt {R['a_min']:.4f} m2")
        print(f"SCHWEBEN: {len(R['schwebend'])} schwebende(s) Teil(e) von {R['komponenten']} Komponenten (dz {R['dz']} m)")
        return 4 if a.tor else 0
    print(f"SCHWEBEN: nichts schwebt ({R['komponenten']} Komponente(n), dz {R['dz']} m, A_min {R['a_min']} m2)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
