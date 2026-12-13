"""Ecken-Peilung (13.12.2026, Plan F): findet EINE Ecke/einen Endpunkt (Schnitt zweier Fotokanten, Strebenende, Eckpunkt) in 3D aus kalibrierten Fotos.

Eingabe: Suchfenster = 3D-Punkt + Radius (aus Modell/Hypothese, KEINE Fotomarken). Je sehendem Foto wird das Fenster (Kugel) ins Bild projiziert
(VERZEICHNET, k1 wie anschlussdach_mass.projektion) und dort nach Eckkandidaten gesucht: Strukturtensor des Fotogradienten, kleinerer Eigenwert
(= Gradient in ZWEI Richtungen), normiert auf das 95.-Perzentil des GANZEN Fotos (glatte Wand -> unter ECK_MIN, keine Ecke). Danach RANSAC ueber die
Fotos: je zwei Fotos x Kandidatenpaare -> Dreieckspunkt (kleinster Abstand der Sehstrahlen, entzerrt) im Fenster; alle anderen Fotos stimmen zu,
wenn ein Kandidat <= TOL_PX von der Projektion liegt; Verfeinerung per robustem kleinste-Quadrate-Fit der Rueckprojektionen (verzeichnet).
Gueltig nur bei >= MIN_FOTOS Fotos mit Blickrichtungs-Spreizung >= MIN_SPREIZ Grad, Punkt im Fenster, max. Fehler <= TOL_PX, eindeutig und Zustimmung deutlich ueber
der Zufallserwartung (zufall_erwartung, z >= ZUFALL_Z_MIN; Nullverteilung tools/versuche/ecken_zufall_1213/).

Verwandt: tools/anschlussdach_mass.py (Kantensuche je Hypothese, Projektion), tools/foto_mass.py (--tri2d Peilung), tools/ecken_peilung_tor.py + tools/ecken_peilung_bild.py (Abnahme).
Baut NICHTS am Modell, aendert weder Finder noch Kette (Messgeraet-Wechsel ausgeschlossen). Verdeckung durch das Modell wird NICHT geprueft
(Ausreisser fangen RANSAC + Mehrfachsicht ab) - Grenze, siehe Doku.

Aufruf: tools/py tools/ecken_peilung.py <objekt.json> (--punkt X Y Z --radius R | --hypothese anschlussdach.json --ecke B|L|R) [--aus peilung.json] [--max_fotos 40] [--protokoll DIR] [--fotos DIR]
   --protokoll: Ordner mit K-*.json (Standard <objekt-ordner>/messprotokoll); --fotos: Fotoordner (Standard objekt.json fotos_dir)
rc: 0 gueltige Ecke, 3 keine gueltige Ecke (Ausgabe-JSON nennt den Grund), 4 weniger als MIN_FOTOS sehende Fotos.
"""
import sys, os, json, glob, math, argparse
import numpy as np, cv2

H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_)

# ---- Schwellen (Register tools/schwellen_register.json) -------------------------------------------------------------------------------------------
ECK_MIN = 0.06        # kleinerer Eigenwert des Strukturtensors (Gradient auf p95 des ganzen Fotos normiert, sigma 2,5 px): darunter ist keine Ecke (glatte Wand/einzelne Kante)
SIGMA_T = 2.5         # px (Bild auf <= 1600 px): Fenster des Strukturtensors - groesser als die Kantenbreite (Unschaerfe 1 px + Sobel), kleiner als ein Eckabstand
REF_MIN = 40.0       # Sobel-Einheiten (Kontrast ~10 Grauwerte x 4): Untergrenze der Normierung, damit ein Foto ohne jede Struktur sein Rauschen nicht auf 1 hebt
KAND_REL = 0.05       # Kandidat mind. 10 % der staerksten Ecke im Fenster: Rauschmaxima laengs einer Kante (Test S1 in venv-seg: falsche Zweithypothese auf der Kante) fallen weg
N_KAND = 10           # hoechstens so viele Eckkandidaten je Foto (staerkste Maxima im Suchfenster)
BILD_MAX = 1600       # px laengste Seite fuer die Eckensuche (wie anschlussdach_mass.Foto)
TOL_PX = 8.0          # px: Kandidat stimmt zu, wenn er <= 8 px (Originalbild) von der Projektion liegt (Ecken-Lokalisierung ~2-4 px, Kalibrierrest ~2 px; Codex-Marken 15-22 px sind lockerer)
MIN_FOTOS = 3         # Formfamilie/Peilung aus >= 3 Fotos (CLAUDE.md)
MIN_SPREIZ = 20.0     # Grad Blickrichtungs-Spreizung (groesster Winkel zweier Sehstrahlen am Punkt) - sonst gleitet der Punkt auf dem Sehstrahl
SAAT_WINKEL = 8.0     # Grad: ein Startpaar braucht mind. diesen Schnittwinkel (kleiner: Tiefe nicht bestimmt, Startpunkt Zufall)
MIN_PX_FENSTER = 12.0 # px Fensterradius im Foto: kleiner sieht das Foto die Ecke nicht (Kantenstuecke < Kantenbreite)
EINDEUTIG_M = 0.6     # m: zweite Hypothese mit gleich vielen Fotos naeher als 0,5 m zaehlt als dieselbe (Gleiten laengs einer Kante: First-Alternative 0,57 m), weiter weg = mehrdeutig
ZWEIT_ANTEIL = 0.8    # andere Ecke (> 0,5 m entfernt) mit >= 80 % der Fotos der besten: mehrdeutig, keine Wahl (Echtdaten 13.12. Ecke rechts: Stein-Putz-Kante vs Traufanschluss)
ENDE_S0 = 0.25        # m: Kantenstueck fuer die Endpunkt-Bedingung beginnt 0,25 m vom Punkt (die Ecke selbst und ihre Nachbarkanten liegen darin nicht)
ENDE_S1 = 1.0         # m: ... und reicht bis 1,0 m (laenger: andere Bauteile im Band)
ENDE_BAND_PX = 6      # px (Bild auf <= 1600 px): halbe Breite des Bandes um die projizierte Kante (Richtungsfehler der Hypothese + Kalibrierrest)
ENDE_MIN = 0.35       # Evidenz innen minus aussen (je 0..1) mind. 0,35: Mitte zwischen "Kante laeuft durch" (0) und "Kante endet" (~1,0 synthetisch)
ZUFALL_Z_MIN = 5.03   # Zufalls-Gegenprobe (ecken-zufall-1213): Zustimmung n muss (n - erwartet) / streu >= 5,03 ueber der Zufallserwartung liegen (zufall_erwartung).
                      # Beleg: Nullstichprobe Haelfte A (13 Zufallsstellen auf dem Modell, Seed 1213) max 4,94; mit Marken belegte Ecken B/L/R/Schlitz min 5,12 -> Mitte.
                      # SCHWACH: Luecke nur 0,18; Modell-Ecken M0/M1 (ohne Marken) 3,6/2,9 ueberlappen; a-contrario NFA trennt NICHT (Doku ecken_zufall_1213)
