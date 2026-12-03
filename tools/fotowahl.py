#!/usr/bin/env python3
"""fotowahl.py - FOTOWAHL JE BAUTEIL, EINE Stelle fuer alle Stufen (03.12.2026, Methodenwechsel Nutzer 22:00, PLAN_HANDMODELL_IN_KETTE 'Stand').
Synonyme: gute Fotos, Bildwahl je Bauteil, Fotoauswahl fuer Messung, Messfotos, Fotoliste, Foto-Rang.
Verwandt: tools/rueckprojektion.gute_fotos (Rang px_je_m + Schaerfe aus teil_fotoform-Berichten), tools/galerie_punkte.py (eigene Galerie-Fotowahl),
tools/bauteil_korrektur.fotos_fuer_zone (nur Geometrie), tools/bildschaerfe.py (Schaerfe ganzer Eingangsfotos, sieht nur 2 px), tools/foto_stoermaske.py (Stoerer),
tools/foto_suche.py (Suche vom Foto aus, Hauptnutzer).

WARUM: V3 war gut, weil der Agent beim Punktepicken je Bauteil scharfe, nahe, frontale, freie Fotos waehlte. Die Rueckrechnung (kette_echt6, echt 0/5)
nahm die Fotos aus bauteil_korrektur.fotos_fuer_zone (nur Geometrie): das stark verwackelte 113432 zaehlte fuer die Durchfahrt mit. Hier je Foto:
  sicht   Anteil der Zonenproben (9 x 9 auf der Bezugsebene) im Bild und vor der Kamera >= SICHT_MIN (Mehrheit; Kanten am Rand misst foto_suche je Zeile)
  blick   cos(Winkel Sichtstrahl zur Zonennormalen) >= kante_signiert.VERKUERZUNG_MIN (streifender Blick, gleiche Grenze wie die Kantenmessung)
  aufl    Meter je Pixel an der Zonenmitte <= AUFLOESUNG_MAX_M (eine Kante liegt auf ~0,5 px -> <= SE_MAX_M der Rueckrechnung je Foto)
  kamera  Lagefehler der Kamera am Teil = rms_px x Abstand / f <= rueckprojektion.KAMERA_MAX_M (Druckmass; ohne rms_px: 'unbekannt', zaehlt)
  frei    Anteil der Zonenproben, die die Stoermaske freigibt >= FREI_MIN (Mehrheit; ohne Maske: 'ohne Maske', zaehlt)
  schaerfe Unschaerfe in Fotopixeln (Gradient vor/nach Probe-Glaettung im entzerrten Zonenbild, schlechteste Richtung, schaerfe()), RELATIV zum
          Fotosatz: Median / unschaerfe_px >= SCHAERFE_REL (verwackelt/unscharf raus, auch wenn nah); Rang nach unschaerfe_m (Meter)
Reihenfolge der guten Fotos: Rangsumme (fein aufgeloest, scharf, frontal), Name als Gleichstand. Ergebnis: geordnete Liste + Grund je ausgeschlossenem Foto.
Aufruf (Bibliothek): fotowahl(kameras, zone, bild_laden, maske_laden=None) -> dict(gewaehlt, je_foto, ausgeschlossen, konstanten)
Kamera: Kam (Lochkamera + k1 SIMPLE_RADIAL, Welt -> Originalpixel), Kam.aus_kamjson(name, eintrag kanten/kam.json, rms_px). Zone: zone_fassade(...).
Test: tools/test_foto_suche.py (synthetisch). rc der Bibliothek: keiner (Ausnahmen nur bei kaputter Eingabe)."""
import os, sys, math
import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__))
if HIER not in sys.path: sys.path.insert(0, HIER)

MIN_FOTOS = 3             # Formfamilie/Mass aus >= 3 Fotos (CLAUDE.md, wie rueckprojektion.MIN_FOTOS)
SICHT_MIN = 0.5           # Mehrheit der Zonenproben im Bild (Register: Klasse A)
FREI_MIN = 0.5            # Mehrheit der Zonenproben frei laut Stoermaske (Register: Klasse A, wie stoer_sicht)
SCHAERFE_REL = 0.5        # Unschaerfe unteres Quartil des Satzes / eigene Unschaerfe (px) >= 0,5 (Register: Klasse B, wie galerie_punkte.SCHAERFE_REL; echt 113432 s. Register)
AUFLOESUNG_MAX_M = 0.017  # Meter je Pixel an der Zone (Register: Klasse B = 2 x rueckrechnung.SE_MAX_M)
PROBEN = 9                # Zonenproben je Achse fuer sicht/frei


