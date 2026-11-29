#!/usr/bin/env python3
"""massstab_hoehe_tor.py <objekt.json> --wolke <punkte_modell.npy> [--ausrichtung SFM-AUSRICHTUNG.json] [--aus audit/massstab_hoehe.json]
MASSSTAB-TOR HOEHE: der Massstab der Ausrichtung gegen UNABHAENGIGE Hoehenproben an der DICHTEN WOLKE (25.11.2026, Befund hand_vergleich 1122zf:
Regression Kette - Hand b +2,88 %/m, HOEHEN-TOR rot k 0,965). Synonyme: Hoehenmassstab, Massstabsfehler, zu gross, zu hoch, zu breit, Traufe, Wandende,
DOM1-Dach, Massstabsprobe, Anisotropie, Hoehen-Tor-Trennung.
Verwandt/Vorlaeufer: tools/hoehe_gegen_dom1.py (Dachpixel gegen das GEBAUTE STL - in der Kette ist das Dach DOM1-geprueft gebaut bzw. von einer Dachstufe
  ersetzt, also weder Massstab noch Wolke), tools/lage_proben.py probe_oberkante (Grenzen 0,88-1,08: sieht 3 % nicht), tools/massstab_teile.py (je TEIL,
  einig()), tools/boden_dgm1.py (z-Null), tools/lot_wandneigung.py (LoD2-Waende, Kippung), tools/sfm_lod2_ausrichten.py (waehlt den Massstab).
WARUM: tools/sfm_lod2_ausrichten.py waehlt den Massstab per Punkt-zu-Flaeche-Feinfit gegen LoD2-Waende/Daecher + DGM1 (Guete = Inlier x Wandabdeckung,
  Zeilen 806-820/914). Gegenproben danach: GPS-Tor (ehrlich +-2 %, 90 % +-3,3 %), Lageproben (Oberkante +-12 %, Kamerahoehe 1,35-1,85 m, Wandfit-Toleranz) -
  keine sieht 2-4 %. Das Hoehen-Tor (DOM1) misst das gebaute Dach; sein k ist auf steilen Daechern "zu breit" ODER "zu hoch" (Kopf hoehe_gegen_dom1.py VORSICHT) -
  die Trennregel stand nur im Kopf, nicht im Code.
VERFAHREN (Quellen werden NICHT gemittelt; jede ist eine relative Abweichung e = Modell/Wahrheit - 1 mit eigenem Band):
  BODEN   z-Null der Wolke gegen DGM1 (boden_dgm1.zellen/kennzahl), c = Versatz; alle Hoehen gelten ueber diesem Boden.
  TRAUFE  je LoD2-Wand des Zielgebaeudes (lot_wandneigung.waende): Wandmodus w0 im Streifen, Fuellung je SCHRITT_M-Band (|w - w0| < WAND_DICKE_M), Wandende =
          Oberkante des letzten Bandes mit >= FUELL_ANTEIL der Fuellung von [z_oben - 6, z_oben - 2] und >= WAND_ANTEIL der Streifenpunkte (Luecken < LUECKE_M
          ueberbrueckt). e_t = Median ueber Waende (Wandende - c - z_oben(LoD2)) / z_oben. WAAGERECHTES Merkmal: eine zu breite Dachflaeche verschiebt es NICHT
          (das trennt Massstab von Dachform).
  DACH    je EBENER DOM1-Dachpixel (3x3-Rest <= EBEN_M, wie hoehe_gegen_dom1) ueber min z_oben + 1: dichteste Lage (Modus) der Wolkenpunkte (Radius 0,75 m) gegen
          die Laserebene des Pixels; dach_versatz schaetzt einen waagerechten Lageversatz t mit (dz_i = a - Gefaelle_i . t), e_d = (a - c) / Median Laserhoehe.
          Auf steilen Daechern auch Dachbreite -> nie allein ein Massstab.
  GPS     (aus der Ausrichtung, waagerecht): e_g = s_gps / s - 1, Band Z90 x ehrliche Massstabsstreuung (gps_ehrlich.mass_sd_rel).
TOLERANZEN AUS DEN DATEN (tol_traufe/tol_dach, Bloecke schwellen_herleitung): Quellgenauigkeit (LOD2_TRAUFE_M bzw. DOM1_ABS_M + LAGE_M x Dachneigung) quadratisch
  mit TOL_K x Unsicherheit des Medians (aus der Streuung der Waende/Pixel) und der Boden-Unsicherheit, + halber Bandschritt; relativ = / Hoehe.
TRENNREGEL (urteil, in Code - nicht nur im Kopf):
  Traufe UND Dach ausserhalb ihrer Baender, gleiches Vorzeichen -> 'massstab_rot' (rc 3): Zahl e_t (waagerechtes Merkmal, kein Mittel) und s_belegt = s x (1 + e_t).
  nur Dach daneben   -> 'dachform' (rc 0 fuer den Massstab, Hinweis: Dach der Wolke zu breit/hoch - Dachstufe, kein Massstab).
  nur Traufe daneben -> 'uneinig' (rc 4, kein Urteil: Wandende oder LoD2-Traufe pruefen).
  beide im Band      -> 'belegt' (rc 0). Zusaetzlich GPS: liegt e_t ausserhalb des GPS-Bandes, das GPS-Band aber um 0 -> 'anisotrop' im Text (Hoehe != Grundriss:
  Lot (tools/lot_wandneigung.py), Brennweite/Rig, Seitenteil-Massstab (tools/massstab_teile.py) pruefen).
  Kein Messwert (Wolke sieht Traufe/Dach nicht) -> 'nicht_messbar' (rc 4).
ZEILE (ergebnis_zeile): Text fuer die Kettenergebniszeile; HOEHEN-TOR (hoehe_gegen_dom1.json, mit trennung()) + diese Probe.
Test: tools/test_massstab_hoehe_tor.py. Python: tools/py (numpy/scipy; DOM1/DGM1 ueber tools/dom1_kachel.py, LoD2 ueber tools/lod2_gebaeude.py).
"""
import os, sys, json, math, time, argparse
import numpy as np

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)

