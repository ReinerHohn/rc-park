#!/usr/bin/env python3
"""relief_einsatz.py - Relief-Einsatz aus dem Scan-Netz fuer eine Generatorwand (Nutzerentscheidung 15.11.2026 nach tools/relief_test.py).

Die WAND (Lage, Kanten, Oeffnungen) bleibt Sache des Generators. Aus dem Netz kommt nur das Hoehenbild d(u, z) VOR der Wandebene, als duenne Platte.
  Erzeugen:  relief_einsatz.py <netz.npz> <aus.npz> --ecke_a x y --ecke_b x y --aussen x y --feld u0 u1 z0 z1 [--px 0.04] [--klemme -0.08 0.15]
     netz.npz: V (Modellrahmen), F. Wandebene = senkrecht durch a, b; 'aussen' = Punkt vor der Wand (legt die Normale fest); Feld in u (ab a Richtung b) und z.
     Hoehenbild = Maximum je Zelle, Nadelloecher aus Nachbarn, groessere Loecher = 0 (glatte Wand), Ebenentrend abgezogen, Median = 0, geklemmt.
     aus.npz: rel (H x W, m), a, t, n, u0, z0, px, lochanteil, hub_p5_p95. Dazu aus.jpg (Schattierung) zum Ansehen.
  Im Generator:  from relief_einsatz import koerper;  k = koerper("modelle/<obj>/relief/<name>.npz", tiefe=0.06)   -> manifold3d.Manifold (wasserdicht),
     Platte von 'tiefe' HINTER der Wandebene bis zum Relief davor; mit dem Wandkoerper vereinigen. Rand laeuft auf die Wandebene aus (2 Zellen).
  GESTALT SEIT 26.11.2026 = HOEHENSCHICHTEN AUS VEKTORKONTUREN (koerper(..., kontur=None) -> _koerper_kontur), nicht mehr das Zellraster:
     Anlass Kettenlauf 1122zi2 (Stufigkeits-Tor ROT: fenster_f03, linien_band_f03, linien_gesims_f01, oeffnung_bogen_f01, uhr_f01 - VIERTER Rueckfall 'Raster als
     Gestalt' nach Galerie 21.11., Galerie/Vordach 24.11., Uhr 25.11.): die roten Flanken lagen auf dem Raster der Wandreliefs (2-5 cm, w00_misch 2 cm, w06 5 cm),
     NICHT im Zifferblatt (koerper_uhr ist Vektor) - jede Zelle mit Hoehensprung zum Nachbarn wurde eine schraege Zellflanke, Diagonalen eine Treppe.
     Verfahren (Regel feedback-raster-nie-als-gestalt-vektorkontur, wie uhren_wandbild.konturen_aus_maske): Toleranz tol = Rasterweite px (feiner hat die Messung
     nichts); Hoehe quantisiert in Schichten dz = tol/2 um den Median (Fehler <= tol/4 = DP-Toleranz - gleiches Fehlerbudget quer und in der Tiefe); je Schicht die
     0/1-Maske Gauss sigma = tol/2, Isolinie 0,5 (Marching Squares, subpixelgenau), Vereinfachen eps = tol/4 (CrossSection.simplify), SENKRECHT extrudiert
     (Seitenflaechen senkrecht zur Wand, Deckflaechen parallel) - Wandtrend (trend=True) als Scherung, Rueckseite exakt bei -tiefe.
     GUARD (_kontur_guard) gegen die Schichtmasken: Deckung IoU >= GUARD_IOU, kein Teil >= d_min^2 verschluckt/erfunden, nicht weniger druckbar (GUARD_DRUCK_PP).
     FALLBACK: Guard verletzt oder Fehler -> Hoehenfeld wie bisher (Grund in KONTUR_BERICHT + Ausgabe). OHNE_RELIEF_KONTUR=1 / kontur=False = alter Stand.
     Verwandt/Vorlaeufer: tools/uhren_wandbild.konturen_aus_maske/konturen_guard (nur quadratische Zifferblatt-Maske, cv2), tools/relief_kantenglatt.py (glaettet das
     Hoehenbild, baut aber weiter Zellflanken), tools/stufigkeit_tor.py (misst es), tools/test_relief_kontur.py (Test).
"""
import sys, os, json, argparse, numpy as np

GUARD_IOU = 0.85            # B: wie uhren_wandbild.konturen_guard min_iou (Register): Kontur darf die Schichtflaechen nicht umformen
GUARD_DRUCK_PP = 0.05       # B: wie konturen_guard (d): hoechstens 5 Prozentpunkte weniger Flaeche, die eine Oeffnung mit 0,9 d_min uebersteht
KONTUR_BERICHT = []         # je koerper()-Aufruf mit Kontur ein dict (npz, ok, Schichten, IoU, Grund) - fuer Belege/Tests


