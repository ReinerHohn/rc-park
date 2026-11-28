#!/usr/bin/env python3
"""limap_kantenquelle.py - LIMAP-3D-Linien als ZWEITE KANTENQUELLE je Ebene (28.11.2026, Nutzer: "so viele Daten, dass ein Mensch ein geiles Modell bauen koennte").

Eingang: Linien-JSON (Liste von {id, s:[x,y,z], e:[x,y,z], track, ...} im Modellrahmen in Metern, z. B. K2 LIMAP, BERICHT_K2_K8_2026-11-27) + eine Ebene aus
ebenen.json (tools/ebenen_bauplan.py: o, d, n, w, zone, band, neigung). Je Ebene:
  1. linien_punkte: nur Linien mit Spur >= --min_track Bildern (Standard 3), deren Richtung IN der Ebene liegt (|Richtung . n| <= sin_max, Standard 0,1 =
     dieselbe Schwelle wie das 'waag'-Kennzeichen der K2-Datei), Punkte entlang des Segments im Abstand 'schritt' (= mittlerer Punktabstand des Sweeps derselben
     Ebene, also gleiche Dichte wie die Fotokanten), behalten nur Punkte in Zone und +-Band (geneigte Wand ueber ebenen_bauplan.kipp).
     Gewicht s = 1 - 1/Spur (Spur 3 -> 0,67, 5 -> 0,80, 10 -> 0,90; ANNAHME: monotone Vertrauensskala in [0,1] wie s des Sweeps, keine Messung).
  2. zusammenfuehren (Gegenprobe + GUARD): je Linienpunkt der in (u, z) naechste Sweep-Punkt (<= tol); gewichteter Median des Tiefenversatzes
     w_Linie - w_Sweep = Rahmenversatz. |Versatz| > tol -> Rahmen passt nicht zur Wand -> KEIN Merge (Fallback: alter Sweep). Ohne jede Ueberdeckung -> kein Merge
     (keine Gegenprobe moeglich). Bestaetigt = Anteil Linienpunkte mit 3D-Sweep-Nachbar <= tol (nur Bericht).
     Merge: P/s/ref/fotos wie sweep.npz, Linienpunkte ref = -1, neues Feld quelle (0 Sweep, 1 Linie), track (0 fuer Sweep).
In der Kette: ebenen_bauplan.limap_ergaenzen hinter Schalter RCPARK_LIMAP_LINIEN=<linien.json> (Standard aus; ohne Datei / leer / Guard rot = alter Weg).
Aufruf (Messung ohne GPU): limap_kantenquelle.py <linien.json> <ebenen-ordner> <aus-ordner> --modus beides|linien|sweep [--min_track 3] [--tol 0.15] [--nur f00_wand,...]
  -> <aus>/ebenen.json (sweep-Pfade auf <aus>/<id>/sweep.npz) als Eingang fuer tools/ebenen_abweichung.py.   rc 0, rc 3 = keine Linien.
"""
import sys, os, json, argparse, numpy as np

HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)


def linien_laden(pfad):
    """Linien-JSON -> (S, E, track, ids) oder None (kein Pfad, Datei fehlt, unlesbar, leer = alter Weg)."""
    if not pfad or not os.path.exists(pfad): return None
    try: L = json.load(open(pfad))
    except Exception: return None
    if isinstance(L, dict): L = L.get("linien", [])
    L = [l for l in L if "s" in l and "e" in l]
    if not L: return None
    return dict(S=np.array([l["s"] for l in L], float), E=np.array([l["e"] for l in L], float), track=np.array([int(l.get("track", 0)) for l in L]), ids=np.array([l.get("id", i) for i, l in enumerate(L)]))


def _rel(X, e):
    """(u, z, w) einer Punktmenge gegen die Ebene e; w gegen die oertliche (ggf. geneigte) Ebene."""
    from ebenen_bauplan import kipp
    o = np.asarray(e["o"], float); d = np.asarray(e["d"], float); n = np.asarray(e["n"], float)
    u = (X[:, :2] - o) @ d; z = X[:, 2]; w = (X[:, :2] - o) @ n - float(e.get("w", 0.0)) - kipp(e.get("neigung"), u, z)
    return u, z, w


def sweep_schritt(P, n_max=50000):
    """Mittlerer Punktabstand des Sweeps (Median Abstand zum naechsten Nachbarn) - Linienpunkte bekommen dieselbe Dichte. None ohne Sweep."""
    from scipy.spatial import cKDTree
    if P is None or len(P) < 2: return None
    Q = np.asarray(P, float)[np.random.default_rng(0).permutation(len(P))[:n_max]]; dd = cKDTree(Q).query(Q, k=2)[0][:, 1]; dd = dd[dd > 0]
    return float(np.median(dd)) if len(dd) else None


