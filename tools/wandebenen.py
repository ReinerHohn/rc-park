#!/usr/bin/env python3
"""wandebenen.py - WANDEBENE JE SEITE AUS FOTO-PEILUNG (13.12.2026, Planschritt U1, V3-Bauweise "Wandebene -> Masse auf der Ebene -> Baustein").

Warum: V3 (modelle/schwab_v3_gen.py Z. 141-149, MASSNACHWEIS Z. 38-47) setzt jedes Wandbauteil auf eine aus Fotos gepeilte Wandebene. Die Kette setzte die Uhr
auf die GEBAUTE Wand (turm_massliste 'w', senkrecht) - Nord liegt die gepeilte Flaeche in Uhrhoehe ~0,15 m dahinter, Sued davor (Agent 11.12., Tor ROT).
Diese ALLGEMEINE Stufe misst je Seite einige Wandpunkte in vielen Fotos und legt eine Ebene hindurch; Uhr, Vorbau, Fenster haengen sich daran.

Ablauf je Seite (Fassade o/n aus turm_massliste.json, Kameras = SfM der Kette):
 1. Kandidaten = starke Punkte des vorhandenen Kanten-Tiefen-Sweeps (daten/ebenen/<fid>_wand/sweep.npz, Feld s = Foto-Einigkeit), je Hoehenband/Spalte der
    staerkste mit Ecken-Antwort im Referenzfoto (Shi-Tomasi) - nur wenige Punkte, aber jeder in vielen Fotos.
 2. Je Punkt: Bildfleck im Referenzfoto, Suche entlang des Referenzstrahls (w +- SUCH_M) in allen anderen Fotos per NCC -> Bildpunkt je Foto.
 3. Triangulation wie tools/foto_mass.py --tri (kleinste Quadrate der Strahlen), Strahl-Ausreisser > RES_M weg, gueltig erst mit >= MIN_FOTOS Fotos.
 4. Ebene w = a + b (u - u_m) + c (z - z_ref) robust (RANSAC TOL_EBENE_M, dann kleinste Quadrate), Restfehler, Jackknife ueber Punkte.
 5. Abgleich gegen gebaute Wand je Hoehe z 10/20/30/35: turm_massliste w, Anzug (wandlage_fotokanten.json) und optional die STL (Strahl von aussen).
    13.12.2026 Planschritt E: der Generator neigt die Wand auf diese Ebene (tools/wand_anzug.py, Guard je Seite) - Urteil ohne --stl gegen 'w_gebaut_mit_anzug',
    mit --stl gegen die STL (echte Pruefung des Baus).
 6. 13.12.2026 (wand-stufe-1213) WANDPROFIL je Seite: wandprofil() waehlt senkrecht | gerade | 1 Stufe | 2 Stufen (Block vor wandprofil); hier ohne Fotokanten = Befund,
    baubar entscheidet wand_anzug.laden mit audit/linien_auto.json (Brueche nur auf Fotokanten). Rahmenkippung (audit/lot_wandneigung.json) nur als Bericht t.n.
Quelle der Gestalt = Fotopunkte (NCC-Peilung in >= 3 Fotos, SfM-Kameras); dichte Wolke/LoD2/DOM1 kommen nicht vor. Sweep-Punkte sind nur Kandidaten (Suchstart).
Verwandt: tools/foto_mass.py (--tri/--tri2d, gleiche Strahlmathematik), tools/wandlage_fotokanten.py (Kanten-Tiefen-Sweep der Kette, Anzug), Zweig
worktree-agent-aec302c47b5aa58ea tools/wandebenen_abgleich.py (Eckpeilung von Hand gepickt, Jackknife bis 1 m - darum hier Flaechenpunkte, automatisch).
Vorlaeufer: keiner automatisch.

Aufruf:  tools/py tools/wandebenen.py --daten DATEN --massliste turm_massliste.json [--wandlage wandlage_fotokanten.json] [--stl X.stl --stl_massstab 87]
                                      --aus audit/wandebenen.json [--seiten f00,f01]
rc 0 = geschrieben (Seiten ohne Ebene stehen mit 'fehlt' drin), rc 2 = Eingaben fehlen.
"""
import os, sys, json, glob, math, time, argparse
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))     # 13.12.2026: wand_anzug (Lauf mit -I - ohne diese Zeile stuerzte die Stufe ab)
import wand_anzug as WA

HOEHEN = (10, 20, 30, 35)
MIN_FOTOS = 3          # Peilung je Punkt >= 3 Fotos (CLAUDE.md Formfamilie/Peilung)
SUCH_M = 0.60          # Suchfenster entlang des Referenzstrahls (+- in w): groesser als jeder bisher gemessene Wandversatz (0,4 m) + Anzug-Hub
NCC_MIN = 0.80         # Bildfleck gilt als gefunden ab NCC 0,8 (Textur Putz/Stein, 15 px Fleck auf halber Aufloesung)
RES_M = 0.05           # Strahlrest > 5 cm = falscher Treffer (Pixel 1-2 px bei 20-40 m Abstand ~ 1-3 cm)
TOL_EBENE_M = 0.06     # Ebene: Punkt gehoert dazu bis 6 cm (Steinrelief/Fugen 2-5 cm, Eckquader/Gesimse stehen weiter vor)
FLECK_PX = 7           # halbe Fleckgroesse auf halber Aufloesung (15 x 15 px)


def kameras_laden(daten):
    """Alle SfM-Kameras der Kette: kanten/kam.json zuerst, fehlende aus daten/ebenen/*/kam_*.json (gleicher Rahmen)."""
    K = {}
    for p in [os.path.join(daten, "kanten", "kam.json")] + sorted(glob.glob(os.path.join(daten, "ebenen", "*", "kam_*.json"))):
        if not os.path.exists(p): continue
        try: k = json.load(open(p))
        except Exception: continue
        if isinstance(k, dict):
            for n_, v in k.items():
                if isinstance(v, dict) and "Rn" in v and n_ not in K: K[n_] = v
    return K


