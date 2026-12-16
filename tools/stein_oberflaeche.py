#!/usr/bin/env python3
"""stein_oberflaeche.py - Formfamilie STEINOBERFLAECHE ('Bosse') aus FOTOS: Woelbung je Stein per Mehrfoto-Parallaxe, Randlinie je Stein aus der
Fotofuge, Familien-Parameter je Wand (Planschritt P-S, 16.12.2026).

ANLASS (Maschinenbefund Variantenprobe 16.12., /media/oem/rcdaten/tmp/variantenprobe_1216/vergleich_w00.jpg): Foto zeigt Sandstein-Bossen mit
unregelmaessigen Kanten, die Kette gleichmaessige, abgeschraegte Rechteckquader. URSACHE (gemessen an relief/w00_misch_q.npz, Kette 161602):
  (1) quader_raster.bossen_kissen nahm die Woelbung aus dem FEINRELIEF (misch/mono = Netz der dichten Wolke bzw. Mono-Tiefe) -> Gestalt aus der Wolke,
      gegen die OBERSTE REGEL. w00: Woelbung Median 4,0 cm, Kissen p50 6,8 cm / p90 10,6 cm.
  (2) Kissenform = Abstandstransformation (x(2-x)) -> Walmdach mit Graten an den Diagonalen = 'abgeschraegter Rechteckquader'.
  (3) Steinumriss = Rechteck aus dem Schichtmodell (Lager-/Stossfuge je eine Gerade), die echte Fotofuge laeuft wellig.
MESSUNG (nur Fotos + SfM-Kameras, KEIN Netz):
  woelbung_parallaxe(...)  Je Stein: Verschiebung des Stein-KERNS gegen den Stein-RAND (innerer Randstreifen) in jedem entzerrten Einzelfoto gegen ein
                           Bezugsfoto (Lucas-Kanade, Teilpixel). Ein Punkt h vor der Wandebene erscheint im auf die Ebene entzerrten Foto um h * p
                           verschoben, p = Tangentialanteil der Blickrichtung / |Normalanteil| (aus der Kamera-Lage). Differenz Kern-Rand je Foto
                           = (h_kern - h_rand) * (p_i - p_bezug) -> robuste Schaetzung (gewichteter Median). Ebene/Homographiefehler fallen heraus
                           (Kern und Rand verschieben sich gemeinsam). Tor je Stein: >= WOELB_MIN_FOTOS Fotos, Blickspreizung >= WOELB_MIN_SPREIZ_GRAD.
  randlinie(...)           Steinumriss folgt dem Kamm der Mehrfoto-Fugenantwort (Wasserscheide im Band +-RAND_BAND_M um die Schichtmodell-Fuge).
                           Je Fugenabschnitt Versatzkurve (entlang geglaettet). Tor: Split-Half nach Blickseite, Versatzkurven r >= RAND_MIN_R.
  familie(...)             Parameter je Wand: woelbung_m (Median der gemessenen Steine), randunruhe_m (RMS Umrissabweichung), fugentiefe_m = None
                           (aus diesen Fotos nicht messbar: Fugengrund ohne Textur, Moertel heller als Stein -> ANNAHME Druckmass, Fotoauftrag Streiflicht).
BAU:
  kissen_glatt(...)        Kissen je Stein = weichgezeichnete Steinmaske (Gauss, sigma = KISSEN_SIGMA x Steinradius): flache Kuppe, runde Flanken, KEINE
                           Grate; Hoehe so, dass Kern minus Rand (gleiche Zonen wie die Messung) = gemessene Woelbung des Steins (ungemessen: Feldmedian).
ANNAHMEN: Kissen-Querschnitt (Gauss-Rampe) ist Vorlage, nur Kern-minus-Rand ist gemessen; keine Feinrauheit der Bosse (Albedo und Relief im Foto nicht
trennbar); Fugentiefe Druckmass. Alles nur numpy/scipy (Generator-Umgebung).
Probe: tools/py tools/stein_oberflaeche.py <relief.npz> <fassade_fein> --kameras <messprotokoll-Ordner> [--aus dir]
"""
import os, sys, json, glob, math, argparse, numpy as np
from scipy import ndimage as ndi

