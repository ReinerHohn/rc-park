#!/usr/bin/env python3
"""wand_eckstein.py - Wandkontur / vorspringender Eckstein aus FOTOKANTEN (13.12.2026, Zweig wand-eckstein-1213, Plan E).

Ziel: Horizontalschnitt der Wand in einer Hoehenschicht (z0..z1) aus senkrechten Fotokanten, OHNE STL/Wolke/Marken als Eingabe.
Verfahren (Mehrfoto-Sweep, wie Wandprofil-Stufe, aber je Plan-Punkt statt je Wandebene):
  Fuer jeden Plan-Punkt (x, y) eines Gitters im Suchfenster wird die SENKRECHTE Linie z0..z1 in jedes kalibrierte Foto projiziert (k1) und dort die
  Kantenstaerke senkrecht zur projizierten Linie gelesen (12 Richtungsfaecher, Toleranz TOL_PX). hit = Mittel entlang der Linie (0..1).
  Gipfel der Summe ueber die Fotos = senkrechte Kanten der Kontur (Ecken des Plan-Schnitts). Gueltig nur bei >= N_STUETZ Fotos mit hit >= HIT_MIN UND
  Richtungsspreizung >= SPREIZ_MIN Grad (sonst kein Gipfel = KEIN Vorsprung gemeldet; Nullkontrolle).
  `abstand_zur_kante`: Pruefung in anderen (Holdout-)Fotos: Abstand der projizierten Linie zur naechsten passenden Kante in px (und mit Versatz-Gegenprobe).
Schwellen stehen VOR den Echtdaten fest (Register tools/schwellen_register.json). Fotos fuer Bestimmung und Pruefung sind getrennt (Aufruf: main()).
Aufruf: python3 tools/wand_eckstein.py <objekt.json> --stl <stl> --zentrum x y z [--rh 0.8] [--z0 11.5] [--z1 12.5] --aus DIR [--max_fotos 60]
Verwandt: tools/ecken_peilung.py (Ecken-Peilung, gleiche Kameras/Fotowahl), tools/wand_anzug.py (Wandebene), tools/anschlussdach_ecken.py (Beleg-Messgeraet).
rc 0 = Gipfel gefunden, 3 = keine gueltige Kante."""
import sys, os, json, math, argparse
import numpy as np, cv2

H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)

TOL_PX = 3.0        # px (Original): Kantenlage-Toleranz der Evidenz (Dilatation)
EV_REF = 0.5        # normierte Gradientstaerke, ab der eine Kante voll zaehlt
HIT_MIN = 0.6       # Anteil der Linie mit Kante, ab dem ein Foto die Kante stuetzt
N_STUETZ = 4        # Mindestzahl stuetzender Fotos
SPREIZ_MIN = 30.0   # Grad Richtungsspreizung der stuetzenden Fotos
GITTER_M = 0.01     # m Gitterweite im Plan
NZ = 11             # Abtastpunkte entlang der Linie
NB = 12             # Richtungsfaecher
GIPFEL_R = 0.04     # m Gipfelradius (Nicht-Maximum-Unterdrueckung)
VERDECKT_TOL = 0.4  # m: Strahl zum Punkt darf das Modell erst kurz vor dem Punkt treffen (sonst verdeckt, Foto zaehlt dort nicht)


def _EP():
    import ecken_peilung as EP; return EP


def _pr(K):
    import anschlussdach_mass as AM; return AM.projektion(K)


def _grad(f):
    return _EP()._grad(f)


def _roi(f, uv_alle, rand):
    """Ausschnitt (x0, y0, x1, y1) im Arbeitsmassstab um alle projizierten Punkte. None, wenn leer."""
    gx, gy, sc = _grad(f); h, w = gx.shape
    u, v = uv_alle[:, 0] * sc, uv_alle[:, 1] * sc; u = u[np.isfinite(u)]; v = v[np.isfinite(v)]
    if not len(u): return None
    x0 = int(max(0, math.floor(u.min()) - rand)); x1 = int(min(w, math.ceil(u.max()) + rand)); y0 = int(max(0, math.floor(v.min()) - rand)); y1 = int(min(h, math.ceil(v.max()) + rand))
    return (x0, y0, x1, y1) if x1 - x0 > 4 and y1 - y0 > 4 else None


