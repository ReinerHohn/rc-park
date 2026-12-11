#!/usr/bin/env python3
"""test_durchfahrt_innen_gpu.py - WER180 (11.12.2026): Sweep-Kern von tools/durchfahrt_innen_fotos.py auf der GPU BITGLEICH zum CPU-Weg, Fotospeicher.

Anlass: Befund WER180 (GPU-Wache/Laufzeit): Stufe bauplan_durchfahrt_innen 71-98 s je Kurzkette auf 5-9 Kernen ohne GPU. cProfile kurz_20261211_065609:
_projektion 36 s (70 538 Aufrufe (npx*25, 3) @ (3, 3) mit OpenBLAS-Faeden: 338 CPU-s Systemzeit), _offen 6 s, remap 3 s, Fotos 85x dekodiert 10 s.
Prueft (synthetischer Torweg wie tools/test_durchfahrt_waende.py, 640x480, 6 Kameras, 3 vor der Stirn = _offen nicht trivial):
 1. decke_sweep CPU (RCPARK_DURCHFAHRT_GPU=cpu) == GPU: alle Felder (zstern, sicher, treffer, kam_ncc, roh mit Kostenminimum/Median) exakt, fuer Spitzbogen
    UND Rundbogen (beide Zweige von _bogen_z).
 2. laibung_sweep CPU == GPU je Seite (dstern, treffer, kam_ncc).
 3. Bausteine einzeln: X @ d (K = 2) == fma(x0, d0, x1 * d1); paarweise Summe ueber 25 == np.sum; Projektion == P @ R.T.
 4. foto_grau: zweiter Aufruf liefert dasselbe Objekt ohne Dekodierung; Speicher haelt die Grenze FOTO_MB; Bild schreibgeschuetzt.
 5. Quelltext: GPU-Weg teilt die Auswertung (argmin/Median/Zellen) mit dem CPU-Weg (nur der Kosten-Kern ist doppelt).
Ohne CUDA: Teile 1-3 werden als UEBERSPRUNGEN gemeldet (rc 0), Teil 4/5 laufen. Laufzeit < 30 s.
Aufruf: tools/py tools/test_durchfahrt_innen_gpu.py ; rc 0 = gruen, 1 = Fehler."""
import sys, os, inspect, tempfile
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import durchfahrt_innen_fotos as DI

fehler = []
def pruef(ok, text):
    print(("    ok   " if ok else "FEHLER  ") + text)
    if not ok: fehler.append(text)

def gleich(a, b):
    a, b = np.asarray(a), np.asarray(b)
    return a.shape == b.shape and (np.array_equal(a, b, equal_nan=True) if a.dtype.kind == "f" else np.array_equal(a, b))

# ---------------------------------------------------------------- Synthetik (wie test_durchfahrt_waende, verkleinert)
HB, DICKE, HC = 2.0, 8.0, 5.0
O, D, N = np.array([0.0, 0.0]), np.array([0.0, 1.0]), np.array([1.0, 0.0])

def textur(a, b):
    v = 128.0
    for fa, fb, ph, am in ((3.1, 1.7, 0.0, 25), (7.3, -2.9, 1.0, 20), (23.0, 17.0, 2.0, 18), (61.0, -37.0, 0.5, 16), (97.0, 71.0, 1.7, 14)):
        v = v + am * np.sin(fa * a + fb * b + ph)
    return v

def rendern(C, R, f, W, H, x, delta=0.5, pfeiler=2.0):
    yy, xx = np.mgrid[0:H, 0:W].astype(float); r = (np.stack([(xx - W / 2) / f, (yy - H / 2) / f, np.ones_like(xx)], -1) @ R).reshape(-1, 3)
    best = np.full(len(r), np.inf); val = np.full(len(r), 128.0)
    def ebene(achse, wert, grenzen, uv):
        with np.errstate(divide="ignore", invalid="ignore"): lam = (wert - C[achse]) / r[:, achse]
        P = C[None, :] + lam[:, None] * r; ok = (lam > 0.05) & (lam < best)
        for ax, lo, hi in grenzen: ok &= (P[:, ax] >= lo) & (P[:, ax] <= hi)
        best[ok] = lam[ok]; val[ok] = textur(P[ok, uv[0]], P[ok, uv[1]] + 3.7 * achse + 0.9 * wert)
    yo = HB + delta
    for s in (-1, 1):
        ebene(1, s * HB, [(0, -pfeiler, 0.0), (2, 0, HC)], (0, 2)); ebene(1, s * yo, [(0, -DICKE, -pfeiler), (2, 0, HC)], (0, 2))
    ebene(2, 0.0, [(0, -DICKE, 0.0), (1, -yo, yo)], (0, 1)); ebene(2, 6.0, [(0, -DICKE, 0.0), (1, -yo, yo)], (0, 1))
    ebene(0, -DICKE, [(1, -yo, yo), (2, 0, HC)], (1, 2))
    for s in (-1, 1): ebene(0, 0.0, [(1, min(s * HB, s * 9.0), max(s * HB, s * 9.0)), (2, 0, 12.0)], (1, 2))
    ebene(0, 0.0, [(1, -HB, HB), (2, x["kaempfer"] + 1.2, 12.0)], (1, 2)); ebene(2, 0.0, [(0, 0.0, 9.0), (1, -9.0, 9.0)], (0, 1))
    return np.clip(val.reshape(H, W), 0, 255).astype(np.float32)

