#!/usr/bin/env python3
"""lose_teile.py - Druck-Check 'EIN Koerper, kein Splitter': jedes lose Teil eines Generator-STL MELDEN (nie still loeschen) - Lage in Modellmetern,
Groesse im Druck, Luecke zum Hauptkoerper, naechste Wand (audit/fassaden_kette.json) und passende Bauschritt-Belege aus elemente.json (Text 'Mitte x .. y ..' /
'bei x .. y ..' innerhalb --such_m). Splitter = groesste Ausdehnung im Druck unter --min_mm (Vorgabe MINMM 0,8 mm) oder Volumen ~0.

Anlass 28.11.2026 (Kette 1128d/e, schwabentor-1122): Pruefstand meldete nur 'Anzahl getrennte Koerper 3 (Soll 1)'; welches Bauteil? Von Hand gefunden:
12-Dreiecks-Quader 7 x 7 x 13 mm = bauteile.kastenkoerper_aus_wolkenrest kasten0 0,24 m vor der verschobenen Wand (Fix: Kontakt-Guard dort) und ein
1-mm-Krumen aus dem 2-cm-Relief der Wandecke w06/w07. Dieses Werkzeug macht die Zuordnung automatisch, damit der Fehler an den Bauschritt geht, nicht ins STL.

Aufruf:  ~/.venvs/rcpark/bin/python -I tools/lose_teile.py <stl> [--objekt modelle/<obj>/objekt.json] [--min_mm 0.8] [--aus audit/lose_teile.json] [--tor]
  --tor: Exit 1, wenn es neben dem Hauptkoerper Teile gibt (sonst immer 0 = nur Bericht).
Verwandt: tools/pruefstand.py (Messung koerper_anzahl = nur die Zahl), tools/druck_vorcheck.py (Teilnetze/Ueberhang/Dicke), bauteile.stl_schreiben (verwirft
Kruemel <= 8 Dreiecke still), tools/druck_luft.py / druck.splitter_verwerfen (Druckvorbereitung). Vorlaeufer: keiner (Zuordnung lose Teil -> Bauschritt war Handarbeit)."""
import argparse, json, os, re, sys
import numpy as np


def flaechen_abstand(haupt, teil, rand):
    """Kleinster Abstand (mm) der Teilflaeche zur Hauptflaeche: Hauptflaechen nur im Fenster Teil-Huellquader + rand (Millionen Dreiecke), Stichproben auf dem Teil.
    None = keine Hauptflaeche im Fenster (Luecke > rand)."""
    import trimesh
    lo, hi = teil.bounds[0] - rand, teil.bounds[1] + rand; T = haupt.triangles
    sel = np.all((T.max(1) >= lo) & (T.min(1) <= hi), axis=1)
    if not sel.any(): return None
    from scipy.spatial import cKDTree                                    # ohne rtree: dichte Stichprobe der Hauptflaeche im Fenster (Abstand ~ 0,1 mm genau)
    sub = haupt.submesh([np.flatnonzero(sel)], append=True)
    Q = np.r_[sub.vertices, trimesh.sample.sample_surface(sub, 200000, seed=0)[0]]
    P = np.r_[teil.vertices, teil.triangles_center, trimesh.sample.sample_surface(teil, 500, seed=0)[0]]
    return float(cKDTree(Q).query(P, k=1)[0].min())