def _marsch_konturen(F, s=0.5):
    """MARCHING SQUARES: Isolinien F == s eines Knotenfelds F (H x W, ausserhalb des Felds gilt 'unter s'), geschlossene Schleifen in Knotenkoordinaten
    (x = Spalte, y = Zeile, linear interpoliert). Sattel nach dem Mittelwert der vier Ecken. Jeder Kreuzungspunkt gehoert zu genau zwei Segmenten."""
    G = np.pad(np.asarray(F, np.float64), 1, constant_values=s - 1.0); I = G >= s; H2, W2 = G.shape; NH = H2 * (W2 - 1)
    ch = I[:, :-1] != I[:, 1:]; cv = I[:-1, :] != I[1:, :]
    P = np.zeros((NH + (H2 - 1) * W2, 2))
    i_, j_ = np.nonzero(ch); t_ = (s - G[i_, j_]) / (G[i_, j_ + 1] - G[i_, j_]); P[i_ * (W2 - 1) + j_] = np.c_[j_ + t_, i_]
    i_, j_ = np.nonzero(cv); t_ = (s - G[i_, j_]) / (G[i_ + 1, j_] - G[i_, j_]); P[NH + i_ * W2 + j_] = np.c_[j_, i_ + t_]
    case = I[:-1, :-1] * 1 + I[:-1, 1:] * 2 + I[1:, 1:] * 4 + I[1:, :-1] * 8
    si, sj = np.nonzero((case != 0) & (case != 15)); c = case[si, sj]
    et, eb, el, er = si * (W2 - 1) + sj, (si + 1) * (W2 - 1) + sj, NH + si * W2 + sj, NH + si * W2 + sj + 1
    sad = (c == 5) | (c == 10); ns = ~sad
    E4 = np.stack([et, er, eb, el], 1)[ns]; X4 = np.stack([ch[si, sj], cv[si, sj + 1], ch[si + 1, sj], cv[si, sj]], 1)[ns]
    r_ = np.arange(len(E4)); A1 = [E4[r_, np.argmax(X4, 1)]]; A2 = [E4[r_, 3 - np.argmax(X4[:, ::-1], 1)]]
    if sad.any():
        q = np.where(sad)[0]; mid = (G[si[q], sj[q]] + G[si[q], sj[q] + 1] + G[si[q] + 1, sj[q] + 1] + G[si[q] + 1, sj[q]]) / 4.0 >= s
        tr = ((c[q] == 5) & mid) | ((c[q] == 10) & ~mid)                 # Segmente (oben, rechts) + (unten, links), sonst (oben, links) + (unten, rechts)
        A1 += [et[q], eb[q]]; A2 += [np.where(tr, er[q], el[q]), np.where(tr, el[q], er[q])]
    A1 = np.concatenate(A1); A2 = np.concatenate(A2)
    if not len(A1): return []
    ends = np.r_[A1, A2]; oth = np.r_[A2, A1]; o_ = np.argsort(ends, kind="stable"); ends, oth = ends[o_], oth[o_]
    ue, fi = np.unique(ends, return_index=True); nb1 = np.searchsorted(ue, oth[fi]).tolist(); nb2 = np.searchsorted(ue, oth[fi + 1]).tolist()
    besucht = [False] * len(ue); schleifen = []
    for s0 in range(len(ue)):
        if besucht[s0]: continue
        L = [s0]; besucht[s0] = True; vor, cur = -1, s0
        while True:
            nx = nb1[cur] if nb1[cur] != vor else nb2[cur]
            if nx == s0 or besucht[nx]: break
            besucht[nx] = True; L.append(nx); vor, cur = cur, nx
        if len(L) >= 3: schleifen.append(P[ue[np.array(L)]] - 1.0)        # Rand der Polsterung abziehen
    return schleifen


def _flaeche(p):
    """Vorzeichenbehaftete Flaeche eines Polygons (n x 2)."""
    return 0.5 * float(np.dot(p[:, 0], np.roll(p[:, 1], -1)) - np.dot(p[:, 1], np.roll(p[:, 0], -1)))


def _polygone_raster(polys, u0, z0, px, H, W):
    """Polygone (u, z in m; gerade/ungerade) zurueck ins Relief-Raster H x W (Zelle (i, j) Mitte u0 + (j + .5) px, z0 + (H - 1 - i + .5) px): Zelle innen, wenn ihre Mitte innen liegt."""
    acc = np.zeros((H, W + 1), np.int32)
    for p in polys:
        p = np.asarray(p, np.float64)
        if len(p) < 3: continue
        x0 = (p[:, 0] - u0) / px - 0.5; y0 = H - 1 - ((p[:, 1] - z0) / px - 0.5); x1 = np.roll(x0, -1); y1 = np.roll(y0, -1)
        lo, hi = np.minimum(y0, y1), np.maximum(y0, y1); r0 = np.clip(np.ceil(lo).astype(int), 0, H); r1 = np.clip(np.ceil(hi).astype(int), 0, H); nz = r1 - r0
        if not nz.sum(): continue
        k = np.repeat(np.arange(len(p)), nz); rr = np.repeat(r0, nz) + (np.arange(nz.sum()) - np.repeat(np.cumsum(nz) - nz, nz))
        xx = x0[k] + (rr - y0[k]) * (x1[k] - x0[k]) / (y1[k] - y0[k]); np.add.at(acc, (rr, np.clip(np.ceil(xx).astype(int), 0, W)), 1)
    return (np.cumsum(acc, axis=1)[:, :W] % 2).astype(bool)


def _kontur_guard(masken, vektor, px, d_min, tol=None):
    """GUARD der Schichtkonturen (wie uhren_wandbild.konturen_guard, aber je Schicht und fuer beliebige H x W): masken/vektor = Listen gleich langer bool-Felder.
    Verletzt bei (a) IoU ueber alle Schichten < GUARD_IOU, (b) ein Maskenteil >= d_min^2 (und irgendwo >= d_min/2 breit) zu < 50 % gedeckt (verschluckt), (c) ein Vektorteil ebenso zu < 50 % in der Maske
    (erfunden), (d) Anteil der Flaeche, die eine Oeffnung mit 0,9 d_min uebersteht, mehr als GUARD_DRUCK_PP unter dem der Masken. -> dict(ok, iou, druck_vektor, druck_raster, grund)."""
    from scipy import ndimage as ndi
    gr = []; si = su = 0; amin = d_min * d_min / (px * px)
    k = max(3, int(round(0.9 * d_min / px)) | 1); yy, xx = np.mgrid[:k, :k] - (k - 1) / 2.0; D = (xx ** 2 + yy ** 2) <= ((k - 1) / 2.0 + 0.5) ** 2
    dv = dm = am = av = 0.0; k2 = max(2, int(np.ceil(0.5 * d_min / px - 1e-9))); nt = max(1, int(round(float(px if tol is None else tol) / px)))
    for M_, V_ in zip(masken, vektor):
        si += int((M_ & V_).sum()); su += int((M_ | V_).sum())
        # Deckung je Teil innerhalb der Fototoleranz (Gegenseite um tol geweitet): eine Randzelle, deren Mitte die vereinfachte Kontur um < tol verfehlt, ist
        # gedeckt (26.11. Handprobe: 1,5 Zellen breite Randbuckel, simplify(tol/4) schnitt die Mitten ab -> 5 Reliefs im Fallback). IoU bleibt ungeweitet.
        Vt, Mt = ndi.binary_dilation(V_, iterations=nt), ndi.binary_dilation(M_, iterations=nt)
        for A_, B_, wort in ((M_, Vt, "verschluckt"), (V_, Mt, "erfunden")):
            if gr and any(wort in g for g in gr): continue
            lab, n = ndi.label(A_)                                       # 4er-Nachbarschaft: Zellen, die sich nur an der Ecke beruehren, sind kein zusammenhaengendes Teil
            if not n: continue
            fl = np.bincount(lab.ravel(), minlength=n + 1); de = np.bincount(lab.ravel(), B_.ravel().astype(float), n + 1)
            # 26.11. Handprobe: nur Teile, die irgendwo mindestens d_min/2 breit sind (stufigkeit_tor 'schmal'), zaehlen - ein 1 Zelle (3 cm = 0,34 mm H0) breiter
            # Streifen ist weder druckbar noch Gestalt; vorher 6 Fassaden-Reliefs unnoetig im Zellraster-Fallback
            breit = np.bincount(lab.ravel(), ndi.binary_opening(A_, np.ones((k2, k2), bool)).ravel().astype(float), n + 1) > 0
            gross = np.where((fl[1:] >= amin) & breit[1:])[0] + 1; sch = gross[de[gross] < 0.5 * fl[gross]]
            if len(sch): gr.append(f"Teil {wort} ({fl[sch[0]] * px * px * 1e4:.0f} cm2)")
        am += M_.sum(); av += V_.sum(); dm += ndi.binary_opening(M_, D).sum(); dv += ndi.binary_opening(V_, D).sum()
    iou = si / max(su, 1); dv, dm = dv / max(av, 1), dm / max(am, 1)
    if iou < GUARD_IOU: gr.append(f"Deckung IoU {iou:.3f} < {GUARD_IOU}")
    if dv < dm - GUARD_DRUCK_PP: gr.append(f"weniger druckbar ({dv * 100:.0f} % statt {dm * 100:.0f} %)")
    return dict(ok=not gr, iou=round(float(iou), 4), druck_vektor=round(float(dv), 3), druck_raster=round(float(dm), 3), grund="; ".join(gr))