WOELB_MIN_FOTOS = 3            # Fotos je Stein (Bezug + >= 2 weitere), Auftrag P-S 'mindestens 3 einige'
WOELB_MIN_SPREIZ_GRAD = 20.0   # groesster Winkel zwischen zwei Blickrichtungen der genutzten Fotos (Auftrag P-S '20 Grad Spreizung')
WOELB_MIN_STEINE = 10          # so viele gemessene Steine braucht die Familie (wie BOSSEN_MIN_STEINE)
WOELB_MIN_M = 0.005            # Familien-Median unter 5 mm = eben (unter 1/2 Zelle des 1-cm-Wandbilds)
WOELB_MAX_M = 0.20             # Einzelwert darueber = Fehlmessung (Verdecker, falsche Zuordnung); Bossen am Schwabentor << 20 cm
WOELB_STEIN_MIN_R = 0.5       # Einzelstein-Woelbung nur, wenn linke und rechte Blickseite je Stein korrelieren (sonst Familienwert fuer alle)
RAND_BAND_M = 0.04             # Umriss darf um hoechstens 4 cm von der Schichtmodell-Fuge abweichen (Steinlage/-zahl bleibt)
RAND_MIN_R = 0.30              # Split-Half (Blickseiten) der Fugen-Versatzkurven, darunter Rauschen -> Schichtmodell-Linie bleibt
RAND_GLATT_M = 0.05            # Glaettung entlang der Fuge (Steintextur < 5 cm ist keine Fugenwelle)
KISSEN_SIGMA = 0.30            # Gauss-Breite der Kissenflanke als Anteil des Steinradius (ANNAHME Querschnitt, nur Kern-Rand gemessen)


def _rodrigues(r):
    r = np.asarray(r, float).ravel(); th = float(np.linalg.norm(r))
    if th < 1e-12: return np.eye(3)
    k = r / th; K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + math.sin(th) * K + (1 - math.cos(th)) * K @ K


def kamera_zentren(namen, ordner):
    """Kamerazentren (Modellrahmen) aus messprotokoll/K-<name>.json (standort_xyz, sonst -R^T t). ordner: Liste von messprotokoll-Ordnern."""
    out = {}
    for nm in namen:
        for d in ordner:
            p = os.path.join(d, f"K-{nm}.json")
            if not os.path.exists(p): continue
            try: k = json.load(open(p))["kamera"]
            except Exception: continue
            out[nm] = np.asarray(k["standort_xyz"], float) if "standort_xyz" in k else -_rodrigues(k["rvec"]).T @ np.asarray(k["t"], float); break
    return out


def blick_p(C, X, n, d):
    """p = (p_u, p_z): Verschiebung je Meter Vorsprung im auf die Ebene entzerrten Foto (u entlang d, z nach oben). n = Wandnormale (2D, nach aussen)."""
    v = np.asarray(X, float) - np.asarray(C, float); vn = float(v[:2] @ n)
    if vn >= -1e-6: return None                                          # Kamera hinter der Wand
    return np.array([float(v[:2] @ d) / -vn, float(v[2]) / -vn])