def _evidenz(f, roi, dil=True):
    """-> (E [NB, h, w], (x0, y0), sc): Kantenstaerke senkrecht zur Richtung b*180/NB Grad (Normale), 0..1, dilatiert um TOL_PX."""
    gx, gy, sc = _grad(f); x0, y0, x1, y1 = roi; gx = gx[y0:y1, x0:x1]; gy = gy[y0:y1, x0:x1]
    k = max(1, int(round(TOL_PX * sc))); ker = np.ones((2 * k + 1, 2 * k + 1), np.uint8); E = np.empty((NB,) + gx.shape, np.float32)
    for b in range(NB):
        th = math.pi * b / NB; e = np.clip(np.abs(gx * math.cos(th) + gy * math.sin(th)) / EV_REF, 0, 1).astype(np.float32); E[b] = cv2.dilate(e, ker) if dil else e
    return E, (x0, y0), sc


def _linien(K, P, dz=0.3):
    """Projektion von P (n,3) und Normalenfach der projizierten senkrechten Linie. -> u, v, zc, bin"""
    R, t, pr = _pr(K); u, v, zc = pr(P); P2 = P.copy(); P2[:, 2] += dz; u2, v2, _ = pr(P2)
    th = (np.arctan2(v2 - v, u2 - u) + math.pi / 2) % math.pi; b = np.round(th / (math.pi / NB)).astype(int) % NB
    return u, v, zc, b


def _verdeckt(mesh_hit, C, P):
    """True je Punkt, wenn das Modell den Sehstrahl C->P vor dem Punkt (Abstand - VERDECKT_TOL) trifft. mesh_hit(origins, dirs) -> erste Trefferdistanz oder inf."""
    d = P - C; L = np.linalg.norm(d, axis=1); dist = mesh_hit(np.repeat(C[None], len(P), 0), d / L[:, None]); return dist < L - VERDECKT_TOL


def gitter(zentrum, rh, z0, z1):
    xs = np.arange(zentrum[0] - rh, zentrum[0] + rh + 1e-9, GITTER_M); ys = np.arange(zentrum[1] - rh, zentrum[1] + rh + 1e-9, GITTER_M); return xs, ys


def kantenkarte(fotos, zentrum, rh, z0, z1, mesh_hit=None):
    """-> hit [nFotos, ny, nx] (NaN = Foto sieht den Punkt nicht), xs, ys."""
    xs, ys = gitter(zentrum, rh, z0, z1); X, Y = np.meshgrid(xs, ys); zs = np.linspace(z0, z1, NZ)
    P = np.stack([np.repeat(X.ravel(), NZ), np.repeat(Y.ravel(), NZ), np.tile(zs, X.size)], 1); hit = np.full((len(fotos),) + X.shape, np.nan, np.float32)
    for i, f in enumerate(fotos):
        K = f["K"]; u, v, zc, b = _linien(K, P); roi = _roi(f, np.stack([u[zc > 0.5], v[zc > 0.5]], 1), 8)
        if roi is None: continue
        E, (x0, y0), sc = _evidenz(f, roi); h, w = E.shape[1:]; ui = np.round(u * sc - x0).astype(int); vi = np.round(v * sc - y0).astype(int)
        ok = (zc > 0.5) & (ui >= 0) & (ui < w) & (vi >= 0) & (vi < h)
        if mesh_hit is not None:
            C = -_pr(K)[0].T @ _pr(K)[1];
            vd = _verdeckt(mesh_hit, C, P[ok]); ok2 = ok.copy(); ok2[np.nonzero(ok)[0][vd]] = False; ok = ok2
        val = np.full(len(P), np.nan, np.float32); val[ok] = E[b[ok], vi[ok], ui[ok]]; val = val.reshape(-1, NZ)
        gueltig = np.isfinite(val).sum(1) >= int(0.7 * NZ); m = np.where(gueltig, np.nanmean(np.where(np.isfinite(val), val, np.nan), 1), np.nan)
        hit[i] = m.reshape(X.shape)
    return hit, xs, ys


