#!/usr/bin/env python3
"""detail_dosen.py - POSITIVKONTROLLE MIT DOSEN FUER DETAIL-MASSE (18.12.2026, Plan P0-C, Korb B Messgeraet-Aufbau).
Baut aus einer Kopie des echten STL Varianten mit BEKANNTER, oertlicher Detail-Aenderung (nur Scratch-Kopien, nie Repo/Bestand). Jedes
Kandidaten-Mass fuer Detailtreue (tools/detail_treue.py, Restwert/Restkarte des Finders ueber tools/messnachweis.py messen/auswerten) wird an
DENSELBEN Varianten geprueft. Verwandt: tools/messnachweis.py (grobe Dosen Wand/Teil/Lot, Format varianten.json uebernommen).
Dosen (Lage aus der Fensterliste fenster_auto.json, Wandrahmen o/d/n, Koordinaten STL-Meter roh):
  glatt_<wand>_<p>    Relief vor der oertlichen Wandebene im Kasten um ein Gewaende um p % flachgedrueckt (100 = buendig)
  rand_<wand>_<p>     Eckquader-/Randzonen-Relief in Streifen RAND_M an beiden Wandenden im Hoehenbereich flachgedrueckt
  schieb_<wand>_<cm>  ein Fenster samt Gewaende in der Wandebene um cm verschoben (Kasten, weich auslaufend RAMPE_M)
  relief_<wand>_<cm>  ein Quader RELIEF_GROESSE auf eine Wandstelle gesetzt (cm vor der Ebene)
Die Wandebene je Kasten kommt aus dem Ring um den Kasten (flaechengewichteter Modus der wandparallelen Dreiecke), nicht aus dem Fensterwert.
Aufruf: detail_dosen.py --stl BEZUG.stl --fenster fenster_auto.json --aus DIR [--plan plan.json]   -> DIR/<name>.stl + DIR/varianten.json
Test: tools/test_detail_dosen.py (Attrappe Wand mit Block: Dosis wirkt nur im Kasten, monoton, Ebene richtig)."""
import os, sys, json, hashlib, argparse
import numpy as np

MM_JE_M = 1000.0 / 87      # A Massstab H0 (objekt.json stl_massstab 87)
RING_M = 0.8               # B Ringbreite um den Kasten fuer die Wandebene
EBENE_TOL_M = 0.01         # B Punkte > EBENE_TOL_M vor der Ebene gelten als Relief
RAMPE_M = 0.4              # B Auslauf der Fensterverschiebung (Wand bleibt eben, nur Dreiecke werden gedehnt)
RAND_M = 1.2               # B Breite der Randzone (Ortsteine) ab Wandende
RELIEF_MAX_M = 0.3         # B nur Relief bis 0,3 m vor der Ebene (Gewaende/Ortsteine); weiter vorn liegt ein anderes Bauteil (Rundturm vor f03)
REST_M = 0.003             # B Rest-Relief bei 100 % (3 mm): keine deckungsgleichen Flaechen mit der Wand (Render-Flackern)

STANDARD_PLAN = [   # Dosen 18.12. (Auftrag P0-C): Ankerfaelle aus dem Fassaden-Bericht p0c_gewaende1218
    dict(art="glatt", wand="f03", u=(-0.45, 2.6), z=(22.0, 25.3), p=(33, 67, 100), seite="West", erwartung="schlechter (Gewaende-Relief weg)"),
    dict(art="rand", wand="f00", z=(18.0, 36.1), p=(50, 100), seite="Nord", erwartung="schlechter (Eckquader-Relief weg)"),
    dict(art="schieb", wand="f00", u=(-2.3, -1.45), z=(23.4, 25.5), cm=(1, 3, 5), seite="Nord", erwartung="schlechter (Fenster versetzt)"),
    dict(art="relief", wand="f03", u=(0.4, 1.6), z=(26.8, 27.5), cm=(2, 5, 10), seite="West", erwartung="schlechter (Relief auf glattem Putz)"),
]


def _sha(p):
    h = hashlib.sha1()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()


def wandrahmen(fenster, wand):
    w = fenster[wand]; o = np.asarray(w["o"], float); n = np.asarray(w["n"], float); n /= np.linalg.norm(n)
    d = np.asarray(w.get("d") or (-n[1], n[0]), float); d /= np.linalg.norm(d)
    return o, d, n