def projizieren(kam, X):
    """3D-Punkte (N,3) -> Pixel (N,2), Tiefe (N,) mit radialer Verzeichnung k1 (SIMPLE_RADIAL wie foto_mass.strahl_ebene)."""
    X = np.atleast_2d(np.asarray(X, float)); R = np.array(kam["Rn"], float); t = np.array(kam["tn"], float)
    Y = X @ R.T + t; zc = Y[:, 2]; x = Y[:, 0] / np.where(np.abs(zc) < 1e-9, 1e-9, zc); y = Y[:, 1] / np.where(np.abs(zc) < 1e-9, 1e-9, zc)
    k1 = float(kam["params"][3]) if len(kam.get("params", [])) > 3 else 0.0; r2 = x * x + y * y; s = 1 + k1 * r2
    return np.stack([kam["f"] * x * s + kam["cx"], kam["f"] * y * s + kam["cy"]], 1), zc


def strahl(kam, uv):
    """Pixel -> (Zentrum, Einheitsrichtung) im Modellrahmen; k1 per Fixpunkt entfernt (wie foto_mass.strahl_ebene)."""
    R = np.array(kam["Rn"], float); k1 = float(kam["params"][3]) if len(kam.get("params", [])) > 3 else 0.0
    xn, yn = (uv[0] - kam["cx"]) / kam["f"], (uv[1] - kam["cy"]) / kam["f"]; xu, yu = xn, yn
    for _ in range(10): r2 = xu * xu + yu * yu; xu, yu = xn / (1 + k1 * r2), yn / (1 + k1 * r2)
    d = R.T @ np.array([xu, yu, 1.0]); return np.array(kam["C"], float), d / np.linalg.norm(d)


def tri_strahlen(C, D):
    """Kleinste-Quadrate-Punkt naechst an allen Strahlen (foto_mass --tri) -> (X, Abstand je Strahl in m)."""
    A = np.zeros((3, 3)); b = np.zeros(3)
    for c, d in zip(C, D): P = np.eye(3) - np.outer(d, d); A += P; b += P @ c
    X = np.linalg.solve(A, b); return X, np.array([float(np.linalg.norm((np.eye(3) - np.outer(d, d)) @ (X - c))) for c, d in zip(C, D)])


def tri_robust(C, D, namen, res_m=RES_M, min_fotos=MIN_FOTOS):
    """tri_strahlen, groesster Rest > res_m einzeln weg, solange >= min_fotos verschiedene Fotos bleiben. -> dict oder None."""
    idx = list(range(len(C)))
    while len({namen[i] for i in idx}) >= min_fotos:
        X, r = tri_strahlen([C[i] for i in idx], [D[i] for i in idx]); m = int(np.argmax(r))
        if r[m] <= res_m: return dict(X=X, res=r, fotos=sorted({namen[i] for i in idx}))
        idx.pop(m)
    return None


def ebene_fit(U, Z, W, tol=TOL_EBENE_M, z_ref=None, u_m=None, iters=400, seed=0):
    """Robuste Ebene w = a + b (u - u_m) + c (z - z_ref): RANSAC (3 Punkte) mit Toleranz tol, dann kleinste Quadrate auf den Inliern.
    -> dict(a, b, c, z_ref, u_m, inlier (bool), rms, n) oder None (< 3 Punkte)."""
    U, Z, W = map(lambda v: np.asarray(v, float), (U, Z, W)); n = len(W)
    if n < 3: return None
    z_ref = float(np.median(Z)) if z_ref is None else z_ref; u_m = float(np.median(U)) if u_m is None else u_m
    A = np.stack([np.ones(n), U - u_m, Z - z_ref], 1); rng = np.random.default_rng(seed); best = None
    for _ in range(iters):
        s = rng.choice(n, 3, replace=False)
        try: th = np.linalg.solve(A[s], W[s])
        except np.linalg.LinAlgError: continue
        inl = np.abs(A @ th - W) <= tol
        if best is None or inl.sum() > best.sum(): best = inl
    if best is None or best.sum() < 3: best = np.ones(n, bool)
    th = np.linalg.lstsq(A[best], W[best], rcond=None)[0]; inl = np.abs(A @ th - W) <= tol
    if inl.sum() >= 3: th = np.linalg.lstsq(A[inl], W[inl], rcond=None)[0]
    r = (A @ th - W)[inl]
    return dict(a=float(th[0]), b=float(th[1]), c=float(th[2]), z_ref=z_ref, u_m=u_m, inlier=inl, rms=float(np.sqrt(np.mean(r * r))) if len(r) else None, n=int(inl.sum()))


def ebene_w(E, u, z): return E["a"] + E["b"] * (u - E["u_m"]) + E["c"] * (z - E["z_ref"])


