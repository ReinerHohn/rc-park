#!/usr/bin/env python3
"""kante_gpu.py - GPU-Kern (torch/CUDA) fuer die Profile von tools/kante_signiert.py (03.12.2026, Hausregel "alles, was auf die GPU kann").

Anlass: GPU-Wache 03.12. 18:24 (rcpark-verk-schleife rechnet auf 7 CPU-Kernen ohne GPU, Last 124/28). Profil Synthetik-Schleife nach Ausschnitt in
rand_punkte und GPU-Render: profil_versatz (Abtastung entlang der Normalen, Gradient, Median, Linienregel) ist der groesste Rest.
Hier nur die Arbeit auf (Randpunkte x Profilstellen); die Auswertung je Punkt (Unterpixel, ok-Regeln) bleibt EINE Implementierung in kante_signiert.

BITGLEICH (Beleg tools/test_kante_gpu.py):
  remap INTER_LINEAR float32 = cv2 5.0 (neue Warp-Kerne, KEINE 1/32-px-Tabelle mehr): lerp mit FMA a0 = fma(ax, p01 - p00, p00), a1 analog,
  Wert = fma(ay, a1 - a0, a0); FMA als float64-Produkt + Summe, einmal auf float32 gerundet; BORDER_CONSTANT nan = irgendein Nachbar ausserhalb -> nan;
  BORDER_REPLICATE = Nachbarindex geklemmt; INTER_NEAREST = rint (halbe gerade). np.gradient(P, 0,25) = Differenz x 2 bzw. x 4 (Zweierpotenz, exakt).
  Median wie numpy (Mittel der zwei mittleren, nan ausgelassen), argmax = erster Maximalwert.
Schalter: RCPARK_GPU_MESSUNG=an|aus (kante_signiert.GPU_MESSUNG); ohne torch/CUDA -> CPU-Weg (None).
Verwandt: tools/kante_signiert.py (CPU-Weg, Auswertung je Punkt), tools/teil_fotoform.py (Aufrufer echt), tests/synth_szene.py (Synthetik, nutzt skalar),
tools/render_kern.py (GPU-Raster der Kette, bitgleich-Vorbild). Test: tools/test_kante_gpu.py."""
import numpy as np

_DEV = []


def geraet():
    """torch.device('cuda') oder None (kein torch, keine CUDA)."""
    if not _DEV:
        import os
        os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")   # VRAM-Spitze Schleife 1178 -> 778 MiB (wirkt nur vor dem ersten torch-Import)
        try:
            import torch
            _DEV.append(torch.device("cuda") if torch.cuda.is_available() else None)
        except ImportError:
            _DEV.append(None)
    return _DEV[0]


WEICHE_PAUSE = 5.0   # s: nach "GPU belegt" fruehestens so spaet neu fragen (nvidia-smi ~50 ms je Frage)
_WEICHE = {}


def geraet_flexibel(name, schalter=None):
    """07.12.2026 WEICHE (Hausregel: was auf GPU und CPU gleich gut geht, wird FLEXIBEL - "GPU frei -> GPU, sonst sofort CPU" statt auf einen Platz warten).
    Fuer alle GPU-Kerne mit bitgleichem CPU-Gegenstueck. -> torch.device('cuda') oder None (= CPU-Weg nehmen).
    Schalter: `schalter` (eigene Umgebungsvariable des Kerns) vor RCPARK_GPU_WEICHE (Vorgabe auto):
      gpu|an = erzwungen GPU (wenn CUDA da, ohne Platzfrage), cpu|aus = erzwungen CPU, auto = gpu_slot.versuchen(name) (Platz frei UND VRAM >= Grenze).
    Ein gewaehrter Platz gilt bis Prozessende (gpu_slot); eine Absage wird WEICHE_PAUSE s gemerkt (keine nvidia-smi-Frage je Aufruf). Test tools/test_gpu_weiche.py."""
    import os, time
    modus = ((os.environ.get(schalter) if schalter else None) or os.environ.get("RCPARK_GPU_WEICHE") or "auto").strip().lower()
    if modus in ("cpu", "aus", "0"): return None
    dev = geraet()
    if dev is None or modus in ("gpu", "an", "1"): return dev
    if os.environ.get("RCPARK_GPU_SLOT"): return dev                                   # Prozess haelt schon einen Platz (belegen/versuchen)
    t = _WEICHE.get("nein")
    if t is not None and time.time() - t < WEICHE_PAUSE: return None
    import gpu_slot
    if gpu_slot.versuchen(name): _WEICHE.pop("nein", None); return dev
    if t is None: print(f"[gpu_weiche] {name}: GPU belegt -> CPU-Weg (gleiches Ergebnis)", flush=True)
    _WEICHE["nein"] = time.time(); return None


