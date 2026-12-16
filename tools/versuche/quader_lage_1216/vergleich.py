"""P-S 16.12.2026 Quaderlagen (w05 Sockel hochkant): Kopie von steinoberflaeche_1216/vergleich.py, alt = gleicher Code ohne _lagen_plausibel (alt/lauf.sh, HEAD quader_raster),
neu = mit Fix; beide per stein_oberflaeche.py --aus aus kurz_20261216_161602. Zusaetzlich: Steinform je Zone (Breite/Hoehe, Anteil hochkant).
Nur CPU. Aufruf: tools/py tools/versuche/steinoberflaeche_1216/vergleich.py w00 z0 z1 [w05 z0 z1 ...]"""
import sys, os, json, numpy as np, cv2
from scipy import ndimage as ndi
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import quader_raster as QR
RUN = "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261216_161602"
REL = RUN + "/repo/modelle/schwabentor-1122/relief"; FFN = RUN + "/daten/fassade_fein"; AUS = "/media/oem/rcdaten/tmp/quader_lage_1216"


def foto_im_relief(Z, F, bild):
    """Wandbild (Raster der Fassade F) in das Reliefraster Z (Zeile 0 = oben)."""
    R = F["raster"]; c = float(R["zelle"]); H, W = Z["rel"].shape; px = float(Z["px"]); u0, z0 = float(Z["u0"]), float(Z["z0"])
    a = np.asarray(Z["a"], float)[:2]; t = np.asarray(Z["t"], float)[:2]; o = np.asarray(F["o"], float); d = np.asarray(F["d"], float)
    uu = u0 + (np.arange(W) + 0.5) * px; zz = z0 + (H - 1 - np.arange(H) + 0.5) * px; uf = (a[None, :] + uu[:, None] * t[None, :] - o) @ d
    mx = ((uf - float(R["u0"])) / c - 0.5).astype(np.float32); my = ((float(R["z1"]) - zz) / c - 0.5).astype(np.float32)
    MX, MY = np.meshgrid(mx, my); return cv2.remap(bild, MX, MY, cv2.INTER_AREA if False else cv2.INTER_LINEAR)


def streif(h, px, az=135.0, el=20.0):
    gy, gx = np.gradient(h, px); gz = -gy                                # Zeile nach unten = z faellt
    nrm = np.dstack([-gx, -gz, np.ones_like(h)]); nrm /= np.linalg.norm(nrm, axis=2, keepdims=True)
    l = np.array([np.cos(np.radians(el)) * np.cos(np.radians(az)), np.cos(np.radians(el)) * np.sin(np.radians(az)), np.sin(np.radians(el))])
    return (np.clip(nrm @ l, 0, 1) * 255).astype(np.uint8)


def fugen_relief(h, px):
    return np.maximum(ndi.gaussian_filter(h, 0.10 / px / 2) - h, 0)


def korr(a, b):
    a = a - a.mean(); b = b - b.mean(); d = np.sqrt((a * a).sum() * (b * b).sum()); return float((a * b).sum() / d) if d > 0 else 0.0


def rand(lab):
    r = np.zeros(lab.shape, bool); r[:-1] |= lab[:-1] != lab[1:]; r[:, :-1] |= lab[:, :-1] != lab[:, 1:]; return r & (ndi.grey_dilation(lab, 3) > 0)