def uwz(V, o, d, n):
    X = V[:, :2] - o; return X @ d, X @ n, V[:, 2]


def ebene(V, F, o, d, n, u, z, ring=RING_M, bin_m=0.01, innen_messen=False):
    """Oertliche Wandebene w (m) im Ring um den Kasten (innen_messen: im Kasten selbst): flaechengewichteter Modus der nach AUSSEN zeigenden
    Dreiecke (Normale . n > 0,95; Rueckseiten zaehlen nicht, sonst kippt die Ebene auf die Wandinnenseite, 18.12. f03 -0,11 statt -0,01)."""
    P = V[F]; N = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); a = np.linalg.norm(N, axis=1); ok = a > 0
    N = N[ok] / a[ok][:, None]; c = P[ok].mean(1); a = a[ok] / 2
    cu, cw, cz = uwz(c, o, d, n)
    innen = (cu > u[0]) & (cu < u[1]) & (cz > z[0]) & (cz < z[1])
    s = (cu > u[0] - ring) & (cu < u[1] + ring) & (cz > z[0] - ring) & (cz < z[1] + ring) & (innen if innen_messen else ~innen) & (N[:, :2] @ n > 0.95) & (np.abs(cw) < 2.0)
    if s.sum() < 3: raise ValueError(f"keine Wandflaechen im Ring um u {u} z {z}")
    b = np.round(cw[s] / bin_m).astype(int); uq, inv = np.unique(b, return_inverse=True); fl = np.bincount(inv, a[s])
    return float(uq[fl.argmax()] * bin_m)


def glaetten(V, F, o, d, n, u, z, p, e=None):
    """Relief vor der Ebene e (Standard: Ring um den Kasten) im Kasten um p % zur Ebene druecken. -> (V', Punkte, Ebene, groesste Relieftiefe vorher m)."""
    e = ebene(V, F, o, d, n, u, z) if e is None else e; vu, vw, vz = uwz(V, o, d, n)
    sel = (vu > u[0]) & (vu < u[1]) & (vz > z[0]) & (vz < z[1]) & (vw > e + EBENE_TOL_M) & (vw < e + RELIEF_MAX_M)
    W = V.copy(); neu = np.maximum(e + (vw[sel] - e) * (1 - p / 100.0), e + REST_M); W[sel, :2] -= (vw[sel] - neu)[:, None] * n[None, :]
    return W, int(sel.sum()), e, float((vw[sel] - e).max()) if sel.any() else 0.0


def hoehe_skalieren(V, F, o, d, n, u, z, p, e=None):
    """Relief-HOEHE im Kasten auf p % skalieren, Fugen bleiben an ihrem Ort (Dosis 'hoehe', 18.12. Schattenrelief): w' = e + (w - e) * p/100
    fuer Punkte mit |w - e| < RELIEF_MAX_M (vor UND hinter der Ebene, also Stirn und Fuge); e = Ebene IM Kasten (Modus der Stirnflaechen).
    p = 100 ist das unveraenderte STL. -> (V', Punkte, Ebene, Streuung w vorher m)."""
    e = ebene(V, F, o, d, n, u, z, innen_messen=True) if e is None else e; vu, vw, vz = uwz(V, o, d, n)
    sel = (vu > u[0]) & (vu < u[1]) & (vz > z[0]) & (vz < z[1]) & (np.abs(vw - e) < RELIEF_MAX_M)
    W = V.copy(); neu = e + (vw[sel] - e) * (p / 100.0); W[sel, :2] -= (vw[sel] - neu)[:, None] * n[None, :]
    return W, int(sel.sum()), e, float(np.std(vw[sel] - e)) if sel.any() else 0.0


