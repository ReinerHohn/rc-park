#!/usr/bin/env python3
"""dach_wandbild.py - DACH ALS WANDBILD: je Dachseite ein entzerrtes Bild (Abwicklung ueber das GEMESSENE Profil) aus vielen Fotos + Tiefe je Zelle
(Ebenen-Sweep entlang der Flaechennormalen) -> Relief (Gauben, Aufbauten), Ziegelreihen-Abstand -> Bauplan-JSON. 28.11.2026.
Verwandt: tools/flaeche_ortho.py (Wandbild beliebiger Flaechen, gleiche Kamera-/Projektionslogik - hier wiederverwendet), tools/fassade_ortho.py (senkrechte Fassaden),
tools/foto_dachreihen.py (Reihenabstand Biberschwanz per Autokorrelation, Einzelfoto), tools/gauben_ortho.py (Gauben-Dreiecke auf der Dachebene aus Stabilitaetskarten),
tools/fassade_tiefe.py (Tiefe je Zelle an Fassaden), tools/dachflaeche_aus_umriss.py (liefert Profil/Traufring/Fuss = Flaechenlage).
Vorlaeufer: gauben_ortho.py (9.11., Ebene aus Kantengitter, nur Gauben-Schablonen), foto_dachreihen.py (12.11., nur Reihenperiode). Neu: Abwicklung ueber das
gemessene Profil statt fester Ebene, Tiefe je Zelle per Sweep, alle Seiten, alle registrierten Kameras (auch Handy/Zusatz ueber kamera.bild_datei).

Anlass (Nutzer 28.11.: "Das Dach soll so aussehen wie in echt. Das ist doch die Methode."): Hauptdach war glatte Pyramide/Wolkentreppe ohne Ziegel/Gauben.
KERNMETHODE: WANDBILD = BAUPLAN - die Flaeche aus vielen Fotos entzerren, Tiefe je Zelle, Gestalt daraus; keine Musterteile; zaehlen nur am Foto.

Flaechenlage (nur Messwerte aus audit/dach_profil.json, Block flaeche_foto): Achse, Traufring [z, u0, u1, v0, v1] im Rahmen o/d/n, Fuss (halb, z_fuss),
Profil c (bzw. Familie 'gerade' -> c = 0). Ringe wie bauteile.flaeche_aus_foto (dachflaeche_aus_umriss.ringe). Seite k = Kante k..k+1 der Ringe,
Namen nach Aussennormale im Rahmen: '+d', '-d', '+n', '-n' (keine Himmelsrichtung - Seitennamen nur aus Konvention).
ABWICKLUNG je Seite: X(u, s) = M(s) + u e. M(s) = Kantenmitte, s = Bogenlaenge entlang M (Traufe -> Fuss), e = Einheitsrichtung der Ringkante, u in Metern.
Fuer ebene Seiten exakt laengentreu; bei gekruemmtem Profil laengentreu, solange e ueber die Hoehe gleich bleibt (Zylinderflaeche, abwickelbar).
VERZERRUNGS-GUARD: Scherung = Winkel zwischen dM/ds und der Normalen von e (Traufring nicht mittig zum Fuss), Kantenrichtungsdrehung ueber die Hoehe;
> MAX_SCHER_GRAD -> Seite 'verzerrt' gemeldet (Wandbild bleibt, Masse in u nur bis dahin). GRENZE: doppelt gekruemmte Flaechen (Helm mit gewoelbten Graten,
Zwiebel) sind NICHT abwickelbar - dafuer flaeche_ortho typ 'rotation'.
FOTOS je Seite: Vorrat = Blickwinkel zur Normalen < --max-winkel, im Bild, m/px < --max-mpp; seit 03.12.2026 waehlt tools/fotowahl.py daraus die --n-fotos
besten (scharf relativ zum Satz, frei laut Stoermaske, m/px <= --zelle; vorher Rang cos/mpp ohne Schaerfe). Wandbild = Median.
TIEFE je Zelle: Versatz w entlang der Aussennormalen in --sweep (m); je w Hochpass-Grauwerte der Fotos an X + w N; Kosten = mittlere absolute Abweichung vom Median
ueber die Fotos (MAD); Tiefe = argmin, Guete = 1 - Kosten_min / Median(Kosten). Nur Zellen mit >= MIN_FOTOS Fotos.
RELIEF (Bauplan): Tiefe geglaettet; zusammenhaengende Gebiete mit Tiefe > max(RELIEF_MIN, 3 x Rauschen) und Flaeche >= RELIEF_FLAECHE -> Kandidat (u, s, Hoehe),
'gauben' nur mit Guete >= GUETE_MIN. ZIEGELREIHEN: Hochpass-Wandbild ueber u gemittelt -> Autokorrelation entlang s -> erste Spitze in [0,08, 0,6] m, Staerke.
Ausgabe (--aus, Standard audit/dach_wandbild): wandbild_<seite>.png, tiefe_<seite>.png (Farbe), abdeckung_<seite>.png, neben_<seite>.jpg (Wandbild | bestes Foto
mit Flaechenumriss), dach_wandbild.json {seiten: {seite: {kameras, blickwinkel_median, m_px_median, verzerrung, tiefe {...}, relief [...], ziegelreihen {...}}}}.
Aufruf: dach_wandbild.py <objekt.json> [--profil P] [--aus A] [--zelle 0.04] [--n-fotos 10] [--root R] [--seiten +d,-n]
rc 0 = mind. eine Seite mit Wandbild, 3 = kein gueltiges Dachprofil/keine Fotos. Umgebung: numpy/OpenCV (CPU), Speicher ~ n_fotos x Zellen x Sweep x 4 Byte.
"""
import os, sys, json, math, argparse
import numpy as np, cv2

HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
MIN_FOTOS = 3
MAX_SCHER_GRAD = 5.0      # Scherung der Abwicklung, ab der die Seite als verzerrt gemeldet wird (5 Grad = 9 cm auf 1 m Querweg)
RELIEF_MIN = 0.15         # m - kleiner ist im H0-Modell (1:87 -> 1,7 mm) als Relief kaum sichtbar und im Sweep Rauschen
RELIEF_FLAECHE = 0.25     # m^2 - kleinste Gaube/Aufbau
GUETE_MIN = 0.15
HP_SIGMA_M = 0.25         # Hochpass fuer den Sweep: Helligkeitsverlauf ueber 25 cm entfernen
SWEEP_FEIN_M = 0.0        # Bandpass-Untergrenze (m); 0,08 m getestet 28.11.: Rauschen 0,21-0,28 -> 0,34-0,43 m (schlechter), daher aus


def seiten_geometrie(D, n_ringe=40):
    """-> Liste dict(name, M (n,3) Kantenmitten Traufe->Fuss, e (n,3) Kantenrichtungen, L (n,) Kantenlaengen, s (n,) Bogenlaenge) je Seite aus flaeche_foto."""
    import dachflaeche_aus_umriss as DU
    F = D.get("flaeche_foto") or {}
    tr, A, zf = F.get("traufring"), F.get("achse"), F.get("z_fuss") or F.get("z_fuss_knick")
    if not (tr and A and zf and F.get("fuss")): return []
    o, d, n = (np.asarray(D[k], float)[:2] for k in ("o", "d", "n")); A = np.asarray(A, float)[:2]
    c = 0.0 if F.get("familie") == "gerade" or not F.get("gueltig") else float(F.get("c") or 0.0)
    th = F["fuss"].get("theta"); fuss = (A, float(F["fuss"]["halb"]), th)
    R = np.array(DU.ringe((o, d, n, tr[1], tr[2], tr[3], tr[4]), fuss, float(tr[0]), float(zf), c, n=n_ringe))       # (n_ringe+1, 4, 3)
    out = []
    for k in range(4):
        P0, P1 = R[:, k], R[:, (k + 1) % 4]; M = (P0 + P1) / 2; ev = P1 - P0; L = np.linalg.norm(ev, axis=1); e = ev / np.maximum(L[:, None], 1e-9)
        nrm = np.cross(e[0], M[-1] - M[0]); nrm /= max(np.linalg.norm(nrm), 1e-9)
        if nrm @ np.r_[M[0][:2] - A, 0.0] < 0: e, P0, P1 = -e, P1, P0                  # u laeuft so, dass e x (Traufe->Fuss) nach aussen zeigt
        mh = M[0][:2] - A; mh /= max(np.linalg.norm(mh), 1e-9)
        name = ("+d" if mh @ d > 0 else "-d") if abs(mh @ d) >= abs(mh @ n) else ("+n" if mh @ n > 0 else "-n")
        s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(M, axis=0), axis=1))]
        out.append(dict(name=name, M=M, e=e, L=L, s=s, c=c))
    return out


