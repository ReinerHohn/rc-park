#!/usr/bin/env python3
"""laibung_aus_fotos.py - LAIBUNGSTIEFE von Fenstern aus der seitlich sichtbaren Laibung in Schraegfotos (21.11.2026 spaet, Kettenstufe 'bauplan' nach nischen_fenster).

Anlass (Schwabentor f00, Nutzer/Koordinator: "im Foto 113231 dunkle, tief zurueckliegende Oeffnungen, im Modell feine Rillen"): der Ebenen-Sweep misst im Fenster
nichts (Laden ohne Textur: 70 % der 'guten' Zellen +1,8..+2,4 m VOR der Wand; ausserdem endet sein Bereich 0,4 m hinter der Wand), darum stand dort ANNAHME 0,12 m.
GEOMETRIE (KERNMETHODE: Masse aus Fotokanten + SfM-Kameras, >= 3 Fotos): das Einzelfoto-Ortho (fassade_ortho --einzeln) legt jedes Foto auf die Modellflaeche s(u,z)
(relief_fNN.png). Ein Wandpunkt u in der Oeffnung zeigt, was der Kamerastrahl dahinter trifft: den Laden (Ebene w = -T) oder - auf der von der Kamera ABGEWANDTEN
Seite - die Laibung. Die Ladenkante b erscheint im Ortho bei
      u_obs = b - k (T + s),   k = (u_kante - C_u) / C_w   (C = Kamerazentrum in Wandkoordinaten, s < 0 = Modellflaeche hinter der Wand)
also  y := u_obs + k s = b - k T  ->  Gerade in k, Steigung -T (genutzt EXAKT ohne Cw >> T: Y = C_u + kappa C_w = b - kappa T, kappa = (u_obs - C_u)/(C_w - s)). Je Foto: Kante = staerkster Hell-Dunkel-Sprung (Median ueber die Zeilen zwischen Sohlbank+0,3 und
Kaempfer-0,1) auf der abgewandten Seite (k > 0: rechts, dunkel -> hell; k < 0: links). Gemeinsame Ausgleichsgerade (T gemeinsam, Hinterkante je Seite),
zwei Runden Ausreisser > 3 MAD (mind. 3 cm) heraus, Bootstrap-Streuung.
22.11.2026 (Kettenlauf 1121v, KREISFALL): die Einzelfoto-Orthos liegen auf dem Modell des vorigen Laufs; hat das den Fensterkasten schon, klebt die Kante an dessen
Naht (T 4,68 statt 0,8). Darum Vorrang: das Suchfeld wird DIREKT aus dem Foto auf eine flache Ebene abgetastet (foto_feld; Sichtpruefung aus dem Einzelortho ausserhalb
des Kastens), das Ortho ist nur Rueckfall (--ohne_foto erzwingt ihn). Test: tools/test_kette_kreis_orthos.py.
Gilt nur mit >= --min_fotos Fotos, k-Spanne >= --k_spanne, 0 < T < 3 m und Streuung <= 25 % von T; sonst bleibt der Eintrag unveraendert.
Ausgabe: fenster_auto.json (je gemessenem Fenster 'laibung' {tiefe_ab_wand, fotos, k_spanne, streuung} und 'tiefe' = Laibung ab Nischengrund bzw. Wand,
'tiefe_quelle'), Bericht laibung_aus_fotos.json, Bild laibung_<fid>.jpg (y gegen k je Fenster).
Aufruf: laibung_aus_fotos.py <fenster_auto.json> <fassade_fein-ordner> <objekt.json> [--nur f00] [--aus ordner]
rc 0 = mindestens ein Fenster gemessen, 3 = keins (nichts geaendert).
NACHTRAG 24.11.2026 (WEG_HAND_ZU_KETTE Punkt 2, Nutzer "Alle Masse muessen aus Fotos kommen"): auch die NISCHENTIEFE (Eintraege mit 'nische') wird so gemessen
 (nische_messen: Suchfeld zwischen Oeffnung und Nischenkante, bereich_nische; beide Hell/Dunkel-Richtungen, Putz gegen Putz) - zuerst, weil die Fenstertiefe
 ab dem Nischengrund zaehlt. T der Nische gilt ab der WAND (T ab Ebene + Relief s im Ring um die Nische; trennt sich die Hinterkante nicht
 von der Vorderkante, < 3 cm: kein Mass, Kopie 1122 f00). Ersetzt nur eine ANNAHME-Tiefe (nischen_fenster), eine Sweep-Messung bleibt (Fotowert steht in nische.laibung). Test: test_nische_annahme.py.
NACHTRAG 25.11.2026 (Kette 1122zd f00: Fensterlaibungen 1,05 m "ab Wand" gemessen, gebaut 1,41 m hinter der Fassadenebene): die Gerade Y = C_u + kappa C_w misst T
 ab der Ebene w = 0 (Fassadenebene des Wandbilds), bauteile.fenster_aus_json schneidet aber ab der GESETZTEN Wand (schleife_korrekturen 'wandversatz' aus
 wandlage_fotokanten, Schwabentor f00 -0,362) -> jede Laibung 0,36 m zu tief. Jetzt rechnet die Gerade in der Bauebene: Y = C_u + kappa (C_w - w_bezug)
 (wand_bezug: dieselbe Funktion wie der Bau, bauteile.wandversatz_fassade), T gilt ab der gesetzten Wand - fuer Fenster UND Nische. Test: test_nische_wandbezug.py.
NACHTRAG 27.11.2026 (Handvergleich Kette 1122zm: 'rundbogenfenster' einzige FALSCH-Zeile; Foto-Triangulation M-eigen__IMG_20261106_113205-001..-006):
 HOEHEN der waagerechten Kanten (Sohle = Nischengrund auf der Sohlbank, Fensterscheitel, Nischenscheitel) kamen aus dem fusionierten Wandbild und lagen zu tief:
 Sohle 23,36-23,39 statt 23,57 (Messflaeche w -0,36, Putzwand dort -0,52..-0,56: Fotos von unten zeigen jede Kante (Ebenenfehler x kappa) tiefer),
 Scheitel 24,90-24,96 statt 25,33-25,38 (Oberkante des dunklen Ladens 0,7 m tief statt Vorderkante der Sturzlaibung). Neu hoehe_messen: je Einzelfoto die Kante
 im Band (hoehen_baender) direkt aus dem Foto, Gerade Y = C_z + kappa C_w gegen kappa -> Achsabschnitt = Hoehe (unabhaengig von der Messflaeche), Steigung = Tiefe
 (muss zur Wand-/Nischenflaeche passen, sonst kein Mass: Laden-Kante wird abgelehnt). Schalter --ohne_hoehen = alter Stand. Test: test_hoehe_blickschraege.py.
"""
import sys, os, json, glob, argparse, numpy as np


def kamera_zentrum(K):
    """Kamerazentrum (Modellrahmen) aus einer K-Datei (foto_mass/foto_kalibrieren: rvec, t) - wie fassade_ortho (Cw = -R^T t - rahmen_verschiebung)."""
    import cv2
    R, _ = cv2.Rodrigues(np.array(K["rvec"], float)); return -R.T @ np.array(K["t"], float) - np.asarray(K.get("rahmen_verschiebung", [0, 0, 0]), float)


def bereich(q, k_sign, zk):
    """Suchfeld (ua, ue, za, ze) fuer die Ladenkante auf der von der Kamera abgewandten Seite oder None."""
    za, ze = q["z0"] + 0.3, zk - 0.1
    if ze - za < 0.2: return None
    ua, ue = (q["u0"] + 0.02, q["u1"] + 0.25) if k_sign > 0 else (q["u0"] - 0.25, q["u1"] - 0.02)   # ganze Breite: bei starker Schraege wandert die Kante ueber die Mitte
    return ua, ue, za, ze


def bereich_nische(qn, k_sign, zk, k=None, rand=0.02, weg=0.10, t_max=0.6):
    """24.11.2026 (WEG_HAND_ZU_KETTE Punkt 2): Suchfeld fuer die HINTERKANTE der Nischenlaibung (Nischengrund trifft Laibung) auf der abgewandten Seite: zwischen
    der Fensteroeffnung (qn['_innen'] = (u0, u1) + weg, deren Kanten sind staerker) und der Nischenvorderkante (- rand: die feste Vorderkante wandert nicht und
    gaebe T = 0). Hoehe wie bereich(). qn = Nischen-dict (u0, u1, z0, z1, bogen).
    Mit k (Blickschraege dieses Fotos): nur der Streifen, in dem die Hinterkante bei T <= t_max liegen kann (Vorderkante - |k| t_max) - Kopie 1122 f00: sonst
    gewannen die Gewaendekanten der Fensteroeffnung (T -1,06 m)."""
    za, ze = qn["z0"] + 0.3, zk - 0.1
    if ze - za < 0.2: return None
    iu0, iu1 = qn.get("_innen", (qn["u0"], qn["u0"]))
    ua, ue = (max(iu1 + weg, qn["u0"]), qn["u1"] - rand) if k_sign > 0 else (qn["u0"] + rand, min(iu0 - weg, qn["u1"]))
    if k is not None:
        sp = abs(k) * t_max + 0.03
        ua, ue = (max(ua, qn["u1"] - sp), ue) if k_sign > 0 else (ua, min(ue, qn["u0"] + sp))
    return (ua, ue, za, ze) if ue - ua >= 0.06 else None


