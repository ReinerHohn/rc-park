#!/usr/bin/env python3
"""holz_tiefe.py - TIEFE (und Breite) der Galerie-Hoelzer AUS DEN FOTOS (25.11.2026, Befund Galerie-Kamera-Agent: Pfosten-/Raehm-/Knaggentiefe war nur ANNAHME
min(Breite, Konsolen-Quantil); Nutzerentscheid 24.11. "Alle Masse muessen aus Fotos kommen").
Verwandt: tools/ebenen_masse.py (Lage der Pfosten aus Fotokanten, ruft messen() auf), bauteile.holz_querschnitt (baut mit dem Ergebnis), L-KR28b (Rahmenfront
triangulieren), Figuren-R2 'Blickwinkelformel' (Figurtiefe aus Seitenansicht, archiv/LOGBUCH_FIGUREN_R2_2026-11-10.md).

PRINZIP (Silhouette aus vielen Blickwinkeln): ein senkrechtes Holz (Mitte uc/wc, Breite b entlang der Wand, Tiefe t senkrecht dazu) erscheint im Foto mit der
Sichtbreite b*cos(a) + t*sin(a) (a = waagrechter Blickwinkel zur Wandnormalen). Hier ohne Naeherung: jedes Foto wird auf die senkrechte Frontebene w = wf
ENTZERRT (Fotopixel je Ebenenpunkt, SfM-Kamera); die beiden aeusseren, ueber die Hoehe SENKRECHT DURCHGEHENDEN Kanten (Median der waagrechten Ableitung ueber alle
Zeilen - Gemaelde, Draehte, Schatten mitteln sich weg) sind die Silhouette. Projiziert man die vier Ecken (Kasten) bzw. den Umfang (Rund) des Querschnitts von der
Kamera aus auf die Ebene, muessen min/max die gemessenen Kanten treffen -> robuste Ausgleichung (soft_l1) ueber alle Fotos nach uc, wc, b, t; danach je Foto die
naechsten Kanten zur Vorhersage (Ausreisser = Nachbarkanten, Draht, Steinecke), zweite Ausgleichung, Streuung per Bootstrap ueber die Fotos.
Formfamilie (Kasten / Rund = gedrechselte Saeule) nach dem kleineren Restfehler. Die Tiefe ist nur bestimmt, wenn frontale UND schraege Fotos (|tan a| >= 0,5)
dabei sind (GUARD 'bestimmt'); sonst None + Fotoauftrag (Standort/Blickrichtung).
Waagrechte Hoelzer (Raehm): dasselbe mit z statt u (Unteransicht aus Kameras unter dem Holz, Blickwinkel in der Senkrechten).

Kameras: <ebene>/kam_zone.json (Rn, tn, f, cx, cy, params SIMPLE_RADIAL, W, H, C) des Ebenen-Sweeps; Fotos: <ebenen>/../fotos (Kantenstufe).
CPU, je Pfosten ~ 5-20 s (Bilder einlesen). Aufruf einzeln:
  holz_tiefe.py <ebenen-ordner> <vorbau-id> <u_pfosten,...> <z0> <z1> [--wf 1.25] [--fotos DIR]
"""
import os, sys, json, math, argparse
import numpy as np

ST = 0.005            # m: Abtastschritt der Entzerrung quer zum Holz
DZ = 0.01             # m: Abtastschritt laengs
GSD_MAX = 0.02        # m/px: groebere Fotos zaehlen nicht (0,2-m-Holz < 10 px)
TOL_MIN = 0.03        # m: Zuordnungstoleranz Kante <-> Vorhersage (mindestens)
TAN_SCHRAEG = 0.5     # |tan a| ab hier 'schraeg' (27 Grad)
TAN_FRONTAL = 0.3


def ebene_aus(e):
    """(o, d, n, ww, neigung) der Vorbau-Ebene aus ebenen.json."""
    return np.array(e["o"], float), np.array(e["d"], float), np.array(e["n"], float), float(e.get("w_wand", 0.0))


def welt(E, uu, wv, zz):
    o, d, n, ww = E
    return np.stack([o[0] + uu * d[0] + (wv + ww) * n[0], o[1] + uu * d[1] + (wv + ww) * n[1], np.broadcast_to(zz, np.shape(uu)).astype(float)], -1)


def proj(K, X):
    R = np.asarray(K["Rn"], float); t = np.asarray(K["tn"], float); Y = X @ R.T + t
    zc = np.maximum(Y[..., 2], 1e-6); x = Y[..., 0] / zc; y = Y[..., 1] / zc
    p = K.get("params") or []; k = float(p[3]) if len(p) > 3 else 0.0; f_ = 1 + k * (x * x + y * y)
    return float(K["f"]) * x * f_ + float(K["cx"]), float(K["f"]) * y * f_ + float(K["cy"]), Y[..., 2]


def kam_uw(E, K):
    o, d, n, ww = E; C = np.asarray(K["C"], float); return float((C[:2] - o) @ d), float((C[:2] - o) @ n - ww), float(C[2])