SCHRITT_M = 0.1         # Bandschritt der Wandfuellung (Rechenraster)
WAND_DICKE_M = 0.3      # Punkte so nah am Wandmodus zaehlen als Wand (Wandrauhigkeit/Fugen ~0,1-0,2 m)
FUELL_ANTEIL = 0.25     # Band gilt als Wand ab 25 % der Fuellung kurz unter der LoD2-Traufe
WAND_ANTEIL = 0.5       # ... und die Wand muss das Band beherrschen (>= 50 % der Streifenpunkte; Dachueberstand/Umgang liegen davor oder dahinter)
LUECKE_M = 0.6         # Luecken (Fenster, Kabel) bis 0,6 m ueberbrueckt
SUCH_REL = 0.12         # Wandende bis z_oben x 1,12 + 2 m suchen (12 % = Grenze von lage_proben.probe_oberkante)
LOD2_TRAUFE_M = 0.4     # Genauigkeit LoD2-Traufe gegen Wolken-Wandende (s. Register)
DOM1_ABS_M = 0.3        # DOM1 Hoehengenauigkeit auf Dachflaechen (s. Register)
LAGE_M = 0.29           # Lageunschaerfe eines 1-m-Pixels (1/sqrt(12)) - Hoehenfehler x Dachneigung
EBEN_M = 0.35           # 3x3-Laserrest: ebene Dachflaeche (wie hoehe_gegen_dom1 'ruhig')
MODUS_FENSTER_M = 3.0   # Wolkenrest gegen die Laserebene nur +-3 m (Suchbereich; groesser als jeder gesuchte Massstabsfehler: 5 % von 45 m = 2,3 m)
MODUS_BIN_M = 0.1       # Histogrammschritt des Dachmodus (Rechenraster)
TOL_K = 3.0           # 3 x Unsicherheit des Medians (wie boden_dgm1.TOL_K / tauschtest)
MIN_WAENDE = 2
MIN_PIXEL = 8
Z90 = 1.645


def _kz(x):
    """Median und Unsicherheit des Medians (1,25 x 1,4826 x MAD / sqrt n)."""
    x = np.asarray(x, float); m = float(np.median(x)); mad = float(np.median(np.abs(x - m)))
    return m, 1.25 * 1.4826 * mad / math.sqrt(len(x))