def kante_im_feld(A, ua, c, k_sign, R=None, beide=False):
    """Staerkster Dunkel->Hell-Sprung nach aussen im Feld A (Zeilen z absteigend, Spalten u ab ua; 0 = kein Foto). R = Relief im selben Feld (mm + 10 m) oder None.
    Liefert (u_obs, Spalte, staerke) oder None. 22.11.2026 (Kettenlauf 1121v): Pixel nahe 'kein Foto' (schwarzer Verdeckungsstreifen hinter der Modell-Laibung)
    und Spalten an Relief-Stufen (Projektionsnaht am schon gebauten Fensterkasten) sind keine Kanten - beide gaben dort den staerksten Sprung (T 4,68 m)."""
    from scipy import ndimage as ndi
    import warnings
    A = A.astype(np.float32); leer = ndi.binary_dilation(A == 0, iterations=5)
    if (~leer).mean() < 0.5: return None
    gr = ndi.gaussian_filter1d(ndi.gaussian_filter(A, 1.5), 1.0, axis=1, order=1) * k_sign     # dunkel -> hell nach aussen
    if beide: gr = np.abs(gr)                                                # Nischengrund gegen Nischenlaibung: beides Putz, Hell/Dunkel je nach Licht (24.11.)
    gr[leer] = np.nan
    if R is not None and R.shape == A.shape:
        R = R.astype(np.float32); R[R == 0] = np.nan
        with np.errstate(invalid="ignore"): stufe = np.abs(np.diff(R, axis=1)) > 20.0            # > 2 cm Modellsprung zwischen Nachbarspalten
        naht = np.zeros(A.shape, bool); naht[:, 1:] |= stufe; naht[:, :-1] |= stufe
        gr[ndi.binary_dilation(naht, structure=np.ones((1, 7), bool))] = np.nan                  # +-3 Pixel um die Naht
    ok = np.isfinite(gr).sum(axis=0) >= max(3, 0.3 * gr.shape[0])                                 # Spalte braucht genug gueltige Zeilen
    if not ok.any(): return None
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning); p = np.nanmedian(gr, axis=0)
    p[~ok] = np.nan
    if not np.isfinite(p).any(): return None
    j = int(np.nanargmax(p)); return ua + (j + 0.5) * c, j, float(p[j])


def kante_messen(g, rel, rast, q, k_sign, zk, bereich_fn=None, beide=False):
    """Ladenkante im Einzelfoto-Ortho g (Graubild, 0 = kein Foto) auf der von der Kamera abgewandten Seite. Liefert (u_obs, s_dort, staerke) oder None.
    NUR Rueckfall: liegt das Ortho auf einem Modell, das den Fensterkasten schon hat, fehlt der Bildstreifen der Modell-Laibung (siehe foto_feld)."""
    u0, z1, c = rast; b = (bereich_fn or bereich)(q, k_sign, zk)
    if b is None: return None
    ua, ue, za, ze = b
    i0, i1 = int(round((z1 - ze) / c)), int(round((z1 - za) / c)); j0, j1 = int(round((ua - u0) / c)), int(round((ue - u0) / c))
    if i0 < 0 or j0 < 0 or i1 > g.shape[0] or j1 > g.shape[1]: return None
    Rf = rel[i0:i1, j0:j1] if rel is not None and rel.shape[:2] == g.shape[:2] else None
    r = kante_im_feld(g[i0:i1, j0:j1], ua, c, k_sign, Rf, beide)
    if r is None: return None
    u_obs, j, st = r; s = 0.0
    if rel is not None:
        R_ = rel[i0:i1, j0 + max(j - 2, 0):j0 + j + 3]; R_ = R_[R_ > 0]
        if R_.size: s = float(np.median(R_)) / 1000.0 - 10.0
    return u_obs, s, st


def foto_feld(im, kk, geo, b, c, s_ref):
    """22.11.2026: Suchfeld b = (ua, ue, za, ze) DIREKT aus dem Foto (Graubild im) auf die flache Ebene w = s_ref abgetastet (Lochkamera + k1 wie fassade_ortho).
    Grund (Kettenlauf 1121v): das Einzelfoto-Ortho der Kette liegt auf dem Modell des VORIGEN Laufs; hat das den Fensterkasten schon (Relief -0,54 statt -0,15),
    faellt der Bildstreifen der Modell-Laibung aus dem Ortho und die Ladenkante klebt an der Kastenkante - die Messung haengt vom eigenen Vorergebnis ab (Kreis).
    Auf einer Ebene ist jeder Pixel ein Strahl; die Formel Y = C_u + kappa C_w bleibt exakt (s = s_ref). Rueckgabe Feld (0 = ausserhalb des Fotos) oder None."""
    import cv2
    o, d, n = geo; ua, ue, za, ze = b
    uu = ua + c * (np.arange(int(round((ue - ua) / c))) + 0.5); zz = ze - c * (np.arange(int(round((ze - za) / c))) + 0.5)
    U, Z = np.meshgrid(uu, zz); xy = o[None, None, :] + U[..., None] * d + s_ref * n
    X = np.dstack([xy, Z]).reshape(-1, 3) + np.asarray(kk.get("rahmen_verschiebung", [0, 0, 0]), float)
    R, _ = cv2.Rodrigues(np.array(kk["rvec"], float)); Xc = X @ R.T + np.array(kk["t"], float); z = Xc[:, 2]
    if (z <= 1).any(): return None
    H, W = im.shape[:2]; f = float(kk["f_px"]); cx, cy = float(kk.get("cx", W / 2)), float(kk.get("cy", H / 2)); k1 = float(kk.get("k1") or 0.0)
    xn, yn = Xc[:, 0] / z, Xc[:, 1] / z; sk = 1 + k1 * (xn * xn + yn * yn); px, py = f * xn * sk + cx, f * yn * sk + cy
    mpp = float(np.median(z)) / f; sig = min(0.4 * c / max(mpp, 1e-4), 6.0)                          # Zelle groesser als Fotopixel -> vorher glaetten (wie fassade_ortho)
    x0, x1, y0, y1 = int(max(px.min() - 3 * sig - 2, 0)), int(min(px.max() + 3 * sig + 3, W)), int(max(py.min() - 3 * sig - 2, 0)), int(min(py.max() + 3 * sig + 3, H))
    if x1 - x0 < 4 or y1 - y0 < 4: return None
    S = im[y0:y1, x0:x1].astype(np.float32)
    if sig >= 1.0: S = cv2.GaussianBlur(S, (0, 0), sig)
    m = (px >= 0) & (px <= W - 1) & (py >= 0) & (py <= H - 1)
    v = cv2.remap(S, (px - x0).reshape(U.shape).astype(np.float32), (py - y0).reshape(U.shape).astype(np.float32), cv2.INTER_LINEAR)
    v = np.clip(v, 1, 255); v[~m.reshape(U.shape)] = 0; return v.astype(np.uint8)


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def foto_datei(obj, name, objekt_pfad=None):
    """Fotodatei wie fassade_ortho (<fotos_dir>/<name>.* oder <name>_*) oder None; fotos_dir relativ zum Repo des Werkzeugs bzw. des Objekts (modelle/<obj>/objekt.json)."""
    fd = obj.get("fotos_dir") if isinstance(obj, dict) else None
    if not fd: return None
    wurzeln = [ROOT] + ([os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(objekt_pfad))))] if objekt_pfad else [])
    for w in wurzeln:
        pf = sorted(glob.glob(os.path.join(w, fd, name + ".*")) or glob.glob(os.path.join(w, fd, name + "_*")))
        if pf: return pf[0]
    return None