def streifen(K, bild, E, quer, laengs, wv, senkrecht=True):
    """Foto auf die Ebene w = wv entzerren. senkrecht: quer = u-Werte, laengs = z-Werte (Zeilen); sonst quer = z, laengs = u. -> (len(laengs), len(quer), 3) oder None."""
    import cv2
    if senkrecht: Q, L = np.meshgrid(quer, laengs); X = welt(E, Q, wv, L)
    else: Q, L = np.meshgrid(quer, laengs); X = welt(E, L, wv, Q)
    px, py, dep = proj(K, X); h, w = bild.shape[:2]; s_ = w / float(K.get("W") or w)
    px = px * s_; py = py * s_
    if (dep <= 0.3).any() or px.min() < 0 or py.min() < 0 or px.max() >= w - 1 or py.max() >= h - 1: return None
    return cv2.remap(bild, px.astype(np.float32), py.astype(np.float32), cv2.INTER_LINEAR).astype(float)


def kanten_profil(R, gsd):
    """Ueber die Laenge DURCHGEHENDE Kanten: Median (ueber die Zeilen) der Ableitung quer, je Farbkanal -> Staerke e(quer) und Rauschmass."""
    from scipy.ndimage import gaussian_filter1d
    Rs = gaussian_filter1d(R, max(1.0, 0.7 * gsd / ST), axis=1); g = np.median(np.diff(Rs, axis=1), axis=0)
    e = np.sqrt((g ** 2).sum(-1)) if g.ndim == 2 else np.abs(g)
    return e, float(np.median(e)) + 1e-6


def spitzen(e, rausch, rel=0.25):
    from scipy.signal import find_peaks
    pk, _ = find_peaks(e, height=max(3 * rausch, rel * float(e.max())), distance=max(2, int(0.02 / ST)))
    return pk


def projektion(p, form, cams, wv):
    """Silhouette eines Querschnitts (Mitte qc/wc, Mass b quer, t in der Tiefe) auf der Ebene w = wv von den Kameras cams (N, 2) = (quer, w) aus. -> (min, max)."""
    qc, wc, b, t = p
    if form == "kasten": cq = qc + np.array([-1, 1, 1, -1]) * b / 2; cw = wc + np.array([-1, -1, 1, 1]) * t / 2
    else: ph = np.linspace(0, 2 * np.pi, 72, endpoint=False); cq = qc + np.cos(ph) * b / 2; cw = wc + np.sin(ph) * t / 2
    Q = cams[:, 0:1]; W = cams[:, 1:2]; pr = cq[None] + (wv - cw[None]) * (Q - cq[None]) / (W - cw[None])
    return pr.min(1), pr.max(1)


def ausgleich(beob, form, start, wv, f_scale=0.015, grenzen=None):
    from scipy.optimize import least_squares
    cams = np.array([b_["cam"] for b_ in beob], float); L = np.array([b_["l"] for b_ in beob]); Rr = np.array([b_["r"] for b_ in beob])
    def res(p):
        l, r = projektion(p, form, cams, wv); return np.r_[l - L, r - Rr]
    lo, hi = grenzen
    s = least_squares(res, np.clip(start, np.array(lo) + 1e-4, np.array(hi) - 1e-4), loss="soft_l1", f_scale=f_scale, bounds=(lo, hi))
    rr = res(s.x).reshape(2, -1); return s.x, rr