def _koerper_kontur(rel, unten, ebene, a, t, n, u0, z0, px, tiefe, boden, tol=None, d_min=None, schichten_aus=None, grob=None):
    """HOEHENSCHICHTEN AUS VEKTORKONTUREN statt Zellraster (Kopf des Moduls). rel = fertiges Hoehenbild (H x W, m vor der Wandebene, wie koerper() es bauen wuerde),
    unten = Zellen auf der Untergrenze 'boden' (Tieffelder/Klemme), ebene = (e0, eu, ez) Wandtrend d = e0 + eu u + ez z (0 ohne trend).
    Koerper = BODENPLATTE (ganzes Feld, -tiefe .. boden, eben in der Wand) + Schichtstapel der Zellen ueber dem Boden (Rest r = rel - Trend, Schichten dz,
    um den Trend geschert, unten bei -tiefe abgeschnitten). -> (Manifold oder None, info). Seitenflaechen senkrecht zur Wand (bei Trend um dessen Neigung
    geschert), Deckflaechen parallel - keine schraege Zellflanke."""
    from manifold3d import Manifold, CrossSection as CS, FillRule, OpType
    from scipy import ndimage as ndi
    H, W = rel.shape; tol = float(px if tol is None else tol); d_min = d_min if d_min is not None else float(os.environ.get("MINMM", "0.8")) * float(os.environ.get("SCALE", "87")) / 1000.0
    dz, eps, sig = 0.5 * tol, 0.25 * tol, max(0.5 * tol / px, 0.5); amin = (0.5 * d_min) ** 2
    e0, eu, ez = ebene; ii, jj = np.mgrid[0:H, 0:W]; U = u0 + (jj + 0.5) * px; Zz = z0 + (H - 1 - ii + 0.5) * px
    ux0, ux1, zz0, zz1 = u0 + 0.5 * px, u0 + (W - 0.5) * px, z0 + 0.5 * px, z0 + (H - 0.5) * px
    rect = CS.square((ux1 - ux0, zz1 - zz0)).translate((ux0, zz0)); rect_a = CS.square((W * px, H * px)).translate((u0, z0))
    T = np.array([[t[0] + eu * n[0], ez * n[0], n[0], a[0] + e0 * n[0]], [t[1] + eu * n[1], ez * n[1], n[1], a[1] + e0 * n[1]], [0.0, 1.0, 0.0, 0.0]])
    T0 = np.array([[t[0], 0.0, n[0], a[0]], [t[1], 0.0, n[1], a[1]], [0.0, 1.0, 0.0, 0.0]])
    platte = rect.extrude(boden + tiefe).translate((0.0, 0.0, -tiefe)).transform(T0)
    ob = ~unten; info = dict(schichten=0, dz_m=round(dz, 4), tol_m=round(tol, 4), ueber_boden=round(float(ob.mean()), 4))
    if not ob.any(): info.update(ok=True, iou=1.0, grund="", dreiecke=int(platte.num_tri())); return platte, info
    r = rel - (e0 + eu * U + ez * Zz); r0 = float(np.median(r[ob]))
    if schichten_aus is None and tol is not None and tol < px:            # 18.12.2026 V3-Weg (kontur_tol): feine Schichten - die Schichtlage am groessten ebenen Plateau (Putz) verankern,
        v_, c_ = np.unique(np.round(r[ob], 4), return_counts=True)        # sonst rundet der Putz um bis zu dz/2 auf eine Nachbarschicht (Sued z ~18: Punkte/Stufen 1 cm auf glattem Putz)
        if c_.max() >= 0.1 * ob.sum(): r0 = float(v_[np.argmax(c_)])
    k = np.rint((r - r0) / dz).astype(int)
    if grob is not None and np.shape(grob) == k.shape:                    # 18.12.2026 V3-Weg: feine Schichten nur auf Steinzellen; Putz/Netzrest in der alten Stufung (dz = px/2), sonst Punkte auf glattem Putz (Sued z ~18)
        sg = max(1, int(round(0.5 * px / dz))); k = np.where(grob, sg * np.rint((r - r0) / (sg * dz)).astype(int), k)
    kmin, kmax = int(k[ob].min()), int(k[ob].max()); L = lambda q: r0 + q * dz; e = 1e-4
    rb = float((-tiefe - (e0 + eu * U + ez * Zz)).min()) - dz
    teile, masken, vektor = [], [], []
    for q in range(kmin, kmax + 1):
        M_ = ob & (k >= q)
        if not M_.any(): continue
        B = ndi.gaussian_filter(M_.astype(np.float64), sig, mode="nearest")
        loops = [np.c_[u0 + (s_[:, 0] + 0.5) * px, z0 + (H - 1 - s_[:, 1] + 0.5) * px] for s_ in _marsch_konturen(B, 0.5)]
        loops = [p for p in loops if abs(_flaeche(p)) >= amin]             # Inseln/Loecher < (d_min/2)^2: weder aufgeloest noch druckbar (stufigkeit_tor 'schmal' = d_min/2); der Guard schuetzt Teile >= d_min^2
        cs_v = CS(loops, FillRule.EvenOdd).simplify(eps) if loops else CS(); cs = (cs_v ^ rect) if loops else CS()
        # Guard-Raster aus der Kontur im AEUSSEREN Zellrahmen: 'rect' endet auf den Mitten der Randzellen (Ausdehnung wie das Zellraster), deren Mitte laege
        # sonst genau auf der Schnittkante -> Randstreifen (2 Zellen breit, Handprobe 26.11.: 6 Fassaden-Reliefs) als 'verschluckt' gezaehlt, unnoetiger Fallback
        masken.append(M_); vektor.append(_polygone_raster((cs_v ^ rect_a).to_polygons(), u0, z0, px, H, W) if not cs.is_empty() else np.zeros_like(M_))
        if cs.is_empty(): continue
        unten_q = rb if q == kmin else L(q - 1) - e                       # unterste Schicht reicht bis unter die Rueckseite (Schnitt bei -tiefe)
        teile.append(cs.extrude(L(q) - unten_q).translate((0.0, 0.0, unten_q)))
        if schichten_aus is not None: schichten_aus.append((L(q), cs))     # Ansicht/Test: Deckflaeche je Schicht (Hoehe ohne Trend, Kontur)
    info.update(schichten=kmax - kmin + 1, r0_m=round(r0, 4))
    g = _kontur_guard(masken, vektor, px, d_min, tol); info.update(g)
    if not g["ok"]: return None, info
    # VERSUCHT 26.11. und verworfen: Deckflaechen per warp dem Hoehenbild folgen lassen (Abweichung je Schicht aus den naechsten Zellen, +-dz/2) - mit
    # refine_to_length(px) 2-4,5 x Dreiecke (w07_fein 7,7 Mio.) und wieder 0,04-0,8 % stufig, ohne Verfeinerung 0,07-2,8 % stufig: die Schraegen kehren zurueck.
    # Ehrlicher Preis der flachen Schichten: sanfte Neigung = Hoehenlinien im Abstand dz (Fehler <= dz/2 = tol/4).
    m = platte
    if teile:
        st = (Manifold.batch_boolean(teile, OpType.Add) if len(teile) > 1 else teile[0]).transform(T)
        m = platte + (st ^ rect.extrude(float(rel.max()) + tiefe + 1.0).translate((0.0, 0.0, -tiefe)).transform(T0))
    if m.status().name != "NoError" or m.is_empty() or m.volume() <= 0:
        info.update(ok=False, grund=f"Koerper ungueltig ({m.status().name}, Volumen {m.volume() if not m.is_empty() else 0:.4f})"); return None, info
    info["dreiecke"] = int(m.num_tri()); return m, info


