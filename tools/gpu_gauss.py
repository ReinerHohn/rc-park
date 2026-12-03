#!/usr/bin/env python3
"""gpu_gauss.py - scipy.ndimage.gaussian_filter (order 0, mode 'reflect') BITGLEICH auf der GPU (03.12.2026, Befund LZ1: putz_wandbild.glatt_karte = 77 von 79 s
in relief_putz, davon 62 s scipy correlate1d; Stufe fassaden_kette 7 Aufrufe a 35 s).

Warum bitgleich moeglich: scipy rechnet je Achse eine Zeile in double (NI_Correlate1D, symmetrischer Kern): out = x[i] * w0, dann fuer j = r..1:
out += (x[i-j] + x[i+j]) * w_j; Ausgabe in den Eingabe-dtype gerundet, naechste Achse liest diese Werte. Dieselbe Operationsfolge als float64-Tensorrechnung
(jede Operation ein eigener Kernel, keine FMA-Zusammenfassung) liefert dieselben Bits; der Kern kommt aus scipy selbst (_gaussian_kernel1d).
Rand 'reflect' (d c b a | a b c d | d c b a, periodisch fuer Zeilen kuerzer als der Kern).
  gaussian_filter(x, sigma, truncate=4.0)  -> numpy wie scipy; ohne torch/CUDA, RCPARK_GAUSS_GPU=0 oder anderer mode/order -> scipy.
Test: tools/test_gpu_gauss.py (zufaellige Felder float32/float64, kurze Achsen, sigma 0,7..15). VRAM: ~6 x Feldgroesse in float64 (Bild 3600 x 1000 ~ 170 MiB).
Verwandt: tools/putz_wandbild.py (glatt_karte), tools/gpu_sample.py (gleiches Muster: CPU-Ergebnis auf der GPU nachrechnen)."""
import os
import numpy as np


def _geraet():
    if os.environ.get("RCPARK_GAUSS_GPU", "1") == "0": return None
    try:
        import torch
        return torch.device("cuda") if torch.cuda.is_available() else None
    except Exception:
        return None


def _achse(T, w, achse):
    """Eine Achse wie NI_Correlate1D (symmetrisch, reflect). T float64-Tensor, w numpy-Kern (ungerade Laenge, symmetrisch)."""
    import torch
    r = len(w) // 2; n = T.shape[achse]
    i = torch.arange(-r, n + r, device=T.device); p = torch.remainder(i, 2 * n); i = torch.where(p >= n, 2 * n - 1 - p, p)      # reflect, periodisch
    E = torch.index_select(T, achse, i)
    sl = lambda a: E.narrow(achse, a, n)
    out = sl(r) * float(w[r])
    for j in range(r, 0, -1): out = out + (sl(r - j) + sl(r + j)) * float(w[r - j])
    return out


def gaussian_filter(x, sigma, truncate=4.0, mode="reflect", order=0):
    from scipy import ndimage
    dev = _geraet(); x = np.asarray(x)
    if dev is None or mode != "reflect" or order != 0 or x.dtype not in (np.float32, np.float64) or x.ndim == 0:
        return ndimage.gaussian_filter(x, sigma, truncate=truncate, mode=mode, order=order)
    from scipy.ndimage._filters import _gaussian_kernel1d
    import torch
    sig = list(sigma) if np.ndim(sigma) else [sigma] * x.ndim
    T = torch.from_numpy(np.ascontiguousarray(x)).to(dev); dt = T.dtype
    for ax, s in enumerate(sig):
        if s <= 1e-15: continue                                                  # wie scipy: Achse ohne Glaettung uebersprungen
        lw = int(truncate * float(s) + 0.5)
        k = _gaussian_kernel1d(s, 0, lw)[::-1]; r = len(k) // 2
        if any(abs(k[r + j] - k[r - j]) > np.finfo(float).eps for j in range(1, r + 1)):      # scipy-Symmetrietest; sonst allgemeiner Weg -> CPU
            return ndimage.gaussian_filter(x, sigma, truncate=truncate, mode=mode, order=order)
        T = _achse(T.double(), k, ax).to(dt)                                     # Zwischenergebnis im Eingabe-dtype wie scipy (output = input.dtype)
    return T.cpu().numpy()
