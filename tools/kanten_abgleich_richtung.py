#!/usr/bin/env python3
"""kanten_abgleich_richtung.py - Treffer-Funktionen fuer den Kanten-Tiefen-Sweep, die auf dichter, zwischen Fotos NICHT wiederholbarer Textur
(Bossenquader, Ornament; Brunnen Ort 8, S04b/S04c/S04e) trennen sollen. Nur Bausteine + Urteil, kein Finder-Umbau (S04f, 11.12.2026).
  orientierungs_korrelation(a, b): Flecken (..., S+2, S+2) Grauwert -> OC je Fleckpaar in [-1, 1] = Mittel cos(2*(theta_a - theta_b)) ueber die
      Pixel, an denen BEIDE Gradienten ueber der Rauschschwelle G_MIN liegen. Nur die RICHTUNG zaehlt (Betrag/Kontrast/Helligkeit/Gamma nicht);
      zwei unabhaengige Texturen geben ~0 unabhaengig von ihrer Kantendichte (anders als 'Kante in <= tol px', deren Zufallsquote mit der Dichte steigt).
      Zu wenig gemeinsame Gradientpixel (< OC_MIN_ANTEIL) -> nan (nicht messbar, nie still 0).
  lange_konturen(g, min_len): Canny-Kantenpixel, deren 8-zusammenhaengende Kontur sich ueber >= min_len px erstreckt (Diagonale des Umrisskastens)
      - strukturierte Kanten statt Texturpunkte.
Verwandt: tools/abweichungsfinder.py (kantentiefe modus 'vorn', Trefferfunktion _kt_nah = Richtungsklasse +-1 in kt_tol), tools/test_finder_trennschaerfe.py
  (Messgroesse Trennschaerfe, S04b), tools/kanten_abgleich.py (Kanten-Gate Foto<->Modell, anderes Thema), tools/kanten_stabil.py (Kantenstabilitaet je Foto).
  Ergebnis S04f: keine dieser Treffer-Funktionen hebt Ort 8 ueber 0,5 (Doku/projekt/kanten-messen/finder_fuss_koerper_1210.md, Abschnitt S04f).
  trennschaerfe(r, D): Messgroesse aus S04b (test_finder_trennschaerfe.py) mit lautem Urteil 'messbar'/'nicht_messbar' (MM77/MM78: nie stille Zahl).
Schwellen (Herkunft): G_MIN 2,0 Grauwerte/px (B: ueber 8-bit-Quantisierung + JPEG-Rauschen, Zentraldifferenz); OC_MIN_ANTEIL 0,25 (B: mindestens
ein Viertel des Flecks traegt Richtung in beiden Fotos); MARGE 0,25 / ANTEIL_MIN 0,5 = Vorschlag aus S04b, hier Klasse B (nur Messbaustein, keine Gestalt; Register tools/schwellen_register.json).
"""
import math
import numpy as np, cv2

G_MIN = 2.0
OC_MIN_ANTEIL = 0.25
MARGE = 0.25
ANTEIL_MIN = 0.5
KT_MIN_M = 0.3
ZUFALL_M = (1.0, 2.5)


def _richtung(p, g_min):
    """p (..., S+2, S+2) torch -> (cos2, sin2, gueltig) je inneres Pixel (..., S, S)."""
    gx = (p[..., 1:-1, 2:] - p[..., 1:-1, :-2]) * 0.5; gy = (p[..., 2:, 1:-1] - p[..., :-2, 1:-1]) * 0.5
    m2 = gx * gx + gy * gy; ok = m2 >= g_min * g_min; m2 = m2.clamp(min=1e-12)
    return (gx * gx - gy * gy) / m2, 2 * gx * gy / m2, ok