def verzerrung(G):
    """Scherung (Grad) = groesster Winkel zwischen dM/ds und der Ebene senkrecht zu e; Drehung = groesster Winkel zwischen e(Traufe) und e(s)."""
    dM = np.diff(G["M"], axis=0); dM /= np.maximum(np.linalg.norm(dM, axis=1)[:, None], 1e-9); e = G["e"][:-1]
    scher = float(np.degrees(np.arcsin(np.clip(np.abs((dM * e).sum(1)), 0, 1))).max())
    dreh = float(np.degrees(np.arccos(np.clip((G["e"] * G["e"][0]).sum(1), -1, 1))).max())
    return dict(scherung_grad=round(scher, 2), kantendrehung_grad=round(dreh, 2), abwickelbar=bool(dreh < 1.0), verzerrt=bool(scher > MAX_SCHER_GRAD or dreh > MAX_SCHER_GRAD),
                hoehe_bogen_m=round(float(G["s"][-1]), 3), sehne_m=round(float(np.linalg.norm(G["M"][-1] - G["M"][0])), 3))


def raster(G, zelle):
    """Zellen (u, s) -> 3D-Punkt X, Normale N, Maske innerhalb der Flaeche (|u| <= L(s)/2)."""
    S = G["s"][-1]; L0 = float(G["L"].max()); us = np.arange(-L0 / 2 + zelle / 2, L0 / 2, zelle); ss = np.arange(zelle / 2, S, zelle)
    Uu, Ss = np.meshgrid(us, ss)                                                    # Zeile = s (0 = Traufe unten im Bild -> spaeter flippen), Spalte = u
    M = np.stack([np.interp(Ss, G["s"], G["M"][:, i]) for i in range(3)], -1); e = np.stack([np.interp(Ss, G["s"], G["e"][:, i]) for i in range(3)], -1)
    e /= np.linalg.norm(e, axis=-1, keepdims=True); X = M + Uu[..., None] * e; Lh = np.interp(Ss, G["s"], G["L"]) / 2
    dM = np.gradient(M, axis=0); N = np.cross(e, dM); N /= np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-9)
    innen = np.abs(Uu) <= Lh
    return X, N, innen, us, ss


def kameras_vorrat(X, N, innen, cams, FO, a):
    """GEOMETRISCHER VORRAT (bis 03.12.2026 'fotos_waehlen', damals schon die Wahl): Kameras, die >= 25 % der Seitenzellen im Bild, vor der Flaeche
    (Blick < --max-winkel) und feiner als --max-mpp sehen; Rang cos/mpp x Anteil. -> [(rang, name, blick_grad, m_px)], bester zuerst."""
    Xi, Ni = X[innen][::37], N[innen][::37]; wahl = []
    for nr, (c, pf) in cams.items():
        px, z, C = FO.projektion(Xi, c); v = C[None] - Xi; dist = np.linalg.norm(v, axis=1); cw = (v * Ni).sum(1) / np.maximum(dist, 1e-9)
        W, H = (c["bild"] if c.get("bild") else (c["cx"] * 2, c["cy"] * 2)); mpp = dist / (c["f_px"] * np.maximum(cw, 1e-3))
        ok = (cw > math.cos(math.radians(a.max_winkel))) & (z > 1) & (px[:, 0] >= 0) & (px[:, 0] < W) & (px[:, 1] >= 0) & (px[:, 1] < H) & (mpp < a.max_mpp)
        if ok.mean() < 0.25: continue
        wahl.append((float(np.median(cw[ok] / mpp[ok])) * ok.mean(), nr, float(np.degrees(np.arccos(np.median(cw[ok])))), float(np.median(mpp[ok]))))
    wahl.sort(reverse=True); return wahl


FOTOWAHL_AN = os.environ.get("RCPARK_DACHWB_FOTOWAHL", "1") != "0"


