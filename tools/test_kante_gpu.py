#!/usr/bin/env python3
"""test_kante_gpu.py - GPU-Kern (tools/kante_gpu.py) gegen den CPU-Weg von tools/kante_signiert.py (03.12.2026, Hausregel "alles auf die GPU").
Prueft bitgleich: remap (linear nan/replicate, nearest) gegen cv2, Median gegen numpy, und je Teilschritt (profil_versatz eng/weit+Linienregel,
profil_signiert mit vorz, modell_grenzen, streifen_verdacht) an einer synthetischen Mauerwerk-Fassade (tests/synth_szene). Ohne CUDA: uebersprungen (rc 0).
Aufruf: tools/py tools/test_kante_gpu.py [--streng]   (--streng: auch Teilschritte muessen bitgleich sein, sonst nur Toleranz 1e-3 px / 0,5 % Punkte)
rc 0 = gleich, 1 = Abweichung."""
import sys, os
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(0, os.path.join(H, "..", "tests"))
import numpy as np, cv2
import kante_gpu as KG
import kante_signiert as KS

dev = KG.geraet()
if dev is None:
    print("test_kante_gpu: keine CUDA - uebersprungen"); sys.exit(0)
import torch
streng = "--streng" in sys.argv
fehler = []


def gleich(name, a, b, tol=0.0):
    a, b = np.asarray(a), np.asarray(b)
    if a.shape != b.shape: fehler.append(f"{name}: Form {a.shape} != {b.shape}"); return
    if a.dtype == bool or b.dtype == bool:
        n = int((a != b).sum()); print(f"  {name}: {n}/{a.size} verschieden")
        if n > (0 if streng else max(0, int(0.005 * a.size))): fehler.append(f"{name}: {n} Punkte verschieden")
        return
    fa, fb = np.isfinite(a), np.isfinite(b)
    nan_d = int((fa != fb).sum()); m = fa & fb; d = float(np.abs(a[m] - b[m]).max()) if m.any() else 0.0; nb = int((a[m] != b[m]).sum())
    print(f"  {name}: nan-Lage verschieden {nan_d}, max|diff| {d:.3g}, nicht bitgleich {nb}/{int(m.sum())}")
    if nan_d or (streng and nb) or d > tol: fehler.append(f"{name}: nan {nan_d}, max {d}, {nb} nicht bitgleich")


# 1. Bausteine gegen cv2/numpy
rng = np.random.default_rng(3); Hh, Ww = 60, 80
img = (rng.random((Hh, Ww)) * 255).astype(np.float32)
g = np.concatenate([np.arange(-3, Ww + 3, 0.5), rng.uniform(-3, Ww + 3, 300)]).astype(np.float32)
h = np.concatenate([np.arange(-3, Hh + 3, 0.5), rng.uniform(-3, Hh + 3, 200)]).astype(np.float32)
mx, my = (a.astype(np.float32) for a in np.meshgrid(g, h))
it, mxt, myt = (torch.as_tensor(a, device=dev) for a in (img, mx, my))
print("Bausteine:")
gleich("remap linear nan", KG.remap_lin(it, mxt, myt).cpu().numpy(), cv2.remap(img, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=np.nan))
gleich("remap linear replicate", KG.remap_lin(it, mxt, myt, "replicate").cpu().numpy(), cv2.remap(img, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE))
gleich("remap nearest", KG.remap_nah(it, mxt, myt).cpu().numpy(), cv2.remap(img, mx, my, cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, borderValue=0.0))
X = (rng.random((50, 37)) * 10).astype(np.float32); X[rng.random(X.shape) < 0.3] = np.nan; X[3] = np.nan
with np.errstate(all="ignore"):
    import warnings; warnings.simplefilter("ignore")
    gleich("nanmedian", KG.median_zeilen(torch.as_tensor(X, device=dev)).cpu().numpy(), np.nanmedian(X, axis=1))
    X2 = np.nan_to_num(X); gleich("median", KG.median_zeilen(torch.as_tensor(X2, device=dev)).cpu().numpy(), np.median(X2, axis=1))
    X3 = (rng.random((20, 700)) * 10).astype(np.float32); X3[rng.random(X3.shape) < 0.2] = np.nan
    gleich("nanmedian lang (>= 600)", KG.median_zeilen(torch.as_tensor(X3, device=dev)).cpu().numpy(), np.nanmedian(X3, axis=1))
