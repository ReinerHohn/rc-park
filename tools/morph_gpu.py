#!/usr/bin/env python3
"""morph_gpu.py - B6 (10.12.2026, Plan plan_befunde_2026-12-10 B6): Minimum-Filter (cv2.erode) mit beliebigem Strukturelement auf der GPU, BITGLEICH.
Anlass: abweichungsfinder.teil_nachbar = cv2.erode(float32, ELLIPSE bis 121 x 121) 82 ms je Foto-Messung auf der CPU (Profil umgang_eckbeleg auf echter
Eingabe kurz_20261210_173934: 167 Aufrufe = 13,7 s, groesster einzelner GPU-faehiger Posten; LSD/distanceTransform/Embree/richtung sind nicht bitgleich
portierbar, siehe Doku/projekt/betrieb/laufzeit-gpu.md).
Warum bitgleich: Minimum ist exakt (keine Rundung, Reihenfolge egal). Das Element wird ZEILENWEISE in zusammenhaengende Laeufe zerlegt (aus dem Element
selbst gelesen, kein Formwissen); je Lauf-Breite ein gleitendes Minimum je Zeile (max_pool1d auf -x), dann Minimum ueber die Zeilenversaetze.
Rand wie cv2.erode-Vorgabe (BORDER_CONSTANT mit Maximalwert = ausserhalb zaehlt nicht): Polster +inf.
Grenzen (dann CPU, laut): NaN im Bild (cv2 und torch behandeln NaN im Minimum verschieden), Zeile mit nicht zusammenhaengendem Lauf, Anker nicht in der Mitte,
kein float32/uint8, keine CUDA-Karte, CUDA-Fehler.
Aufruf (Bibliothek): erode(bild, element, schalter="RCPARK_TEILNACHBAR_GPU", name="teil_nachbar") -> np.ndarray (gleich cv2.erode(bild, element)).
Schalter: <schalter>=gpu|cpu|auto (kante_gpu.geraet_flexibel, Vorgabe RCPARK_GPU_WEICHE/auto). Zaehler ZAEHLER (gpu/cpu/grund) sichtbar.
Test: tools/test_morph_gpu.py. Verwandt: tools/gpu_morph.py (scipy binary_dilation Kasten, Generator), tools/kante_gpu.py (Weiche)."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ZAEHLER = dict(gpu=0, cpu=0, grund={})


def _cpu(bild, element, grund):
    import cv2
    ZAEHLER["cpu"] += 1
    if grund: ZAEHLER["grund"][grund] = ZAEHLER["grund"].get(grund, 0) + 1
    return cv2.erode(bild, element)


def laeufe(element):
    """Strukturelement (kh x kw, != 0 = dabei) -> Liste (dy, dx0, dx1) relativ zum Mittelanker, oder None (Zeile nicht zusammenhaengend)."""
    E = np.asarray(element) != 0; kh, kw = E.shape; ay, ax = kh // 2, kw // 2; out = []
    for i in range(kh):
        j = np.nonzero(E[i])[0]
        if not len(j): continue
        if j[-1] - j[0] + 1 != len(j): return None
        out.append((i - ay, int(j[0]) - ax, int(j[-1]) - ax))
    return out


def erode_torch(bild, element, dev):
    """Minimum-Filter auf dev (torch). bild float32/uint8 2D ohne NaN. -> np.ndarray gleicher dtype."""
    import torch
    import torch.nn.functional as Fn
    L = laeufe(element)
    H, W = bild.shape; R = max(abs(dy) for dy, _, _ in L); C = max(max(-a, b) for _, a, b in L)
    x = torch.as_tensor(np.ascontiguousarray(bild).astype(np.float32), device=dev)
    P = Fn.pad(x[None, None], (C, C, R, R), value=float("inf"))[0, 0]                 # +inf ausserhalb = zaehlt nicht (cv2-Vorgabe)
    negP = -P; aus = None; gleit = {}
    for dy, a, b in L:
        w = b - a + 1
        if w not in gleit: gleit[w] = -Fn.max_pool1d(negP[:, None, :], kernel_size=w, stride=1)[:, 0, :]   # (H+2R, W+2C-w+1): Minimum ueber [s, s+w)
        m = gleit[w][R + dy:R + dy + H, C + a:C + a + W]                                 # Spalte x -> Fenster [x+a, x+b]
        aus = m.clone() if aus is None else torch.minimum(aus, m)
    r = aus.cpu().numpy()
    return r.astype(bild.dtype) if bild.dtype != np.float32 else r


def erode(bild, element, schalter="RCPARK_TEILNACHBAR_GPU", name="teil_nachbar"):
    """cv2.erode(bild, element) - auf der GPU, wenn moeglich und frei (bitgleich), sonst CPU mit Grund im Zaehler (bei Fehler laut)."""
    if bild.ndim != 2 or bild.dtype not in (np.float32, np.uint8): return _cpu(bild, element, "dtype/ndim")
    if laeufe(element) is None: return _cpu(bild, element, "Element-Zeile nicht zusammenhaengend")
    if bild.dtype == np.float32 and not np.isfinite(bild).all(): return _cpu(bild, element, "nicht endliche Werte")
    try:
        import kante_gpu
        dev = kante_gpu.geraet_flexibel(name, schalter)
    except Exception as e:
        dev = None; print(f"WARNUNG morph_gpu: GPU-Weiche nicht nutzbar ({type(e).__name__}: {e}) - CPU", flush=True)
    if dev is None: return _cpu(bild, element, "keine GPU (Weiche/Karte)")
    try:
        r = erode_torch(bild, element, dev); ZAEHLER["gpu"] += 1; return r
    except Exception as e:
        print(f"WARNUNG morph_gpu: GPU-Fehler {type(e).__name__}: {str(e)[:160]} - CPU (gleiches Ergebnis)", flush=True)
        return _cpu(bild, element, f"GPU-Fehler {type(e).__name__}")