def kappung_mitte(Z, rel, mz):
    """Bezugshoehe der stein_max-Kappung (koerper): die Flaeche, die die Schicht TRAEGT. (Planschritt P-S Klasse B, 16.12.2026, Test tools/test_relief_steinlage.py.)
    Befund Kette 161602: in <w>_mono_q_kb_kg.npz liegt putz_niveau_m (3-6 % der Zellen) 5-12 cm vor der Steinlage (64-82 % stein_id) -> Kappung um das
    Putzniveau klemmte an w01 79 % der Steinzellen samt Rillen auf eine Ebene, das Fotoraster kam im STL nicht an (Hochpass-Korrelation 0,19).
    Regel: hat die Schicht ein Steinraster (stein_id, quader_raster) mit mehr Stein- als Putzzellen, ist die Mitte die Steinlage (Median der Steinzellen);
    sonst das Putzniveau (alter Stand), ohne beides der Median. -> (mitte_m, 'steinlage' | 'putzniveau' | 'median')."""
    files = Z.files if hasattr(Z, "files") else list(Z.keys())
    if "stein_id" in files and np.shape(Z["stein_id"]) == np.shape(rel):
        st = (np.asarray(Z["stein_id"]) > 0) & mz
        n_putz = int((np.asarray(Z["putz"], bool) & mz).sum()) if "putz" in files and np.shape(Z["putz"]) == np.shape(rel) else 0
        if st.any() and int(st.sum()) > n_putz: return float(np.median(rel[st])), "steinlage"
    if "putz_niveau_m" in files: return float(Z["putz_niveau_m"]), "putzniveau"
    return (float(np.median(rel[mz])) if mz.any() else 0.0), "median"


