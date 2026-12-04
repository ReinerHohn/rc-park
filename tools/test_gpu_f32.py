#!/usr/bin/env python3
"""test_gpu_f32.py - float32 statt float64 auf der GPU (04.12.2026, tools/gpu_f32.py): Ergebnis float32-Weg vs alter float64-Weg in Toleranz, Schalter wirkt.
Synthetisch, < 10 s. Echte Belege (Schwabentor) im Logbuch modelle/LOGBUCH_KETTE_LAUFZEIT_2026-11-29.md (04.12.).
  1. render_kern._raster_f32 vs _raster_schnell (Netz mit Gitter, deckungsgleichen Doppelflaechen, Splittern, Ecken genau auf Pixelmitten, grossen
     Bildkoordinaten): Pixelmenge GLEICH, Tiefe ungleich <= 0,01 % der Pixel (rel <= 1e-6), fid ungleich <= 0,01 %, pos <= 1 um (float64 elementweise, nur Rundung der float32-Rueckgabe).
     ROTE PROBE A: ohne float64-Nachrechnung (Schranke < 0) verliert der float32-Innentest Randpixel (Ecken auf Pixelmitten) -> Pixelmenge ungleich.
     ROTE PROBE B: die alte naive float32-Fassung (RCPARK_RASTER_F32=1, absolute Koordinaten) wird als ungleich erkannt.
  2. Schalter: RCPARK_GPU_F32=0 bzw. RCPARK_GPU_F32_RENDER_KERN=0 -> alter Weg BITGLEICH zu _raster_schnell; gpu_f32.modus f32/f64e/f64.
  3. foto_diff._nanmedian(f64=True): float32 sortiert, Mittelwerte float64 -> BITGLEICH zum alten Weg (ungerade/gerade/nan).
  4. foto_diff._versatz_gpu float32-Karten + float64-Mittel == alter float64-Weg (gleiche Zahlen).
  5. gpu_f32.kamera_xyz64 (GEMM-frei) == P @ R.T + t bis 1e-12; kamera_xyz (float32 relativ zur Kamera) <= 3e-7 x Abstand.
  6. oeffnungen_wandbild.kurve_gpu float32-Summen vs float64: gleiche Tiefe innen/Ring, Kurven |d| < 1e-5.
Ohne CUDA: rc 0 mit Hinweis. Aufruf: /media/oem/scan/venv-seg/bin/python -I tools/test_gpu_f32.py; rc 0 = gruen, 1 = rot."""
import os, sys, tempfile
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
FEHLER = []


def pruef(ok, text):
    print(("    ok " if ok else "    ROT ") + text)
    if not ok: FEHLER.append(text)


class Netz:   # trimesh-artig (triangles, face_normals, faces) ohne trimesh-Abhaengigkeit
    def __init__(self, V, F):
        self.vertices = V; self.faces = F; self.triangles = V[F]
        n = np.cross(self.triangles[:, 1] - self.triangles[:, 0], self.triangles[:, 2] - self.triangles[:, 0])
        ln = np.linalg.norm(n, axis=1, keepdims=True); self.face_normals = np.where(ln > 0, n / np.maximum(ln, 1e-300), 0)