def holz_messen(kams, bild_laden, E, q0, wv, laengs, senkrecht=True, halb=0.45, t_max=0.6, b_max=0.6, rel=0.25, n_boot=40, seed=0):
    """Querschnitt EINES Holzes aus allen Fotos. kams: {name: K}; bild_laden(name) -> BGR-Array oder None; E = ebene_aus(...); q0 = Lage quer (u bzw. z) aus den
    Fotokanten; wv = Frontebene; laengs = Abtastwerte laengs (z bzw. u). -> dict(b, t, uc, wc, form, n_fotos, sd_b, sd_t, bestimmt, ...)."""
    beob = []; nimm = []
    for nm, K in kams.items():
        uc_, wc_, zc_ = kam_uw(E, K); qcam = uc_ if senkrecht else zc_
        if wc_ < wv + 0.8: continue                                                  # Kamera muss VOR der Front stehen
        ta = (qcam - q0) / (wc_ - wv); mitte = 0.5 * (laengs[0] + laengs[-1])
        dist = math.sqrt((uc_ - (q0 if senkrecht else mitte)) ** 2 + (wc_ - wv) ** 2 + (zc_ - (mitte if senkrecht else q0)) ** 2); gsd = dist / float(K["f"])
        if gsd > GSD_MAX: continue
        nimm.append((nm, K, ta, gsd, qcam, wc_))
    for nm, K, ta, gsd, qcam, wc_ in nimm:
        bild = bild_laden(nm)
        if bild is None: continue
        lo = q0 - halb - max(0.0, -ta) * 0.45; hi = q0 + halb + max(0.0, ta) * 0.45
        quer = np.arange(lo, hi, ST); R = streifen(K, bild, E, quer, laengs, wv, senkrecht)
        if R is None: continue
        e, rs = kanten_profil(R, gsd); qq = 0.5 * (quer[1:] + quer[:-1])
        w_lo = q0 - 0.3 + min(0.0, ta) * 0.3; w_hi = q0 + 0.3 + max(0.0, ta) * 0.3; k = (qq >= w_lo) & (qq <= w_hi)
        if not k.any() or e[k].max() < 4 * rs: continue
        pk = spitzen(np.where(k, e, 0.0), rs, rel)
        if len(pk) < 2: continue
        beob.append(dict(name=nm, cam=[qcam, wc_], ta=ta, gsd=gsd, kand=qq[pk], st=e[pk] / rs, l=float(qq[pk[0]]), r=float(qq[pk[-1]])))
    if len(beob) < 4: return dict(bestimmt=False, n_fotos=len(beob), grund="weniger als 4 Fotos mit Silhouette")
    grenzen = ([q0 - 0.5, wv - 0.9, 0.03, 0.0], [q0 + 0.5, wv + 0.3, b_max, t_max]); erg = {}
    def zuordnen(p, form):
        cams = np.array([b_["cam"] for b_ in beob], float); l_, r_ = projektion(p, form, cams, wv); B = []
        for b_, lp, rp in zip(beob, l_, r_):
            tol = max(TOL_MIN, 2.5 * b_["gsd"]); il = np.argmin(np.abs(b_["kand"] - lp)); ir = np.argmin(np.abs(b_["kand"] - rp))
            if abs(b_["kand"][il] - lp) <= tol and abs(b_["kand"][ir] - rp) <= tol and ir > il: B.append(dict(b_, l=float(b_["kand"][il]), r=float(b_["kand"][ir])))
        return B
    for form in ("kasten", "rund"):
        # MEHRFACHSTART (Konsens): die Mehrheit der Fotos ist frontal - eine einzige Ausgleichung aus den aeussersten Kanten blieb bei der Steinecke hinter dem Endpfosten
        # an t ~ 0 haengen und verwarf die Schraegansichten. Je Starttiefe: Ausgleichung -> Kanten neu zuordnen (3 x); gewaehlt wird die Loesung mit den MEISTEN Fotos.
        best = None
        for t0 in (0.05, 0.12, 0.2, 0.3, 0.45):
            p, rr = ausgleich(beob, form, [q0, wv - max(0.05, t0 / 2), 0.15, t0], wv, grenzen=grenzen); B = beob
            for _ in range(3):
                B = zuordnen(p, form)
                if len(B) < 4: break
                p, rr = ausgleich(B, form, p, wv, f_scale=0.01, grenzen=grenzen)
            if len(B) >= 4:
                B = zuordnen(p, form); sc = (len(B), -float(np.median(np.abs(rr))))
                if len(B) >= 4 and (best is None or sc > best[0]): best = (sc, p, rr, B)
        if best is None: continue
        _, p, rr, B = best
        rng = np.random.default_rng(seed); BS = []
        for _ in range(n_boot):
            sel = rng.integers(0, len(B), len(B)); BS.append(ausgleich([B[i] for i in sel], form, p, wv, f_scale=0.01, grenzen=grenzen)[0])
        BS = np.array(BS); ta_ = np.array([b_["ta"] for b_ in B])
        erg[form] = dict(qc=round(float(p[0]), 3), wc=round(float(p[1]), 3), b=round(float(p[2]), 3), t=round(float(p[3]), 3), rest_median=round(float(np.median(np.abs(rr))), 4),
                         sd_b=round(float(BS[:, 2].std()), 3), sd_t=round(float(BS[:, 3].std()), 3), n_fotos=len(B), n_kandidaten=len(beob),
                         n_frontal=int((np.abs(ta_) <= TAN_FRONTAL).sum()), n_schraeg=int((np.abs(ta_) >= TAN_SCHRAEG).sum()),
                         tan_bereich=[round(float(ta_.min()), 2), round(float(ta_.max()), 2)], fotos=sorted(b_["name"] for b_ in B))
    if not erg: return dict(bestimmt=False, n_fotos=len(beob), grund="Ausgleichung ohne >= 4 zugeordnete Fotos")
    fam = min(erg, key=lambda f_: erg[f_]["rest_median"]); r_ = dict(erg[fam]); r_["form"] = fam if len(erg) == 1 or erg[fam]["rest_median"] < 0.85 * max(v_["rest_median"] for v_ in erg.values()) else fam + " (knapp)"
    r_["familien"] = {f_: {k_: v_[k_] for k_ in ("b", "t", "rest_median", "n_fotos")} for f_, v_ in erg.items()}
    # GUARD: Tiefe nur 'bestimmt', wenn frontal UND schraeg gesehen, Streuung klein, Restfehler klein, Wert im Holzbereich
    r_["bestimmt"] = bool(r_["n_fotos"] >= 4 and r_["n_frontal"] >= 1 and r_["n_schraeg"] >= 2 and r_["sd_t"] <= max(0.03, 0.25 * r_["t"]) and r_["rest_median"] <= 0.02
                          and 0.04 <= r_["t"] <= t_max - 0.01 and 0.04 <= r_["b"] <= b_max - 0.01)
    if not r_["bestimmt"]:
        r_["grund"] = "; ".join(x for x, c in (("keine frontale Ansicht", r_["n_frontal"] < 1), ("< 2 Schraegansichten |tan| >= 0,5", r_["n_schraeg"] < 2),
                                               ("Streuung Tiefe %.3f" % r_["sd_t"], r_["sd_t"] > max(0.03, 0.25 * r_["t"])), ("Restfehler %.3f" % r_["rest_median"], r_["rest_median"] > 0.02),
                                               ("Tiefe am Rand %.3f" % r_["t"], not 0.04 <= r_["t"] <= t_max - 0.01)) if c)
    return r_


