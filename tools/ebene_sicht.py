#!/usr/bin/env python3
"""ebene_sicht.py - SICHT JE BILDSTELLE: welche Kamera sieht an welcher Stelle einer Ebene wirklich die Ebene (25.11.2026, Befund Galerie 1122ze f00_vb0).
Synonyme: Sichtbarkeit je Zelle, Fremdverdecker, Nachbarhaus davor, Geisterbild, Verdeckungsmaske, Sichtmaske, nicht gesehen, Fotoauftrag, Mehrbild-Konsistenz.
Verwandt/Vorlaeufer: tools/ebenen_bauplan.py zonen_kameras/foto_uebereinstimmung (Sicht je FOTO, Verdeckung nur durch den eigenen Koerper),
form_aus_wandbild.wandbild_fotos (Median von k Fotos ohne Sichtpruefung; mit stl nur Modellkoerper als Verdecker), fassade_ortho._sicht (Strahl gegen das STL),
wand_feinausrichtung (Restversatz -> bestes Einzelfoto, Sackgasse 17.11. 'Median bei Restversatz > 1 cm = Geisterkanten').

ANLASS: bild.png der Vorbau-Ebene f00_vb0 (Kette 1122ze) - rechtes Drittel vom Nachbarhaus ueberlagert, rechter Pfosten unsichtbar, im Modell fehlte er.
Ursache 1: das Wandbild kam aus 5 Teleaufnahmen von der Strassenflucht (40-75 m, form_aus_wandbild._kameras = messprotokoll, Rang cos*f/Abstand),
4 davon sehen dort das Nachbarhaus VOR der Ebene; Median = Nachbarhaus. Ursache 2: Sweep/Zonenwahl pruefen Verdeckung nur je FOTO und nur gegen den eigenen
Koerper - ein Fremdverdecker an einer STELLE ist unbekannt (Referenzen von der Strassenseite trugen 0-5 % ihrer Punkte im rechten Drittel auf der Ebene bei).

VERFAHREN je Ebene (Raster ZELLE_M, Kameras = der Kamerasatz der Zone):
  1. Geometrie: Zelle im Bildfeld, vor der Kamera, Kamera VOR der Ebene.
  2. VETO aus der Wolke (nur Veto, nie Form): Wolkenpunkte, die mehr als das Band VOR der Ebene liegen, werden von der Kamera aus auf die Ebene projiziert
     ('Schatten'); >= VETO_MIN_PUNKTE in einer Zelle (Zellgroesse = Punktabstand der Wolke x Vergroesserung, aus den Daten) = die Kamera sieht dort etwas anderes.
  3. Mehrbild-Konsistenz: entzerrte Fotos (Lab, Fenster FENSTER_ZELLEN, Helligkeit je Foto angeglichen), Median je Zelle, Abweichung je Kamera;
     Ausreisser = Abweichung > SIGMA_K x robuste Streuung (MAD der Kameras an der Zelle, mindestens die globale Streuung) -> Kamera sieht dort nicht die Mehrheit.
  4. n_sehend je Zelle; < N_MIN_SEHEND = 'nicht gesehen' (Maske + Fotoauftrag, nie gefuellt/gespiegelt).
  5. Wandbild (wandbild): je Zelle das BESTE sehende Einzelfoto (Rang Aufloesung x cos), Kamera fuer Kamera aufgefuellt - keine Mischung, keine Geisterkanten.
Sweep (tools/kanten_tiefe_sweep_flaeche.py --sicht <npz>): Referenzpixel nur, wo die Referenz die Stelle sieht (sonst Scheinkanten: Strahl durch eine Verdeckerkante trifft
  die Kante der Nachbarn, Test S2). Nachbarstimmen nur wo sehend = --sicht_nachbarn, NICHT Standard (Test: Doppelkante eines Pfostens wurde mehrdeutig).
DREI FAELLE (je Kamera in R['faelle'], Bericht ebenen.json 'sicht.faelle'):
  (1) HINTERGRUND / nicht auf der Ebene (Stelle neben dem Vorbau, Blick vorbei auf Haeuser dahinter): genug freie Blicke, aber KEIN Konsens (alle zeigen Verschiedenes,
      Parallaxe) -> 'kein_konsens', Stelle zaehlt nicht als gesehen (info anteil_ohne_konsens). Der Sweep braucht dafuer keine Maske (Kanten dort triangulieren nicht ins Band).
  (2) FREMDVERDECKER vor der Ebene: Wolken-Veto ('veto_verdecker') und/oder Ausreisser gegen die Mehrheit ('ausreisser') -> nur an diesen Stellen raus.
  (3) FEHLPOSE / andere Seite / falsch registriert: Kamera trifft an den Konsensstellen ohne Veto deutlich seltener als die anderen (< Median - 3 x MAD der Kameras)
      -> ganz ausgeschlossen, info 'kameras_ausgeschlossen' (Meldung an die Kamerawahl).
GRENZE: zeigt die MEHRHEIT der Kameras an einer Stelle denselben Fremdverdecker und fehlt die Wolke dort, haelt Schritt 3 ihn fuer die Ebene (Mehrheit != Wahrheit);
die Zone wird dann nicht als 'nicht gesehen' erkannt. Schritt 2 (Wolke) ist die unabhaengige Quelle dafuer.
Aufruf (Einzelprobe): ebene_sicht.py <ebenen.json> <ebene-id> <kam.json> <bilder-ordner> --aus DIR [--wolke W.npy] [--kameras kam_zone.json]
"""
import os, sys, json, argparse, numpy as np

HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)

ZELLE_M = 0.02            # Rechenraster der Sichtanalyse (2 cm; Wandbild selbst 1 cm)
FENSTER_ZELLEN = 3.0      # Glaettung vor dem Vergleich (Gauss-Sigma in Zellen): deckt den Restversatz der Posen (~1 cm, Sackgasse 17.11.) ab
SIGMA_K = 3.0             # Ausreisser = Abweichung > 3 x robuste Streuung (3-Sigma-Definition)
N_MIN_SEHEND = 3          # Stelle gilt als gesehen ab 3 sehenden Kameras (Projektregel 'Formfamilie aus >= 3 Fotos')
VETO_MIN_PUNKTE = 3       # Wolken-Veto: mindestens 3 Punkte im Schatten einer Zelle (einzelne Ausreisserpunkte der Wolke vetoen nicht)
MAD_NORMAL = 1.4826       # MAD -> Standardabweichung (Normalverteilung)
POSE_MEHRHEIT = 0.5       # Fall 3 (Fehlpose): Kamera stimmt an weniger als der Haelfte der Konsensstellen mit der Mehrheit (und Ausreisser unter den Kameras)


# 03.12.2026 GPU (Befund KET38 'bauplan_ebenen rechnet auf > 4 Kernen, GPU leer'; Profil Schwabentor seriell 195 s: sicht_ebene 88 s, davon wolke_veto 46 s
# = numpy-Arithmetik ueber ALLE Vorn-Punkte je Kamera, konsistenz 25 s = np.nanmedian ueber die Kameras). Beides auf der GPU, ERGEBNIS BITGLEICH:
#  - wolke_veto: GPU waehlt nur KANDIDATEN (Strahl bis zur Ebene, Zonenfenster + 1e-6 m Rand), die exakte Rechnung (numpy, gleiche Formeln) laeuft auf den Kandidaten
#    weiter (numpy-Zeilen von '@ d' haengen nicht von der Zeilenzahl ab, geprueft) -> gleiche Schattenpunkte in gleicher Reihenfolge.
#  - nanmedian ueber Achse 0: Sortieren (NaN zuletzt) + Mittel der zwei mittleren Werte in float32 = numpy (ma.median-Weg) bitgleich.
# Abschalten: RCPARK_EBENE_SICHT_GPU=0; ohne torch/CUDA oder bei Fehler -> CPU. Test tools/test_ebene_sicht_gpu.py.
GPU_MIN_PUNKTE = 20000      # darunter lohnt die GPU-Vorauswahl nicht (Upload + Kernelstart)
GPU_MEDIAN_MB = 384         # Block-Groesse der GPU-Mediane (MiB Eingabe; Sortieren braucht ~3x)


def _gpu():
    if os.environ.get("RCPARK_EBENE_SICHT_GPU", "1") == "0": return None
    try:
        import torch
        return torch.device("cuda") if torch.cuda.is_available() else None
    except Exception:
        return None


_PV_GPU = {}


def _veto_kandidaten(Pv, wv, C, wC, o, d, u0, u1, zlo, z1, dev, rand=1e-6):
    """Indizes der Vorn-Punkte, die zwischen Kamera und Ebene liegen und deren Strahl ins Zonenfenster (mit Rand) faellt - Obermenge der exakten Auswahl."""
    import torch
    c = _PV_GPU.get("k")
    if c is None or c[0] is not Pv or c[1] is not wv:                          # Wolke einmal je Ebene hochladen (Pv/wv bleiben fuer alle Kameras gleich)
        _PV_GPU["k"] = c = (Pv, wv, torch.from_numpy(np.ascontiguousarray(Pv, np.float64)).to(dev), torch.from_numpy(np.ascontiguousarray(wv, np.float64)).to(dev))
    P, w = c[2], c[3]; Ct = torch.as_tensor(np.asarray(C, np.float64), device=dev)
    s = wC / (wC - w); Xh = Ct[None] + s[:, None] * (P - Ct[None]); uh = (Xh[:, 0] - float(o[0])) * float(d[0]) + (Xh[:, 1] - float(o[1])) * float(d[1]); zh = Xh[:, 2]
    m = (w < wC) & (uh >= u0 - rand) & (uh < u1 + rand) & (zh >= zlo - rand) & (zh < z1 + rand)
    return torch.nonzero(m).squeeze(1).cpu().numpy()


