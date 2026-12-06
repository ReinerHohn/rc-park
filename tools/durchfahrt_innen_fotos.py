#!/usr/bin/env python3
"""durchfahrt_innen_fotos.py - INNENFORM einer Tordurchfahrt aus FOTOS, die hineinsehen (30.11.2026, Blindpruefung Befund 15: Durchfahrt als Tonnengewoelbe
gebaut, Fotos 113451/113459 zeigen hinter dem Spitzbogen eine FLACHE Decke mit Holzbalken; der Oeffnungsbaustein zog die Bogenform ungemessen durch die ganze
Wanddicke - stille ANNAHME. V3 hat denselben Fehler).

OBERSTE REGEL: Gestalt nur aus Fotokanten. Die Wolken-Innenform (durchfahrt_pruefen.innen_querschnitt) ist nur Gegenprobe; hier misst ein waagrechter
Ebenen-Sweep ueber die Fotos, die von einer Stirn in den Torweg schauen:
  1. KAMERAS HINEIN: Kamera vor der Stirn oder im Torweg (u innerhalb der lichten Breite + RAND), Blick in die Wand (Blick . n < -BLICK_MIN).
  2. KAMERA-PRUEFUNG (Prueferhinweis "Kameras im Tor passen schlechter"): je Kamera Median-NCC gegen die Referenzflecken an z* (sichere Pixel) - eine
     verschobene Kamera stimmt nirgends ueberein; NCC < KAMERA_NCC_MIN -> raus, Sweep ohne sie wiederholt (Beleg je Kamera). Nur zur Info: Abstand der projizierten
     Stirnbogenlinie zur naechsten Fotokante (px; aus dem Torweg ist die Linie meist nicht im Bild).
  3. DECKEN-SWEEP aus REFERENZ-Fotos (bis MAX_REF, gierig verschiedene Standorte): je Referenzpixel (Raster SCHRITT_PX, Fleck 5x5 / 2 px, Streuung >= TEX_MIN nach
     CLAHE) und waagrechter Ebene z (Kaempfer .. Scheitel + UEBER_M, Schritt DZ_M): Nachbarstrahlen auf die Ebene -> in die anderen Fotos (verdeckt durch die
     Stirnwand = Strahl schneidet die Fassadenebene ueber der Bogenlinie -> nicht gesehen), Kosten = 1 - NCC, Mittel ueber >= MIN_FOTOS - 1 andere Fotos.
     z* = Minimum (sicher: < SICHER x Median, nicht am Suchrand); Punkt auf z* -> Zelle ZELLE_M (u quer x w Tiefe ab o), Zelle = Median ihrer Treffer (>= 2).
     (Erste Fassung mit Fleck in Weltgroesse je Zelle lief an die Suchobergrenze: ein kleiner werdender Fleck stimmt in allen Fotos 'zufaellig' ueberein.)
  4. FORM: Zelle 'bogenhaft' (|z* - Bogenlinie(a)| <= TOL_M) oder 'ueber dem Bogen' (z* > Bogenlinie(a) + TOL_M). Je Tiefenzeile Mehrheit der sicheren Zellen.
     Flache Decke belegt, wenn die Zeilen 'ueber dem Bogen' ab einer Tiefe ueberwiegen: decke = Median z* dieser Zellen, stirn_vorn = erste solche Zeile.
     Durchgehend 'bogenhaft' = Gewoelbe gemessen (Prisma ist dann richtig, mit gestalt_quelle). Weniger als MIN_FOTOS gute Kameras oder zu wenig sichere Zellen
     -> KEINE Messung: x['innen_foto'] = {ok False, grund, fotoauftrag} - der Generator baut dann die ANNAHME und meldet sie ROT (gestalt_quelle.veto).
-> x['innen'] = {decke, u_links, u_rechts, stirn_vorn, stirn_hinten, dicke, gestalt_quelle} (u_links/u_rechts = Stirnkante, ANNAHME im Beleg; stirn_hinten aus der
   Messung der Gegenseite, sonst = stirn_vorn als ANNAHME) und x['innen_foto'] (Beleg je Kamera/Zeile), Bild <aus>/durchfahrt_innen_<fid>.png.

Aufruf: tools/py tools/durchfahrt_innen_fotos.py <objektordner> <oeffnungen_auto.json> --fotos_dir <fotos> [--aus <bildordner>] [--nur f00]
rc: 0 = mindestens eine Durchfahrt gemessen, 3 = keine gemessen (ROT + Fotoauftrag im JSON), 1 = Absturz.
Verwandt: tools/durchfahrt_pruefen.py (Wolke: Torweg ja/nein + Wolken-Innenform als Gegenprobe), bauteile.oeffnungen_aus_json (baut x['innen']),
tools/neben_details.py (Kameras K-*.json), tools/gestalt_quelle.py.
"""
import sys, os, json, argparse
import numpy as np, cv2

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import neben_details as ND
import gestalt_quelle as GQ
from durchfahrt_pruefen import _bogen_z

