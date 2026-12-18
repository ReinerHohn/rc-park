"""P-S 16.12.2026 Steinflaechen-Relief aus dem Netz (RCPARK_STEIN_NETZ): gepaarte Fugenkorrelation + Bild je Wand
Foto | Kette alt (Foto-Bosse, Standard) | Kette Netz (RCPARK_STEIN_NETZ=1) | V3 (Handmodell, ICP in den Kettenrahmen).
Gleiche Proben wie der Bosse-Agent (tools/versuche/steinoberflaeche_1216/vergleich.py: 50x50 cm, Seed 16, Steinmaske aus dessen lab-Dateien, wo vorhanden).
Eingaben: stein_oberflaeche.py --aus mit RCPARK_STEIN_NETZ=0/1 (<w>_misch_so.npy / <w>_misch_netz_so.npy), v3_hoehen.py (<w>_v3.npy). Nur CPU.
Aufruf: tools/py tools/versuche/stein_netz_1216/vergleich.py w00 3 9 w05 0 6 w01 1 7 w07 2 8"""
import sys, os, json, numpy as np, cv2
from scipy import ndimage as ndi
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import quader_raster as QR
RUN = "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261216_161602"
REL = RUN + "/repo/modelle/schwabentor-1122/relief"; FFN = RUN + "/daten/fassade_fein"; AUS = "/media/oem/rcdaten/tmp/stein_netz_1216"
BOSSE = "/media/oem/rcdaten/tmp/steinoberflaeche_1216"


def foto_im_relief(Z, F, bild):
    R = F["raster"]; c = float(R["zelle"]); H, W = Z["rel"].shape; px = float(Z["px"]); u0, z0 = float(Z["u0"]), float(Z["z0"])
    a = np.asarray(Z["a"], float)[:2]; t = np.asarray(Z["t"], float)[:2]; o = np.asarray(F["o"], float); d = np.asarray(F["d"], float)
    uu = u0 + (np.arange(W) + 0.5) * px; zz = z0 + (H - 1 - np.arange(H) + 0.5) * px; uf = (a[None, :] + uu[:, None] * t[None, :] - o) @ d
    mx = ((uf - float(R["u0"])) / c - 0.5).astype(np.float32); my = ((float(R["z1"]) - zz) / c - 0.5).astype(np.float32)
    MX, MY = np.meshgrid(mx, my); return cv2.remap(bild, MX, MY, cv2.INTER_LINEAR)


def streif(h, px, az=135.0, el=20.0):
    gy, gx = np.gradient(h, px); gz = -gy
    nrm = np.dstack([-gx, -gz, np.ones_like(h)]); nrm /= np.linalg.norm(nrm, axis=2, keepdims=True)
    l = np.array([np.cos(np.radians(el)) * np.cos(np.radians(az)), np.cos(np.radians(el)) * np.sin(np.radians(az)), np.sin(np.radians(el))])
    return (np.clip(nrm @ l, 0, 1) * 255).astype(np.uint8)


def fugen_relief(h, px): return np.maximum(ndi.gaussian_filter(h, 0.10 / px / 2) - h, 0)


def korr(a, b):
    a = a - a.mean(); b = b - b.mean(); d = np.sqrt((a * a).sum() * (b * b).sum()); return float((a * b).sum() / d) if d > 0 else 0.0


def fuellen(h):
    ok = np.isfinite(h)
    if ok.all(): return h
    _, (ii, jj) = ndi.distance_transform_edt(~ok, return_indices=True); return h[ii, jj]


def kr(h, lab):
    v = []
    for k, s_ in enumerate(ndi.find_objects(lab), start=1):
        if s_ is None: continue
        m = lab[s_] == k; dt = ndi.distance_transform_edt(np.pad(m, 1))[1:-1, 1:-1]; r = dt.max()
        if r < 3: continue
        v.append(float(np.median(h[s_][dt >= 0.5 * r]) - np.median(h[s_][m & (dt <= max(1.5, 0.3 * r))])))
    return round(float(np.median(v)) * 100, 2) if v else None