def koerper(npz, tiefe=0.06, faktor=1.0, sockel=0.005, null_felder=(),trend=False, versatz=0.0, tief_felder=(), rand_auslauf=True, flaeche=None, kontur=None, stein_max=None, flaeche_neigung=None, kontur_tol=None):
    """stein_max (30.11.2026, tools/turm_vektor.py): Relief auf Putzniveau +- stein_max begrenzt (Raster nur Steinoberflaeche, Gestalt = Vektorkoerper);
    18.12.2026: stein_max darf ein Paar (unten, oben) sein, z. B. (-0,10, +0,15) = V3-Klemme (fassaden_kette, RCPARK_STEIN_V3WEG);
    16.12.2026: Mitte der Kappung = kappung_mitte (Steinlage, wenn ein Steinraster die Schicht traegt).
    flaeche (21.11.2026): gemessener Abstand der Koerperflaeche zur Wandebene (m, + = aussen) - das Relief sitzt dann auf DIESER Flaeche statt auf der
    Ausgleichsebene des Netzes (trend). Grund: Schwabentor-Fotosteine lagen mit trend 0,24-0,5 m HINTER der korrigierten Wand (Netzebene -0,39/-0,51 m, Wand
    nach Abweichungsschleife -0,15 m) - Eckquader im Beleg, im Modell unsichtbar.
    kontur (26.11.2026): None = Hoehenschichten aus Vektorkonturen mit Guard + Fallback (Modulkopf), ausser OHNE_RELIEF_KONTUR=1; False = Zellraster (alter Stand).
    flaeche_neigung (29.11.2026): (m, u_ref) - die gebaute Wand steht schraeg zur Wandebene (Grundkoerper aus Fotokanten, fassaden_kette.koerper_flaeche_neigung):
    Flaeche w = flaeche + m (u - u_ref); die Konturschichten werden wie beim Trend um diese Neigung geschert. None = parallel (bisher)."""
    if flaeche is not None: trend = False
    from manifold3d import Manifold, Mesh
    Z = np.load(npz); rel = Z["rel"].astype(np.float64) * faktor; H, W = rel.shape; a = Z["a"]; t = Z["t"]; n = Z["n"]; u0, z0, px = float(Z["u0"]), float(Z["z0"]), float(Z["px"])
    ii, jj = np.mgrid[0:H, 0:W]; niv = float(Z["putz_niveau_m"]) if "putz_niveau_m" in Z.files else 0.0      # Putzniveau (tools/relief_putz.py): Bauteilfelder im Putz liegen auf DIESER Hoehe, sonst zeichnet sich das Feld als Rechteck ab
    if stein_max is not None:                                            # 30.11.2026 (turm_vektor, Rezept V3 "Raster nur Steinoberflaeche"): Hoehenbild nur als flache Struktur
        mz_ = np.isfinite(rel) & (rel != 0.0)                                # um das Putz-/Wandniveau +- stein_max; tiefer/hoeher = Bauteil (Vektor) oder fehlt - nie Kontur/Flaechensprung aus dem Raster
        c_, _ = kappung_mitte(Z, rel, mz_)
        if isinstance(stein_max, (tuple, list)):                          # 18.12.2026 (RCPARK_STEIN_V3WEG): (unten, oben) = V3-Klemme; (unten, oben, sym) = V3-Klemme NUR
            lo_, hi_ = float(stein_max[0]), float(stein_max[1])             # auf Steinzellen (stein_id > 0, quader_raster), alle anderen (Putz, Netzrest) +- sym wie bisher
            if len(stein_max) > 2:
                st_ = (np.asarray(Z["stein_id"]) > 0) if "stein_id" in Z.files and np.shape(Z["stein_id"]) == rel.shape else np.zeros(rel.shape, bool)
                lo_ = np.where(st_, lo_, -float(stein_max[2])); hi_ = np.where(st_, hi_, float(stein_max[2]))
        else: lo_, hi_ = -float(stein_max), float(stein_max)
        rel = np.where(mz_, np.clip(rel, c_ + lo_, c_ + hi_), rel)
    for f0, f1, g0, g1 in null_felder:                                   # Felder (u0, u1, z0, z1), in denen der Generator selbst ein scharfes Bauteil baut: Relief dort 0
        rel[(u0 + (jj + 0.5) * px >= f0) & (u0 + (jj + 0.5) * px <= f1) & (z0 + (H - 1 - ii + 0.5) * px >= g0) & (z0 + (H - 1 - ii + 0.5) * px <= g1)] = niv
    tief = np.zeros((H, W), bool)
    for f0, f1, g0, g1 in tief_felder:                                   # Felder, vor die ein FEINERER Einsatz gesetzt wird (tools/relief_mischen.py): Platte dort ganz zurueck, sonst fuellt sie dessen Fugen
        tief |= (u0 + (jj + 0.5) * px >= f0) & (u0 + (jj + 0.5) * px <= f1) & (z0 + (H - 1 - ii + 0.5) * px >= g0) & (z0 + (H - 1 - ii + 0.5) * px <= g1)
    rand = np.minimum.reduce([ii, jj, H - 1 - ii, W - 1 - jj]); rel = (np.where((np.asarray(Z["stein_id"]) > 0) if "stein_id" in Z.files and np.shape(Z["stein_id"]) == rel.shape else False, rel, rel * np.clip(rand / 2.0, 0, 1))
                                                                       if rand_auslauf == "nicht_stein" else rel * np.clip(rand / 2.0, 0, 1) if rand_auslauf else rel)   # 18.12.: 'nicht_stein' = Auslauf nur auf Putz/Netzrest (V3-Weg: Steine bis an den Kachelrand, Putz ohne Stufe am Monofeldrand)        # Rand auf 0 auslaufen (nicht bei Feineinsaetzen vor einem groben Relief: dort gab der Auslauf eine Linie quer ueber den Putz)
    ebene = (0.0, 0.0, 0.0)
    if trend:                                                             # 15.11.2026: Wandanzug/Lage der Netzflaeche wieder aufschlagen (Nutzerbild: Wolke stand 0,15-0,3 m VOR der Modellfassade)
        tu, tz = [float(v) for v in Z["trend_je_m"]]; rel = rel + float(Z["ebene_abstand_m"]) + versatz + tu * (jj + 0.5) * px - tz * (ii + 0.5) * px   # d(u, z) der Ausgleichsebene; ii laeuft nach unten
        ebene = (float(Z["ebene_abstand_m"]) + versatz - tu * u0 - tz * (z0 + H * px), tu, tz)      # dieselbe Ebene als d = e0 + eu u + ez z (fuer die Scherung der Konturschichten)
    if flaeche is not None: rel = rel - niv + float(flaeche)                # Putz genau auf der Koerperflaeche, Steine davor
    if flaeche is not None and flaeche_neigung:                           # 29.11.2026 (Grundkoerper aus Fotokanten R3): gebaute Wand schraeg zur Wandebene -> Relief folgt ihr
        m_n, u_ref = (float(v) for v in flaeche_neigung); rel = rel + m_n * (u0 + (jj + 0.5) * px - u_ref); ebene = (-m_n * u_ref, m_n, 0.0)   # flaeche gilt bei u_ref (Median der Sonden)
    # sockel: Platte steht ueberall etwas vor der Wandebene - deckungsgleiche Flaechen mit der Wand ergeben Splitter (STL nicht wasserdicht, 656 Koerper)
    rel[tief] = -tiefe + 0.01; unten = tief | (rel <= -tiefe + 0.01); rel = np.maximum(rel, -tiefe + 0.01) + sockel; u = u0 + (jj + 0.5) * px; z = z0 + (H - 1 - ii + 0.5) * px
    if kontur is None: kontur = os.environ.get("OHNE_RELIEF_KONTUR") != "1"
    st_k = (np.asarray(Z["stein_id"]) > 0) if "stein_id" in Z.files and np.shape(Z["stein_id"]) == rel.shape else None
    if kontur_tol is not None and (st_k is None or not st_k.any()): kontur_tol = None      # 18.12.: feine Schichten nur, wo Steine sind (Putzwand w05/w07 bleibt in der alten Stufung)
    if kontur:                                                            # 26.11.2026: Raster nie als Gestalt - Hoehenschichten aus Vektorkonturen, Guard, Fallback = Zellraster unten
        try: mk, info = _koerper_kontur(rel, unten, ebene, a, t, n, u0, z0, px, tiefe, -tiefe + 0.01 + sockel, tol=None if kontur_tol is None else min(float(kontur_tol), px),
                                        grob=None if kontur_tol is None else ~st_k)   # 18.12.: V3-Weg feinere Schichten (dz = tol/2) nur auf Steinzellen
        except Exception as ex: mk, info = None, dict(ok=False, grund=f"Fehler {type(ex).__name__}: {str(ex)[:160]}")
        aufruf = dict(tiefe=tiefe, trend=bool(trend), versatz=versatz, flaeche=None if flaeche is None else round(float(flaeche), 4), rand_auslauf=bool(rand_auslauf),
                      null_felder=[list(map(float, x)) for x in null_felder], tief_felder=[list(map(float, x)) for x in tief_felder], faktor=faktor, sockel=sockel)
        KONTUR_BERICHT.append(dict(npz=os.path.basename(str(npz)), aufruf=aufruf, **info))
        if mk is not None: return mk
        print(f"    relief_kontur {os.path.basename(str(npz))}: FALLBACK Zellraster ({info.get('grund')}) - Aufruf {json.dumps(aufruf)}", flush=True)
    def P(d): return np.c_[(a[0] + u * t[0] + d * n[0]).ravel(), (a[1] + u * t[1] + d * n[1]).ravel(), z.ravel()]
    V = np.r_[P(rel), P(np.full_like(rel, -tiefe))]; N = H * W; idx = (ii * W + jj)
    q00, q01, q10, q11 = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel()
    F = [np.c_[q00, q10, q01], np.c_[q01, q10, q11], np.c_[q00 + N, q01 + N, q10 + N], np.c_[q01 + N, q11 + N, q10 + N]]
    ring = np.r_[idx[0, :-1], idx[:-1, -1], idx[-1, :0:-1], idx[:0:-1, 0]]; r2 = np.roll(ring, -1)                      # Rand im Uhrzeigersinn (von aussen gesehen)
    F += [np.c_[ring, r2, ring + N], np.c_[r2, r2 + N, ring + N]]; F = np.vstack(F).astype(np.uint32)
    m = Manifold(Mesh(vert_properties=V.astype(np.float32), tri_verts=F))
    if m.volume() < 0: m = Manifold(Mesh(vert_properties=V.astype(np.float32), tri_verts=F[:, ::-1].copy()))
    return m