ZELLE_M = 0.10        # Zellraster quer/tief (wie durchfahrt_pruefen.ZELLE_M-Groessenordnung; Balkenabstand ~0,5-1 m)
DZ_M = 0.05           # Hoehenschritt des Sweeps
UEBER_M = 2.5         # Suche bis Scheitel + UEBER_M (flache Decke liegt ueber dem Scheitel)
RAND = 0.3            # Kamera-u ausserhalb der lichten Breite noch zulassen / Zellen-Abstand zur Laibung
BLICK_MIN = 0.4       # Blick . n < -BLICK_MIN = schaut in die Wand
KAMERA_NCC_MIN = 0.3  # Kamera passt, wenn ihr Fleck an z* im Median mit dem Mittelfleck der anderen korreliert (NCC); darunter = verschoben -> raus
BILD_B = 1600         # Arbeitsbreite der Fotos
TOL_M = 0.20          # Bogenlinie +- TOL_M = bogenhaft
SICHER = 0.75         # Kostenminimum < SICHER x Median der Kostenkurve
MIN_ZELLEN = 40       # sichere Zellen fuer ein Urteil
SCHRITT_PX = 16       # Raster der Referenzpixel (px bei BILD_B)
TEX_MIN = 4.0         # Grauwert-Streuung des Referenzflecks (sonst textur-los, keine Tiefe)
MAX_REF = 6           # Referenzkameras je Durchfahrt (gierig verschieden)
MIN_FOTOS = GQ.MIN_FOTOS


def _wpunkt(o, d, n, u, w, z):
    P = o[None, :] + u[:, None] * d[None, :] - w[:, None] * n[None, :]
    return np.column_stack([P, z])


def kameras_hinein(kams, o, d, n, x, dicke=12.0):
    hb = x["breite"] / 2; out = []
    for nm, (K, pf) in kams.items():
        R, t, f, cx, cy, C = ND.kamera_matrix(K)
        u = float((C[:2] - o) @ d); w = float((C[:2] - o) @ n); bl = R[2]
        if abs(u - x["u"]) <= hb + RAND and -dicke < w < 12.0 and float(bl[:2] @ n) < -BLICK_MIN: out.append(nm)       # vor der Stirn oder im Torweg
    return out


def _projektion(K, s, P):
    R, t, f, cx, cy, C = ND.kamera_matrix(K, s); X = P @ R.T + t; zc = X[:, 2]
    return f * X[:, 0] / np.maximum(zc, 1e-6) + cx, f * X[:, 1] / np.maximum(zc, 1e-6) + cy, zc


def foto_grau(K, pf):
    im = ND.foto_laden(pf, K)
    if im is None: return None, None
    s = BILD_B / im.shape[1]; g = cv2.cvtColor(cv2.resize(im, (BILD_B, int(round(im.shape[0] * s))), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
    g = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8)).apply(g)          # dunkle Balkendecke: lokaler Kontrast, sonst textur-los (TEX_MIN)
    return g.astype(np.float32), s