def _nanmedian0(A, dev):
    """np.nanmedian(A, axis=0) fuer float32 bitgleich auf der GPU (Spalten in Bloecken)."""
    import torch
    A = np.ascontiguousarray(A, np.float32); N = A.shape[0]; F = A.reshape(N, -1); out = np.empty(F.shape[1], np.float32)
    bl = max(1, int(GPU_MEDIAN_MB * 2 ** 20 / (4 * N)))
    for s0 in range(0, F.shape[1], bl):
        T = torch.from_numpy(F[:, s0:s0 + bl]).to(dev); n = (~torch.isnan(T)).sum(0); S = torch.sort(T, 0).values; del T
        lo = ((n - 1).clamp(min=0) // 2)[None]; hi = (n // 2).clamp(max=N - 1)[None]
        m = ((S.gather(0, lo) + S.gather(0, hi)) / 2)[0]; m[n == 0] = float("nan"); out[s0:s0 + bl] = m.cpu().numpy(); del S
    return out.reshape(A.shape[1:])


def _kipp(ne, u, z):
    from ebenen_bauplan import kipp
    return kipp(ne, u, z)


def raster(e, px=ZELLE_M):
    """Zellmitten der Ebene e (o, d, n, w, zone, neigung) -> (X (H, W, 3) Welt, U, Z, n3). Zeile 0 = oben (wie form_aus_wandbild.gitter)."""
    o = np.array(e["o"], float); d = np.array(e["d"], float); n = np.array(e["n"], float); u0, u1, z0, z1 = e["zone"]; z0 = max(z0, 0.0)
    nu = max(int(round((u1 - u0) / px)), 1); nz = max(int(round((z1 - z0) / px)), 1)
    uu = u0 + (np.arange(nu) + 0.5) * px; zz = z1 - (np.arange(nz) + 0.5) * px; U, Z = np.meshgrid(uu, zz)
    w = float(e.get("w", 0.0)) + _kipp(e.get("neigung"), U, Z)
    X = np.stack([o[0] + U * d[0] + w * n[0], o[1] + U * d[1] + w * n[1], Z], -1)
    return X, U, Z, np.array([n[0], n[1], 0.0]) / max(float(np.linalg.norm(n[:2])), 1e-9)


def projektion(k, X):
    """Kamera im kam.json-Format (Rn, tn, f, cx, cy, params[3] = k1) -> u, v (Pixel der vollen Aufloesung), zc."""
    X = np.asarray(X, float); sh = X.shape[:-1]; Xc = X.reshape(-1, 3) @ np.array(k["Rn"], float).T + np.array(k["tn"], float); zc = Xc[:, 2]
    x = Xc[:, 0] / np.maximum(zc, 1e-6); y = Xc[:, 1] / np.maximum(zc, 1e-6); p_ = k.get("params") or []; k1 = float(p_[3]) if len(p_) > 3 else 0.0; fq = 1 + k1 * (x * x + y * y)
    return (k["f"] * x * fq + k["cx"]).reshape(sh), (k["f"] * y * fq + k["cy"]).reshape(sh), zc.reshape(sh)


def geometrie(k, X, n3):
    """Zelle im Bildfeld, vor der Kamera, Kamera vor der Ebene -> (maske, u, v, zc, cos Einfall)."""
    u, v, zc = projektion(k, X); C = np.array(k["C"], float); r = C[None, None] - X; L = np.linalg.norm(r, axis=-1); cosi = (r @ n3) / np.maximum(L, 1e-9)
    m = (zc > 0.5) & (u >= 0) & (u < k["W"]) & (v >= 0) & (v < k["H"]) & (cosi > 0)
    return m, u, v, zc, cosi


def foto_lesen(pfad, gsd, px):
    """Foto verkleinert lesen (JPEG-Skalierung 1/2/4/8, solange ein Pixel <= px auf der Ebene bleibt) -> (Bild, Skala Bild/voll)."""
    import cv2
    r = 1
    for r_ in (8, 4, 2):
        if gsd * r_ <= px: r = r_; break
    fl = {1: cv2.IMREAD_COLOR, 2: cv2.IMREAD_REDUCED_COLOR_2, 4: cv2.IMREAD_REDUCED_COLOR_4, 8: cv2.IMREAD_REDUCED_COLOR_8}[r] | cv2.IMREAD_IGNORE_ORIENTATION
    im = cv2.imread(pfad, fl)
    return im, (1.0 / r)


def entzerren(im, sj_x, sj_y, u, v):
    import cv2
    return cv2.remap(im, (u * sj_x).astype(np.float32), (v * sj_y).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)


def punktabstand(P, n_probe=20000):
    """Median-Abstand zum naechsten Nachbarn (Punktdichte der Wolke, aus den Daten)."""
    if len(P) < 10: return None
    from scipy.spatial import cKDTree
    Q = P[np.random.default_rng(0).choice(len(P), min(n_probe, len(P)), replace=False)]
    d_, _ = cKDTree(P).query(Q, k=2); return float(np.median(d_[:, 1]))


def wolke_vorn(e, W, band):
    """Wolkenpunkte, die mehr als das Band VOR der Ebene liegen (moegliche Fremdverdecker) -> (Punkte, w_rel)."""
    o = np.array(e["o"], float); d = np.array(e["d"], float); n = np.array(e["n"], float); W = np.asarray(W, float)[:, :3]
    u = (W[:, :2] - o) @ d; wr = (W[:, :2] - o) @ n - float(e.get("w", 0.0)) - _kipp(e.get("neigung"), u, W[:, 2]); m = wr > band
    return W[m], wr[m]


def wolke_veto(k, e, Pv, wv, shape, px, abstand):
    """Schatten der Vorn-Punkte Pv (w_rel wv > Band) von Kamera k aus auf der Ebene -> bool (H, W) 'Kamera sieht hier etwas VOR der Ebene'.
    Schattenzelle = Punktabstand x Vergroesserung (Kamera-Ebene / Kamera-Punkt), mindestens px; >= VETO_MIN_PUNKTE je Zelle."""
    import cv2
    H, W_ = shape; out = np.zeros(shape, bool)
    if not len(Pv): return out
    o = np.array(e["o"], float); d = np.array(e["d"], float); n = np.array(e["n"], float); C = np.array(k["C"], float); u0, u1, z0, z1 = e["zone"]
    wC = float((C[:2] - o) @ n) - float(e.get("w", 0.0)) - float(_kipp(e.get("neigung"), (C[:2] - o) @ d, C[2]))
    if wC <= 0: return out
    dev = _gpu() if len(Pv) >= GPU_MIN_PUNKTE else None
    if dev is not None:
        try: ix_ = _veto_kandidaten(Pv, wv, C, wC, o, d, u0, u1, z1 - H * px, z1, dev); Pv, wv = Pv[ix_], wv[ix_]      # exakte Rechnung unten nur auf den Kandidaten
        except Exception as x_: print(f"  wolke_veto GPU-Vorauswahl gescheitert ({type(x_).__name__}) - CPU", flush=True)
    vor = wv < wC                                                               # nur Punkte zwischen Kamera und Ebene (in Normalenrichtung)
    if not vor.any(): return out
    P = Pv[vor]; s = wC / (wC - wv[vor])                                         # Strahl C -> P bis zur Ebene: X = C + s (P - C), s >= 1
    Xh = C[None] + s[:, None] * (P - C[None]); uh = (Xh[:, :2] - o) @ d; zh = Xh[:, 2]
    imz = (uh >= u0) & (uh < u1) & (zh >= z1 - H * px) & (zh < z1)
    if imz.sum() < VETO_MIN_PUNKTE: return out
    # Schatten je Punkt als Scheibe mit Radius = Abstand zum VETO_MIN_PUNKTE-ten Nachbarn im Schatten (Dichte aus den Daten: ferne Haeuser sind in der Wolke duenn,
    # der Turm dicht); vereinzelte Wolkenpunkte (Radius ueber dem 90-%-Quantil der Radien) vetoen nicht.
    from scipy.spatial import cKDTree
    Q_ = np.c_[uh[imz], zh[imz]]
    if len(Q_) > 60000: Q_ = Q_[np.random.default_rng(0).choice(len(Q_), 60000, replace=False)]
    if len(Q_) <= VETO_MIN_PUNKTE: return out
    dq, _ = cKDTree(Q_).query(Q_, k=VETO_MIN_PUNKTE + 1); r_ = dq[:, -1]; cap = float(np.quantile(r_, 0.9)); vm = np.zeros(shape, np.uint8)
    cc = ((Q_[:, 0] - u0) / px).astype(int); rr = ((z1 - Q_[:, 1]) / px).astype(int); rp = np.maximum(np.round(r_ / px).astype(int), 1)
    for c_, r0, ra, rv in zip(cc, rr, rp, r_):
        if rv <= cap: cv2.circle(vm, (int(c_), int(r0)), int(ra), 1, -1)
    return vm.astype(bool)


def konsistenz(stapel, gueltig):
    """Mehrbild-Konsistenz je Zelle. stapel: Liste (H, W, 3) uint8 BGR, gueltig: Liste (H, W) bool. -> (inlier, streng (N, H, W) bool, info).
    inlier (fuer den Sweep, nachsichtig): Ausreisser gegen die Streuung AN DER ZELLE; streng (Konsens, fuer 'gesehen' und Wandbild): gegen die globale Streuung.
    Lab, Glaettung FENSTER_ZELLEN (normiert auf gueltige Zellen), Helligkeit L je Foto an den Median angeglichen; Median je Zelle; Abweichung D je Kamera;
    Schwelle = SIGMA_K x max(MAD_NORMAL x Median_k(D) an der Zelle, MAD_NORMAL x Median aller D) - beide aus den Daten. Zwei Durchgaenge (Median der Inlier)."""
    import cv2, warnings
    dev = _gpu()
    def nmed(A):                                                                 # np.nanmedian(A, 0), auf der GPU bitgleich
        if dev is not None:
            try: return _nanmedian0(A, dev)
            except Exception as x_: print(f"  konsistenz GPU-Median gescheitert ({type(x_).__name__}) - CPU", flush=True)
        return np.nanmedian(A, 0)
    N = len(stapel); H, W_ = gueltig[0].shape; L = np.full((N, H, W_, 3), np.nan, np.float32)
    for i, (im, g) in enumerate(zip(stapel, gueltig)):
        if not g.any(): continue
        lab = cv2.cvtColor(im, cv2.COLOR_BGR2LAB).astype(np.float32); gf = g.astype(np.float32)
        num = cv2.GaussianBlur(lab * gf[..., None], (0, 0), FENSTER_ZELLEN); den = cv2.GaussianBlur(gf, (0, 0), FENSTER_ZELLEN)
        L[i][g] = (num / np.maximum(den, 1e-6)[..., None])[g]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore"); med = nmed(L)
        for i in range(N):                                                       # Helligkeit je Foto (Belichtung) an den Median angleichen
            ok = np.isfinite(L[i, ..., 0]) & np.isfinite(med[..., 0])
            if ok.sum() > 50: L[i, ..., 0] += float(np.median(med[..., 0][ok] - L[i, ..., 0][ok]))
        inl = np.isfinite(L[..., 0]); info = {}
        for dg in range(2):
            Lm = np.where(inl[..., None], L, np.nan); med = nmed(Lm)
            D = np.sqrt(np.nansum((L - med[None]) ** 2, -1)); D[~np.isfinite(L[..., 0])] = np.nan
            if dg == 0:
                s_zelle = MAD_NORMAL * nmed(D); s_glob = MAD_NORMAL * float(np.nanmedian(D)) if np.isfinite(D).any() else 0.0
                thr = SIGMA_K * np.fmax(np.nan_to_num(s_zelle, nan=s_glob), s_glob); info.update(streuung_global=round(s_glob, 2), schwelle_median=round(float(np.nanmedian(thr)), 2))
            inl = np.isfinite(D) & (D <= thr[None])
        streng = np.isfinite(D) & (D <= SIGMA_K * s_glob)                     # KONSENS: nahe am Median der Inlier gemessen an der GLOBALEN Streuung - wo alle Kameras
    return inl, streng, info                                                     # verschiedenes zeigen (Hintergrund neben/hinter der Ebene, Parallaxe), gibt es keinen


def sicht_ebene(K, namen, foto_pfad, e, px=ZELLE_M, wolke=None, band=None, konsistent=True, log=None):
    """Sicht je Zelle und Kamera fuer Ebene e. K: kam.json-Kameras, namen: Kamerasatz, foto_pfad(name) -> Datei|None, wolke: (N, 3) oder None.
    -> dict(kameras, sicht (N, H, W) bool, n_sehend (H, W), gueltig_geo, veto, rang, info) oder None (keine Kamera)."""
    band = float(e.get("band", 0.5)) if band is None else float(band)
    X, U, Z, n3 = raster(e, px); H, W_ = U.shape; kam, stapel, geo, veto, rang = [], [], [], [], []
    Pv, wv = wolke_vorn(e, wolke, band) if wolke is not None and len(wolke) else (np.zeros((0, 3)), np.zeros(0))
    abst = punktabstand(Pv) if len(Pv) else None
    for nm in namen:
        k = K.get(nm)
        if not k or "Rn" not in k: continue
        m, u, v, zc, cosi = geometrie(k, X, n3)
        if m.sum() < 20: continue
        p = foto_pfad(nm)
        if not p or not os.path.exists(p): continue
        gsd = float(np.median(zc[m])) / float(k["f"]); im, sk = foto_lesen(p, gsd, px)
        if im is None: continue
        o_ = entzerren(im, im.shape[1] / float(k["W"]), im.shape[0] / float(k["H"]), u, v)
        vt = wolke_veto(k, e, Pv, wv, (H, W_), px, abst) if len(Pv) else np.zeros((H, W_), bool)
        kam.append(nm); stapel.append(o_); geo.append(m); veto.append(vt & m)
        rang.append(float(np.median(cosi[m])) / gsd)                              # Pixel je Meter x cos Einfall
    if not kam: return None
    gv = [g & ~v_ for g, v_ in zip(geo, veto)]
    GV = np.stack(gv); GEO = np.stack(geo); VT = np.stack(veto)
    if konsistent and len(kam) >= N_MIN_SEHEND: inl, streng, ki = konsistenz(stapel, gv)
    else: inl, streng, ki = GV.copy(), GV.copy(), dict(hinweis="ohne Konsistenz (zu wenige Kameras)")
    del stapel
    # FALL 3 (Fehlpose / andere Seite / grossflaechig verdeckt): Kamera stimmt an den Konsensstellen ohne Veto kaum mit der Mehrheit -> ganz ausschliessen (Meldung an die Kamerawahl).
    ST = GV & streng; kons = ST.sum(0) >= N_MIN_SEHEND; fr = np.array([float((ST[i] & kons).sum()) / max(float((GV[i] & kons).sum()), 1.0) for i in range(len(kam))])
    basis = np.array([float((GV[i] & kons).sum()) for i in range(len(kam))]) >= 50; raus = np.zeros(len(kam), bool)
    if basis.sum() >= N_MIN_SEHEND:
        mf = float(np.median(fr[basis])); sf = MAD_NORMAL * float(np.median(np.abs(fr[basis] - mf))); raus = basis & (fr < mf - SIGMA_K * max(sf, 1e-3)) & (fr < POSE_MEHRHEIT)
    S = GV & inl & ~raus[:, None, None]; ST = ST & ~raus[:, None, None]; ns = ST.sum(0).astype(np.int32)
    n_geo = (GEO & ~raus[:, None, None]).sum(0); n_frei = (GV & ~raus[:, None, None]).sum(0)
    faelle = {}
    for i, nm in enumerate(kam):                                                 # je Kamera: welcher Fall nimmt ihr Stellen weg (Bericht/Fotoauftrag)
        g_ = max(int(GEO[i].sum()), 1); faelle[nm] = dict(veto_verdecker=round(float(VT[i].sum()) / g_, 3), kein_konsens=round(float((GV[i] & ~ST[i] & ~kons).sum()) / g_, 3),
                                                          ausreisser=round(float((GV[i] & ~ST[i] & kons).sum()) / g_, 3), konsens_treffer=round(float(fr[i]), 3), ausgeschlossen=bool(raus[i]))
    info = dict(kameras=len(kam), zelle_m=px, n_min=N_MIN_SEHEND, wolke_vorn_punkte=int(len(Pv)), wolke_punktabstand_m=None if abst is None else round(abst, 4),
                veto_zellen_anteil=round(float(np.mean([v_.sum() / max(g.sum(), 1) for v_, g in zip(veto, geo)])), 3),
                ausreisser_anteil=round(float((GV & ~inl).sum() / max(GV.sum(), 1)), 3),
                anteil_unter_n_min=round(float((ns < N_MIN_SEHEND).mean()), 3),
                anteil_zu_wenig_kameras=round(float((n_frei < N_MIN_SEHEND).mean()), 3),                       # Fall 2 (Veto) / Rand: zu wenige freie Blicke
                anteil_ohne_konsens=round(float(((n_frei >= N_MIN_SEHEND) & (ns < N_MIN_SEHEND)).mean()), 3),   # Fall 1: genug Blicke, aber keine Mehrheit = nicht auf der Ebene / Hintergrund
                kameras_ausgeschlossen=[kam[i] for i in np.flatnonzero(raus)],                                  # Fall 3: an die Kamerawahl melden
                **ki)
    if log: log(f"  Sicht {e.get('id')}: {len(kam)} Kameras, Veto {info['veto_zellen_anteil'] * 100:.0f} % der Kamerazellen, Ausreisser {info['ausreisser_anteil'] * 100:.0f} %, "
                f"{info['anteil_unter_n_min'] * 100:.0f} % der Ebene mit < {N_MIN_SEHEND} sehenden Kameras")
    return dict(kameras=kam, sicht=S, sicht_streng=ST, n_sehend=ns, gueltig_geo=GEO, veto=VT, rang=np.array(rang), info=info, faelle=faelle, shape=(H, W_), px=px)


def speichern(pfad, e, R):
    """Sicht-Maske fuer den Sweep (kanten_tiefe_sweep_flaeche --sicht): Ebenenrahmen + Kameranamen + sicht (N, H, W) gepackt."""
    u0, u1, z0, z1 = e["zone"]
    np.savez_compressed(pfad, o=np.array(e["o"], float), d=np.array(e["d"], float), n=np.array(e["n"], float), u0=float(u0), z1=float(z1), px=float(R["px"]),
                        kameras=np.array(R["kameras"]), sicht=np.packbits(R["sicht"], axis=-1), breite=int(R["shape"][1]), n_sehend=R["n_sehend"].astype(np.int16))


def laden(pfad):
    Z = np.load(pfad); S = np.unpackbits(Z["sicht"], axis=-1)[..., :int(Z["breite"])].astype(bool)
    return dict(o=Z["o"], d=Z["d"], n=Z["n"], u0=float(Z["u0"]), z1=float(Z["z1"]), px=float(Z["px"]), kameras=[str(x) for x in Z["kameras"]], sicht=S, n_sehend=Z["n_sehend"])


def zelle_von(M, P):
    """Weltpunkte P (N, 3) -> (Zeile, Spalte, im_raster) im Sichtraster M (laden())."""
    P = np.asarray(P, float); u = (P[:, :2] - M["o"]) @ M["d"]; c = np.floor((u - M["u0"]) / M["px"]).astype(int); r = np.floor((M["z1"] - P[:, 2]) / M["px"]).astype(int)
    H, W_ = M["sicht"].shape[1:]; ok = (r >= 0) & (r < H) & (c >= 0) & (c < W_)
    return np.clip(r, 0, H - 1), np.clip(c, 0, W_ - 1), ok


def wandbild(K, R, foto_pfad, e, px_bild=0.01):
    """Wandbild je Zelle aus dem BESTEN sehenden Einzelfoto (Rang R['rang']), Kamera fuer Kamera aufgefuellt, Helligkeit an das schon Gefuellte angeglichen.
    Keine Mischung (keine Geisterkanten, Sackgasse 17.11.); Zellen mit < N_MIN_SEHEND sehenden Kameras bleiben LEER (0) -> (bild, gesehen_maske, benutzte Kameras)."""
    import cv2
    X, U, Z, n3 = raster(e, px_bild); H, W_ = U.shape; Hs, Ws = R["shape"]
    gesehen = cv2.resize((R["n_sehend"] >= N_MIN_SEHEND).astype(np.uint8), (W_, H), interpolation=cv2.INTER_NEAREST).astype(bool)
    out = np.zeros((H, W_, 3), np.uint8); voll = np.zeros((H, W_), bool); benutzt = []
    for i in np.argsort(-R["rang"]):
        if (gesehen & ~voll).sum() == 0: break
        sv = cv2.resize(R["sicht_streng"][i].astype(np.uint8), (W_, H), interpolation=cv2.INTER_NEAREST).astype(bool) & gesehen & ~voll
        if sv.sum() < 50: continue
        nm = R["kameras"][i]; k = K[nm]; m, u, v, zc, _ = geometrie(k, X, n3); gsd = float(np.median(zc[m])) / float(k["f"])
        im, _ = foto_lesen(foto_pfad(nm), gsd, px_bild)
        if im is None: continue
        o_ = entzerren(im, im.shape[1] / float(k["W"]), im.shape[0] / float(k["H"]), u, v).astype(np.float32); sv &= m
        if voll.any():                                                           # Helligkeit je Kanal an das schon Gefuellte (Nachbarschaft der neuen Zellen)
            rand = cv2.dilate(sv.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool) & voll & m
            if rand.sum() > 50: o_ *= (np.median(out[rand].astype(np.float32), 0) / np.maximum(np.median(o_[rand], 0), 1.0))[None, None, :]
        out[sv] = np.clip(o_[sv], 0, 255).astype(np.uint8); voll |= sv; benutzt.append(nm)
    return out, voll, benutzt


def pruefbild(pfad, bild, R, titel=""):
    """Pruefbild zum ANSEHEN: links Wandbild (nicht gesehen = magenta schraffiert), rechts Anzahl sehender Kameras je Stelle (Farbskala, < N_MIN rot umrandet)."""
    import cv2
    H, W_ = bild.shape[:2]; ns = cv2.resize(R["n_sehend"].astype(np.float32), (W_, H), interpolation=cv2.INTER_NEAREST)
    ng = ns < N_MIN_SEHEND; a = bild.copy(); yy, xx = np.mgrid[0:H, 0:W_]; schr = ((xx + yy) // 6) % 3 == 0
    a[ng & schr] = (255, 0, 255)
    mx = max(float(ns.max()), float(N_MIN_SEHEND)); hm = cv2.applyColorMap((np.clip(ns / mx, 0, 1) * 255).astype(np.uint8), cv2.COLORMAP_VIRIDIS)
    kont, _ = cv2.findContours(ng.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE); cv2.drawContours(hm, kont, -1, (0, 0, 255), 2)
    img = np.hstack([a, np.full((H, 8, 3), 255, np.uint8), hm]); kopf = np.full((60, img.shape[1], 3), 255, np.uint8)
    cv2.putText(kopf, f"{titel}  links: Wandbild (bestes sehendes Einzelfoto), magenta = nicht gesehen (< {N_MIN_SEHEND} Kameras)", (8, 22), 0, 0.6, (0, 0, 0), 1)
    cv2.putText(kopf, f"rechts: sehende Kameras je Stelle 0..{int(mx)} (gelb = viele), rot umrandet = < {N_MIN_SEHEND};  {R['info']['anteil_unter_n_min'] * 100:.0f} % nicht gesehen, {R['info']['kameras']} Kameras", (8, 48), 0, 0.6, (0, 0, 0), 1)
    cv2.imwrite(pfad, np.vstack([kopf, img]), [cv2.IMWRITE_JPEG_QUALITY, 85])


def nicht_gesehen_stellen(R, e, min_m2=0.25):
    """Zusammenhaengende nicht gesehene Stellen (>= min_m2) als Kasten im Ebenenrahmen (u0, u1, z0, z1) - Eingang fuer den Fotoauftrag."""
    import cv2
    ng = (R["n_sehend"] < N_MIN_SEHEND).astype(np.uint8); n_, lab, st, _ = cv2.connectedComponentsWithStats(ng, 8); px = R["px"]; u0, _, _, z1 = e["zone"]; out = []
    for j in range(1, n_):
        x, y, w, h, a = st[j]
        if a * px * px < min_m2: continue
        out.append(dict(u0=round(u0 + x * px, 2), u1=round(u0 + (x + w) * px, 2), z0=round(z1 - (y + h) * px, 2), z1=round(z1 - y * px, 2), m2=round(a * px * px, 2)))
    return sorted(out, key=lambda b: -b["m2"])


def zeile_aus_ebenen(ebenen_json):
    """Tor-Zeile fuer die Kette: je Ebene Anteil < N sehende Kameras (aus ebenen.json 'sicht')."""
    try: E = json.load(open(ebenen_json)).get("ebenen") or []
    except Exception: return None
    t = [f"{e['id']} {e['sicht']['anteil_unter_n_min'] * 100:.0f} %" for e in E if (e.get("sicht") or {}).get("anteil_unter_n_min") is not None]
    return ("EBENEN-SICHT (Anteil mit < %d sehenden Kameras): " % N_MIN_SEHEND + ", ".join(t)) if t else None


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("ebenen"); ap.add_argument("id"); ap.add_argument("kam"); ap.add_argument("bilder"); ap.add_argument("--aus", required=True)
    ap.add_argument("--wolke", default=""); ap.add_argument("--kameras", default="", help="Kamerasatz (JSON mit Namen als Schluessel); Standard: kam_zone.json neben sweep.npz")
    a = ap.parse_args(); import cv2
    e = [x for x in json.load(open(a.ebenen))["ebenen"] if x["id"] == a.id][0]; K = json.load(open(a.kam))
    kz = a.kameras or os.path.join(os.path.dirname(e.get("sweep") or ""), "kam_zone.json"); namen = list(json.load(open(kz))) if os.path.exists(kz) else list(K)
    W = np.load(a.wolke)[:, :3] if a.wolke else None; os.makedirs(a.aus, exist_ok=True)
    fp = lambda nm: os.path.join(a.bilder, nm)
    R = sicht_ebene(K, namen, fp, e, wolke=W, log=lambda s: print(s, flush=True))
    if R is None: print("keine Kamera sieht die Ebene"); return 3
    speichern(os.path.join(a.aus, "sicht.npz"), e, R); b, _, ben = wandbild(K, R, fp, e); cv2.imwrite(os.path.join(a.aus, "bild_sicht.png"), b)
    pruefbild(os.path.join(a.aus, "sicht.jpg"), b, R, e["id"]); print(json.dumps(dict(R["info"], wandbild_fotos=ben[:12], nicht_gesehen=nicht_gesehen_stellen(R, e)[:8]), ensure_ascii=False))
    return 0


if __name__ == "__main__": sys.exit(main())