# ---- WANDPROFIL je Seite (13.12.2026, Zweig wand-stufe-1213, Ursache anzug-ursache-1213: Peilung/Wolke zeigen an Nord/West eher eine STUFE als eine Gerade) ----
# Modelle (Komplexitaet aufsteigend): senkrecht (1 Lage) | gerade (Lage + Anzug) | 1 Stufe (2 Lagen + Bruch) | 2 Stufen (3 Lagen + 2 Brueche); je Modell gemeinsames b_u
# (Drehung im Grundriss, nur Fit). Kosten robust (MSAC: sum min(r^2, TOL^2), alle Punkte, vergleichbar zwischen Modellen), BIC = n ln(K/n) + k ln n.
# Wahl: OCCAM-FENSTER - das EINFACHSTE gueltige Modell, dessen BIC hoechstens PROFIL_BIC_FENSTER ueber dem besten liegt (komplexer nur bei starkem Beleg).
# Stufen sind senkrechte Segmente (keine Neigung je Segment): eine Rahmenkippung (Lot-Tor) wird so NICHT als Anzug gebaut; das Modell bleibt im Kamerarahmen
# (Fotos sehen denselben Rahmen). Stufe gueltig nur: je Segment >= PROFIL_MIN_SEG Punkte in Toleranz, >= MIN_FOTOS verschiedene Fotos, Hoehenspanne >=
# PROFIL_SEG_SPANNE_M; Sprung >= STUFE_MIN_M (0,8 mm H0, druckbarer Absatz) und > STUFE_SIGMA x Standardfehler. OBERSTE REGEL: mit 'kanten' (horizontale
# Fotokanten der Seite aus linien_auto: Gesims/Band/Stufe, >= 3 Fotos) liegen Brueche NUR auf diesen Kanten (Oberkante z1 = Ruecksprung ueber dem Gesims), und
# Punkte auf dem Band selbst (Vorsprung, kein Wandpunkt) zaehlen nicht; ohne 'kanten' (None) Raster-Suche = nur Befund ('kanten_ungeprueft'), wird nie gebaut.
PROFIL_BIC_FENSTER = 6.0      # Kass/Raftery 1995: Delta BIC >= 6 = starker Beleg; darunter gewinnt das einfachere Modell
PROFIL_MIN_SEG = 8            # Punkte in Toleranz je Segment (je >= 3 Fotos gepeilt)
PROFIL_SEG_SPANNE_M = 2.0     # Hoehenspanne der Segment-Punkte (ein Fenstersturz/Gesims allein ist kein Wandabschnitt)
STUFE_MIN_M = 0.8 * 87 / 1000.0   # 0,0696 m: kleinster druckbarer Absatz (Mindestmass 0,8 mm bei 1:87)
STUFE_SIGMA = 2.0             # Sprung > 2 Standardfehler (Lagen der beiden Segmente)
PROFIL_RASTER_M = 0.25        # Bruch-Suchraster ohne Fotokanten (nur Befund)
PROFIL_PRUEF_RASTER_M = 0.5   # Gegenprobe des Kanten-Bruchs gegen die freie Suche (groeber: Laufzeit im Generator; 0,5 m < Segment-Mindestspanne 2 m)
PROFIL_KANTE_RAND_M = 0.10    # Punkte bis 10 cm um ein Band/Gesims gehoeren zum Vorsprung, nicht zur Wand
PROFIL_KOMPLEX = ("senkrecht", "gerade", "1 Stufe", "2 Stufen")


def _lage(r, tol):
    m = float(np.median(r))
    for _ in range(4):
        i = np.abs(r - m) <= tol
        if not i.any(): break
        m = float(r[i].mean())
    return m


def _seg_info(z, r, fotos, m, tol):
    i = np.abs(r - m) <= tol; fs = set()
    for k in np.where(i)[0]: fs.update(fotos[k])
    sd = float(np.std(r[i])) if i.sum() > 1 else tol
    return dict(w=round(m, 4), punkte=int(i.sum()), fotos=len(fs), z_spanne=[round(float(z[i].min()), 2), round(float(z[i].max()), 2)] if i.any() else None,
                se_m=round(sd / math.sqrt(max(int(i.sum()), 1)), 4), rms_m=round(sd, 4))


def _stufen_fit(z, w, brueche, tol):
    """Lagen je Segment fuer feste Brueche -> (Kosten, Lagen, Vorhersage)."""
    s = np.searchsorted(np.asarray(brueche, float), z, side="right"); L = []
    for k in range(len(brueche) + 1):
        m = s == k; L.append(_lage(w[m], tol) if m.any() else float("nan"))
    pr = np.asarray(L)[s]; return float(np.minimum((w - pr) ** 2, tol * tol).sum()), L, pr


def _modell_fit(name, z, w, ub, tol, kand):
    """Ein Modell fuer gegebene w (b_u schon abgezogen). -> (Kosten, k, par, Vorhersage) oder None."""
    if name == "senkrecht":
        m = _lage(w, tol); pr = np.full_like(w, m); return float(np.minimum((w - pr) ** 2, tol * tol).sum()), 1, dict(a=m, c_z=0.0), pr
    if name == "gerade":
        i, j = np.triu_indices(len(z), 1); dz = z[j] - z[i]; ok = dz > 4.0
        if ok.sum() < 3: return None
        c = float(np.median((w[j] - w[i])[ok] / dz[ok])); a = _lage(w - c * z, tol); pr = a + c * z
        return float(np.minimum((w - pr) ** 2, tol * tol).sum()), 2, dict(a=a, c_z=c), pr
    nb = 1 if name == "1 Stufe" else 2; best = None
    combos = [(b,) for b in kand] if nb == 1 else [(b1, b2) for ii, b1 in enumerate(kand) for b2 in kand[ii + 1:]]
    for br in combos:
        s = np.searchsorted(np.asarray(br, float), z, side="right")
        if min((s == k).sum() for k in range(nb + 1)) < PROFIL_MIN_SEG: continue
        K, L, pr = _stufen_fit(z, w, br, tol)
        if min((np.abs(w[s == k] - L[k]) <= tol).sum() for k in range(nb + 1)) < PROFIL_MIN_SEG: continue
        if best is None or K < best[0]: best = (K, 2 * nb + 1, dict(brueche=list(br), lagen=L), pr)
    return best


def profil_lage(Pr, z):
    """Wandlage w(z) des Profils an der Punktmitte u_m (ohne b_u)."""
    z = np.asarray(z, float)
    if Pr.get("brueche"): return np.asarray(Pr["lagen"], float)[np.searchsorted(np.asarray(Pr["brueche"], float), z, side="right")]
    return Pr["a"] + Pr["c_z"] * z


def lage_rahmen(r, z): return WA.lage(r, z)     # Lage des gebauten Profils (wand_anzug, gleiche Funktion) - Abgleich z 10/20/30/35