def _azimut_spreizung(Cs, p):
    a = np.array([math.atan2(C[1] - p[1], C[0] - p[0]) for C in Cs]); d = np.abs((a[:, None] - a[None, :] + math.pi) % (2 * math.pi) - math.pi); return float(np.degrees(d.max())) if len(a) > 1 else 0.0


def bestimmen(fotos, zentrum, rh, z0, z1, mesh_hit=None):
    """Senkrechte Kanten im Plan-Fenster. -> dict(gipfel=[{x,y,summe,n_stuetz,spreizung,fotos}], ...). Leere Liste = kein Vorsprung/keine Kante."""
    hit, xs, ys = kantenkarte(fotos, zentrum, rh, z0, z1, mesh_hit)
    ok = np.isfinite(hit); H = np.where(ok, hit, 0.0); S = H.sum(0); N = (H >= HIT_MIN).sum(0)
    X, Y = np.meshgrid(xs, ys); inn = np.hypot(X - zentrum[0], Y - zentrum[1]) <= rh
    k = int(round(GIPFEL_R / GITTER_M)); ker = np.ones((2 * k + 1, 2 * k + 1), np.uint8); lok = (S == cv2.dilate(S.astype(np.float32), ker)) & (N >= N_STUETZ) & inn
    Cs = [-_pr(f["K"])[0].T @ _pr(f["K"])[1] for f in fotos]; gip = []
    for j, i in zip(*np.nonzero(lok)):
        st = [q for q in range(len(fotos)) if H[q, j, i] >= HIT_MIN]; sp = _azimut_spreizung([Cs[q] for q in st], (xs[i], ys[j]))
        if sp < SPREIZ_MIN: continue
        gip.append(dict(x=round(float(xs[i]), 3), y=round(float(ys[j]), 3), summe=round(float(S[j, i]), 2), n_stuetz=int(N[j, i]), spreizung=round(sp, 1), fotos=[fotos[q]["name"] for q in st]))
    gip.sort(key=lambda g: -g["summe"]); return dict(gipfel=gip[:12], n_fotos=len(fotos), z=[z0, z1], zentrum=list(map(float, zentrum)), rh=rh, karte=dict(S=S, N=N, xs=xs, ys=ys))


def abstand_zur_kante(fotos, xy, z0, z1, versatz_m=0.0, mesh_hit=None):
    """Pruefung in Fotos, die NICHT zur Bestimmung dienten: Abstand der projizierten senkrechten Linie bei (x, y) zur naechsten passenden Kante (px, Original).
    versatz_m > 0: Gegenprobe, Linie um versatz_m quer zum Sehstrahl verschoben (beide Seiten, je Foto das KLEINERE Median = konservativ).
    -> dict(median_px, je_foto={name: median_px}, anteil_6px)"""
    zs = np.linspace(z0, z1, 21); je = {}; alle = []
    for f in fotos:
        K = f["K"]; R, t, pr = _pr(K); C = -R.T @ t; P0 = np.array([[xy[0], xy[1], z] for z in zs]); h = np.array([xy[0] - C[0], xy[1] - C[1], 0.0]); h /= np.linalg.norm(h) + 1e-12
        quer = np.array([-h[1], h[0], 0.0]); varianten = [P0] if versatz_m <= 0 else [P0 + versatz_m * quer, P0 - versatz_m * quer]
        uvs = [np.stack(pr(P)[:2], 1) for P in varianten]; roi = _roi(f, np.concatenate(uvs), int(TOL_PX * 12) + 40)
        if roi is None: continue
        E, (x0, y0), sc = _evidenz(f, roi, dil=False); h_, w_ = E.shape[1:]; dts = {}; med = []
        for P in varianten:
            u, v, zc, b = _linien(K, P); d = []
            for uu, vv, bb in zip(u, v, b):
                if bb not in dts: dts[bb] = cv2.distanceTransform((E[bb] < 1.0).astype(np.uint8), cv2.DIST_L2, 3)
                ui = int(round(uu * sc - x0)); vi = int(round(vv * sc - y0))
                if 0 <= ui < w_ and 0 <= vi < h_: d.append(dts[bb][vi, ui] / sc)
            if len(d) >= 8: med.append(float(np.median(d)))
        if med: je[f["name"]] = round(min(med), 2); alle.append(min(med))
    if not alle: return dict(median_px=float("nan"), je_foto={}, anteil_6px=0.0)
    return dict(median_px=round(float(np.median(alle)), 2), je_foto=je, anteil_6px=round(float(np.mean(np.array(alle) <= 6.0)), 2))