def szene(rng):
    V, F = [], []
    def tri(a, b, c):
        F.append([len(V), len(V) + 1, len(V) + 2]); V.extend([a, b, c])
    for i in range(40):                              # Wandgitter (geteilte Kanten), Tiefe 20 m, leicht schraeg
        for j in range(30):
            x0, y0 = -4 + 0.2 * i, -3 + 0.2 * j; z = lambda x, y: 20 + 0.3 * x + 0.1 * y
            p = [(x0, y0), (x0 + 0.2, y0), (x0 + 0.2, y0 + 0.2), (x0, y0 + 0.2)]; P = [np.array([x, y, z(x, y)]) for x, y in p]
            tri(P[0], P[1], P[2]); tri(P[0], P[2], P[3])
    for k in range(200):                             # deckungsgleiche Doppelflaechen (CSG) + Splitter + Zufallsdreiecke davor
        c = np.array([rng.uniform(-3, 3), rng.uniform(-2, 2), rng.uniform(12, 19)]); e = rng.normal(0, 0.3, (3, 3)); e[:, 2] *= 0.2
        if k % 4 == 0: e[2] = e[0] + 1e-4 * rng.normal(size=3)     # Splitter
        a, b, cc = c + e[0], c + e[1], c + e[2]; tri(a, b, cc)
        if k % 3 == 0: tri(a, b, cc)                               # Doppelflaeche
    # Ecken genau auf Pixelmitten (Kamera unten: f 500, cx 160, cy 120, z 10): x = (px - cx) z / f
    for k in range(60):
        px, py = rng.integers(20, 300, 3), rng.integers(20, 220, 3); z = 10.0
        tri(*[np.array([(px[i] - 160) * z / 500, (py[i] - 120) * z / 500, z]) for i in range(3)])
    return Netz(np.array(V, float), np.array(F, np.int64))


def raster_vergleich(RK, m, R, t, f, cx, cy, W, H, name):
    import torch
    a = RK._raster_schnell(m, R, t, f, cx, cy, W, H); b = RK._raster_f32(m, R, t, f, cx, cy, W, H)
    fa, fb = np.isfinite(a[0]), np.isfinite(b[0]); both = fa & fb
    rel = float(np.max(np.abs(a[0][both].astype(np.float64) - b[0][both]) / a[0][both])) if both.any() else 0.0
    nfid = int((a[1] != b[1]).sum()); pos = float(np.abs(a[2] - b[2]).max())
    pruef(np.array_equal(fa, fb), f"{name}: Pixelmenge gleich ({int(fa.sum())} Pixel, anders {int((fa != fb).sum())}; float64 nachgerechnet {RK._F32_STAT})")
    nd = int((a[0][both] != b[0][both]).sum())
    pruef(rel <= 1e-6 and nd <= 1e-4 * max(1, both.sum()), f"{name}: Tiefe (float64 je Paar im Dreieck) ungleich {nd} Pixel <= 0,01 %, rel max {rel:.2e} <= 1e-6")
    pruef(nfid <= max(1, 1e-4 * fa.sum()), f"{name}: fid ungleich {nfid} <= 0,01 %")
    npos = int((a[2] != b[2]).any(-1).sum())
    pruef(pos <= 1e-6, f"{name}: pos (float64 elementweise statt GEMM, Rueckgabe float32) ungleich {npos} Pixel, max {pos:.2e} m <= 1 um (1 ulp float32)")
    return a, b


