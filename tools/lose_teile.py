#!/usr/bin/env python3
"""lose_teile.py - Druck-Check 'EIN Koerper, kein Splitter': jedes lose Teil eines Generator-STL MELDEN (nie still loeschen) - Lage in Modellmetern,
Groesse im Druck, Luecke zum Hauptkoerper, naechste Wand (audit/fassaden_kette.json) und passende Bauschritt-Belege aus elemente.json (Text 'Mitte x .. y ..' /
'bei x .. y ..' innerhalb --such_m). Splitter = groesste Ausdehnung im Druck unter --min_mm (Vorgabe MINMM 0,8 mm) oder Volumen ~0.

Anlass 28.11.2026 (Kette 1128d/e, schwabentor-1122): Pruefstand meldete nur 'Anzahl getrennte Koerper 3 (Soll 1)'; welches Bauteil? Von Hand gefunden:
12-Dreiecks-Quader 7 x 7 x 13 mm = bauteile.kastenkoerper_aus_wolkenrest kasten0 0,24 m vor der verschobenen Wand (Fix: Kontakt-Guard dort) und ein
1-mm-Krumen aus dem 2-cm-Relief der Wandecke w06/w07. Dieses Werkzeug macht die Zuordnung automatisch, damit der Fehler an den Bauschritt geht, nicht ins STL.

Erweitert 28.11.2026 (Kette 1128i, 'Fahne' quer ueber die ebene Turmwand w04 im Viewer): FAHNEN-Dreiecke (bauteile.fahnen_maske, Kante > 25 x MINMM und Hoehe < Kante/20)
zaehlen + nach Lage/Normale gruppieren; bauen_abnehmen.sh ruft '--nur_fahnen --tor' bei JEDER Abnahme (FAHNEN-TOR).

Aufruf:  ~/.venvs/rcpark/bin/python -I tools/lose_teile.py <stl> [--objekt modelle/<obj>/objekt.json] [--min_mm 0.8] [--aus audit/lose_teile.json] [--tor] [--nur_fahnen]
  --tor: Exit 1, wenn es neben dem Hauptkoerper Teile oder Fahnen-Dreiecke gibt (sonst immer 0 = nur Bericht). --nur_fahnen: nur Fahnen (ohne Zerlegung).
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


def fahnen_bericht(mesh, K, gruppe_m=3.0):
    """FAHNEN-Dreiecke (bauteile.fahnen_maske: laengste Kante > 25 x MINMM, Hoehe < Kante/20) - Netzguete, nicht Gestalt. Anlass 28.11.2026 Kette 1128i:
    19 522 Dreiecke mit Kante > 60 mm (Faecher ueber die ebene Wand w04), im Viewer nach Quadrik-Vereinfachung eine schraege 'Fahne'. Gruppiert nach Lage
    (Raster gruppe_m Modellmeter) und Normalenrichtung, damit der Bauschritt/die Wand benannt werden kann."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from bauteile import fahnen_maske, fahnen_schwellen
    l_min, q = fahnen_schwellen(); V = np.asarray(mesh.vertices); F = np.asarray(mesh.faces); fm = fahnen_maske(V, F, l_min, q); idx = np.flatnonzero(fm)
    T = V[F[idx]]; L = np.stack([np.linalg.norm(T[:, 0] - T[:, 1], axis=1), np.linalg.norm(T[:, 1] - T[:, 2], axis=1), np.linalg.norm(T[:, 2] - T[:, 0], axis=1)], 1).max(1) if len(idx) else np.zeros(0)
    gruppen = []; an_rand = 0
    if len(idx):                                                         # Fahnen, deren laengste Kante nicht genau 2 Dreiecke hat (offen/nicht-mannigfaltig) kann fahnen_aufloesen nicht teilen
        E_ = np.sort(np.r_[F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]], axis=1); ks = E_[:, 0] * (len(V) + 1) + E_[:, 1]; uk_, cnt_ = np.unique(ks, return_counts=True)
        Ff = F[idx]; Ls = np.stack([np.linalg.norm(V[Ff[:, i]] - V[Ff[:, (i + 1) % 3]], axis=1) for i in range(3)], 1); j_ = Ls.argmax(1)
        a_, b_ = Ff[np.arange(len(idx)), j_], Ff[np.arange(len(idx)), (j_ + 1) % 3]; kl = np.minimum(a_, b_) * (len(V) + 1) + np.maximum(a_, b_)
        an_rand = int((cnt_[np.searchsorted(uk_, kl)] != 2).sum())
        N = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); ax = np.argmax(np.abs(N), 1); sg = np.sign(N[np.arange(len(N)), ax])
        C = T.mean(1) / K; key = np.c_[np.floor(C / gruppe_m).astype(int), ax, sg.astype(int)]
        uk, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.ravel()
        for g in np.argsort(-np.bincount(inv))[:8]:
            s = inv == g; c = C[s]
            gruppen.append(dict(anzahl=int(s.sum()), normale=("+" if uk[g][4] > 0 else "-") + "xyz"[uk[g][3]], laengste_mm=round(float(L[s].max()), 1),
                                von_m=[round(float(v), 2) for v in c.min(0)], bis_m=[round(float(v), 2) for v in c.max(0)]))
    return dict(anzahl=int(len(idx)), laengste_mm=round(float(L.max()), 1) if len(idx) else 0.0, l_min_mm=l_min, q=q, gruppen=gruppen, an_offener_kante=an_rand)


