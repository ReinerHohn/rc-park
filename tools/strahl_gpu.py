#!/usr/bin/env python3
"""strahl_gpu.py - erster Treffer je Strahl auf der GPU (Triton, MIT-Lizenz, Teil von PyTorch), Ersatz fuer den Embree-Kern in fassade_ortho.erster_treffer
Verwandt: tools/nanmedian_gpu.py (GPU-Port im selben Lauf)
Vorlaeufer: Embree-Kern in tools/flaeche_ortho.py (Schalter RCPARK_ORTHO_STRAHLEN_GPU, Standard AUS)
(Laufzeit-Port 05.12.2026, LZ1: fenster_ortho_fein 'fotos' 77 s Embree auf der CPU, GPU 0 %).

Aufgabe: alle Strahlen eines Fotos haben EINEN Ursprung (Kamerazentrum) und Millionen Richtungen im Bildkegel; die Szene (Messkoerper + LoD2-Nachbarn im
Umkreis 120 m) hat einige tausend Dreiecke (Schwabentor 7483). Verfahren (alles auf der GPU):
  1. Richtungsraster: Strahlen als Bildebenen-Koordinaten (u, v) = (d.r, d.up) / (d.f) um die mittlere Blickrichtung f; G x G Kacheln ueber den Strahlbereich.
  2. Dreiecke relativ zum Ursprung, gegen die Naheebene geschnitten, auf die Bildebene projiziert -> Rechteck-Huelle -> Kachelliste (CSR). Hinter der Kamera / ausserhalb: weg.
  3. Strahlen nach Kachel sortiert (Nachbarn teilen Kacheln); Triton-Kern: je Strahl Moeller-Trumbore (doppelseitig, float32) NUR gegen die Dreiecke seiner Kachel, naechster Treffer.
Gleichheit zu Embree: gleiche Dreiecksnummer ausser bei Strahlen genau auf einer Dreieckskante und bei deckungsgleichen Dreiecken. fassade_ortho nutzt von der Nummer nur die
Ebene des Dreiecks (Entfernung = Ebenenabstand), die Sichtentscheidung ist bei Kanten-/Deckungstreffern darum gleich (Messung: tools/test_strahl_gpu.py).
Sonderfall: Strahlen ausserhalb des Kegels (d.f < 0,2, > 78 Grad) -> eine einzige Kachel mit allen Dreiecken (langsamer, gleiches Ergebnis).

    q = erster_treffer(ursprung (3,), richtung (n,3) float32 numpy ODER cuda-Tensor, dreiecke (T,3,3) float64 numpy) -> int32 cuda-Tensor (n,), -1 = kein Treffer
Aufruf als Programm: Selbsttest mit synthetischer Szene gegen trimesh (rc 0 = ok). Fehler (Speicher, Triton) wirft der Aufrufer weiter: fassade_ortho meldet LAUT und nimmt Embree."""
import os, sys
import numpy as np

_K = [None]
KACHELN = 64                                                  # G x G
MAX_PAARE = 6_000_000                                        # (Dreieck, Kachel)-Paare je Teilstueck beim Aufbau (Speicher: je ~ 12 Byte)