def kamera(yaw, pitch):
    fw = np.array([np.cos(np.radians(yaw)) * np.cos(np.radians(pitch)), np.sin(np.radians(yaw)) * np.cos(np.radians(pitch)), np.sin(np.radians(pitch))])
    re_ = np.cross(fw, [0, 0, 1.0]); re_ /= np.linalg.norm(re_); return np.stack([re_, np.cross(fw, re_), fw])

def szene(x, pitch):
    W, H, f = 640, 480, 420.0; fotos = []; namen = []
    for i, (C, yaw) in enumerate([((4.0, -0.8, 1.6), 186), ((5.0, 0.9, 1.5), 174), ((3.0, 0.1, 1.7), 182), ((-1.3, -0.3, 1.6), 170),
                                  ((-0.7, 0.5, 1.4), 210), ((-1.1, -0.9, 1.8), 150)]):
        C = np.array(C); R = kamera(yaw, pitch); g = rendern(C, R, f, W, H, x)
        rv, _ = cv2.Rodrigues(R); fotos.append((dict(rvec=rv.ravel().tolist(), t=(-R @ C).tolist(), f_px=f, cx=W / 2, cy=H / 2, bild=[W, H]), g, 1.0)); namen.append(f"syn{i}")
    return fotos, namen

def mit(modus, fn, *a, **k):
    alt = os.environ.get(DI.GPU_SCHALTER); os.environ[DI.GPU_SCHALTER] = modus
    try: return fn(*a, **k)
    finally:
        if alt is None: os.environ.pop(DI.GPU_SCHALTER, None)
        else: os.environ[DI.GPU_SCHALTER] = alt

dev = DI._geraet() if os.environ.get(DI.GPU_SCHALTER, "") not in ("cpu", "aus") else None
try:
    import torch; CUDA = torch.cuda.is_available()
except ImportError:
    CUDA = False

if not CUDA:
    print("    UEBERSPRUNGEN Teile 1-3: kein torch/CUDA (CPU-Weg ist der alte Code)")
else:
    import time
    for form, pitch in (("spitz", 12.0), ("rund", 15.0)):
        X = dict(u=0.0, breite=2 * HB, kaempfer=3.5, scheitel=5.0, form=form, unten=0.0, wand_tiefe_m=0.0)
        fotos, namen = szene(X, pitch)
        t0 = time.time(); Sc = mit("cpu", DI.decke_sweep, fotos, O, D, N, X, 0.0, DICKE, namen); t1 = time.time()
        Sg = mit("gpu", DI.decke_sweep, fotos, O, D, N, X, 0.0, DICKE, namen); t2 = time.time()
        n_roh = len(Sc["roh"]); n_sich = int(Sc["sicher"].sum())
        pruef(n_roh > 100, f"decke_sweep {form}: Synthetik liefert Referenzpixel ({n_roh} roh, {n_sich} sichere Zellen) - Vergleich nicht leer")
        felder = [k for k in ("zstern", "sicher", "treffer", "roh", "u", "w", "z") if not gleich(Sc[k], Sg[k])]
        pruef(not felder and Sc["kam_ncc"] == Sg["kam_ncc"] and Sc["referenzen"] == Sg["referenzen"],
              f"decke_sweep {form}: GPU == CPU bitgleich (zstern/sicher/treffer/roh/kam_ncc){' - abweichend: ' + str(felder) if felder else ''} (CPU {t1 - t0:.1f} s, GPU {t2 - t1:.1f} s)")
        for seite in (-1, 1):
            Lc = mit("cpu", DI.laibung_sweep, fotos, O, D, N, X, 0.0, DICKE, seite, namen); Lg = mit("gpu", DI.laibung_sweep, fotos, O, D, N, X, 0.0, DICKE, seite, namen)
            felder = [k for k in ("dstern", "sicher", "treffer", "w", "z") if not gleich(Lc[k], Lg[k])]
            pruef(int(Lc["treffer"].sum()) > 0 and not felder and Lc["kam_ncc"] == Lg["kam_ncc"],
                  f"laibung_sweep {form} Seite {seite:+d}: GPU == CPU bitgleich ({int(Lc['treffer'].sum())} Treffer){' - abweichend: ' + str(felder) if felder else ''}")
    # 3. Bausteine
    rng = np.random.default_rng(5); A = rng.normal(size=(200000, 3)) * 30; d2 = rng.normal(size=2); d2 /= np.linalg.norm(d2)
    Rm = cv2.Rodrigues(rng.normal(size=3))[0]
    G = DI._SweepGPU([fotos[0]], [DI.ND.kamera_matrix(fotos[0][0])], O, D, N, X, 0.0, torch.device("cuda"))
    At = torch.tensor(A, device="cuda")
    X2 = np.ascontiguousarray(A[:, :2] - O); ref = X2 @ d2
    pruef(gleich(G._dot(At[:, 0] - O[0], At[:, 1] - O[1], list(d2)).cpu().numpy(), ref), "X @ d (K = 2, OpenBLAS gemv) == addcmul(x1*d1, x0, d0)")
    v = (rng.random((50000, 25)) * 255).astype(np.float32)
    pruef(gleich(G._pw(torch.tensor(v, device="cuda")).cpu().numpy(), v.sum(axis=1)), "paarweise Summe ueber 25 float32 == np.sum(axis=1)")
    Rt = torch.tensor(Rm, device="cuda")
    Xp = torch.stack([torch.addcmul(torch.addcmul(At[:, 0] * Rt[c, 0], At[:, 1], Rt[c, 1]), At[:, 2], Rt[c, 2]) for c in range(3)], 1).cpu().numpy()
    pruef(gleich(Xp, A @ Rm.T), "Projektion P @ R.T (OpenBLAS) == addcmul-Kette")