def _lk(ref, gy, gx, img, ok, s0, iters=8):
    """Translation s (Zeile, Spalte) mit img(x + s) ~ ref(x) auf Maske ok. Liefert (s, kleinster Eigenwert der Strukturmatrix je Pixel) oder (None, 0)."""
    A = np.array([[np.sum(gy[ok] ** 2), np.sum(gy[ok] * gx[ok])], [np.sum(gy[ok] * gx[ok]), np.sum(gx[ok] ** 2)]])
    ew = float(np.linalg.eigvalsh(A)[0]) / max(int(ok.sum()), 1)
    if ew <= 1e-6: return None, ew
    Ai = np.linalg.inv(A); s = np.array(s0, float)
    for _ in range(iters):
        w = ndi.shift(img, -s, order=1, mode="nearest"); e = (w - ref)[ok]
        ds = Ai @ np.array([np.sum(gy[ok] * e), np.sum(gx[ok] * e)]); s = s - ds
        if np.abs(ds).max() < 0.01: break
        if np.abs(s).max() > 12: return None, ew
    return s, ew


def woelbung_parallaxe(bilder, lab, c, p_je_foto, min_fotos=WOELB_MIN_FOTOS, min_spreiz=WOELB_MIN_SPREIZ_GRAD, blick=None, glatt=1.0):
    """bilder: Grauwert-Einzelbilder (H x W, 0 = nicht gesehen) im Wandbildraster (Zelle c m, Zeile nach unten = z faellt, Spalte = u steigt).
    lab: Steinnummern (0 = kein Stein). p_je_foto: Funktion (foto_index, stein_index) -> p (p_u, p_z) oder None. blick: Funktion (foto, stein) -> Einheits-
    Blickvektor (fuer die Spreizung) oder None. Liefert dict je Stein: h (m, Kern minus Rand, + = Kern steht vor), fotos, spreiz_grad, streu_m."""
    lab = np.asarray(lab, np.int32); n = int(lab.max()); erg = {}
    sl = ndi.find_objects(lab); H, W = lab.shape
    for k, s_ in enumerate(sl, start=1):
        if s_ is None: continue
        y0, y1 = max(s_[0].start - 4, 0), min(s_[0].stop + 4, H); x0, x1 = max(s_[1].start - 4, 0), min(s_[1].stop + 4, W)
        m = lab[y0:y1, x0:x1] == k
        if m.sum() < 60: continue
        dt = ndi.distance_transform_edt(np.pad(m, 1))[1:-1, 1:-1]; r = float(dt.max())
        if r < 4: continue
        kern = dt >= 0.5 * r; rand = m & (dt <= max(2.0, 0.3 * r))
        P = []                                                                 # (foto, normiertes Bild, p)
        for i, b in enumerate(bilder):
            g = np.asarray(b[y0:y1, x0:x1], np.float64); da = g > 0
            if da[m].mean() < 0.95: continue
            p = p_je_foto(i, k - 1)
            if p is None: continue
            g = ndi.gaussian_filter(np.where(da, g, np.median(g[da])), glatt); v = g[m]; sd = float(v.std())
            if sd < 1e-6: continue
            P.append((i, (g - v.mean()) / sd, np.asarray(p, float)))
        if len(P) < min_fotos: continue
        pm = np.median(np.array([q[2] for q in P]), axis=0)
        r_i = int(np.argmin([np.linalg.norm(q[2] - pm) for q in P])); ref = P[r_i][1]; pr = P[r_i][2]   # Bezug = Foto mit mittlerer Blickrichtung
        gy, gx = np.gradient(ref); dil = ndi.binary_dilation(m, iterations=2); g0 = ndi.gaussian_filter(ref, 2.0); gg0y, gg0x = np.gradient(g0)
        hs = []; ws = []; used = [P[r_i][0]]; seite = []
        for j, (fi, img, p) in enumerate(P):
            if j == r_i: continue
            D = (p - pr) / c                                                   # Pixel je Meter Vorsprung (u-Spalte, z-Zeile mit Vorzeichen unten)
            Dpx = np.array([-D[1], D[0]])                                      # (Zeile, Spalte): z nach oben = Zeile nach unten
            nD = float(Dpx @ Dpx)
            if nD < (0.05 / c) ** 2: continue                                  # weniger als 5 cm Verschiebung je Meter: keine Basis
            s_all, _ = _lk(g0, gg0y, gg0x, ndi.gaussian_filter(img, 2.0), dil, (0.0, 0.0))
            if s_all is None: continue
            sk, ek = _lk(ref, gy, gx, img, kern, s_all); sr, er = _lk(ref, gy, gx, img, rand, s_all)
            if sk is None or sr is None: continue
            hd = float((sk - sr) @ Dpx) / nD                                   # Projektion der Differenzverschiebung auf die Parallaxenrichtung
            hs.append(hd); ws.append(nD); used.append(fi); seite.append(D[0] < 0)
        if len(used) < min_fotos: continue
        hs = np.array(hs); ws = np.array(ws); hm = _wmed(hs, ws)
        sl_ = np.array(seite, bool)                                            # Split-Half je Stein NACH BLICKSEITE (links/rechts vom Bezug): unabhaengige Geometrie
        ha = _wmed(hs[sl_], ws[sl_]) if sl_.sum() >= 2 else None; hb = _wmed(hs[~sl_], ws[~sl_]) if (~sl_).sum() >= 2 else None
        streu = float(1.4826 * np.median(np.abs(hs - hm))) if len(hs) > 1 else float("nan")
        spr = 0.0
        if blick is not None:
            V = [blick(fi, k - 1) for fi in used]; V = np.array([v for v in V if v is not None])
            if len(V) >= 2: spr = float(np.degrees(np.arccos(np.clip((V @ V.T).min(), -1, 1))))
        erg[k] = dict(h=hm, h_a=ha, h_b=hb, fotos=len(used), spreiz_grad=round(spr, 1), streu_m=round(streu, 4) if np.isfinite(streu) else None, r_px=round(r, 1))
    return erg