def profil_w(Pr, u, z): return profil_lage(Pr, z) + Pr.get("b_u", 0.0) * (np.asarray(u, float) - Pr.get("u_m", 0.0))


def wandprofil(punkte, kanten=None, tol=TOL_EBENE_M, min_fotos=MIN_FOTOS):
    """Punkte [{u, z, w, fotos}] einer Seite -> Wandprofil (Modellwahl gerade | 1 Stufe | 2 Stufen, plus senkrecht) wie im Block oben.
    kanten = Liste horizontaler Fotokanten der Seite [{z0, z1, u0, u1, fotos, typ}] oder None (nur Befund). -> dict (JSON-faehig)."""
    P = [p for p in punkte if all(k in p for k in ("u", "z", "w"))]; raus = 0
    if kanten is not None:
        K_ = [k for k in kanten if int(k.get("fotos") or 0) >= min_fotos]; Q = []
        for p in P:
            auf = any(k["z0"] - PROFIL_KANTE_RAND_M <= p["z"] <= k["z1"] + PROFIL_KANTE_RAND_M and k.get("u0", -1e9) - 0.3 <= p["u"] <= k.get("u1", 1e9) + 0.3 for k in K_)
            if auf: raus += 1
            else: Q.append(p)
        P = Q
    out = dict(werkzeug="tools/wandebenen.py:wandprofil", punkte=len(P), punkte_auf_kanten_weg=raus, kanten_geprueft=kanten is not None, kandidaten={},
               kriterium=f"MSAC-BIC (TOL {tol} m), Occam-Fenster {PROFIL_BIC_FENSTER}; Stufe: >= {PROFIL_MIN_SEG} Punkte/>= {min_fotos} Fotos/>= {PROFIL_SEG_SPANNE_M} m je Segment, "
                         f"Sprung >= {STUFE_MIN_M:.4f} m und > {STUFE_SIGMA} SE" + ("; Brueche nur auf Fotokanten (Oberkante)" if kanten is not None else "; Raster-Suche ohne Fotokanten (nur Befund)"))
    if len(P) < 2 * PROFIL_MIN_SEG: out.update(modell=None, grund=f"nur {len(P)} Punkte"); return out
    z = np.array([p["z"] for p in P], float); w0 = np.array([p["w"] for p in P], float); u_m = float(np.median([p["u"] for p in P])); u = np.array([p["u"] for p in P], float) - u_m
    fotos = [set(p.get("fotos") or []) for p in P]; n = len(z)
    if kanten is not None:
        kand = sorted({round(float(k["z1"]), 3) for k in kanten if int(k.get("fotos") or 0) >= min_fotos and z.min() < float(k["z1"]) < z.max()})
    else:
        kand = list(np.arange(math.ceil(z.min() / PROFIL_RASTER_M) * PROFIL_RASTER_M, z.max(), PROFIL_RASTER_M))
    out["bruch_kandidaten"] = len(kand)
    for name in PROFIL_KOMPLEX:
        b = 0.0; r = None
        for _ in range(4):                                                       # gemeinsames b_u (Drehung im Grundriss) mit dem Modell abwechselnd
            r = _modell_fit(name, z, w0 - b * u, None, tol, kand)
            if r is None: break
            res = w0 - r[3]; i = np.abs(res - b * u) <= tol
            if i.sum() >= 3 and np.ptp(u[i]) > 1.0: b = float(np.polyfit(u[i], res[i], 1)[0])
        if r is None: out["kandidaten"][name] = dict(ok=False, grund="keine Bruchstelle mit genug Punkten je Segment" if "Stufe" in name else "zu wenig Hoehenpaare"); continue
        K, k, par, pr = r; w = w0 - b * u; bic = n * math.log(max(K, 1e-12) / n) + (k + 1) * math.log(n)
        c = dict(ok=True, bic=round(bic, 2), rms_msac_m=round(math.sqrt(K / n), 4), b_u=round(b, 5), u_m=round(u_m, 3))
        inl = np.abs(w - pr) <= tol
        c.update(punkte_in_toleranz=int(inl.sum()), z_spanne_in_toleranz=[round(float(z[inl].min()), 2), round(float(z[inl].max()), 2)] if inl.any() else None,
                 fotos_in_toleranz=len({x for q in np.where(inl)[0] for x in fotos[q]}))
        if "brueche" in par and kanten is not None:
            # Bruch auf der Fotokante muss auch der Ort sein, den die PUNKTE wollen: freie Raster-Suche (gleiches b_u) darf nicht deutlich besser sein,
            # sonst liegt der Sprung woanders (Kante zufaellig in der Naehe einer echten Stufe) -> keine Stufe an dieser Kante
            rr = _modell_fit(name, z, w, None, tol, list(np.arange(math.ceil(z.min() / PROFIL_PRUEF_RASTER_M) * PROFIL_PRUEF_RASTER_M, z.max(), PROFIL_PRUEF_RASTER_M)) + list(kand))
            if rr is not None and n * (math.log(max(K, 1e-12)) - math.log(max(rr[0], 1e-12))) > PROFIL_BIC_FENSTER:
                c.update(ok=False, grund=f"Punkte wollen den Bruch anderswo (frei z {[round(float(x), 2) for x in rr[2]['brueche']]}, Delta {n * (math.log(K) - math.log(rr[0])):.1f} > {PROFIL_BIC_FENSTER})")
        if "brueche" in par:
            s = np.searchsorted(np.asarray(par["brueche"], float), z, side="right")
            seg = [_seg_info(z[s == j], w[s == j], [fotos[q] for q in np.where(s == j)[0]], par["lagen"][j], tol) for j in range(len(par["lagen"]))]
            st = []
            for j, zb in enumerate(par["brueche"]):
                d = seg[j + 1]["w"] - seg[j]["w"]; se = math.hypot(seg[j]["se_m"], seg[j + 1]["se_m"])
                st.append(dict(z=round(float(zb), 3), tiefe_m=round(d, 4), se_m=round(se, 4), art="Ruecksprung" if d < 0 else "Vorsprung"))
            c.update(brueche=[round(float(x), 3) for x in par["brueche"]], lagen=[round(float(x), 4) for x in par["lagen"]], segmente=seg, stufen=st)
            for j, sg in enumerate(seg):
                if not c["ok"]: break
                zs_ = sg["z_spanne"] or [0, 0]
                if sg["punkte"] < PROFIL_MIN_SEG: c.update(ok=False, grund=f"Segment {j}: {sg['punkte']} Punkte < {PROFIL_MIN_SEG}")
                elif sg["fotos"] < min_fotos: c.update(ok=False, grund=f"Segment {j}: {sg['fotos']} Fotos < {min_fotos}")
                elif zs_[1] - zs_[0] < PROFIL_SEG_SPANNE_M: c.update(ok=False, grund=f"Segment {j}: Hoehenspanne {zs_[1] - zs_[0]:.1f} m < {PROFIL_SEG_SPANNE_M}")
                if not c["ok"]: break
            for s_ in st:
                if not c["ok"]: break
                if abs(s_["tiefe_m"]) < STUFE_MIN_M: c.update(ok=False, grund=f"Sprung z {s_['z']}: {s_['tiefe_m']:+.3f} m < {STUFE_MIN_M:.3f} (nicht druckbar)")
                elif abs(s_["tiefe_m"]) <= STUFE_SIGMA * s_["se_m"]: c.update(ok=False, grund=f"Sprung z {s_['z']}: {s_['tiefe_m']:+.3f} m im Rauschen ({STUFE_SIGMA} x SE {s_['se_m']})")
        else:
            c.update(a=round(par["a"], 4), c_z=round(par["c_z"], 6))
        out["kandidaten"][name] = c
    ok = {nm: c for nm, c in out["kandidaten"].items() if c.get("ok")}
    if not ok: out.update(modell=None, grund="kein Modell gueltig"); return out
    best = min(c["bic"] for c in ok.values()); wahl = next(nm for nm in PROFIL_KOMPLEX if nm in ok and ok[nm]["bic"] <= best + PROFIL_BIC_FENSTER)
    C = ok[wahl]; out.update(modell=wahl, bic_bestes=round(best, 2), bic_vorsprung_vor_naechst_einfacherem=None, b_u=C["b_u"], u_m=C["u_m"])
    einf = [ok[nm]["bic"] for nm in PROFIL_KOMPLEX[:PROFIL_KOMPLEX.index(wahl)] if nm in ok]
    if einf: out["bic_vorsprung_vor_naechst_einfacherem"] = round(min(einf) - C["bic"], 2)
    for k_ in ("a", "c_z", "brueche", "lagen", "segmente", "stufen", "punkte_in_toleranz", "z_spanne_in_toleranz", "fotos_in_toleranz", "rms_msac_m"):
        if k_ in C: out[k_] = C[k_]
    out["baubar"] = bool(kanten is not None or not C.get("brueche"))            # Stufen ohne Fotokanten-Pruefung nie bauen
    return out