def flaeche_raster(Z, sehne=0.01, ra=None):
    """Erhabene Zeichenflaeche (manifold3d CrossSection, m um die Scheibenmitte, x = +u, y = +z) der RASTER-Variante: Vektorkonturen der Zeichenmaske
    (kontur_xy/kontur_n aus tools/uhren_wandbild.py) + Randwulst an den gemessenen Kreisen (Breite d_min). None ohne Konturen. (29.11.2026 aus koerper_uhr gezogen,
    damit tools/uhr_variante.py Raster und Vektor mit derselben Druckbar-Pruefung misst.)
    ra (04.12.2026, Uhr EIN Mass): Aussenradius aus der Massliste (JSON d_aussen/2) fuer den Randwulst; None = npz d_aussen/2 (alter Aufruf, uhr_variante)."""
    if "kontur_xy" not in Z.files: return None
    from manifold3d import CrossSection as CS, FillRule
    xy = Z["kontur_xy"].astype(np.float64); nn = Z["kontur_n"].astype(int); P = np.split(xy, np.cumsum(nn)[:-1])
    ra, ri = (0.5 * float(Z["d_aussen"]) if ra is None else float(ra)), 0.5 * float(Z["d_innen"]); dm = float(Z["d_min"])
    kr = lambda r: CS.circle(r, max(64, int(np.ceil(np.pi / np.arccos(max(1 - sehne / r, -1.0))))))
    G = CS([p for p in P if len(p) >= 3], FillRule.EvenOdd) + (kr(ra) - kr(ra - dm))
    if bool(Z["wulst_innen"]): G = G + (kr(ri + 0.5 * dm) - kr(max(ri - 0.5 * dm, 0.01)))
    return G


