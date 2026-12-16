"""P-S 16.12.2026 Zwischenfrage Koordinator: woher kommt die cm-Rauheit der V3-Steine, und traegt das Netz sie? Je Wand (Steinfenster wie vergleich.py):
Rauheit < 7 cm (RMS des Hochpasses Gauss 3,5 cm) je Stein fuer Kette-misch (lokale Feinrechnung tiefe_lokal, COLMAP PatchMatch 1-2 cm), Netz 5 cm (OpenMVS),
V3 (ICP), Spearman je Stein gegen Foto-Kontrast; Probe-Variante 'alt + Feinrechnung-Hochpass in den Steinen' mit derselben Fugenkorrelation (20 Proben, Seed 16).
Bild rau_<w>.jpg: Foto | Kette alt | alt+Fein-Rauheit | Netz 5 cm | V3 (Streiflicht). Nur CPU."""
import sys, os, json, numpy as np, cv2
from scipy import ndimage as ndi
from scipy.stats import spearmanr
H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_); sys.path.insert(0, os.path.join(H_, "..", ".."))
import vergleich as V, quader_raster as QR
out = []
for w, z0, z1 in (("w00", 3, 9), ("w05", 0, 6), ("w01", 1, 7), ("w07", 2, 8)):
    Z = dict(np.load(f"{V.REL}/{w}_misch.npz")); px = float(Z["px"]); H = Z["rel"].shape[0]
    lab = np.load(f"{V.AUS}/{w}_misch_so_lab.npy"); F = QR._fassade(Z, V.FFN); fb = V.foto_im_relief(Z, F, cv2.imread(f"{V.FFN}/ortho_{F['id']}.png"))
    foto = cv2.cvtColor(fb, cv2.COLOR_BGR2GRAY).astype(float); alt = np.load(f"{V.AUS}/{w}_misch_so.npy").astype(float)
    r = Z["rel"].astype(float); fein = np.asarray(Z["fein"], bool); hn, okn = QR.netz_ins_raster(Z, dict(np.load(f"{V.REL}/{w}.npz")))
    v3 = np.load(f"{V.AUS}/{w}_v3_z{z0}-{z1}.npy"); v3 = V.fuellen(v3) if np.isfinite(v3).any() else np.zeros_like(r)
    hp = lambda x: x - ndi.gaussian_filter(x, 0.035 / px)
    zz = (H - 1 - np.arange(H) + 0.5) * px; rows = np.where((zz >= z0) & (zz <= z1))[0]; sl = slice(rows.min(), rows.max() + 1)
    zone = ((zz >= z0) & (zz <= z1))[:, None] & (lab > 0)
    lz = np.where(ndi.binary_erosion(lab > 0, iterations=3) & zone, lab, 0); ids = np.unique(lz)[1:]
    je = lambda x: np.sqrt(np.asarray(ndi.mean(hp(x) ** 2, lz, ids)))
    rf, rn, rv, rp = je(r), je(hn), je(v3), je(foto); fa = np.asarray(ndi.mean(fein.astype(float), lz, ids)); m = fa > 0.8
    innen = ndi.binary_erosion(lab > 0, iterations=2) & fein
    rau = alt + np.where(innen, np.clip(hp(r), -0.03, 0.03), 0.0)
    J2 = cv2.morphologyEx(foto.astype(np.float32), cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    stein = ndi.binary_erosion(lab > 0, iterations=3); rng = np.random.default_rng(16); ii, jj = np.where(ndi.binary_erosion(stein, iterations=13))
    ok = (ii >= rows.min()) & (ii <= rows.max()); ii, jj = ii[ok], jj[ok]; P = []
    for q in rng.permutation(len(ii)):
        if all(abs(ii[q] - a) + abs(jj[q] - b) >= 30 for a, b in P): P.append((int(ii[q]), int(jj[q])))
        if len(P) >= 20: break
    fa_, fr_ = V.fugen_relief(alt, px), V.fugen_relief(rau, px)
    ka = np.array([V.korr(fa_[i - 12:i + 13, j - 12:j + 13], J2[i - 12:i + 13, j - 12:j + 13]) for i, j in P]); kr_ = np.array([V.korr(fr_[i - 12:i + 13, j - 12:j + 13], J2[i - 12:i + 13, j - 12:j + 13]) for i, j in P])
    e = dict(wand=w, steine=int(len(ids)), steine_fein=int(m.sum()), rauheit_rms_mm=dict(kette_misch_fein=round(float(np.median(rf[m])) * 1000, 1) if m.any() else None,
             netz_5cm=round(float(np.median(rn)) * 1000, 1), v3=round(float(np.median(rv)) * 1000, 1)),
             spearman_foto_kontrast=dict(misch=round(float(spearmanr(rf[m], rp[m])[0]), 2) if m.sum() > 5 else None, netz=round(float(spearmanr(rn, rp)[0]), 2), v3=round(float(spearmanr(rv, rp)[0]), 2)),
             fugenkorr_hell=dict(alt=round(float(np.median(ka)), 3), alt_plus_fein_rauheit=round(float(np.median(kr_)), 3), besser=int(np.sum(kr_ > ka))))
    out.append(e); print(json.dumps(e, ensure_ascii=False))
    S = lambda h: cv2.cvtColor(V.streif(h[sl], px), cv2.COLOR_GRAY2BGR)
    T = [cv2.resize(x, None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST) for x in (fb[sl], S(alt), S(rau), S(np.where(okn, hn, 0.0)), S(v3))]
    for x, t_ in zip(T, ["FOTO", "KETTE ALT", "ALT + FEINRECHNUNG-RAUHEIT", "NETZ 5 cm (OpenMVS)", "V3"]):
        cv2.rectangle(x, (0, 0), (x.shape[1], 26), (255, 255, 255), -1); cv2.putText(x, t_, (4, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 160), 2)
    sep = np.full((T[0].shape[0], 6, 3), 255, np.uint8); cv2.imwrite(f"{V.AUS}/rau_{w}.jpg", np.hstack(sum([[x, sep] for x in T], [])[:-1]), [cv2.IMWRITE_JPEG_QUALITY, 85])
json.dump(out, open(f"{V.AUS}/rauheit.json", "w"), indent=1, ensure_ascii=False)