def seite_zone(G):
    """Dachseite -> Flaechenzone der Fotowahl (mittlere Ebene): Ursprung Traufmitte, eu = Kantenrichtung, ez = Traufe -> Fuss (Sehne), en = Aussennormale."""
    import fotowahl as FW
    M0, M1 = G["M"][0], G["M"][-1]; ez = (M1 - M0) / max(float(np.linalg.norm(M1 - M0)), 1e-9); eu = G["e"].mean(0)
    eu = eu - (eu @ ez) * ez; en = np.cross(eu, ez)
    if en @ np.cross(G["e"][0], M1 - M0) < 0: en = -en
    L = float(G["L"].max()); return FW.zone_achsen(M0, eu, ez, en, -L / 2, L / 2, 0.0, float(np.linalg.norm(M1 - M0)), -0.5, 0.5, 0.0)


def fotos_fuer_seite(G, X, N, innen, cams, FO, a, objektname=None):
    """03.12.2026 EINE FOTOWAHL (tools/fotowahl.py, Waechter tools/test_eine_fotowahl.py): Vorrat (kameras_vorrat) -> fotowahl.vorrat_waehlen auf der Seite
    (seite_zone) mit Schaerfe relativ zum Satz, Stoermaske, Kamera-Lage; Aufloesung bis zum Rechenraster der Stufe (--zelle). Vorher: nur Geometrie, Rang cos/mpp.
    -> (wahl [(rang, name, blick_grad, m_px)] in der Reihenfolge der Fotowahl, aus {name: Grund})."""
    import fotowahl as FW
    vor = kameras_vorrat(X, N, innen, cams, FO, a)
    if not FOTOWAHL_AN: return vor, {}
    try: kams = {nr: FW.Kam.aus_kdatei(nr, cams[nr][0]) for _, nr, _, _ in vor}
    except Exception as e:
        print(f"  WARNUNG Fotowahl dach_wandbild {G['name']}: Kameras ({type(e).__name__}: {e}) - alter Weg (nur Geometrie)", flush=True); return vor, {}
    r = FW.vorrat_waehlen([w[1] for w in vor], kams, seite_zone(G), FW.bild_lader(kams, lambda nr: cams[nr][1]),
                          FW.masken_lader(kams, objektname) if objektname else None, n=a.n_fotos, quelle=f"dach_wandbild {G['name']}", aufl_max_m=a.zelle,
                          schaerfe_m_rel=FW.SCHAERFE_REL)   # Median-Wandbild im Raster --zelle
    if r["fehler"]: return vor, {}
    V = {w[1]: w for w in vor}
    return [V[nr] for nr in r["fotos"]], r["aus"]


def bild_laden(pf, c, maxseite=2400):
    im = cv2.imread(pf, cv2.IMREAD_GRAYSCALE)
    if im is None: return None, 1.0
    W = (c["bild"][0] if c.get("bild") else c["cx"] * 2); s0 = im.shape[1] / float(W)                  # Bild evtl. in anderer Groesse als die K-Datei
    s1 = min(1.0, maxseite / max(im.shape)); im = cv2.resize(im, None, fx=s1, fy=s1, interpolation=cv2.INTER_AREA) if s1 < 1 else im
    return im.astype(np.float32), s0 * s1


def abtasten(im, px):
    out = np.full(len(px), np.nan, np.float32); ok = (px[:, 0] >= 0) & (px[:, 0] < im.shape[1] - 1) & (px[:, 1] >= 0) & (px[:, 1] < im.shape[0] - 1)
    if ok.any():
        idx = np.where(ok)[0]
        for s_ in range(0, len(idx), 30000):
            j = idx[s_:s_ + 30000]; out[j] = cv2.remap(im, px[j, 0].reshape(1, -1).astype(np.float32), px[j, 1].reshape(1, -1).astype(np.float32), cv2.INTER_LINEAR)[0]
    return out


def ziegelreihen(img, innen, zelle):
    g = np.where(innen, img, np.nan); m = np.nanmean(g, axis=1); ok = np.isfinite(m)
    if ok.sum() < 20: return dict(gueltig=False, grund="zu wenig Zeilen")
    p = np.interp(np.arange(len(m)), np.where(ok)[0], m[ok]); p = p - np.convolve(p, np.ones(9) / 9, "same"); p -= p.mean()
    ac = np.correlate(p, p, "full")[len(p) - 1:]; ac /= max(ac[0], 1e-9); lo, hi = max(2, int(0.08 / zelle)), min(len(ac) - 1, int(0.6 / zelle))
    pk = [i for i in range(lo, hi) if ac[i] > ac[i - 1] and ac[i] >= ac[i + 1]]
    if not pk: return dict(gueltig=False, grund="keine Periode")
    i = max(pk, key=lambda k: ac[k]); return dict(gueltig=bool(ac[i] > 0.2), periode_m=round(i * zelle, 3), staerke=round(float(ac[i]), 2),
                                                  grund=None if ac[i] > 0.2 else "Periode schwach (< 0,2) - Aufloesung/Licht reicht nicht")