def ring_s(rel, rast, q):
    """Bezugsebene s_ref fuer foto_feld: Median der Modellflaeche im Ring um den Fensterkasten (0 ohne Relief). Jede Ebene ist geometrisch gleich gut (Strahl), der Ring nur fuer die Sicht."""
    if rel is None: return 0.0
    u0, z1, c = rast; i0, i1 = max(int((z1 - q["z1"]) / c), 0), max(int((z1 - q["z0"]) / c), 0); j0, j1 = max(int((q["u0"] - 0.3 - u0) / c), 0), max(int((q["u1"] + 0.3 - u0) / c), 0)
    R = rel[i0:i1, j0:j1].astype(np.float32)
    if R.size == 0: return 0.0
    uu = u0 + c * (np.arange(j0, j0 + R.shape[1]) + 0.5); ring = (uu < q["u0"] - 0.05) | (uu > q["u1"] + 0.05); v = R[:, ring]; v = v[v > 0]
    return round(float(np.median(v)) / 1000.0 - 10.0, 3) if v.size else 0.0


def verdeckt(g, rast, q, b, max_leer=0.2):
    """Sichtpruefung aus dem Einzelfoto-Ortho (Sichtbarkeit gegen das Modell, Nachbarn): im Ring AUSSERHALB des Fensterkastens > 20 % 'kein Foto' -> verdeckt.
    Innerhalb des Kastens zaehlt Schwarz nicht (das ist nur die Modell-Laibung des vorigen Baus)."""
    u0, z1, c = rast; ua, ue, za, ze = b
    i0, i1 = int(round((z1 - ze) / c)), int(round((z1 - za) / c)); j0, j1 = int(round((ua - u0) / c)), int(round((ue - u0) / c))
    if i0 < 0 or j0 < 0 or i1 > g.shape[0] or j1 > g.shape[1]: return True
    uu = ua + c * (np.arange(j1 - j0) + 0.5); ring = (uu < q["u0"] - 0.05) | (uu > q["u1"] + 0.05)
    if not ring.any(): return False
    return float((g[i0:i1, j0:j1][:, ring] == 0).mean()) > max_leer


def wand_bezug(fenster_pfad, F, F_fein=None):
    """25.11.2026: Lage der GEBAUTEN Wand (m, + = aussen) gegen die Fassadenebene w = 0 - derselbe Bezug wie bauteile.fenster_aus_json (gesetzte Wandlage aus
    schleife_korrekturen.json neben der Fensterliste, art 'wandversatz' von tools/wandlage_fotokanten.py). Ohne Eintrag 0 (der Bau schneidet dann ab w = 0).
    Rueckfall ohne bauteile (manifold fehlt): messflaeche.versatz der Wandbild-Fassade (fassade_ortho.wandversatz, gleiche Quelle). Liefert (w, quelle)."""
    kp = os.path.join(os.path.dirname(os.path.abspath(fenster_pfad)), "schleife_korrekturen.json")
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from bauteile import wandversatz_fassade
        w = float(wandversatz_fassade(kp, F["o"], F["n"]))
        return w, ("gesetzte Wandlage (schleife_korrekturen.json, bauteile.wandversatz_fassade)" if w else "Fassadenebene (kein Wandversatz)")
    except ImportError:
        v = ((F_fein or {}).get("messflaeche") or {}).get("versatz")
        return (float(v), "messflaeche.versatz des Wandbilds (Rueckfall)") if v is not None else (0.0, "Fassadenebene (Rueckfall)")


def seite_k(q, Cu, Cw):
    """(Vorzeichen der abgewandten Seite, k) oder None (Kamera vor dem Fenster / zu nah)."""
    if Cw < 2.0: return None
    k_r, k_l = (q["u1"] - Cu) / Cw, (q["u0"] - Cu) / Cw
    if k_r > 0 and k_l > 0: return 1, k_r
    if k_r < 0 and k_l < 0: return -1, k_l
    return None                                                              # Kamera vor dem Fenster: beide Laibungen verdeckt/klein


def fenster_messen(bilder, kam, rel, rast, q, a, felder=None, bereich_fn=None, beide=False, w_bezug=0.0):
    """Alle Fotos fuer ein Fenster q -> dict(tiefe_ab_wand, fotos, k_spanne, streuung, punkte) oder dict(fehler).
    felder: {foto: (Feld, ua, s_ref)} aus foto_feld (Vorrang, unabhaengig vom gebauten Modell); sonst Rueckfall Einzelfoto-Ortho.
    w_bezug (25.11.2026): Lage der gebauten Wand gegen w = 0 (wand_bezug); T = tiefe_ab_wand gilt ab dieser Wand (Y = C_u + kappa (C_w - w_bezug))."""
    zk = (q.get("bogen") or {}).get("kaempfer") or q["z1"]; P = []; felder = felder or {}
    for name, g in bilder:
        if name not in kam: continue
        Cu, Cw = kam[name]; sk = seite_k(q, Cu, Cw)
        if sk is None: continue
        sg, k = sk
        if name in felder:
            A_, ua_, s_ref = felder[name]; r = kante_im_feld(A_, ua_, rast[2], sg, beide=beide); r = None if r is None else (r[0], s_ref, r[2]); qu = "foto"
        else: r = kante_messen(g, rel, rast, q, sg, zk, (lambda q_, s_, z_, k=k: bereich_fn(q_, s_, z_, k)) if bereich_fn else None, beide); qu = "ortho"
        if r is None: continue
        P.append(dict(foto=name, seite="rechts" if sg > 0 else "links", k=round(k, 4), u_obs=round(r[0], 3), s=round(r[1], 3), staerke=round(r[2], 2), quelle=qu))
    if not P: return dict(fehler="kein Foto zeigt eine Laibung", punkte=[])
    st = np.array([p["staerke"] for p in P]); P = [p for p in P if p["staerke"] >= a.staerke_rel * np.median(st)]
    for p in P:                                                              # EXAKT (ohne Naeherung Cw >> T): Y = C_u + kappa (C_w - w_bezug) = b_seite - kappa T, kappa = (u_obs - C_u)/(C_w - s)
        Cu, Cw = kam[p["foto"]]; ka = (p["u_obs"] - Cu) / (Cw - p["s"]); p["kappa"] = round(ka, 5); p["Y"] = round(Cu + ka * (Cw - w_bezug), 4)
    seiten = [x for x in ("rechts", "links") if sum(p["seite"] == x for p in P) >= 2]
    Q = [p for p in P if p["seite"] in seiten]
    if len(Q) < a.min_fotos or not seiten: return dict(fehler=f"weniger als {a.min_fotos} Fotos mit Laibung", punkte=P)
    ka = np.array([p["kappa"] for p in Q]); Y = np.array([p["Y"] for p in Q]); S = np.array([seiten.index(p["seite"]) for p in Q])
    if max(np.ptp(np.abs(ka[S == i])) for i in range(len(seiten))) < a.k_spanne: return dict(fehler=f"Blickschraege-Spanne < {a.k_spanne}", punkte=P)

    def fit(m):                                                              # gemeinsame Tiefe T, je Seite eigene Hinterkante b
        A = np.column_stack([-ka[m]] + [(S[m] == i).astype(float) for i in range(len(seiten))]); x, *_ = np.linalg.lstsq(A, Y[m], rcond=None); return x, Y - np.column_stack([-ka] + [(S == i).astype(float) for i in range(len(seiten))]) @ x
    m = np.ones(len(Q), bool); x, r = fit(m)
    for _ in range(2):                                                       # Ausreisser (Kabel, Naht, falsche Kante): > 3 x MAD, mindestens 3 cm
        mad = float(np.median(np.abs(r[m]))); m2 = np.abs(r) <= max(3 * 1.4826 * mad, 0.03)
        if m2.sum() < a.min_fotos or (m2 == m).all(): break
        m = m2; x, r = fit(m)
    rng = np.random.default_rng(0); bs = []; idx = np.flatnonzero(m)
    for _ in range(200):
        i_ = rng.choice(idx, len(idx)); mm = np.zeros(len(Q), bool); mm[i_] = True
        if all((S[mm] == i).any() for i in range(len(seiten))) and mm.sum() >= 2: bs.append(fit(mm)[0][0])
    best = dict(seite="+".join(seiten), tiefe_ab_wand=round(float(x[0]), 3), kante_hinten={sd: round(float(x[1 + i]), 3) for i, sd in enumerate(seiten)}, fotos=int(m.sum()),
                ausreisser=[Q[i]["foto"] for i in np.flatnonzero(~m)], k_spanne=[round(float(np.abs(ka[m]).min()), 3), round(float(np.abs(ka[m]).max()), 3)],
                streuung=round(float(np.std(bs)), 3) if bs else None, rest_m=round(float(np.median(np.abs(r[m]))), 3))
    if best is None: return dict(fehler=f"weniger als {a.min_fotos} Fotos je Seite oder k-Spanne < {a.k_spanne}", punkte=P)
    T, sd = best["tiefe_ab_wand"], best["streuung"]
    if not (0.0 < T < 3.0) or sd is None or sd > 0.25 * T: return dict(best, fehler=f"unplausibel: T {T} m, Streuung {sd}", punkte=P)
    return dict(best, punkte=P)