P = (rng.random((30, 41)) * 100).astype(np.float32); P[2, 5] = np.nan
gleich("gradient", KG.gradient_zeilen(torch.as_tensor(P, device=dev), 0.25).cpu().numpy(), np.gradient(P, 0.25, axis=1))

# 2. Teilschritte an einer Fassade (Mauerwerk, 2 Teile, schraeger Blick)
import synth_szene as S
M = S.quader_offen(-1.0, 1.0, -0.6, 0.6, 9.8, 10.0, 190, "kasten", ohne=("hinten",)) + [S.poly([(-3, -2, 10), (3, -2, 10), (3, 2, 10), (-3, 2, 10)], 150, "wand")]
F = S.mit_textur(S.bautoleranz(M, 0.02, seed=1), textur=dict(S.STEIN, fuge_dunkel=20.0))
kam = S.Kamera(C=(-3.0, -0.5, 1.0), ziel=(0.0, 0.0, 10.0), W=640, H=480, f=700.0)
gray = S.foto_entzerrt(F, kam, seed=2, pose_grad=0.1)
fin, vis, td, md = S.teilkarten(M, kam, "kasten")
ys, xs, ny, nx, ii = KS.rand_punkte(fin, vis, td, md)
z = float(np.median(td[ys, xs])); m_px = z / kam.f; r_px = float(np.clip(KS.R_M / m_px, KS.R_PX_MIN, KS.R_PX_MAX))
kx = KG.Kontext(gray, md, fin, dev)
print(f"Teilschritte ({len(ys)} Randpunkte, r_px {r_px:.1f}):")
gc, ac = KS.modell_grenzen(md, fin, ys, xs, ny, nx, KS.WEIT_FAKTOR * r_px, m_px)
gg, ag = KS.modell_grenzen(md, fin, ys, xs, ny, nx, KS.WEIT_FAKTOR * r_px, m_px, kx=kx)
gleich("modell_grenzen innen", gg, gc); gleich("modell_grenzen aussen", ag, ac)
gr = (np.minimum(gc, r_px), np.minimum(ac, r_px))
for nm, kw in (("profil_versatz eng", dict(r_px=r_px, grenze=gr)), ("profil_versatz ohne Grenze", dict(r_px=r_px)),
               ("profil_versatz weit + Linienregel", dict(r_px=KS.WEIT_FAKTOR * r_px, grenze=(gc, ac), eindeutig=0.07 / m_px))):
    dc, oc = KS.profil_versatz(gray, ys, xs, ny, nx, **kw); dg, og = KS.profil_versatz(gray, ys, xs, ny, nx, kx=kx, **kw)
    gleich(nm + " ok", og, oc); gleich(nm + " d", dg[oc & og], dc[oc & og], tol=1e-3)
vz = np.where(np.arange(len(ys)) % 3 == 0, 0, np.where(np.arange(len(ys)) % 3 == 1, 1, -1))
for nm, kw in (("profil_signiert", dict(r_px=r_px, grenze=gr)), ("profil_signiert weit vorz", dict(r_px=3 * r_px, vorz=vz, grenze=(gc, ac)))):
    dc, oc, vc = KS.profil_signiert(gray, ys, xs, ny, nx, **kw); dg, og, vg = KS.profil_signiert(gray, ys, xs, ny, nx, kx=kx, **kw)
    gleich(nm + " ok", og, oc); gleich(nm + " d", dg[oc & og], dc[oc & og], tol=1e-3); gleich(nm + " vz", vg, vc)
