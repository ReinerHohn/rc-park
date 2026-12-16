"""P-S 16.12.2026 Erweiterung: WANDRELIEF insgesamt wie V3 (Netz-Hoehenbild als Platte vor der Wandebene, geklemmt) gegen Kette alt und V3, je Wand.
Kette alt = gebautes Relief der Kette 161602 (relief/<w>_misch_q_kb_kg.npz, sonst _q_kb/_q), Kette Netz = relief/<w>.npz (OpenMVS, 5 cm, Klemme -0,10/+0,15)
ins 2-cm-Raster, Ebene (robust) abgezogen, Loecher = Wandebene; V3 = v3_hoehen.py (ICP). Fenster = ganze misch-Hoehe (w00 0-9 m, sonst 0-12 m), ohne Oeffnungen.
Masse: (1) Fugenkorrelation hell/dunkel gesamt + 20 Proben (Seed 16) ueber die ganze Wand; (2) Foto-Kantenmass: Korrelation Kantenstaerke Relief
(Gradient des 25-cm-Hochpasses) gegen Kantenstaerke Foto; (3) Putz-Ruhe: RMS 25-cm-Hochpass auf Foto-Putz (Maske 'putz' der Kette, soll klein).
Bild wand_<w>.jpg: Foto | Kette alt | Kette Netz | V3 (Streiflicht). Nur CPU."""
import sys, os, json, numpy as np, cv2
from scipy import ndimage as ndi
H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_); sys.path.insert(0, os.path.join(H_, "..", ".."))
import vergleich as V, quader_raster as QR


def ebene_weg(h, ok):
    ii, jj = np.nonzero(ok); A = np.c_[ii, jj, np.ones(len(ii))]; c = np.linalg.lstsq(A, h[ok], rcond=None)[0]
    for _ in range(2):
        r = h[ok] - A @ c; m = np.abs(r) < 2.5 * np.median(np.abs(r)) + 1e-6; c = np.linalg.lstsq(A[m], h[ok][m], rcond=None)[0]
    I, J = np.indices(h.shape); return h - (c[0] * I + c[1] * J + c[2])


out = []
for w, z0, z1 in (("w00", 0, 9), ("w05", 0, 12), ("w01", 0, 12), ("w07", 0, 12)):
    Z = dict(np.load(f"{V.REL}/{w}_misch.npz")); px = float(Z["px"]); H = Z["rel"].shape[0]
    f_alt = next(f for f in (f"{V.REL}/{w}_misch_q_kb_kg.npz", f"{V.REL}/{w}_misch_q_kb.npz", f"{V.REL}/{w}_misch_q.npz") if os.path.exists(f))
    alt = np.load(f_alt)["rel"].astype(float); F = QR._fassade(Z, V.FFN); fb = V.foto_im_relief(Z, F, cv2.imread(f"{V.FFN}/ortho_{F['id']}.png"))
    g = cv2.cvtColor(fb, cv2.COLOR_BGR2GRAY).astype(np.float32)
    hn, okn = QR.netz_ins_raster(Z, dict(np.load(f"{V.REL}/{w}.npz"))); net = np.where(okn, ebene_weg(hn, okn), 0.0)
    v3 = np.load(f"{V.AUS}/{w}_v3_z{z0}-{z1}.npy"); v3_leer = float(np.isnan(v3).mean()); v3 = V.fuellen(v3)
    zz = (H - 1 - np.arange(H) + 0.5) * px; rows = np.where((zz >= z0) & (zz <= z1))[0]; sl = slice(rows.min(), rows.max() + 1)
    oe = np.asarray(Z["oeffnung"], bool) if "oeffnung" in Z else np.zeros_like(alt, bool)
    fenster = ((zz >= z0) & (zz <= z1))[:, None] & ~ndi.binary_dilation(oe, iterations=5)
    putz = np.asarray(Z["putz"], bool) & fenster if "putz" in Z else np.zeros_like(fenster)
    J = cv2.morphologyEx(g, cv2.MORPH_BLACKHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))); J2 = cv2.morphologyEx(g, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    hp = lambda x: x - ndi.gaussian_filter(x, 0.125 / px)
    kant = lambda x: ndi.gaussian_filter(np.hypot(*np.gradient(ndi.gaussian_filter(x, 1.0))), 1.0)
    fk = kant(g.astype(float)); V_ = dict(alt=alt, netz=net, v3=v3)
    rng = np.random.default_rng(16); ii, jj = np.where(ndi.binary_erosion(fenster, iterations=13)); P = []
    for q in rng.permutation(len(ii)):
        if all(abs(ii[q] - a) + abs(jj[q] - b) >= 30 for a, b in P): P.append((int(ii[q]), int(jj[q])))
        if len(P) >= 20: break
    e = dict(wand=w, z=[z0, z1], kette_alt=os.path.basename(f_alt), v3_leer=round(v3_leer, 3), netz_gueltig=round(float(okn[fenster].mean()), 3), putz_anteil=round(float(putz.sum() / max(fenster.sum(), 1)), 3))
    for nm, x in V_.items():
        fr = V.fugen_relief(x, px)
        kp = [V.korr(fr[i - 12:i + 13, j - 12:j + 13], J2[i - 12:i + 13, j - 12:j + 13]) for i, j in P]
        e[nm] = dict(fugenkorr_hell_gesamt=round(V.korr(fr[fenster], J2[fenster]), 3), fugenkorr_hell_median20=round(float(np.median(kp)), 3),
                     fugenkorr_dunkel_gesamt=round(V.korr(fr[fenster], J[fenster]), 3), kantenkorr=round(V.korr(kant(hp(x))[fenster], fk[fenster]), 3),
                     putz_rms_mm=round(float(np.sqrt(np.mean(hp(x)[putz] ** 2))) * 1000, 1) if putz.any() else None)
    out.append(e); print(json.dumps(e, ensure_ascii=False), flush=True)
    S = lambda h: cv2.cvtColor(V.streif(h[sl], px), cv2.COLOR_GRAY2BGR)
    T = [cv2.resize(x, None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST) for x in (fb[sl], S(alt), S(net), S(v3))]
    for x, t_ in zip(T, ["FOTO", "KETTE ALT (" + os.path.basename(f_alt)[:-4] + ")", "KETTE NETZ-PLATTE (wie V3)", "V3 (ICP)"]):
        cv2.rectangle(x, (0, 0), (x.shape[1], 26), (255, 255, 255), -1); cv2.putText(x, t_, (4, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 160), 2)
    sep = np.full((T[0].shape[0], 6, 3), 255, np.uint8); B = np.hstack(sum([[x, sep] for x in T], [])[:-1])
    cv2.imwrite(f"{V.AUS}/wand_{w}.jpg", cv2.resize(B, None, fx=0.6, fy=0.6, interpolation=cv2.INTER_AREA), [cv2.IMWRITE_JPEG_QUALITY, 85])
json.dump(out, open(f"{V.AUS}/wandrelief.json", "w"), indent=1, ensure_ascii=False)