def nische_messen(bilder, kam, rel, rast, qn, a, felder=None, t_max=1.0, w_bezug=0.0):
    """24.11.2026 (WEG_HAND_ZU_KETTE Punkt 2, Nutzer 'Alle Masse muessen aus Fotos kommen'): NISCHENTIEFE wie die Fensterlaibung - Hinterkante der Nischenlaibung
    in Schraegfotos, Y = C_u + kappa C_w = b - kappa T (fenster_messen), nur Suchfeld zwischen Oeffnung und Nischenkante (bereich_nische), beide Hell/Dunkel-
    Richtungen. Gilt nur mit < t_max m (eine Blendnische ist keine Durchfahrt) und denselben Toren (>= min_fotos, k-Spanne, Streuung <= 25 %)."""
    e = fenster_messen(bilder, kam, rel, rast, qn, a, felder, bereich_fn=bereich_nische, beide=True, w_bezug=w_bezug)
    if "fehler" not in e and e["tiefe_ab_wand"] >= t_max: e["fehler"] = f"unplausibel fuer eine Nische: T {e['tiefe_ab_wand']} m >= {t_max} m"
    return e


def hoehen_baender(q, T=None):
    """27.11.2026 (Handvergleich 'rundbogenfenster' FALSCH, Schwabentor f00, Lauf 1122zm): Suchbaender (art, [(ua, ue)], za, ze) fuer WAAGERECHTE Kanten eines Fensters,
    deren Hoehe hoehe_messen aus der senkrechten Blickschraege misst. Immer 'dunkel unten -> hell oben' (Kante zur hellen Wand/Laibung darueber):
      'scheitel'        Fensteroeffnung, Mittelspalten (+-40 % der halben Breite), von z1 - 0,6 bis unter den Nischenscheitel bzw. z1 + T;
                        nur mit gemessener Laibungstiefe T (tiefe Oeffnung: Wandbild-Umriss = Oberkante des dunklen Ladens, nicht die Vorderkante - hoehe_messen);
      'nische_scheitel' Nische, Mittelspalten (+-30 %), Nischenscheitel +-0,3 m (Schattenkante unter dem Nischenbogen gegen die Wand darueber);
      'sohle'           Nischengrund auf der Sohlbank: Spalten links/rechts NEBEN der Oeffnung in der Nische, Sohle +-0,3 m (helle Nische ueber dunkler Bank)."""
    out = []; m = (q["u0"] + q["u1"]) / 2; a = (q["u1"] - q["u0"]) / 2; N = q.get("nische")
    if T:
        ze = min(N["z1"] - 0.15, q["z1"] + T) if N else q["z1"] + T
        za = max(q["z0"] + 0.2, q["z1"] - 0.6)
        if ze - za >= 0.2: out.append(("scheitel", [(m - 0.4 * a, m + 0.4 * a)], za, ze))
    if N:
        mn = (N["u0"] + N["u1"]) / 2; an = (N["u1"] - N["u0"]) / 2
        out.append(("nische_scheitel", [(mn - 0.3 * an, mn + 0.3 * an)], N["z1"] - 0.3, N["z1"] + 0.3))
        sp = [(N["u0"] + 0.1, q["u0"] - 0.1), (q["u1"] + 0.1, N["u1"] - 0.1)]; sp = [s for s in sp if s[1] - s[0] >= 0.1]
        if sp: out.append(("sohle", sp, N["z0"] - 0.3, N["z0"] + 0.3))
    return out


def hoehe_messen(felder, kam3, c, a, t_soll=None, t_tol=0.0, z_ref=None, t_min=0.5, z_min=None):
    """27.11.2026: HOEHE einer waagerechten Kante aus Einzelfotos - senkrechtes Gegenstueck zu fenster_messen (gleiches Modell wie sohlbank_aus_fotos).
    Eine Kante in Hoehe z, T hinter der Fassadenebene (w = -T), erscheint auf der Abtastebene w = s eines Fotos bei z_obs; mit kappa = (z_obs - C_z)/(C_w - s) gilt EXAKT
          Y := C_z + kappa C_w = z - kappa T        ->  Gerade in kappa: ACHSABSCHNITT = wahre Hoehe, Steigung = Tiefe hinter der Ebene.
    Der Achsabschnitt haengt NICHT von der Abtast-/Wandebene ab: ein Wandbild auf einer Ebene, die nicht auf der Wand liegt, verschiebt Kanten in Fotos von unten
    um (Ebenenfehler) x kappa nach unten - im Mittel ueber viele Fotos bleibt ein fester Hoehenfehler (Schwabentor f00: Wand 0,2 m hinter der Messflaeche, Sohle -0,13 m).
    Sturz einer TIEFEN Oeffnung (Laden/Glas 0,7 m hinter der Wand): im fusionierten Wandbild ist die staerkste Kante die Oberkante des dunklen Ladens (Hinterkante,
    von unten zusaetzlich von der Sturzlaibung verdeckt) - nischen_fenster nahm sie als Scheitel (f00: 24,96 statt 25,38 m). Die Vorderkante (Sturzlaibung gegen die
    helle Nischen-/Wandflaeche) ist im Wandbild verschmiert (Messflaeche nicht auf der Wand), in jedem EINZELfoto aber eine scharfe Kante; ihr Achsabschnitt ist der
    Scheitel der Oeffnung. Pruefung, dass es die Vorderkante ist: Steigung = Tiefe der Wand-/Nischenflaeche (t_soll = Wandtiefe aus dem Relief, +- t_min 0,5 m;
    gemessen 0,63-0,67 m gegen Laden 1,04 m) und Hoehe nicht unter dem Wandbild-Umriss (z_min).
    felder: {foto: (Feld (Zeilen z absteigend), ua, s_ref, za)}; kam3: {foto: (C_u, C_w, C_z)}. Liefert dict(z, tiefe, fotos, kappa_spanne, streuung_z, rest_m, punkte) oder dict(fehler)."""
    P = []
    for name, (A_, ua, s_ref, za) in felder.items():
        if name not in kam3: continue
        Cu, Cw, Cz = kam3[name]
        if Cw - s_ref < 2.0: continue
        r = kante_im_feld(np.ascontiguousarray(A_.T[:, ::-1]), za, c, +1)          # Spalten = z aufsteigend: dunkel unten -> hell oben
        if r is None: continue
        z_obs, _, st = r; ka = (z_obs - Cz) / (Cw - s_ref)
        P.append(dict(foto=name, z_obs=round(z_obs, 3), kappa=round(ka, 4), Y=round(Cz + ka * Cw, 4), staerke=round(st, 2)))
    e = gerade_messen(P, a)
    if "lage" not in e: return e
    e = dict(z=e.pop("lage"), tiefe=e.pop("tiefe"), fotos=e.pop("fotos"), kappa_spanne=e.pop("kappa_spanne"), streuung_z=e.pop("streuung"), **e)
    if e["streuung_z"] is None or e["streuung_z"] > 0.1: e["fehler"] = f"Hoehe unsicher (Streuung {e['streuung_z']} m > 0,1)"
    elif t_soll is not None and abs(e["tiefe"] - t_soll) > max(t_tol * abs(t_soll), t_min):
        e["fehler"] = f"Steigung (Tiefe) {e['tiefe']} m passt nicht zur Wand-/Nischenflaeche {t_soll} m (+-{max(t_tol * abs(t_soll), t_min)}) - nicht die Vorderkante"
    elif z_ref is not None and abs(e["z"] - z_ref) > 1.0: e["fehler"] = f"Hoehe {e['z']} m mehr als 1 m neben dem Wandbild-Wert {z_ref}"
    elif z_min is not None and e["z"] < z_min: e["fehler"] = f"Hoehe {e['z']} m unter dem Wandbild-Umriss {z_min} m (Vorderkante kann nicht tiefer liegen)"
    return e