class Kontext:
    """Je messen() einmal auf die GPU: geglaettetes Foto (cv2.GaussianBlur sigma 0,8 auf der CPU, wie bisher), Modelltiefe (inf -> 1e4) und Teilmaske
    (fuer modell_sprung), beides erst bei Bedarf."""

    def __init__(self, gray, modell_d, teil_fin, dev):
        import cv2
        self.dev = dev; self._md, self._fin = modell_d, teil_fin; self._k = None
        self.g = _t(cv2.GaussianBlur(gray.astype(np.float32), (0, 0), 0.8), dev)

    def karten(self):
        if self._k is None:
            self._k = (_t(np.where(np.isfinite(self._md), self._md, 1e4).astype(np.float32), self.dev), _t(self._fin.astype(np.float32), self.dev))
        return self._k


_SKALAR = {}


def skalar(v, dtype, dev):
    """0-dim-Tensor auf dem Geraet (zwischengespeichert: torch.tensor(..., device=cuda) kopiert jedes Mal einzeln und wartet)."""
    k = (float(v), dtype, str(dev))
    if k not in _SKALAR:
        import torch
        _SKALAR[k] = torch.tensor(float(v), dtype=dtype, device=dev)
    return _SKALAR[k]


def _fma(a, b, c):
    return (a.double() * b.double() + c.double()).float()


def remap_lin(img, mx, my, rand="nan"):
    """cv2.remap(img, mx, my, INTER_LINEAR, BORDER_CONSTANT nan | BORDER_REPLICATE) bitgleich (cv2 5.0), img (H, W) float32, mx/my float32."""
    import torch
    H, W = img.shape; x0 = torch.floor(mx); y0 = torch.floor(my); ax = mx - x0; ay = my - y0
    sx, sy = x0.long(), y0.long(); fl = img.reshape(-1)
    if rand == "replicate":
        cx0, cx1 = sx.clamp(0, W - 1), (sx + 1).clamp(0, W - 1); cy0, cy1 = sy.clamp(0, H - 1), (sy + 1).clamp(0, H - 1)
        p00, p01, p10, p11 = fl[cy0 * W + cx0], fl[cy0 * W + cx1], fl[cy1 * W + cx0], fl[cy1 * W + cx1]
        a0 = _fma(ax, p01 - p00, p00); a1 = _fma(ax, p11 - p10, p10); return _fma(ay, a1 - a0, a0)
    drin = (sx >= 0) & (sx + 1 < W) & (sy >= 0) & (sy + 1 < H)
    cx0, cy0 = sx.clamp(0, W - 2), sy.clamp(0, H - 2); i0 = cy0 * W + cx0
    p00, p01, p10, p11 = fl[i0], fl[i0 + 1], fl[i0 + W], fl[i0 + W + 1]
    a0 = _fma(ax, p01 - p00, p00); a1 = _fma(ax, p11 - p10, p10); v = _fma(ay, a1 - a0, a0)
    return torch.where(drin, v, torch.full_like(v, float("nan")))


def remap_nah(img, mx, my):
    """cv2.remap INTER_NEAREST, BORDER_CONSTANT 0 (rint = halbe gerade)."""
    import torch
    H, W = img.shape; sx, sy = torch.round(mx).long(), torch.round(my).long()
    drin = (sx >= 0) & (sx < W) & (sy >= 0) & (sy < H)
    v = img.reshape(-1)[sy.clamp(0, H - 1) * W + sx.clamp(0, W - 1)]
    return torch.where(drin, v, torch.zeros_like(v))