RICHTUNG_PRUEFEN = False # (Standard AUS: nicht trennbar, Doku ecken_richtung_1213) # ecken-richtung-1213: Gueltigkeit zusaetzlich nur bei Richtungs-Konsistenz (beide Kantenrichtungen triangulieren ueber die Fotos zu 3D-Kantenrichtungen); False = alter Pfad
RICHT_RING = (6, 20)    # px (Bild <= 1600): Ring um den Kandidaten, aus dem die Kantenrichtungen (Gradient-Hauptrichtungen) gelesen werden
RICHT_ZWEIT = 0.15      # Energieanteil im Ring, den die zweite Richtung mind. haben muss (sonst nur EINE Kante am Kandidaten)
RICHT_TOL_GRAD = 3.0    # Grad: eine Bildkantenebene (Kamera + Linie) passt zur 3D-Richtung, wenn asin(|n.D|) <= 3 Grad (Messung Haelfte A: tol 3 AUC 0,68 vs tol 6 AUC 0,65)
RICHT_WINKEL_MIN = 20.0 # Grad: die zwei 3D-Kantenrichtungen einer Ecke muessen mind. so weit auseinander liegen (sonst eine Kante doppelt)
RICHT_MIN_FOTOS = 5     # Fotos, in denen BEIDE Richtungen passen: Null A max 4 (alle Fotos, tol 3), von den echten Ecken erreicht nur L die 5 -> Schwelle trennt NICHT (T2 verfehlt)
MAX_VERSUCHE = 60000  # Obergrenze Startpaare x Kandidaten (Laufzeit)


def _AM():
    import anschlussdach_mass as AM
    return AM


def strahl(K, u, v):
    """Verzeichnete Originalpixel -> Weltstrahl (Ursprung C, Richtung d, normiert). Umkehrung des k1-Modells per Fixpunkt."""
    xd = (np.asarray(u, float) - K["cx"]) / K["f_px"]; yd = (np.asarray(v, float) - K["cy"]) / K["f_px"]; k1 = float(K.get("k1") or 0.0); xu, yu = xd, yd
    for _ in range(8):
        s = 1 + k1 * (xu * xu + yu * yu); xu, yu = xd / s, yd / s
    R = cv2.Rodrigues(np.array(K["rvec"], float))[0]; t = np.array(K["t"], float); C = -R.T @ t
    d = np.stack([xu, yu, np.ones_like(xu)], -1) @ R; return C, d / np.linalg.norm(d, axis=-1, keepdims=True)


def kandidaten(gray, K, zentrum, radius):
    """Eckkandidaten im projizierten Suchfenster. -> (Array (n,2) verzeichnete Originalpixel, Array (n,) Staerke, Fensterradius px)."""
    AM = _AM(); _, _, pr = AM.projektion(K)
    u, v, zc = pr(np.asarray(zentrum, float)[None]); u, v, zc = float(u[0]), float(v[0]), float(zc[0])
    if zc < 0.5: return np.zeros((0, 2)), np.zeros(0), 0.0
    rp = K["f_px"] * radius / zc * 1.1                                                  # Fensterradius im Foto (Rand 10 %, Verzeichnung)
    if rp < MIN_PX_FENSTER: return np.zeros((0, 2)), np.zeros(0), rp
    h, w = gray.shape; s = min(1.0, BILD_MAX / max(h, w)); g = cv2.resize(gray, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else gray
    g = cv2.GaussianBlur(g.astype(np.float32), (0, 0), 1.0); gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3); gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)
    ref = max(float(np.percentile(np.hypot(gx, gy), 95)), REF_MIN); gx, gy = gx / ref, gy / ref
    jxx = cv2.GaussianBlur(gx * gx, (0, 0), SIGMA_T); jyy = cv2.GaussianBlur(gy * gy, (0, 0), SIGMA_T); jxy = cv2.GaussianBlur(gx * gy, (0, 0), SIGMA_T)
    lam2 = 0.5 * (jxx + jyy) - np.sqrt(0.25 * (jxx - jyy) ** 2 + jxy ** 2)              # kleinerer Eigenwert
    yy, xx = np.mgrid[0:lam2.shape[0], 0:lam2.shape[1]]; inn = (xx - u * s) ** 2 + (yy - v * s) ** 2 <= (rp * s) ** 2
    L = np.where(inn, lam2, 0.0); mx = (L == cv2.dilate(L, np.ones((9, 9), np.uint8))) & (L > ECK_MIN)
    py, px = np.nonzero(mx); st = L[py, px]; o = np.argsort(-st)[:N_KAND]; o = o[st[o] >= KAND_REL * st[o[0]]] if len(o) else o
    return np.stack([px[o] / s, py[o] / s], 1).astype(float), st[o], rp