gleich("streifen_verdacht", KS.streifen_verdacht(gray, ys, xs, ny, nx, r_px, modell=(md, fin, m_px), kx=kx), KS.streifen_verdacht(gray, ys, xs, ny, nx, r_px, modell=(md, fin, m_px)))
gleich("streifen_verdacht ohne Modell", KS.streifen_verdacht(gray, ys, xs, ny, nx, r_px, kx=kx), KS.streifen_verdacht(gray, ys, xs, ny, nx, r_px))
# 03.12.2026 saum (Saum vor Nachbarteil): Wand hinter dem Kasten = Teil, das am Kasten endet; Randpunkte + Zufallspunkte/-normalen, auch am Bildrand
fw, vw, tw, mw = S.teilkarten(M, kam, "wand")
yw, xw, nyw, nxw, _ = KS.rand_punkte(fw, vw, tw, mw)
rz = np.random.default_rng(7); nz = 400; az = rz.uniform(0, 2 * np.pi, nz).astype(np.float32)
ys_s = np.concatenate([yw, rz.integers(0, vw.shape[0], nz)]); xs_s = np.concatenate([xw, rz.integers(0, vw.shape[1], nz)])
ny_s = np.concatenate([nyw, np.sin(az)]).astype(np.float32); nx_s = np.concatenate([nxw, np.cos(az)]).astype(np.float32)
kxw = KG.Kontext(gray, mw, fw, dev)
for s_px in (6.4, 25.0):
    sc = KS.saum(vw, tw, mw, ys_s, xs_s, ny_s, nx_s, s_px); sg = KS.saum(vw, tw, mw, ys_s, xs_s, ny_s, nx_s, s_px, kx=kxw)
    print(f"  saum s_px {s_px}: {int(sc.sum())} Saum von {len(sc)}")
    gleich(f"saum s_px {s_px}", sg, sc)
    if s_px == 25.0 and (sc.all() or not sc.any()): fehler.append(f"saum Vergleich ohne Trennschaerfe ({int(sc.sum())} von {len(sc)})")

# 3. Synthetik-Render (tests/synth_szene, SYNTH_GPU): Foto mit Mauerwerk + Lagefehler, mit/ohne Schlagschatten, Verzeichnung; Teilkarten
print("Synthetik-Render:")
kam_v = S.Kamera(C=(-3.0, -0.5, 1.0), ziel=(0.0, 0.0, 10.0), W=640, H=480, f=700.0, k1=-0.05)
R = {}
for modus in ("aus", "an"):
    S.GPU = modus; S._MODELL_CACHE.clear()
    R[modus] = [S.foto_entzerrt(F, kam, seed=2, pose_grad=0.1), S.foto(F, kam, seed=3, schatten=True), S.foto_entzerrt(F, kam_v, seed=4),
                *S.teilkarten(M, kam, "kasten"), *S._render(F, kam, 2, True, schatten=True)]
S.GPU = "an"
for nm, a_, b_ in zip(("foto", "foto Schatten", "foto Verzeichnung", "teil_fin", "teil_vis", "teil_d", "modell_d", "D s=2", "I s=2", "G s=2"), R["aus"], R["an"]):
    if nm.startswith("foto") or nm == "G s=2":
        # Mauerwerk-Textur: sin auf CUDA darf 1 ulp von numpy abweichen (x 43758 -> Nachkommateil ~1e-12) -> an einer Stein-/Fugengrenze kippt selten
        # ein Abtastpixel (gemessen 0-1 von 1,2 Mio). Toleranz: hoechstens 1e-4 der Pixel, Tiefe/Index/Teilkarten bleiben streng bitgleich.
        d = np.abs(a_.astype(np.float64) - b_.astype(np.float64)); n = int((d > 0).sum())
        print(f"  {nm}: {n}/{d.size} Pixel verschieden (max {d.max():.3g} Grauwerte)")
        if n > 1e-4 * d.size: fehler.append(f"{nm}: {n} Pixel verschieden")
        continue
    gleich(nm, b_.astype(float) if b_.dtype == bool else b_, a_.astype(float) if a_.dtype == bool else a_)
print("FEHLER: " + "; ".join(fehler) if fehler else "test_kante_gpu: alle gleich")
sys.exit(1 if fehler else 0)