def relief(tiefe, guete, n_f, us, ss, zelle):
    t = np.where(np.isfinite(tiefe), tiefe, 0.0); t = cv2.GaussianBlur(t.astype(np.float32), (0, 0), max(1.0, 0.1 / zelle))
    ok = np.isfinite(tiefe) & (n_f >= MIN_FOTOS)
    if ok.sum() < 50: return [], None
    rausch = float(np.median(np.abs(t[ok] - np.median(t[ok])))) * 1.4826; schw = max(RELIEF_MIN, 3 * rausch)
    mask = (ok & (t > np.median(t[ok]) + schw)).astype(np.uint8); n, lab, st, _ = cv2.connectedComponentsWithStats(mask, 8); out = []
    for i in range(1, n):
        fl = st[i, cv2.CC_STAT_AREA] * zelle * zelle
        if fl < RELIEF_FLAECHE: continue
        m = lab == i; x0, y0, w_, h_ = st[i, :4]; g = float(np.nanmedian(guete[m]))
        out.append(dict(u=[round(float(us[x0]), 2), round(float(us[min(x0 + w_ - 1, len(us) - 1)]), 2)], s=[round(float(ss[y0]), 2), round(float(ss[min(y0 + h_ - 1, len(ss) - 1)]), 2)],
                        flaeche_m2=round(fl, 2), hoehe_m=round(float(np.percentile(t[m], 90) - np.median(t[ok])), 2), guete=round(g, 2), art="aufbau" if g >= GUETE_MIN else "unsicher"))
    return out, dict(rauschen_m=round(rausch, 3), schwelle_m=round(schw, 3))


