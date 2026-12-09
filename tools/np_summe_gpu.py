#!/usr/bin/env python3
"""np_summe_gpu.py - numpy-GENAUE float32-Summe/-Mittel auf der GPU (torch), zeilenweise fuer einen Stapel (S, n). 09.12.2026 (Befund WER146).

Warum: GPU-Ports scheiterten bisher an "Mittel nur bis Rundung gleich" (foto_diff._versatz_gpu, stein_putz_karte, ...): numpy summiert ein
zusammenhaengendes float32-Feld PAARWEISE im float32-Akkumulator (numpy pairwise_sum: n < 8 der Reihe nach; n <= 128 acht Teilsummen mit
Schritt 8, dann ((r0+r1)+(r2+r3))+((r4+r5)+(r6+r7)), Rest der Reihe nach; sonst Teilung bei n2 = n//2 - (n//2 % 8)) und teilt das Mittel als
float32(float64(summe) / n). torch.sum/mean nehmen eine andere Reihenfolge -> 1-ulp-Abweichungen -> andere argmin-Entscheidungen.
Hier wird GENAU diese Reihenfolge nachgebildet - vektorisiert ueber alle Zeilen, Blaetter gleicher Laenge gemeinsam, Baum je Hoehe gemeinsam
(~30-60 Kernelstarts je Aufruf unabhaengig von S). Gemessen bitgleich zu numpy 2.5 (n 1..20000, tools/test_np_summe_gpu.py).
Grenze: gilt nur fuer zusammenhaengende float32-Zeilen ohne Pufferung (np.mean eines 1-D-Ergebnisses einer Fancy-Index-Abfrage); andere numpy-Versionen
pruefen (der Test vergleicht gegen das installierte numpy).
Verwandt: tools/foto_diff.py (versatz_schaetzen, Kosten je Verschiebung), tools/kante_gpu.py (geraet_flexibel = WEICHE)."""
import functools


@functools.lru_cache(maxsize=256)
def _plan(n):
    """Baum der numpy-Paarsumme fuer Laenge n -> (blaetter {L: [start,...]}, blatt_knoten {L: [knoten,...]}, ebenen [(knoten, links, rechts), ...], wurzel, anzahl)."""
    blaetter, bk, inner = {}, {}, []                                                  # inner: (hoehe, knoten, links, rechts)
    zaehler = [0]

    def rek(a, m):
        if m <= 128:
            k = zaehler[0]; zaehler[0] += 1; blaetter.setdefault(m, []).append(a); bk.setdefault(m, []).append(k); return k, 0
        m2 = m // 2; m2 -= m2 % 8
        l, hl = rek(a, m2); r, hr = rek(a + m2, m - m2)
        k = zaehler[0]; zaehler[0] += 1; h = max(hl, hr) + 1; inner.append((h, k, l, r)); return k, h
    wurzel, hmax = rek(0, n)
    ebenen = [tuple(zip(*[(k, l, r) for h_, k, l, r in inner if h_ == h])) for h in range(1, hmax + 1)]
    return blaetter, bk, ebenen, wurzel, zaehler[0]


def summe_wie_numpy(X):
    """X: torch float32 (S, n), Zeilen zusammenhaengend gedacht -> (S,) float32 = np.sum(zeile) bitgleich (numpy pairwise_sum)."""
    import torch
    S, n = X.shape
    if n < 8:                                                                          # numpy: res = 0.; res += a[i] der Reihe nach
        r = torch.zeros(S, dtype=X.dtype, device=X.device)
        for i in range(n): r = r + X[:, i]
        return r
    blaetter, bk, ebenen, wurzel, anz = _plan(n)
    V = torch.empty((S, anz), dtype=X.dtype, device=X.device)
    for L, starts in blaetter.items():
        st = torch.as_tensor(starts, device=X.device)
        B = X[:, st[:, None] + torch.arange(L, device=X.device)[None, :]]             # (S, k, L)
        m = L - L % 8; r = B[:, :, 0:8]
        for j in range(8, m, 8): r = r + B[:, :, j:j + 8]
        res = ((r[..., 0] + r[..., 1]) + (r[..., 2] + r[..., 3])) + ((r[..., 4] + r[..., 5]) + (r[..., 6] + r[..., 7]))
        for i in range(m, L): res = res + B[:, :, i]
        V[:, torch.as_tensor(bk[L], device=X.device)] = res
    for k, l, r in ebenen:
        V[:, torch.as_tensor(k, device=X.device)] = V[:, torch.as_tensor(l, device=X.device)] + V[:, torch.as_tensor(r, device=X.device)]
    return V[:, wurzel]


def mittel_wie_numpy(X):
    """X: torch float32 (S, n) -> numpy float32 (S,) = np.mean(zeile) bitgleich: float32(float64(Paarsumme) / n)."""
    import numpy as np
    s = summe_wie_numpy(X).cpu().numpy()
    return (s.astype(np.float64) / np.int64(X.shape[1])).astype(np.float32)