def fotoauftrag(E, q0, wv, z_mitte, senkrecht=True):
    """Fehlende Ansicht: Standort 45 Grad schraeg (beide Seiten) in 6 m Abstand vor der Front, Blick auf das Holz."""
    o, d, n, ww = E; out = []
    for s_ in (-1, 1):
        u_ = q0 + s_ * 6.0 * math.sin(math.radians(45)) if senkrecht else q0; w_ = wv + 6.0 * math.cos(math.radians(45))
        X = welt(E, np.array(u_), w_, 1.6); out.append(dict(standort_xy=[round(float(X[0]), 2), round(float(X[1]), 2)], blick_auf_u=round(q0, 2), blick_auf_z=round(z_mitte, 2),
                                                          hinweis="45 Grad schraeg zur Wand (%s), Holz ganz im Bild, Hintergrund hell (Gemaelde)" % ("links" if s_ < 0 else "rechts")))
    return out


def lader(fotos_dir, cache=None):
    import cv2
    cache = {} if cache is None else cache
    def f(nm):
        if nm not in cache:
            pf = os.path.join(fotos_dir, nm); cache[nm] = cv2.imread(pf) if os.path.exists(pf) else None
        return cache[nm]
    return f


def seitlich_messen(kams, lade, E, u0, w0, laengs, b_front=None, tol_b=0.04):
    """GEGENPROBE QUER ZUR WAND: dieselbe Silhouettenmessung auf der Seitenebene u = u0 (senkrecht zur Wand, quer = Tiefe w) mit den Kameras links/rechts davon
    (Fotos, die quer zur Wand schauen). Dort ist die TIEFE das direkt gesehene Mass ('b' der Seitenebene) und die Breite das schraeg erschlossene ('t').
    Angenommen nur, wenn die Seitenmessung bestimmt ist UND ihre Breite die frontal gemessene trifft (+-tol_b) - sonst gehoeren die Kanten zu einem Nachbarteil
    (Steinecke, Raehm-Seitenstueck, Nachbarpfosten). -> Liste je Seite."""
    o, d, n, ww = E; out = []
    for s_ in (1, -1):
        E2 = (o + d * u0 + n * ww, n.copy(), s_ * d, 0.0)
        r_ = holz_messen(kams, lade, E2, w0, 0.12, laengs, senkrecht=True)
        ok_ = bool(r_.get("bestimmt")) and r_.get("n_frontal", 0) >= 2 and (b_front is None or abs(float(r_["t"]) - b_front) <= tol_b); gr_ = None
        hh_ = []
        if ok_:                                                                        # TAUSCHTEST: untere/obere Bandhaelfte getrennt, direkte Tiefe muss gleich bleiben
            hm_ = len(laengs) // 2; hh_ = [holz_messen(kams, lade, E2, w0, 0.12, lh_, senkrecht=True, n_boot=10).get("b") for lh_ in (laengs[:hm_], laengs[hm_:])]
            if None in hh_ or abs(hh_[0] - hh_[1]) > max(0.03, 0.25 * float(r_["b"])): ok_ = False; gr_ = "Tauschtest: direkte Tiefe der Bandhaelften %s weicht ab" % hh_
        elif r_.get("bestimmt"): gr_ = "Breite der Seitenmessung %s passt nicht zur frontalen %s (Nachbarkanten) oder < 2 Fotos quer" % (r_.get("t"), b_front)
        out.append(dict(seite="rechts" if s_ > 0 else "links", tiefe=r_.get("b"), breite=r_.get("t"), wc=r_.get("qc"), n_fotos=r_.get("n_fotos"), n_quer=r_.get("n_frontal"),
                        sd_tiefe=r_.get("sd_b"), rest_median=r_.get("rest_median"), form=r_.get("form"), bestimmt=r_.get("bestimmt"), angenommen=ok_, haelften_tiefe=hh_,
                        fotos_quer=sorted(f_ for f_ in r_.get("fotos") or [])[:12], grund=r_.get("grund") or gr_))
    return out