def jackknife(U, Z, W, E, u, z):
    """Streuung von w(u, z) beim Weglassen je eines Inlier-Punktes (ehrliche Unsicherheit der Ebene)."""
    idx = np.where(E["inlier"])[0]; v = []
    if len(idx) < 4: return None
    for i in idx:
        k = np.array([j for j in idx if j != i]); A = np.stack([np.ones(len(k)), U[k] - E["u_m"], Z[k] - E["z_ref"]], 1)
        th = np.linalg.lstsq(A, W[k], rcond=None)[0]; v.append(th[0] + th[1] * (u - E["u_m"]) + th[2] * (z - E["z_ref"]))
    v = np.array(v); return float(math.sqrt((len(v) - 1) / len(v) * np.sum((v - v.mean()) ** 2)))


class Bilder:
    """Fotos halb aufgeloest, grau, zwischengespeichert (cv2 IMREAD_REDUCED_GRAYSCALE_2)."""
    def __init__(self, ordner): self.o = ordner; self.c = {}
    def __call__(self, name):
        if name not in self.c:
            import cv2
            p = os.path.join(self.o, name); im = cv2.imread(p, cv2.IMREAD_REDUCED_GRAYSCALE_2) if os.path.exists(p) else None
            self.c[name] = None if im is None else im.astype(np.float32)
        return self.c[name]


def fleck(im, xy, h=FLECK_PX):
    """Bildfleck (2h+1)^2 um xy (Pixel der halben Aufloesung), subpixel per getRectSubPix; None am Rand."""
    import cv2
    if im is None or not (h + 1 <= xy[0] < im.shape[1] - h - 1 and h + 1 <= xy[1] < im.shape[0] - h - 1): return None
    return cv2.getRectSubPix(im, (2 * h + 1, 2 * h + 1), (float(xy[0]), float(xy[1])))


def ncc(a, b):
    a = a - a.mean(); b = b - b.mean(); d = math.sqrt(float((a * a).sum() * (b * b).sum()))
    return float((a * b).sum() / d) if d > 1e-6 else -1.0


def ecke_antwort(im, xy, h=FLECK_PX):
    """Shi-Tomasi-Antwort (kleiner Eigenwert des Strukturtensors) im Fleck - gute Punkte haben Struktur in beiden Richtungen."""
    f = fleck(im, xy, h + 1)
    if f is None: return 0.0
    gx = np.diff(f, axis=1)[:-1, :]; gy = np.diff(f, axis=0)[:, :-1]
    a, b, c = float((gx * gx).mean()), float((gx * gy).mean()), float((gy * gy).mean())
    return 0.5 * (a + c) - math.sqrt(max(0.25 * (a - c) ** 2 + b * b, 0.0))