# 4. Fotospeicher
with tempfile.TemporaryDirectory() as tmp:
    rng = np.random.default_rng(3); pf = os.path.join(tmp, "a.jpg"); cv2.imwrite(pf, (rng.random((300, 400, 3)) * 255).astype(np.uint8))
    K = dict(f_px=300.0, cx=200.0, cy=150.0, bild=[400, 300])
    DI._GRAU.clear(); n_lesen = [0]; alt_laden = DI.ND.foto_laden
    def zaehl(p, k): n_lesen[0] += 1; return alt_laden(p, k)
    DI.ND.foto_laden = zaehl
    try:
        g1, s1 = DI.foto_grau(K, pf); g2, s2 = DI.foto_grau(K, pf)
        pruef(g1 is g2 and s1 == s2 and n_lesen[0] == 1, f"foto_grau: zweiter Aufruf aus dem Speicher ({n_lesen[0]} Dekodierung)")
        pruef(not g1.flags.writeable, "foto_grau: Bild schreibgeschuetzt (Sweeps lesen nur)")
        alt_mb = DI.FOTO_MB; DI.FOTO_MB = 1.5 * g1.nbytes / 1e6
        for i in range(3):
            p_ = os.path.join(tmp, f"b{i}.jpg"); cv2.imwrite(p_, (rng.random((300, 400, 3)) * 255).astype(np.uint8)); DI.foto_grau(K, p_)
        DI.FOTO_MB = alt_mb
        pruef(len(DI._GRAU) == 1, f"foto_grau: Speichergrenze FOTO_MB gehalten ({len(DI._GRAU)} Bild im Speicher)")
        # Vorladen in Faeden == seriell geladen
        kams = {}
        for i in range(6):
            p_ = os.path.join(tmp, f"c{i}.jpg"); cv2.imwrite(p_, (rng.random((300, 400, 3)) * 255).astype(np.uint8)); kams[f"c{i}"] = (dict(K, k1=0.01 * i), p_)
        DI._GRAU.clear(); n_lesen[0] = 0; DI._vorladen(kams, list(kams) + ["c0", "fehlt"])
        n_vor = n_lesen[0]; par = {nm: DI.foto_grau(*kams[nm])[0] for nm in kams}
        DI._GRAU.clear(); ser = {nm: DI.foto_grau(*kams[nm])[0] for nm in kams}
        pruef(n_vor == 6 and all(gleich(par[nm], ser[nm]) for nm in kams),
              f"_vorladen ({DI.VORLADEN_FAEDEN} Faeden): {n_vor} Dekodierungen fuer 6 Fotos, Bilder == seriell geladen (k1 je Foto verschieden)")
    finally:
        DI.ND.foto_laden = alt_laden; DI._GRAU.clear()

# 5. Quelltext: Auswertung nur einmal
for fn in (DI.decke_sweep, DI.laibung_sweep):
    q = inspect.getsource(fn)
    pruef("G.sweep(" in q and q.count("argmin(axis=0)") == 1, f"{fn.__name__}: GPU liefert nur kost/NCj, Auswertung (argmin/Median/Zellen) einmal fuer beide Wege")

print(f"\n{'GRUEN' if not fehler else 'ROT'}: {len(fehler)} Fehler")
sys.exit(1 if fehler else 0)