def pfosten_zusammen(fr, se):
    """Je Pfosten: Breite direkt aus der Frontmessung (frontale Fotos), Tiefe direkt aus der Seitenmessung (Fotos quer zur Wand), sonst die erschlossene Tiefe der
    Frontmessung (frontal + schraeg, Guard 'bestimmt'). -> dict(b, t, quelle_b, quelle_t, gemessen)."""
    sa = [s_ for s_ in se if s_.get("angenommen")]; b = t = None; qb = qt = None
    if fr.get("n_frontal", 0) >= 3 and fr.get("b") and fr.get("rest_median", 1) <= 0.02: b, qb = float(fr["b"]), "frontal (%d Fotos)" % fr["n_frontal"]
    elif sa: b, qb = float(np.median([s_["breite"] for s_ in sa])), "Seitenmessung schraeg"
    if sa and fr.get("bestimmt") and abs(float(np.median([s_["tiefe"] for s_ in sa])) - float(fr["t"])) > max(0.04, 0.3 * float(fr["t"])):
        return dict(b=None if b is None else round(b, 3), t=None, quelle_b=qb, quelle_t=None, gemessen=False,
                    grund="Tiefe quer zur Wand %.3f und frontal+schraeg %.3f uneinig" % (float(np.median([s_["tiefe"] for s_ in sa])), float(fr["t"])))
    if sa: t, qt = float(np.median([s_["tiefe"] for s_ in sa])), "quer zur Wand (%s, %s Fotos)" % ("/".join(s_["seite"] for s_ in sa), "/".join(str(s_["n_quer"]) for s_ in sa))
    elif fr.get("bestimmt"): t, qt = float(fr["t"]), "frontal+schraeg erschlossen (%d Fotos, tan %s..%s)" % (fr["n_fotos"], fr["tan_bereich"][0], fr["tan_bereich"][1])
    fm = (sa[0].get("form") if sa else fr.get("form")) or "?"
    return dict(b=None if b is None else round(b, 3), t=None if t is None else round(t, 3), quelle_b=qb, quelle_t=qt, form=fm, gemessen=b is not None and t is not None)