def wandende(X, wand):
    """Wandende einer LoD2-Wand in der Wolke X (Modellrahmen). -> dict(id, z_lod2, z_ende, w0) oder dict(id, grund)."""
    o, d, n = (np.asarray(wand[k], float) for k in ("o", "d", "n")); u0, u1 = wand["u"]; L = u1 - u0; zo = float(wand["z_oben"])
    u = (X[:, :2] - o) @ d; w = (X[:, :2] - o) @ n; z = X[:, 2]
    m = (u > u0 + 0.15 * L) & (u < u1 - 0.15 * L) & (np.abs(w) < 2.5) & (z > 0.5 * zo) & (z < zo * (1 + SUCH_REL) + 2)
    w, z = w[m], z[m]; ref = (z > zo - 6) & (z < zo - 2)
    if ref.sum() < 50: return dict(id=wand["id"], grund=f"Wand unter der Traufe kaum gesehen ({int(ref.sum())} Punkte)")
    h, e = np.histogram(w[ref], bins=np.arange(-2.5, 2.5001, 0.05)); w0 = float(e[np.argmax(h)] + 0.025)
    nah = np.abs(w - w0) < WAND_DICKE_M; kanten = np.arange(zo - 6, zo * (1 + SUCH_REL) + 2 + 1e-9, SCHRITT_M)
    c, _ = np.histogram(z[nah], bins=kanten); ca, _ = np.histogram(z, bins=kanten); mitte = kanten[:-1] + SCHRITT_M / 2
    r = float(np.median(c[(mitte > zo - 6) & (mitte < zo - 2)]))
    if r <= 0: return dict(id=wand["id"], grund="keine Wandfuellung unter der Traufe")
    voll = (c >= FUELL_ANTEIL * r) & (c >= WAND_ANTEIL * np.maximum(ca, 1)); k0 = int(np.searchsorted(mitte, zo - 2)); letzte = None; luecke = 0.0
    for k in range(k0, len(c)):
        if voll[k]: letzte = k; luecke = 0.0
        else:
            luecke += SCHRITT_M
            if luecke > LUECKE_M + 1e-9: break
    if letzte is None: return dict(id=wand["id"], grund="Wandende unter z_oben - 2 m")
    if letzte == len(c) - 1: return dict(id=wand["id"], grund=f"Wand reicht bis an den Suchrand ({kanten[-1]:.1f} m) - kein Wandende")
    return dict(id=wand["id"], z_lod2=round(zo, 3), z_ende=round(float(kanten[letzte + 1]), 3), w0=round(w0, 2), fuellung_ref=int(r))


def dach_pixel(X, obj, waende, dom1=None, rand_m=2.0):
    """Ebene DOM1-Dachpixel (ueber min z_oben + 1, innerhalb der LoD2-Waende + rand_m) gegen die lokale Wolkenebene. dom1(E, N) -> absolute Laserhoehe.
    -> Liste dict(laser, dz, neigung)."""
    from scipy.spatial import cKDTree
    if dom1 is None:
        import dom1_kachel as DK; dom1 = lambda E, N: DK.dom1_hoehe(E, N, "dom1")
    R = obj["rahmen"]; c0 = np.array(R["mitte_utm"], float); xh, yh = np.array(R["xhat_utm"], float), np.array(R["yhat_utm"], float); g0 = float(R["gelaende"])
    zmin = min(w["z_oben"] for w in waende) + 1.0
    def innen(P2): return np.all([(P2 - np.asarray(w["o"])) @ np.asarray(w["n"]) <= rand_m for w in waende], axis=0)
    P = X[(X[:, 2] > zmin - 1.0) & innen(X[:, :2])]
    if len(P) < 100: return []
    E = c0[0] + P[:, 0] * xh[0] + P[:, 1] * yh[0]; N = c0[1] + P[:, 0] * xh[1] + P[:, 1] * yh[1]
    es = np.arange(math.floor(E.min()) - 0.5, E.max() + 1.5, 1.0); ns = np.arange(math.floor(N.min()) - 0.5, N.max() + 1.5, 1.0)
    EE, NN = np.meshgrid(es, ns, indexing="ij"); Lg = np.asarray(dom1(EE.ravel(), NN.ravel()), float).reshape(EE.shape) - g0
    G = np.c_[np.repeat([-1, 0, 1], 3), np.tile([-1, 0, 1], 3), np.ones(9)]; baum = cKDTree(np.c_[E, N]); aus = []
    for i in range(1, len(es) - 1):
        for j in range(1, len(ns) - 1):
            l = Lg[i, j]; nb = Lg[i - 1:i + 2, j - 1:j + 2].ravel()
            if not np.isfinite(l) or l < zmin or not np.isfinite(nb).all(): continue
            cf, *_ = np.linalg.lstsq(G, nb, rcond=None)
            if np.abs(G @ cf - nb).max() > EBEN_M: continue
            xm = np.array([[(es[i] - c0[0]) * xh[0] + (ns[j] - c0[1]) * xh[1], (es[i] - c0[0]) * yh[0] + (ns[j] - c0[1]) * yh[1]]])
            if not innen(xm)[0]: continue
            k = baum.query_ball_point([es[i], ns[j]], 0.75)
            if len(k) < 30: continue
            # Rest der Wolkenpunkte gegen die LASER-Ebene des Pixels; dz = dichteste Lage (Modus): Rauschsaum ueber dem Dach und Durchblicke darunter
            # (Umgang, Innenraum) verschieben den Modus nicht - ein Ebenenfit an die oberen Punkte lag 1122 je Pixel bimodal +0,1 / +1,0 m.
            r = P[k, 2] - (l + cf[0] * (E[k] - es[i]) + cf[1] * (N[k] - ns[j])); r = r[np.abs(r) < MODUS_FENSTER_M]
            if len(r) < 30: continue
            h, e = np.histogram(r, bins=np.arange(-MODUS_FENSTER_M, MODUS_FENSTER_M + 1e-9, MODUS_BIN_M)); h = np.convolve(h, np.ones(3), "same")
            mo = float(e[np.argmax(h)] + MODUS_BIN_M / 2); nahe = r[np.abs(r - mo) < 2 * MODUS_BIN_M]
            gx = float(cf[0] * xh[0] + cf[1] * xh[1]); gy = float(cf[0] * yh[0] + cf[1] * yh[1])         # Gefaelle im Modellrahmen (x, y)
            aus.append(dict(laser=round(float(l), 3), dz=round(float(np.median(nahe)), 3), neigung=round(float(math.hypot(cf[0], cf[1])), 3), gx=round(gx, 3), gy=round(gy, 3), punkte=int(len(r))))
    return aus