def _tri(Ci, di, Cj, dj):
    """Mittelpunkt des kleinsten Abstands zweier Strahlen (vektorisiert ueber Kandidaten: di (a,3), dj (b,3)) -> (a,b,3), Abstand (a,b), Schnittwinkel Grad (a,b)."""
    c = np.einsum("ak,bk->ab", di, dj); w0 = Ci - Cj; d_ = di @ w0; e_ = dj @ w0; den = 1 - c * c
    ok = den > 1e-9; den = np.where(ok, den, 1.0)
    si = (c * e_[None, :] - d_[:, None]) / den; sj = (e_[None, :] - c * d_[:, None]) / den
    Pi = Ci + si[..., None] * di[:, None, :]; Pj = Cj + sj[..., None] * dj[None, :, :]
    return 0.5 * (Pi + Pj), np.linalg.norm(Pi - Pj, axis=-1) + np.where(ok, 0, 1e9), np.degrees(np.arccos(np.clip(c, -1, 1))), si, sj


def _zustimmung(P, F, tol):
    """Je Foto naechster Kandidat zur Projektion von P: -> Liste (Foto-Index, Kandidatenindex, Abstand px)."""
    out = []
    for i, f in enumerate(F):
        if len(f["cand"]) == 0: continue
        u, v, zc = f["pr"](P[None])
        if zc[0] < 0.5: continue
        d = np.hypot(f["cand"][:, 0] - u[0], f["cand"][:, 1] - v[0]); j = int(np.argmin(d))
        if d[j] <= tol: out.append((i, j, float(d[j])))
    return out


def _verfeinern(P, F, zust, tol):
    from scipy.optimize import least_squares
    def res(p):
        r = []
        for i, j, _ in zust:
            u, v, _z = F[i]["pr"](p[None]); r += [u[0] - F[i]["cand"][j, 0], v[0] - F[i]["cand"][j, 1]]
        return np.array(r)
    return least_squares(res, P, loss="soft_l1", f_scale=tol / 2).x


def spreizung(P, F, idx):
    d = []
    for i in idx:
        v = F[i]["C"] - P; d.append(v / np.linalg.norm(v))
    d = np.array(d); return float(np.degrees(np.arccos(np.clip(d @ d.T, -1, 1))).max()) if len(d) > 1 else 0.0


def fenster_aus_hypothese(D, ecke):
    """FENSTERREGEL (13.12.2026, VOR dem Tor gegen die Marken festgelegt, Register tools/schwellen_register.json 'FENSTERREGEL'): Suchfenster einer Ecke der
    Anschlussdach-Stufe (D = daecher[0] aus anschlussdach.json, Hypothese der Stufe, KEINE Hand-/Codex-Marken) -> (zentrum, r_horizontal, r_vertikal).
    Traufecke 'L'/'R': x,y = Eckpunkt D['punkte'][ecke] der Stufe (Kantenmessung), z = Mitte des Hypothesenraums z_E = Kegel-Traufhoehe, r_vertikal = TRAUF_BAND
    (halbe Breite des Hypothesenraums z_E); 'B' (First an der Wand): x,y = Wandfuss (ANNAHME der Stufe: First in der Ebene Achse -> Wand), z = Mitte des
    Hypothesenraums z_B, r_vertikal = dessen halbe Breite. r_horizontal = POLY_E_LAENGS (Laengs-Unsicherheit der Eckmessung der Stufe, nicht aus dem Tor).
    Ellipsoid: horizontal r_h, vertikal r_v. Keine Zahl dieser Regel stammt aus Marken oder aus der Sicht auf die Echtdaten-Peilung."""
    AM = _AM(); r = D["raster"]; rh = AM.POLY_E_LAENGS
    if ecke == "B":
        zb = r["z_B"]; return [D["wand"]["fuss"][0], D["wand"]["fuss"][1], 0.5 * (zb[0] + zb[1])], rh, 0.5 * (zb[1] - zb[0])
    ze = r["z_E"]; return [D["punkte"][ecke][0], D["punkte"][ecke][1], 0.5 * (ze[0] + ze[1])], rh, 0.5 * (ze[1] - ze[0])


def im_fenster(P, zentrum, rh, rz):
    d = np.asarray(P, float) - np.asarray(zentrum, float); return (math.hypot(d[0], d[1]) / rh) ** 2 + (d[2] / rz) ** 2 <= 1.0 + 1e-9


def _grad(f):
    """Normierter Gradient des Fotos (wie kandidaten), einmal je Foto."""
    if "g" in f: return f["g"]
    g = f["gray"]; h, w = g.shape; sc = min(1.0, BILD_MAX / max(h, w)); g = cv2.resize(g, None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA) if sc < 1 else g
    g = cv2.GaussianBlur(g.astype(np.float32), (0, 0), 1.0); gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3); gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)
    ref = max(float(np.percentile(np.hypot(gx, gy), 95)), REF_MIN); f["g"] = (gx / ref, gy / ref, sc); return f["g"]


def kanten_evidenz(f, A, B):
    """Wie sehr ist die projizierte Strecke A->B (3D) im Foto EINE Kante? = (Gradientenenergie quer - laengs) / (Summe + Rauschboden) im Band, 0..1 (Textur ~0, glatt ~0, Linie ~1)."""
    gx, gy, sc = _grad(f); ua, va, za = f["pr"](np.asarray(A, float)[None]); ub, vb, zb = f["pr"](np.asarray(B, float)[None])
    if za[0] < 0.5 or zb[0] < 0.5: return None
    a = np.array([ua[0], va[0]]) * sc; b = np.array([ub[0], vb[0]]) * sc; L = float(np.linalg.norm(b - a))
    if L < 2 * ENDE_BAND_PX: return None
    m = np.zeros(gx.shape, np.uint8); cv2.line(m, tuple(int(round(x)) for x in a), tuple(int(round(x)) for x in b), 1, 2 * ENDE_BAND_PX + 1); m = m > 0
    if m.sum() < 10: return None
    t = (b - a) / L; n = np.array([-t[1], t[0]]); gq = gx[m] * n[0] + gy[m] * n[1]; gl = gx[m] * t[0] + gy[m] * t[1]
    q = float(np.sum(gq ** 2)); l = float(np.sum(gl ** 2)); return (q - l) / (q + l + 0.01 * m.sum())