def punkt_peilen(X0, ref, K, bilder, n, sicht_kams, such_m=SUCH_M, schritt=0.01):
    """Ein Wandpunkt: Fleck im Referenzfoto, NCC-Suche entlang des Referenzstrahls in den anderen Fotos, robuste Triangulation."""
    kr = K[ref]; im_r = bilder(ref); uv_r, _ = projizieren(kr, X0); uv_r = uv_r[0]; f_r = fleck(im_r, uv_r / 2)
    if f_r is None or float(f_r.std()) < 2.0: return None
    C0, d0 = strahl(kr, uv_r); cosn = abs(float(d0[:2] @ n))
    if cosn < 0.2: return None
    t0 = float(np.linalg.norm(X0 - C0)); dt = such_m / cosn; ts = np.arange(t0 - dt, t0 + dt + 1e-9, schritt / cosn)
    Xs = C0[None, :] + ts[:, None] * d0[None, :]
    C = [C0]; D = [d0]; namen = [ref]; treffer = {}
    for k in sicht_kams:
        if k == ref: continue
        kk = K[k]; uv, zc = projizieren(kk, Xs)
        if np.any(zc <= 0): continue
        im = bilder(k)
        if im is None: continue
        s = np.array([(ncc(f_r, f) if f is not None else -1.0) for f in (fleck(im, p / 2) for p in uv)])
        i = int(np.argmax(s))
        if s[i] < NCC_MIN or i in (0, len(s) - 1): continue
        nb = np.abs(np.arange(len(s)) - i) > int(0.05 / schritt) + 1                 # Eindeutigkeit: zweiter Gipfel ausserhalb +-5 cm klar tiefer
        if nb.any() and s[nb].max() > s[i] - 0.05: continue
        c, d = strahl(kk, uv[i]); C.append(c); D.append(d); namen.append(k); treffer[k] = round(float(s[i]), 3)
    r = tri_robust(C, D, namen)
    if r is None: return dict(ok=False, fotos=len(namen), grund=f"nur {len(set(namen))} Fotos mit NCC >= {NCC_MIN}")
    return dict(ok=True, X=r["X"], fotos=r["fotos"], res_max=float(r["res"].max()), ncc=treffer)


def kandidaten(sw, wand, K, bilder, z_band=1.5, u_spalten=6, je_feld=3, s_min=0.85, w_fenster=1.0):
    """Starke Sweep-Punkte als Startpunkte: je Hoehenband x Spalte die mit hoechster Ecken-Antwort unter den 8 mit hoechstem s."""
    P = sw["P"].astype(float); s = sw["s"].astype(float); ref = sw["ref"]; fotos = [str(f) for f in sw["fotos"]]
    n = np.array(wand["n"], float); o = np.array(wand["o"], float); d = np.array([-n[1], n[0]])
    u = (P[:, :2] - o) @ d; w = (P[:, :2] - o) @ n; z = P[:, 2]
    ok = (s >= s_min) & (np.abs(w - float(wand["w"])) <= w_fenster) & np.array([fotos[r] in K for r in ref])
    if ok.sum() == 0: return [], dict(u=u, z=z, w=w)
    u0, u1 = np.percentile(u[ok], [3, 97]); out = []
    for zb in np.arange(np.floor(z[ok].min()), z[ok].max() + 1e-9, z_band):
        for j in range(u_spalten):
            ua, ub = u0 + (u1 - u0) * j / u_spalten, u0 + (u1 - u0) * (j + 1) / u_spalten
            m = np.where(ok & (z >= zb) & (z < zb + z_band) & (u >= ua) & (u < ub))[0]
            if len(m) == 0: continue
            m = m[np.argsort(-s[m])][:8]; best = []
            for i in m:
                kr = K[fotos[ref[i]]]; uv, _ = projizieren(kr, P[i]); best.append((ecke_antwort(bilder(fotos[ref[i]]), uv[0] / 2), i))
            best.sort(reverse=True)
            out += [(int(i), fotos[ref[i]]) for e_, i in best[:je_feld] if e_ > 1.0]
    return out, dict(u=u, z=z, w=w)


def sicht(K, X, n, max_kams=40, min_cos=0.25):
    """Kameras, die X von vorn sehen (Blick gegen die Wandnormale, im Bild), naechste zuerst - Verdeckung prueft erst die NCC."""
    L = []
    for k, kam in K.items():
        C = np.array(kam["C"], float); v = X - C; dist = float(np.linalg.norm(v)); cosn = float(-(v[:2] @ n) / dist)
        if cosn < min_cos: continue
        uv, zc = projizieren(kam, X)
        if zc[0] <= 0 or not (0 <= uv[0, 0] < kam["W"] and 0 <= uv[0, 1] < kam["H"]): continue
        L.append((dist / max(cosn, 0.3), k))
    return [k for _, k in sorted(L)[:max_kams]]


def stl_w(stl, massstab, wand, us, z, w_aussen=4.0):
    """Gebaute Wand der STL: Strahl von w_aussen gegen -n bei (u, z) -> w des ersten Treffers je u (None ohne Treffer)."""
    n = np.array(wand["n"], float); o = np.array(wand["o"], float); d = np.array([-n[1], n[0]])
    O = np.array([[*(o + u * d + w_aussen * n), z] for u in us]); R = np.tile([-n[0], -n[1], 0.0], (len(us), 1))
    loc, ir, _ = stl.ray.intersects_location(O, R, multiple_hits=False); w = [None] * len(us)
    for p, i in zip(loc, ir): w[i] = float((p[:2] - o) @ n)
    return w