def _kern():
    if _K[0] is not None: return _K[0]
    import triton, triton.language as tl

    @triton.jit
    def _erster(D, TID, START, CNT, TRI, T, Q, N, EPS, BLOCK: tl.constexpr):
        # D (N,3) float32 nach Kachel sortiert, TID (N,) Kachelnummer, START/CNT (Kacheln) in TRI (CSR, int32), T (NT,9) float32 (v0, e1, e2 relativ zum Ursprung), Q (N,) int32
        i = tl.program_id(0) * BLOCK + tl.arange(0, BLOCK); m = i < N
        dx = tl.load(D + i * 3 + 0, mask=m, other=0.0); dy = tl.load(D + i * 3 + 1, mask=m, other=0.0); dz = tl.load(D + i * 3 + 2, mask=m, other=0.0)
        tid = tl.load(TID + i, mask=m, other=0); st = tl.load(START + tid, mask=m, other=0); cn = tl.load(CNT + tid, mask=m, other=0)
        mx = tl.max(cn, axis=0)
        best = tl.full((BLOCK,), 3.0e38, tl.float32); bi = tl.full((BLOCK,), -1, tl.int32)
        for j in range(0, mx):
            mj = m & (j < cn)
            k = tl.load(TRI + st + j, mask=mj, other=0)
            b = k * 9
            ax = tl.load(T + b + 0, mask=mj, other=0.0); ay = tl.load(T + b + 1, mask=mj, other=0.0); az = tl.load(T + b + 2, mask=mj, other=0.0)
            e1x = tl.load(T + b + 3, mask=mj, other=0.0); e1y = tl.load(T + b + 4, mask=mj, other=0.0); e1z = tl.load(T + b + 5, mask=mj, other=0.0)
            e2x = tl.load(T + b + 6, mask=mj, other=0.0); e2y = tl.load(T + b + 7, mask=mj, other=0.0); e2z = tl.load(T + b + 8, mask=mj, other=0.0)
            px = dy * e2z - dz * e2y; py = dz * e2x - dx * e2z; pz = dx * e2y - dy * e2x                     # p = d x e2 (Ursprung = 0, s = -v0)
            det = e1x * px + e1y * py + e1z * pz
            ok = tl.abs(det) > 1e-12
            inv = 1.0 / tl.where(ok, det, 1.0)
            sx = -ax; sy = -ay; sz = -az
            u = (sx * px + sy * py + sz * pz) * inv
            qx = sy * e1z - sz * e1y; qy = sz * e1x - sx * e1z; qz = sx * e1y - sy * e1x
            v = (dx * qx + dy * qy + dz * qz) * inv
            t = (e2x * qx + e2y * qy + e2z * qz) * inv
            hit = mj & ok & (u >= -EPS) & (v >= -EPS) & (u + v <= 1.0 + EPS) & (t > 0.0) & (t < best)
            best = tl.where(hit, t, best); bi = tl.where(hit, k, bi)
        tl.store(Q + i, bi, mask=m)

    _K[0] = (triton, _erster); return _K[0]


def _kacheln(T, d, tri_rel, G):
    """-> (tid (n,) int32, start (G*G,) int32, cnt (G*G,) int32, tri_liste int32). tri_rel (NT,3,3) float64 cuda relativ zum Ursprung, d (n,3) float32 cuda."""
    n = d.shape[0]; dev = d.device
    f = d.double().mean(0); f = f / f.norm()
    a = T.tensor([0.0, 0.0, 1.0] if abs(float(f[2])) < 0.9 else [1.0, 0.0, 0.0], dtype=T.float64, device=dev)
    r = T.linalg.cross(a, f); r = r / r.norm(); up = T.linalg.cross(f, r)
    dd = d.double(); z = dd @ f
    if float(z.min()) < 0.2: return None                                                                    # Strahl ausserhalb des Kegels: eine Kachel mit allen Dreiecken
    u = (dd @ r) / z; v = (dd @ up) / z; del dd
    lo_u, hi_u, lo_v, hi_v = float(u.min()), float(u.max()), float(v.min()), float(v.max())
    cu = max((hi_u - lo_u) / G, 1e-9); cv = max((hi_v - lo_v) / G, 1e-9)
    iu = T.clamp(((u - lo_u) / cu).long(), 0, G - 1); iv = T.clamp(((v - lo_v) / cv).long(), 0, G - 1); tid = (iv * G + iu).to(T.int32); del u, v, iu, iv
    # Dreiecke -> Huelle in (u, v); Naheebene zn gegen Punkte hinter der Kamera
    zn = 0.05; V = tri_rel; zt = V @ f; ut = (V @ r); vt = (V @ up)                                          # (NT,3)
    vor = zt > zn
    pu = ut / T.clamp(zt, min=zn); pv = vt / T.clamp(zt, min=zn)                                              # Eckpunkte vor der Naheebene
    BIG = 1e18
    umin = T.where(vor, pu, T.full_like(pu, BIG)).amin(1); umax = T.where(vor, pu, T.full_like(pu, -BIG)).amax(1)
    vmin = T.where(vor, pv, T.full_like(pv, BIG)).amin(1); vmax = T.where(vor, pv, T.full_like(pv, -BIG)).amax(1)
    for a_, b_ in ((0, 1), (1, 2), (2, 0)):                                                                   # Kanten, die die Naheebene schneiden: Schnittpunkt zaehlt mit
        kreuz = vor[:, a_] != vor[:, b_]; s = (zn - zt[:, a_]) / T.where(kreuz, zt[:, b_] - zt[:, a_], T.ones_like(zt[:, a_]))
        qu = (ut[:, a_] + s * (ut[:, b_] - ut[:, a_])) / zn; qv = (vt[:, a_] + s * (vt[:, b_] - vt[:, a_])) / zn
        umin = T.where(kreuz, T.minimum(umin, qu), umin); umax = T.where(kreuz, T.maximum(umax, qu), umax)
        vmin = T.where(kreuz, T.minimum(vmin, qv), vmin); vmax = T.where(kreuz, T.maximum(vmax, qv), vmax)
    gueltig = vor.any(1) & (umax >= lo_u) & (umin <= hi_u) & (vmax >= lo_v) & (vmin <= hi_v)
    nr = T.nonzero(gueltig)[:, 0]
    i0 = T.clamp(((umin[nr] - lo_u) / cu).floor().long(), 0, G - 1); i1 = T.clamp(((umax[nr] - lo_u) / cu).floor().long(), 0, G - 1)
    j0 = T.clamp(((vmin[nr] - lo_v) / cv).floor().long(), 0, G - 1); j1 = T.clamp(((vmax[nr] - lo_v) / cv).floor().long(), 0, G - 1)
    w = i1 - i0 + 1; h = j1 - j0 + 1; c = w * h
    kt, kk = [], []; s0 = 0; cs = T.cumsum(c, 0)
    while s0 < len(nr):                                                                                       # Teilstuecke, damit die Paarliste klein bleibt
        base = int(cs[s0 - 1]) if s0 else 0; s1 = int(T.searchsorted(cs, base + MAX_PAARE, right=True)); s1 = max(s1, s0 + 1); s1 = min(s1, len(nr))
        cc = c[s0:s1]; tot = int(cc.sum()); idx = T.repeat_interleave(T.arange(s0, s1, device=dev), cc)
        loc = T.arange(tot, device=dev) - T.repeat_interleave(T.cumsum(cc, 0) - cc, cc)
        ww = w[idx]; x = i0[idx] + loc % ww; y = j0[idx] + loc // ww
        kt.append((y * G + x).to(T.int32)); kk.append(nr[idx].to(T.int32)); s0 = s1; del idx, loc, ww, x, y
    kt = T.cat(kt) if kt else T.zeros(0, dtype=T.int32, device=dev); kk = T.cat(kk) if kk else T.zeros(0, dtype=T.int32, device=dev)
    o = T.argsort(kt.long()); kt = kt[o]; kk = kk[o].contiguous(); del o
    cnt = T.bincount(kt.long(), minlength=G * G).to(T.int32); start = (T.cumsum(cnt.long(), 0) - cnt.long()).to(T.int32)
    return tid, start, cnt, (kk if len(kk) else T.zeros(1, dtype=T.int32, device=dev))


