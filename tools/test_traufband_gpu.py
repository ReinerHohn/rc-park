#!/usr/bin/env python3
"""test_traufband_gpu.py - GPU-Port traufband_kanten.karte (10.12.2026, Planschritt M2, Stufe bauplan_traufband_kanten 104 s bei GPU 1,9 %): BITGLEICH zur CPU.
  A karte() GPU (Projektion als FMA-Kette, remap_lin, nanmedian float64 auf dem Geraet) == CPU-Weg, Bit fuer Bit (NaN-Orte gleich, endliche Werte als int64
    gleich) fuer 6 Kameras (Blick schraeg, verdreht, Verzeichnung k1, teils aus dem Bild -> NaN-Zeilen/frac < 0,7), 2 Rasterphasen, Teilstueck u_ber.
  B nanmedian_gpu.nanmedian_letzte_t == np.nanmedian(axis=-1) float64 + float32 (gerade/ungerade Zahl, NaN-Loecher, ganze NaN-Zeilen).
  C GradientCache: feste RAM-Grenze (Spitze <= Grenze), verdraengte Bilder neu gerechnet, gleiche Felder; Bild groesser als die Grenze -> nicht gecacht.
  D Weiche: RCPARK_TRAUFBAND_GPU=cpu -> CPU; CUDA-Fehler in _karte_gpu -> LAUTE Warnung + CPU-Ergebnis (gleich), Zaehler gpu_fehler.
Ohne CUDA-Karte: A/B-GPU-Teile laut uebersprungen (rc 0 nur mit Hinweis). Alter Stand (vor M2): AttributeError -> ROT.
Aufruf: tools/py tools/test_traufband_gpu.py   rc 0 = gruen, rc 1 = rot. < 10 s."""
import os, sys, io, contextlib
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import traufband_kanten as TK

fehler = []


def bitgleich(a, b):
    a = np.asarray(a, np.float64); b = np.asarray(b, np.float64)
    if a.shape != b.shape: return f"Form {a.shape} != {b.shape}"
    na, nb = np.isnan(a), np.isnan(b)
    if (na != nb).any(): return f"NaN-Orte verschieden ({int((na != nb).sum())})"
    a0, b0 = a[~na] + 0.0, b[~nb] + 0.0                                   # -0.0 == +0.0: Median gleicher Nullen darf das Vorzeichen tauschen (Sortierung), Zahlwert gleich
    d = int((a0.view(np.int64) != b0.view(np.int64)).sum())
    return f"{d} von {int((~na).sum())} Werten bitverschieden" if d else None


def kamera(C, gier, nick, roll, f=1500.0, k1=0.0):
    """Kamera bei C, Blick +y (Wand y = 0, Aussennormale -y), Bildachse y = -z; dann um gier/nick/roll (rad) gedreht."""
    R0 = np.array([[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]])
    def rot(a, i):
        c, s = np.cos(a), np.sin(a); M = np.eye(3); j, k = [(1, 2), (0, 2), (0, 1)][i]; M[j, j] = c; M[k, k] = c; M[j, k] = -s; M[k, j] = s; return M
    R = rot(roll, 2) @ rot(nick, 0) @ rot(gier, 1) @ R0; C = np.asarray(C, float)
    return dict(R=R, t=-R @ C, C=C, f=f, cx=1200.0, cy=900.0, W=2400, H=1800, k1=k1)