def seite_messen(fid, wand, daten, K, bilder, log=print):
    sp = os.path.join(daten, "ebenen", f"{fid}_wand", "sweep.npz")
    if not os.path.exists(sp): return dict(fehlt=f"kein Sweep {sp}")
    sw = np.load(sp); n = np.array(wand["n"], float); o = np.array(wand["o"], float); dd = np.array([-n[1], n[0]])
    cand, _ = kandidaten(sw, wand, K, bilder); P = sw["P"].astype(float); punkte = []; abgelehnt = 0
    log(f"{fid}: {len(cand)} Kandidaten aus dem Sweep")
    for i, ref in cand:
        X0 = P[i]; r = punkt_peilen(X0, ref, K, bilder, n, sicht(K, X0, n))
        if r is None or not r["ok"]: abgelehnt += 1; continue
        X = r["X"]; punkte.append(dict(u=round(float((X[:2] - o) @ dd), 3), z=round(float(X[2]), 3), w=round(float((X[:2] - o) @ n), 3), n_fotos=len(r["fotos"]),
                                       res_max_m=round(r["res_max"], 3), ref=ref, fotos=r["fotos"]))
    out = dict(kandidaten=len(cand), punkte_gueltig=len(punkte), abgelehnt=abgelehnt, punkte=punkte)
    if len(punkte) < 4: out["fehlt"] = f"nur {len(punkte)} Punkte mit >= {MIN_FOTOS} Fotos"; return out
    U, Z, W = (np.array([p[k] for p in punkte]) for k in ("u", "z", "w")); E = ebene_fit(U, Z, W)
    for p, f in zip(punkte, E["inlier"]): p["in_ebene"] = bool(f)
    out["ebene"] = dict(a=round(E["a"], 4), b_u=round(E["b"], 5), c_z=round(E["c"], 5), z_ref=round(E["z_ref"], 2), u_m=round(E["u_m"], 3), rms_m=round(E["rms"], 4),
                        punkte_in_ebene=E["n"], fotos_in_ebene=len({f for p in punkte if p["in_ebene"] for f in p["fotos"]}),
                        z_spanne=[round(float(Z[E["inlier"]].min()), 2), round(float(Z[E["inlier"]].max()), 2)], u_spanne=[round(float(U[E["inlier"]].min()), 2), round(float(U[E["inlier"]].max()), 2)])
    out["_E"] = E; out["_UZW"] = (U, Z, W)
    return out


def gebaut_mit_anzug(A, fid, w_gebaut, z):
    """Wandlage, die der Generator auf Hoehe z BAUT (13.12.2026 Planschritt E): lotrechte Massliste + Verschiebung der Wand aus tools/wand_anzug.py (gleiche
    Guard-Funktion wie bauteile.wand_anzug_anwenden); Seite ohne gueltigen Anzug = senkrecht w_gebaut."""
    return float(w_gebaut) + WA.dw(A, fid, z)


