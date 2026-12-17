#!/usr/bin/env python3
"""fotowahl.py - FOTOWAHL JE BAUTEIL, EINE Stelle fuer alle Stufen (03.12.2026, Methodenwechsel Nutzer 22:00, PLAN_HANDMODELL_IN_KETTE 'Stand').
Synonyme: gute Fotos, Bildwahl je Bauteil, Fotoauswahl fuer Messung, Messfotos, Fotoliste, Foto-Rang.
Verwandt: tools/rueckprojektion.gute_fotos (Rang px_je_m + Schaerfe aus teil_fotoform-Berichten), tools/galerie_punkte.py (eigene Galerie-Fotowahl),
tools/bauteil_korrektur.fotos_fuer_zone (nur Geometrie), tools/bildschaerfe.py (Schaerfe ganzer Eingangsfotos, sieht nur 2 px), tools/foto_stoermaske.py (Stoerer),
tools/foto_suche.py (Suche vom Foto aus, Hauptnutzer).
JE ZIELKANTE (04.12.2026): fotowahl_je_kante(kameras, zone, erwartet, ...) - dieselben Regeln auf zone_kante (Streifen +-KANTE_STREIFEN_M um EINE Kante,
Zonennormale = bevorzugter Blick bauart_kanten.blick_aussen: Tiefen-/Seitenkanten von aussen); Kanten ohne Tiefenstufe bekommen die Wahl der Zone.
Anlass: echt Schwabentor Vorbau f00 - die Wahl fuer die ganze Zone gab der rechten Ecke nur Innensichten, Ausladung 'kein Mass' (32/43 Aussensichten da).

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
03.12.2026 (Umstellung endmodell_tor/vordach_profil/oeffnung_bauart/dach_wandbild, Waechter test_eine_fotowahl): generisch ergaenzt, was die alten Wahlen hatten
und hier fehlte - (a) aufl_max_m: Rechenraster der Stufe (Dachwandbild 4 cm statt Kantenmass 1,7 cm), (b) standort_min_m: je Standort nur das bestgerangte Foto
(Serienbilder sind keine unabhaengigen Stimmen; vordach_profil 1,5 m), (b2) richtungen_min: beim Schnitt auf n_max die Blickrichtungen behalten, die
rueckprojektion fuer ein Urteil verlangt (MIN_RICHTUNGEN), (b3) schaerfe_m_rel: Schaerfe in Metern relativ zum Satz (aus oeffnung_bauart: Laplace im
Ortho = Meter; fuer Stufen, die Fotos in ein Raster verschmelzen), (c) Volumenzone zone_volumen (Kasten/Scheibe/Rundkoerper ohne Wandnormale: je Kamera die
Ansicht von der Kamera, Blick = Hoehenwinkel), (d) Kam.aus_kdatei (Messkamera der K-Datei, flaeche_ortho-Rahmen), (e) vorrat_waehlen = Bruecke fuer Stufen mit
geometrischem Vorrat (Fehler laut, dann alter Weg - Vorbild rueckrechnung_kette.fotowahl_filter).
Aufruf (Bibliothek): fotowahl(kameras, zone, bild_laden, maske_laden=None) -> dict(gewaehlt, je_foto, ausgeschlossen, konstanten)
  vorrat_waehlen(vorrat, kameras, zone, bild_laden, maske_laden, n, quelle) -> dict(fotos, aus {name: Grund}, fehler, je_foto)
Kamera: Kam (Lochkamera + k1 SIMPLE_RADIAL, Welt -> Originalpixel), Kam.aus_kamjson(name, eintrag kanten/kam.json, rms_px), Kam.aus_kdatei(name, K-Datei 'kamera').
Zone: zone_fassade(...), zone_achsen(...), zone_volumen(ecken).
Test: tools/test_foto_suche.py, tools/test_fotowahl_stufen.py (synthetisch). rc der Bibliothek: keiner (Ausnahmen nur bei kaputter Eingabe)."""
import os, sys, math
import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__))
if HIER not in sys.path: sys.path.insert(0, HIER)
try: import bild_cache; bild_cache.installieren()   # 05.12.2026 LZ1: grosse Orthos nur einmal entkodieren (RCPARK_BILD_CACHE_MB=0 = aus)
except Exception as _e: print(f'WARNUNG bild_cache nicht installiert ({type(_e).__name__}: {str(_e)[:80]}) - Bilder werden jedes Mal neu gelesen', flush=True)