def _wmed(x, w):
    o = np.argsort(x); cw = np.cumsum(w[o]); return float(x[o][np.searchsorted(cw, 0.5 * cw[-1])])


def gueltige_woelbung(erg, min_fotos=WOELB_MIN_FOTOS, min_spreiz=WOELB_MIN_SPREIZ_GRAD):
    """Steine, deren Messung das Tor besteht (Fotos, Spreizung, Betrag < WOELB_MAX_M). -> {stein: h}"""
    return {k: v["h"] for k, v in erg.items() if v["fotos"] >= min_fotos and v["spreiz_grad"] >= min_spreiz and abs(v["h"]) < WOELB_MAX_M}


def _fugen_versatz(lab, a_s, bp, glatt_px):
    """Waagerechte 1-Zellen-Fugenlinien (lab 0 zwischen zwei verschiedenen Steinen oben/unten). Je Spalte Kamm der geglaetteten Antwort a_s im Band +-bp,
    Versatzkurve je Fugenabschnitt geglaettet (Median 5, Gauss glatt_px). -> Liste (zeile, spalten, versatz_float)"""
    H, W = lab.shape; obn = np.zeros_like(lab); unt = np.zeros_like(lab); obn[1:] = lab[:-1]; unt[:-1] = lab[1:]
    j_ = (lab == 0) & (obn > 0) & (unt > 0) & (obn != unt)
    seg, ns = ndi.label(j_, structure=np.array([[0, 0, 0], [1, 1, 1], [0, 0, 0]])); out = []
    for k, s_ in enumerate(ndi.find_objects(seg), start=1):
        if s_ is None: continue
        i = s_[0].start; js = np.arange(s_[1].start, s_[1].stop); js = js[seg[i, js] == k]
        if len(js) < 5 or i - bp < 0 or i + bp >= H: continue
        prof = a_s[i - bp:i + bp + 1][:, js]                                # (2bp+1) x n
        o = np.argmax(prof, axis=0).astype(float) - bp
        kon = prof.max(0) - np.median(prof, 0); o[kon <= 0.2] = 0.0         # kein deutlicher Kamm: Linie bleibt
        o = ndi.gaussian_filter1d(ndi.median_filter(o, 5, mode="nearest"), glatt_px, mode="nearest")
        out.append((i, js, o))
    return out