def gerade_messen(P, a):
    """Gemeinsamer Ausgleich von hoehe_messen und seite_vorn_messen (19.12.2026 herausgezogen, Rechnung unveraendert): Punkte P (je Foto kappa, Y, staerke) ->
    Gerade Y = lage - kappa tiefe (Achsabschnitt = wahre Lage der Kante, Steigung = Tiefe hinter w = 0), Ausreisser > 3 MAD (mind. 3 cm), Bootstrap-Streuung.
    Liefert dict(lage, tiefe, fotos, kappa_spanne, streuung, streuung_tiefe, rest_m, punkte) oder dict(fehler, punkte)."""
    if not P: return dict(fehler="kein Foto zeigt die Kante", punkte=[])
    st = np.array([p["staerke"] for p in P]); Q = [p for p in P if p["staerke"] >= a.staerke_rel * np.median(st)]
    if len(Q) < a.min_fotos: return dict(fehler=f"weniger als {a.min_fotos} Fotos mit Kante", punkte=P)
    ka = np.array([p["kappa"] for p in Q]); Y = np.array([p["Y"] for p in Q])
    if np.ptp(ka) < a.k_spanne: return dict(fehler=f"Blickschraege-Spanne < {a.k_spanne}", punkte=P)
    A = np.column_stack([np.ones_like(ka), -ka])

    def fit(m): x, *_ = np.linalg.lstsq(A[m], Y[m], rcond=None); return x, Y - A @ x
    m = np.ones(len(Q), bool); x, r = fit(m)
    for _ in range(2):                                                       # Ausreisser (Kabel, Mast, falsche Kante): > 3 x MAD, mindestens 3 cm
        mad = float(np.median(np.abs(r[m]))); m2 = np.abs(r) <= max(3 * 1.4826 * mad, 0.03)
        if m2.sum() < a.min_fotos or (m2 == m).all(): break
        m = m2; x, r = fit(m)
    if m.sum() < a.min_fotos or np.ptp(ka[m]) < a.k_spanne: return dict(fehler="nach Ausreissern zu wenige Fotos / zu kleine Spanne", punkte=P)
    rng = np.random.default_rng(0); idx = np.flatnonzero(m); bs = []
    for _ in range(200):
        i_ = rng.choice(idx, len(idx)); mm = np.zeros(len(Q), bool); mm[i_] = True
        if np.ptp(ka[mm]) >= 0.5 * a.k_spanne: bs.append(fit(mm)[0])
    bs = np.array(bs) if bs else np.zeros((0, 2))
    aus = [Q[i]["foto"] for i in np.flatnonzero(~m)]
    for p in P: p["ausreisser"] = p["foto"] in aus or p not in Q
    return dict(lage=round(float(x[0]), 3), tiefe=round(float(x[1]), 3), fotos=int(m.sum()), kappa_spanne=[round(float(ka[m].min()), 3), round(float(ka[m].max()), 3)],
                streuung=round(float(bs[:, 0].std()), 3) if len(bs) else None, streuung_tiefe=round(float(bs[:, 1].std()), 3) if len(bs) else None,
                rest_m=round(float(np.median(np.abs(r[m]))), 3), punkte=P)


HOEHE_RAHMEN_RAND = 0.07     # m: Lochscheitel mindestens ein Druckmindestmass unter der Oberkante des Gewaende-Umrisses (Rahmen hat oben einen Stein)


def hoehen_anwenden(q, H):
    """Gemessene Hoehen (hoehe_messen je Art, ohne 'fehler') in den Eintrag q uebernehmen; Bogenform bleibt (Kaempfer wandert mit dem Scheitel).
    Fensterunterkante folgt der Sohle, wenn sie vorher mit dem Nischengrund zusammenfiel (<= 15 cm, Wandbild f00: 5-9 cm) oder sonst unter ihr laege. Liefert Liste der Aenderungen."""
    ae = []; N = q.get("nische")

    def scheitel(E, z):
        dz = z - E["z1"]; B = E.get("bogen")
        E["z1"] = round(z, 3)
        if B: B["scheitel"] = round(z, 3); B["kaempfer"] = round(float(B.get("kaempfer") or z) + dz, 3) if B.get("form") != "gerade" else round(z, 3)
        return dz
    um_ = (q.get("gewaende") or {}).get("umriss") or []
    if "scheitel" in H and len(um_) >= 3 and H["scheitel"]["z"] > max(p[1] for p in um_) - HOEHE_RAHMEN_RAND:
        # 29.11.2026 Runde 8 (Abnahme r7, f03 oben: Scheitel 18,58 -> 19,26 aus 6 Fotos, Gewaende-Umriss endet bei 19,12): eine Oeffnung endet IN ihrer Rahmung -
        # ein Scheitel ueber dem Rahmen-Umriss (aus den Fotokanten) ist eine andere Kante (Plattenoberkante), nicht der Lochscheitel -> nicht uebernehmen
        ae.append(("scheitel_verworfen", f"{H['scheitel']['z']:.3f} ueber Gewaende-Umriss {max(p[1] for p in um_):.3f} - {HOEHE_RAHMEN_RAND}"))
        H = {k: v for k, v in H.items() if k != "scheitel"}
    if "scheitel" in H: ae.append(("scheitel", round(scheitel(q, H["scheitel"]["z"]), 3)))
    if N is not None and "nische_scheitel" in H: ae.append(("nische_scheitel", round(scheitel(N, H["nische_scheitel"]["z"]), 3)))
    if N is not None and "sohle" in H:
        zs = H["sohle"]["z"]; mit = abs(q["z0"] - N["z0"]) <= 0.15 or q["z0"] < zs; ae.append(("sohle", round(zs - N["z0"], 3))); N.setdefault("z0_ortho", N["z0"]); N["z0"] = round(zs, 3)
        if mit: q["z0"] = round(zs, 3)
    for E in [q] + ([N] if N is not None else []):                           # Guard: Kaempfer zwischen Unterkante und Scheitel
        B = E.get("bogen")
        if B and not (E["z0"] < B["kaempfer"] <= E["z1"]): B["kaempfer"] = round(min(max(B["kaempfer"], E["z0"] + 0.01), E["z1"]), 3)
    return ae


def hoehen_fenster(q, felder_q, kam3, c, a, s_w):
    """27.11.2026: alle waagerechten Kanten eines Fensters (felder_q = {art: {foto: Feld-Tupel}} aus hoehen_baender) messen und in q uebernehmen.
    s_w = Tiefe der Wand-/Nischenflaeche hinter der Fassadenebene (Relief im Ring) - Pruefgroesse der Steigung. 'scheitel' nur bei gemessener Laibung (q['laibung']).
    Liefert ({art: Messung} uebernommen, [Berichtseintraege]); setzt q['hoehen_fotos']."""
    T = (q.get("laibung") or {}).get("tiefe_ab_wand"); H, HB, L = {}, {}, []
    for art, fe in felder_q.items():
        if art == "scheitel" and not T: continue                             # nur tiefe Oeffnungen (Laibung gemessen): dort ist der Wandbild-Scheitel die Ladenkante
        E_ = q if art == "scheitel" else q.get("nische")
        if E_ is None: continue
        h = hoehe_messen(fe, kam3, c, a, t_soll=s_w, z_ref=E_["z0"] if art == "sohle" else E_["z1"], z_min=q["z1"] - 0.05 if art == "scheitel" else None)
        h["art"] = art; h["fenster"] = [q["u0"], q["u1"], q["z0"], q["z1"]]; L.append(h); HB[art] = {k: h.get(k) for k in ("z", "tiefe", "fotos", "kappa_spanne", "streuung_z", "rest_m", "fehler")}
        if "fehler" not in h: H[art] = h
    if H: q["hoehen_fotos"] = dict(HB, geaendert=hoehen_anwenden(q, H), quelle="tools/laibung_aus_fotos.py hoehe_messen: Achsabschnitt Y = C_z + kappa C_w gegen kappa (senkrechte Blickschraege)")
    elif HB: q["hoehen_fotos"] = dict(HB, geaendert=[])
    return H, L


SEITEN_AUS_FOTOS = True     # 19.12.2026 (Auftrag P0-C, Bogenfenster Nord f00 z 23,5-25,4): Oeffnungsseiten tiefer Fenster aus der Blickschraege (False = Stand vorher)
SEITE_TRENN = 0.15          # m: Vorderkante muss mindestens so weit VOR der Laibungs-Hinterkante liegen (sonst ist es die Hinterkante, nicht die Vorderkante)
SEITE_AEND_MIN = 0.02       # m: kleinere Abweichung vom Wandbild-Wert -> bestaetigt, nichts geaendert
SEITE_AEND_MAX = 0.20       # m: groessere Verschiebung einer Seite -> andere Kante (Nische/Gewaende), nicht uebernommen
SEITE_BAND = (0.25, 0.15)   # m: Suchband um die bisherige Seite (nach aussen, nach innen)
SEITE_HINTERKANTE_ERSATZ = False   # Hinterkante als Seite bauen (ANNAHME senkrechte Laibung)? Nein: Bild 113205 (Kurzkette 092236) zeigt f00 links die rechte
                            # Vorderkante am Wandbild-Wert -1,551, die Hinterkante -1,50 haette sie 5 cm nach aussen geschoben - Kantenart nicht entschieden -> Fotoauftrag