def hit_zur_linie(fotos, xy, z0, z1, versatz_m=0.0):
    """Wie `abstand_zur_kante`, aber mit der DURCHGEHENDEN Kantenstaerke der Bestimmung (Anteil der senkrechten Linie mit passender Kante <= TOL_PX): trennt besser als der Punktabstand,
    weil auf Steinwaenden fast jeder Pixel eine Kante in < 6 px hat. Versatz: je Foto die STAERKERE der beiden Seiten (konservativ). -> dict(median_hit, anteil_hit_min, je_foto)"""
    zs = np.linspace(z0, z1, NZ); je = {}
    for f in fotos:
        K = f["K"]; R, t, pr = _pr(K); C = -R.T @ t; P0 = np.array([[xy[0], xy[1], z] for z in zs]); h = np.array([xy[0] - C[0], xy[1] - C[1], 0.0]); h /= np.linalg.norm(h) + 1e-12
        quer = np.array([-h[1], h[0], 0.0]); var = [P0] if versatz_m <= 0 else [P0 + versatz_m * quer, P0 - versatz_m * quer]
        roi = _roi(f, np.concatenate([np.stack(pr(P)[:2], 1) for P in var]), 12)
        if roi is None: continue
        E, (x0, y0), sc = _evidenz(f, roi); h_, w_ = E.shape[1:]; w = []
        for P in var:
            u, v, zc, b = _linien(K, P); ui = np.round(u * sc - x0).astype(int); vi = np.round(v * sc - y0).astype(int); ok = (zc > 0.5) & (ui >= 0) & (ui < w_) & (vi >= 0) & (vi < h_)
            if ok.sum() >= int(0.7 * NZ): w.append(float(E[b[ok], vi[ok], ui[ok]].mean()))
        if w: je[f["name"]] = round(max(w), 3)
    v = np.array(list(je.values())); return dict(median_hit=round(float(np.median(v)), 3) if len(v) else float("nan"), anteil_hit_min=round(float((v >= HIT_MIN).mean()), 2) if len(v) else 0.0, je_foto=je)


# ---------------------------------------------------------------- Messlauf (Echtdaten)
HOLDOUT_N = 4        # die HOLDOUT_N schraegsten frei sehenden Fotos mit Blickwinkel 45..120 Grad zur Wandnormalen (nicht Rueckseite) dienen NUR der Pruefung (Regel vorab)


def _mesh_hit(mesh):
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    rm = RayMeshIntersector(mesh)
    def hit(O, D):
        loc, ir, _ = rm.intersects_location(O, D, multiple_hits=False); d = np.full(len(O), np.inf); d[ir] = np.linalg.norm(loc - O[ir], axis=1); return d
    return hit


def _kontur(mesh, z):
    import trimesh
    return trimesh.intersections.mesh_plane(mesh, [0, 0, 1], [0, 0, z])[:, :, :2]