def _versatz_anwenden(L, lab, segs):
    for i, js, o in segs:
        for j, v in zip(js, np.round(o).astype(int)):
            if v == 0: continue
            ob, un = lab[i - 1, j], lab[i + 1, j]
            if v > 0:
                if np.all(lab[i + 1:i + v + 1, j] == un): L[i:i + v, j] = ob; L[i + v, j] = 0
            else:
                if np.all(lab[i + v:i, j] == ob): L[i + v + 1:i + 1, j] = un; L[i + v, j] = 0
    return L


def randlinie(antworten, lab, c, vz=1.0, band=RAND_BAND_M, stein=None, glatt=RAND_GLATT_M):
    """antworten: (ant_alle, ant_haelfte_a, ant_haelfte_b) Fugenantworten (quader_raster.fugen_antwort; + = Fuge bei vz = +1). lab: Schichtmodell-Steine
    (Fugenlinien = 1 Zelle 0). Je Fugenabschnitt (Lager- und Stossfuge) folgt die Linie dem Kamm der Fotofuge (+-band, entlang der Fuge geglaettet), wenn
    die beiden Fotohaelften (Blickseiten) dieselbe Versatzkurve zeigen (r >= RAND_MIN_R). Steinzahl und -lage bleiben. -> (lab_neu oder None, info)"""
    lab = np.asarray(lab, np.int32); bp = max(1, int(round(band / c))); gp = max(1.0, glatt / c)
    if lab.max() == 0: return None, dict(grund="keine Steine")
    def kurven(a, lab_):
        a = vz * np.asarray(a, np.float64)
        h = _fugen_versatz(lab_, ndi.gaussian_filter(a, (0.7, gp)), bp, gp)               # Lagerfugen (waagerecht)
        v = _fugen_versatz(lab_.T, ndi.gaussian_filter(a, (gp, 0.7)).T, bp, gp)            # Stossfugen (senkrecht, transponiert)
        return h, v
    h0, v0 = kurven(antworten[0], lab); info = dict(band_m=band, glatt_m=glatt, fugenabschnitte=len(h0) + len(v0))
    o_all = np.concatenate([o for _, _, o in h0 + v0]) if h0 + v0 else np.zeros(0)
    if not len(o_all): info["grund"] = "keine Fugenabschnitte"; return None, info
    wel = np.concatenate([o - o.mean() for _, _, o in h0 + v0])
    info["randunruhe_m"] = round(float(np.sqrt(np.mean(wel ** 2))) * c, 4); info["lageversatz_rms_m"] = round(float(np.sqrt(np.mean(np.array([o.mean() for _, _, o in h0 + v0]) ** 2))) * c, 4)
    if antworten[1] is None or antworten[2] is None: info["grund"] = "keine zwei Fotohaelften (< 6 Fotos)"; return None, info
    ha, va = kurven(antworten[1], lab); hb, vb = kurven(antworten[2], lab)
    A = np.concatenate([o for _, _, o in ha + va]); B = np.concatenate([o for _, _, o in hb + vb])
    r = float(np.corrcoef(A, B)[0, 1]) if len(A) == len(B) and A.std() > 0 and B.std() > 0 else 0.0
    Aw = np.concatenate([o - o.mean() for _, _, o in ha + va]); Bw = np.concatenate([o - o.mean() for _, _, o in hb + vb])
    rw = float(np.corrcoef(Aw, Bw)[0, 1]) if len(Aw) == len(Bw) and Aw.std() > 0 and Bw.std() > 0 else 0.0
    info["split_half_r"] = round(r, 3); info["split_half_r_welle"] = round(rw, 3)
    if r < RAND_MIN_R: info["grund"] = f"Blickseiten uneinig (r {r:.2f} < {RAND_MIN_R}) - Schichtmodell-Linie bleibt"; return None, info
    L = _versatz_anwenden(lab.copy(), lab, h0); L = _versatz_anwenden(L.T.copy(), L.T.copy(), v0).T.copy()
    info["umriss_geaendert_anteil"] = round(float((L != lab)[lab > 0].mean()), 4)
    if len(np.setdiff1d(np.unique(lab[lab > 0]), np.unique(L[L > 0]))): info["grund"] = "Stein verloren"; return None, info
    info["gebaut"] = True
    return L, info


