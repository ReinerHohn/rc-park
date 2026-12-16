"""P-S 16.12.2026 RCPARK_STEIN_RAUH (Feinrechnungs-Rauheit in den Steinen): Bild je Wand Foto | Kette alt | Kette neu (rauh) | V3 + Nahbild,
Rauheit RMS je Stein (Hochpass 3,5 cm, Median, Steine 3 Zellen erodiert) alt / neu / V3, Fugenkorrelation hell (gleiche Proben wie vergleich.py).
Eingaben: stein_oberflaeche.py --aus mit RCPARK_STEIN_RAUH=0/1 (<w>_misch_so.npy / <w>_misch_rauh_so.npy), v3_hoehen.py. Nur CPU.
Aufruf: tools/py tools/versuche/stein_netz_1216/vergleich_rauh.py w00 3 9 [w05 0 6 ...]"""
import sys, os, json, numpy as np, cv2
from scipy import ndimage as ndi
H_ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H_); sys.path.insert(0, os.path.join(H_, "..", ".."))
import vergleich as V, quader_raster as QR


def wand(w, z0, z1):
    Z = dict(np.load(f"{V.REL}/{w}_misch_q.npz")); F = QR._fassade(Z, V.FFN); px = float(Z["px"]); H = Z["rel"].shape[0]
    alt = np.load(f"{V.AUS}/{w}_misch_so.npy").astype(float); lab = np.load(f"{V.AUS}/{w}_misch_so_lab.npy").astype(np.int32)
    neu = np.load(f"{V.AUS}/{w}_misch_rauh_so.npy").astype(float); v3 = V.fuellen(np.load(f"{V.AUS}/{w}_v3_z{z0:g}-{z1:g}.npy").astype(float))
    fb = V.foto_im_relief(Z, F, cv2.imread(f"{V.FFN}/ortho_{F['id']}.png")); g = cv2.cvtColor(fb, cv2.COLOR_BGR2GRAY).astype(np.float32)
    zz = (H - 1 - np.arange(H) + 0.5) * px; rows = np.where((zz >= z0) & (zz <= z1))[0]; sl = slice(rows.min(), rows.max() + 1)
    lz = np.where(ndi.binary_erosion(lab > 0, iterations=3) & ((zz >= z0) & (zz <= z1))[:, None], lab, 0); ids = np.unique(lz)[1:]
    hp = lambda x: x - ndi.gaussian_filter(x, 0.035 / px)
    rms = lambda x: round(float(np.median(np.sqrt(np.asarray(ndi.mean(hp(x) ** 2, lz, ids))))) * 1000, 1)
    J2 = cv2.morphologyEx(g, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    la, ln = f"{V.BOSSE}/{w}_misch_alt_so_lab.npy", f"{V.BOSSE}/{w}_misch_so_lab.npy"; gleiche = os.path.exists(la) and os.path.exists(ln)
    stein = ndi.binary_erosion((np.load(la) > 0) | (np.load(ln) > 0), iterations=3) if gleiche else ndi.binary_erosion(lab > 0, iterations=3)
    rng = np.random.default_rng(16); ii, jj = np.where(ndi.binary_erosion(stein, iterations=13)); ok = (ii >= rows.min()) & (ii <= rows.max()); ii, jj = ii[ok], jj[ok]; P = []
    for q in rng.permutation(len(ii)):
        if all(abs(ii[q] - a) + abs(jj[q] - b) >= 30 for a, b in P): P.append((int(ii[q]), int(jj[q])))
        if len(P) >= 20: break
    fa, fn = V.fugen_relief(alt, px), V.fugen_relief(neu, px)
    ka = np.array([V.korr(fa[i - 12:i + 13, j - 12:j + 13], J2[i - 12:i + 13, j - 12:j + 13]) for i, j in P]); kn = np.array([V.korr(fn[i - 12:i + 13, j - 12:j + 13], J2[i - 12:i + 13, j - 12:j + 13]) for i, j in P])
    e = dict(wand=w, z=[z0, z1], steine=int(len(ids)), rauheit_rms_mm=dict(alt=rms(alt), neu=rms(neu), v3=rms(v3)),
             fugenkorr_hell=dict(alt=round(float(np.median(ka)), 3), neu=round(float(np.median(kn)), 3), neu_besser=int(np.sum(kn > ka)), proben_wie_bosse=gleiche),
             hoehe_h0_mm=dict(neu_rms=round(rms(neu) / 87, 3), neu_p99=round(float(np.percentile(np.abs(neu - alt)[lab > 0], 99)) * 1000 / 87, 3)))
    S = lambda h: cv2.cvtColor(V.streif(h[sl], px), cv2.COLOR_GRAY2BGR)
    T = [cv2.resize(x, None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST) for x in (fb[sl], S(alt), S(neu), S(v3))]
    for x, t_ in zip(T, ["FOTO", "KETTE ALT (Foto-Bosse)", "KETTE NEU (RCPARK_STEIN_RAUH)", "V3 (ICP)"]):
        cv2.rectangle(x, (0, 0), (x.shape[1], 26), (255, 255, 255), -1); cv2.putText(x, t_, (4, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 160), 2)
    sep = np.full((T[0].shape[0], 6, 3), 255, np.uint8); B = np.hstack(sum([[x, sep] for x in T], [])[:-1])
    if B.shape[1] > 2600: B = cv2.resize(B, None, fx=2600 / B.shape[1], fy=2600 / B.shape[1], interpolation=cv2.INTER_AREA)
    cv2.imwrite(f"{V.AUS}/rauh_{w}_z{z0:g}-{z1:g}.jpg", B, [cv2.IMWRITE_JPEG_QUALITY, 85])
    zeilen = []
    for i, j in P[:5]:
        c_ = [cv2.resize(x[i - 12:i + 13, j - 12:j + 13], (150, 150), interpolation=cv2.INTER_NEAREST) for x in
              (fb, cv2.cvtColor(V.streif(alt, px), cv2.COLOR_GRAY2BGR), cv2.cvtColor(V.streif(neu, px), cv2.COLOR_GRAY2BGR), cv2.cvtColor(V.streif(v3, px), cv2.COLOR_GRAY2BGR))]
        zeilen.append(np.hstack(sum([[x, np.full((150, 4, 3), 255, np.uint8)] for x in c_], [])[:-1]))
    cv2.imwrite(f"{V.AUS}/rauh_nah_{w}.jpg", np.vstack(sum([[z_, np.full((4, zeilen[0].shape[1], 3), 255, np.uint8)] for z_ in zeilen], [])[:-1]))
    return e


if __name__ == "__main__":
    a = sys.argv[1:]; out = []
    for k in range(0, len(a), 3): out.append(wand(a[k], float(a[k + 1]), float(a[k + 2]))); print(json.dumps(out[-1], ensure_ascii=False), flush=True)
    f = f"{V.AUS}/rauh_kennzahlen.json"; alt_ = {e["wand"]: e for e in (json.load(open(f)) if os.path.exists(f) else [])}; alt_.update({e["wand"]: e for e in out})
    json.dump(list(alt_.values()), open(f, "w"), indent=1, ensure_ascii=False)