def linien_punkte(L, e, schritt, min_track=3, sin_max=0.1, richtung="ebene"):
    """Linien -> Kantenpunkte der Ebene. -> (P N x 3 float32, s N float32, track N int, stat). richtung 'lotwaag' = nur lot-/waagrechte Linien in der Ebene."""
    leer = (np.zeros((0, 3), np.float32), np.zeros(0, np.float32), dict(linien=0, punkte=0, lot=0, waag=0, schraeg=0, linien_ids=[]))
    if L is None or not schritt or schritt <= 0: return leer
    n3 = np.r_[np.asarray(e["n"], float), 0.0]; u0, u1, z0, z1 = e["zone"]; z0 = max(z0, 0.0)
    D = L["E"] - L["S"]; ln = np.linalg.norm(D, axis=1); ok = (ln > 0) & (L["track"] >= min_track)
    R = np.zeros_like(D); R[ok] = D[ok] / ln[ok, None]; ok &= np.abs(R @ n3) <= sin_max
    lot = np.abs(R[:, 2]) >= np.sqrt(1 - sin_max ** 2); waag = np.abs(R[:, 2]) <= sin_max
    if richtung == "lotwaag": ok &= lot | waag
    P, s, tr, li, ids, art = [], [], [], [], [], []
    for i in np.flatnonzero(ok):
        k = int(np.ceil(ln[i] / schritt)) + 1; X = L["S"][i] + np.linspace(0, 1, k)[:, None] * D[i]; u, z, w = _rel(X, e)
        m = (u >= u0) & (u <= u1) & (z >= z0) & (z <= z1) & (np.abs(w) <= e["band"])
        if not m.any(): continue
        P.append(X[m]); s.append(np.full(m.sum(), 1.0 - 1.0 / L["track"][i])); tr.append(np.full(m.sum(), L["track"][i])); li.append(np.full(m.sum(), len(ids))); ids.append(int(L["ids"][i])); art.append("lot" if lot[i] else "waag" if waag[i] else "schraeg")
    if not P: return leer
    P = np.vstack(P).astype(np.float32); s = np.concatenate(s).astype(np.float32); tr = np.concatenate(tr).astype(np.int32)
    return P, s, dict(linien=len(ids), punkte=int(len(P)), lot=art.count("lot"), waag=art.count("waag"), schraeg=art.count("schraeg"), linien_ids=ids, track=tr, linie=np.concatenate(li).astype(np.int32))


def zusammenfuehren(Z, Pl, sl, e, tol=0.15, linie=None, min_linien=3):
    """Gegenprobe + GUARD Rahmen. Z = Sweep (P, s, ref, fotos); linie = Linien-Nummer je Punkt (aus linien_punkte): die Gegenprobe gilt nur, wenn
    >= min_linien verschiedene Linien den Sweep ueberdecken (gleiche Regel wie 'Form aus >= 3 Fotos'; sonst entscheidet eine einzelne Linie). -> (Merge-dict oder None, Bericht g)."""
    from scipy.spatial import cKDTree
    g = dict(ok=False, linienpunkte=int(len(Pl)))
    if not len(Pl): g["grund"] = "keine Linienpunkte in der Ebene"; return None, g
    PS = np.asarray(Z["P"], float) if Z is not None and len(Z["P"]) else None
    if PS is None: g["grund"] = "kein Sweep - keine Gegenprobe"; return None, g
    us, zs, ws = _rel(PS, e); ul, zl, wl = _rel(np.asarray(Pl, float), e)
    dd, j = cKDTree(np.c_[us, zs]).query(np.c_[ul, zl], distance_upper_bound=tol); hat = np.isfinite(dd)
    g["ueberdeckt"] = round(float(hat.mean()), 3)
    if not hat.any(): g["grund"] = "keine Ueberdeckung mit dem Sweep - keine Gegenprobe"; return None, g
    if linie is not None:
        g["linien_ueberdeckt"] = int(len(np.unique(np.asarray(linie)[hat])))
        if g["linien_ueberdeckt"] < min_linien: g["grund"] = f"nur {g['linien_ueberdeckt']} Linie(n) ueberdecken den Sweep (< {min_linien}) - Gegenprobe nicht belastbar"; return None, g
    dw = wl[hat] - ws[j[hat]]; wt = np.asarray(sl, float)[hat]; o_ = np.argsort(dw); cw = np.cumsum(wt[o_]); versatz = float(dw[o_][np.searchsorted(cw, 0.5 * cw[-1])])
    g["versatz_m"] = round(versatz, 3); g["bestaetigt"] = round(float((cKDTree(PS).query(np.asarray(Pl, float))[0] <= tol).mean()), 3)
    if abs(versatz) > tol: g["grund"] = f"Rahmen passt nicht zur Wand: Linien {versatz:+.2f} m gegen den Sweep (> {tol} m)"; return None, g
    n0 = len(PS); M = dict(P=np.vstack([np.asarray(Z["P"], np.float32), np.asarray(Pl, np.float32)]), s=np.concatenate([np.asarray(Z["s"], np.float32), np.asarray(sl, np.float32)]),
                           ref=np.concatenate([np.asarray(Z["ref"], np.int64), np.full(len(Pl), -1, np.int64)]), fotos=np.asarray(Z["fotos"]),
                           quelle=np.r_[np.zeros(n0, np.int8), np.ones(len(Pl), np.int8)])
    g.update(ok=True, grund="Rahmen passt", sweep_punkte=n0); return M, g