def seite_band(q, seite):
    """Suchfeld (ua, ue, za, ze) fuer die senkrechte Vorderkante einer Oeffnungsseite (Hoehe wie bereich(): Sohle + 0,3 bis Kaempfer - 0,1) oder None."""
    zk = (q.get("bogen") or {}).get("kaempfer") or q["z1"]; za, ze = q["z0"] + 0.3, zk - 0.1
    if ze - za < 0.2: return None
    au, inn = SEITE_BAND
    return (q["u0"] - au, q["u0"] + inn, za, ze) if seite == "links" else (q["u1"] - inn, q["u1"] + au, za, ze)


def seite_vorn_messen(felder, kam3, c, a, seite):
    """19.12.2026: VORDERKANTE einer senkrechten Oeffnungsseite aus den Fotos, die diese Seite von AUSSEN sehen (Kamera auf derselben Seite: die Laibung dieser
    Seite ist verdeckt, die sichtbare Dunkel->Hell-Kante nach aussen ist die Vorderkante). Gleiche Gerade wie hoehe_messen, waagerecht:
          Y := C_u + kappa C_w = u - kappa T,   kappa = (u_obs - C_u) / (C_w - s)   ->  Achsabschnitt = wahre Lage u, Steigung = Tiefe T hinter w = 0.
    felder: {foto: (Feld (Zeilen z absteigend, Spalten u ab ua), ua, s_ref)}; kam3: {foto: (C_u, C_w, C_z)}. Liefert dict(u, tiefe, fotos, ...) oder dict(fehler)."""
    ks = -1 if seite == "links" else +1; P = []
    for name, (A_, ua, s_ref) in felder.items():
        if name not in kam3: continue
        Cu, Cw, _ = kam3[name]
        if Cw - s_ref < 2.0: continue
        r = kante_im_feld(A_, ua, c, ks)
        if r is None: continue
        u_obs, _, st = r; ka = (u_obs - Cu) / (Cw - s_ref)
        P.append(dict(foto=name, u_obs=round(u_obs, 3), kappa=round(ka, 4), Y=round(Cu + ka * Cw, 4), staerke=round(st, 2)))
    e = gerade_messen(P, a)
    if "lage" in e: e["u"] = e.pop("lage")
    if "fehler" not in e and (e["streuung"] is None or e["streuung"] > 0.05): e["fehler"] = f"Lage unsicher (Streuung {e['streuung']} m > 0,05)"
    return e


def seiten_fenster(q, felder_s, kam3, c, a, w_bezug=0.0, kante_hinten=None):
    """19.12.2026 (Auftrag P0-C, Bogenfenster Nord f00 z 23,5-25,4; Messung kurz_20261219_092236): BREITE einer TIEFEN Oeffnung (Laibung gemessen) auf
    dieselbe Kantenart beziehen wie die Fotos. Die Seiten kamen aus dem fusionierten Wandbild (Messflaeche w -0,405): dort mischt sich je Seite die Vorderkante
    (Fotos von aussen) mit der Laibungs-Hinterkante (Fotos, die die Laibung sehen) - f00 links 0,67 / rechts 0,55 m statt 0,67 / 0,67 aus den Fotokanten.
    Tiefen-Sweep am Echtfoto (24/23 Fotos): linke Seiten (Fotos von aussen) Kante bei T 0,62-0,68 = Tiefe der Sturz-Vorderkante (hoehe_messen 0,657)
    -> VORDERKANTE -2,17 / +1,99; rechte Seiten (alle Fotos sehen die Laibung) Kante bei T 1,03-1,06 = Laibungstiefe -> HINTERKANTE -1,50 / +2,655.
    Je Seite: zuerst die Vorderkante aus den Fotos von aussen (seite_vorn_messen; Steigung muss >= SEITE_TRENN vor der Hinterkante und nicht vor der Wand
    liegen), sonst die gemessene Hinterkante der Laibung (fenster_messen kante_hinten; ANNAHME senkrechte Laibung: das Modell baut die Oeffnung prismatisch,
    Vorder- = Hinterkante); nichts gemessen -> Wandbild-Wert bleibt + Fotoauftrag im Bericht. Guards: Aenderung SEITE_AEND_MIN..SEITE_AEND_MAX, Oeffnung
    bleibt in der Nische (5 cm Rand), Breite >= Haelfte der alten. Rundbogen: Kaempfer = Scheitel - halbe Breite. Setzt q['seiten_fotos']; liefert Aenderungen."""
    L = q.get("laibung") or {}
    if float(L.get("tiefe_ab_wand") or 0.0) < 2 * SEITE_TRENN: return []         # flache Laibung: Vorder- und Hinterkante fallen im Wandbild zusammen (f03-Schlitz 0,06 m)
    T_h = float(L["tiefe_ab_wand"]) - float(w_bezug)                       # Hinterkante hinter w = 0 (fenster_messen rechnet ab der gebauten Wand)
    kh = kante_hinten or {}
    N = q.get("nische"); alt = dict(u0=q["u0"], u1=q["u1"]); neu = dict(alt); bericht = {}; ae = []
    for seite, key in (("links", "u0"), ("rechts", "u1")):
        V = seite_vorn_messen(felder_s[seite], kam3, c, a, seite) if felder_s.get(seite) else dict(fehler="kein Foto sieht diese Seite von aussen")
        if "fehler" not in V and not (-float(w_bezug) - SEITE_TRENN <= V["tiefe"] <= T_h - SEITE_TRENN):
            V["fehler"] = f"Steigung (Tiefe) {V['tiefe']} m nicht zwischen Wand {-float(w_bezug):.2f} und Hinterkante {T_h:.2f} - {SEITE_TRENN} -> keine Vorderkante"
        B = {k: V.get(k) for k in ("u", "tiefe", "fotos", "kappa_spanne", "streuung", "rest_m", "fehler")}
        if "fehler" not in V: wert, art = V["u"], "vorderkante"
        elif kh.get(seite) is not None and SEITE_HINTERKANTE_ERSATZ: wert, art = float(kh[seite]), "hinterkante"
        else: wert, art = None, None
        B["art"] = art; B["hinterkante"] = kh.get(seite)
        if wert is None: B["urteil"] = (f"Vorderkante nicht gemessen (Fotos sehen nur die Laibung, Hinterkante {kh[seite]:+.3f} nur Beleg)" if kh.get(seite) is not None else "nicht gemessen") + \
                                       f" - Fotoauftrag: Oeffnungsseite {seite} schraeg von {seite} aussen fotografieren"
        elif abs(wert - alt[key]) <= SEITE_AEND_MIN: B["urteil"] = f"Wandbild-Kante bestaetigt ({art} {wert:+.3f})"
        elif abs(wert - alt[key]) > SEITE_AEND_MAX: B["urteil"] = f"{art} {wert:+.3f} mehr als {SEITE_AEND_MAX} m neben {alt[key]:+.3f} - andere Kante, nicht uebernommen"
        else: neu[key] = round(wert, 3); B["urteil"] = f"{alt[key]:+.3f} -> {wert:+.3f} ({art}" + (", ANNAHME senkrechte Laibung" if art == "hinterkante" else "") + ")"
        bericht[seite] = B
    if N and not (float(N["u0"]) + 0.05 <= neu["u0"] < neu["u1"] <= float(N["u1"]) - 0.05): neu = dict(alt); bericht["guard"] = "Oeffnung nicht mehr in der Nische - nichts geaendert"
    if neu["u1"] - neu["u0"] < 0.5 * (alt["u1"] - alt["u0"]): neu = dict(alt); bericht["guard"] = "Breite unter der Haelfte - nichts geaendert"
    for key in ("u0", "u1"):
        if neu[key] != alt[key]: ae.append((key, alt[key], neu[key])); q[key] = neu[key]
    B_ = q.get("bogen")
    if ae and B_ and B_.get("form") == "rund":
        B_["kaempfer"] = round(float(B_.get("scheitel") or q["z1"]) - 0.5 * (q["u1"] - q["u0"]), 3)
        if not (q["z0"] < B_["kaempfer"] <= q["z1"]): B_["kaempfer"] = round(min(max(B_["kaempfer"], q["z0"] + 0.01), q["z1"]), 3)
    q["seiten_fotos"] = dict(bericht, alt=alt, geaendert=ae, quelle="tools/laibung_aus_fotos.py seiten_fenster: Vorderkante = Achsabschnitt Y = C_u + kappa C_w "
                             "(Fotos von aussen), sonst Laibungs-Hinterkante (fenster_messen kante_hinten)")
    if ae: q["quelle"] = str(q.get("quelle", "")) + " | Seiten aus Fotokanten (laibung_aus_fotos.seiten_fenster): " + ", ".join(f"{k} {a_:+.3f} -> {b_:+.3f}" for k, a_, b_ in ae)
    return ae