def ende_score(F, idx, P, d):
    """Endpunkt-Bedingung: die Kante laeuft von P in Richtung d (3D, Einheitsvektor) und ENDET in P. Je Foto Evidenz(P+d*[S0,S1]) - Evidenz(P-d*[S0,S1]); Median ueber die Fotos."""
    sc = []
    for i in idx:
        e_in = kanten_evidenz(F[i], P + ENDE_S0 * d, P + ENDE_S1 * d); e_out = kanten_evidenz(F[i], P - ENDE_S0 * d, P - ENDE_S1 * d)
        if e_in is not None and e_out is not None: sc.append(e_in - e_out)
    return (float(np.median(sc)) if len(sc) >= MIN_FOTOS else None), len(sc)


def zufall_erwartung(F, n, tol, n_saat=1):
    """Zufallszustimmung (13.12.2026, Zweig ecken-zufall-1213): ohne Ecke liegt in Foto i ein Kandidat mit Wahrscheinlichkeit p_i = min(1, k_i * tol^2 / r_i^2)
    zufaellig <= tol px neben der Projektion irgendeines Punkts im Fenster (k_i Kandidaten gleichverteilt auf der Fensterscheibe, Radius r_i px).
    A-contrario (Desolneux/Moisan/Morel): die 2 Startfotos stimmen per Bau zu, die uebrigen n-2 zufaellig ~ Poisson(erwartet); es wurden n_saat Starthypothesen
    geprueft -> NFA = n_saat * P(Poisson(erwartet) >= n-2) = erwartete Zahl gleich gut gestuetzter Zufallshypothesen. log10_nfa < ZUFALL_LOG_NFA = keine Zufallsecke.
    -> dict(erwartet = Summe p_i, streu, z = (n - erwartet) / streu, ueberschuss = n / erwartet, n_saat, log10_nfa)."""
    from scipy.stats import poisson
    p = np.array([min(1.0, len(f["cand"]) * tol * tol / max(f["rp"], 1e-6) ** 2) for f in F]) if F else np.zeros(0)
    e = float(p.sum()); s = float(math.sqrt(max((p * (1 - p)).sum(), 1e-9)))
    lnfa = math.log10(max(n_saat, 1)) + float(poisson.logsf(n - 3, max(e, 1e-9))) / math.log(10)
    return dict(erwartet=round(e, 2), streu=round(s, 2), z=round((n - e) / s, 2), ueberschuss=round(n / max(e, 1e-6), 2), n_saat=int(n_saat), log10_nfa=round(lnfa, 2))