def messen(e, ebenen_dir, km, g, fotos_dir=None):
    """Kettenaufruf aus ebenen_masse: Pfosten (senkrecht, Band Holm-Oberkante .. Dach) und Raehm (waagrecht, unter dem Dach). -> Block 'holz_tiefe' oder None."""
    if os.environ.get("OHNE_HOLZ_TIEFE") == "1": return None
    kd = os.path.dirname(e["sweep"]); kj = os.path.join(kd, "kam_zone.json")
    if not os.path.exists(kj): return None
    fotos_dir = fotos_dir or os.path.join(os.path.dirname(os.path.abspath(ebenen_dir)), "fotos")
    if not os.path.isdir(fotos_dir): return None
    kams = json.load(open(kj)); E = ebene_aus(e); Kb = km.get("kasten") or {}; G = g.get("galerie") or {}
    ks = dict(kams)                                                                     # Kameras der Seitenebenen (quer zur Wand) fuer die Gegenprobe
    for sx in ("_li", "_re"):
        kx = os.path.join(os.path.dirname(kd), os.path.basename(kd) + sx, "kam_zone.json")
        if os.path.exists(kx):
            try: ks.update(json.load(open(kx)))
            except Exception: pass
    z_d = G.get("z_dach"); wv = float(km["ausladung"]); lade = lader(fotos_dir); out = dict(pfosten=[], quelle="tools/holz_tiefe.py: Silhouette auf der Frontebene aus allen Fotos (b*cos a + t*sin a) + Seitenebene quer zur Wand")
    if z_d and Kb and z_d - Kb["z_oben"] > 1.0:
        h_ = z_d - Kb["z_oben"]; laengs = np.arange(Kb["z_oben"] + 0.3 * h_, z_d - 0.3 * h_, DZ)            # Schaftmitte (Fuss-/Kopfbloecke, Ringe und Knaggen ausgespart)
        for p_ in km.get("pfosten") or []:
            r_ = holz_messen(kams, lade, E, float(p_["u"]), wv, laengs, senkrecht=True)
            r_["u"] = p_["u"]; r_["band_z"] = [round(float(laengs[0]), 2), round(float(laengs[-1]), 2)]
            # TAUSCHTEST (Erkenntnis 25.11. 'zirkulaere Messung'): untere und obere Bandhaelfte getrennt - die Tiefe darf nicht am gewaehlten Band haengen
            hm_ = len(laengs) // 2; r_["haelften_t"] = []
            for lh_ in (laengs[:hm_], laengs[hm_:]):
                rh_ = holz_messen(kams, lade, E, float(p_["u"]), wv, lh_, senkrecht=True, n_boot=10); r_["haelften_t"].append([rh_.get("b"), rh_.get("t"), rh_.get("form")])
            ht_ = [x_[1] for x_ in r_["haelften_t"] if x_[1] is not None]
            if r_.get("bestimmt") and (len(ht_) < 2 or abs(ht_[0] - ht_[1]) > max(0.04, 0.3 * float(r_["t"]))):
                r_["bestimmt"] = False; r_["grund"] = "Tauschtest: Tiefe der Bandhaelften %s weicht ab" % ht_
            bf_ = float(r_["b"]) if r_.get("n_frontal", 0) >= 3 and r_.get("b") else None
            r_["seitlich"] = seitlich_messen(ks, lade, E, float(r_.get("qc", p_["u"])), float(r_.get("wc", wv - 0.15)), laengs, b_front=bf_)
            r_["ergebnis"] = pfosten_zusammen(r_, r_["seitlich"])
            # BREITE UEBER DIE HOEHE (Nutzerbefund 25.11.: gedrechselte Saeule, Fuss-/Kopfblock deutlich breiter als der Schaft - ein Wert reicht nicht): frontale Breite je Band
            r_["breite_profil"] = []
            for nm_, z0_, z1_ in (("fuss", Kb["z_oben"] + 0.03, Kb["z_oben"] + 0.38), ("schaft", float(laengs[0]), float(laengs[-1])), ("kopf", z_d - 0.3, z_d + 0.05)):
                rb_ = r_ if nm_ == "schaft" else holz_messen(kams, lade, E, float(p_["u"]), wv, np.arange(z0_, z1_, DZ), senkrecht=True, n_boot=5)
                r_["breite_profil"].append(dict(band=nm_, z=[round(z0_, 2), round(z1_, 2)], breite=rb_.get("b"), n_frontal=rb_.get("n_frontal"), rest_median=rb_.get("rest_median")))
            if not r_["ergebnis"]["gemessen"]: r_["fotoauftrag"] = fotoauftrag(E, float(p_["u"]), wv, float(np.mean(laengs)))
            out["pfosten"].append(r_)
        if os.environ.get("OHNE_RAEHM_TIEFE") != "1":
            pu = sorted(float(p_["u"]) for p_ in km.get("pfosten") or [])
            if len(pu) >= 2:                                                           # Raehm zwischen den Pfosten (laengs u), Lage quer = z Unterkante Dach
                feld = max(zip(pu[:-1], pu[1:]), key=lambda x: x[1] - x[0]); laengs = np.arange(feld[0] + 0.4, feld[1] - 0.4, DZ)
                r_ = holz_messen(kams, lade, E, float(z_d) + 0.1, wv, laengs, senkrecht=False, halb=0.35)
                r_["z_mitte_start"] = round(float(z_d) + 0.1, 2); r_["feld_u"] = [round(feld[0], 2), round(feld[1], 2)]
                if not r_.get("bestimmt"): r_["fotoauftrag"] = fotoauftrag(E, 0.5 * sum(feld), wv, float(z_d), senkrecht=False)
                out["raehm"] = r_
    gut = [r_["ergebnis"] for r_ in out["pfosten"] if (r_.get("ergebnis") or {}).get("gemessen")]
    if gut:
        out["pfosten_b"] = round(float(np.median([r_["b"] for r_ in gut])), 3); out["pfosten_t"] = round(float(np.median([r_["t"] for r_ in gut])), 3)
        out["pfosten_b_bereich"] = [min(r_["b"] for r_ in gut), max(r_["b"] for r_ in gut)]; out["pfosten_t_bereich"] = [min(r_["t"] for r_ in gut), max(r_["t"] for r_ in gut)]
        out["pfosten_form"] = gut[0].get("form", "?"); out["pfosten_gemessen"] = len(gut)
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("ebenen"); ap.add_argument("vorbau"); ap.add_argument("u"); ap.add_argument("z0", type=float); ap.add_argument("z1", type=float)
    ap.add_argument("--wf", type=float, default=None); ap.add_argument("--fotos", default=""); ap.add_argument("--waagrecht", action="store_true"); a = ap.parse_args()
    EJ = {e["id"]: e for e in json.load(open(os.path.join(a.ebenen, "ebenen.json")))["ebenen"]}; e = EJ[a.vorbau]
    kams = json.load(open(os.path.join(os.path.dirname(e["sweep"]), "kam_zone.json"))); E = ebene_aus(e)
    lade = lader(a.fotos or os.path.join(os.path.dirname(os.path.abspath(a.ebenen)), "fotos")); wv = a.wf if a.wf is not None else float(e.get("w", 1.0)) - float(e.get("w_wand", 0.0))
    for q in (float(x) for x in a.u.split(",")):
        r_ = holz_messen(kams, lade, E, q, wv, np.arange(a.z0, a.z1, DZ), senkrecht=not a.waagrecht)
        print(json.dumps({k_: v_ for k_, v_ in r_.items() if k_ != "fotos"}, ensure_ascii=False))
    return 0


if __name__ == "__main__": sys.exit(main())