def bild(pfad, erg):
    """Je Fenster Y gegen |kappa| (Punkte, Ausreisser grau) und die Geraden je Seite - Steigung = Laibungstiefe."""
    import cv2
    W_, H_ = 360, 260; tafeln = []
    for name, e in erg:
        im = np.full((H_, W_, 3), 255, np.uint8); P = [p for p in e.get("punkte", []) if "kappa" in p]
        if P:
            ka = np.array([abs(p["kappa"]) for p in P]); Y = np.array([p["Y"] if p["seite"] == "rechts" else -p["Y"] for p in P])   # links gespiegelt: beide fallen mit T
            y0, y1 = Y.min() - 0.05, Y.max() + 0.05; X = lambda v: int(20 + v / (ka.max() + 0.05) * (W_ - 40)); Yp = lambda v: int(H_ - 25 - (v - y0) / (y1 - y0 + 1e-9) * (H_ - 50))
            for p, a_, b_ in zip(P, ka, Y): cv2.circle(im, (X(a_), Yp(b_)), 3, (170, 170, 170) if p["foto"] in e.get("ausreisser", []) else ((200, 0, 0) if p["seite"] == "rechts" else (0, 150, 0)), -1)
            for sd, b in (e.get("kante_hinten") or {}).items():
                sg = 1 if sd == "rechts" else -1; T = e["tiefe_ab_wand"]; cv2.line(im, (X(0), Yp(sg * b)), (X(ka.max()), Yp(sg * b - ka.max() * T)), (0, 0, 220), 1)
        cv2.putText(im, name[:44], (5, 14), 0, 0.4, (0, 0, 0), 1)
        cv2.putText(im, (f"T {e['tiefe_ab_wand']:.2f} m +-{e['streuung']}, {e['fotos']} Fotos" if "tiefe_ab_wand" in e else "") + (" " + e["fehler"][:30] if "fehler" in e else ""), (5, 30), 0, 0.4, (0, 0, 160), 1)
        cv2.putText(im, "|kappa| ->  Y (rechts blau, links gruen gespiegelt)", (5, H_ - 6), 0, 0.35, (90, 90, 90), 1); tafeln.append(im)
    if tafeln: cv2.imwrite(pfad, np.hstack(tafeln))