def boden(X, obj, hoehe=None):
    """z-Null der Wolke gegen DGM1 (tools/boden_dgm1.py; hoehe(E, N, art) ersetzbar) -> (c, unsicherheit, quelle)."""
    import boden_dgm1 as BD
    k = BD.kennzahl([z for _, _, z in BD.zellen(X[np.abs(X[:, 2]) < 15.0], obj, hoehe=hoehe)])
    if not k: return 0.0, BD.TOL_M, f"ANNAHME: z-Null 0 +- {BD.TOL_M} m (boden_dgm1: zu wenig offene Zellen)"
    return float(k["versatz_m"]), float(math.hypot(BD.DGM1_ABS_M, k["unsicherheit_m"])), f"boden_dgm1 {k['n']} Zellen, Versatz {k['versatz_m']:+.3f} m"


def tol_traufe(dz, u_boden):
    """Toleranz der Traufprobe (m) aus den Daten -> (tol, quelle)."""
    m, u = _kz(dz); t = math.sqrt(LOD2_TRAUFE_M ** 2 + (TOL_K * u) ** 2 + u_boden ** 2) + SCHRITT_M / 2
    return t, f"sqrt(LoD2-Traufe {LOD2_TRAUFE_M}^2 + ({TOL_K:g} x {u:.3f} aus {len(dz)} Waenden)^2 + Boden {u_boden:.3f}^2) + Schritt/2"


def dach_versatz(dach):
    """Hoehenabweichung des Wolkendachs OHNE waagerechten Lageversatz: dz_i = a - grad_i . t (robust, Huber-IRLS). Ein waagerechter Versatz t (Ausrichtung
    +-0,3-1 m) gibt auf gegenueberliegenden Dachflaechen Abweichungen mit ENTGEGENGESETZTEM Vorzeichen (1122: +-0,9 m je Flaeche), Massstab/Dachbreite auf allen
    Flaechen dasselbe Vorzeichen -> a. Trennbar nur, wenn die Gefaellerichtungen den Kreis aufspannen (Rang 3, Eigenwert >= 0,1); sonst Median.
    -> (a, unsicherheit, t oder None, reste)."""
    dz = np.array([x["dz"] for x in dach], float); g = np.array([[x.get("gx", 0.0), x.get("gy", 0.0)] for x in dach], float)
    A = np.c_[np.ones(len(dz)), -g]; ev = np.linalg.eigvalsh(np.cov(g.T)) if len(dz) > 3 else np.zeros(2)
    if len(dz) < MIN_PIXEL or ev.min() < 0.1:
        m, u = _kz(dz); return m, u, None, dz - m
    w = np.ones(len(dz)); p = np.zeros(3)
    for _ in range(6):
        p, *_ = np.linalg.lstsq(A * w[:, None], dz * w, rcond=None); r = dz - A @ p; s = max(1.4826 * float(np.median(np.abs(r))), 0.05); w = 1 / np.maximum(1, np.abs(r) / (1.5 * s))
    r = dz - A @ p; u = 1.25 * 1.4826 * float(np.median(np.abs(r - np.median(r)))) / math.sqrt(len(dz))
    return float(p[0]), u, [float(p[1]), float(p[2])], r