def seitenbild(kams, lade, E, uk, wq, zs, s_min=1.5, ta_max=1.0, gsd_max=0.015, auswahl=None):
    """Median-Graubild der Seitenebene u = uk (senkrecht zur Wand; quer = Tiefe w, laengs = z) aus allen Fotos, die quer zur Wand darauf schauen (beide Seiten).
    Nur was IN der Ebene liegt (Strebe unter der Konsole), steht in allen Fotos an derselben Stelle - Vorder-/Hintergrund verschmiert im Median. -> (Bild, Namen)."""
    import cv2
    o, d, n, ww = E; G = []; nm_ = []
    for s_ in (1, -1):
        E2 = (o + d * uk + n * ww, n.copy(), s_ * d, 0.0)
        for nm, K in sorted(kams.items()):
            C = np.asarray(K["C"], float); dc = float((C[:2] - o) @ d) - uk
            if s_ * dc < s_min: continue
            wc = float((C[:2] - o) @ n) - ww
            if abs((wc - 0.6) / (s_ * dc)) > ta_max: continue
            if math.sqrt(dc ** 2 + (wc - 0.6) ** 2 + (C[2] - zs.mean()) ** 2) / float(K["f"]) > gsd_max: continue
            if auswahl is not None and not auswahl(nm): continue
            b_ = lade(nm)
            if b_ is None: continue
            R = streifen(K, b_, E2, wq, zs, 0.0)
            if R is None: continue
            G.append(cv2.cvtColor(R.astype(np.uint8), cv2.COLOR_BGR2GRAY).astype(float)); nm_.append(nm)
    return (np.median(G, 0) if G else None), nm_


def strebe_linie(Gm, wq, zs, z_kopf, w_max, st=0.01):
    """Dunkler gerader Balken im Seitenbild (Strebe): Suche ueber Winkel (20-80 Grad), Lage (Gerade durch den Kopfpunkt unter der Konsole, w_k) und Dicke 2h;
    Wert = Mittel zweier Randstreifen minus Mittel im Balken (Kontrast). Enden = wo der Kontrast entlang der Achse unter die Haelfte faellt.
    -> dict(winkel_grad, w_kopf, z_kopf, w_fuss, z_fuss, dicke, kontrast) oder None."""
    from scipy.ndimage import map_coordinates
    def wert(W, Z):
        return map_coordinates(Gm, [(zs[0] - Z) / st, (W - wq[0]) / st], order=1, mode="nearest")
    best = None; tt = np.linspace(0.0, 1.0, 60)
    for th in np.radians(np.arange(20, 81, 1.0)):
        v = np.array([math.cos(th), math.sin(th)]); nr = np.array([-v[1], v[0]])
        for wk in np.arange(0.3, w_max + 0.01, 0.02):
            L = min((z_kopf - (zs[-1] + 0.1)) / v[1], (wk + 0.05) / v[0])            # bis zur Wand bzw. zum Bildrand
            if L < 0.4: continue
            P = np.array([wk, z_kopf])[None] - (tt * L)[:, None] * v[None]
            for h in (0.04, 0.06, 0.08):                                       # Lage/Winkel mit schmalem Kern; Dicke danach aus dem Querprofil
                inn = wert(*P.T); aus_ = 0.5 * (wert(*(P + (h + 0.04) * nr).T) + wert(*(P - (h + 0.04) * nr).T))
                ii = wert(*(P + 0.5 * h * nr).T) + wert(*(P - 0.5 * h * nr).T); k_ = aus_ - 0.5 * (inn + 0.5 * ii)
                sc = float(np.median(k_))
                if best is None or sc > best[0]: best = (sc, th, wk, h, L, k_)
    if best is None or best[0] < 12: return None
    sc, th, wk, h, L, k_ = best; ok = k_ >= 0.5 * sc; idx = np.flatnonzero(ok)
    t0, t1 = tt[idx[0]] * L, tt[idx[-1]] * L; v = np.array([math.cos(th), math.sin(th)])
    kopf = np.array([wk, z_kopf]) - t0 * v; fuss = np.array([wk, z_kopf]) - t1 * v; nr = np.array([-v[1], v[0]])
    # DICKE senkrecht zur Achse: Querprofil (Median laengs ueber das mittlere Achsdrittel), dunkles Band um die Achse bis zur halben Hoehe zwischen Kern und Umgebung
    off = np.arange(-0.3, 0.3001, st); ax = np.array([wk, z_kopf])[None] - (np.linspace(t0 + 0.33 * (t1 - t0), t0 + 0.67 * (t1 - t0), 25))[:, None] * v[None]
    prof = np.array([np.median(wert(*(ax + o_ * nr).T)) for o_ in off]); i0 = int(np.argmin(np.abs(off))); kern = float(prof[max(0, i0 - 2): i0 + 3].min()); bg = float(np.percentile(prof, 80))
    dk = None
    if bg - kern >= 10:
        th_ = 0.5 * (bg + kern); a_ = b_ = i0
        while a_ > 0 and prof[a_] < th_: a_ -= 1
        while b_ < len(prof) - 1 and prof[b_] < th_: b_ += 1
        if a_ > 0 and b_ < len(prof) - 1: dk = round(float(off[b_] - off[a_]), 3)
    return dict(winkel_grad=round(math.degrees(th), 1), w_kopf=round(float(kopf[0]), 2), z_kopf=round(float(kopf[1]), 2), w_fuss=round(float(fuss[0]), 2), z_fuss=round(float(fuss[1]), 2),
                dicke=dk, kontrast=round(sc, 1))