def teile_bericht(mesh, K, min_mm=0.8, waende=None, elemente=None, such_m=0.6, rand=2.0):
    """mesh: trimesh im Druckmassstab (mm), K = mm je Modellmeter. Liefert dict(haupt=..., lose=[...]) - lose Teile nach Groesse absteigend.
    rand (Modellmeter): Suchfenster fuer die Luecke zum Hauptkoerper (luecke_m None = weiter weg)."""
    from scipy.spatial import cKDTree
    teile = sorted(mesh.split(only_watertight=False), key=lambda c: -len(c.faces))
    haupt = teile[0]; baum = cKDTree(haupt.vertices) if len(teile) > 1 else None; lose = []
    for i, c in enumerate(teile[1:], 1):
        lo, hi = c.bounds; ext = hi - lo; mitte = 0.5 * (lo + hi) / K
        dq = baum.query(c.vertices, k=1)[0] if baum is not None else None
        kneif = int((dq < 1e-4).sum()) if dq is not None else 0          # gemeinsame Ecken ohne gemeinsame Kante = Kneifstelle (haengt nur an einem Punkt)
        luecke = flaechen_abstand(haupt, c, rand * K) if baum is not None else None
        vol = float(abs(c.volume)) if c.is_watertight else 0.0
        e = dict(nr=i, dreiecke=int(len(c.faces)), volumen_mm3=round(vol, 4), wasserdicht=bool(c.is_watertight), ausdehnung_mm=[round(float(v), 2) for v in ext],
                 von_m=[round(float(v) / K, 3) for v in lo], bis_m=[round(float(v) / K, 3) for v in hi], mitte_m=[round(float(v), 3) for v in mitte],
                 luecke_mm=None if luecke is None else round(luecke, 3), luecke_m=None if luecke is None else round(luecke / K, 3),
                 kontakt_ecken=kneif, splitter=bool(float(ext.max()) < min_mm or vol < 1e-6))
        if waende:                                                          # naechste Wand: Lage u entlang a->b, w nach aussen (+ = vor der Wand)
            best = None
            for w in waende:
                a, b = np.array(w["a"], float), np.array(w["b"], float); L = float(np.linalg.norm(b - a)); dv = (b - a) / max(L, 1e-9)
                nv = np.array([dv[1], -dv[0]])
                if "aussen" in w and (np.array(w["aussen"], float) - a) @ nv < 0: nv = -nv
                u = float((mitte[:2] - a) @ dv); ww = float((mitte[:2] - a) @ nv); dist = abs(ww) + max(0.0, -u, u - L)
                if best is None or dist < best[0]: best = (dist, dict(wand=w.get("name"), u_m=round(u, 2), w_m=round(ww, 2), laenge_m=round(L, 2)))
            e["wand"] = best[1]
        if elemente:
            kand = []
            for el in elemente:
                t = str(el.get("element", ""))
                for mx in re.finditer(r"(?:Mitte|bei)\s+x\s+(-?\d+(?:\.\d+)?)\s+y\s+(-?\d+(?:\.\d+)?)", t):
                    dxy = float(np.hypot(float(mx.group(1)) - mitte[0], float(mx.group(2)) - mitte[1]))
                    if dxy <= such_m: kand.append((dxy, t[:160]))
            e["belege"] = [dict(abstand_m=round(d_, 2), element=t_) for d_, t_ in sorted(kand)[:3]]
        lose.append(e)
    return dict(haupt=dict(dreiecke=int(len(haupt.faces)), wasserdicht=bool(haupt.is_watertight), ausdehnung_mm=[round(float(v), 1) for v in haupt.extents]), lose=lose,
                koerper=len(teile), splitter=sum(1 for e in lose if e["splitter"]), min_mm=min_mm)


def zeilen(B):
    out = [f"HAUPTKOERPER: {B['haupt']['dreiecke']} Dreiecke, wasserdicht {B['haupt']['wasserdicht']}, {' x '.join(str(v) for v in B['haupt']['ausdehnung_mm'])} mm"]
    for e in B["lose"]:
        s = (f"LOSES TEIL {e['nr']}: {e['dreiecke']} Dreiecke, {' x '.join(str(v) for v in e['ausdehnung_mm'])} mm, Volumen {e['volumen_mm3']} mm3"
             f"{' SPLITTER' if e['splitter'] else ''}, Modell x {e['von_m'][0]}..{e['bis_m'][0]} y {e['von_m'][1]}..{e['bis_m'][1]} z {e['von_m'][2]}..{e['bis_m'][2]} m, "
             f"Luecke zum Hauptkoerper {e['luecke_m']} m ({e['luecke_mm']} mm)" + (f", KNEIFSTELLE: haengt nur an {e['kontakt_ecken']} gemeinsamen Ecke(n) ohne Kante" if e['kontakt_ecken'] else ""))
        if e.get("wand"): s += f", Wand {e['wand']['wand']} u {e['wand']['u_m']} w {e['wand']['w_m']:+} m"
        for b in e.get("belege", []): s += f"\n    Beleg ({b['abstand_m']} m): {b['element']}"
        out.append(s)
    out.append(f"LOSE TEILE: {len(B['lose'])} neben dem Hauptkoerper (davon {B['splitter']} Splitter < {B['min_mm']} mm) - Ursache im Bauschritt beheben, nicht im STL loeschen")
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("stl"); ap.add_argument("--objekt"); ap.add_argument("--min_mm", type=float, default=float(os.environ.get("MINMM", "0.8")))
    ap.add_argument("--such_m", type=float, default=0.6); ap.add_argument("--aus"); ap.add_argument("--tor", action="store_true"); a = ap.parse_args()
    import trimesh
    SC = 87.0; waende = elemente = None
    if a.objekt:
        O = json.load(open(a.objekt)); od = os.path.dirname(os.path.abspath(a.objekt)); SC = float(O.get("stl_massstab", 87))
        fk = os.path.join(od, "audit", "fassaden_kette.json"); el = os.path.join(od, "elemente.json")
        if os.path.exists(fk): waende = json.load(open(fk)).get("waende")
        if os.path.exists(el): elemente = json.load(open(el))
        if not a.aus: a.aus = os.path.join(od, "audit", "lose_teile.json")
    B = teile_bericht(trimesh.load(a.stl, force="mesh"), 1000.0 / SC, a.min_mm, waende, elemente, a.such_m); B["stl"] = os.path.abspath(a.stl)
    print("\n".join(zeilen(B)))
    if a.aus: os.makedirs(os.path.dirname(os.path.abspath(a.aus)), exist_ok=True); json.dump(B, open(a.aus, "w"), indent=1, ensure_ascii=False)
    sys.exit(1 if a.tor and B["lose"] else 0)


if __name__ == "__main__":
    main()