def tol_dach(u, n, neigung, u_boden, versatz_geloest):
    """Toleranz der Dachprobe (m) aus den Daten. Lageterm (LAGE_M x Neigung) nur, wenn der waagerechte Versatz nicht mitgeschaetzt ist."""
    ng = float(np.median(neigung)); lage = 0.0 if versatz_geloest else LAGE_M * ng; t = math.sqrt(DOM1_ABS_M ** 2 + lage ** 2 + (TOL_K * u) ** 2 + u_boden ** 2)
    return t, f"sqrt(DOM1 {DOM1_ABS_M}^2 + (Lage {lage:.2f})^2 + ({TOL_K:g} x {u:.3f} aus {n} Pixeln)^2 + Boden {u_boden:.3f}^2)"


def urteil(traufe, dach, c=0.0, u_boden=0.0, s=None, gps=None):
    """TRENNREGEL. traufe = Liste wandende(); dach = Liste dach_pixel(); c/u_boden = z-Null; s = gewaehlter Massstab (SfM-Einheiten/m); gps = dict(s, sd_rel).
    -> dict(urteil, rc, e_traufe, e_dach, e_gps, s_belegt, meldung, schwellen_herleitung)."""
    import schwellen_beleg as SB
    aus = dict(werkzeug="massstab_hoehe_tor.py", boden_m=round(c, 3), boden_unsicherheit_m=round(u_boden, 3), schwellen_herleitung=[])
    t = [x for x in traufe if "z_ende" in x]; e_t = e_d = None; tr = dr = False
    if len(t) >= MIN_WAENDE:
        dz = [x["z_ende"] - c - x["z_lod2"] for x in t]; mt, _ = _kz(dz); zt = float(np.median([x["z_lod2"] for x in t])); tt, tq = tol_traufe(dz, u_boden)
        e_t = mt / zt; b_t = tt / zt; tr = abs(mt) > tt
        aus["traufe"] = dict(dz_m=round(mt, 3), tol_m=round(tt, 3), e=round(e_t, 4), band=round(b_t, 4), hoehe_m=round(zt, 2), waende=t, ausserhalb=tr)
        aus["schwellen_herleitung"].append(SB.herleitung_eintrag("TOL_TRAUFE", tt, tq, LOD2_TRAUFE_M))
    else: aus["traufe"] = dict(grund=f"nur {len(t)} Waende mit Wandende (noetig {MIN_WAENDE})", waende=traufe)
    if len(dach) >= MIN_PIXEL:
        a_, ud, tv, _ = dach_versatz(dach); md = a_ - c; zd = float(np.median([x["laser"] for x in dach])); td, tq = tol_dach(ud, len(dach), [x["neigung"] for x in dach], u_boden, tv is not None)
        e_d = md / zd; b_d = td / zd; dr = abs(md) > td
        aus["dach"] = dict(dz_m=round(md, 3), tol_m=round(td, 3), e=round(e_d, 4), band=round(b_d, 4), hoehe_m=round(zd, 2), pixel=len(dach), ausserhalb=dr,
                           lageversatz_m=None if tv is None else [round(x, 2) for x in tv], median_roh_m=round(float(np.median([x["dz"] for x in dach])) - c, 3))
        aus["schwellen_herleitung"].append(SB.herleitung_eintrag("TOL_DACH", td, tq, DOM1_ABS_M))
    else: aus["dach"] = dict(grund=f"nur {len(dach)} ebene DOM1-Dachpixel mit Wolke (noetig {MIN_PIXEL})", pixel=len(dach))
    e_g = None
    if s and gps and gps.get("s") and gps.get("sd_rel"):
        e_g = gps["s"] / s - 1; aus["gps"] = dict(e=round(e_g, 4), band=round(Z90 * gps["sd_rel"], 4), s_gps=gps["s"])
    pz = lambda e: f"{100 * e:+.1f} %"
    if e_t is None and e_d is None: u, rc, txt = "nicht_messbar", 4, "Traufe und Dach in der Wolke nicht messbar"
    elif e_t is None: u, rc, txt = ("nicht_messbar", 4, f"nur Dach messbar ({pz(e_d)}), Traufe fehlt - Dachbreite und Massstab nicht trennbar")
    elif tr and dr and e_d is not None and np.sign(e_t) == np.sign(e_d):
        u, rc, txt = "massstab_rot", 3, f"MASSSTAB ROT: Traufe {pz(e_t)} (+-{100 * aus['traufe']['band']:.1f} %) UND Dach {pz(e_d)} (+-{100 * aus['dach']['band']:.1f} %) gegen LoD2/DOM1"
    elif tr: u, rc, txt = "uneinig", 4, f"TRAUFE {pz(e_t)} daneben, Dach " + (f"{pz(e_d)} im Band" if e_d is not None else "nicht messbar") + " - kein Massstabsurteil (Wandende/LoD2-Traufe pruefen)"
    elif dr: u, rc, txt = "dachform", 0, f"Massstab belegt (Traufe {pz(e_t)}), Wolkendach {pz(e_d)} daneben = DACHFORM/-BREITE, kein Massstab"
    else: u, rc, txt = "belegt", 0, f"Massstab belegt: Traufe {pz(e_t)}" + (f", Dach {pz(e_d)}" if e_d is not None else "") + " im Band"
    if s and e_t is not None:
        aus["s_gewaehlt"] = round(s, 6); aus["s_belegt"] = round(s * (1 + e_t), 6) if u == "massstab_rot" else round(s, 6)
        if u == "massstab_rot": txt += f" -> s {s:.5f} statt belegt {aus['s_belegt']:.5f} SfM-Einheiten/m (aus der Traufe, kein Mittel)"
    if e_g is not None and e_t is not None:
        bg = aus["gps"]["band"]; bt = aus["traufe"]["band"]
        if abs(e_t - e_g) > math.hypot(bg, bt): txt += f"; ANISOTROP? Hoehe {pz(e_t)} gegen GPS-Grundriss {pz(e_g)} (+-{100 * bg:.1f} %) - Lot/Brennweite/Seitenteil-Massstab pruefen"; aus["anisotrop"] = True
        else: txt += f"; GPS-Grundriss {pz(e_g)} (+-{100 * bg:.1f} %) vertraeglich"; aus["anisotrop"] = False
    aus.update(urteil=u, rc=rc, e_traufe=None if e_t is None else round(e_t, 4), e_dach=None if e_d is None else round(e_d, 4), e_gps=None if e_g is None else round(e_g, 4), meldung=txt)
    return aus