MIN_FOTOS = 3             # Formfamilie/Mass aus >= 3 Fotos (CLAUDE.md, wie rueckprojektion.MIN_FOTOS)
SICHT_MIN = 0.5           # Mehrheit der Zonenproben im Bild (Register: Klasse A)
FREI_MIN = 0.5            # Mehrheit der Zonenproben frei laut Stoermaske (Register: Klasse A, wie stoer_sicht)
SCHAERFE_REL = 0.5        # Unschaerfe unteres Quartil des Satzes / eigene Unschaerfe (px) >= 0,5 (Register: Klasse B, wie galerie_punkte.SCHAERFE_REL; echt 113432 s. Register)
AUFLOESUNG_MAX_M = 0.017  # Meter je Pixel an der Zone (Register: Klasse B = 2 x rueckrechnung.SE_MAX_M)
PROBEN = 9                # Zonenproben je Achse fuer sicht/frei
SCHAERFE_MIN_PX = 48      # Schaerfe-Messfenster mindestens 48 Fotopixel je Richtung (Glaettung +-3 sigma = +-9 px Rand, >= 16 px Kern) (Register: Klasse A, Rechengroesse)
KANTE_STREIFEN_M = 0.2    # Zone einer Zielkante: Streifen +-0,2 m um die Kante (Kante + beide Nachbarflaechen; Schaerfe-Fenster wird ohnehin auf 48 px erweitert) (Register: Klasse B)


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


def zone_volumen(ecken):
    """VOLUMENZONE (Kasten, Grundriss-Scheibe, Rundkoerper - keine Wandnormale): ecken (k, 3) Welt. Je Kamera wird daraus die Ansicht VON DER KAMERA
    (_zone_fuer): Ebene durch die Mitte, Normale waagrecht zur Kamera, u/z-Bereich = Ausdehnung der Ecken in dieser Ansicht. Blick = Hoehenwinkel."""
    E = np.asarray(ecken, float).reshape(-1, 3)
    return dict(volumen=True, ecken=E, mitte=E.mean(0))


def _zone_fuer(k, zone):
    """Zone, wie Kamera k sie sieht: Flaechenzone unveraendert, Volumenzone -> Ansichtsebene zur Kamera (siehe zone_volumen)."""
    if not zone.get("volumen"): return zone
    M = zone["mitte"]; h = k.C[:2] - M[:2]; nh = float(np.linalg.norm(h))
    en = np.array([h[0] / nh, h[1] / nh, 0.0]) if nh > 1e-6 else np.array([1.0, 0.0, 0.0]); ez = np.array([0.0, 0.0, 1.0]); eu = np.cross(ez, en)
    D = zone["ecken"] - M; u = D @ eu; z = D @ ez; w = D @ en
    return dict(O=M, eu=eu, ez=ez, en=en, u0=float(u.min()), u1=float(u.max()), z0=float(z.min()), z1=float(z.max()), w0=float(w.min()), w1=float(w.max()), w_ref=0.0)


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

    @classmethod
    def aus_kdatei(cls, name, c, rms_px=None, guete=None):
        """Messkamera einer K-Datei (messprotokoll/K-<foto>.json 'kamera': rvec, t, f_px, cx, cy, k1, rahmen_verschiebung, bild) - derselbe Rahmen wie
        flaeche_ortho.projektion: Xc = R (X + tr) + t = R X + (R tr + t). Bildgroesse aus 'bild' [W, H], sonst 2 cx x 2 cy."""
        import cv2
        R = cv2.Rodrigues(np.asarray(c["rvec"], float))[0]; tr = np.asarray(c.get("rahmen_verschiebung", [0, 0, 0]), float)
        W, H = (c["bild"][0], c["bild"][1]) if c.get("bild") else (2 * c["cx"], 2 * c["cy"])
        return cls(name, R, R @ tr + np.asarray(c["t"], float), c["f_px"], c["cx"], c["cy"], W, H, k1=float(c.get("k1") or 0.0),
                   rms_px=c.get("rms_px") if rms_px is None else rms_px, guete=guete)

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


ENTZERRT_GPU = os.environ.get("RCPARK_FOTOWAHL_GPU", "an")                     # 07.12.2026 (gpu-hebel-1207): Projektion des Zonenrasters auf der GPU; aus = CPU
ENTZERRT_GPU_MIN_PX = int(os.environ.get("RCPARK_FOTOWAHL_GPU_MIN_PX", "200000"))   # kleinere Raster bleiben auf der CPU (Startkosten; Messung test_fotowahl_gpu)
_GPU = []


def _gpu_an():
    """torch-CUDA fuer entzerrt verfuegbar und Schalter an; 07.12.2026 WEICHE: GPU nur, wenn sofort frei (kante_gpu.geraet_flexibel, RCPARK_GPU_WEICHE
    gpu|cpu|auto), sonst CPU-Weg (bitgleich)."""
    if ENTZERRT_GPU == "aus": return False
    try:
        import kante_gpu as KG
        return KG.geraet_flexibel("fotowahl_entzerrt") is not None
    except ImportError: return False