# ------------------------------------------------------------------------------------------------ Zone + Kamera
def zone_fassade(o, d, n, u0, u1, z0, z1, w0=-0.5, w1=1.5, w_ref=0.0):
    """Zone der Kette (Fassadenrahmen: o/d/n im Grundriss, z senkrecht) -> Zonen-dict (Welt-Ursprung O, Achsen eu/ez/en, Kasten, Tiefenbereich)."""
    O = np.array([float(o[0]), float(o[1]), 0.0]); eu = np.array([float(d[0]), float(d[1]), 0.0]); en = np.array([float(n[0]), float(n[1]), 0.0])
    return dict(O=O, eu=eu / np.linalg.norm(eu), ez=np.array([0.0, 0.0, 1.0]), en=en / np.linalg.norm(en), u0=float(u0), u1=float(u1), z0=float(z0), z1=float(z1),
                w0=float(w0), w1=float(w1), w_ref=float(w_ref))


def zone_achsen(O, eu, ez, en, u0, u1, z0, z1, w0=-0.5, w1=1.5, w_ref=0.0):
    """Zone mit beliebigen Welt-Achsen (Synthetik: z.B. eu = X, ez = Y, en = -Z zur Kamera)."""
    f = lambda v: np.asarray(v, float) / np.linalg.norm(v)
    return dict(O=np.asarray(O, float), eu=f(eu), ez=f(ez), en=f(en), u0=float(u0), u1=float(u1), z0=float(z0), z1=float(z1), w0=float(w0), w1=float(w1), w_ref=float(w_ref))


def zone_punkte(zone, U, Z, W):
    U, Z, W = (np.asarray(a, float) for a in (U, Z, W))
    return zone["O"] + U[..., None] * zone["eu"] + Z[..., None] * zone["ez"] + W[..., None] * zone["en"]


class Kam:
    """Lochkamera Welt -> Originalpixel: Xc = R X + t, x = Xc0/Xc2, Pixel = f x (1 + k1 r^2) + c (COLMAP SIMPLE_RADIAL; k1 0 = entzerrtes Foto)."""

    def __init__(self, name, R, t, f, cx, cy, W, H, k1=0.0, rms_px=None, guete=None):
        self.name = name; self.R = np.asarray(R, float); self.t = np.asarray(t, float); self.f = float(f); self.cx = float(cx); self.cy = float(cy)
        self.W = int(W); self.H = int(H); self.k1 = float(k1 or 0.0); self.rms_px = rms_px; self.guete = guete
        self.C = -self.R.T @ self.t

    @classmethod
    def aus_kamjson(cls, name, k, rms_px=None, guete=None):
        p = k.get("params") or []
        return cls(name, k["Rn"], k["tn"], k["f"], k["cx"], k["cy"], k["W"], k["H"], k1=(p[3] if len(p) > 3 else 0.0), rms_px=rms_px, guete=guete)

    def proj(self, X):
        """X (..., 3) -> (x, y, tiefe) im Originalfoto."""
        X = np.asarray(X, float); Xc = X @ self.R.T + self.t; z = Xc[..., 2]; zs = np.where(np.abs(z) < 1e-6, 1e-6, z)
        x = Xc[..., 0] / zs; y = Xc[..., 1] / zs; g = 1.0 + self.k1 * (x * x + y * y)
        return self.f * x * g + self.cx, self.f * y * g + self.cy, z


# ------------------------------------------------------------------------------------------------ Kennzahlen
def _proben(zone, n=PROBEN):
    uu = np.linspace(zone["u0"], zone["u1"], n); zz = np.linspace(zone["z0"], zone["z1"], n); U, Z = np.meshgrid(uu, zz)
    return zone_punkte(zone, U, Z, np.full_like(U, zone["w_ref"])).reshape(-1, 3)