def dach_veto_laden(audit):
    """Block flaeche_foto.dom1_veto aus audit/dach_profil.json (tools/dachflaeche_aus_umriss.py veto_block: Wolkenurteil der Dachstufe, Rahmenversatz) oder None."""
    p = os.path.join(audit, "dach_profil.json")
    if not os.path.isfile(p): return None
    try: return (json.load(open(p)).get("flaeche_foto") or {}).get("dom1_veto")
    except Exception: return None


def trennung(modell_dz_m, modell_tol_m, wolke_bericht, dach_veto=None):
    """TRENNREGEL fuer das HOEHEN-TOR am GEBAUTEN Modell (hoehe_gegen_dom1): Modelldach - Laser modell_dz_m gegen die Wolkenprobe dieses Werkzeugs.
    dach_veto: optional Block flaeche_foto.dom1_veto (dach_veto_laden) - Wolkenurteil der Dachstufe.
    -> dict(art, text). art: 'bestanden', 'massstab', 'bau_dach' (Wolke liegt am Laser, das gebaute Dach nicht), 'dachform_wolke', 'offen' (keine Wolkenprobe),
    'konflikt_foto_laser' (Massstabprobe sieht die Wolke am Laser, die Dachstufe sah sie an der Fotoflaeche - Wolkenurteile uneinig, kein Bauauftrag; nur Dach UNTER dem Laser),
    'dach_ueber_laser' (ROT: Dach ueber dem Laser > Toleranz, auch bei Wolkenkonflikt - 29.11.2026)."""
    if abs(modell_dz_m) <= modell_tol_m: return dict(art="bestanden", text="Modelldach am Laser")
    wb = wolke_bericht or {}; u = wb.get("urteil")
    if u is None: return dict(art="offen", text=f"Modelldach {modell_dz_m:+.2f} m - Trennung OFFEN (keine Traufe-/Wolkenprobe audit/massstab_hoehe.json): k ist KEIN Massstab")
    if u == "massstab_rot":
        return dict(art="massstab", text=f"Modelldach {modell_dz_m:+.2f} m; Wolke: Traufe {100 * wb.get('e_traufe', 0):+.1f} % UND Dach {100 * (wb.get('e_dach') or 0):+.1f} % -> MASSSTAB (belegt s {wb.get('s_belegt')})")
    wdach = wb.get("dach") or {}; wd = wdach.get("dz_m")
    if u == "dachform": return dict(art="dachform_wolke", text=f"Modelldach {modell_dz_m:+.2f} m, schon die Wolke {wd:+.2f} m (Traufe passt) - DACHFORM/-BREITE, kein Massstab")
    if wd is None or wdach.get("ausserhalb"): return dict(art="offen", text=f"Modelldach {modell_dz_m:+.2f} m - Wolkenprobe ohne Dachurteil ({u}: {wb.get('meldung')}) - k ist KEIN Massstab")
    # 28.11.2026 (Kette 1128i, HOEHEN-TOR +1,67 m): die Massstabprobe sah die Wolke am Laser (+0,12 m, erst NACH 0,73 m waagerechtem Lageversatz; roh +0,44), die
    # Dachstufe (dachflaeche_aus_umriss.veto_block) dagegen 'Wolke stuetzt das Foto' und hielt die Fotoflaeche gegen das DOM1-Veto. Gemessen am Seitenprofil der
    # Kettenwolke an den 57 Torpixeln: Foto - Wolke +0,46 m, Wolke - Laser +1,01 m (je Seite +0,3/+1,6/+1,0/+1,1) - der groessere Teil ist KEIN Baufehler,
    # sondern Foto+Wolke gegen Laser. Zwei Wolkenurteile, die sich widersprechen, duerfen nicht als 'Dachstufe weicht ab' gemeldet werden (sonst schiebt der
    # naechste Auftrag das Dach an den Laser = DOM1 als Gestalt, OBERSTE REGEL).
    kv = (dach_veto or {}).get("knoten") or {}; kw = kv.get("wolke") or {}
    if kw.get("urteil") in ("foto", "widerspruch"):
        rv = kv.get("rahmen_versatz") or {}
        rvt = f"; Fotoflaeche - Laser als reiner Hoehenversatz dz {rv['dz_m']:+.2f} m (Rest rms {rv.get('rms_m')} m)" if rv.get("dz_m") is not None else ""
        kt = (f"Massstabprobe: Wolke {wd:+.2f} m am Laser ({u}, Lageversatz {wdach.get('lageversatz_m')}), "
              f"Dachstufe: Wolkenurteil '{kw['urteil']}' ({kw.get('text', '')[-60:]}){rvt}")
        # 29.11.2026 (Stand 032940/1129b: Modell - Laser +1,25 m, Fotozug = Laserform + 1,14 m, lief als 'konflikt' durch): ein Dach UEBER dem Laser ausserhalb der
        # Toleranz des Hoehen-Tors ist ROT - der Laser darf die HOEHE belegen (OBERSTE REGEL: Lage-Veto, Hoehe, Gegenprobe), der Wolkenkonflikt entschuldigt es nicht.
        # Ursache (Sichthuelle >= Koerper in dach_aus_fotos/dachflaeche, oder Kamerarahmen/Massstab k) bleibt zu klaeren; kein Wert von Hand.
        if modell_dz_m > modell_tol_m:
            return dict(art="dach_ueber_laser", text=f"ROT DACH UEBER LASER: Modelldach {modell_dz_m:+.2f} m > {modell_tol_m:.2f} m; {kt} -> Gestalt aus Fotos, HOEHE gegen den "
                        f"Laser falsch (Sichthuelle zu hoch oder Kamerarahmen) - Ursache klaeren, nicht als Konflikt durchlassen")
        return dict(art="konflikt_foto_laser", text=f"Modelldach {modell_dz_m:+.2f} m; {kt} -> WOLKENURTEILE UNEINIG: Foto+Wolke gegen Laser - Ursache klaeren "
                    f"(Kamera-/Wolkenlage am Dach), Dach NICHT an den Laser schieben (DOM1 keine Gestalt)")
    return dict(art="bau_dach", text=f"Modelldach {modell_dz_m:+.2f} m, Wolke {wd:+.2f} m (+-{wdach.get('tol_m')}) am Laser ({u}) - die DACHSTUFE des Baus weicht ab, nicht der Massstab")