def urteil(d, unsich, tol=0.15):
    if d is None: return "unbekannt"
    return "gruen" if abs(d) <= tol else ("rot" if abs(d) > tol + (unsich or 0.0) else "gelb")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--daten", required=True); ap.add_argument("--massliste", default=""); ap.add_argument("--wandlage", default="")
    ap.add_argument("--stl", default=""); ap.add_argument("--stl_massstab", type=float, default=87.0); ap.add_argument("--aus", required=True); ap.add_argument("--seiten", default="")
    a = ap.parse_args(argv); t0 = time.time(); ebp = os.path.join(a.daten, "ebenen", "ebenen.json")
    if not os.path.exists(ebp): print("FEHLT Eingabe", ebp); return 2
    # Waende = Wandebenen der Kette (daten/ebenen/ebenen.json, art 'wand': Rahmen o/d/n); 'gebaut' = turm_massliste w (falls vorhanden), sonst ebenen w
    TM = json.load(open(a.massliste)) if a.massliste and os.path.exists(a.massliste) else {}
    gebaut = {w["fassade"]: float(w["w"]) for w in TM.get("waende", []) if w.get("w") is not None}
    ML = dict(waende=[dict(fassade=e["fassade"], o=e["o"], n=e["n"], w=gebaut.get(e["fassade"], float(e.get("w") or 0.0)), w_quelle="turm_massliste" if e["fassade"] in gebaut else "ebenen.json")
                      for e in json.load(open(ebp))["ebenen"] if e.get("art") == "wand"])
    WL = {w["fassade"]: w for w in (json.load(open(a.wandlage)).get("waende", []) if a.wandlage and os.path.exists(a.wandlage) else [])}
    K = kameras_laden(a.daten); bilder = Bilder(os.path.join(a.daten, "fotos")); stl = None
    aud_ = os.path.dirname(os.path.abspath(a.massliste)) if a.massliste else ""
    KANTEN = WA.kanten_laden(os.path.dirname(aud_)) if a.massliste and os.path.exists(os.path.join(aud_, "linien_auto.json")) else None
    LOT = WA.lot_laden(os.path.dirname(aud_)) if a.massliste else None        # Rahmenkippung (Lot-Tor) in m/m; Profile werden im Lotrahmen gewaehlt
    if a.stl and os.path.exists(a.stl):
        import trimesh
        stl = trimesh.load(a.stl, force="mesh"); stl.apply_scale(a.stl_massstab / 1000.0)
    seiten = [s for s in a.seiten.split(",") if s] or [w["fassade"] for w in ML["waende"]]
    out = dict(werkzeug="tools/wandebenen.py", zeit=time.strftime("%Y-%m-%d %H:%M:%S"), daten=a.daten, kameras=len(K), stl=a.stl or None,
               konstanten=dict(MIN_FOTOS=MIN_FOTOS, SUCH_M=SUCH_M, NCC_MIN=NCC_MIN, RES_M=RES_M, TOL_EBENE_M=TOL_EBENE_M, FLECK_PX=FLECK_PX), seiten={})
    for w in ML["waende"]:
        fid = w["fassade"]
        if fid not in seiten: continue
        r = seite_messen(fid, w, a.daten, K, bilder); E = r.pop("_E", None); UZW = r.pop("_UZW", None); r["kette_w_gebaut"] = float(w["w"]); r["kette_w_quelle"] = w.get("w_quelle")
        if E is not None:
            U, Z, W = UZW; um = E["u_m"]; hh = {}; an = (WL.get(fid) or {}).get("anzug") or {}
            # 13.12.2026 Wandprofil (wand-stufe-1213): Modellwahl je Seite; Fotokanten (linien_auto) laufen in der Kette NACH dieser Stufe -> hier meist None = Befund,
            # die baubare Wahl trifft wand_anzug.laden zur Bauzeit mit den Kanten (gleiche Funktion). Rahmenkippung des Lot-Tors nur als Bericht (Segmente senkrecht).
            k_ = float(np.dot(LOT["t"], np.asarray(w["n"], float)[:2])) if LOT else 0.0; z0_ = 0.5 * float((TM.get("wandkopf") or {}).get("z") or 0.0)
            r["profil"] = wandprofil([dict(p, w=float(p["w"]) - k_ * (float(p["z"]) - z0_)) for p in (r.get("punkte") or [])], KANTEN.get(fid, []) if KANTEN is not None else None)
            r["profil"]["rahmen"] = dict(k_m_je_m=round(k_, 6), z0=round(z0_, 2), quelle=(LOT or {}).get("quelle"), hinweis="Punkte vor der Modellwahl in den Lotrahmen gerechnet (w - k (z - z0))")
            pf = r["profil"]; print(f"{fid}: WANDPROFIL {pf.get('modell')} (Kanten {'ja' if pf['kanten_geprueft'] else 'nein'}): " + "; ".join(
                f"{k} BIC {c.get('bic')}" + ("" if c.get("ok") else f" ({c.get('grund')})") for k, c in pf["kandidaten"].items()), flush=True)
            A_ = dict(zk=float((TM.get("wandkopf") or {}).get("z") or 0.0), waende=WA.anzug_je_wand(dict(seiten={fid: r}), TM, KANTEN, LOT)) if TM.get("waende") else None
            ra_ = (A_ or {}).get("waende", {}).get(fid) or {}
            r["anzug_gebaut"] = dict(aktiv=bool(ra_.get("ok")), grund=ra_.get("grund"), c_z=ra_.get("c_z") if ra_.get("ok") else 0.0)
            if os.environ.get("RCPARK_WAND_ANZUG") == "aus": A_ = None; r["anzug_gebaut"] = dict(aktiv=False, grund="RCPARK_WAND_ANZUG=aus", c_z=0.0)
            pr_ok = (A_ or {}).get("waende", {}).get(fid) or {}
            for z in HOEHEN:
                we = float(lage_rahmen(pr_ok, z)) if pr_ok.get("modell") not in (None, "ebene") and pr_ok.get("a") is not None else ebene_w(E, um, z); jk = jackknife(U, Z, W, E, um, z); wa = (an["a"] + an["c_z"] * (z - an["z_ref"])) if "a" in an else None
                ws = None
                if stl is not None:
                    us_ = r["ebene"]["u_spanne"]; v = [x for x in stl_w(stl, a.stl_massstab, w, np.linspace(us_[0], us_[1], 41), z) if x is not None]   # ganze Wandbreite: Median nicht vom Uhr-/Fensterfeld bestimmt
                    ws = float(np.median(v)) if v else None
                beob = r["ebene"]["z_spanne"][0] - 1.0 <= z <= r["ebene"]["z_spanne"][1] + 1.0
                wg_ = gebaut_mit_anzug(A_, fid, float(w["w"]), z) if A_ else float(w["w"])
                hh[str(z)] = dict(w_ebene=round(we, 3), unsicherheit_jackknife=None if jk is None else round(jk, 3), w_gebaut_massliste=round(float(w["w"]), 3),
                                  w_gebaut_mit_anzug=round(wg_, 3), d_ebene_minus_gebaut_mit_anzug=round(we - wg_, 3),
                                  w_anzug_sweep=None if wa is None else round(wa, 3), w_stl_median=None if ws is None else round(ws, 3),
                                  d_ebene_minus_gebaut=round(we - float(w["w"]), 3), d_ebene_minus_stl=None if ws is None else round(we - ws, 3),
                                  beobachtet=beob, urteil=urteil(we - (ws if ws is not None else wg_), jk) if beob else "extrapoliert",
                                  urteil_gegen="STL" if ws is not None else ("Massliste + Anzug (wand_anzug)" if abs(wg_ - float(w["w"])) > 1e-9 else "Massliste senkrecht"))
            r["hoehen"] = hh
        out["seiten"][fid] = r
        e = r.get("ebene") or {}
        print(f"{fid}: {r.get('punkte_gueltig', 0)}/{r.get('kandidaten', 0)} Punkte, Ebene rms {e.get('rms_m')} m, {e.get('punkte_in_ebene')} Punkte / {e.get('fotos_in_ebene')} Fotos" + (f"  FEHLT {r['fehlt']}" if r.get("fehlt") else ""), flush=True)
        for z, h in (r.get("hoehen") or {}).items():
            print(f"   z{z:>3}: Ebene {h['w_ebene']:+.3f} +-{h['unsicherheit_jackknife']} | gebaut {h['w_gebaut_massliste']:+.3f} (mit Anzug {h['w_gebaut_mit_anzug']:+.3f}) | STL {h['w_stl_median']} | Anzug {h['w_anzug_sweep']} | {h['urteil']}", flush=True)
    out["laufzeit_s"] = round(time.time() - t0, 1)
    os.makedirs(os.path.dirname(os.path.abspath(a.aus)), exist_ok=True); json.dump(out, open(a.aus, "w"), indent=1, ensure_ascii=False)
    print("geschrieben", a.aus, f"{out['laufzeit_s']} s"); return 0


if __name__ == "__main__":
    sys.exit(main())