def _rand(lab):
    r = np.zeros(lab.shape, bool)
    r[:-1, :] |= lab[:-1, :] != lab[1:, :]; r[1:, :] |= lab[:-1, :] != lab[1:, :]; r[:, :-1] |= lab[:, :-1] != lab[:, 1:]; r[:, 1:] |= lab[:, :-1] != lab[:, 1:]
    return r & (lab > 0)


def familie(h_gueltig, rand_info=None):
    """Familien-Parameter je Wand aus den Messungen (nie Handwert). -> dict"""
    w = np.array(list(h_gueltig.values()), float); f = dict(steine_gemessen=int(len(w)))
    if rand_info: f.update(randunruhe_m=rand_info.get("randunruhe_m") if rand_info.get("gebaut") else None, rand_r=rand_info.get("split_half_r"))
    f["fugentiefe_m"] = None; f["fugentiefe_quelle"] = "ANNAHME Druckmass (Fugengrund ohne Textur, Moertel heller als Stein: aus diesen Fotos nicht messbar) - Fotoauftrag Streiflicht"
    if len(w) < WOELB_MIN_STEINE: f["grund"] = f"nur {len(w)} Steine gemessen (< {WOELB_MIN_STEINE}) - eben, Fotoauftrag"; return f
    med = float(np.median(w)); se = float(1.2533 * 1.4826 * np.median(np.abs(w - med)) / math.sqrt(len(w)))
    f.update(woelbung_m=round(med, 4), woelbung_se_m=round(se, 4), anteil_gewoelbt=round(float(np.mean(w > 0)), 2), woelbung_p10_p90_m=[round(float(x), 4) for x in np.percentile(w, [10, 90])])
    if med < max(WOELB_MIN_M, 2 * se): f["grund"] = f"Woelbung {med*100:.1f} cm nicht von 0 unterscheidbar (>= {WOELB_MIN_M*100:.1f} cm und 2 SE) - eben"; return f
    f["bossen"] = True
    return f


def kissen_glatt(lab, px, h_je_stein, h_familie, sigma_anteil=KISSEN_SIGMA):
    """Kissen-Hoehenbild (m, mittelwerttreu je Stein): Gauss-weiche Kuppe ohne Grate, Kern minus Rand = h des Steins (ungemessen/negativ: h_familie; geklemmt auf p90)."""
    lab = np.asarray(lab, np.int32); out = np.zeros(lab.shape, np.float64); werte = np.array([v for v in h_je_stein.values() if v > 0]) if h_je_stein else np.zeros(0)
    obergrenze = float(np.percentile(werte, 90)) if len(werte) >= 5 else h_familie
    for k, s_ in enumerate(ndi.find_objects(lab), start=1):
        if s_ is None: continue
        y0, y1 = max(s_[0].start - 2, 0), s_[0].stop + 2; x0, x1 = max(s_[1].start - 2, 0), s_[1].stop + 2
        m = lab[y0:y1, x0:x1] == k
        dt = ndi.distance_transform_edt(np.pad(m, 1))[1:-1, 1:-1]; r = float(dt.max())
        if r < 1.5: continue
        f = ndi.gaussian_filter(m.astype(np.float64), max(0.7, sigma_anteil * r))
        kern = dt >= 0.5 * r; rand = m & (dt <= max(1.5, 0.3 * r))
        if not kern.any() or not rand.any(): continue
        dk = float(f[kern].mean() - f[rand].mean())
        if dk <= 1e-3: continue
        h = h_je_stein.get(k) if h_je_stein else None
        h = h_familie if (h is None or h <= 0) else min(h, obergrenze)
        a = h / dk; sub = out[y0:y1, x0:x1]; sub[m] = a * (f[m] - f[m].mean())
    return out


