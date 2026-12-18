"""Formgroessen der Steinoberflaeche je STL in einer Wandzone (Strahlprobe 1 cm, gleiche Strahlen fuer alle STL). Steine/Fugen aus stein_id der Reliefdatei (Fotoumriss).
(a) Fugentiefe = Stein-Median minus P10 im 3-cm-Ring ausserhalb des Steins, Median ueber Steine; (b) Flanke = Median |Gradient| in den aeusseren 3 cm des Steins (Grad);
(c) RMS Band 1-5 / 5-15 / 15-40 cm, Streuung der Stein-Mittellage (gegen Gauss 1 m); (d) Flaechenanteil Neigung > 10/20/30 Grad; (e) Rauheit < 5 cm im Steinkern (RMS).
Aufruf: form_mass.py <relief.npz> <u0> <u1> <z0> <z1> <stl> [<stl> ...]
MESSGERAET-BEFUND 18.12.2026 (Nullkontrolle Umrissversatz): (b) 'Flanke' misst KEINE Steinflanke. Steinumrisse um 0 / 0,17 / 0,31 m verschoben -> Sued w06 z 5-10
unveraendert (V3 0,9 / 0,9 / 0,9 Grad, sued16rampe 0,0 / 0,0 / 0,0). Der Wert ist die Median-Neigung der Flaeche im Randring, bei Konturschicht-STL (Stufen 1 cm,
Plateaus 17-53 cm) immer 0. Nicht als Flankenmass verwenden; Ersatz: Anteil Neigung > 10 Grad, Kern flach < 2 Grad, Fugentiefe (a). Ein echtes Flankenmass braucht
Profile quer zur Fotofuge (Abstand zur Fuge als Achse) mit derselben Nullkontrolle."""
import sys, numpy as np, trimesh
from scipy import ndimage as ndi
Z = np.load(sys.argv[1]); u0z, u1z, z0z, z1z = (float(x) for x in sys.argv[2:6]); P = 0.01
a = Z["a"][:2]; t = Z["t"][:2]; n = Z["n"][:2]; pxr = float(Z["px"]); H, W = Z["rel"].shape
uu = np.arange(u0z, u1z, P) + P / 2; zz = np.arange(z1z, z0z, -P) - P / 2; U, ZZ = np.meshgrid(uu, zz)
jr = np.clip(((U - float(Z["u0"])) / pxr).astype(int), 0, W - 1); ir = np.clip((H - 1 - (ZZ - float(Z["z0"])) / pxr).astype(int), 0, H - 1)
sid = Z["stein_id"][ir, jr]; oe = Z["oeffnung"].astype(bool)[ir, jr] if "oeffnung" in Z.files else np.zeros(sid.shape, bool)
O = np.c_[a[0] + U.ravel() * t[0] + 3 * n[0], a[1] + U.ravel() * t[1] + 3 * n[1], ZZ.ravel()]; D = np.tile(np.r_[-n, 0.0], (O.shape[0], 1))
G = lambda x, s: ndi.gaussian_filter(x, s / P)
for p in sys.argv[6:]:
    m = trimesh.load(p); m.apply_scale(0.087)
    loc, ri, _ = m.ray.intersects_location(O, D, multiple_hits=False)
    w = np.full(O.shape[0], np.nan); w[ri] = 3 - np.linalg.norm(loc - O[ri], axis=1); w = w.reshape(U.shape)
    ok = np.isfinite(w) & ~oe & (np.abs(w - np.nanmedian(w)) < 0.5); wf = np.where(ok, w, np.nanmedian(w))
    gy, gx = np.gradient(wf, P); neig = np.degrees(np.arctan(np.hypot(gx, gy))); gy2, gx2 = np.gradient(G(wf, 0.02), P); ng2 = np.degrees(np.arctan(np.hypot(gx2, gy2)))
    st = (sid > 0) & ok; kern = st & ndi.binary_erosion(sid > 0, np.ones((7, 7))); rand = st & ~ndi.binary_erosion(sid > 0, np.ones((7, 7)))
    fug, lage, kup = [], [], []
    for k in np.unique(sid[st]):
        mk = (sid == k) & ok
        if mk.sum() < 50: continue
        ring = ndi.binary_dilation(sid == k, np.ones((7, 7))) & (sid != k) & ok
        med = float(np.median(w[mk])); lage.append(med); ke_ = mk & ndi.binary_erosion(sid == k, np.ones((15, 15))); ra_ = mk & ~ndi.binary_erosion(sid == k, np.ones((7, 7)))
        if ke_.sum() >= 10 and ra_.sum() >= 10: kup.append(float(np.median(w[ke_]) - np.median(w[ra_])))
        if ring.sum() >= 10: fug.append(med - float(np.percentile(w[ring], 10)))
    b1 = wf - G(wf, 0.05); b2 = G(wf, 0.05) - G(wf, 0.15); b3 = G(wf, 0.15) - G(wf, 0.40)
    lg = np.array(lage); trend = float(np.std(lg)) if len(lg) > 2 else 0.0
    ra = wf - G(wf, 0.025)
    r_ = lambda x: float(np.sqrt(np.mean(x[ok] ** 2))) * 100
    print(f"{p.split('/')[-1]:14s} Fuge {np.median(fug) * 100 if fug else 0:4.1f} cm | Flanke {np.median(neig[rand]):4.1f} Grad | RMS 1-5/5-15/15-40 cm {r_(b1):.2f}/{r_(b2):.2f}/{r_(b3):.2f} cm | "
          f"Lage-Streuung {trend * 100:.1f} cm | Neigung >10/20/30 {np.mean(neig[ok] > 10):.2f}/{np.mean(neig[ok] > 20):.2f}/{np.mean(neig[ok] > 30):.2f} | Rauheit Kern {float(np.sqrt(np.mean(ra[kern] ** 2))) * 100:.2f} cm | Kern flach <2 Grad {np.mean(neig[kern] < 2):.2f}, Kern-Neigung median {np.median(neig[kern]):.1f} Grad | Kuppe Kern-Rand median {np.median(kup) * 100 if kup else 0:.1f} cm ({len(kup)}) | geglaettet 2 cm: Neigung 5-30 Grad {np.mean((ng2[ok] > 5) & (ng2[ok] <= 30)):.2f}, >45 Grad {np.mean(ng2[ok] > 45):.2f} | Plateau (Stein, 2 cm geglaettet, <2 Grad) {np.mean(ng2[st] < 2):.2f} | {len(lage)} Steine")