def erster_treffer(ursprung, richtung, dreiecke, geraet="cuda", block=128, eps=1e-7, kacheln=KACHELN):
    import torch as T
    triton, kern = _kern()
    d = richtung if T.is_tensor(richtung) else T.from_numpy(np.ascontiguousarray(richtung, dtype=np.float32)).to(geraet)
    d = d.to(T.float32).contiguous(); n = d.shape[0]
    q = T.full((n,), -1, dtype=T.int32, device=geraet)
    if n == 0 or len(dreiecke) == 0: return q
    tri = np.asarray(dreiecke, np.float64) - np.asarray(ursprung, np.float64)[None, None, :]                  # Ursprung = Nullpunkt (float64 subtrahiert, dann float32)
    t9 = np.concatenate([tri[:, 0], tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]], 1).astype(np.float32)
    Tt = T.from_numpy(np.ascontiguousarray(t9)).to(geraet); trg = T.from_numpy(np.ascontiguousarray(tri)).to(geraet)
    kc = _kacheln(T, d, trg, kacheln)
    if kc is None:                                                                                            # eine Kachel, alle Dreiecke
        tid = T.zeros(n, dtype=T.int32, device=geraet); start = T.zeros(1, dtype=T.int32, device=geraet); cnt = T.full((1,), len(t9), dtype=T.int32, device=geraet); liste = T.arange(len(t9), dtype=T.int32, device=geraet)
    else: tid, start, cnt, liste = kc
    o = T.argsort(tid); ds = d[o].contiguous(); ts = tid[o].contiguous(); qs = T.empty(n, dtype=T.int32, device=geraet)
    kern[(triton.cdiv(n, block),)](ds, ts, start, cnt, liste, Tt, qs, n, eps, BLOCK=block)
    q[o] = qs
    return q