def kamera_pruefen(K, g, s, o, d, n, x, w_wand):
    """Median-Abstand (px) der projizierten Stirnbogenlinie zur naechsten Fotokante (nur Punkte im Bild)."""
    hb = x["breite"] / 2; a = np.linspace(-hb, hb, 200); z = _bogen_z(x.get("form"), hb, x["kaempfer"], x["scheitel"], a)
    a = np.concatenate([a, np.full(30, -hb), np.full(30, hb)]); z = np.concatenate([z, np.linspace(x.get("unten", 0.0) + 0.5, x["kaempfer"], 30), np.linspace(x.get("unten", 0.0) + 0.5, x["kaempfer"], 30)])
    P = _wpunkt(o, d, n, x["u"] + a, np.full(len(a), w_wand), z); px, py, zc = _projektion(K, s, P)
    H, W = g.shape; m = (zc > 0.3) & (px >= 0) & (px < W) & (py >= 0) & (py < H)
    if m.sum() < 20: return None, int(m.sum())
    e = cv2.Canny(cv2.GaussianBlur(g.astype(np.uint8), (5, 5), 0), 40, 120); dt = cv2.distanceTransform((e == 0).astype(np.uint8), cv2.DIST_L2, 3)
    return float(np.median(dt[py[m].astype(int), px[m].astype(int)])), int(m.sum())


def _offen(C, P, o, d, n, x, w_wand):
    """Strahl C -> P (P im Torweg) kommt durch die Stirnoeffnung (Kamera vor der Stirn) bzw. ist frei (Kamera im Torweg)."""
    hb = x["breite"] / 2; wc = -float((C[:2] - o) @ n)
    if wc >= w_wand: return np.ones(len(P), bool)
    wp = -((P[:, :2] - o) @ n); lam = (w_wand - wc) / np.maximum(wp - wc, 1e-6); Q = C[None, :] + lam[:, None] * (P - C[None, :]); aq = (Q[:, :2] - o) @ d - x["u"]
    return (np.abs(aq) < hb) & (Q[:, 2] < _bogen_z(x.get("form"), hb, x["kaempfer"], x["scheitel"], aq))