def median_zeilen(X):
    """np.median / np.nanmedian je Zeile (axis=1), float32: Mittel der beiden mittleren Werte, nan ausgelassen; Zeile ganz nan -> nan."""
    import torch
    S, _ = torch.sort(X, dim=1)                                   # nan ans Ende
    cnt = (~torch.isnan(X)).sum(1); lo = ((cnt - 1).clamp(min=0) // 2); hi = (cnt // 2).clamp(max=X.shape[1] - 1)
    a = S.gather(1, lo[:, None])[:, 0]; b = S.gather(1, hi[:, None])[:, 0]
    m = (a + b) / 2
    return torch.where(cnt > 0, m, torch.full_like(m, float("nan")))


def gradient_zeilen(P, schritt):
    """np.gradient(P, schritt, axis=1) fuer float32 (Randordnung 1)."""
    import torch
    G = torch.empty_like(P)
    # numpy: float32-Differenz / float64-Abstand (np.float64, nicht 'schwach') -> float64, dann float32; Divisor als Geraete-Tensor (torch rechnet
    # Tensor / Python-Zahl als Multiplikation mit dem Kehrwert)
    h2, h1 = (skalar(v, torch.float64, P.device) for v in (2.0 * schritt, float(schritt)))
    G[:, 1:-1] = ((P[:, 2:] - P[:, :-2]).double() / h2).float()
    G[:, 0] = ((P[:, 1] - P[:, 0]).double() / h1).float(); G[:, -1] = ((P[:, -1] - P[:, -2]).double() / h1).float()
    return G


def _t(a, dev, dt=None):
    import torch
    return torch.as_tensor(np.ascontiguousarray(a), device=dev) if dt is None else torch.as_tensor(np.ascontiguousarray(a), device=dev, dtype=dt)


def koordinaten(dev, ys, xs, ny, nx, tt):
    """mx = (xs[:, None] + nx[:, None] * tt).astype(float32) mit numpys Typregeln (nx float32 aus rand_punkte: Produkt in float32, Summe mit int64 in
    float64) - torch wuerde int64 + float32 in float32 rechnen."""
    import torch
    out = []
    for p, n in ((xs, nx), (ys, ny)):
        p, n = np.asarray(p), np.asarray(n)
        pt = np.result_type(n.dtype, np.float32); st = np.result_type(p.dtype, pt)          # numpy: Produkt-Typ, Summen-Typ
        prod = _t(n, dev)[:, None] * (tt.float() if pt == np.float32 else tt.double())
        if prod.dtype != (torch.float32 if pt == np.float32 else torch.float64): raise TypeError(f"koordinaten: Typ {n.dtype} nicht unterstuetzt")
        p_t = _t(p, dev)[:, None]
        out.append(((p_t.double() + prod.double()) if st == np.float64 else (p_t.float() + prod.float())).float())
    return out


def abtasten(kx, ys, xs, ny, nx, t, img=None, rand="nan"):
    """Profilkoordinaten wie kante_signiert (tt = t + off, mx = (xs + nx tt) float64 -> float32) und Abtastung. -> (P, tt) auf der GPU."""
    import torch
    dev = kx.dev
    off = _t(0.5 * np.maximum(np.abs(nx), np.abs(ny)).astype(np.float32), dev)
    tt = _t(t, dev)[None, :] + off[:, None]
    mx, my = koordinaten(dev, ys, xs, ny, nx, tt)
    return remap_lin(kx.g if img is None else img, mx, my, rand), tt


def gueltig(t_t, grenze, dev):
    if grenze is None: return None
    gi, ga = (_t(np.asarray(g, np.float32), dev)[:, None] for g in grenze)
    return (t_t[None, :] >= -gi) & (t_t[None, :] <= ga)


def linie_regel(D, Gs, schritt, peak_k, lin_px):
    """Linienregel von kante_signiert.profil_versatz (eindeutig) auf der GPU -> Dk."""
    import torch
    Gs = torch.where(torch.isfinite(Gs), Gs, torch.zeros_like(Gs)); sg = torch.sign(Gs)
    lok = (D >= torch.roll(D, 1, 1)) & (D >= torch.roll(D, -1, 1)) & (D > 0); lok[:, 0] = False; lok[:, -1] = False
    linie = torch.zeros_like(lok); pD = peak_k * D
    for s in range(1, max(1, int(round(lin_px / schritt))) + 1):
        if s >= lok.shape[1]: break
        p = lok[:, s:] & lok[:, :-s] & (sg[:, s:] == -sg[:, :-s])
        linie[:, :-s] |= p & (pD[:, s:] >= D[:, :-s]); linie[:, s:] |= p & (pD[:, :-s] >= D[:, s:])
    return torch.where(lok & ~linie, D, torch.zeros_like(D))


def profil_kern(kx, ys, xs, ny, nx, t, schritt, peak_k, grenze=None, eindeutig=None, vorz=None, signiert=False):
    """Profil-Kern von profil_versatz (signiert=False) bzw. profil_signiert (True) -> dict numpy je Punkt:
    k, pk, a, b, c (Nachbarn um kk), med, fin (Profil endlich), V_km1/V_kp1 (Gueltigkeit um k) bzw. None, vz (Vorzeichen bei k, nur signiert)."""
    import torch
    dev = kx.dev; n = len(ys); L = len(t)
    P, _ = abtasten(kx, ys, xs, ny, nx, t)
    t_t = _t(t, dev); V = gueltig(t_t, grenze, dev)
    Gs = gradient_zeilen(P, schritt)
    if not signiert:
        D = torch.abs(Gs); D = torch.where(torch.isfinite(D), D, torch.zeros_like(D))
        if V is not None:
            med = median_zeilen(torch.where(V, D, torch.full_like(D, float("nan")))); D = torch.where(V, D, torch.zeros_like(D))
        else:
            med = median_zeilen(D)
        Dk = linie_regel(D, Gs, schritt, peak_k, float(eindeutig)) if eindeutig else D
        fin = torch.isfinite(P).all(1)
    else:
        fin = torch.isfinite(Gs).all(1); G = torch.where(torch.isfinite(Gs), Gs, torch.zeros_like(Gs)); A = torch.abs(G)
        med = median_zeilen(A) if V is None else median_zeilen(torch.where(V, A, torch.full_like(A, float("nan"))))
        if V is not None: A = torch.where(V, A, torch.zeros_like(A))
        if vorz is not None:
            v = _t(np.asarray(vorz, float), dev)[:, None]; A = torch.where((v == 0) | (torch.sign(G).double() == v), A, torch.zeros_like(A))
        D = Dk = A
    k = torch.argmax(Dk, dim=1); ar = torch.arange(n, device=dev); pk = Dk[ar, k]
    kk = k.clamp(1, L - 2)
    out = dict(k=k, pk=pk, a=D[ar, kk - 1], b=D[ar, kk], c=D[ar, kk + 1], med=med, fin=fin)
    if V is not None: out.update(V_km1=V[ar, (k - 1).clamp(0, L - 1)], V_kp1=V[ar, (k + 1).clamp(0, L - 1)])
    if signiert: out["vz"] = torch.sign(G[ar, k])
    return {key: v.cpu().numpy() for key, v in out.items()}


def modell_sprung_kern(dev, modell_d, teil_fin, ys, xs, ny, nx, tt, m_px, schritt, knick_rel, w_dil, karten=None):
    """kante_signiert.modell_sprung auf der GPU -> S (n, L) bool-Tensor (ohne Dilatation, w_dil > 0: Max-Filter (1, 2 w + 1) wie cv2.dilate).
    karten = (md_t, fin_t) schon hochgeladen (je messen einmal)."""
    import torch
    md_t, fin_t = karten if karten is not None else (
        _t(np.where(np.isfinite(modell_d), modell_d, 1e4).astype(np.float32), dev), _t(teil_fin.astype(np.float32), dev))
    tt_t = tt if torch.is_tensor(tt) else _t(np.asarray(tt, np.float32), dev)
    mx, my = koordinaten(dev, ys, xs, ny, nx, tt_t)
    Z = remap_lin(md_t, mx, my, "replicate"); F = remap_nah(fin_t, mx, my)
    k = max(1, int(round(1.0 / schritt))); n, L = Z.shape; S = torch.zeros((n, L), dtype=torch.bool, device=dev)
    if L > 2 * k:
        d1 = Z[:, k:] - Z[:, :-k]; d2 = torch.abs(d1[:, k:] - d1[:, :-k])
        S[:, k: k + d2.shape[1]] |= d2 > knick_rel * m_px
    S[:, 1:] |= F[:, 1:] != F[:, :-1]
    if w_dil: S = max_zeilen(S, w_dil)
    return S


def max_zeilen(S, w):
    """cv2.dilate(S, ones((1, 2 w + 1))) > 0 fuer bool (Rand zaehlt nicht)."""
    import torch
    x = S.float()[:, None, :]
    return torch.nn.functional.max_pool1d(x, 2 * w + 1, stride=1, padding=w)[:, 0, :] > 0


def streifen_kern(kx, ys, xs, ny, nx, t, schritt, peak_k, grad_min, min_abst, sprung=None, erw=None):
    """Vektorisierter Weg von kante_signiert.streifen_verdacht -> bool je Punkt (numpy). sprung = (m_px, knick_rel, w_dil) oder None (ohne Modell).
    erw = (Ep bool (n, L) numpy, w_dil) erwartete Kanten im Profil (kante_signiert.erw_erklaert, 03.12.2026 Bauart-Kanten) oder None."""
    import torch
    dev = kx.dev; P, tt = abtasten(kx, ys, xs, ny, nx, t); L = P.shape[1]
    G = gradient_zeilen(P, schritt); G = torch.where(torch.isfinite(G), G, torch.zeros_like(G)); A = torch.abs(G); med = median_zeilen(A)
    f32 = lambda v: skalar(v, torch.float32, dev)
    thr = torch.maximum(f32(grad_min), peak_k * torch.maximum(med, f32(1e-6)))
    lok = (A >= torch.roll(A, 1, 1)) & (A >= torch.roll(A, -1, 1)) & (A > thr[:, None]); lok[:, 0] = False; lok[:, -1] = False
    haupt = torch.argmax(torch.where(lok, A, torch.full_like(A, -1.0)), dim=1)
    if sprung is not None:
        m_px, knick_rel, w_dil = sprung
        erkl = modell_sprung_kern(dev, None, None, ys, xs, ny, nx, tt, m_px, schritt, knick_rel, w_dil, karten=kx.karten())
    else:
        erkl = None
    if erw is not None:
        ee = erw_erklaert_t(_t(np.asarray(erw[0], bool), dev), haupt, erw[1])
        erkl = ee if erkl is None else (erkl | ee)
    sel = lok if erkl is None else lok & (~erkl | (torch.arange(L, device=dev)[None, :] == haupt[:, None]))
    pos, neg = sel & (G > 0), sel & (G < 0); tz = _t(t, dev)[None, :].expand_as(G)
    ninf, pinf = torch.full_like(G, float("-inf")), torch.full_like(G, float("inf"))
    maxp, minp = torch.where(pos, tz, ninf).max(1).values, torch.where(pos, tz, pinf).min(1).values
    maxn, minn = torch.where(neg, tz, ninf).max(1).values, torch.where(neg, tz, pinf).min(1).values
    beide = pos.any(1) & neg.any(1)
    return (beide & (((maxp - minn) >= min_abst) | ((maxn - minp) >= min_abst))).cpu().numpy()


def erw_erklaert_t(Ep, haupt, w_dil):
    """kante_signiert.erw_erklaert auf der GPU (Ganzzahl/bool, bitgleich): erwartetes Kantenmuster absolut und an der Hauptkante verankert, Max-Filter w_dil."""
    import torch
    n, L = Ep.shape; dev = Ep.device; idx = torch.arange(L, device=dev)
    if not n: return torch.zeros((0, L), dtype=torch.bool, device=dev)
    dist = torch.where(Ep, (idx[None, :] - haupt[:, None]).abs(), torch.full_like(Ep, L + 1, dtype=torch.long))
    e = torch.argmin(dist, dim=1); has = Ep.any(1)
    src = idx[None, :] - (haupt - e)[:, None]; ok = (src >= 0) & (src < L) & has[:, None]
    Es = ok & Ep.gather(1, src.clamp(0, L - 1))
    E = Ep | Es
    return max_zeilen(E, w_dil) if w_dil else E


def erw_kern(kx, karte, ys, xs, ny, nx, tt):
    """kante_signiert.erw_abtasten auf der GPU: id-Karte + 1 (float32, exakt bis 2^24) INTER_NEAREST, Rand 0 -> int32 (n, L) numpy (-1 = keine).
    Karte je Kontext einmal hochgeladen."""
    import torch
    dev = kx.dev
    if getattr(kx, "_erw", None) is None or kx._erw[0] is not karte: kx._erw = (karte, _t((np.asarray(karte) + 1).astype(np.float32), dev))
    mx, my = koordinaten(dev, ys, xs, ny, nx, _t(np.ascontiguousarray(tt, np.float32), dev))
    return (remap_nah(kx._erw[1], mx, my).cpu().numpy().astype(np.int32) - 1)


def saum_kern(kx, teil_vis, ys, xs, ny, nx, tt):
    """Abtastung von kante_signiert.saum auf der GPU (03.12.2026): Teilsicht (INTER_NEAREST, Rand 0) und Modelltiefe (INTER_NEAREST, inf -> 1e4,
    Rand nan) an xs + nx tt / ys + ny tt (tt float32, nach innen negativ). Sichtkarte je Kontext einmal hochgeladen. -> (V bool, Z float32) numpy."""
    import torch
    dev = kx.dev
    if getattr(kx, "_vis", None) is None or kx._vis[0] is not teil_vis: kx._vis = (teil_vis, _t(np.asarray(teil_vis, np.float32), dev))
    md_t, _ = kx.karten(); tt_t = _t(np.asarray(tt, np.float32), dev)[None, :].expand(len(ys), -1)
    mx, my = koordinaten(dev, ys, xs, ny, nx, tt_t)
    V = remap_nah(kx._vis[1], mx, my) > 0
    H, W = md_t.shape; sx, sy = torch.round(mx).long(), torch.round(my).long()
    drin = (sx >= 0) & (sx < W) & (sy >= 0) & (sy < H)
    Z = torch.where(drin, remap_nah(md_t, mx, my), torch.full_like(mx, float("nan")))
    return V.cpu().numpy(), Z.cpu().numpy()


def grenzen_kern(kx, ys, xs, ny, nx, t, m_px, schritt, knick_rel, e):
    """Indexteil von kante_signiert.modell_grenzen -> (j_innen, hat_innen, j_aussen, hat_aussen) numpy (Auswertung in kante_signiert)."""
    import torch
    dev = kx.dev
    off = _t(0.5 * np.maximum(np.abs(nx), np.abs(ny)).astype(np.float32), dev); tt = _t(t, dev)[None, :] + off[:, None]
    S = modell_sprung_kern(dev, None, None, ys, xs, ny, nx, tt, m_px, schritt, knick_rel, 0, karten=kx.karten())
    S = max_zeilen(S, max(1, int(round(1.0 / schritt))))
    c = int(np.argmin(np.abs(t)))

    def naechste(R):
        R = R.clone(); R[:, :e + 1] = True; nR = ~R
        f = torch.where(nR.any(1), torch.argmax(nR.to(torch.uint8), dim=1), torch.full((R.shape[0],), R.shape[1], device=dev, dtype=torch.long))
        andere = R & (torch.arange(R.shape[1], device=dev)[None, :] >= f[:, None])
        return torch.argmax(andere.to(torch.uint8), dim=1).cpu().numpy(), andere.any(1).cpu().numpy()
    ji, hi = naechste(torch.flip(S[:, :c + 1], [1])); ja, ha = naechste(S[:, c:])
    return ji, hi, ja, ha


def rand_masken_kern(dev, teil_fin, teil_vis, teil_d, modell_d, tiefe_abs, tiefe_rel, innen, knick):
    """07.12.2026 (Zweig gpu-hebel-1207, Profil endmodell_tor auf Stand 20261207_103053: kante_signiert._rand_punkte_karte 115 s von 914 s, 496 Aufrufe,
    Ausschnitte bis ~10^7 px bei Wandzonen ueber die ganze Fassadenbreite): die 4-Nachbar-Schleife von _rand_punkte_karte (rand, rin, rk, VY, VX) auf der GPU.
    Nur elementweise float64-Rechnung (+, -, *, Vergleich, where) in DERSELBEN Reihenfolge wie numpy = IEEE-exakt -> BITGLEICH (Beleg tools/test_rand_gpu.py).
    Gauss/Sobel/nonzero danach bleiben in kante_signiert (CPU). -> (rand, rin, rk bool, VY, VX float32) numpy, rin noch NICHT um rand bereinigt."""
    import torch
    inf = float("inf")
    fin = torch.as_tensor(np.ascontiguousarray(teil_fin), device=dev).bool(); vis = torch.as_tensor(np.ascontiguousarray(teil_vis), device=dev).bool()
    md = torch.as_tensor(np.ascontiguousarray(modell_d), device=dev).double(); td = torch.as_tensor(np.ascontiguousarray(teil_d), device=dev).double()
    md = torch.where(torch.isfinite(md), md, torch.full_like(md, inf)); td = torch.where(torch.isfinite(td), td, torch.full_like(td, inf))
    H, W = fin.shape
    rand = torch.zeros((H, W), dtype=torch.bool, device=dev); rin = torch.zeros_like(rand); rk = torch.zeros_like(rand)
    VY = torch.zeros((H, W), dtype=torch.float32, device=dev); VX = torch.zeros_like(VY)
    tdp = torch.nn.functional.pad(td[None, None], (1, 1, 1, 1), value=inf)[0, 0]
    mdp = torch.nn.functional.pad(md[None, None], (2, 2, 2, 2), value=inf)[0, 0] if knick else None
    null = torch.zeros((), dtype=torch.float64, device=dev)
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        ys0, ys1 = max(0, -dy), H - max(0, dy); xs0, xs1 = max(0, -dx), W - max(0, dx)
        p = (slice(ys0, ys1), slice(xs0, xs1)); q = (slice(ys0 + dy, ys1 + dy), slice(xs0 + dx, xs1 + dx))
        dp = td[p]; dq = md[q]
        do = tdp[1 - dy + ys0: 1 - dy + ys1, 1 - dx + xs0: 1 - dx + xs1]
        fp = torch.isfinite(dp)
        bezug = dp + torch.clamp_min(torch.where(torch.isfinite(do) & fp, dp - do, null), 0.0)
        tol = torch.clamp_min(tiefe_rel * torch.where(fp, dp, null), tiefe_abs)
        fq = torch.isfinite(dq)
        hinten = ~fq | (dq > bezug + tol)
        rand[p] |= vis[p] & ~fin[q] & hinten
        if knick:
            q2 = mdp[2 + 2 * dy + ys0: 2 + 2 * dy + ys1, 2 + 2 * dx + xs0: 2 + 2 * dx + xs1]
            steig_q = torch.where(torch.isfinite(q2) & fq, torch.abs(q2 - dq), null)
            rk[p] |= vis[p] & ~vis[q] & fq & ~hinten & (dq >= dp - tol - steig_q)
        if innen:
            st = vis[p] & fin[q] & fq & hinten; rin[p] |= st
            if dy: VY[p] += st.float() * dy
            if dx: VX[p] += st.float() * dx
    return rand.cpu().numpy(), rin.cpu().numpy(), rk.cpu().numpy(), VY.cpu().numpy(), VX.cpu().numpy()