def ebene_mit_linien(e, L, aus_npz, modus="beides", tol=0.15, min_track=3, sin_max=0.1, richtung="ebene"):
    """Eine Ebene: Sweep laden, Linienpunkte, Merge/Gegenprobe; schreibt aus_npz. -> Bericht (ok = Datei geschrieben, merge = Linien enthalten)."""
    Z = dict(np.load(e["sweep"])) if e.get("sweep") and os.path.exists(e["sweep"]) else None
    schritt = sweep_schritt(Z["P"]) if Z is not None else None
    Pl, sl, st = linien_punkte(L, e, schritt, min_track, sin_max, richtung); tr = st.pop("track", np.zeros(0, np.int32)); li = st.pop("linie", None)
    M, g = zusammenfuehren(Z, Pl, sl, e, tol, li); b = dict(st, **g, schritt_m=round(schritt, 4) if schritt else None); b.pop("linien_ids", None)
    if modus == "sweep" or (modus == "beides" and M is None):
        if Z is None: return dict(b, geschrieben=False)
        np.savez(aus_npz, **Z); return dict(b, geschrieben=True, merge=False)
    if modus == "linien":
        if not len(Pl): return dict(b, geschrieben=False)
        np.savez(aus_npz, P=Pl, s=sl, ref=np.full(len(Pl), -1, np.int64), fotos=np.asarray(Z["fotos"]) if Z is not None else np.array([], "<U1"), quelle=np.ones(len(Pl), np.int8), track=tr)
        return dict(b, geschrieben=True, merge=False)
    M["track"] = np.r_[np.zeros(len(Z["P"]), np.int32), tr]; np.savez(aus_npz, **M); return dict(b, geschrieben=True, merge=True)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("linien"); ap.add_argument("ebenen"); ap.add_argument("aus"); ap.add_argument("--modus", default="beides", choices=["beides", "linien", "sweep"])
    ap.add_argument("--min_track", type=int, default=3); ap.add_argument("--tol", type=float, default=0.15); ap.add_argument("--sin_max", type=float, default=0.1)
    ap.add_argument("--richtung", default="ebene", choices=["ebene", "lotwaag"]); ap.add_argument("--nur", default=""); a = ap.parse_args()
    L = linien_laden(a.linien)
    if L is None: print("keine Linien (Datei fehlt/leer)"); return 3
    EJ = json.load(open(os.path.join(a.ebenen, "ebenen.json"))); os.makedirs(a.aus, exist_ok=True); aus_E = []
    for e in EJ["ebenen"]:
        if a.nur and e["id"] not in a.nur.split(","): continue
        if not e.get("sweep"): continue
        ed = os.path.join(a.aus, e["id"]); os.makedirs(ed, exist_ok=True); sw = os.path.join(ed, "sweep.npz")
        b = ebene_mit_linien(e, L, sw, a.modus, a.tol, a.min_track, a.sin_max, a.richtung); e2 = dict(e, sweep=sw if b.get("geschrieben") else None, sweep_nur=e["sweep"], linien=b)
        if b.get("geschrieben"): e2["punkte"] = int(len(np.load(sw)["P"]))
        aus_E.append(e2)
        print(f"{e['id']:10s} {a.modus}: {b['linien']} Linien ({b['lot']} lot, {b['waag']} waag, {b['schraeg']} schraeg) -> {b['punkte']} Linienpunkte, Schritt {b['schritt_m']} m | "
              f"Versatz {b.get('versatz_m')} m, ueberdeckt {b.get('ueberdeckt')}, bestaetigt {b.get('bestaetigt')} | {b['grund']} -> {e2.get('punkte', 0) if b.get('geschrieben') else 0} Punkte", flush=True)
    json.dump(dict(EJ, quelle="tools/limap_kantenquelle.py", modus=a.modus, linien=os.path.abspath(a.linien), ebenen=aus_E), open(os.path.join(a.aus, "ebenen.json"), "w"), indent=1)
    return 0


if __name__ == "__main__": sys.exit(main())
