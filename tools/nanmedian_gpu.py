#!/usr/bin/env python3
"""nanmedian_gpu.py - np.nanmedian(A, axis=0) fuer float32-Stapel auf der GPU, BITGLEICH (05.12.2026, Laufzeit LZ1, Hausregel "alles auf die GPU").
Verwandt: tools/strahl_gpu.py (GPU-Port im selben Lauf)
Vorlaeufer: numpy-Weg np.nanmedian in tools/fassade_fein.py (ersetzt, bitgleich geprueft)

Anlass: fassade_fein (Stufe fenster_fein, Kette auto12050603: 100 s, GPU 0 %): 72 s von 100 s steckten in np.nanmedian ueber den Fotostapel (n <= 6 je Pixel,
13 Mio. Pixel x 3 Kanaele; numpy-Weg _nanmedian_small = masked-array-Sortierung + 54 Mio. warnings.warn-Aufrufe). Hier: Spalten in Bloecken auf die GPU,
torch.sort (NaN ans Ende), Mittel der zwei mittleren gueltigen Werte, alle NaN -> NaN. Gleiche Werte wie numpy (Mittel zweier float32-Werte bleibt float32;
Test tools/test_nanmedian_gpu.py: Zufallsstapel mit NaN-Mustern, np.array_equal inkl. NaN-Orten).
  nanmedian0(A) -> np.ndarray (dtype wie np.nanmedian(A, axis=0))
Schalter RCPARK_NANMEDIAN_GPU=0 = numpy (CPU); Standard an. Karte fehlt / Fehler = LAUTE WARNUNG + numpy. Speichermangel (CUDA OOM) = Block LAUT halbiert,
weiter auf der GPU (RCPARK_TEST_OOM_AB=<Spalten> erzwingt das im Test). Nur float32 und >= GPU_MIN_ELEM Elemente (kleine Stapel: Transfer lohnt nicht) -
sonst numpy. Die Karte wird mit RCPARK_NANMEDIAN_MB (Standard 16 MiB je Block-Tensor, 3 Kopien) belastet: VRAM-Spitze ~60 MiB + CUDA-Kontext.
"""
import os, warnings
import numpy as np

GPU_AN = os.environ.get("RCPARK_NANMEDIAN_GPU", "1") not in ("0", "aus", "nein", "false")
BLOCK_MB = float(os.environ.get("RCPARK_NANMEDIAN_MB", "16"))
GPU_MIN_ELEM = 2_000_000
_T = [None]


def _torch():
    if _T[0] is None:
        _T[0] = False
        if GPU_AN:
            try:
                import torch
                if torch.cuda.is_available(): _T[0] = torch
                else: print("WARNUNG nanmedian_gpu: GPU gewuenscht (RCPARK_NANMEDIAN_GPU), aber keine CUDA-Karte sichtbar - numpy (gleiches Ergebnis, langsamer)", flush=True)
            except Exception as ex: print(f"WARNUNG nanmedian_gpu: torch nicht ladbar ({type(ex).__name__}: {str(ex)[:100]}) - numpy", flush=True)
    return _T[0] or None


def _cpu(A):
    with np.errstate(all="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore"); return np.nanmedian(A, axis=0)


def _gpu(T, A, spalten=None):
    N = A.shape[0]; F = np.ascontiguousarray(A).reshape(N, -1); M = F.shape[1]; out = np.empty(M, np.float32)
    bl = spalten or max(1024, int(BLOCK_MB * 2 ** 20 / (4 * N))); TEST = int(os.environ.get("RCPARK_TEST_OOM_AB", "0") or 0); s0 = 0
    while s0 < M:
        try:
            if TEST and bl > TEST: raise T.OutOfMemoryError(f"CUDA out of memory (Test RCPARK_TEST_OOM_AB={TEST}, Block {bl})")
            X = T.from_numpy(F[:, s0:s0 + bl]).to("cuda"); n = (~T.isnan(X)).sum(0); S = T.sort(X, 0).values; del X
            lo = ((n - 1).clamp(min=0) // 2)[None]; hi = (n // 2).clamp(max=N - 1)[None]
            m = ((S.gather(0, lo) + S.gather(0, hi)) / 2)[0]; m[n == 0] = float("nan"); k = m.shape[0]; out[s0:s0 + k] = m.cpu().numpy(); s0 += k; del S, m
        except (RuntimeError, T.OutOfMemoryError) as ex:
            if "out of memory" not in str(ex).lower() or bl <= 1024: raise
            bl //= 2; T.cuda.empty_cache(); print(f"WARNUNG nanmedian_gpu: GPU-Speicher knapp - Block halbiert auf {bl} Spalten (weiter auf der GPU)", flush=True)
    return out.reshape(A.shape[1:])


def nanmedian_letzte_t(X):
    """10.12.2026 M2 (traufband_kanten.karte): np.nanmedian(x, axis=-1) fuer einen TORCH-Tensor beliebigen Gleitkomma-Typs (auch float64), bleibt auf dem Geraet.
    Wie np.ma.median (numpy-Weg _nanmedian_small, Zeilen < 600): NaN ans Ende sortiert, ungerade Zahl -> mittlerer Wert, gerade -> (lo + hi) / 2 im Typ des
    Tensors, alle NaN -> NaN. Bitgleich belegt in tools/test_traufband_gpu.py (Zufall + echte Karten). Grenzfall: -0.0/+0.0 als Median kann das Vorzeichen
    der Null tauschen (Sortierung gleicher Werte), Zahlwert gleich."""
    import torch
    S = torch.sort(X, dim=-1).values                                   # NaN ans Ende (CUDA und CPU)
    n = (~torch.isnan(X)).sum(-1, keepdim=True); lo = ((n - 1).clamp(min=0) // 2); hi = (n // 2).clamp(max=X.shape[-1] - 1)
    m = ((S.gather(-1, lo) + S.gather(-1, hi)) / 2)[..., 0]
    return torch.where(n[..., 0] > 0, m, torch.full_like(m, float("nan")))


def nanmedian0(A):
    """np.nanmedian(A, axis=0), float32-Stapel auf der GPU (siehe Modul-Docstring)."""
    A = np.asarray(A)
    if A.dtype != np.float32 or A.ndim < 2 or A.size < GPU_MIN_ELEM or A.shape[0] < 1: return _cpu(A)
    T = _torch()
    if T is not None:
        try: return _gpu(T, A)
        except RuntimeError as ex: print(f"WARNUNG nanmedian_gpu: GPU gescheitert ({type(ex).__name__}: {str(ex)[:120]}) - ab jetzt numpy (gleiches Ergebnis, langsamer)", flush=True); _T[0] = False
    return _cpu(A)