def beste_je_zelle(xs, gs, N, K, B, geraet="cuda", vor=None):
    """Je Zelle die besten K Proben - Laufzeit-Port 05.12.2026 (LZ1) von fassade_ortho.verschmelzen: dort `o_ = np.lexsort((-G, I))` (10 von 24 s je grosser Fassade).
    xs = Liste (je Foto) der Zellnummern (int32, je Foto AUFSTEIGEND), gs = Liste der Guete (float32), N = Zellen, K = beste, B = Proben je GPU-Block.
    Reihenfolge wie np.lexsort((-G, I)) auf der Verkettung der Fotos: Zelle aufsteigend, Guete absteigend, bei Gleichstand die frueher aufgenommene (stabile Sortierung).
    Rueckgabe (sel int64: Indizes in die Verkettung, in dieser Reihenfolge, nur die besten K je Zelle; cnt int32 (N,): Proben je Zelle). Zellbereiche statt Probenbloecke: je Foto ist
    ein Zellbereich ein zusammenhaengendes Stueck (aufsteigend) - so bleibt ein Block unter B Proben und die Reihenfolge der Fotos erhalten.
    GRENZFALL (bekannt, nicht getestet): +0,0 und -0,0 in G gelten bei np.lexsort als gleich (stabile Reihenfolge), hier als verschieden (-0,0 vor +0,0 nach der Ganzzahlkodierung); NaN in G
    sortiert anders. fassade_ortho-Guete ist ein Produkt aus Kosinus/Aufloesung >= 0, NaN wird vorher entfernt - bei Abweichung der Eingabe CPU-Weg (RCPARK_ORTHO_VERSCHMELZEN_GPU=0).
    vor(B) wird je Block gerufen (Test: Speichermangel vortaeuschen)."""
    import torch as T
    if any(len(q) > 1 and bool((q[1:] < q[:-1]).any()) for q in xs): raise ValueError("Zellnummern eines Fotos nicht aufsteigend")
    n_ph = [len(q) for q in xs]; off = np.r_[0, np.cumsum(n_ph)].astype(np.int64); cnt = np.zeros(N, np.int64)
    for q in xs: cnt += np.bincount(q, minlength=N)
    cs = np.cumsum(cnt); sels = []; c0 = 0
    while c0 < N:
        base = int(cs[c0 - 1]) if c0 else 0; c1 = int(np.searchsorted(cs, base + B, side="right")); c1 = min(max(c1, c0 + 1), N)
        if vor is not None: vor(B)
        lo = [int(np.searchsorted(q, c0)) for q in xs]; hi = [int(np.searchsorted(q, c1)) for q in xs]; m = sum(h - l for l, h in zip(lo, hi))
        if m:
            Ic = T.from_numpy(np.concatenate([q[l:h] for q, l, h in zip(xs, lo, hi)])).to(geraet).long(); Gc = T.from_numpy(np.concatenate([g[l:h] for g, l, h in zip(gs, lo, hi)])).to(geraet)
            pos = T.cat([T.arange(int(off[p]) + lo[p], int(off[p]) + hi[p], device=geraet) for p in range(len(xs)) if hi[p] > lo[p]])
            ng = (-Gc.to(T.float32)).contiguous().view(T.int32).long(); ng = T.where(ng < 0, ng ^ 0x7fffffff, ng)                     # float32 -> monoton geordnete ganze Zahl
            key = Ic * (1 << 32) + (ng + (1 << 31)); _, perm = T.sort(key, stable=True); Is_ = Ic[perm]
            neu = T.ones(m, dtype=T.bool, device=geraet); neu[1:] = Is_[1:] != Is_[:-1]; ar = T.arange(m, device=geraet); start = T.cummax(T.where(neu, ar, T.zeros_like(ar)), 0)[0]
            sels.append(pos[perm[(ar - start) < K]].cpu().numpy()); del Ic, Gc, pos, ng, key, perm, Is_, neu, ar, start
        c0 = c1
    return (np.concatenate(sels) if sels else np.zeros(0, np.int64)), cnt.astype(np.int32)


if __name__ == "__main__":
    import torch
    if not torch.cuda.is_available(): print("keine CUDA-Karte - Selbsttest uebersprungen"); sys.exit(0)
    r = np.random.default_rng(0); tri = r.normal(size=(300, 3, 3)) * 5 + np.array([0, 0, 20.0])
    d = r.normal(size=(200000, 3)) * np.array([0.3, 0.3, 1.0]); d /= np.linalg.norm(d, axis=1)[:, None]
    q = erster_treffer(np.zeros(3), d.astype(np.float32), tri).cpu().numpy()
    import trimesh
    m = trimesh.Trimesh(tri.reshape(-1, 3), np.arange(900).reshape(-1, 3), process=False)
    ti, ri = trimesh.ray.ray_triangle.RayMeshIntersector(m).intersects_id(np.zeros((len(d), 3)), d, multiple_hits=False, return_locations=False)
    ref = np.full(len(d), -1); ref[ri] = ti
    print("Treffer GPU", int((q >= 0).sum()), "Referenz", int((ref >= 0).sum()), "gleiche Nummer", float((q == ref).mean()))
    sys.exit(0 if (q == ref).mean() > 0.999 else 1)