def bericht_laden(audit):
    """audit/massstab_hoehe.json, wenn er zur AKTUELLEN Wolke und Ausrichtung gehoert (beide nicht neuer als der Bericht); sonst None (Trennung 'offen')."""
    p = os.path.join(audit, "massstab_hoehe.json")
    if not os.path.isfile(p): return None
    try: b = json.load(open(p))
    except Exception: return None
    t = os.path.getmtime(p)
    for q in (b.get("wolke"), b.get("ausrichtung")):
        if q and os.path.isfile(q) and os.path.getmtime(q) > t: return None
    return b


def ergebnis_zeile(audit, seit=None):
    """Teil der Kettenergebniszeile: Massstab-Tor (audit/massstab_hoehe.json) + Hoehen-Tor (audit/hoehe_gegen_dom1.json mit 'trennung'), nur Berichte seit 'seit'."""
    def lade(n):
        p = os.path.join(audit, n)
        try: return json.load(open(p)) if os.path.isfile(p) and (seit is None or os.path.getmtime(p) >= seit) else None
        except Exception: return None
    z = []; m = lade("massstab_hoehe.json"); h = lade("hoehe_gegen_dom1.json")
    if m and m.get("rc") == 3: z.append(m.get("meldung"))
    elif m and m.get("urteil") in ("uneinig", "nicht_messbar"): z.append("MASSSTAB OHNE URTEIL: " + str(m.get("meldung")))
    if h and h.get("bestanden") is False:
        tr = h.get("trennung") or {}; z.append(f"HOEHEN-TOR ROT ({tr.get('art', 'ohne Trennung')}): " + str(tr.get("text") or f"Modell - Laser {h.get('median_modell_minus_laser_m')} m"))
    elif h and h.get("urteil") == "kein_urteil": z.append("HOEHEN-TOR OHNE URTEIL: " + str(h.get("grund")))      # 25.11.2026: vorher still (kein Bericht, rc 0)
    return " - ".join(x for x in z if x)