def geometrie(k, zone):
    """-> dict(sicht, blick_cos, m_je_px, abstand_m, kamera_m) einer Kamera zur Zone (ohne Bild)."""
    P = _proben(zone); x, y, z = k.proj(P)
    im = (z > 0.3) & (x >= 0) & (x < k.W) & (y >= 0) & (y < k.H)
    M = zone_punkte(zone, 0.5 * (zone["u0"] + zone["u1"]), 0.5 * (zone["z0"] + zone["z1"]), zone["w_ref"])
    v = k.C - M; ab = float(np.linalg.norm(v)); cosb = float(v @ zone["en"] / max(ab, 1e-9))
    zc = float((k.R @ M + k.t)[2]); mpx = (zc / k.f) if zc > 0 else float("inf")
    km = (float(k.rms_px) * ab / k.f) if k.rms_px else None
    return dict(sicht=round(float(im.mean()), 3), blick_cos=round(cosb, 3), m_je_px=round(mpx, 5), abstand_m=round(ab, 2), kamera_m=None if km is None else round(km, 4))


def ausschnitt(k, zone, bild):
    """Bildausschnitt (Originalpixel) um die projizierte Zone -> (crop, x0, y0) oder None."""
    P = _proben(zone, 5); x, y, z = k.proj(P); ok = z > 0.3
    if not ok.any(): return None
    x0, x1 = int(max(0, np.floor(x[ok].min()))), int(min(bild.shape[1], np.ceil(x[ok].max()) + 1))
    y0, y1 = int(max(0, np.floor(y[ok].min()))), int(min(bild.shape[0], np.ceil(y[ok].max()) + 1))
    if x1 - x0 < 16 or y1 - y0 < 16: return None
    return bild[y0:y1, x0:x1], x0, y0