def kantenrichtungen(gray, uv):
    """Kantenrichtungen am Eckkandidaten uv (Originalpixel): Gradient-Hauptrichtungen im Ring RICHT_RING (zwei staerkste Orientierungen >= 30 Grad auseinander, je verfeinert
    per Doppelwinkelmittel +-12 Grad). -> Liste (Kantenwinkel rad im Bild, Energieanteil), 0-2 Eintraege; zweite nur ab RICHT_ZWEIT."""
    h, w = gray.shape; s = min(1.0, BILD_MAX / max(h, w)); x0, y0 = uv[0] * s, uv[1] * s; R = RICHT_RING[1]; xa, ya = int(x0) - R - 2, int(y0) - R - 2
    if xa < 0 or ya < 0 or xa + 2 * R + 5 >= w * s or ya + 2 * R + 5 >= h * s: return []
    big = cv2.resize(gray, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else gray
    g = cv2.GaussianBlur(big[ya:ya + 2 * R + 5, xa:xa + 2 * R + 5].astype(np.float32), (0, 0), 1.0)
    gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3); gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3); yy, xx = np.mgrid[0:g.shape[0], 0:g.shape[1]]
    rr = np.hypot(xx + xa - x0, yy + ya - y0); ring = (rr >= RICHT_RING[0]) & (rr <= R); E = (gx ** 2 + gy ** 2)[ring]
    if E.sum() <= 0: return []
    th = np.arctan2(gy[ring], gx[ring]) % np.pi; hist = np.bincount((np.degrees(th) // 5).astype(int) % 36, weights=E, minlength=36)
    sm = hist + np.roll(hist, 1) + np.roll(hist, -1) + np.roll(hist, 2) + np.roll(hist, -2); i1 = int(np.argmax(sm)); idx = np.arange(36)
    dd = np.minimum(np.abs(idx - i1), 36 - np.abs(idx - i1)); i2 = int(np.argmax(np.where(dd >= 6, sm, -1))); out = []
    for i in (i1, i2):
        c = math.radians(5 * i + 2.5); dth = np.abs((th - c + np.pi / 2) % np.pi - np.pi / 2); m = dth <= math.radians(12)
        if E[m].sum() <= 0: continue
        a = 0.5 * math.atan2(float(np.sum(E[m] * np.sin(2 * th[m]))), float(np.sum(E[m] * np.cos(2 * th[m])))); anteil = float(E[m].sum() / E.sum())
        if i == i1 or anteil >= RICHT_ZWEIT: out.append((a + math.pi / 2, anteil))               # Kante steht senkrecht zum Gradienten
    return out


def kantenebene(f, uv, winkel):
    """Ebenennormale (Kamera C + Bildlinie durch uv mit Richtung winkel) -> Einheitsvektor, oder None."""
    t = np.array([math.cos(winkel), math.sin(winkel)]); p = np.array(uv, float)
    C, d1 = strahl(f["K"], p[0] - 12 * t[0], p[1] - 12 * t[1]); _, d2 = strahl(f["K"], p[0] + 12 * t[0], p[1] + 12 * t[1]); n = np.cross(d1, d2); L = np.linalg.norm(n)
    return None if L < 1e-9 else n / L


def richtungs_konsistenz(F, z0, frei=None, tol_grad=None):
    """Richtungs-Konsistenz (ecken-richtung-1213): je zustimmendem Foto bis zu 2 Bildkantenrichtungen am Kandidaten -> je eine Ebene durch Kamerazentrum und Kantenlinie.
    Die 3D-Kantenrichtung ist der Schnitt der Ebenen mehrerer Fotos (RANSAC ueber Fotopaare x Ebenenwahl; Passung asin(|n.D|) <= tol). Zwei 3D-Richtungen D1, D2
    (>= RICHT_WINKEL_MIN auseinander); die zweite nutzt je Foto die ANDERE Ebene als die erste. Mass: n_beide = Fotos, deren zwei Ebenen zu D1 UND D2 passen,
    rms_grad = RMS der Passungswinkel (Restfehler der Passenden), n_d1/n_d2. frei = optionale Liste (je z0-Eintrag, True = Strahl unverdeckt)."""
    tol = math.sin(math.radians(RICHT_TOL_GRAD if tol_grad is None else tol_grad)); N = []
    for k, (i, j, _) in enumerate(z0):
        if frei is not None and not frei[k]: continue
        rs = kantenrichtungen(F[i]["gray"], F[i]["cand"][j]); ns = [n for n in (kantenebene(F[i], F[i]["cand"][j], a) for a, _s in rs) if n is not None]
        if ns: N.append(ns)
    res = dict(n_fotos_richtung=len(N), n_zwei=sum(1 for ns in N if len(ns) >= 2), n_d1=0, n_d2=0, n_beide=0, rms_grad=None, winkel_d1d2=None)
    if len(N) < MIN_FOTOS: return res
    def passt(ns, D, ausser=None):
        r = [(abs(float(n @ D)), q) for q, n in enumerate(ns) if q != ausser]; return min(r) if r else (9.0, None)
    smin = math.sin(math.radians(10)); best = None
    for a in range(len(N)):
        for b in range(a + 1, len(N)):
            for na in N[a]:
                for nb in N[b]:
                    D = np.cross(na, nb); L = np.linalg.norm(D)
                    if L < smin: continue
                    D /= L; ins = [passt(ns, D) for ns in N]; c = sum(1 for r, _ in ins if r <= tol)
                    if best is None or c > best[0]: best = (c, D, [q for r, q in ins])
    if best is None: return res
    c1, D1, q1 = best; res["n_d1"] = c1; best2 = None
    for a in range(len(N)):
        for b in range(a + 1, len(N)):
            for na in N[a]:
                for nb in N[b]:
                    D = np.cross(na, nb); L = np.linalg.norm(D)
                    if L < smin: continue
                    D /= L; w = math.degrees(math.acos(min(1.0, abs(float(D @ D1)))))
                    if w < RICHT_WINKEL_MIN: continue
                    ins = []
                    for k, ns in enumerate(N):
                        r1, _ = passt(ns, D1); ok1 = r1 <= tol; r2, _ = passt(ns, D, ausser=q1[k] if ok1 else None); ins.append((ok1, r2 <= tol))
                    c2 = sum(1 for _, o in ins if o); cb = sum(1 for o1, o2 in ins if o1 and o2)
                    if best2 is None or (cb, c2) > (best2[0], best2[1]): best2 = (cb, c2, D, w)
    if best2 is None: return res
    cb, c2, D2, w = best2; res.update(n_d2=c2, n_beide=cb, winkel_d1d2=round(w, 1))
    rr = [r for r in (passt(ns, D1)[0] for ns in N) if r <= tol] + [r for r in (passt(ns, D2)[0] for ns in N) if r <= tol]
    if rr: res["rms_grad"] = round(math.degrees(math.asin(min(1.0, math.sqrt(float(np.mean(np.square(rr))))))), 2)
    return res


def verdeckt_frei(ri, Cs, X, tol):
    """Verdeckungsprobe: Strahl Kamera -> Punkt X gegen das Modell (trimesh-RayMeshIntersector). frei = der Strahl trifft vor X (um mehr als tol) KEINE Modellflaeche."""
    Cs = np.asarray(Cs, float); d = np.asarray(X, float) - Cs; L = np.linalg.norm(d, axis=1); d = d / L[:, None]; frei = np.ones(len(Cs), bool)
    loc, ir, _ = ri.intersects_location(Cs, d, multiple_hits=False)
    for p, i in zip(loc, ir):
        if np.linalg.norm(p - Cs[i]) < L[i] - tol: frei[i] = False
    return frei


def peilen(fotos, zentrum, radius, tol=TOL_PX, log=lambda *a: None, radius_z=None, richtung=None, modell=None):
    """fotos: Liste dict(name, K, gray) (gray = Originalbild Graustufen, Groesse wie K['bild']). radius = horizontaler Radius; radius_z (optional) = vertikaler
    Radius (Ellipsoid, Regel fenster_aus_hypothese); ohne radius_z Kugel. richtung (optional): Funktion P -> Einheitsvektor der Kante, die in P ENDET
    (Endpunkt-Bedingung; loest nur Mehrdeutigkeit zwischen gleich gut gestuetzten Hypothesen, wenn genau EINE davon die Kante enden laesst). -> dict (siehe Modul-Docstring)."""
    AM = _AM(); zentrum = np.asarray(zentrum, float); F = []; tr = dict(fotos=len(fotos), mit_fenster=0, mit_kandidaten=0)
    rz = radius if radius_z is None else radius_z; rmax = max(radius, rz)
    for f in fotos:
        K = f["K"]; c, st, rp = kandidaten(f["gray"], K, zentrum, rmax)
        if rp < MIN_PX_FENSTER: continue
        tr["mit_fenster"] += 1
        if len(c) == 0: continue
        tr["mit_kandidaten"] += 1; C, d = strahl(K, c[:, 0], c[:, 1]); F.append(dict(name=f["name"], K=K, gray=f["gray"], cand=c, st=st, C=C, d=d, pr=AM.projektion(K)[2], rp=rp))
    out = dict(gueltig=False, grund="", punkt=None, fotos=[], n_fotos=0, spreizung_grad=0.0, fehler_px_median=None, fehler_px_max=None, trichter=tr,
               suchfenster=dict(zentrum=zentrum.tolist(), radius_m=radius, radius_z_m=rz), tol_px=tol)
    if tr["mit_kandidaten"] < MIN_FOTOS:
        out["grund"] = f"nur {tr['mit_kandidaten']} Fotos mit Eckkandidat im Fenster (< {MIN_FOTOS})"; out["rc"] = 4 if tr["mit_fenster"] < MIN_FOTOS else 3; return out
    hyp = []; versuche = 0; n_saat = 0
    for a in range(len(F)):
        for b in range(a + 1, len(F)):
            Fa, Fb = F[a], F[b]
            if len(Fa["cand"]) * len(Fb["cand"]) == 0: continue
            P, ab, wk, _, _ = _tri(Fa["C"], Fa["d"], Fb["C"], Fb["d"]); versuche += P.shape[0] * P.shape[1]
            dd = P - zentrum; ok = (wk >= SAAT_WINKEL) & ((np.hypot(dd[..., 0], dd[..., 1]) / radius) ** 2 + (dd[..., 2] / rz) ** 2 <= 1.0) & (ab < 0.5 * rmax)
            n_saat += int(ok.sum())
            for ia, ib in zip(*np.nonzero(ok)):
                Pp = P[ia, ib]; z = _zustimmung(Pp, F, tol)
                if len(z) >= MIN_FOTOS: hyp.append((len(z), -sum(q[2] for q in z), Pp, z))
            if versuche > MAX_VERSUCHE: break
        if versuche > MAX_VERSUCHE: break
    if not hyp:
        out["grund"] = f"keine Hypothese mit >= {MIN_FOTOS} zustimmenden Fotos (Startpaare {versuche}, Fotos mit Kandidat {len(F)})"; out["rc"] = 3; return out
    hyp.sort(key=lambda h: (h[0], h[1]), reverse=True)
    n0, _, P0, z0 = hyp[0]
    for _ in range(3):                                                                      # Verfeinern und Zustimmung neu bestimmen
        P1 = _verfeinern(P0, F, z0, tol); z1 = _zustimmung(P1, F, tol)
        if len(z1) < len(z0): break
        P0, z0 = P1, z1
    idx = [i for i, _, _ in z0]; sp = spreizung(P0, F, idx); err = [e for _, _, e in z0]
    alt = []                                                                               # verschiedene Hypothesen (> EINDEUTIG_M auseinander), beste zuerst
    for h in hyp:
        if np.linalg.norm(h[2] - P0) > EINDEUTIG_M and all(np.linalg.norm(h[2] - q[2]) > EINDEUTIG_M for q in alt): alt.append(h)
    zw = [h for h in alt if h[0] >= ZWEIT_ANTEIL * len(z0)]                                 # andere Ecke fast so gut gestuetzt: mehrdeutig
    ende = None
    if richtung is not None and zw:                                                          # Endpunkt-Bedingung: genau eine der gleich guten Hypothesen laesst die Kante enden
        cs = [(P0, z0)] + [(h[2], h[3]) for h in zw]                                  # zw = verschiedene (> EINDEUTIG_M) gleich gut gestuetzte Hypothesen
        sc_ = []
        for Pc, zc_ in cs:
            Pc = _verfeinern(Pc, F, zc_, tol) if len(zc_) >= MIN_FOTOS else Pc
            sc_.append((ende_score(F, [i for i, _, _ in zc_], Pc, richtung(Pc)), Pc, zc_))
        ende = [dict(punkt=np.round(q[1], 3).tolist(), score=None if q[0][0] is None else round(q[0][0], 3), n_fotos_score=q[0][1], n_fotos=len(q[2])) for q in sc_]
        gut = [q for q in sc_ if q[0][0] is not None and q[0][0] >= ENDE_MIN]
        if len(gut) == 1:
            P0 = gut[0][1]; zw = []; z0 = _zustimmung(P0, F, tol); idx = [i for i, _, _ in z0]; sp = spreizung(P0, F, idx); err = [e for _, _, e in z0]
    out["zufall"] = zufall_erwartung(F, len(z0), tol, n_saat)
    out["richtung"] = richtungs_konsistenz(F, z0)                                                           # alle zustimmenden Fotos
    if modell is not None:                                                                                    # Verdeckungsprobe am gefundenen Punkt (Toleranz = Fensterradius)
        fr = verdeckt_frei(modell, [F[i]["C"] for i, _, _ in z0], P0, rmax); out["n_frei"] = int(fr.sum()); out["richtung_frei"] = richtungs_konsistenz(F, z0, frei=list(fr))
    out.update(ende_pruefung=ende, punkt=np.round(P0, 4).tolist(), n_fotos=len(z0), spreizung_grad=round(sp, 1), fehler_px_median=round(float(np.median(err)), 2), fehler_px_max=round(float(max(err)), 2),
               fotos=[dict(foto=F[i]["name"], kandidat_px=np.round(F[i]["cand"][j], 1).tolist(), reproj_px=round(e, 2), staerke=round(float(F[i]["st"][j]), 3),
                           richtung_grad=round(math.degrees(math.atan2(F[i]["C"][1] - P0[1], F[i]["C"][0] - P0[0])), 1)) for i, j, e in z0],
               zweitbeste=dict(n=zw[0][0], punkt=np.round(zw[0][2], 3).tolist()) if zw else None,
               alternativen=[dict(n=h[0], punkt=np.round(h[2], 3).tolist(), fehler_px_mittel=round(-h[1] / h[0], 2)) for h in alt[:5]])
    if not im_fenster(P0, zentrum, radius, rz): out["grund"] = "Punkt ausserhalb des Suchfensters"
    elif len(z0) < MIN_FOTOS: out["grund"] = f"nur {len(z0)} Fotos"
    elif sp < MIN_SPREIZ: out["grund"] = f"Blickrichtungs-Spreizung {sp:.1f} Grad < {MIN_SPREIZ}"
    elif zw: out["grund"] = f"mehrdeutig: zweite Hypothese mit {zw[0][0]} Fotos bei {np.round(zw[0][2], 2).tolist()}"
    elif out["zufall"]["z"] < ZUFALL_Z_MIN: out["grund"] = f"Zufallsecke moeglich: Zustimmung {len(z0)} Fotos, Zufall erwartet {out['zufall']['erwartet']}, z {out['zufall']['z']} < {ZUFALL_Z_MIN}"
    elif RICHTUNG_PRUEFEN and (out.get("richtung_frei") or out["richtung"])["n_beide"] < RICHT_MIN_FOTOS:
        _r = out.get("richtung_frei") or out["richtung"]; out["grund"] = f"Richtungen nicht konsistent: nur {_r['n_beide']} Fotos mit beiden Kantenrichtungen zu 3D-Richtungen passend (< {RICHT_MIN_FOTOS})"
    else: out["gueltig"] = True; out["grund"] = "ok"
    out["rc"] = 0 if out["gueltig"] else 3; return out


VERDECKUNG_FOTOWAHL = False  # Schalter (Standard AUS bis zur Abnahme, bestehende Tore bleiben unveraendert); an: fotos_laden(verdeckung=True, modell=<trimesh>) bzw. CLI --verdeckung <STL>
BLICK_MAX_GRAD = 80.0        # Grad: Blickwinkel Sehstrahl <-> Wandnormale hoechstens (streifend: Wand um >= 80 Grad schief gesehen, Kante/Fenster nicht beurteilbar; Auftrag Plan F 13.12.)
RAND_PX = 40                 # px Mindestabstand des Fensterpunkts zum Bildrand bei eingeschalteter Verdeckungswahl (Verzeichnung k1 + Kalibrierrest; Fenster selbst darf hinausragen)


def ray_modell(mesh):
    """trimesh-RayMeshIntersector fuer das Modell (Weltrahmen)."""
    from trimesh.ray.ray_triangle import RayMeshIntersector
    try:
        from trimesh.ray.ray_pyembree import RayMeshIntersector as _E; return _E(mesh)
    except Exception: return RayMeshIntersector(mesh)


def verdeckt_frei(ri, Cs, X, tol):
    """Verdeckungsprobe (Vorbild Zweig ecken-richtung-1213, f7f5dd311): Strahl Kamera -> Punkt X gegen das Modell. frei = der Strahl trifft vor X (um mehr als tol) KEINE Modellflaeche."""
    Cs = np.asarray(Cs, float); d = np.asarray(X, float) - Cs; L = np.linalg.norm(d, axis=1); d = d / L[:, None]; frei = np.ones(len(Cs), bool)
    loc, ir, _ = ri.intersects_location(Cs, d, multiple_hits=False)
    for p, i in zip(loc, ir):
        if np.linalg.norm(p - Cs[i]) < L[i] - tol: frei[i] = False
    return frei


def flaechennormale(mesh, X):
    """Normale der dem Punkt X naechsten Modellflaeche (Wandnormale; ANNAHME: Fensterzentrum liegt naeher an der gemeinten Wand als an jeder anderen)."""
    import trimesh
    _, _, tid = trimesh.proximity.closest_point(mesh, np.asarray(X, float)[None]); return np.asarray(mesh.face_normals[tid[0]], float)


def sicht_frei(ri, Cs, X, normale, tol, max_grad=None):
    """Je Kamera '' (sieht den Punkt frei) | 'verdeckt' (Strahl trifft vorher das Modell) | 'streifend' (Blickwinkel zur Wandnormalen >= max_grad, Standard BLICK_MAX_GRAD)."""
    max_grad = BLICK_MAX_GRAD if max_grad is None else max_grad; Cs = np.asarray(Cs, float); X = np.asarray(X, float)
    fr = verdeckt_frei(ri, Cs, X, tol); out = []
    for C, f in zip(Cs, fr):
        if not f: out.append("verdeckt"); continue
        if normale is not None:
            v = C - X; c = abs(float(np.dot(v, normale))) / (np.linalg.norm(v) * np.linalg.norm(normale) + 1e-12)
            if math.degrees(math.acos(min(1.0, c))) >= max_grad: out.append("streifend"); continue
        out.append("")
    return out


def im_bild(u, v, W, H, rand=0):
    """Punkt (u, v) liegt im Bild mit Rand rand (px)."""
    return rand <= u < W - rand and rand <= v < H - rand


def sicht_kandidaten(od, fd, zentrum, radius, protokoll=None, radius_z=None, verdeckung=None, modell=None, normale=None, log=print):
    """Kalibrierte Fotos, die das Suchfenster sehen: -> (Liste (rp, az, el, C, name, K, pfad), Zaehler dict(k_dateien, im_bild, frei, verdeckt, streifend)).
    verdeckung (None = Schalter VERDECKUNG_FOTOWAHL): zusaetzlich Bildrand RAND_PX, Strahl Kamera -> Fensterzentrum gegen das Modell (modell = trimesh) und Blickwinkel < BLICK_MAX_GRAD."""
    import fassade_ein_foto as FE, pfade
    AM = _AM(); mp = protokoll or os.path.join(od, "messprotokoll"); zentrum = np.asarray(zentrum, float); kand = []; n_k = 0
    an = VERDECKUNG_FOTOWAHL if verdeckung is None else verdeckung; rand = RAND_PX if an else 0
    if an and modell is None: raise ValueError("Verdeckungswahl an, aber kein Modell (trimesh) uebergeben")
    for kf in sorted(glob.glob(os.path.join(mp, "K-*.json"))):
        n = os.path.basename(kf)[2:-5]; n_k += 1; K = FE.kamera(kf)
        if K is None: continue
        p = sorted(glob.glob(os.path.join(fd, glob.escape(n) + ".*"))) or sorted(glob.glob(os.path.join(fd, glob.escape(n) + "_*"))) or list(pfade.foto_aus_k(K) or [])
        if not p or str((K.get("sfm_guete") or {}).get("klasse")) == "schlecht": continue
        R, t, pr = AM.projektion(K); u, v, zc = pr(zentrum[None]); W, H = (K.get("bild") or [2 * K["cx"], 2 * K["cy"]])[:2]
        rp = K["f_px"] * max(radius, radius_z or 0) / max(float(zc[0]), 1e-6)
        if zc[0] < 0.5 or rp < MIN_PX_FENSTER or not im_bild(u[0], v[0], W, H, rand): continue
        C = -R.T @ t; az = math.degrees(math.atan2(C[1] - zentrum[1], C[0] - zentrum[0])); el = math.degrees(math.atan2(C[2] - zentrum[2], math.hypot(*(C[:2] - zentrum[:2]))))
        kand.append((rp, az, el, C, n, K, p[0]))
    z = dict(k_dateien=n_k, im_bild=len(kand), frei=len(kand), verdeckt=0, streifend=0)
    if an and kand:
        if normale is None: normale = flaechennormale(modell, zentrum)
        g = sicht_frei(ray_modell(modell), [k[3] for k in kand], zentrum, normale, max(radius, radius_z or 0))
        z.update(verdeckt=g.count("verdeckt"), streifend=g.count("streifend")); kand = [k for k, gg in zip(kand, g) if gg == ""]; z["frei"] = len(kand)
        log(f"ECKEN-PEILUNG Sichtwahl (Verdeckung AN): im Bild {z['im_bild']} -> frei sehend {z['frei']} (verdeckt {z['verdeckt']}, streifend {z['streifend']})")
    return kand, z


def fotos_laden(od, fd, zentrum, radius, max_fotos=40, protokoll=None, log=print, radius_z=None, verdeckung=None, modell=None, normale=None):
    """Kalibrierte Fotos, die das Suchfenster sehen (im Bild, Bundle-Guete nicht schlecht), je Richtungsfach (Azimut x Hoehe) reihum, Standorte < DOPPEL_M zaehlen einmal.
    Mit verdeckung=True (Standard Schalter AUS): nur Fotos, die den Punkt frei sehen (siehe sicht_kandidaten)."""
    AM = _AM(); kand, z = sicht_kandidaten(od, fd, zentrum, radius, protokoll, radius_z, verdeckung, modell, normale, log); n_k = z["k_dateien"]
    faecher = {}
    for rp, az, el, C, n, K, p in sorted(kand, key=lambda x: -x[0]): faecher.setdefault((int((az + 180) // AM.FACH_GRAD), int((el + 90) // AM.FACH_GRAD)), []).append((C, n, K, p))
    gew = []
    while len(gew) < max_fotos and any(faecher.values()):
        for k in sorted(faecher):
            while faecher[k] and len(gew) < max_fotos:
                C, n, K, p = faecher[k].pop(0)
                if any(np.linalg.norm(C - G[0]) < AM.DOPPEL_M for G in gew): continue
                gew.append((C, n, K, p)); break
    log(f"ECKEN-PEILUNG Fotowahl: K-Dateien {n_k}, sehen das Fenster {len(kand)}, gewaehlt {len(gew)}")
    res = []
    for C, n, K, p in gew:
        im = cv2.imread(p, cv2.IMREAD_GRAYSCALE)
        if im is not None: res.append(dict(name=n, K=K, gray=im))
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("objekt"); ap.add_argument("--punkt", type=float, nargs=3); ap.add_argument("--radius", type=float)
    ap.add_argument("--radius_z", type=float, default=None, help="vertikaler Radius (Ellipsoid) zu --punkt/--radius"); ap.add_argument("--hypothese", default=None, help="anschlussdach.json der Stufe: Fenster per Fensterregel (statt --punkt/--radius)"); ap.add_argument("--ecke", default=None, choices=["B", "L", "R"])
    ap.add_argument("--endpunkt", action="store_true", help="nur --ecke B: Endpunkt-Bedingung (First laeuft von der Wand zur Kegelspitze, endet an der Wand)")
    ap.add_argument("--aus", default=None); ap.add_argument("--max_fotos", type=int, default=40); ap.add_argument("--protokoll", default=None); ap.add_argument("--fotos", default=None)
    ap.add_argument("--verdeckung", default=None, help="Modell-STL (Massstab 1:87 wie fotokanten_tor.stl_laden): Fotowahl mit Verdeckungs-/Blickwinkel-/Randpruefung (Schalter, Standard AUS)")
    a = ap.parse_args(argv); od = os.path.dirname(os.path.abspath(a.objekt)); obj = json.load(open(a.objekt))
    fd = a.fotos or os.path.join(os.path.dirname(os.path.dirname(od)), obj["fotos_dir"])
    rz = a.radius_z; ri = None
    if a.hypothese:
        D = json.load(open(a.hypothese)); D = D["daecher"][0] if "daecher" in D else D; a.punkt, a.radius, rz = fenster_aus_hypothese(D, a.ecke)
        if a.endpunkt and a.ecke == "B":
            sp_ = np.array(D["achse"] + [D["kegel"]["z_spitze"]], float); ri = lambda P: (sp_ - P) / np.linalg.norm(sp_ - P)
    mo = None
    if a.verdeckung:
        import fotokanten_tor as FK, trimesh; m_ = FK.stl_laden(a.verdeckung, 87 / 1000.0); mo = trimesh.Trimesh(m_.vertices, m_.faces, process=True); mo.merge_vertices()
    fo = fotos_laden(od, fd, a.punkt, a.radius, a.max_fotos, a.protokoll, radius_z=rz, verdeckung=bool(a.verdeckung), modell=mo); out = peilen(fo, a.punkt, a.radius, radius_z=rz, richtung=ri)
    print(f"ECKEN-PEILUNG {'GUELTIG' if out['gueltig'] else 'KEINE ECKE'}: {out['grund']}; Punkt {out['punkt']}, {out['n_fotos']} Fotos, Spreizung {out['spreizung_grad']} Grad, Fehler Median/Max {out['fehler_px_median']}/{out['fehler_px_max']} px")
    if a.aus: json.dump(out, open(a.aus, "w"), indent=1, ensure_ascii=False)
    return out["rc"]


if __name__ == "__main__":
    sys.exit(main())