def main():
    import cv2
    ap = argparse.ArgumentParser(); ap.add_argument("fenster"); ap.add_argument("fein"); ap.add_argument("objekt"); ap.add_argument("--nur", nargs="*"); ap.add_argument("--aus")
    ap.add_argument("--min_fotos", type=int, default=3, help="Formfamilie/Masse aus >= 3 Fotos (CLAUDE.md)")
    ap.add_argument("--k_spanne", type=float, default=0.1, help="Spanne der Blickschraege |k| ueber die Fotos (sonst ist die Steigung nicht bestimmt)")
    ap.add_argument("--staerke_rel", type=float, default=0.4, help="Fotos mit Kantensprung < 40 %% des Medians (verdeckt, unscharf) zaehlen nicht")
    ap.add_argument("--ohne_foto", action="store_true", help="nur Einzelfoto-Orthos (alter Weg; haengt vom Fensterkasten des gebauten Modells ab)")
    ap.add_argument("--ohne_hoehen", action="store_true", help="27.11.2026: Hoehen (Scheitel, Nischenscheitel, Sohle) NICHT aus der Blickschraege nachmessen (alter Stand, rote Probe)")
    a = ap.parse_args()
    aus = a.aus or os.path.dirname(os.path.abspath(a.fenster)); os.makedirs(aus, exist_ok=True)
    try: obj = json.load(open(a.objekt))
    except Exception: obj = {}
    J = json.load(open(a.fenster)); FF = {F["id"]: F for F in json.load(open(os.path.join(a.fein, "fassaden.json")))["fassaden"]}
    mp = os.path.join(os.path.dirname(os.path.abspath(a.objekt)), "messprotokoll")
    bericht = {}; n_ok = 0
    for fid, F in J.items():
        if not isinstance(F, dict) or not F.get("fenster") or (a.nur and fid not in a.nur): continue
        ed = os.path.join(a.fein, f"ortho_{fid}_einzeln")
        if fid not in FF or not os.path.isdir(ed): bericht[fid] = "keine Einzelfoto-Orthos"; continue
        rs = FF[fid]["raster"]; rast = (rs["u0"], rs["z1"], rs["zelle"]); o = np.array(FF[fid]["o"], float); d = np.array(FF[fid]["d"], float); n = np.array(FF[fid]["n"], float)
        rp = os.path.join(a.fein, f"relief_{fid}.png"); rel = cv2.imread(rp, cv2.IMREAD_UNCHANGED) if os.path.exists(rp) else None
        wb, wb_q = wand_bezug(a.fenster, F if F.get("o") is not None and F.get("n") is not None else FF[fid], FF[fid])     # 25.11.2026: T ab der GEBAUTEN Wand
        kam, bilder, KK, kam3 = {}, [], {}, {}
        for p in sorted(glob.glob(os.path.join(ed, "*.png"))):
            name = os.path.basename(p)[:-4]; kf = os.path.join(mp, f"K-{name}.json")
            if not os.path.exists(kf): continue
            K = json.load(open(kf)).get("kamera")
            if not isinstance(K, dict) or "rvec" not in K: continue
            C = kamera_zentrum(K); kam[name] = (float((C[:2] - o) @ d), float((C[:2] - o) @ n)); kam3[name] = kam[name] + (float(C[2]),)
            g = cv2.imread(p, cv2.IMREAD_GRAYSCALE)
            if g is not None: bilder.append((name, g)); KK[name] = K
        felder = [{} for _ in F["fenster"]]; felder_n = [{} for _ in F["fenster"]]; felder_h = [{} for _ in F["fenster"]]; felder_s = [{} for _ in F["fenster"]]
        QN = [dict(q["nische"], _innen=(q["u0"], q["u1"])) if q.get("nische") else None for q in F["fenster"]]     # 24.11.: Nischenlaibung (bereich_nische)
        if not a.ohne_foto:                                                  # 22.11.2026: Vorrang Foto direkt auf flacher Ebene (unabhaengig vom Fensterkasten des vorigen Baus)
            sref = [ring_s(rel, rast, q) for q in F["fenster"]]
            for name, g in bilder:
                pf = foto_datei(obj, name, a.objekt)
                if pf is None: continue
                im = None
                for qi, q in enumerate(F["fenster"]):
                    sk = seite_k(q, *kam[name]); zk = (q.get("bogen") or {}).get("kaempfer") or q["z1"]
                    b = bereich(q, sk[0], zk) if sk else None
                    if b is None or verdeckt(g, rast, q, b): continue
                    if im is None: im = cv2.imread(pf, cv2.IMREAD_GRAYSCALE)
                    if im is None: break
                    A_ = foto_feld(im, KK[name], (o, d, n), b, rast[2], sref[qi])
                    if A_ is not None and (A_ == 0).mean() <= 0.1: felder[qi][name] = (A_, b[0], sref[qi])
                    sv_ = "links" if sk[0] > 0 else "rechts"; bs_ = seite_band(q, sv_) if SEITEN_AUS_FOTOS else None    # 19.12.: Seite von AUSSEN (Laibung verdeckt)
                    if bs_ is not None and not verdeckt(g, rast, q, bs_):
                        A_ = foto_feld(im, KK[name], (o, d, n), bs_, rast[2], sref[qi])
                        if A_ is not None and (A_ == 0).mean() <= 0.1: felder_s[qi].setdefault(sv_, {})[name] = (A_, bs_[0], sref[qi])
                for qi, qn in enumerate(QN):
                    if qn is None: continue
                    sk = seite_k(qn, *kam[name]); zk = (qn.get("bogen") or {}).get("kaempfer") or qn["z1"]
                    b = bereich_nische(qn, sk[0], zk, sk[1]) if sk else None
                    if b is None or verdeckt(g, rast, qn, b): continue
                    if im is None: im = cv2.imread(pf, cv2.IMREAD_GRAYSCALE)
                    if im is None: break
                    A_ = foto_feld(im, KK[name], (o, d, n), b, rast[2], sref[qi])
                    if A_ is not None and (A_ == 0).mean() <= 0.1: felder_n[qi][name] = (A_, b[0], sref[qi])
                if not a.ohne_hoehen:                                        # 27.11.2026: waagerechte Kanten (Scheitel, Nischenscheitel, Sohle) - hoehe_messen
                    for qi, q in enumerate(F["fenster"]):
                        for art, spalten, za, ze in hoehen_baender(q, T=1.0):          # Abtastung mit T <= 1 m; das Scheitel-Mass gilt erst mit gemessener Laibung
                            if verdeckt(g, rast, q, (min(s[0] for s in spalten), max(s[1] for s in spalten), za, ze)): continue
                            if im is None: im = cv2.imread(pf, cv2.IMREAD_GRAYSCALE)
                            if im is None: break
                            T_ = [foto_feld(im, KK[name], (o, d, n), (s0, s1, za, ze), rast[2], sref[qi]) for s0, s1 in spalten]
                            if any(t_ is None or (t_ == 0).mean() > 0.1 for t_ in T_) or len({t_.shape[0] for t_ in T_}) != 1: continue
                            felder_h[qi].setdefault(art, {})[name] = (np.hstack(T_), spalten[0][0], sref[qi], za)
                del im
        L = []; tafel = []
        for qi, q in enumerate(F["fenster"]):                                 # 24.11.2026: zuerst die NISCHE (ihre Tiefe ist der Bezug der Fensterlaibung)
            if QN[qi] is None: continue
            en = nische_messen(bilder, kam, rel, rast, QN[qi], a, felder_n[qi], w_bezug=wb); en["kasten"] = [QN[qi]["u0"], QN[qi]["u1"], QN[qi]["z0"], QN[qi]["z1"]]; en["art"] = "nische"
            L.append(en); tafel.append((f"{fid} NISCHE u {QN[qi]['u0']:+.2f}..{QN[qi]['u1']:+.2f}", en)); N = q["nische"]
            if "fehler" not in en:                                           # 25.11.2026: T gilt schon ab der gebauten Wand (w_bezug), nicht mehr ab w = 0 + Relief im Ring
                en["w_bezug"] = wb; en["w_bezug_quelle"] = wb_q
                # Kopie 1122 f00 (24.11.): Kante wanderte nicht (u_obs fest) -> T ~ 0 ab Wand = Vorderkante, keine Nischentiefe
                if en["tiefe_ab_wand"] < 0.03: en["fehler"] = f"Hinterkante nicht von der Vorderkante getrennt (T {en['tiefe_ab_wand']:+.3f} m ab der Wand {wb:+.3f})"
            if "fehler" in en: print(f"{fid} u {q['u0']:+.2f}: Nischenlaibung nicht gemessen - {en['fehler']} (bleibt {N.get('tiefe')} m, {str(N.get('tiefe_quelle'))[:60]})"); continue
            N["laibung"] = {k: en[k] for k in ("seite", "tiefe_ab_wand", "fotos", "k_spanne", "streuung", "rest_m", "w_bezug")}
            if "ANNAHME" in str(N.get("tiefe_quelle", "")):
                N["tiefe_vorher"] = N.get("tiefe"); N["tiefe"] = en["tiefe_ab_wand"]
                N["tiefe_quelle"] = f"Fotos: Nischenlaibung in Schraegsicht ({en['fotos']} Fotos, {en['tiefe_ab_wand']:.2f} +- {en['streuung']:.2f} m, tools/laibung_aus_fotos.py)"
            print(f"{fid} u {q['u0']:+.2f}: NISCHE {en['tiefe_ab_wand']:.2f} m ab Wand (+-{en['streuung']:.2f}, {en['fotos']} Fotos) -> gebaut {N['tiefe']} ({str(N['tiefe_quelle'])[:40]})")
            n_ok += 1
        kh = [None for _ in F["fenster"]]
        for qi, q in enumerate(F["fenster"]):
            e = fenster_messen(bilder, kam, rel, rast, q, a, felder[qi], w_bezug=wb); e["kasten"] = [q["u0"], q["u1"], q["z0"], q["z1"]]; e["w_bezug"] = wb; e["w_bezug_quelle"] = wb_q
            L.append(e); tafel.append((f"{fid} u {q['u0']:+.2f}..{q['u1']:+.2f}", e))
            if "fehler" in e: print(f"{fid} u {q['u0']:+.2f}: keine Laibung - {e['fehler']}"); continue
            t0 = float((q.get("nische") or {}).get("tiefe") or 0.0); T = e["tiefe_ab_wand"]
            if T <= t0 + 0.02: e["fehler"] = f"Laibung {T} m nicht hinter dem Nischengrund {t0} m"; print(f"{fid}: {e['fehler']}"); continue
            q["laibung"] = {k: e[k] for k in ("seite", "tiefe_ab_wand", "fotos", "k_spanne", "streuung", "rest_m", "w_bezug")}
            kh[qi] = e.get("kante_hinten")
            q["tiefe"] = round(T - t0, 3); q["tiefe_quelle"] = f"Fotos: Laibung in Schraegsicht ({e['fotos']} Fotos, Tiefe ab Wand {T:.2f} +- {e['streuung']:.2f} m, tools/laibung_aus_fotos.py)"
            n_ok += 1; print(f"{fid} u {q['u0']:+.2f}: LAIBUNG {T:.2f} m ab Wand (+-{e['streuung']:.2f}, {e['fotos']} Fotos, |k| {e['k_spanne']}) -> Fenster {q['tiefe']:.2f} m hinter dem Nischengrund")
        for qi, q in enumerate(F["fenster"]):                                 # 27.11.2026: HOEHEN waagerechter Kanten aus der senkrechten Blickschraege (hoehe_messen)
            if not felder_h[qi]: continue
            H, LH = hoehen_fenster(q, felder_h[qi], kam3, rast[2], a, -ring_s(rel, rast, q)); L += LH
            for h in LH:
                if "fehler" in h: print(f"{fid} u {q['u0']:+.2f}: {h['art']} nicht gemessen - {h['fehler']}")
            if H:
                n_ok += 1; txt = ", ".join("%s %.2f (%d Fotos, Tiefe %.2f)" % (k, v["z"], v["fotos"], v["tiefe"]) for k, v in H.items()); print(f"{fid} u {q['u0']:+.2f}: HOEHEN aus {txt} -> geaendert {q['hoehen_fotos']['geaendert']}")
        for qi, q in enumerate(F["fenster"]):                                 # 19.12.2026: Oeffnungsseiten tiefer Fenster auf die Kantenart der Fotos (seiten_fenster)
            if not SEITEN_AUS_FOTOS or not q.get("laibung") or kh[qi] is None: continue
            ae = seiten_fenster(q, felder_s[qi], kam3, rast[2], a, w_bezug=wb, kante_hinten=kh[qi]); sf_ = q.get("seiten_fotos")
            if sf_ is None: continue                                         # flache Laibung: nicht gemessen (seiten_fenster)
            L.append(dict(art="seiten", kasten=[sf_["alt"]["u0"], sf_["alt"]["u1"], q["z0"], q["z1"]], **{k: v for k, v in sf_.items() if k != "alt"}))
            print(f"{fid} u {sf_['alt']['u0']:+.2f}: SEITEN " + "; ".join(f"{s_} {sf_[s_]['urteil']}" for s_ in ("links", "rechts")) + (f" [{sf_['guard']}]" if sf_.get("guard") else ""))
            if ae: n_ok += 1
        bericht[fid] = L; bild(os.path.join(aus, f"laibung_{fid}.jpg"), tafel)
    json.dump(bericht, open(os.path.join(aus, "laibung_aus_fotos.json"), "w"), indent=1, ensure_ascii=False)
    # 22.11.2026: Zusammenfassung je Fassade als letzte Zeile - das Kettenlog zeigt nur die letzten Zeilen (1121v: nur f02/f03 sichtbar, f00 'T 4,68' verborgen)
    print("JE FASSADE: " + ", ".join(f"{f}: {sum('fehler' not in e for e in L)}/{len(L)} gemessen" + (" [" + "; ".join((f"{e['art']} z {e['z']}" if "z" in e else f"seiten {len(e.get('geaendert') or [])} geaendert" if e.get("art") == "seiten" else f"T {e['tiefe_ab_wand']}") if 'fehler' not in e else e['fehler'][:40] for e in L) + "]")
                                     for f, L in bericht.items() if isinstance(L, list)))
    if not n_ok: print("keine Laibung gemessen"); return 3
    json.dump(J, open(os.path.join(aus, os.path.basename(a.fenster)), "w"), indent=1); print(f"-> {n_ok} Laibungen gemessen"); return 0


if __name__ == "__main__": sys.exit(main())