def koerper_uhr(npz, tiefe=0.06, flaeche=0.0, sockel=0.005, sehne=0.01, G=None, ra=None, Gz=None, h_zeiger=None, d_zeiger=None, r_achse=None, platten=None):
    """ZIFFERBLATT AUS VEKTORKONTUREN (25.11.2026, Nutzer: Uhr der Kette "verrauscht, ein bisschen verpixelt"). Liest die Konturen aus tools/uhren_wandbild.py
    (kontur_xy/kontur_n: Polygone in m um die Scheibenmitte, Loecher gerade/ungerade) und baut dieselbe Hoehenordnung wie koerper() auf dem Hoehenfeld -
    Ring bis w_ring, Innenfeld bis w_feld, Zeichen + hoch, Randwulst an den gemessenen Kreisen (Breite d_min) - aber als senkrecht extrudierte glatte Flaechen
    statt Zellstufen. Jedes Zeichen steht auf dem Ring bzw. Feld (1 cm eingebunden): nichts schwebt. Kreise mit Sehnenfehler <= 'sehne' (m).
    G (29.11.2026): fertige Zeichenflaeche (CrossSection, m um die Scheibenmitte, x = +u) statt der Konturen - Vektor-Baukasten aus bauteile.zifferblatt_vektor_flaeche.
    ra (04.12.2026, Uhr EIN Mass - Auftrag Uebernahme foto_suche): Aussenradius aus der Massliste (bauteile.uhren_aus_json: JSON d_aussen/2) treibt Basis UND
    Randwulst; der npz-Radius ist dann nur noch Rahmen der Zeichenflaeche (Textur). Vorher: Basis kr(npz d/2), Wulst ring(ra - d_min, ra), Scheibe JSON d ->
    sichtbarer Rand = min(npz d, JSON d, 2 ra), eine Masskorrektur nach oben war wirkungslos (Test tools/test_uhr_ein_mass.py). None = npz (alter Aufruf).
    Gz/h_zeiger (16.12.2026 P-N, Sichtpruefung k200237: Zeiger lagen IN der Blattflaeche, im Foto stehen sie davor): Zeigerflaeche (bauteile.zifferblatt_vektor_flaeche
    teil="zeiger") als EIGENE Platte der Dicke d_zeiger (Standard d_min des npz = druckbare Mindestdicke), Vorderkante h_zeiger m vor der Vorderkante des
    Randwulsts (= Ebene des in den Rohfotos gemessenen Aussenkreises; h aus uhren_wandbild.zeigerebene_aus_parallaxe). Eine Achse (Radius r_achse, mind. d_min/2)
    von der Feldflaeche bis in die Platte traegt den Zeiger - Druckmerkmal: Zeiger freitragend an der Nabenachse, Luft darunter h_zeiger - d_zeiger.
    platten (17.12.2026 P-N, zwei Zeigerebenen): Liste (G, h) - je Zeiger (bauteile.zifferblatt_vektor_flaeche teil="stunde"/"minute") eine Platte der Dicke
    d_zeiger mit Vorderkante h vor dem Randwulst (uhren_wandbild.zeiger_ebenen_ergaenzen); EINE Achse von der Feldflaeche bis in die vorderste Platte traegt alle
    (jede Platte enthaelt die Nabenscheibe). Ersetzt Gz/h_zeiger.
    Rueckgabe manifold3d.Manifold im Fassadenrahmen (a, t, n) oder None (keine Konturen im npz bzw. OHNE_KONTUR=1 -> Aufrufer nimmt koerper())."""
    Z = np.load(npz)
    if G is None and ("kontur_xy" not in Z.files or os.environ.get("OHNE_KONTUR") == "1"): return None
    from manifold3d import Manifold, CrossSection as CS
    a, t, n = Z["a"], Z["t"], Z["n"]; px = float(Z["px"]); S = 0.5 * Z["rel"].shape[0] * px; uc, zc = float(Z["u0"]) + S, float(Z["z0"]) + S
    ra, ri = (0.5 * float(Z["d_aussen"]) if ra is None else float(ra)), 0.5 * float(Z["d_innen"]); dm = float(Z["d_min"]); ho = float(Z["hoch"])
    hR = float(Z["w_ring"]) + flaeche + sockel; hF = float(Z["w_feld"]) + flaeche + sockel; e = 0.01
    kr = lambda r: CS.circle(r, max(64, int(np.ceil(np.pi / np.arccos(max(1 - sehne / r, -1.0))))))
    basis = kr(ra).extrude(hR + tiefe).translate((0, 0, -tiefe)) - kr(ri).extrude(hR - hF + 1.0).translate((0, 0, hF))
    # G (29.11.2026): erhabene Zeichenflaeche von aussen (Vektor-Baukasten bauteile.zifferblatt_vektor_flaeche), sonst Raster-Konturen (flaeche_raster)
    G = flaeche_raster(Z, sehne, ra=ra) if G is None else G + (kr(ra) - kr(ra - dm))
    Gr = (G ^ kr(ra)) - kr(ri); Gf = G ^ kr(ri)
    m = basis + Gr.extrude(ho + e).translate((0, 0, hR - e)) + Gf.extrude(ho + e).translate((0, 0, hF - e))
    pl_ = [(G_, float(h_)) for G_, h_ in (platten or []) if G_ is not None and h_ is not None and float(h_) > 0]
    if not pl_ and Gz is not None and h_zeiger is not None and float(h_zeiger) > 0: pl_ = [(Gz, float(h_zeiger))]
    if pl_:
        dz = float(d_zeiger) if d_zeiger else dm; ra_ = max(float(r_achse or 0.0), 0.5 * dm); z_achse = hF
        for G_, h_ in pl_:
            zf = hR + ho + h_; z0 = max(zf - dz, hF + ho); z_achse = max(z_achse, z0)
            m = m + (G_ ^ kr(ra)).extrude(zf - z0).translate((0, 0, z0))
        m = m + kr(ra_).extrude(z_achse - hF + 2 * e).translate((0, 0, hF - e))
    tl = m.decompose()                                                    # Ring- und Feldteil teilen sich den Innenkreis -> Splitter ohne Volumen (STL nicht sauber) weg
    if len(tl) > 1: m = Manifold.compose([p for p in tl if p.volume() > 1e-9])
    T = np.array([[t[0], 0.0, n[0], a[0] + uc * t[0]], [t[1], 0.0, n[1], a[1] + uc * t[1]], [0.0, 1.0, 0.0, zc]])
    return m.transform(T)