def pruefen(X, obj, au=None, hoehe=None, waende=None):
    """Alles: X Wolke (Modellrahmen), au = SFM-AUSRICHTUNG (Massstab s, GPS-Anker), hoehe(E, N, art 'dom1'/'dgm1') ersetzbar (Test), waende = lot_wandneigung.waende."""
    import lot_wandneigung as LW
    W = waende if waende is not None else LW.waende(obj)
    if not W: return dict(werkzeug="massstab_hoehe_tor.py", urteil="nicht_messbar", rc=4, meldung="kein LoD2-Zielgebaeude (Waende)")
    c, ub, bq = boden(X, obj, hoehe); tr = [wandende(X, w) for w in W]
    da = dach_pixel(X, obj, W, dom1=None if hoehe is None else (lambda E, N: hoehe(E, N, "dom1")))
    s = gps = None
    if au:
        t = au.get("transformation") or {}; s = t.get("s"); ga = t.get("gps_anker") or {}; ge = t.get("gps_ehrlich") or {}
        if ga.get("s") and ge.get("mass_sd_rel"): gps = dict(s=ga["s"], sd_rel=ge["mass_sd_rel"])
    e = urteil(tr, da, c, ub, s, gps); e["boden_quelle"] = bq; return e


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1]); ap.add_argument("objekt"); ap.add_argument("--wolke", required=True); ap.add_argument("--ausrichtung")
    ap.add_argument("--aus"); a = ap.parse_args(argv)
    obj = json.load(open(a.objekt)); X = np.asarray(np.load(a.wolke, mmap_mode="r"), np.float32).astype(float)
    au = json.load(open(a.ausrichtung)) if a.ausrichtung and os.path.isfile(a.ausrichtung) else None
    e = pruefen(X, obj, au); e.update(wolke=os.path.abspath(a.wolke), ausrichtung=os.path.abspath(a.ausrichtung) if a.ausrichtung else None, zeit=time.strftime("%Y-%m-%d %H:%M:%S"))
    aus = a.aus or os.path.join(os.path.dirname(os.path.abspath(a.objekt)), "audit", "massstab_hoehe.json"); os.makedirs(os.path.dirname(aus), exist_ok=True)
    json.dump(e, open(aus, "w"), indent=1, ensure_ascii=False, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
    print("MASSSTAB-TOR HOEHE:", e["meldung"], "->", aus); return e["rc"]


if __name__ == "__main__": sys.exit(main())