def marke_px(K, P, marke):
    """Abstand (px) der Projektion von P zur Fotomarke (u, v) - Tor, NIE Eingabe."""
    _, _, pr = _pr(K); u, v, _ = pr(np.asarray(P, float)[None]); return float(np.hypot(u[0] - marke[0], v[0] - marke[1]))


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--stl", required=True); ap.add_argument("--zentrum", type=float, nargs=3, required=True)
    ap.add_argument("--rh", type=float, default=0.8); ap.add_argument("--z0", type=float, default=11.5); ap.add_argument("--z1", type=float, default=12.5)
    ap.add_argument("--wandnormale", type=float, nargs=2, default=[0.0406, -0.9992]); ap.add_argument("--aus", required=True); ap.add_argument("--max_fotos", type=int, default=60)
    ap.add_argument("--fotos", default=None); ap.add_argument("--tol_px", type=float, default=None); ap.add_argument("--ev_ref", type=float, default=None); a = ap.parse_args(argv)
    global TOL_PX, EV_REF
    TOL_PX = a.tol_px or TOL_PX; EV_REF = a.ev_ref or EV_REF
    import trimesh; os.makedirs(a.aus, exist_ok=True)
    od = os.path.dirname(os.path.abspath(a.objekt)); obj = json.load(open(a.objekt)); fd = a.fotos or os.path.join(os.path.dirname(os.path.dirname(od)), obj["fotos_dir"])
    mesh = trimesh.load(a.stl, force="mesh"); mesh.apply_scale(float(obj.get("stl_massstab", 87)) / 1000.0); mh = _mesh_hit(mesh)
    fo = _EP().fotos_laden(od, fd, a.zentrum, a.rh, a.max_fotos, None, radius_z=0.5); zc = np.array(a.zentrum); n = np.array(a.wandnormale) / np.linalg.norm(a.wandnormale)
    info = []
    for f in fo:
        R, t, pr = _pr(f["K"]); C = -R.T @ t; v = C[:2] - zc[:2]; ang = math.degrees(math.acos(np.clip(v @ n / np.linalg.norm(v), -1, 1)))
        P = np.array([[zc[0], zc[1], z] for z in np.linspace(a.z0, a.z1, 5)]); f["frei"] = float((~_verdeckt(mh, C, P)).mean()); f["schraeg"] = ang; f["C"] = C; info.append(f)
    frei = [f for f in info if f["frei"] >= 0.99]; sch = sorted([f for f in frei if 45.0 <= f["schraeg"] <= 120.0], key=lambda f: -f["schraeg"]); hold = sch[:HOLDOUT_N]; bestim = [f for f in info if f not in hold]
    print(f"Fotos: geladen {len(info)}, frei sehend {len(frei)}, Holdout {[(f['name'], round(f['schraeg'])) for f in hold]}, Bestimmung {len(bestim)}")
    res = bestimmen(bestim, a.zentrum, a.rh, a.z0, a.z1, mh); K_ = res.pop("karte"); res["holdout"] = [f["name"] for f in hold]; res["bestimmung"] = [f["name"] for f in bestim]
    res["stl_kontur_z"] = 0.5 * (a.z0 + a.z1); seg = _kontur(mesh, res["stl_kontur_z"]); from shapely.geometry import MultiLineString, Point
    for g in res["gipfel"][:4]:
        g["holdout"] = abstand_zur_kante(hold, (g["x"], g["y"]), a.z0, a.z1); g["holdout_versatz0.2"] = abstand_zur_kante(hold, (g["x"], g["y"]), a.z0, a.z1, versatz_m=0.2)
        g["hit_holdout"] = hit_zur_linie(hold, (g["x"], g["y"]), a.z0, a.z1); g["hit_holdout_versatz0.2"] = hit_zur_linie(hold, (g["x"], g["y"]), a.z0, a.z1, versatz_m=0.2)
        g["abstand_stl_kontur_m"] = round(float(MultiLineString(seg.tolist()).distance(Point(g["x"], g["y"]))), 3)
    json.dump(res, open(os.path.join(a.aus, "wand_eckstein.json"), "w"), indent=1, ensure_ascii=False)
    np.savez_compressed(os.path.join(a.aus, "karte.npz"), S=K_["S"], N=K_["N"], xs=K_["xs"], ys=K_["ys"], seg=seg)
    for g in res["gipfel"][:6]: print({k: g[k] for k in g if k not in ("fotos", "holdout", "holdout_versatz0.2")}, "HO", g.get("holdout", {}).get("median_px"), "VS", g.get("holdout_versatz0.2", {}).get("median_px"), "HIT", g.get("hit_holdout", {}).get("median_hit"), g.get("hit_holdout", {}).get("anteil_hit_min"), "HITV", g.get("hit_holdout_versatz0.2", {}).get("median_hit"), g.get("hit_holdout_versatz0.2", {}).get("anteil_hit_min"))
    return 0 if res["gipfel"] else 3


if __name__ == "__main__":
    sys.exit(main())