def placebo_teilen(V, F, o, d, n, u, z):
    """Sichtbares, geometrisch NEUTRALES Placebo: jedes Dreieck mit Mittelpunkt im Kasten in 4 geteilt (Kantenmitten), Gestalt bitgenau gleich."""
    c = V[F].mean(1); cu, cw, cz = uwz(c, o, d, n)
    s = (cu > u[0]) & (cu < u[1]) & (cz > z[0]) & (cz < z[1]) & (np.abs(cw) < 2.0)
    T = F[s]; M = np.stack([(V[T[:, 0]] + V[T[:, 1]]) / 2, (V[T[:, 1]] + V[T[:, 2]]) / 2, (V[T[:, 2]] + V[T[:, 0]]) / 2], 1)
    k0 = len(V); m = len(T); i = np.arange(m); a, b, cc = k0 + i, k0 + m + i, k0 + 2 * m + i
    neu = np.concatenate([np.stack([T[:, 0], a, cc], 1), np.stack([a, T[:, 1], b], 1), np.stack([cc, b, T[:, 2]], 1), np.stack([a, b, cc], 1)])
    return np.vstack([V, M[:, 0], M[:, 1], M[:, 2]]), np.vstack([F[~s], neu]), int(m)


def wandenden(V, F, o, d, n, z, e_tol=0.15):
    """u-Bereich der Wand (Dreiecke parallel zur Wand nahe der Hauptebene) im Hoehenbereich z."""
    P = V[F]; N = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); a = np.linalg.norm(N, axis=1); ok = a > 0
    N = N[ok] / a[ok][:, None]; c = P[ok].mean(1); cu, cw, cz = uwz(c, o, d, n)
    s = (cz > z[0]) & (cz < z[1]) & (N[:, :2] @ n > 0.95) & (np.abs(cw) < 1.5)
    q = np.quantile(cw[s], 0.5); s &= np.abs(cw - q) < e_tol + 0.5
    return float(np.quantile(cu[s], 0.002)), float(np.quantile(cu[s], 0.998))


def schieben(V, o, d, n, u, z, cm, rampe=RAMPE_M):
    """Fenster-Kasten in der Ebene um cm entlang u: Gewicht 1 im Kasten, linear 0 bis rampe ausserhalb (ebene Wand bleibt eben)."""
    vu, vw, vz = uwz(V, o, d, n)
    au = np.maximum(0, np.maximum(u[0] - vu, vu - u[1])); az = np.maximum(0, np.maximum(z[0] - vz, vz - z[1]))
    g = np.clip(1 - np.maximum(au, az) / rampe, 0, 1) * (np.abs(vw) < 2.0)
    W = V.copy(); W[:, :2] += (g * cm / 100.0)[:, None] * d[None, :]
    return W, int((g > 0).sum())


def quader(o, d, n, u, z, e, cm):
    """Geschlossener Quader (8 Punkte, 12 Dreiecke) von Ebene e - 0,02 bis e + cm, nach aussen gerichtet."""
    w0, w1 = e - 0.02, e + cm / 100.0; P = []
    for zz in z:
        for uu in u:
            for ww in (w0, w1):
                xy = o + uu * d + ww * n; P.append([xy[0], xy[1], zz])
    P = np.array(P)   # Index = iz*4 + iu*2 + iw
    Fq = [[0, 2, 3], [0, 3, 1], [4, 5, 7], [4, 7, 6], [0, 1, 5], [0, 5, 4], [2, 6, 7], [2, 7, 3], [0, 4, 6], [0, 6, 2], [1, 3, 7], [1, 7, 5]]
    return P, np.array(Fq)


