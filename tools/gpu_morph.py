#!/usr/bin/env python3
"""gpu_morph.py - scipy.ndimage.binary_dilation mit KASTEN-Struktur (np.ones((k0, k1)), k ungerade) BITGLEICH auf der GPU (03.12.2026, Befund KET37:
Generatorprofil Schwabentor seriell 251 s, davon binary_dilation 62 s, 53 s in putz_wandbild.relief_kanten_beleg - Umfeld-Kasten (2 x 1 m / px + 1)^2 Zellen).

Warum bitgleich: Dilatation mit einem vollen Kasten ist "mindestens eine 1 im Fenster" = Maximum ueber das Fenster, und das ist trennbar (erst Zeilen, dann
Spalten). Werte sind nur 0/1, jede Rechnung exakt. scipy rechnet border_value=0 (aussen = 0); max_pool2d fuellt den Rand mit -inf, das Fenster enthaelt aber
immer die eigene Zelle (>= 0) -> gleiches Ergebnis. Ungerader Kasten + origin 0 = zentriert wie scipy (die Spiegelung der Struktur in scipy aendert einen Kasten nicht).
  binary_dilation(x, structure, ...)  -> numpy bool wie scipy; alles andere (Struktur kein voller Kasten, gerade Kantenlaenge, iterations != 1, mask, output,
                                         border_value != 0, origin != 0, ndim != 2, leeres Feld), ohne torch/CUDA, RCPARK_MORPH_GPU=0 oder CUDA-Fehler -> scipy.
Test: tools/test_gpu_morph.py (Zufallsmasken, Kasten 1..201, schmale Felder, Fallback-Faelle). VRAM: 2 x Feld float32 (Wand 3600 x 1000 ~ 30 MiB) + CUDA-Kontext.
Verwandt: tools/gpu_gauss.py (gaussian_filter, gleiches Muster), tools/putz_wandbild.py (Nutzer)."""
import os
import numpy as np

_WARN = [False]


def _geraet():
    if os.environ.get("RCPARK_MORPH_GPU", "1") == "0": return None
    try:
        import torch
        return torch.device("cuda") if torch.cuda.is_available() else None
    except Exception:
        return None


def _kasten(structure, ndim):
    """(k0, k1) wenn structure ein voller Kasten mit ungeraden Kantenlaengen ist, sonst None. structure None = scipy-Kreuz (kein Kasten)."""
    if structure is None: return None
    s = np.asarray(structure)
    if s.ndim != ndim or s.size == 0 or not np.all(s != 0) or any(k % 2 == 0 for k in s.shape): return None
    return s.shape


def binary_dilation(x, structure=None, iterations=1, mask=None, output=None, border_value=0, origin=0, brute_force=False):
    from scipy import ndimage as ndi
    a = np.asarray(x); dev = _geraet()
    ks = _kasten(structure, a.ndim) if a.ndim == 2 else None
    if dev is None or ks is None or iterations != 1 or mask is not None or output is not None or border_value != 0 or np.any(np.asarray(origin) != 0) or a.size == 0:
        return ndi.binary_dilation(x, structure, iterations=iterations, mask=mask, output=output, border_value=border_value, origin=origin, brute_force=brute_force)
    try:
        import torch
        import torch.nn.functional as F
        T = torch.from_numpy(np.ascontiguousarray(a != 0)).to(dev).to(torch.float32)[None, None]
        (k0, k1) = ks
        if k0 > 1: T = F.max_pool2d(T, (k0, 1), stride=1, padding=(k0 // 2, 0))
        if k1 > 1: T = F.max_pool2d(T, (1, k1), stride=1, padding=(0, k1 // 2))
        return (T[0, 0] > 0).cpu().numpy()
    except Exception as e:                                                      # CUDA-OOM o. ae.: laut melden, scipy rechnet dasselbe
        if not _WARN[0]: print(f"gpu_morph: GPU-Weg gescheitert ({type(e).__name__}: {str(e)[:120]}) -> scipy", flush=True); _WARN[0] = True
        return ndi.binary_dilation(x, structure, iterations=iterations, mask=mask, output=output, border_value=border_value, origin=origin, brute_force=brute_force)