def orientierungs_korrelation(a, b, g_min=G_MIN, min_anteil=OC_MIN_ANTEIL):
    """a, b: torch-Tensoren gleicher Form (..., S+2, S+2) (Grauwert-Flecken, b bereits ins Raster von a abgetastet). Rueckgabe (...) OC oder nan."""
    import torch
    ca, sa, oa = _richtung(a, g_min); cb, sb, ob = _richtung(b, g_min)
    w = (oa & ob).to(a.dtype); n = w.sum((-1, -2)); npx = w.shape[-1] * w.shape[-2]
    oc = ((ca * cb + sa * sb) * w).sum((-1, -2)) / n.clamp(min=1)
    return torch.where(n >= min_anteil * npx, oc, torch.full_like(oc, float("nan")))


def lange_konturen(g, min_len, lo=40, hi=120, sigma=1.0):
    """g: Grauwertbild uint8 -> bool-Maske der Canny-Pixel, deren 8-zusammenhaengende Kontur >= min_len px weit reicht (Umrisskasten-Diagonale)."""
    k = cv2.Canny(cv2.GaussianBlur(g, (0, 0), sigma), lo, hi) > 0
    n, lab, st, _ = cv2.connectedComponentsWithStats(k.astype(np.uint8), connectivity=8)
    diag = np.hypot(st[:, cv2.CC_STAT_WIDTH], st[:, cv2.CC_STAT_HEIGHT]); keep = diag >= min_len; keep[0] = False
    return keep[lab]


def kanten_richtung(g, sigma=1.0):
    """Kantenrichtung (Grad, 0..180, wie LSD-Segmentwinkel +90 im Finder) aus dem Gradienten: Kante steht senkrecht zum Gradienten."""
    b = cv2.GaussianBlur(g.astype(np.float32), (0, 0), sigma)
    gx = cv2.Sobel(b, cv2.CV_32F, 1, 0); gy = cv2.Sobel(b, cv2.CV_32F, 0, 1)
    return (np.degrees(np.arctan2(gy, gx)) + 180.0) % 180.0, np.hypot(gx, gy)


def trennschaerfe(r, D, marge=MARGE, anteil_min=ANTEIL_MIN, kt_min_m=KT_MIN_M, zufall_m=ZUFALL_M):
    """r (N, nD) Treffer-Anteil je Punkt und Sweep-Tiefe D (m, + = hinter der Flaeche). Gipfel = bestes r an zulaessiger Tiefe (D <= kt_min_m),
    Zufall = bestes r an unmoeglichen Tiefen zufall_m hinter der Flaeche. Trennschaerfe = Anteil Punkte mit Gipfel >= Zufall + marge.
    Urteil laut: 'messbar' / 'nicht_messbar' (mit Zahlen und Grund)."""
    r = np.asarray(r, float); D = np.asarray(D, float)
    if r.ndim != 2 or len(r) == 0:
        return dict(punkte=0, urteil="nicht_messbar", grund="punkte", trennschaerfe=None, gipfel=None, zufall=None)
    gz = D <= kt_min_m + 1e-9; zz = (D >= zufall_m[0] - 1e-9) & (D <= zufall_m[1] + 1e-9)
    gut = np.nanmax(np.where(np.isfinite(r[:, gz]), r[:, gz], -np.inf), 1); zuf = np.nanmax(np.where(np.isfinite(r[:, zz]), r[:, zz], -np.inf), 1)
    ok = np.isfinite(gut) & np.isfinite(zuf)
    if not ok.any():
        return dict(punkte=0, urteil="nicht_messbar", grund="punkte", trennschaerfe=None, gipfel=None, zufall=None)
    gut, zuf = gut[ok], zuf[ok]; t = float((gut >= zuf + marge).mean())
    out = dict(punkte=int(ok.sum()), gipfel=round(float(np.median(gut)), 3), zufall=round(float(np.median(zuf)), 3),
               abstand=round(float(np.median(gut - zuf)), 3), trennschaerfe=round(t, 3))
    out["urteil"] = "messbar" if t >= anteil_min else "nicht_messbar"
    if out["urteil"] == "nicht_messbar": out["grund"] = f"trennschaerfe {t:.3f} < {anteil_min} (Gipfel {out['gipfel']} / Zufall {out['zufall']})"
    return out