def seite_rechnen(G, cams, FO, a, aus, objektname=None):
    X, N, innen, us, ss = raster(G, a.zelle); V = verzerrung(G); wahl, fw_aus = fotos_fuer_seite(G, X, N, innen, cams, FO, a, objektname)
    erg = dict(verzerrung=V, kameras_sehen=len(wahl) + len(fw_aus), kameras_gewaehlt=len(wahl), raster=[len(ss), len(us)], zelle=a.zelle,
               fotowahl_aus=fw_aus)
    if len(wahl) < MIN_FOTOS: erg.update(gueltig=False, grund=f"nur {len(wahl)} Fotos sehen die Seite"); return erg
    wahl = wahl[:a.n_fotos]; erg.update(fotos=[w[1] for w in wahl], blickwinkel_median=round(float(np.median([w[2] for w in wahl])), 1), m_px_median=round(float(np.median([w[3] for w in wahl])), 4))
    Xi, Ni = X[innen], N[innen]; sweep = np.arange(a.sweep[0], a.sweep[1] + 1e-9, a.sweep[2]); K = len(wahl); n = len(Xi)
    roh = np.full((K, n), np.nan, np.float32); hp = np.full((len(sweep), K, n), np.nan, np.float32); bestes = None
    for k, (_, nr, _, _) in enumerate(wahl):
        c, pf = cams[nr]; im, sk = bild_laden(pf, c)
        if im is None: continue
        px_m = max(wahl[k][3] / sk, 1e-4); sig = max(1.0, HP_SIGMA_M / px_m)
        # BANDPASS fuer den Sweep: Ziegel (Periode ~ 0,1-0,2 m) wiederholen sich -> Mehrdeutigkeit um eine Ziegelreihe; Gauben/Aufbauten sind > 0,5 m.
        # Feinstruktur unter SWEEP_FEIN_M ausblenden (Ziegelreihen bleiben im Wandbild 'roh' erhalten).
        imh = (cv2.GaussianBlur(im, (0, 0), SWEEP_FEIN_M / px_m) if SWEEP_FEIN_M > 0 else im) - cv2.GaussianBlur(im, (0, 0), sig)
        for j, w in enumerate(sweep):
            px, z, C = FO.projektion(Xi + w * Ni, c); px = px * sk
            v = C[None] - Xi; vis = ((v * Ni).sum(1) > 0) & (z > 1)
            smp = abtasten(imh, px); smp[~vis] = np.nan; hp[j, k] = smp
            if abs(w) < 1e-9: r_ = abtasten(im, px); r_[~vis] = np.nan; roh[k] = r_
        if bestes is None: bestes = (nr, pf, c)
    with np.errstate(all="ignore"):
        # BELICHTUNG je Foto angleichen (Drohne im Schatten 17, Gegenlicht 206 auf derselben Flaeche): robuste z-Werte je Foto (Median/IQR ueber die Flaeche),
        # sonst gewinnt im Median das dunkelste Fotopaar. Fuer den Sweep ebenso je Foto (Hochpass-Kontrast verschieden).
        for k in range(K):
            if np.isfinite(roh[k]).sum() > 100:
                q1, q2, q3 = np.nanpercentile(roh[k], [25, 50, 75]); roh[k] = (roh[k] - q2) / max(q3 - q1, 1.0) * 40 + 128
            sk_ = np.nanpercentile(np.abs(hp[:, k]), 75) if np.isfinite(hp[:, k]).any() else 1.0; hp[:, k] /= max(float(sk_), 1e-3)
        n_f = np.isfinite(roh).sum(0); img = np.nanmedian(roh, 0)
        med = np.nanmedian(hp, 1); kosten = np.nanmean(np.abs(hp - med[:, None]), 1); kosten[:, n_f < MIN_FOTOS] = np.nan
        jbest = np.nanargmin(np.where(np.isfinite(kosten), kosten, np.inf), 0); kmin = kosten[jbest, np.arange(n)]; kmed = np.nanmedian(kosten, 0)
        tiefe = sweep[jbest].astype(np.float32); tiefe[~np.isfinite(kmin)] = np.nan; guete = 1 - kmin / np.maximum(kmed, 1e-6)
    def voll(v, f=np.nan): o = np.full(innen.shape, f, np.float32); o[innen] = v; return o
    IMG, TI, GU, NF = voll(img), voll(tiefe), voll(guete), voll(n_f, 0)
    nm = G["name"].replace("+", "p").replace("-", "m")
    w8 = np.clip(np.nan_to_num(IMG, nan=0), 0, 255).astype(np.uint8)[::-1]; cv2.imwrite(os.path.join(aus, f"wandbild_{nm}.png"), w8)       # Traufe unten
    tf = np.clip((np.nan_to_num(TI, nan=a.sweep[0]) - a.sweep[0]) / (a.sweep[1] - a.sweep[0]) * 255, 0, 255).astype(np.uint8)
    tc = cv2.applyColorMap(tf, cv2.COLORMAP_TURBO); tc[~innen | ~np.isfinite(TI)] = 40; cv2.imwrite(os.path.join(aus, f"tiefe_{nm}.png"), tc[::-1])
    cv2.imwrite(os.path.join(aus, f"abdeckung_{nm}.png"), np.clip(NF * 25, 0, 255).astype(np.uint8)[::-1])
    rel, rstat = relief(TI, GU, NF, us, ss, a.zelle); zr = ziegelreihen(IMG, innen & (NF >= MIN_FOTOS), a.zelle)
    ok = innen & (NF >= MIN_FOTOS)
    erg.update(gueltig=True, abgedeckt_mind3=round(float(ok.sum() / max(innen.sum(), 1)), 3), tiefe=dict(median_m=round(float(np.nanmedian(TI[ok])), 3) if ok.any() else None,
               guete_median=round(float(np.nanmedian(GU[ok])), 3) if ok.any() else None, **(rstat or {})), relief=rel, ziegelreihen=zr)
    try: neben_bild(os.path.join(aus, f"neben_{nm}.jpg"), w8, bestes, G, FO)
    except Exception as ex: erg["neben_fehler"] = str(ex)
    return erg