def fahnen_zeilen(FB):
    out = [f"FAHNEN: {FB['anzahl']} Dreiecke (Kante > {FB['l_min_mm']:.0f} mm und Hoehe < Kante/{FB['q']:.0f}), laengste {FB['laengste_mm']} mm"
           + (" - Netz im Bauschritt aufloesen (bauteile.stl_schreiben / stl_netz_schreiben -> fahnen_aufloesen), nicht im STL" if FB["anzahl"] else "")
           + (f"; davon {FB['an_offener_kante']} an offener/nicht-mannigfaltiger Kante (nicht teilbar - erst das Netz des Generators dicht machen)" if FB.get("an_offener_kante") else "")]
    for g in FB["gruppen"]:
        out.append(f"  FAHNEN-GRUPPE {g['anzahl']} Dreiecke, Normale {g['normale']}, laengste {g['laengste_mm']} mm, Mitte x {g['von_m'][0]}..{g['bis_m'][0]} y {g['von_m'][1]}..{g['bis_m'][1]} z {g['von_m'][2]}..{g['bis_m'][2]} m")
    return out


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
    ap.add_argument("--such_m", type=float, default=0.6); ap.add_argument("--aus"); ap.add_argument("--tor", action="store_true")
    ap.add_argument("--nur_fahnen", action="store_true", help="nur das Fahnen-Tor (schnell, ohne Teile-Zerlegung); mit --tor Exit 1 bei Fahnen"); a = ap.parse_args()
    import trimesh
    if a.nur_fahnen:
        SC = float(json.load(open(a.objekt)).get("stl_massstab", 87)) if a.objekt else 87.0
        FB = fahnen_bericht(trimesh.load(a.stl, force="mesh"), 1000.0 / SC); print("\n".join(fahnen_zeilen(FB)))
        sys.exit(1 if a.tor and FB["anzahl"] else 0)
    SC = 87.0; waende = elemente = None
    if a.objekt:
        O = json.load(open(a.objekt)); od = os.path.dirname(os.path.abspath(a.objekt)); SC = float(O.get("stl_massstab", 87))
        fk = os.path.join(od, "audit", "fassaden_kette.json"); el = os.path.join(od, "elemente.json")
        if os.path.exists(fk): waende = json.load(open(fk)).get("waende")
        if os.path.exists(el): elemente = json.load(open(el))
        if not a.aus: a.aus = os.path.join(od, "audit", "lose_teile.json")
    me = trimesh.load(a.stl, force="mesh")
    B = teile_bericht(me, 1000.0 / SC, a.min_mm, waende, elemente, a.such_m); B["stl"] = os.path.abspath(a.stl)
    B["fahnen"] = fahnen_bericht(me, 1000.0 / SC)
    print("\n".join(zeilen(B) + fahnen_zeilen(B["fahnen"])))
    if a.aus: os.makedirs(os.path.dirname(os.path.abspath(a.aus)), exist_ok=True); json.dump(B, open(a.aus, "w"), indent=1, ensure_ascii=False)
    sys.exit(1 if a.tor and (B["lose"] or B["fahnen"]["anzahl"]) else 0)


if __name__ == "__main__":
    main()