def wand(w, z0_, z1_):
    Z = dict(np.load(f"{REL}/{w}_misch_q.npz")); F = QR._fassade(Z, FFN); px = float(Z["px"]); H, W = Z["rel"].shape
    alt = np.load(f"{AUS}/alt/{w}_misch_so.npy").astype(float); lab_alt = np.load(f"{AUS}/alt/{w}_misch_so_lab.npy").astype(np.int32)   # gleicher Code ohne Lagen-Fix
    neu = np.load(f"{AUS}/{w}_misch_so.npy").astype(float); lab_neu = np.load(f"{AUS}/{w}_misch_so_lab.npy").astype(np.int32)
    foto = foto_im_relief(Z, F, cv2.imread(f"{FFN}/ortho_{F['id']}.png"))
    zz = float(Z["z0"]) + (H - 1 - np.arange(H) + 0.5) * px; rows = np.where((zz >= z0_) & (zz <= z1_))[0]; sl = slice(rows.min(), rows.max() + 1)
    g = cv2.cvtColor(foto, cv2.COLOR_BGR2GRAY).astype(np.float32)
    J = cv2.morphologyEx(g, cv2.MORPH_BLACKHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))   # dunkle Linien <= 10 cm (2-cm-Raster)
    J2 = cv2.morphologyEx(g, cv2.MORPH_TOPHAT, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))     # helle Fugen (Moertel)
    stein = ndi.binary_erosion((lab_alt > 0) | (lab_neu > 0), iterations=3)
    erg = dict(wand=w, fassade=F["id"], z=[z0_, z1_])
    # gepaarte Fugenkorrelation: Rillenbild des Modells gegen Foto-Fugenbild (hell und dunkel), Stichproben 50x50 cm in der Steinzone, gleiche Orte alt/neu
    rng = np.random.default_rng(16); ii, jj = np.where(ndi.binary_erosion(stein, iterations=13)); ok = (ii >= rows.min()) & (ii <= rows.max()); ii, jj = ii[ok], jj[ok]; P = []
    for q in rng.permutation(len(ii)):
        if all(abs(ii[q] - a) + abs(jj[q] - b) >= 30 for a, b in P): P.append((int(ii[q]), int(jj[q])))
        if len(P) >= 20: break
    for nm, J_ in (("dunkel", J), ("hell", J2)):
        fa = fugen_relief(alt, px); fn = fugen_relief(neu, px)
        ka = [korr(fa[i - 12:i + 13, j - 12:j + 13], J_[i - 12:i + 13, j - 12:j + 13]) for i, j in P]; kn = [korr(fn[i - 12:i + 13, j - 12:j + 13], J_[i - 12:i + 13, j - 12:j + 13]) for i, j in P]
        erg["fugenkorr_" + nm] = dict(proben=len(P), alt_median=round(float(np.median(ka)), 3), neu_median=round(float(np.median(kn)), 3),
                                     neu_besser=int(np.sum(np.array(kn) > np.array(ka))), gesamt_alt=round(korr(fa[stein], J_[stein]), 3), gesamt_neu=round(korr(fn[stein], J_[stein]), 3))
    # Kern minus Rand je Stein (gebaut) alt/neu
    def kr(h, lab):
        v = []
        for k, s_ in enumerate(ndi.find_objects(lab), start=1):
            if s_ is None: continue
            m = lab[s_] == k; dt = ndi.distance_transform_edt(np.pad(m, 1))[1:-1, 1:-1]; r = dt.max()
            if r < 3: continue
            v.append(float(np.median(h[s_][dt >= 0.5 * r]) - np.median(h[s_][m & (dt <= max(1.5, 0.3 * r))])))
        return round(float(np.median(v)) * 100, 2) if v else None
    def form(lab):
        r = []
        for s_ in ndi.find_objects(lab):
            if s_ is None: continue
            if z0_ <= zz[(s_[0].start + s_[0].stop) // 2] <= z1_: r.append(((s_[1].stop - s_[1].start) / (s_[0].stop - s_[0].start), (s_[0].stop - s_[0].start) * px))
        r = np.array(r).reshape(-1, 2)
        return dict(steine=len(r), breite_je_hoehe_median=round(float(np.median(r[:, 0])), 2) if len(r) else None, hochkant=int((r[:, 0] < 1.0).sum()), hoehe_max_m=round(float(r[:, 1].max()), 2) if len(r) else None,
                    flaeche_belegt=round(float((lab[sl] > 0).mean()), 3))
    erg["steinform"] = dict(alt=form(lab_alt), neu=form(lab_neu))
    erg["kern_minus_rand_cm"] = dict(alt=kr(alt, lab_alt), neu=kr(neu, lab_neu))
    # Bild: Foto | alt | neu (Streiflicht oben links) + Foto mit Umriss alt (rot) / neu (gruen)
    S = lambda h: cv2.cvtColor(streif(h[sl], px), cv2.COLOR_GRAY2BGR)
    ov = foto[sl].copy(); ov[rand(lab_alt)[sl]] = (0, 0, 255); ov2 = foto[sl].copy(); ov2[rand(lab_neu)[sl]] = (0, 255, 0)
    k = int(os.environ.get("ZOOM", "2")); T = [cv2.resize(x, None, fx=k, fy=k, interpolation=cv2.INTER_NEAREST) for x in (foto[sl], S(alt), S(neu), ov, ov2)]
    tit = ["FOTO Wandbild (Median)", "ALT (ohne Lagen-Fix)", "NEU (Lagen plausibel)", "Umriss ALT (rot)", "Umriss NEU (gruen)"]
    for x, t_ in zip(T, tit): cv2.rectangle(x, (0, 0), (x.shape[1], 26), (255, 255, 255), -1); cv2.putText(x, t_, (4, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 0, 160), 2)
    sep = np.full((T[0].shape[0], 6, 3), 255, np.uint8); B = np.hstack(sum([[x, sep] for x in T], [])[:-1])
    cv2.imwrite(f"{AUS}/vergleich_{w}_z{z0_:g}-{z1_:g}.jpg", B, [cv2.IMWRITE_JPEG_QUALITY, 88])
    # Stichprobe 10 Kanten: 50x50-cm-Ausschnitte an Umrissstellen, die sich geaendert haben (Foto | Foto+alt | Foto+neu | neu Streiflicht), 4-fach
    ch = (lab_neu != lab_alt) & stein; ci, cj = np.where(ch); ok = (ci >= rows.min() + 13) & (ci <= rows.max() - 13) & (cj >= 13) & (cj < W - 13); ci, cj = ci[ok], cj[ok]; Q = []
    for q in np.random.default_rng(7).permutation(len(ci)):
        if all(abs(ci[q] - a) + abs(cj[q] - b) >= 40 for a, b in Q): Q.append((int(ci[q]), int(cj[q])))
        if len(Q) >= 10: break
    zeilen = []; oa = foto.copy(); oa[rand(lab_alt)] = (0, 0, 255); on = foto.copy(); on[rand(lab_neu)] = (0, 255, 0); sn = S(neu) if False else cv2.cvtColor(streif(neu, px), cv2.COLOR_GRAY2BGR)
    for i, j in Q:
        c_ = [cv2.resize(x[i - 12:i + 13, j - 12:j + 13], (150, 150), interpolation=cv2.INTER_NEAREST) for x in (foto, oa, on, sn)]
        zeilen.append(np.hstack(sum([[x, np.full((150, 4, 3), 255, np.uint8)] for x in c_], [])[:-1]))
    if zeilen: cv2.imwrite(f"{AUS}/kanten_{w}.jpg", np.vstack(sum([[z_, np.full((4, zeilen[0].shape[1], 3), 255, np.uint8)] for z_ in zeilen], [])[:-1]))
    erg["kanten_stichprobe"] = [dict(u_m=round(float(Z["u0"]) + j * px, 2), z_m=round(float(zz[i]), 2)) for i, j in Q]
    return erg


if __name__ == "__main__":
    a = sys.argv[1:]; out = []
    for k in range(0, len(a), 3): out.append(wand(a[k], float(a[k + 1]), float(a[k + 2])))
    json.dump(out, open(f"{AUS}/kennzahlen_{'_'.join(a[::3])}_{a[1]}-{a[2]}.json", "w"), indent=1, ensure_ascii=False); print(json.dumps(out, ensure_ascii=False, indent=1))