def _kamera_ordner_auto(ffn):
    """messprotokoll-Ordner des Objekts, fuer das das Wandbild gerechnet wurde (fassaden.json 'objekt', relativ zum Repo dieses Werkzeugs)."""
    try: ob = json.load(open(os.path.join(ffn, "fassaden.json"))).get("objekt")
    except Exception: return []
    if not ob: return []
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); p = ob if os.path.isabs(ob) else os.path.join(root, ob)
    return [os.path.join(os.path.dirname(p), "messprotokoll")]


def fotohaelften(namen, ffn, F, X, kamera_ordner=None):
    """Zwei disjunkte Fotohaelften NACH BLICKSEITE (p_u am Punkt X unter/ueber dem Median) fuer Split-Half-Tore - Serienfotos derselben Stelle landen
    in derselben Haelfte (gerade/ungerade Nummern waeren fast dieselben Bilder: Messung 16.12. w00 Woelbung r 0,84 gerade/ungerade, -0,04 links/rechts).
    Ohne Kameras: None."""
    C = kamera_zentren(namen, list(kamera_ordner or []) + _kamera_ordner_auto(ffn))
    n = np.asarray(F["n"], float); n = n / np.linalg.norm(n); d = np.asarray(F["d"], float)
    pu = {i: blick_p(C[nm], X, n, d) for i, nm in enumerate(namen) if nm in C}; pu = {i: p[0] for i, p in pu.items() if p is not None}
    if len(pu) < 6: return None
    med = float(np.median(list(pu.values()))); a = {i for i, v in pu.items() if v < med}; b = {i for i, v in pu.items() if v >= med}
    return [a, b] if min(len(a), len(b)) >= 3 else None