def entzerrt(k, zone, bild, px, w=None):
    """Zone auf der Ebene w (Standard w_ref) als entzerrtes Bild im Raster px [m] (Zeile 0 = z1 oben, Spalte 0 = u0), CPU/cv2 (fuer kleine Ausschnitte;
    foto_suche rechnet dasselbe auf der GPU). Feinere Fotos werden vorher flaechentreu (INTER_AREA) auf ~px verkleinert (kein Aliasing). -> (R float32, ok bool)."""
    import cv2
    w = zone["w_ref"] if w is None else w
    uu = np.arange(zone["u0"], zone["u1"] + 1e-9, px); zz = np.arange(zone["z1"], zone["z0"] - 1e-9, -px); U, Z = np.meshgrid(uu, zz)
    x, y, zc = k.proj(zone_punkte(zone, U, Z, np.full_like(U, w)))
    ok = (zc > 0.3) & (x >= 0) & (x <= k.W - 1) & (y >= 0) & (y <= k.H - 1)
    if not ok.any(): return np.zeros(U.shape, np.float32), ok
    x0, y0 = int(max(0, np.floor(x[ok].min()) - 2)), int(max(0, np.floor(y[ok].min()) - 2))
    x1, y1 = int(min(bild.shape[1], np.ceil(x[ok].max()) + 3)), int(min(bild.shape[0], np.ceil(y[ok].max()) + 3))
    c = bild[y0:y1, x0:x1].astype(np.float32); xs, ys = x - x0, y - y0
    s = float(np.median(zc[ok])) / k.f / px                          # Fotopixel / Rasterpixel (< 1: Foto feiner als das Raster)
    if s < 0.8 and min(c.shape) * s >= 4:
        c = cv2.resize(c, (max(1, int(round(c.shape[1] * s))), max(1, int(round(c.shape[0] * s)))), interpolation=cv2.INTER_AREA)
        xs, ys = (xs + 0.5) * s - 0.5, (ys + 0.5) * s - 0.5
    R = cv2.remap(c, xs.astype(np.float32), ys.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    return R.astype(np.float32), ok


def schaerfe(k, zone, bild, sigma_m):
    """Unschaerfe des Fotos an der Zone. Entzerrtes Zonenbild im EIGENEN Raster g = m_je_px (keine Umrechnung), Probe-Glaettung mit sigma_m [m]
    (= sigma_m / g Fotopixel); je Richtung (0/45/90/135 Grad) Verhaeltnis r = p99|Gradient| / p99|Gradient nach Glaettung|. Fuer eine Stufenkante mit
    Gauss-Unschaerfe s gilt r = sqrt(1 + sigma^2 / s^2) -> s = sigma / sqrt(r^2 - 1); die SCHLECHTESTE Richtung zaehlt (Verwacklung ist gerichtet).
    -> dict(unschaerfe_px, unschaerfe_m, r_je_richtung) oder None. Verwacklung/Fokus ist eine Eigenschaft des FOTOS in Pixeln (Bewegung des Bildes waehrend
    der Belichtung); unschaerfe_m = unschaerfe_px x g ist die Folge fuer die Kantenlage in Metern (Rang).
    Echt 03.12. (Durchfahrt f00, Bild 113432 stark verwackelt): Kennzahlen, die nur die feinsten 2 px ansehen (bildschaerfe.kante_rel, Bandverhaeltnis
    G1/G3), lagen fuer 113431/113432 bei 0,5-1,1 x Median = nicht trennbar; hier 4,9 / 5,7 px gegen Median 1,4 px."""
    import cv2
    g = float(geometrie(k, zone)["m_je_px"])
    R, ok = entzerrt(k, zone, bild, g)
    if ok.mean() < SICHT_MIN * 0.5 or R.shape[0] < 16 or R.shape[1] < 16: return None
    R = np.where(ok, R, float(np.median(R[ok]))).astype(np.float32)
    sr = float(sigma_m) / g; G = cv2.GaussianBlur(R, (0, 0), sr)
    rand = int(np.ceil(3 * sr)) * 2 + 1                                  # Glaettung liest +-3 sigma: dort keine Pixel ausserhalb des Fotos
    m = cv2.erode(ok.astype(np.uint8), np.ones((rand, rand), np.uint8)) > 0
    if m.sum() < 64: return None
    gx, gy = cv2.Sobel(R, cv2.CV_32F, 1, 0), cv2.Sobel(R, cv2.CV_32F, 0, 1); sx, sy = cv2.Sobel(G, cv2.CV_32F, 1, 0), cv2.Sobel(G, cv2.CV_32F, 0, 1)
    # Spitzen an KANTEN vergleichen, nicht Perzentile ueber die ganze Zone: Synthetik 03.12. (glatter Putz, Kanten < 1 % der Pixel) - p99 traf im scharfen
    # Bild Rauschen, im geglaetteten die verbreiterten Kanten -> r < 1, frontale scharfe Fotos fielen als 'verwackelt' raus. Kantenbereich = starke
    # Gradienten des GEGLAETTETEN Bildes (>= 0,5 x p99,9, unabhaengig von der eigenen Schaerfe); je Bereich Spitze (Maximum im Fenster +-2 sigma).
    fen = np.ones((2 * int(np.ceil(2 * sr)) + 1,) * 2, np.uint8); rr = []
    for t in np.radians([0.0, 45.0, 90.0, 135.0]):
        c_, s_ = np.cos(t), np.sin(t); a_ = np.abs(c_ * gx + s_ * gy); b_ = np.abs(c_ * sx + s_ * sy)
        E = m & (b_ >= 0.5 * np.percentile(b_[m], 99.9))
        if E.sum() < 20: rr.append(None); continue
        A = cv2.dilate(a_, fen); B = cv2.dilate(b_, fen)
        rr.append(float(np.median(A[E]) / max(np.median(B[E]), 1e-6)))
    if all(x is None for x in rr): return None
    r = min(x for x in rr if x is not None); s_px = sr / np.sqrt(max(r * r - 1.0, 1e-6))
    return dict(unschaerfe_px=round(float(s_px), 3), unschaerfe_m=round(float(s_px * g), 5), r_je_richtung=[None if x is None else round(x, 3) for x in rr])


def frei_anteil(k, zone, maske):
    """maske bool (H, W) True = Stoerer (Rahmen Originalfoto). -> Anteil freier Zonenproben im Bild, None ohne Maske."""
    if maske is None: return None
    P = _proben(zone); x, y, z = k.proj(P); ok = (z > 0.3) & (x >= 0) & (x < k.W) & (y >= 0) & (y < k.H)
    if not ok.any(): return 0.0
    sy, sx = maske.shape[0] / k.H, maske.shape[1] / k.W
    st = maske[np.clip((y[ok] * sy).astype(int), 0, maske.shape[0] - 1), np.clip((x[ok] * sx).astype(int), 0, maske.shape[1] - 1)]
    return round(float(1.0 - st.mean()), 3)


# ------------------------------------------------------------------------------------------------ Wahl
def fotowahl(kameras, zone, bild_laden=None, maske_laden=None, n_max=None, schaerfe_rel=SCHAERFE_REL):
    """kameras {name: Kam}; bild_laden(name) -> Graubild (Originalrahmen) oder None; maske_laden(name) -> bool Stoerer oder None.
    -> dict(gewaehlt [geordnet], je_foto {name: Kennzahlen}, ausgeschlossen {name: Grund}, konstanten)."""
    import kante_signiert as KS, rueckprojektion as RP
    je, aus, kand = {}, {}, []
    for nm, k in kameras.items():
        g = geometrie(k, zone); je[nm] = g
        if g["sicht"] < SICHT_MIN: aus[nm] = f"Zone nicht im Bild (sicht {g['sicht']:.2f} < {SICHT_MIN})"; continue
        if g["blick_cos"] < KS.VERKUERZUNG_MIN: aus[nm] = f"zu schraeg (Blick {math.degrees(math.acos(max(-1, min(1, g['blick_cos'])))):.0f} Grad, cos < {KS.VERKUERZUNG_MIN})"; continue
        if g["m_je_px"] > AUFLOESUNG_MAX_M: aus[nm] = f"zu fern ({100 * g['m_je_px']:.2f} cm/px > {100 * AUFLOESUNG_MAX_M:.1f})"; continue
        if g["kamera_m"] is not None and g["kamera_m"] > RP.KAMERA_MAX_M: aus[nm] = f"Kamera-Lage ungenau ({g['kamera_m']:.3f} m > {RP.KAMERA_MAX_M:.3f})"; continue
        if maske_laden is not None:
            fr = frei_anteil(k, zone, maske_laden(nm)); g["frei"] = fr
            if fr is not None and fr < FREI_MIN: aus[nm] = f"verdeckt laut Stoermaske (frei {fr:.2f} < {FREI_MIN})"; continue
            if fr is None: g["frei_beleg"] = "ohne Maske"
        kand.append(nm)
    if bild_laden is not None and kand:
        sig = 3.0 * float(max(je[n]["m_je_px"] for n in kand))        # Probe-Glaettung: 3 Pixel des groebsten Fotos im Satz (aus den Daten; Rechengroesse)
        for nm in list(kand):
            b = bild_laden(nm)
            s = schaerfe(kameras[nm], zone, b, sig) if b is not None else None
            if s is None: aus[nm] = "kein Bild/Ausschnitt"; kand.remove(nm); continue
            je[nm].update(s)
        if kand:
            # Bezug = scharfe Haelfte des Satzes (unteres Quartil der Unschaerfe), nicht Median: echt 03.12. Durchfahrt f00 - mit 30 Kandidaten (viele
            # weiche Video-/Fernbilder) stieg der Median, 113431/113432 (verwackelt, angesehen) lagen bei 0,53/0,55 x Median und blieben drin.
            med = float(np.percentile([je[n]["unschaerfe_px"] for n in kand], 25))
            for nm in list(kand):
                r = med / max(je[nm]["unschaerfe_px"], 1e-6); je[nm]["schaerfe_rel"] = round(r, 3)
                if r < schaerfe_rel: aus[nm] = f"unscharf/verwackelt (Unschaerfe {je[nm]['unschaerfe_px']:.1f} px = {1 / r:.1f} x scharfes Quartil {med:.1f} px)"; kand.remove(nm)
    rang = lambda key, rev: {n: i for i, n in enumerate(sorted(kand, key=lambda n: ((-1 if rev else 1) * (je[n].get(key) or 0.0), n)))}
    ra, rs, rb = rang("m_je_px", False), rang("unschaerfe_m", False), rang("blick_cos", True)
    gew = sorted(kand, key=lambda n: (ra[n] + rs[n] + rb[n], n))
    if n_max:
        for n in gew[n_max:]: aus[n] = f"Rang {gew.index(n) + 1} > n_max {n_max}"
        gew = gew[:n_max]
    return dict(gewaehlt=gew, je_foto=je, ausgeschlossen=aus, genug=len(gew) >= MIN_FOTOS,
                konstanten=dict(SICHT_MIN=SICHT_MIN, FREI_MIN=FREI_MIN, SCHAERFE_REL=schaerfe_rel, AUFLOESUNG_MAX_M=AUFLOESUNG_MAX_M,
                                VERKUERZUNG_MIN=KS.VERKUERZUNG_MIN, KAMERA_MAX_M=RP.KAMERA_MAX_M, MIN_FOTOS=MIN_FOTOS))