try:
    import cv2
    rng = np.random.default_rng(7)
    img = np.zeros((900, 1200), np.float32)                               # Gradientenbild halber Groesse (s = 0,5 wie max_px)
    for y in rng.integers(50, 850, 14): img[y:] += rng.uniform(-0.3, 0.3)  # waagrechte Kanten
    img += rng.normal(0, 0.02, img.shape).astype(np.float32); img = cv2.GaussianBlur(img, (0, 0), 1.0)
    G = (cv2.Sobel(img, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(img, cv2.CV_32F, 0, 1, ksize=3), 0.5)
    W = dict(o=np.array([0.0, 0.0]), d=np.array([1.0, 0.0]), n=np.array([0.0, -1.0]), L=10.0)
    ws = np.round(np.arange(-1.2, 1.6 + 1e-9, 0.05), 4); zs = np.round(np.arange(5.0, 15.0 + 1e-9, 0.025), 4)
    KAMS = [kamera([5, -30, 2], 0.0, 0.25, 0.0), kamera([2, -25, 1.6], 0.12, 0.3, 0.02, k1=0.03), kamera([9, -40, 20], -0.1, -0.2, -0.03, k1=-0.02),
            kamera([5, -12, 3], 0.0, 0.5, 0.0), kamera([-4, -20, 8], 0.45, 0.05, 0.01, f=1200.0), kamera([5, -60, 10], 0.0, 0.0, 0.0, f=2500.0)]
    import torch
    cuda = torch.cuda.is_available()
except Exception as ex:
    fehler.append(f"Aufbau: {type(ex).__name__}: {ex}"); cuda = False; KAMS = []

# A karte GPU == CPU
nA = 0
if cuda and KAMS:
    try:
        dev = torch.device("cuda"); Gt = (torch.from_numpy(G[0]).to(dev), torch.from_numpy(G[1]).to(dev), G[2]); nan_zeilen = 0
        for c, k in enumerate(KAMS):
            for zp, ub in ((zs, None), (zs + 0.025 / 3, None), (zs, (0.4, 0.7))):
                Sc = TK.karte(dict(k), G, W, ws, zp, u_ber=ub); Sg = TK.karte(dict(k), Gt, W, ws, zp, u_ber=ub, dev=dev); nA += 1
                e = bitgleich(Sc, Sg); nan_zeilen += int(np.isnan(Sc).sum())
                if e: fehler.append(f"A Kamera {c} u_ber {ub}: GPU != CPU: {e}")
                if np.isfinite(Sc).sum() < 10 and c < 3: fehler.append(f"A Kamera {c}: Karte fast leer ({np.isfinite(Sc).sum()}) - Testgeometrie pruefen")
        if nan_zeilen == 0: fehler.append("A keine NaN-Zelle (Bildrand/frac < 0,7 nicht abgedeckt)")
        if TK.ZAEHLER.get("gpu", 0) < nA: fehler.append(f"A Zaehler gpu {TK.ZAEHLER} < {nA}")
    except (AttributeError, TypeError) as ex: fehler.append(f"A GPU-Weg fehlt (alter Stand): {ex}")
else: print("HINWEIS: keine CUDA-Karte - Teil A (GPU == CPU) uebersprungen")

# B nanmedian_letzte_t
try:
    import nanmedian_gpu as NG
    r = np.random.default_rng(3); nB = 0
    for dt in (np.float64, np.float32):
        for n in (1, 2, 47, 48):
            X = r.normal(0, 1, (300, n)).astype(dt); X[r.random(X.shape) < 0.3] = np.nan; X[:7] = np.nan; X[7:20, : n // 2] = np.nan
            X[20:30] = np.round(X[20:30], 1)                                   # Gleichstand
            with np.errstate(all="ignore"):
                import warnings
                with warnings.catch_warnings(): warnings.simplefilter("ignore"); ref = np.nanmedian(X, -1)
            for d_ in (["cpu", "cuda"] if cuda else ["cpu"]):
                got = NG.nanmedian_letzte_t(torch.from_numpy(X).to(d_)).cpu().numpy(); nB += 1
                if got.dtype != ref.dtype: fehler.append(f"B {d_} dtype {got.dtype} != {ref.dtype}")
                e = bitgleich(ref, got)
                if e: fehler.append(f"B {d_} {np.dtype(dt).name} n {n}: {e}")
except AttributeError as ex: fehler.append(f"B nanmedian_letzte_t fehlt (alter Stand): {ex}")

# C GradientCache
try:
    gerechnet = []
    def bild(i): gerechnet.append(i); return (np.full((100, 100), i, np.float32), np.full((100, 100), -i, np.float32), 1.0)   # 80 000 Byte je Bild
    C = TK.GradientCache(grenze_mb=0.25)                                      # passt 3 Bilder
    folge = [0, 1, 2, 0, 3, 4, 0, 1, 5, 2, 2]
    for i in folge:
        g = C.holen(i, lambda: bild(i))
        if not (g[0][0, 0] == i and g[1][0, 0] == -i): fehler.append(f"C falsches Bild fuer {i}")
    if C.spitze > 0.25 * 2 ** 20: fehler.append(f"C Spitze {C.spitze} > Grenze")
    if len(gerechnet) == len(folge) or len(gerechnet) <= len(set(folge)): fehler.append(f"C LRU wirkt nicht: {len(gerechnet)} Rechnungen bei {len(folge)} Abrufen")
    gross = TK.GradientCache(grenze_mb=0.05); gross.holen(9, lambda: bild(9))
    if gross.d or gross.bytes: fehler.append("C Bild groesser als die Grenze wurde trotzdem gecacht")
    if TK.CACHE_MB <= 0 or TK.CACHE_MB > 4000: fehler.append(f"C Standardgrenze {TK.CACHE_MB} MB ausserhalb (0, 4000] (Job-RAM-Budget)")
except AttributeError as ex: fehler.append(f"C GradientCache fehlt (alter Stand): {ex}")

# D Weiche + Rueckfall
try:
    alt = os.environ.get("RCPARK_TRAUFBAND_GPU"); os.environ["RCPARK_TRAUFBAND_GPU"] = "cpu"; TK._GERAET.clear()
    if TK.geraet() is not None: fehler.append("D RCPARK_TRAUFBAND_GPU=cpu liefert trotzdem ein Geraet")
    TK._GERAET.clear()
    if alt is None: os.environ.pop("RCPARK_TRAUFBAND_GPU")
    else: os.environ["RCPARK_TRAUFBAND_GPU"] = alt
    if cuda and KAMS:
        echt = TK._karte_gpu
        def kaputt(*a, **kw): raise RuntimeError("CUDA error: Testfehler (injiziert)")
        TK._karte_gpu = kaputt; buf = io.StringIO(); vor = TK.ZAEHLER.get("gpu_fehler", 0)
        try:
            with contextlib.redirect_stdout(buf): Sf = TK.karte(dict(KAMS[0]), Gt, W, ws, zs, dev=torch.device("cuda"))
        finally: TK._karte_gpu = echt
        if "WARNUNG" not in buf.getvalue(): fehler.append("D GPU-Fehler ohne laute Warnung")
        if TK.ZAEHLER.get("gpu_fehler", 0) != vor + 1: fehler.append("D Zaehler gpu_fehler nicht erhoeht")
        e = bitgleich(TK.karte(dict(KAMS[0]), G, W, ws, zs), Sf)
        if e: fehler.append(f"D Rueckfall-Ergebnis != CPU: {e}")
except AttributeError as ex: fehler.append(f"D Weiche fehlt (alter Stand): {ex}")

if fehler: print("FEHLER traufband_gpu:", "; ".join(fehler)); sys.exit(1)
print(f"OK traufband_gpu: karte GPU == CPU bitgleich ({nA} Karten, 6 Kameras inkl. k1/Bildrand/Teilstueck), nanmedian_letzte_t == np.nanmedian ({nB} Faelle float64/32),"
      " Gradienten-Cache mit fester Grenze (LRU, gleiche Felder), Weiche cpu + lauter Rueckfall bei CUDA-Fehler")