def streben_messen(kams, lade, E, lagen, z_konsole, aus):
    """STREBEN unter den Konsolen aus den Seitenbildern (je Konsole die Ebene durch ihre Mitte, Fotos quer zur Wand): Neigung, Fuss (Wand), Kopf, Dicke senkrecht zur
    Achse. TAUSCHTEST: gerade/ungerade Fotos getrennt, Winkel muss +-4 Grad, Fuss-z +-0,15 m gleich bleiben, sonst 'bestimmt' False. -> Liste je Konsole."""
    wq = np.arange(-0.3, aus + 0.35, 0.01); zs = np.arange(z_konsole + 0.4, z_konsole - 2.7, -0.01); out = []
    for a_, b_ in lagen:
        uk = 0.5 * (a_ + b_); Gm, nm_ = seitenbild(kams, lade, E, uk, wq, zs)
        if Gm is None or len(nm_) < 4: out.append(dict(u=round(uk, 2), bestimmt=False, n_fotos=len(nm_), grund="< 4 Fotos quer zur Wand")); continue
        r_ = strebe_linie(Gm, wq, zs, z_konsole, aus)
        if not r_: out.append(dict(u=round(uk, 2), bestimmt=False, n_fotos=len(nm_), grund="kein dunkler gerader Balken")); continue
        hl_ = []
        for par in (0, 1):
            sel = set(nm_[par::2]); Gh, nh = seitenbild(kams, lade, E, uk, wq, zs, auswahl=lambda x: x in sel)
            hl_.append(strebe_linie(Gh, wq, zs, z_konsole, aus) if Gh is not None and len(nh) >= 3 else None)
        ok = all(h_ is not None for h_ in hl_) and abs(hl_[0]["winkel_grad"] - hl_[1]["winkel_grad"]) <= 4 and abs(hl_[0]["z_fuss"] - hl_[1]["z_fuss"]) <= 0.15
        r_.update(u=round(uk, 2), n_fotos=len(nm_), bestimmt=bool(ok), haelften=[None if h_ is None else [h_["winkel_grad"], h_["z_fuss"]] for h_ in hl_])
        if not ok: r_["grund"] = "Tauschtest Fotohaelften uneinig %s" % r_["haelften"]
        out.append(r_)
    return out


def streben_aus_fotos(e, ebenen_dir, km, fotos_dir=None):
    """Kettenaufruf aus ebenen_masse: Streben je Konsole (Seitenbild) + Zusammenfassung (Median der bestimmten) fuer bauteile.vorbauten_aus_json. -> dict oder None."""
    if os.environ.get("OHNE_STREBEN_FOTO") == "1" or not (km.get("konsolen") or {}).get("lage"): return None
    kd = os.path.dirname(e["sweep"]); kj = os.path.join(kd, "kam_zone.json"); fotos_dir = fotos_dir or os.path.join(os.path.dirname(os.path.abspath(ebenen_dir)), "fotos")
    if not os.path.exists(kj) or not os.path.isdir(fotos_dir): return None
    kams = json.load(open(kj))
    for sx in ("_li", "_re"):
        kx = os.path.join(os.path.dirname(kd), os.path.basename(kd) + sx, "kam_zone.json")
        if os.path.exists(kx):
            try: kams.update(json.load(open(kx)))
            except Exception: pass
    L = streben_messen(kams, lader(fotos_dir), ebene_aus(e), km["konsolen"]["lage"], float(km["konsolen"]["z_unten"]), float(km["ausladung"]))
    gut = [r_ for r_ in L if r_.get("bestimmt")]; out = dict(je_konsole=L, quelle="tools/holz_tiefe.streben_messen: Median-Seitenbild quer zur Wand je Konsole")
    if len(gut) >= 2:
        dk = [float(r_["dicke"]) for r_ in gut if r_.get("dicke") and 0.08 <= float(r_["dicke"]) <= 0.4]
        out.update(winkel_grad=round(float(np.median([r_["winkel_grad"] for r_ in gut])), 1), z_fuss=round(float(np.median([r_["z_fuss"] for r_ in gut])), 2),
                   w_fuss=round(float(np.median([r_["w_fuss"] for r_ in gut])), 2), dicke=round(float(np.median(dk)), 3) if dk else None, bestimmt=len(gut),
                   winkel_bereich=[min(r_["winkel_grad"] for r_ in gut), max(r_["winkel_grad"] for r_ in gut)], z_fuss_bereich=[min(r_["z_fuss"] for r_ in gut), max(r_["z_fuss"] for r_ in gut)])
    return out