def neben_bild(pfad, w8, bestes, G, FO, h=700):
    nr, pf, c = bestes; im = cv2.imread(pf); _, sk = bild_laden(pf, c, maxseite=10 ** 6)
    P = np.r_[[G["M"][0] - G["e"][0] * G["L"][0] / 2, G["M"][0] + G["e"][0] * G["L"][0] / 2, G["M"][-1] + G["e"][-1] * G["L"][-1] / 2, G["M"][-1] - G["e"][-1] * G["L"][-1] / 2]]
    px, _, _ = FO.projektion(P, c); px = (px * sk).astype(np.int32); x0, y0 = np.maximum(px.min(0) - 150, 0); x1, y1 = px.max(0) + 150
    cv2.polylines(im, [px.reshape(-1, 1, 2)], True, (0, 0, 255), max(2, im.shape[1] // 800)); cr = im[y0:y1, x0:x1]
    if cr.size == 0: cr = im
    a_ = cv2.resize(cv2.cvtColor(w8, cv2.COLOR_GRAY2BGR), (max(1, int(w8.shape[1] * h / w8.shape[0])), h)); b_ = cv2.resize(cr, (max(1, int(cr.shape[1] * h / cr.shape[0])), h))
    out = np.concatenate([a_, np.full((h, 10, 3), 255, np.uint8), b_], 1)
    cv2.putText(out, f"Dachseite {G['name']} entzerrt (Median)", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2)
    cv2.putText(out, f"Foto {nr[-28:]}", (a_.shape[1] + 20, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2); cv2.imwrite(pfad, out, [cv2.IMWRITE_JPEG_QUALITY, 85])


def main(argv=None):
    import flaeche_ortho as FO
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--profil"); ap.add_argument("--aus"); ap.add_argument("--zelle", type=float, default=0.04)
    ap.add_argument("--n-fotos", type=int, default=10); ap.add_argument("--max-winkel", type=float, default=75.0); ap.add_argument("--max-mpp", type=float, default=0.06)
    ap.add_argument("--sweep", type=lambda s: [float(x) for x in s.split(",")], default=[-0.4, 0.8, 0.05], help="von,bis,schritt (m entlang der Aussennormalen)")
    ap.add_argument("--root"); ap.add_argument("--seiten")
    a = ap.parse_args(argv); od = os.path.dirname(os.path.abspath(a.objekt)); pp = a.profil or os.path.join(od, "audit", "dach_profil.json")
    if a.root: FO.ROOT = a.root
    try: D = json.load(open(pp))
    except Exception: print("kein Dachprofil", pp); return 3
    GS = seiten_geometrie(D)
    if not GS: print("flaeche_foto ohne Traufring/Fuss - kein Dachwandbild"); return 3
    aus = a.aus or os.path.join(od, "audit", "dach_wandbild"); os.makedirs(aus, exist_ok=True)
    _, cams = FO.kameras_laden(a.objekt); print(f"{len(cams)} Kameras, Profil c {GS[0]['c']} ({(D.get('flaeche_foto') or {}).get('familie')}), Seiten {[g['name'] for g in GS]}", flush=True)
    B = dict(quelle="tools/dach_wandbild.py", profil=pp, familie=(D.get("flaeche_foto") or {}).get("familie"), profil_form=((D.get("flaeche_foto") or {}).get("profil_form") or {}).get("form"),
             flaeche_gueltig=bool((D.get("flaeche_foto") or {}).get("gueltig")), seiten={})
    for G in GS:
        if a.seiten and G["name"] not in a.seiten.split(","): continue
        e = seite_rechnen(G, cams, FO, a, aus, os.path.basename(od)); B["seiten"][G["name"]] = e
        print(f"  Seite {G['name']}: {e.get('kameras_sehen')} Kameras sehen sie, genutzt {len(e.get('fotos', []))}, Blick {e.get('blickwinkel_median')} Grad, {e.get('m_px_median')} m/px, "
              f"Verzerrung {e['verzerrung']}, >=3 Fotos {e.get('abgedeckt_mind3')}, Tiefe {e.get('tiefe')}, Relief {len(e.get('relief') or [])}, Ziegel {e.get('ziegelreihen')} {e.get('grund') or ''}", flush=True)
    json.dump(B, open(os.path.join(aus, "dach_wandbild.json"), "w"), indent=1, ensure_ascii=False); print("->", os.path.join(aus, "dach_wandbild.json"))
    return 0 if any(e.get("gueltig") for e in B["seiten"].values()) else 3


if __name__ == "__main__": sys.exit(main())