def main():
    try:
        import torch
        if not torch.cuda.is_available(): raise ImportError
    except ImportError:
        print("test_gpu_f32: kein CUDA - uebersprungen"); return 0
    import render_kern as RK, gpu_f32 as G32, foto_diff as FD
    rng = np.random.default_rng(5); m = szene(rng)
    print("1. Raster float32 (Mischpraezision) vs float64")
    R0, t0 = np.eye(3), np.zeros(3)
    raster_vergleich(RK, m, R0, t0, 500.0, 160.0, 120.0, 320, 240, "Kamera frontal")
    th = 0.3; Rk = np.array([[np.cos(th), 0, np.sin(th)], [0, 1, 0], [-np.sin(th), 0, np.cos(th)]]); tk = np.array([0.5, 0.2, 1.0])
    raster_vergleich(RK, m, Rk, tk, 3100.0, 2000.3, 1500.7, 4000, 3000, "schraeg, 12 MP, Hauptpunkt nicht ganzzahlig")
    # ROTE PROBE A: Fehlerschranke aus -> Randpixel (Ecken auf Pixelmitten, e = 0) fallen beim strengen float32-Test weg
    alt = RK.F32_RAND_SCHRANKE; RK.F32_RAND_SCHRANKE = -1.0
    try:
        a = RK._raster_schnell(m, R0, t0, 500.0, 160.0, 120.0, 320, 240); b = RK._raster_f32(m, R0, t0, 500.0, 160.0, 120.0, 320, 240)
        n_ = int((np.isfinite(a[0]) != np.isfinite(b[0])).sum()) + int((a[1] != b[1]).sum())
        pruef(n_ > 0, f"ROTE PROBE A: ohne float64-Nachrechnung {n_} Pixel/fid ungleich (muss > 0 sein)")
    finally: RK.F32_RAND_SCHRANKE = alt
    os.environ["RCPARK_RASTER_F32"] = "1"
    try:
        a = RK._raster_schnell(m, Rk, tk, 3100.0, 2000.3, 1500.7, 4000, 3000)
        os.environ.pop("RCPARK_RASTER_F32"); a64 = RK._raster_schnell(m, Rk, tk, 3100.0, 2000.3, 1500.7, 4000, 3000)
        n_ = int((np.isfinite(a[0]) != np.isfinite(a64[0])).sum()) + int((a[1] != a64[1]).sum())
        pruef(n_ > 0, f"ROTE PROBE B: alte naive float32-Fassung (RCPARK_RASTER_F32=1) {n_} Pixel/fid ungleich (muss > 0 sein)")
    finally: os.environ.pop("RCPARK_RASTER_F32", None)
    print("2. Schalter")
    for k, v in (("RCPARK_GPU_F32", "0"), ("RCPARK_GPU_F32_RENDER_KERN", "0")):
        os.environ[k] = v
        try:
            RK._F32_STAT.clear(); a = RK.dreiecke_rastern(m, Rk, tk, 3100.0, 2000.3, 1500.7, 4000, 3000); b = RK._raster_schnell(m, Rk, tk, 3100.0, 2000.3, 1500.7, 4000, 3000)
            pruef(all(np.array_equal(x, y) for x, y in zip(a, b)) and not RK._F32_STAT, f"{k}={v}: dreiecke_rastern == float64-Weg bitgleich, float32-Weg nicht benutzt")
        finally: os.environ.pop(k)
    RK._F32_STAT.clear(); RK.dreiecke_rastern(m, Rk, tk, 3100.0, 2000.3, 1500.7, 4000, 3000)
    pruef(RK._F32_STAT.get("paare", 0) > 0, f"Standard: dreiecke_rastern nimmt den float32-Weg ({RK._F32_STAT})")
    for v, soll in (("1", "f32"), ("0", "f64"), ("aus", "f64"), ("f64e", "f64e")):
        os.environ["RCPARK_GPU_F32_TESTWERKZEUG"] = v; pruef(G32.modus("testwerkzeug") == soll, f"gpu_f32.modus({v}) = {soll}")
    os.environ.pop("RCPARK_GPU_F32_TESTWERKZEUG")
    print("3. foto_diff._nanmedian(f64=True)")
    for n in (10001, 10000, 7):
        x = rng.normal(5, 3, n).astype(np.float32); x[rng.random(n) < 0.1] = np.nan
        os.environ["RCPARK_GPU_F32_FOTO_DIFF"] = "0"; alt_ = FD._nanmedian(x, f64=True); os.environ.pop("RCPARK_GPU_F32_FOTO_DIFF"); neu = FD._nanmedian(x, f64=True)
        pruef(alt_ == neu and np.asarray(neu).dtype == np.float64, f"nanmedian n={n}: {neu!r} == alt {alt_!r} (float64)")
    print("4. foto_diff._versatz_gpu")
    H, W = 300, 400; mk = np.zeros((H, W), bool); fk = np.zeros((H, W), bool)
    for _ in range(40):
        y, x = rng.integers(10, H - 10), rng.integers(10, W - 40); mk[y, x:x + 30] = True; fk[min(H - 1, y + 3), x + 2:x + 32] = True
    inner = np.ones((H, W), bool)
    os.environ["RCPARK_GPU_F32_FOTO_DIFF"] = "0"; alt_ = FD._versatz_gpu(mk, fk, inner, 60.0, 1 / 60.0); os.environ.pop("RCPARK_GPU_F32_FOTO_DIFF")
    neu = FD._versatz_gpu(mk, fk, inner, 60.0, 1 / 60.0)
    pruef(alt_ == neu, f"versatz float32-Karten == float64: {neu}")
    print("5. Projektion")
    P = torch.as_tensor(rng.normal(0, 30, (100000, 3)) + [400.0, -300.0, 900.0], dtype=torch.float64, device="cuda")
    Rr = torch.as_tensor(Rk, dtype=torch.float64, device="cuda"); tr = torch.as_tensor([12.5, -3.25, 7.0], dtype=torch.float64, device="cuda")
    ref = P @ Rr.T + tr; e64 = float((G32.kamera_xyz64(P, Rr, tr) - ref).abs().max())
    R32, C64 = G32.zeilen(Rk, tr.cpu().numpy(), "cuda", torch); e32 = float((G32.kamera_xyz(P, R32, C64).double() - ref).abs().max())
    pruef(e64 <= 1e-12, f"kamera_xyz64 (GEMM-frei) max {e64:.1e} <= 1e-12")
    dist = float((P - C64).norm(dim=1).max()); pruef(e32 <= 3e-7 * dist, f"kamera_xyz float32 relativ zur Kamera: max {e32:.1e} m <= 3e-7 x Abstand ({dist:.0f} m; 30 m -> 9 um)")
    print("6. oeffnungen_wandbild.kurve_gpu float32-Summen")
    import cv2, oeffnungen_wandbild as OW
    zl = 0.01; n_ = 300; r = dict(zelle=zl, u0=0.0, z1=3.0, nu=n_, nz=n_); F = dict(raster=r, o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0])
    T = cv2.GaussianBlur((rng.random((n_ + 200, n_ + 200)) * 255).astype(np.float32), (0, 0), 1.5)
    uu = r["u0"] + (np.arange(n_) + 0.5) * zl; zz = r["z1"] - (np.arange(n_) + 0.5) * zl; UU, ZZ = np.meshgrid(uu, zz)
    Lw = np.where((UU > 1.0) & (UU < 2.0) & (ZZ > 1.0) & (ZZ < 2.0), 0.40, 0.0); Pm = np.array([1.5, 0.0, 1.5]); C = {}
    with tempfile.TemporaryDirectory() as td:
        for k, (dx, dz) in enumerate([(-4, -1), (-2, 2), (0, 0), (2, -2), (4, 1)]):
            c = Pm + np.array([dx, 10.0, dz]); C[f"f{k}"] = c; v_ = c - Pm; ru, rz = v_[0] / v_[1], v_[2] / v_[1]
            mx = ((UU - Lw * ru) - r["u0"]) / zl - 0.5 + 100; my = (r["z1"] - (ZZ - Lw * rz)) / zl - 0.5 + 100
            im = np.clip(cv2.remap(T, mx.astype(np.float32), my.astype(np.float32), cv2.INTER_LINEAR), 1, 255).astype(np.uint8)
            cv2.imwrite(os.path.join(td, f"f{k}.png"), np.dstack([im] * 3))
        Ls = np.arange(-0.2, 1.2 + 1e-9, 0.02); erg = {}
        for v in ("0", "1"):
            os.environ["RCPARK_GPU_F32_OEFFNUNGEN_WANDBILD"] = v; OW._BILDER.clear(); erg[v] = OW.tiefe_sweep(F, td, C, (1.0, 2.0, 1.0, 2.0), Ls)
        os.environ.pop("RCPARK_GPU_F32_OEFFNUNGEN_WANDBILD", None)
    a, b = erg["0"], erg["1"]
    pruef(a is not None and b is not None and (a[0], a[1], a[4]) == (b[0], b[1], b[4]), f"Tiefe innen/Ring gleich: f64 {a and a[:2]} f32 {b and b[:2]}")
    if a is not None and b is not None:
        d = max(float(np.nanmax(np.abs(a[2] - b[2]))), float(np.nanmax(np.abs(a[3] - b[3])))); pruef(d < 1e-5, f"NCC-Kurven max |d| {d:.1e} < 1e-5")
    print("test_gpu_f32:", "GRUEN" if not FEHLER else f"ROT ({len(FEHLER)} Fehler)")
    return 1 if FEHLER else 0


if __name__ == "__main__":
    sys.exit(main())