def bauen(stl, fenster_json, aus, plan=None):
    import trimesh
    plan = plan or STANDARD_PLAN; fenster = json.load(open(fenster_json))
    m = trimesh.load(stl, process=False); V = np.asarray(m.vertices, float) / MM_JE_M; F = np.asarray(m.faces)
    os.makedirs(aus, exist_ok=True); D = {}
    def schreiben(name, W, Fx, info):
        p = os.path.join(aus, f"{name}.stl"); trimesh.Trimesh(W * MM_JE_M, Fx, process=False).export(p)
        D[name] = dict(info, stl=p, sha1=_sha(p)); print(f"  VARIANTE {name}: {json.dumps({k: v for k, v in info.items() if k != 'kasten'})}", flush=True)
    for s in plan:
        o, d, n = wandrahmen(fenster, s["wand"]); basis = dict(art=s["art"], wand=s["wand"], seite=s["seite"], erwartung=s["erwartung"])
        if s["art"] == "glatt":
            for p in s["p"]:
                W, k, e, t = glaetten(V, F, o, d, n, s["u"], s["z"], p)
                schreiben(f"glatt_{s['wand']}_{p}", W, F, dict(basis, dosis=p, einheit="%", dosis_m=round(t * p / 100, 4), ebene_m=round(e, 3), relief_max_m=round(t, 3), punkte=k,
                                                              kasten=dict(wand=s["wand"], u=s["u"], z=s["z"])))
        elif s["art"] == "rand":
            u0, u1 = wandenden(V, F, o, d, n, s["z"])
            em = ebene(V, F, o, d, n, (u0 + RAND_M + 0.5, u1 - RAND_M - 0.5), s["z"], innen_messen=True)   # Putzebene aus der Wandmitte (Ring am Wandende liegt halb im Leeren)
            for p in s["p"]:
                W = V.copy(); k = 0; t = 0.0
                for ub in ((u0 - 0.3, u0 + RAND_M), (u1 - RAND_M, u1 + 0.3)):
                    W, kk, e, tt = glaetten(W, F, o, d, n, ub, s["z"], p, e=em); k += kk; t = max(t, tt)
                schreiben(f"rand_{s['wand']}_{p}", W, F, dict(basis, dosis=p, einheit="%", dosis_m=round(t * p / 100, 4), ebene_m=round(em, 3), wand_u=[round(u0, 2), round(u1, 2)], relief_max_m=round(t, 3), punkte=k,
                                                             kasten=dict(wand=s["wand"], u=[u0 - 0.3, u0 + RAND_M, u1 - RAND_M, u1 + 0.3], z=s["z"])))
        elif s["art"] == "schieb":
            for cm in s["cm"]:
                W, k = schieben(V, o, d, n, s["u"], s["z"], cm)
                schreiben(f"schieb_{s['wand']}_{cm}cm", W, F, dict(basis, dosis=cm, einheit="cm", dosis_m=cm / 100, punkte=k, kasten=dict(wand=s["wand"], u=s["u"], z=s["z"])))
        elif s["art"] == "relief":
            e = ebene(V, F, o, d, n, s["u"], s["z"])
            for cm in s["cm"]:
                P, Fq = quader(o, d, n, s["u"], s["z"], e, cm)
                schreiben(f"relief_{s['wand']}_{cm}cm", np.vstack([V, P]), np.vstack([F, Fq + len(V)]),
                          dict(basis, dosis=cm, einheit="cm", dosis_m=cm / 100, ebene_m=round(e, 3), kasten=dict(wand=s["wand"], u=s["u"], z=s["z"])))
        elif s["art"] == "hoehe":
            for p in s["p"]:
                if p == 100: continue                                            # 100 % = Bezug selbst
                W, k, e, sd = hoehe_skalieren(V, F, o, d, n, s["u"], s["z"], p)
                schreiben(f"hoehe_{s['wand']}_{p}", W, F, dict(basis, dosis=p, einheit="%", ebene_m=round(e, 3), relief_std_m=round(sd, 4), punkte=k,
                                                               kasten=dict(wand=s["wand"], u=s["u"], z=s["z"])))
        elif s["art"] == "placebo":
            W, Fx, k = placebo_teilen(V, F, o, d, n, s["u"], s["z"])
            schreiben(f"placebo_{s['wand']}", W, Fx, dict(basis, dosis=0, einheit="-", geteilte_dreiecke=k, kasten=dict(wand=s["wand"], u=s["u"], z=s["z"])))
    vj = os.path.join(aus, "varianten.json"); alt = json.load(open(vj)) if os.path.exists(vj) else {}
    alt_v = alt.get("varianten", {}); alt_v.update(D)
    json.dump(dict(bezug=os.path.abspath(stl), bezug_sha1=_sha(stl), mm_je_m=MM_JE_M, fenster=os.path.abspath(fenster_json), varianten=alt_v), open(vj, "w"), indent=1, ensure_ascii=False)
    return D


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--stl", required=True); ap.add_argument("--fenster", required=True); ap.add_argument("--aus", required=True)
    ap.add_argument("--plan", help="JSON-Liste wie STANDARD_PLAN"); a = ap.parse_args(argv)
    bauen(a.stl, a.fenster, a.aus, json.load(open(a.plan)) if a.plan else None); return 0


if __name__ == "__main__":
    sys.exit(main())