def main():
    import cv2
    ap = argparse.ArgumentParser(); ap.add_argument("netz"); ap.add_argument("aus"); ap.add_argument("--ecke_a", nargs=2, type=float, required=True); ap.add_argument("--ecke_b", nargs=2, type=float, required=True)
    ap.add_argument("--aussen", nargs=2, type=float, required=True); ap.add_argument("--feld", nargs=4, type=float, required=True); ap.add_argument("--px", type=float, default=0.04)
    ap.add_argument("--klemme", nargs=2, type=float, default=[-0.08, 0.15]); ap.add_argument("--band", type=float, default=0.6, help="Suchtiefe +- um die Ebene (m); fuer Auskragungen/Erker groesser waehlen"); a = ap.parse_args()
    A = np.array(a.ecke_a); B = np.array(a.ecke_b); t = (B - A) / np.linalg.norm(B - A); n = np.array([t[1], -t[0]]); n = n if (np.array(a.aussen) - A) @ n > 0 else -n
    u0, u1, z0, z1 = a.feld; px = a.px; W = int(round((u1 - u0) / px)); H = int(round((z1 - z0) / px))
    if a.netz == "-":                                                    # 16.11.2026: Wand ohne Netz (kein SfM-Foto sieht sie) - leeres Relief als Traeger fuer relief_putz.py / steine_aus_foto.py mit einem kalibrierten Einzelfoto
        os.makedirs(os.path.dirname(os.path.abspath(a.aus)), exist_ok=True)
        np.savez_compressed(a.aus, rel=np.zeros((H, W), np.float32), a=A, t=t, n=n, u0=u0, z0=z0, px=px, oeffnung=np.zeros((H, W), bool), lochanteil=1.0, lochanteil_roh=1.0, hub_p5_p95=0.0, ebene_abstand_m=0.0, trend_je_m=np.zeros(2))
        print(f"{os.path.basename(a.aus)}: leeres Relief {W}x{H} (kein Netz)"); return
    Z = np.load(a.netz); tri = Z["V"].astype(np.float64)[Z["F"]]; c = tri.mean(1); uu = (c[:, :2] - A) @ t; dd = (c[:, :2] - A) @ n
    hi_ = (uu > u0) & (uu < u1) & (dd < -a.band) & (dd > -a.band - 6.0) & (c[:, 2] > z0) & (c[:, 2] < z1)      # Netz HINTER dem Band: dort ist die Wand offen (Tor, Laube, Nische) - nicht Verdeckung
    hinten = np.zeros((H, W), bool); hinten[np.clip((H - 1 - (c[hi_, 2] - z0) / px).astype(int), 0, H - 1), np.clip(((uu[hi_] - u0) / px).astype(int), 0, W - 1)] = True
    tri = tri[(uu > u0 - 0.1) & (uu < u1 + 0.1) & (np.abs(dd) < a.band) & (c[:, 2] > z0 - 0.1) & (c[:, 2] < z1 + 0.1)]
    if len(tri) < 50:                                                    # 16.11.2026 (Haertetest): Netz hat an dieser Wand nichts - sauber melden statt IndexError
        print(f"{os.path.basename(a.aus)}: Netz deckt die Wand nicht ({len(tri)} Dreiecke im Band)"); sys.exit(4)
    w = np.random.default_rng(0).dirichlet((1, 1, 1), (len(tri), 12)); P = (w[:, :, :, None] * tri[:, None, :, :]).sum(2).reshape(-1, 3)
    uu = (P[:, :2] - A) @ t; dd = (P[:, :2] - A) @ n; iu = ((uu - u0) / px).astype(int); iv = (H - 1 - (P[:, 2] - z0) / px).astype(int); g = (iu >= 0) & (iu < W) & (iv >= 0) & (iv < H)
    hm = np.full((H, W), -9, np.float32); np.maximum.at(hm, (iv[g], iu[g]), dd[g].astype(np.float32)); loch = hm < -5; roh = float(loch.mean())
    fl = cv2.dilate(hm, np.ones((3, 3), np.uint8)); hm[loch] = fl[loch]; loch = hm < -5
    yy, xx = np.mgrid[0:H, 0:W]; G = np.c_[xx[~loch], yy[~loch], np.ones((~loch).sum())]; ko = np.linalg.lstsq(G, hm[~loch], rcond=None)[0]
    rel = hm - (ko[0] * xx + ko[1] * yy + ko[2]); rel -= np.median(rel[~loch]); rel[loch] = 0.0; q5, q95 = np.percentile(rel[~loch], [5, 95]); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import projektion_verlust as _pv; _kl = _pv.klemm_statistik(rel, ~loch, a.klemme); rel = np.clip(rel, a.klemme[0], a.klemme[1])
    oeffnung = loch & cv2.morphologyEx(cv2.dilate(hinten.astype(np.uint8), np.ones((5, 5), np.uint8)), cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8)).astype(bool)   # Loch UND Netz dahinter = Oeffnung (15.11.: steine_generieren laesst sie aus)
    os.makedirs(os.path.dirname(os.path.abspath(a.aus)), exist_ok=True)
    np.savez_compressed(a.aus, rel=rel.astype(np.float32), a=A, t=t, n=n, u0=u0, z0=z0, px=px, oeffnung=oeffnung, lochanteil=float(loch.mean()), lochanteil_roh=roh, hub_p5_p95=float(q95 - q5), ebene_abstand_m=float(ko[2]),
                        trend_je_m=np.array([ko[0] / px, -ko[1] / px]))
    _pv.schreiben(a.aus, "relief_einsatz", dict(trend_cm_je_m=[round(float(ko[0] / px * 100), 2), round(float(-ko[1] / px * 100), 2)], trend_hub_m=round(float(abs(ko[0]) * W + abs(ko[1]) * H), 4), offset_m=round(float(ko[2]), 4), **_kl))   # nur Protokoll
    lx = np.gradient(rel, px, axis=1); lz = np.gradient(rel, px, axis=0); s = np.clip(0.7 - 0.5 * lx + 0.7 * lz, 0, 1); im = cv2.cvtColor((s * 255).astype(np.uint8), cv2.COLOR_GRAY2BGR); im[loch] = (0, 0, 255)
    cv2.imwrite(os.path.splitext(a.aus)[0] + ".jpg", cv2.resize(im, None, fx=3, fy=3, interpolation=cv2.INTER_NEAREST))
    print(f"{os.path.basename(a.aus)}: {W}x{H} Zellen a {px*100:.0f} cm, Loecher {loch.mean()*100:.2f} % (roh {roh*100:.1f} %), Hub p5-p95 {(q95-q5)*100:.1f} cm = {(q95-q5)*1000/87:.2f} mm bei 1:87, "
          f"Netzflaeche im Mittel {ko[2]*100:+.1f} cm vor der Ebene, Trend {ko[0]/px*100:+.1f} cm/m entlang u, {-ko[1]/px*100:+.1f} cm/m nach oben")


if __name__ == "__main__":
    main()