def _entzerrt_gpu(k, zone, bild, px, w, uu, zz):
    """07.12.2026 (Zweig gpu-hebel-1207; Profil endmodell_tor auf Stand 20261207_103053: fotowahl.schaerfe 320 s von 914 s, davon zone_punkte 74 s + Kam.proj
    73 s auf Zonenrastern bis ~10^7 Punkte, float64): Zonenpunkte, Projektion, ok-Maske, Ausschnittgrenzen, Median-Tiefe und Remap-Koordinaten auf der GPU,
    DIESELBEN float64-Operationen in derselben Reihenfolge wie zone_punkte/Kam.proj (elementweise IEEE-exakt; (N,3)@(3,3) wie numpy, belegt) -> BITGLEICH
    zum CPU-Weg (Beleg tools/test_fotowahl_gpu.py, echte Zonen). cv2.resize/remap bleiben auf der CPU (gleicher Aufruf). -> (R float32, ok bool) numpy."""
    import cv2, torch
    dv = torch.device("cuda"); d64 = torch.float64
    T = lambda a: torch.as_tensor(np.asarray(a, np.float64), device=dv)
    U = T(uu)[None, :].expand(len(zz), len(uu)); Z = T(zz)[:, None].expand(len(zz), len(uu))
    O, eu, ez, en = T(zone["O"]), T(zone["eu"]), T(zone["ez"]), T(zone["en"])
    X = O + U[..., None] * eu + Z[..., None] * ez + torch.full_like(U, float(w))[..., None] * en
    Xc = (X.reshape(-1, 3) @ T(k.R).T).reshape(X.shape) + T(k.t); del X
    z = Xc[..., 2]; zs = torch.where(torch.abs(z) < 1e-6, torch.full_like(z, 1e-6), z)
    xn = Xc[..., 0] / zs; yn = Xc[..., 1] / zs; del Xc, zs
    g = 1.0 + k.k1 * (xn * xn + yn * yn)
    x = k.f * xn * g + k.cx; y = k.f * yn * g + k.cy; del xn, yn, g
    ok = (z > 0.3) & (x >= 0) & (x <= k.W - 1) & (y >= 0) & (y <= k.H - 1)
    ok_np = ok.cpu().numpy()
    if not ok_np.any(): return np.zeros(ok_np.shape, np.float32), ok_np
    xo, yo = x[ok], y[ok]
    x0, y0 = int(max(0, np.floor(float(xo.min())) - 2)), int(max(0, np.floor(float(yo.min())) - 2))
    x1, y1 = int(min(bild.shape[1], np.ceil(float(xo.max())) + 3)), int(min(bild.shape[0], np.ceil(float(yo.max())) + 3))
    zv = torch.sort(z[ok]).values; n = zv.numel()
    med = float(zv[n // 2]) if n % 2 else float((zv[n // 2 - 1] + zv[n // 2]) / 2)   # wie np.median (Mittel der zwei mittleren)
    del zv, xo, yo
    c = bild[y0:y1, x0:x1].astype(np.float32); xs, ys = x - x0, y - y0
    s = med / k.f / px
    if s < 0.8 and min(c.shape) * s >= 4:
        c = cv2.resize(c, (max(1, int(round(c.shape[1] * s))), max(1, int(round(c.shape[0] * s)))), interpolation=cv2.INTER_AREA)
        xs, ys = (xs + 0.5) * s - 0.5, (ys + 0.5) * s - 0.5
    R = cv2.remap(c, xs.to(torch.float32).cpu().numpy(), ys.to(torch.float32).cpu().numpy(), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    return R.astype(np.float32), ok_np


def entzerrt(k, zone, bild, px, w=None):
    """Zone auf der Ebene w (Standard w_ref) als entzerrtes Bild im Raster px [m] (Zeile 0 = z1 oben, Spalte 0 = u0), CPU/cv2 (fuer kleine Ausschnitte;
    foto_suche rechnet dasselbe auf der GPU). Feinere Fotos werden vorher flaechentreu (INTER_AREA) auf ~px verkleinert (kein Aliasing). -> (R float32, ok bool)."""
    import cv2
    w = zone["w_ref"] if w is None else w
    uu = np.arange(zone["u0"], zone["u1"] + 1e-9, px); zz = np.arange(zone["z1"], zone["z0"] - 1e-9, -px)
    if len(uu) * len(zz) >= ENTZERRT_GPU_MIN_PX and isinstance(k, Kam) and type(k).proj is Kam.proj and _gpu_an():   # nur die Lochkamera dieses Moduls (GPU rechnet Kam.proj nach)
        try: return _entzerrt_gpu(k, zone, bild, px, w, uu, zz)
        except Exception as ex: print(f"  WARNUNG fotowahl.entzerrt GPU ({type(ex).__name__}: {str(ex)[:80]}) - CPU-Weg", flush=True)
    U, Z = np.meshgrid(uu, zz)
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
    # 03.12.2026 (endmodell_tor Schwabentor: Gesims-Zonen 0,2 m hoch = 10-13 Fotopixel -> 'kein Bild/Ausschnitt', Zone fast ohne Fotos): Schaerfe ist eine
    # Eigenschaft des Fotos an dieser Stelle -> schmale Zonen fuer die Messung symmetrisch auf mindestens SCHAERFE_MIN_PX Fotopixel erweitern.
    zone = dict(zone)
    for a0, a1 in (("u0", "u1"), ("z0", "z1")):
        fehlt = SCHAERFE_MIN_PX * g - (zone[a1] - zone[a0])
        if fehlt > 0: zone[a0] -= fehlt / 2; zone[a1] += fehlt / 2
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
def fotowahl(kameras, zone, bild_laden=None, maske_laden=None, n_max=None, schaerfe_rel=SCHAERFE_REL, aufl_max_m=None, standort_min_m=None, richtungen_min=None, schaerfe_m_rel=None):
    """kameras {name: Kam}; bild_laden(name) -> Graubild (Originalrahmen) oder None; maske_laden(name) -> bool Stoerer oder None.
    aufl_max_m: Rechenraster der Stufe in m/px (Standard AUFLOESUNG_MAX_M = Kantenmass); standort_min_m: je Standort (Kamerazentren naeher als das) nur das
    bestgerangte Foto (Standard aus); schaerfe_m_rel: zusaetzlich Unschaerfe in METERN relativ zum scharfen Quartil (Stufen, die Fotos in ein Raster
    verschmelzen; Standard aus); richtungen_min: beim Schnitt auf n_max mindestens so viele Blickrichtungen behalten, wenn vorhanden (Standard aus).
    zone: Flaechenzone (zone_fassade/zone_achsen) oder Volumenzone (zone_volumen).
    -> dict(gewaehlt [geordnet], je_foto {name: Kennzahlen}, ausgeschlossen {name: Grund}, konstanten)."""
    import kante_signiert as KS, rueckprojektion as RP
    amax = AUFLOESUNG_MAX_M if aufl_max_m is None else float(aufl_max_m)
    je, aus, kand, zk_ = {}, {}, [], {}
    for nm, k in kameras.items():
        zk_[nm] = zk = _zone_fuer(k, zone)
        g = geometrie(k, zk); je[nm] = g
        if g["sicht"] < SICHT_MIN: aus[nm] = f"Zone nicht im Bild (sicht {g['sicht']:.2f} < {SICHT_MIN})"; continue
        if g["blick_cos"] < KS.VERKUERZUNG_MIN: aus[nm] = f"zu schraeg (Blick {math.degrees(math.acos(max(-1, min(1, g['blick_cos'])))):.0f} Grad, cos < {KS.VERKUERZUNG_MIN})"; continue
        if g["m_je_px"] > amax: aus[nm] = f"zu fern ({100 * g['m_je_px']:.2f} cm/px > {100 * amax:.1f})"; continue
        if g["kamera_m"] is not None and g["kamera_m"] > RP.KAMERA_MAX_M: aus[nm] = f"Kamera-Lage ungenau ({g['kamera_m']:.3f} m > {RP.KAMERA_MAX_M:.3f})"; continue
        if maske_laden is not None:
            fr = frei_anteil(k, zk, maske_laden(nm)); g["frei"] = fr
            if fr is not None and fr < FREI_MIN: aus[nm] = f"verdeckt laut Stoermaske (frei {fr:.2f} < {FREI_MIN})"; continue
            if fr is None: g["frei_beleg"] = "ohne Maske"
        kand.append(nm)
    if bild_laden is not None and kand:
        sig = 3.0 * float(max(je[n]["m_je_px"] for n in kand))        # Probe-Glaettung: 3 Pixel des groebsten Fotos im Satz (aus den Daten; Rechengroesse)
        for nm in list(kand):
            b = bild_laden(nm)
            s = schaerfe(kameras[nm], zk_[nm], b, sig) if b is not None else None
            if s is None: aus[nm] = "kein Bild" if b is None else "Schaerfe nicht messbar (Ausschnitt zu klein oder ohne Kanten)"; kand.remove(nm); continue
            je[nm].update(s)
        if kand:
            # Bezug = scharfe Haelfte des Satzes (unteres Quartil der Unschaerfe), nicht Median: echt 03.12. Durchfahrt f00 - mit 30 Kandidaten (viele
            # weiche Video-/Fernbilder) stieg der Median, 113431/113432 (verwackelt, angesehen) lagen bei 0,53/0,55 x Median und blieben drin.
            med = float(np.percentile([je[n]["unschaerfe_px"] for n in kand], 25))
            for nm in list(kand):
                r = med / max(je[nm]["unschaerfe_px"], 1e-6); je[nm]["schaerfe_rel"] = round(r, 3)
                if r < schaerfe_rel: aus[nm] = f"unscharf/verwackelt (Unschaerfe {je[nm]['unschaerfe_px']:.1f} px = {1 / r:.1f} x scharfes Quartil {med:.1f} px)"; kand.remove(nm)
        if kand and schaerfe_m_rel:
            # 03.12.2026 (aus oeffnung_bauart: Laplace-Schaerfe im ORTHO relativ zum besten = Schaerfe in METERN; Schwabentor fenster f01#3: scharfe, aber
            # grob aufgeloeste Fotos mit 1,2-1,6 cm Unschaerfe gegen 0,4-0,6 cm der Nahfotos): Stufen, die Fotos in EIN Raster verschmelzen (Mehrheit je
            # Zelle, Median-Wandbild), verlieren mit doppelt so weichen Fotos die Kante. Bezug wieder das scharfe Quartil, jetzt in Metern.
            mm = float(np.percentile([je[n]["unschaerfe_m"] for n in kand], 25))
            for nm in list(kand):
                r = mm / max(je[nm]["unschaerfe_m"], 1e-9); je[nm]["schaerfe_m_rel"] = round(r, 3)
                if r < schaerfe_m_rel: aus[nm] = f"zu weich in Metern (Unschaerfe {100 * je[nm]['unschaerfe_m']:.2f} cm = {1 / r:.1f} x scharfes Quartil {100 * mm:.2f} cm; grob aufgeloest/fern)"; kand.remove(nm)
    rang = lambda key, rev: {n: i for i, n in enumerate(sorted(kand, key=lambda n: ((-1 if rev else 1) * (je[n].get(key) or 0.0), n)))}
    ra, rs, rb = rang("m_je_px", False), rang("unschaerfe_m", False), rang("blick_cos", True)
    gew = sorted(kand, key=lambda n: (ra[n] + rs[n] + rb[n], n))
    if standort_min_m:
        # 03.12.2026 (aus vordach_profil.fotos_waehlen, generisch): Serienbilder vom selben Standort sehen dieselben Kanten mit demselben Fehler -> eine Stimme
        bleibt = []
        for n in gew:
            nah = next((m for m in bleibt if float(np.linalg.norm(kameras[n].C - kameras[m].C)) < standort_min_m), None)
            if nah is not None: aus[n] = f"gleicher Standort wie {nah} ({float(np.linalg.norm(kameras[n].C - kameras[nah].C)):.1f} m < {standort_min_m})"
            else: bleibt.append(n)
        gew = bleibt
    if richtungen_min and n_max and len(gew) > n_max:
        # 03.12.2026 (endmodell_tor Schwabentor fenster_f04_z98-105: die 8 bestgerangten Fotos aus 2 Blickrichtungen -> rueckprojektion 'kein Urteil'
        # (< MIN_RICHTUNGEN), obwohl der Vorrat mehr Richtungen hatte): vor dem Schnitt auf n_max das beste Foto jeder neuen Richtung nach vorn,
        # bis richtungen_min Richtungen (Azimut der Kamera von der Zonenmitte, Gruppen >= rueckprojektion.RICHTUNG_GRAD wie rueckprojektion.richtungen).
        def _az(n):
            zk = zk_[n]; M = zk["O"] + 0.5 * (zk["u0"] + zk["u1"]) * zk["eu"] + 0.5 * (zk["z0"] + zk["z1"]) * zk["ez"]; v = kameras[n].C - M
            return math.degrees(math.atan2(float(v[1]), float(v[0]))) % 360.0
        gr, vorne = [], []
        for n in gew:
            if len(gr) >= richtungen_min: break
            a_ = _az(n)
            if all(min(abs(a_ - g_), 360 - abs(a_ - g_)) >= RP.RICHTUNG_GRAD for g_ in gr): gr.append(a_); vorne.append(n)
        gew = vorne + [n for n in gew if n not in vorne]
    if n_max:
        for n in gew[n_max:]: aus[n] = f"Rang {gew.index(n) + 1} > n_max {n_max}"
        gew = gew[:n_max]
    return dict(gewaehlt=gew, je_foto=je, ausgeschlossen=aus, genug=len(gew) >= MIN_FOTOS,
                konstanten=dict(SICHT_MIN=SICHT_MIN, FREI_MIN=FREI_MIN, SCHAERFE_REL=schaerfe_rel, AUFLOESUNG_MAX_M=amax,
                                VERKUERZUNG_MIN=KS.VERKUERZUNG_MIN, KAMERA_MAX_M=RP.KAMERA_MAX_M, MIN_FOTOS=MIN_FOTOS, STANDORT_MIN_M=standort_min_m, RICHTUNGEN_MIN=richtungen_min, SCHAERFE_M_REL=schaerfe_m_rel))


# ------------------------------------------------------------------------------------------------ Wahl je ZIELKANTE (04.12.2026)
def vorauswahl(kameras, zone, n=None):
    """Geometrische Vorauswahl (ohne Bild, schnell) vor der Fotowahl: Zone zur Mehrheit im Bild (sicht >= SICHT_MIN), sortiert nach effektiver Aufloesung in
    Blickrichtung der Zone (m_je_px / cos Blick, Blick mind. VERKUERZUNG_MIN) - die besten n (None = alle). Vorher (foto_suche.parameter_messen) nur nach
    m_je_px fuer die ganze Zone: Schraegsichten von aussen auf eine Seitenkante fielen vor der Fotowahl heraus. -> {name: Kam}"""
    import kante_signiert as KS
    g = {nm: geometrie(k, _zone_fuer(k, zone)) for nm, k in kameras.items()}
    ok = [nm for nm in kameras if g[nm]["sicht"] >= SICHT_MIN]
    ok.sort(key=lambda nm: (g[nm]["m_je_px"] / max(g[nm]["blick_cos"], KS.VERKUERZUNG_MIN), nm))
    return {nm: kameras[nm] for nm in (ok[:n] if n else ok)}


def zone_kante(zone, e, streifen_m=None):
    """Zone EINER erwarteten Kante (foto_suche-Schnittstelle e: art senkrecht/waagerecht/bogen, lage, bereich, w, blick (u, z, w) aus bauart_kanten.blick_aussen)
    im Rahmen der Suchzone: Streifen +-streifen_m um die Kante auf ihrer Tiefe w (Bogen: um den Scheitelbereich); en = bevorzugte Blickrichtung (Einheitsvektor
    Kante -> Kamera). Dieselben Kennzahlen wie fuer eine Bauteilzone (sicht, Blick, m/px, Kamera-Lage, Stoermaske, Schaerfe) - nur fuer genau diese Kante."""
    r = KANTE_STREIFEN_M if streifen_m is None else float(streifen_m)
    eu, ez, en = (np.asarray(zone[k], float) for k in ("eu", "ez", "en"))
    b = np.asarray(e.get("blick") or (0.0, 0.0, 1.0), float); B = b[0] * eu + b[1] * ez + b[2] * en; B = B / np.linalg.norm(B)
    O = np.asarray(zone["O"], float) + float(e.get("w") or 0.0) * en
    if e["art"] == "senkrecht": u0, u1, (z0, z1) = float(e["lage"]) - r, float(e["lage"]) + r, sorted(e["bereich"])
    else:
        (u0, u1) = sorted(e["bereich"]); dz = min([0.0] + [float(p[1]) for p in e.get("profil") or []])
        z0, z1 = float(e["lage"]) + dz - r, float(e["lage"]) + r
    return dict(O=O, eu=eu, ez=ez, en=B, u0=u0, u1=u1, z0=z0, z1=z1, w0=-r, w1=r, w_ref=0.0)


def fotowahl_je_kante(kameras, zone, erwartet, bild_laden=None, maske_laden=None, n_max=None, n_vorauswahl=None, **kw):
    """FOTOWAHL JE ZIELKANTE (04.12.2026, Auftrag Methode (a)): je erwarteter Linie/Bogen eine eigene Wahl auf zone_kante (Streifen um die Kante, Blick von
    aussen auf genau diese Kante) mit denselben Regeln wie fotowahl(). Tiefenkanten (Vorbau-Ausladung, Laibung) brauchen Fotos, die die Ecke mit beiden
    Flaechen sehen - die Wahl fuer die ganze Zone gab dort nur Fotos von der Innenseite. -> {name: fotowahl-Ergebnis + blick, vorauswahl}
    Kante OHNE Tiefenstufe (blick frontal, z. B. Nischenumriss in der Wandebene): dieselbe Wahl wie fuer die ganze Zone (einmal gerechnet) - der Streifen um
    die Randkante sah ein 75-Grad-Foto der Zone unter ~70 Grad, es kam in den Konsens und verschob die Kandidatentiefe (Synthetik Nische (b): +0,2 -> +1,0 cm)."""
    out = {}; zw = None
    for e in erwartet:
        if e.get("art") == "kreis": continue
        b = tuple(float(x) for x in (e.get("blick") or (0.0, 0.0, 1.0)))
        if b == (0.0, 0.0, 1.0):
            if zw is None:
                vz = vorauswahl(kameras, zone, n_vorauswahl); zw = (fotowahl(vz, zone, bild_laden, maske_laden, n_max=n_max, **kw), len(vz))
            r = dict(zw[0], blick=list(b), vorauswahl=zw[1], wie_zone=True); out[e["name"]] = r; continue
        zk = zone_kante(zone, e); vk = vorauswahl(kameras, zk, n_vorauswahl)
        r = fotowahl(vk, zk, bild_laden, maske_laden, n_max=n_max, **kw)
        r["blick"] = list(b); r["vorauswahl"] = len(vk); out[e["name"]] = r
    return out


# ------------------------------------------------------------------------------------------------ Bruecke fuer Stufen mit geometrischem Vorrat
def kameras_kdateien(objp, namen=None):
    """({name: Kam}, bild_laden, maske_laden) aus den MESSKAMERAS der K-Dateien (messprotokoll/K-<foto>.json 'kamera' mit rvec) - dieselbe Kamera, mit der
    teil_fotoform/flaeche_ortho messen. 03.12.2026: endmodell_tor misst mit K-Dateien; 96 von 408 Vorratsfotos (Schwabentor) fehlten in kanten/kam.json
    (z. B. dl_openverse__ov_0035) und waeren sonst als 'keine Kamera' gestrichen worden. Bild: fotos_dir/<foto>.* oder kamera.bild_datei (pfade.foto_aus_k)."""
    import json, glob, pfade as PF
    od = os.path.dirname(os.path.abspath(objp)); obj = json.load(open(objp)); root = os.path.dirname(os.path.dirname(od))
    fd = os.path.join(root, obj.get("fotos_dir", "")); kams, pfad = {}, {}
    for p in sorted(glob.glob(os.path.join(od, "messprotokoll", "K-*.json"))):
        n = os.path.basename(p)[2:-5]
        if namen is not None and n not in namen: continue
        try: c = json.load(open(p)).get("kamera")
        except (OSError, ValueError): continue
        if not (isinstance(c, dict) and "rvec" in c and "f_px" in c): continue
        kams[n] = Kam.aus_kdatei(n, c, guete=__import__("kamera_sfm_guete").klasse(c))      # 17.12.2026 wirksame Klasse (kamera_sfm_guete.klasse, Schalter RCPARK_KAMERA_KLASSE_WINKEL)
        pfad[n] = (glob.glob(os.path.join(fd, n + ".*")) or PF.foto_aus_k(c) or [None])[0]
    return kams, bild_lader(kams, lambda n: pfad.get(n)), masken_lader(kams, os.path.basename(od))


def bild_lader(kameras, pfad_von, cache_max=24):
    """bild_laden(name) fuer fotowahl: Graubild aus pfad_von(name) (None = kein Bild), auf die Kamera-Bildgroesse W x H gebracht, kleiner Zwischenspeicher."""
    import cv2
    cache = {}
    def laden(n):
        if n in cache: return cache[n]
        p = pfad_von(n); b = cv2.imread(p, cv2.IMREAD_GRAYSCALE) if p and os.path.exists(p) else None
        k = kameras.get(n)
        if b is not None and k is not None and (b.shape[1], b.shape[0]) != (k.W, k.H): b = cv2.resize(b, (k.W, k.H), interpolation=cv2.INTER_AREA)
        if len(cache) >= cache_max: cache.pop(next(iter(cache)))
        cache[n] = b; return b
    return laden


def masken_lader(kameras, objektname, schluessel=lambda n: os.path.splitext(n)[0]):
    """maske_laden(name) fuer fotowahl: Stoermaske aus dem Cache von tools/foto_stoermaske.py (<cache>/stoermaske/<objekt>/roh/<foto>.png, 0 = Stoerer)
    -> bool True = Stoerer im Kamerarahmen, None ohne Maske. Gleiche Quelle wie foto_suche.kameras_objekt."""
    import cv2, pfade as PF
    sm = os.path.join(PF.cache_ordner("stoermaske"), objektname, "roh")
    cache = {}                                                                     # 07.12.2026 LAUFZEIT (Profil endmodell_tor Stand 20261207_103053: 916 PNG-Entkodierungen
    def laden(n):                                                                  # = 22 s fuer ~60 Masken, je Zone neu): Maske je Foto einmal, gepackt (1 Bit/Pixel), bitgleich
        p = os.path.join(sm, schluessel(n) + ".png"); k = kameras.get(n)
        if k is None: return None
        try: st = os.stat(p); key = (n, st.st_mtime_ns, st.st_size)
        except OSError: return None
        if MASKEN_CACHE and key in cache:
            pk, shp = cache[key]; return np.unpackbits(pk, count=shp[0] * shp[1]).reshape(shp).view(bool)
        m = cv2.imread(p, cv2.IMREAD_GRAYSCALE)
        if m is None: return None
        if (m.shape[1], m.shape[0]) != (k.W, k.H): m = cv2.resize(m, (k.W, k.H), interpolation=cv2.INTER_NEAREST)
        b = m == 0
        if MASKEN_CACHE: cache[key] = (np.packbits(b), b.shape)
        return b
    return laden


MASKEN_CACHE = os.environ.get("RCPARK_FOTOWAHL_MASKEN_CACHE", "1") != "0"   # 07.12.2026: masken_lader merkt jede Maske gepackt (bitgleich, Test test_fotowahl_gpu)


def vorrat_waehlen(vorrat, kameras, zone, bild_laden=None, maske_laden=None, n=None, quelle="", **kw):
    """BRUECKE fuer Stufen, die einen geometrischen VORRAT haben (Fotos dieser Fassade, Kameras vor der Wand, Einzelfoto-Orthos): die Entscheidung
    (sicht, Blick, m/px, Kamera-Lage, Stoermaske, Schaerfe relativ zum Satz, Standort) faellt HIER. Fotos ohne Kamera kann die Fotowahl nicht beurteilen
    -> ausgeschlossen mit Grund. Fehler in der Fotowahl -> laute WARNUNG und alter Weg (vorrat[:n]), nie still (Vorbild rueckrechnung_kette.fotowahl_filter).
    -> dict(fotos [Rang der Fotowahl], aus {name: Grund}, fehler None|str, je_foto, genug)."""
    vorrat = list(vorrat)
    try:
        r = fotowahl({f: kameras[f] for f in vorrat if f in kameras}, zone, bild_laden, maske_laden, n_max=n, **kw)
    except Exception as e:
        print(f"  WARNUNG Fotowahl {quelle} fehlgeschlagen ({type(e).__name__}: {e}) - alter Weg (Vorrat der Stufe, {len(vorrat[:n] if n else vorrat)} Fotos)", flush=True)
        return dict(fotos=vorrat[:n] if n else vorrat, aus={}, fehler=f"{type(e).__name__}: {e}", je_foto={}, genug=None)
    aus = {f: g for f, g in r["ausgeschlossen"].items()}
    aus.update({f: "keine Kamera (kam.json/K-Datei) - Fotowahl kann das Foto nicht beurteilen" for f in vorrat if f not in kameras})
    return dict(fotos=r["gewaehlt"], aus=aus, fehler=None, je_foto=r["je_foto"], genug=r["genug"])


def abdeckung_auffuellen(fotos, maske, k, zl, min_neu_m2, max_n=None):
    """Wandbild-Fotowahl nach Abdeckung (09.12.2026 aus fassade_fein.fotos_waehlen hierher verlegt - EINE Fotowahl, test_eine_fotowahl; Verhalten unveraendert).
    07.12.2026 (Sammel-Kurzkette 1207a, Bestand-Tor: oberes Westfenster f03 z 33,9-34,9 'fehlt'): bisher nur die k besten Fotos nach Flaeche x Guete.
    Seit ABW106 (Aufloesungsgrenze je Hoehenband) zeigen viele Einzelorthos nur Hoehenbaender; die k besten liessen dann ganze Wandstreifen schwarz
    (f03 oben: Daten 49 % -> 20 %, weil EIN Foto nach Punktgleichstand aus den k fiel) und schlitze_wandbild fand das Fenster dort nicht. Jetzt: die k besten
    (Bezug-Wahl wie bisher) PLUS in Rangfolge jedes weitere Foto, das >= min_neu_m2 Wand zeigt, die noch kein gewaehltes Foto zeigt (Abdeckungsfoto), bis max_n
    (Standard 2k). fotos {nr: {'zellen', 'guete_median'}}; maske(nr) -> bool-Datenmaske (beliebige Verkleinerung, zl = Zellgroesse der Maske in m).
    Rueckgabe [(nr, rolle_k)] mit rolle_k 'rang'|'luecke'. Test tools/test_fassade_fein_mischrand.py (D)."""
    max_n = max_n or 2 * k
    rang = sorted(fotos.items(), key=lambda kv: -kv[1]["zellen"] * kv[1]["guete_median"]); wahl = []; U = None
    for i, (nr, _) in enumerate(rang):
        if len(wahl) >= max_n: break
        m = maske(nr)
        if m is None: continue
        if U is None: U = np.zeros_like(m)
        if len(wahl) < k: wahl.append((nr, "rang")); U |= m; continue
        if (m & ~U).sum() * zl * zl >= min_neu_m2: wahl.append((nr, "luecke")); U |= m
    return wahl