def wand_messen(bilder, namen, lab_f, ants, stein, c, F, R, i0, j0, ffn, vz=1.0, kamera_ordner=None):
    """Alles fuer eine Wand im Wandbildraster (Ausschnitt ab Zeile i0/Spalte j0 des Rasters R der Fassade F). -> (lab_neu, {stein: h}, info)"""
    info = dict(an=True, quelle="stein_oberflaeche.py: Randlinie = Fotofugenkamm (Split-Half), Woelbung = Mehrfoto-Parallaxe Kern gegen Rand")
    L, ri = randlinie(ants, lab_f, c, vz=vz, stein=stein); info["randlinie"] = ri
    if L is not None: lab_f = L
    ordner = list(kamera_ordner or []) + _kamera_ordner_auto(ffn); C = kamera_zentren(namen, ordner); info["kameras"] = [len(C), len(namen)]
    if len(C) < WOELB_MIN_FOTOS:
        info["familie"] = familie({}, ri); info["familie"]["grund"] = f"nur {len(C)} Kameras gefunden (K-Dateien in {ordner}) - eben, keine Woelbung"; return lab_f, {}, info
    o = np.asarray(F["o"], float); d = np.asarray(F["d"], float); n = np.asarray(F["n"], float); n = n / np.linalg.norm(n)
    ids = np.arange(1, int(lab_f.max()) + 1); cm = ndi.center_of_mass(np.ones(lab_f.shape), lab_f, ids) if len(ids) else []
    X = []
    for ci, cj in cm:
        if not np.isfinite(ci): X.append(None); continue
        uf = float(R["u0"]) + (j0 + cj + 0.5) * c; zf = float(R["z1"]) - (i0 + ci + 0.5) * c; X.append(np.r_[o + uf * d, zf])
    Cl = [C.get(nm) for nm in namen]
    def pj(i, k): return None if Cl[i] is None or X[k] is None else blick_p(Cl[i], X[k], n, d)
    def bl(i, k):
        if Cl[i] is None or X[k] is None: return None
        v = X[k] - Cl[i]; return v / np.linalg.norm(v)
    erg = woelbung_parallaxe(bilder, lab_f, c, pj, blick=bl); hg = gueltige_woelbung(erg); h_bau = {}
    info["woelbung_messung"] = dict(steine=len(ids), gemessen=len(erg), tor_bestanden=len(hg),
                                    fotos_median=float(np.median([v["fotos"] for v in erg.values()])) if erg else 0,
                                    spreiz_median_grad=float(np.median([v["spreiz_grad"] for v in erg.values()])) if erg else 0,
                                    streu_median_m=float(np.nanmedian([v["streu_m"] if v["streu_m"] is not None else np.nan for v in erg.values()])) if erg else None)
    ab = np.array([(v["h_a"], v["h_b"]) for k, v in erg.items() if k in hg and v["h_a"] is not None and v["h_b"] is not None])
    r_ = float(np.corrcoef(ab[:, 0], ab[:, 1])[0, 1]) if len(ab) >= 10 else float("nan")
    if len(ab) >= 10: info["woelbung_messung"]["split_half_r"] = round(r_, 3); info["woelbung_messung"]["split_half_median_m"] = [round(float(x), 4) for x in np.median(ab, 0)]
    info["familie"] = familie(hg, ri)
    if np.isfinite(r_) and r_ >= WOELB_STEIN_MIN_R: h_bau = hg; info["familie"]["je_stein"] = True
    else: info["familie"]["je_stein"] = False; info["familie"]["je_stein_grund"] = f"Einzelstein nicht reproduzierbar (links/rechts r {r_:.2f} < {WOELB_STEIN_MIN_R}) - jeder Stein bekommt den Familienwert"
    if info["familie"].get("bossen") and len(ab) >= 10:                  # Familie muss von beiden Blickseiten getragen werden
        ma, mb = np.median(ab, 0)
        if min(ma, mb) < WOELB_MIN_M or abs(ma - mb) > 0.5 * max(ma, mb):
            info["familie"]["bossen"] = False; info["familie"]["grund"] = f"Blickseiten uneinig (links {ma*100:.1f} / rechts {mb*100:.1f} cm) - eben"
    return lab_f, h_bau, info


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("relief"); ap.add_argument("fein"); ap.add_argument("--kameras", action="append", default=[])
    ap.add_argument("--aus"); a = ap.parse_args()
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import quader_raster as QR
    nd_ = QR.netz_datei(a.relief) if QR.stein_netz_an(a.relief) else None    # 16.12.2026 RCPARK_STEIN_NETZ wie quader_datei
    Z = dict(np.load(a.relief)); h, info = QR.quader_auf_relief(Z, a.fein, kamera_ordner=a.kameras, netz=nd_ if nd_ and os.path.exists(nd_) else None,
                                                   rauh=QR.stein_rauh_an(a.relief))
    lab = info.pop("lab", None); print(json.dumps(info.get("steinoberflaeche"), ensure_ascii=False, indent=1), json.dumps(info.get("relief_bossen"), ensure_ascii=False), json.dumps(info.get("relief_stein_netz"), ensure_ascii=False), json.dumps(info.get("relief_stein_rauh"), ensure_ascii=False))
    if a.aus and h is not None:
        os.makedirs(a.aus, exist_ok=True); b_ = os.path.join(a.aus, os.path.basename(a.relief)[:-4]) + ("_alt" if os.environ.get("STEIN_OBERFLAECHE_ALT") == "1" else "") + ("_netz" if nd_ else "") + ("_rauh" if QR.stein_rauh_an(a.relief) else ""); np.save(b_ + "_so.npy", h); np.save(b_ + "_so_lab.npy", lab)
        json.dump(info, open(b_ + "_so.json", "w"), indent=1, ensure_ascii=False, default=str)
    return 0


if __name__ == "__main__":
    sys.exit(main())