def wand(w, z0_, z1_):
    Z = dict(np.load(f"{REL}/{w}_misch_q.npz")); F = QR._fassade(Z, FFN); px = float(Z["px"]); H, W = Z["rel"].shape
    alt = np.load(f"{AUS}/{w}_misch_so.npy").astype(float); lab = np.load(f"{AUS}/{w}_misch_so_lab.npy").astype(np.int32)
    net = np.load(f"{AUS}/{w}_misch_netz_so.npy").astype(float); lab_n = np.load(f"{AUS}/{w}_misch_netz_so_lab.npy").astype(np.int32)
    v3r = np.load(f"{AUS}/{w}_v3_z{z0_:g}-{z1_:g}.npy").astype(float)
    foto = foto_im_relief(Z, F, cv2.imread(f"{FFN}/ortho_{F['id']}.png"))
    zz = float(Z["z0"]) + (H - 1 - np.arange(H) + 0.5) * px; rows = np.where((zz >= z0_) & (zz <= z1_))[0]; sl = slice(rows.min(), rows.max() + 1)
    v3_leer = float(np.isnan(v3r[sl]).mean()); v3 = fuellen(np.where(np.isfinite(v3r), v3r, np.nan)) if np.isfinite(v3r).any() else np.zeros_like(alt)
    g = cv2.cvtColor(foto, cv2.COLOR_BGR2GRAY).astype(np.float32)
    J = cv2.morphologyEx(g, cv2.MORPH_BLACKHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    J2 = cv2.morphologyEx(g, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    # Steinmaske wie der Bosse-Agent (lab_alt | lab_neu seiner Laeufe), sonst eigene lab
    la, ln = f"{BOSSE}/{w}_misch_alt_so_lab.npy", f"{BOSSE}/{w}_misch_so_lab.npy"
    gleiche = os.path.exists(la) and os.path.exists(ln)
    stein = ndi.binary_erosion((np.load(la) > 0) | (np.load(ln) > 0), iterations=3) if gleiche else ndi.binary_erosion(lab > 0, iterations=3)
    erg = dict(wand=w, fassade=F["id"], z=[z0_, z1_], proben_wie_bosse=gleiche, lab_gleich=bool(np.array_equal(lab, lab_n)), v3_leer_im_fenster=round(v3_leer, 3))
    rng = np.random.default_rng(16); ii, jj = np.where(ndi.binary_erosion(stein, iterations=13)); ok = (ii >= rows.min()) & (ii <= rows.max()); ii, jj = ii[ok], jj[ok]; P = []
    for q in rng.permutation(len(ii)):
        if all(abs(ii[q] - a) + abs(jj[q] - b) >= 30 for a, b in P): P.append((int(ii[q]), int(jj[q])))
        if len(P) >= 20: break
    erg["proben"] = [dict(u_m=round(float(Z["u0"]) + (j + 0.5) * px, 2), z_m=round(float(zz[i]), 2)) for i, j in P]
    fa, fn, fv = fugen_relief(alt, px), fugen_relief(net, px), fugen_relief(v3, px)
    sm = stein & (np.arange(H)[:, None] >= rows.min()) & (np.arange(H)[:, None] <= rows.max())
    for nm, J_ in (("hell", J2), ("dunkel", J)):
        ka = np.array([korr(fa[i - 12:i + 13, j - 12:j + 13], J_[i - 12:i + 13, j - 12:j + 13]) for i, j in P])
        kn = np.array([korr(fn[i - 12:i + 13, j - 12:j + 13], J_[i - 12:i + 13, j - 12:j + 13]) for i, j in P])
        kv = np.array([korr(fv[i - 12:i + 13, j - 12:j + 13], J_[i - 12:i + 13, j - 12:j + 13]) for i, j in P])
        # V3 fair: bester Versatz je Wand (+-10 cm) - V3 hat eigene Registrierung (Variantenprobe: V3 zu schwach fuer Versatzschaetzung)
        best = (0, 0, korr(fv[sm], J_[sm]))
        for di in range(-5, 6):
            for dj in range(-5, 6):
                k_ = korr(np.roll(fv, (di, dj), (0, 1))[sm], J_[sm])
                if k_ > best[2]: best = (di, dj, k_)
        fvs = np.roll(fv, best[:2], (0, 1))
        kvs = np.array([korr(fvs[i - 12:i + 13, j - 12:j + 13], J_[i - 12:i + 13, j - 12:j + 13]) for i, j in P])
        erg["fugenkorr_" + nm] = dict(alt_median=round(float(np.median(ka)), 3), netz_median=round(float(np.median(kn)), 3), v3_median=round(float(np.median(kv)), 3),
                                     v3_verschoben_median=round(float(np.median(kvs)), 3), v3_versatz_cm=[best[0] * 2, best[1] * 2],
                                     netz_besser_als_alt=int(np.sum(kn > ka)), gesamt_alt=round(korr(fa[sm], J_[sm]), 3), gesamt_netz=round(korr(fn[sm], J_[sm]), 3),
                                     gesamt_v3=round(korr(fv[sm], J_[sm]), 3), gesamt_v3_verschoben=round(best[2], 3))
    erg["kern_minus_rand_cm"] = dict(alt=kr(alt, lab), netz=kr(net, lab), v3=kr(v3 - ndi.gaussian_filter(v3, 1.0 / px), lab))
    S = lambda h: cv2.cvtColor(streif(h[sl], px), cv2.COLOR_GRAY2BGR)
    k = 2; T = [cv2.resize(x, None, fx=k, fy=k, interpolation=cv2.INTER_NEAREST) for x in (foto[sl], S(alt), S(net), S(v3))]
    tit = ["FOTO Wandbild", "KETTE ALT (Foto-Bosse)", "KETTE NETZ (RCPARK_STEIN_NETZ)", "V3 Handmodell (ICP)"]
    for x, t_ in zip(T, tit): cv2.rectangle(x, (0, 0), (x.shape[1], 26), (255, 255, 255), -1); cv2.putText(x, t_, (4, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 160), 2)
    for x in T:
        for i, j in P:
            if rows.min() <= i <= rows.max(): cv2.rectangle(x, ((j - 12) * k, (i - rows.min() - 12) * k), ((j + 13) * k, (i - rows.min() + 13) * k), (0, 200, 255), 1)
    sep = np.full((T[0].shape[0], 6, 3), 255, np.uint8); B = np.hstack(sum([[x, sep] for x in T], [])[:-1])
    cv2.imwrite(f"{AUS}/vergleich_{w}_z{z0_:g}-{z1_:g}.jpg", B, [cv2.IMWRITE_JPEG_QUALITY, 88])
    # Nahbild 6 Proben 4-fach: Foto | alt | netz | v3
    zeilen = []
    for i, j in P[:6]:
        c_ = [cv2.resize(x[i - 12:i + 13, j - 12:j + 13], (150, 150), interpolation=cv2.INTER_NEAREST) for x in
              (foto, cv2.cvtColor(streif(alt, px), cv2.COLOR_GRAY2BGR), cv2.cvtColor(streif(net, px), cv2.COLOR_GRAY2BGR), cv2.cvtColor(streif(v3, px), cv2.COLOR_GRAY2BGR))]
        zeilen.append(np.hstack(sum([[x, np.full((150, 4, 3), 255, np.uint8)] for x in c_], [])[:-1]))
    if zeilen: cv2.imwrite(f"{AUS}/nah_{w}.jpg", np.vstack(sum([[z_, np.full((4, zeilen[0].shape[1], 3), 255, np.uint8)] for z_ in zeilen], [])[:-1]))
    return erg


if __name__ == "__main__":
    a = sys.argv[1:]; out = []
    for k in range(0, len(a), 3): out.append(wand(a[k], float(a[k + 1]), float(a[k + 2])))
    json.dump(out, open(f"{AUS}/kennzahlen.json", "w"), indent=1, ensure_ascii=False)
    for e in out:
        print(e["wand"], "z", e["z"], "wie Bosse", e["proben_wie_bosse"], "lab gleich", e["lab_gleich"], "V3 leer", e["v3_leer_im_fenster"])
        for nm in ("hell", "dunkel"): print("  ", nm, json.dumps(e["fugenkorr_" + nm]))
        print("   Kern-Rand cm", e["kern_minus_rand_cm"])