def decke_sweep(fotos, o, d, n, x, w_wand, dicke, namen=None):
    """Waagrechter Ebenen-Sweep aus REFERENZ-Fotos (fester Pixelfleck je Referenzpixel - ein Fleck in Weltgroesse wird mit der Hoehe kleiner und stimmt dann
    in allen Fotos 'zufaellig' ueberein: erste Fassung lief an die Suchobergrenze). Je Referenzpixel (Raster SCHRITT_PX) und Hoehe z: Nachbarstrahlen (5x5, 2 px)
    auf der Ebene z -> in die anderen Fotos -> 1 - NCC, Mittel ueber die sehenden Fotos (>= MIN_FOTOS - 1 andere). z* = Minimum (sicher: < SICHER x Median),
    Punkt auf z* -> Zelle (u, w); Zelle = Median der z* ihrer Treffer (>= 2).
    -> dict(u, w, z, zstern (nu x nw), sicher, treffer, kam_ncc)."""
    hb = x["breite"] / 2; uc = x["u"]
    us = np.arange(uc - hb + RAND, uc + hb - RAND + 1e-9, ZELLE_M); ws = np.arange(w_wand + ZELLE_M / 2, min(dicke, 9.0), ZELLE_M)
    zs = np.arange(x["kaempfer"], x["scheitel"] + UEBER_M + 1e-9, DZ_M); nf = len(fotos)
    KM = [ND.kamera_matrix(K, s) for K, g, s in fotos]; Cs = np.array([k[5] for k in KM])
    # Referenzen: bis MAX_REF Kameras, moeglichst verschieden (gieriger Abstand der Zentren)
    ref = [0]
    while len(ref) < min(MAX_REF, nf):
        dmin = np.min(np.linalg.norm(Cs[:, None, :] - Cs[None, ref, :], axis=2), axis=1); dmin[ref] = -1; ref.append(int(dmin.argmax()))
    off = np.array([(a, b) for a in (-4, -2, 0, 2, 4) for b in (-4, -2, 0, 2, 4)], float)
    hits = [[[] for _ in ws] for _ in us]; kam_n = [[] for _ in range(nf)]; roh = []
    for j in ref:
        K, g, s = fotos[j]; R, t, f, cx, cy, C = KM[j]; H, W = g.shape
        yy, xx = np.mgrid[8:H - 8:SCHRITT_PX, 8:W - 8:SCHRITT_PX]; px0 = xx.ravel().astype(float); py0 = yy.ravel().astype(float)
        pref = cv2.remap(g, (px0[:, None] + off[None, :, 0]).astype(np.float32), (py0[:, None] + off[None, :, 1]).astype(np.float32), cv2.INTER_LINEAR)
        tex = pref.std(axis=1) >= TEX_MIN; px0, py0, pref = px0[tex], py0[tex], pref[tex]
        qx = px0[:, None] + off[None, :, 0]; qy = py0[:, None] + off[None, :, 1]
        rays = np.stack([(qx - cx) / f, (qy - cy) / f, np.ones_like(qx)], axis=-1) @ R          # Weltrichtungen (np, 25, 3)
        mid = rays[:, 12, :]; zmit = 0.5 * (zs[0] + zs[-1])
        with np.errstate(divide="ignore", invalid="ignore"): lm = (zmit - C[2]) / mid[:, 2]
        Pm = C[None, :] + lm[:, None] * mid; um = (Pm[:, :2] - o) @ d - uc; wm = -((Pm[:, :2] - o) @ n)
        keep = (mid[:, 2] > 0.05) & (np.abs(um) < hb) & (wm > w_wand - 0.5) & (wm < dicke + 0.5)
        if keep.sum() < 20: continue
        rays, pref, mid = rays[keep], pref[keep], mid[keep]; npx = len(pref)
        rz = pref - pref.mean(axis=1, keepdims=True); rz /= np.sqrt((rz ** 2).sum(axis=1, keepdims=True)) + 1e-6
        kost = np.full((len(zs), npx), np.nan, np.float32); NCj = np.full((len(zs), nf, npx), np.nan, np.float32)
        for iz, z in enumerate(zs):
            lam = (z - C[2]) / rays[:, :, 2]; P = C[None, None, :] + lam[..., None] * rays; Pc = P[:, 12, :]
            uu = (Pc[:, :2] - o) @ d - uc; ww = -((Pc[:, :2] - o) @ n)
            inn = (np.abs(uu) < hb) & (ww > w_wand) & (ww < dicke) & _offen(C, Pc, o, d, n, x, w_wand)
            su_ = np.zeros(npx); cn_ = np.zeros(npx)
            for k in range(nf):
                if k == j: continue
                Kk, gk, sk = fotos[k]; px, py, zc = _projektion(Kk, sk, P.reshape(-1, 3)); Hk, Wk = gk.shape
                ok = ((zc > 0.3) & (px >= 1) & (px < Wk - 2) & (py >= 1) & (py < Hk - 2)).reshape(npx, 25).all(axis=1) & inn & _offen(KM[k][5], Pc, o, d, n, x, w_wand)
                if not ok.any(): continue
                v = cv2.remap(gk, px.astype(np.float32).reshape(npx, 25), py.astype(np.float32).reshape(npx, 25), cv2.INTER_LINEAR)
                vz = v - v.mean(axis=1, keepdims=True); vz /= np.sqrt((vz ** 2).sum(axis=1, keepdims=True)) + 1e-6
                c_ = (vz * rz).sum(axis=1); su_ += np.where(ok, 1.0 - c_, 0.0); cn_ += ok; NCj[iz, k] = np.where(ok, c_, np.nan)
            kost[iz] = np.where(cn_ >= MIN_FOTOS - 1, su_ / np.maximum(cn_, 1), np.nan)
        gueltig = np.isfinite(kost).sum(axis=0) >= max(5, len(zs) // 3)
        km = np.where(np.isfinite(kost), kost, np.inf); i_ = km.argmin(axis=0); kmin = km[i_, np.arange(npx)]
        med = np.nanmedian(np.where(np.isfinite(kost), kost, np.nan), axis=0)
        rand = (i_ == 0) | (i_ == len(zs) - 1)                                           # Minimum am Suchrand = nicht gemessen
        sich = gueltig & np.isfinite(kmin) & (kmin < SICHER * med) & ~rand
        zst = zs[i_]; lam = (zst - C[2]) / mid[:, 2]; Pz = C[None, :] + lam[:, None] * mid
        iu = np.round(((Pz[:, :2] - o) @ d - us[0]) / ZELLE_M).astype(int); iw = np.round((-((Pz[:, :2] - o) @ n) - ws[0]) / ZELLE_M).astype(int)
        uz = (Pz[:, :2] - o) @ d - uc; wz = -((Pz[:, :2] - o) @ n)
        roh.append(np.column_stack([np.full(npx, j), uz, wz, zst, kmin, med, sich]))
        for q in np.flatnonzero(sich & (iu >= 0) & (iu < len(us)) & (iw >= 0) & (iw < len(ws))): hits[iu[q]][iw[q]].append(float(zst[q]))
        nb = NCj[i_, :, np.arange(npx)]
        for k in range(nf):
            v_ = nb[sich, k]; v_ = v_[np.isfinite(v_)]
            if len(v_): kam_n[k].extend(v_.tolist())
    zstern = np.full((len(us), len(ws)), np.nan); tr = np.zeros((len(us), len(ws)), int)
    for a in range(len(us)):
        for b in range(len(ws)):
            tr[a, b] = len(hits[a][b])
            if tr[a, b] >= 2: zstern[a, b] = float(np.median(hits[a][b]))
    kam_ncc = [None if len(v) < 20 else round(float(np.median(v)), 3) for v in kam_n]
    return dict(u=us, w=ws, z=zs, zstern=np.nan_to_num(zstern, nan=zs[0]), sicher=tr >= 2, treffer=tr, kam_ncc=kam_ncc, roh=np.concatenate(roh) if roh else np.zeros((0, 7)), referenzen=[namen[j] for j in ref] if namen else ref)


def form_urteil(S, x):
    """Zellen bogenhaft / ueber dem Bogen -> dict(ok, art 'flach'|'gewoelbe', decke, stirn_vorn, zeilen, grund)."""
    hb = x["breite"] / 2; a = S["u"] - x["u"]; zb = _bogen_z(x.get("form"), hb, x["kaempfer"], x["scheitel"], a)[:, None]
    zs, ok = S["zstern"], S["sicher"]; bog = ok & (np.abs(zs - zb) <= TOL_M); ueb = ok & (zs > zb + TOL_M)
    n_ok = int(ok.sum()); zeilen = []
    for j, w in enumerate(S["w"]):
        if ok[:, j].sum() >= 3: zeilen.append((round(float(w), 2), int(ok[:, j].sum()), int(bog[:, j].sum()), int(ueb[:, j].sum())))
    if n_ok < MIN_ZELLEN: return dict(ok=False, grund=f"nur {n_ok} sichere Zellen (< {MIN_ZELLEN})", zeilen=zeilen)
    fl = [z for z in zeilen if z[3] > z[2] and z[3] >= 0.5 * z[1]]
    if len(fl) >= 3 and sum(z[3] for z in fl) >= MIN_ZELLEN / 2:
        w0 = fl[0][0]; m = ueb & (S["w"][None, :] >= w0 - 1e-6)
        dk = float(np.median(zs[m])); mad = float(np.median(np.abs(zs[m] - dk)))
        return dict(ok=True, art="flach", decke=round(dk, 3), decke_mad=round(mad, 3), stirn_vorn=round(max(w0 - ZELLE_M / 2, 0.0), 2), zellen_decke=int(m.sum()), zeilen=zeilen)
    if sum(z[2] for z in zeilen) >= 0.6 * n_ok: return dict(ok=True, art="gewoelbe", zeilen=zeilen, grund="Zellen folgen der Bogenlinie durch die gesehene Tiefe")
    return dict(ok=False, grund="weder flache Decke noch Bogenlinie ueberwiegt", zeilen=zeilen)


def bild(S, U, pfad, x):
    zs, ok = S["zstern"], S["sicher"]; z0, z1 = x["kaempfer"], x["scheitel"] + UEBER_M
    v = np.clip((zs - z0) / max(z1 - z0, 1e-6) * 255, 0, 255).astype(np.uint8); c = cv2.applyColorMap(v.T[::-1], cv2.COLORMAP_JET); c[(~ok).T[::-1]] = (40, 40, 40)
    c = cv2.resize(c, (c.shape[1] * 12, c.shape[0] * 12), interpolation=cv2.INTER_NEAREST)
    cv2.putText(c, f"z* je Zelle (u quer, Tiefe nach oben) {z0:.1f}..{z1:.1f} m; {U.get('art') or U.get('grund')}", (5, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)
    cv2.imwrite(pfad, c)


def torweg_dicke(x, oe=None, fid=None, log=print):
    """Gebaeudedicke am Torweg (Stirn bis Gegenstirn, m) - EINE Stelle fuer messen() und eintragen().
    TOR101 (06.12.2026, Lauf main1206c: Durchfahrt Nord+Sued durch einen 3-m-Pfropfen x -3,6..-0,6 geschlossen): vorher stets tiefe_m - 0,6 zurueckgerechnet.
    Das gilt nur fuer Fall b (eine Seite schneidet durch: tiefe_m = Dicke + 0,6). Fall a (beide Stirnen gebaut, seit Paket D die Regel) hat
    tiefe_m = Dicke/2 + 0,05 -> innen.dicke 5,29 statt 11,68 -> Innenkasten je Seite zu kurz. Reihenfolge: Wolken-Beleg (durchfahrt_pruefen) ->
    Feld dicke_m (oeffnungen_bogen.paaren / durchfahrt_pruefen) -> Geometrie der Gegenseite in oe (o-Abstand entlang n) -> tiefe_m - 0,6 nur ohne Gegenseite
    in der Datei (Fall b), sonst laut."""
    d_ = (x.get("beleg_durchfahrt") or {}).get("dicke") or x.get("dicke_m")
    if d_: return float(d_)
    g_ = (oe or {}).get(x.get("gegen")) if x.get("gegen") else None
    if isinstance(g_, dict) and fid in (oe or {}) and all(q in g_ for q in ("o", "n")):
        F_ = oe[fid]; d_ = float(-(np.array(g_["o"], float) - np.array(F_["o"], float)) @ np.array(F_["n"], float))
        if d_ > 0.5: return d_
    if g_ is not None:
        log(f"WARNUNG torweg_dicke {fid}: Gegenseite {x.get('gegen')} ohne Lage - Dicke aus tiefe_m - 0,6 (nur Fall b richtig)")
    return float(x["tiefe_m"]) - 0.6


def messen(od, x, o, d, n, fid, fotos_dir, aus=None, kams=None, oe=None):
    kams = kams if kams is not None else ND.kameras_laden(od, fotos_dir)
    w_wand = max(0.0, -float(x.get("wand_tiefe_m") or 0.0)); dicke = torweg_dicke(x, oe, fid)
    nm_ = kameras_hinein(kams, o, d, n, x, dicke); prf = {}; fotos = []; namen = []
    for nm in nm_:
        K, pf = kams[nm]; g, s = foto_grau(K, pf)
        if g is None: continue
        px_, nb = kamera_pruefen(K, g, s, o, d, n, x, w_wand); prf[nm] = dict(bogenlinie_px=None if px_ is None else round(px_, 1), bogenlinie_punkte=nb)
        fotos.append((K, g, s)); namen.append(nm)
    B = dict(kameras_hinein=len(nm_), kamera_pruefung=prf, kamera_ncc_min=KAMERA_NCC_MIN, quelle="tools/durchfahrt_innen_fotos.py (waagrechter Ebenen-Sweep, Fotos hinein)")
    wo = f"Fassade {fid}, Tordurchfahrt u {x['u']:+.2f}: vom Torweg-Eingang schraeg nach oben in die Durchfahrt (Decke, beide Laibungen, Uebergang Stirnbogen -> Decke)"
    S = None
    for runde in (1, 2):                                                         # Runde 2 ohne Kameras, die mit den anderen nicht uebereinstimmen
        if len(fotos) < MIN_FOTOS: break
        S = decke_sweep(fotos, o, d, n, x, w_wand, dicke, namen)
        for nm, c in zip(namen, S["kam_ncc"]): prf[nm][f"ncc_runde{runde}"] = c
        weg = [j for j, c in enumerate(S["kam_ncc"]) if c is not None and c < KAMERA_NCC_MIN]
        if not weg or runde == 2: break
        for j in weg: prf[namen[j]]["ausgeschlossen"] = True
        fotos = [f for j, f in enumerate(fotos) if j not in weg]; namen = [m for j, m in enumerate(namen) if j not in weg]
    B["fotos"] = namen
    if S is None or len(fotos) < MIN_FOTOS:
        B.update(ok=False, grund=f"nur {len(fotos)} passende Kameras hinein (von {len(nm_)}; < {MIN_FOTOS})", fotoauftrag=GQ.fotoauftrag("Innenform Tordurchfahrt", fid, wo)); return B
    U = form_urteil(S, x); B.update(U, sichere_zellen=int(S["sicher"].sum()), zellen=int(S["sicher"].size), referenzen=S["referenzen"])
    if aus: os.makedirs(aus, exist_ok=True); np.save(os.path.join(aus, f"durchfahrt_innen_{fid}_roh.npy"), S["roh"]); bild(S, U, os.path.join(aus, f"durchfahrt_innen_{fid}.png"), x); B["bild"] = os.path.join(aus, f"durchfahrt_innen_{fid}.png")
    if not U["ok"]: B["fotoauftrag"] = GQ.fotoauftrag("Innenform Tordurchfahrt", fid, wo)
    else: B["gestalt_quelle"] = GQ.messung("durchfahrt_innen_fotos", namen, art_innen=U["art"], decke=U.get("decke"), stirn_vorn=U.get("stirn_vorn"))
    return B


def eintragen(x, B, gegen_B=None, oe=None, fid=None):
    """x['innen'] aus der Fotomessung (nur 'flach'); 'gewoelbe' -> innen entfaellt (Prisma), mit gestalt_quelle in x['innen_foto'].
    Die Innenform gehoert zum TORWEG, nicht zur Stirn: ist diese Seite nicht messbar, die Gegenseite aber flach gemessen, uebernimmt sie Decke + gestalt_quelle der
    Gegenseite (sonst schnitte ihr eigenes Prisma das Gewoelbe wieder durch die ganze Tiefe); ihre eigene Stirntiefe ist dann ANNAHME (im Beleg, Generator: ROT)."""
    x["innen_foto"] = B
    gf = gegen_B if (gegen_B or {}).get("ok") and gegen_B.get("art") == "flach" else None
    if not B.get("ok") and gf is None: return False
    x.pop("innen", None)
    if B.get("ok") and B["art"] != "flach": return True
    dicke = torweg_dicke(x, oe, fid); hb = x["breite"] / 2
    an = ["ANNAHME: Innenwaende = Stirnkante (Laibungen nicht eigens gemessen)"]
    if B.get("ok"):
        Q = B; sv = B["stirn_vorn"]; sh = gf["stirn_vorn"] if gf else B["stirn_vorn"]
        if not gf: an.append("ANNAHME: Stirntiefe hinten = vorn (Gegenseite nicht gemessen)")
    else:
        Q = gf; sv = gf["stirn_vorn"]; sh = gf["stirn_vorn"]
        an.append(f"ANNAHME: Stirntiefe dieser Seite = Gegenseite ({B.get('grund')}); Decke von der Gegenseite gemessen")
    x["innen"] = dict(decke=Q["decke"], u_links=round(x["u"] - hb, 3), u_rechts=round(x["u"] + hb, 3), stirn_vorn=sv, stirn_hinten=sh,
                      dicke=round(dicke, 3), gestalt_quelle=Q["gestalt_quelle"], annahmen=an)
    return True


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("objekt_dir"); ap.add_argument("oeffnungen"); ap.add_argument("--fotos_dir", required=True)
    ap.add_argument("--aus"); ap.add_argument("--nur")
    a = ap.parse_args(argv); OE = json.load(open(a.oeffnungen)); kams = ND.kameras_laden(a.objekt_dir, a.fotos_dir); erg = {}; n_ok = 0
    for fid, A in OE.items():
        if not isinstance(A, dict) or (a.nur and fid not in a.nur.split(",")): continue
        o, d, n = (np.array(A[q], float) for q in ("o", "d", "n"))
        for i, x in enumerate(A.get("oeffnungen", [])):
            if not (x.get("gebaut") and x.get("durchfahrt")): continue
            B = messen(a.objekt_dir, x, o, d, n, fid, a.fotos_dir, a.aus, kams, oe=OE); erg[(fid, i)] = (x, B)
            print(f"{fid}: {B['kameras_hinein']} Kameras hinein, {len(B['fotos'])} passend; {B.get('art') or 'KEINE Messung'} "
                  + (f"Decke {B.get('decke')} ab Tiefe {B.get('stirn_vorn')}" if B.get("art") == "flach" else (B.get("grund") or "")))
    for (fid, i), (x, B) in erg.items():
        gB = next((B2 for (f2, _), (x2, B2) in erg.items() if f2 == x.get("gegen")), None)
        n_ok += bool(eintragen(x, B, gB, oe=OE, fid=fid))
    json.dump(OE, open(a.oeffnungen, "w"), indent=1, ensure_ascii=False); print("->", a.oeffnungen)
    return 0 if n_ok else 3


if __name__ == "__main__": sys.exit(main())
