#!/usr/bin/env python3
"""gpu_gauss.py - scipy.ndimage.gaussian_filter (order 0, mode 'reflect') BITGLEICH auf der GPU (03.12.2026, Befund LZ1: putz_wandbild.glatt_karte = 77 von 79 s
in relief_putz, davon 62 s scipy correlate1d; Stufe fassaden_kette 7 Aufrufe a 35 s).

Warum bitgleich moeglich: scipy rechnet je Achse eine Zeile in double (NI_Correlate1D, symmetrischer Kern): out = x[i] * w0, dann fuer j = r..1:
out += (x[i-j] + x[i+j]) * w_j; Ausgabe in den Eingabe-dtype gerundet, naechste Achse liest diese Werte. Dieselbe Operationsfolge als float64-Tensorrechnung
(jede Operation ein eigener Kernel, keine FMA-Zusammenfassung) liefert dieselben Bits; der Kern kommt aus scipy selbst (_gaussian_kernel1d).
Rand 'reflect' (d c b a | a b c d | d c b a, periodisch fuer Zeilen kuerzer als der Kern).
03.12.2026 (KET37, Generator): Standardweg ist ein Triton-Kern (ein Durchlauf je Achse, gleiche Operationsfolge, enable_fp_fusion=False = kein FMA) -
Bild 1500 x 1200, sigma 30: scipy 114 ms, Tensorweg 56 ms, Triton 13 ms. Ohne triton / RCPARK_GAUSS_TRITON=0 der Tensorweg; CUDA-Fehler (OOM) -> scipy mit Meldung.
  gaussian_filter(x, sigma, truncate=4.0)  -> numpy wie scipy; ohne torch/CUDA, RCPARK_GAUSS_GPU=0 oder anderer mode/order -> scipy.
Test: tools/test_gpu_gauss.py (beide GPU-Wege; zufaellige Felder float32/float64, kurze Achsen, sigma 0,7..15; mit FMA rot belegt). VRAM: Tensorweg ~6 x Feld
float64 (Bild 3600 x 1000 ~ 170 MiB), Triton 3 x Feld float64 (~85 MiB) + CUDA-Kontext.
Verwandt: tools/putz_wandbild.py (glatt_karte), tools/gpu_sample.py (gleiches Muster: CPU-Ergebnis auf der GPU nachrechnen)."""
import os
import numpy as np

_WARN = [False]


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


_TRITON = []


def _triton_kern():
    """Triton-Kern (einmal je Prozess gebaut): EIN Durchlauf je Zeile statt 3 x r Tensoroperationen (03.12.2026, KET37: Tensorweg nur ~2x scipy, speichergebunden).
    Gleiche Operationsfolge wie NI_Correlate1D in float64; enable_fp_fusion=False beim Start verbietet FMA (sonst andere Rundung). RCPARK_GAUSS_TRITON=0 = Tensorweg."""
    if _TRITON: return _TRITON[0]
    k = None
    if os.environ.get("RCPARK_GAUSS_TRITON", "1") != "0":
        try:
            import triton
            import triton.language as tl

            @triton.jit
            def _kern(X, Wt, O, n, r, BLOCK: tl.constexpr):
                row = tl.program_id(0).to(tl.int64); i = tl.program_id(1) * BLOCK + tl.arange(0, BLOCK); ok = i < n
                base = X + row * n; m2 = 2 * n
                acc = tl.load(base + i, mask=ok, other=0.0) * tl.load(Wt + r)
                for jj in range(0, r):                                           # j = r .. 1 (aussen zuerst, wie scipy)
                    j = r - jj
                    a = ((i - j) % m2 + m2) % m2; a = tl.where(a >= n, m2 - 1 - a, a)        # reflect, periodisch
                    b = (i + j) % m2; b = tl.where(b >= n, m2 - 1 - b, b)
                    acc = acc + (tl.load(base + a, mask=ok, other=0.0) + tl.load(base + b, mask=ok, other=0.0)) * tl.load(Wt + r - j)
                tl.store(O + row * n + i, acc, mask=ok)
            k = _kern
        except Exception:
            k = None
    _TRITON.append(k); return k


def _achse_triton(T, w, achse, kern):
    """Wie _achse, ein Triton-Kern je Achse. T float64."""
    import torch
    r = len(w) // 2; n = T.shape[achse]
    E = T.movedim(achse, -1).contiguous(); O = torch.empty_like(E); zeilen = E.numel() // n
    Wt = torch.from_numpy(np.ascontiguousarray(w, np.float64)).to(T.device)
    B = 256
    kern[(zeilen, (n + B - 1) // B)](E, Wt, O, n, r, BLOCK=B, enable_fp_fusion=False)
    return O.movedim(-1, achse)


def gaussian_filter(x, sigma, truncate=4.0, mode="reflect", order=0):
    from scipy import ndimage
    dev = _geraet(); x = np.asarray(x)
    if dev is None or mode != "reflect" or order != 0 or x.dtype not in (np.float32, np.float64) or x.ndim == 0:
        return ndimage.gaussian_filter(x, sigma, truncate=truncate, mode=mode, order=order)
    from scipy.ndimage._filters import _gaussian_kernel1d
    import torch
    sig = list(sigma) if np.ndim(sigma) else [sigma] * x.ndim
    try:
        T = torch.from_numpy(np.ascontiguousarray(x)).to(dev); dt = T.dtype
        for ax, s in enumerate(sig):
            if s <= 1e-15: continue                                              # wie scipy: Achse ohne Glaettung uebersprungen
            lw = int(truncate * float(s) + 0.5)
            k = _gaussian_kernel1d(s, 0, lw)[::-1]; r = len(k) // 2
            if any(abs(k[r + j] - k[r - j]) > np.finfo(float).eps for j in range(1, r + 1)):      # scipy-Symmetrietest; sonst allgemeiner Weg -> CPU
                return ndimage.gaussian_filter(x, sigma, truncate=truncate, mode=mode, order=order)
            kern = _triton_kern()
            T = (_achse_triton(T.double(), k, ax, kern) if kern is not None else _achse(T.double(), k, ax)).to(dt)   # Zwischenergebnis im Eingabe-dtype wie scipy
        return T.cpu().numpy()
    except Exception as e:                                                       # 03.12.2026 (KET37, Generator mit bis zu 6 Kindprozessen): CUDA-OOM o. ae. laut melden, scipy rechnet dasselbe
        if not _WARN[0]: print(f"gpu_gauss: GPU-Weg gescheitert ({type(e).__name__}: {str(e)[:120]}) -> scipy", flush=True); _WARN[0] = True
        return ndimage.gaussian_filter(x, sigma, truncate=truncate, mode=mode, order=order)
