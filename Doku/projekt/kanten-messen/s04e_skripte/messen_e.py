"""S04e NUR MESSEN (10.12.2026): Ist die Trennschaerfe an Ort 8 (Brunnenstock) durch SfM-POSEN-/Toleranzfehler der Ort-8-Kameras begrenzt?
Gleiche STL kurz_20261210_113528, gleiche Kameras (orte.json aus S04c), gleicher Messweg S04c (messen_c.py: Funktionen per exec uebernommen).
(1) Posenfehler je Kamera, zwei unabhaengige Lineale:
   A SIFT-Paare (nur Fotos, nur Bildteil des Ort-Kastens +2 m, ohne Stoerer/Himmel): Inlier per freier F-Matrix (RANSAC 3 px, posenfrei), dann
     symmetrischer Epipolarabstand unter den SfM-POSEN (px). Misst genau die Relativlage Quelle->Partner, die der Sweep braucht (quer zur Epipolare).
   B Modellkante -> naechste richtungsgleiche Fotokante (kt['bin'], Klasse +-1) an Wand-/Umrisskanten im Ort-Kasten (+1 m), Stockkasten ausgeschlossen.
     Mischt Pose UND Modellform (ehrlich: nur Obergrenze fuer den Posenfehler).
(2) kt_tol je Kamera (= max(KT_TOL_PX 2, kam_px Turmumriss gegen Himmel)).
(3) Teilmengen Ort 8: beste k nach Lineal A gegen Zufalls-k (gleiche Zahl, 5 Seeds) und schlechteste; V0 + V3g, gleiche Definition ts().
Aufruf: python messen_e.py <worktree> <aus>"""
import sys, os, json, math, time
W_ = sys.argv[1]; AUS_ = sys.argv[2]
_src = open("/media/oem/rcdaten/tmp/s04c_trenn/messen_c.py").read().split("\nAF.kantentiefe = abfangen")[0]
exec(compile(_src, "/media/oem/rcdaten/tmp/s04c_trenn/messen_c.py", "exec"))
torch.set_num_threads(2); cv2.setNumThreads(2)


def ecken(B): return np.array([[x, y, z] for x in (B[0][0], B[1][0]) for y in (B[0][1], B[1][1]) for z in (B[0][2], B[1][2])], float)


def kasten_maske(inf, B):
    H, W = inf["H"], inf["W"]; u, v, z = AF._kt_proj(ecken(B), inf); m = np.zeros((H, W), np.uint8)
    if (z <= 0.3).any(): return np.ones((H, W), bool)          # Kasten reicht hinter die Kamera: ganzes Bild (selten, gezaehlt)
    cv2.fillConvexPoly(m, cv2.convexHull(np.stack([u, v], 1).astype(np.int32)), 1); return m.astype(bool)


def stoermaske(inf):
    st = inf["stoer"] | (inf["sky"] if inf.get("sky") is not None else False)
    return cv2.dilate(st.astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool)


def lineal_b(inf, Bort, Bstock):
    H, W = inf["H"], inf["W"]; me = np.unpackbits(inf["me"])[:H * W].reshape(H, W).astype(bool)
    reg = kasten_maske(inf, (np.asarray(Bort[0]) - 1.0, np.asarray(Bort[1]) + 1.0)) & ~stoermaske(inf)
    if Bstock is not None: reg &= ~kasten_maske(inf, (Bstock[0] - 0.5, Bstock[1] + 0.5))
    sel = me & reg
    if sel.sum() < 50: return None
    g = cv2.GaussianBlur(me.astype(np.float32), (0, 0), 1.5); gx = cv2.Sobel(g, cv2.CV_32F, 1, 0); gy = cv2.Sobel(g, cv2.CV_32F, 0, 1)
    ang = (np.degrees(np.arctan2(gy, gx))) % 180.0; b = (ang // 22.5).astype(np.int32) % 8
    kb = inf["kt"]["bin"]; dts = []
    for i in range(8):
        s_ = kb == i + 1
        dts.append(cv2.distanceTransform((~s_).astype(np.uint8), cv2.DIST_L2, 5) if s_.any() else np.full((H, W), 1e4, np.float32))
    ys, xs = np.nonzero(sel); bb = b[ys, xs]
    D8 = np.stack(dts); d = np.min(np.stack([D8[(bb + k) % 8, ys, xs] for k in (-1, 0, 1)]), 0)
    tr = d <= 15.0
    return dict(kantenpx=int(len(d)), treffer15=round(float(tr.mean()), 3), median=round(float(np.median(d[tr])), 2) if tr.any() else None,
                q90=round(float(np.quantile(d[tr], 0.9)), 2) if tr.any() else None, d=d[tr])


_SIFT = {}
def sift(inf, Bort):
    nr = inf["nr"]
    if nr not in _SIFT:
        g = cv2.cvtColor(AF._bild(inf), cv2.COLOR_BGR2GRAY)
        m = kasten_maske(inf, (np.asarray(Bort[0]) - 2.0, np.asarray(Bort[1]) + 2.0)) & ~stoermaske(inf)
        kp, des = cv2.SIFT_create(4000).detectAndCompute(g, m.astype(np.uint8) * 255)
        _SIFT[nr] = (np.array([k.pt for k in kp], np.float64).reshape(-1, 2), des)
    return _SIFT[nr]


def F_sfm(a, b):
    Ka = np.array([[a["f"], 0, a["cx"]], [0, a["f"], a["cy"]], [0, 0, 1.0]]); Kb = np.array([[b["f"], 0, b["cx"]], [0, b["f"], b["cy"]], [0, 0, 1.0]])
    R = b["R"] @ a["R"].T; t = b["t"] - R @ a["t"]; tx = np.array([[0, -t[2], t[1]], [t[2], 0, -t[0]], [-t[1], t[0], 0]])
    return np.linalg.inv(Kb).T @ (tx @ R) @ np.linalg.inv(Ka)


def epi(F, p, q):
    """symmetrischer Epipolarabstand (px), Pixelmitten-Konvention wie _kt_proj (+0,5 bei uv der Bildpunkte: kp.pt ist Pixelmitte-0,5 -> +0,5)."""
    P = np.c_[p + 0.5, np.ones(len(p))]; Q = np.c_[q + 0.5, np.ones(len(q))]
    l2 = P @ F.T; l1 = Q @ F; e = np.abs((Q * l2).sum(1))
    return 0.5 * (e / np.hypot(l2[:, 0], l2[:, 1]) + e / np.hypot(l1[:, 0], l1[:, 1]))


def lineal_a(io, Bort):
    nrs = sorted(io); je = {n: [] for n in nrs}; paare = []
    bf = cv2.BFMatcher(cv2.NORM_L2)
    for i, a in enumerate(nrs):
        pa, da = sift(io[a], Bort)
        if da is None or len(pa) < 20: continue
        for b in nrs[i + 1:]:
            pb, db = sift(io[b], Bort)
            if db is None or len(pb) < 20: continue
            m1 = bf.knnMatch(da, db, k=2); m2 = bf.knnMatch(db, da, k=2)
            f12 = {m[0].queryIdx: m[0].trainIdx for m in m1 if len(m) == 2 and m[0].distance < 0.8 * m[1].distance}
            f21 = {m[0].queryIdx: m[0].trainIdx for m in m2 if len(m) == 2 and m[0].distance < 0.8 * m[1].distance}
            mm = [(q, t) for q, t in f12.items() if f21.get(t) == q]
            if len(mm) < 20: continue
            p = pa[[q for q, _ in mm]]; q_ = pb[[t for _, t in mm]]
            Ff, inl = cv2.findFundamentalMat(p, q_, cv2.FM_RANSAC, 3.0, 0.999)
            if Ff is None or inl is None or inl.sum() < 15: continue
            k = inl.ravel().astype(bool); d = epi(F_sfm(io[a], io[b]), p[k], q_[k])
            paare.append(dict(a=a, b=b, n=int(k.sum()), median=round(float(np.median(d)), 2), q90=round(float(np.quantile(d, 0.9)), 2)))
            je[a].append(d); je[b].append(d)
    kam = {}
    for n in nrs:
        if not je[n]: kam[n] = None; continue
        d = np.concatenate(je[n]); kam[n] = dict(inlier=int(len(d)), median=round(float(np.median(d)), 2), q90=round(float(np.quantile(d, 0.9)), 2))
    alle = np.concatenate([np.concatenate(v) for v in je.values() if v]) if any(je.values()) else np.zeros(0)
    return kam, paare, alle


def verteilung(x):
    x = np.asarray([v for v in x if v is not None], float)
    if not len(x): return None
    return dict(n=int(len(x)), median=round(float(np.median(x)), 2), q90=round(float(np.quantile(x, 0.9)), 2), min=round(float(x.min()), 2), max=round(float(x.max()), 2))


def trenn(io, B):
    P, P2, uv, ref, nrs = sweep_var(io)
    if len(P) > N_MAX:
        s = np.sort(np.random.default_rng(0).choice(len(P), N_MAX, replace=False)); P, P2, uv, ref = P[s], P2[s], uv[s], ref[s]
    S = rechne(io, P, P2, uv, ref, nrs); D = S["D"]; out = dict(fotos=len(io), punkte=int(len(P)))
    for v in ("V0", "V3g"):
        out[v] = ts(S["score"][v], S["nvis"], D, np.ones(len(P), bool))
        if B is not None:
            kp = (in_box(S["X"], B) & (D[None, :] < 0)).any(1); out[v + "_koerper"] = ts(S["score"][v], S["nvis"], D, kp)
    return out


def bild(inf, pfad, Bort, text):
    H, W = inf["H"], inf["W"]; im = AF._bild(inf); me = np.unpackbits(inf["me"])[:H * W].reshape(H, W).astype(bool)
    kb = inf["kt"]["bin"] > 0; im[kb] = (0.5 * im[kb] + 0.5 * np.array([60, 200, 60])).astype(np.uint8)
    me = cv2.dilate(me.astype(np.uint8), np.ones((2, 2), np.uint8)).astype(bool); im[me] = (0, 0, 255)
    u, v, z = AF._kt_proj(ecken(Bort), inf)
    if (z > 0.3).all(): cv2.polylines(im, [cv2.convexHull(np.stack([u, v], 1).astype(np.int32))], True, (255, 200, 0), 2)
    u, v, z = AF._kt_proj(ecken(BOX_BRUNNEN), inf)
    if (z > 0.3).all() and "ort8" in pfad: cv2.polylines(im, [cv2.convexHull(np.stack([u, v], 1).astype(np.int32))], True, (0, 255, 255), 2)
    cv2.putText(im, text, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2); cv2.imwrite(pfad, im, [cv2.IMWRITE_JPEG_QUALITY, 85])


def abfangen_e(infos, bounds, modus="flaeche", bekannt=()):
    ERG = {}
    def box_kontrolle():
        Q = np.asarray(O["b4"][0]["punkte_kante"], float); return (Q.min(0) - 0.2, Q.max(0) + 0.2)
    faelle = [("ort8", "o8", BOX_BRUNNEN), ("ort4_kontrolle", "o4", box_kontrolle())]
    for name, o, B in faelle:
        t0 = time.time(); kam = O[o]["kameras"]; kasten = O[o]["kasten"]; io = ort_io(infos, kam, kasten)
        Ka, paare, alle = lineal_a(io, kasten)
        je = {}
        for nr in sorted(io):
            inf = io[nr]; lb = lineal_b(inf, kasten, BOX_BRUNNEN if o == "o8" else None)
            je[nr] = dict(W=inf["W"], H=inf["H"], f=round(float(inf["f"]), 1), kt_tol=round(float(inf.get("kt_tol") or AF.KT_TOL_PX), 2), tol_med_px=round(float(inf.get("tol_med_px") or 0), 2),
                          kam_px_eigen=(round(float(inf["kam_px_eigen"]), 2) if inf.get("kam_px_eigen") is not None else None),
                          sift=Ka.get(nr), modellkante=({k: v for k, v in lb.items() if k != "d"} if lb else None), _d=(lb["d"] if lb else None))
        R = dict(fotos=len(io), aufloesung=sorted({(v["W"], v["H"]) for v in je.values()}),
                 A_sift_kamera_median=verteilung([v["sift"]["median"] if v["sift"] else None for v in je.values()]),
                 A_sift_alle_inlier=dict(n=int(len(alle)), median=round(float(np.median(alle)), 2) if len(alle) else None,
                                         q90=round(float(np.quantile(alle, 0.9)), 2) if len(alle) else None),
                 A_paare=len(paare), A_kameras_mit_wert=sum(1 for v in je.values() if v["sift"]),
                 B_modellkante_kamera_median=verteilung([v["modellkante"]["median"] if v["modellkante"] else None for v in je.values()]),
                 B_kantenpx=int(sum(v["modellkante"]["kantenpx"] if v["modellkante"] else 0 for v in je.values())),
                 B_treffer15=verteilung([v["modellkante"]["treffer15"] if v["modellkante"] else None for v in je.values()]),
                 kt_tol=verteilung([v["kt_tol"] for v in je.values()]), tol_med_px_flecken=verteilung([v["tol_med_px"] for v in je.values()]), kam_px_eigen=verteilung([v["kam_px_eigen"] for v in je.values()]))
        db = np.concatenate([v["_d"] for v in je.values() if v["_d"] is not None]); R["B_alle_px"] = dict(n=int(len(db)), median=round(float(np.median(db)), 2), q90=round(float(np.quantile(db, 0.9)), 2))
        # Anteil SIFT-Inlier unter der Treffer-Toleranz des Partners (kt_tol): wie oft faellt eine echte, posenbedingt versetzte Kante noch in den Trefferradius?
        R["A_anteil_unter_kt_tol"] = round(float((alle <= np.median([v["kt_tol"] for v in je.values()])).mean()), 3) if len(alle) else None
        R["A_anteil_unter_2px"] = round(float((alle <= 2.0).mean()), 3) if len(alle) else None
        R["je_kamera"] = {k: {kk: vv for kk, vv in v.items() if kk != "_d"} for k, v in je.items()}; R["paare"] = paare
        R["null_alle"] = trenn(io, B)
        print(name, "NULL", json.dumps(R["null_alle"]), flush=True)
        # Bilder: beste/schlechteste Kamera nach Lineal A
        rang = sorted([n for n in je if je[n]["sift"]], key=lambda n: je[n]["sift"]["median"])
        for tag, n in (("beste", rang[0]), ("schlechteste", rang[-1])) if rang else ():
            bild(io[n], os.path.join(AUS_, "bilder", f"{name}_{tag}_{n}.jpg"), kasten,
                 f"{name} {tag} {n} epi {je[n]['sift']['median']} px kt_tol {je[n]['kt_tol']} | rot Modellkante, gruen Fotokante")
        R["rang_sift"] = rang
        if o == "o8" or os.environ.get("TEIL_O4"):
            T = {}; n_all = len(rang); k = n_all // 2
            T[f"beste{k}"] = trenn({n: io[n] for n in rang[:k]}, B)
            T[f"schlechteste{n_all - k}"] = trenn({n: io[n] for n in rang[k:]}, B)
            T[f"beste{int(round(0.7 * n_all))}"] = trenn({n: io[n] for n in rang[:int(round(0.7 * n_all))]}, B)
            for seed in range(5):
                sub = list(np.random.default_rng(100 + seed).choice(sorted(io), k, replace=False)); T[f"zufall{k}_s{seed}"] = trenn({n: io[n] for n in sub}, B)
            R["teilmengen"] = T; R["teil_k"] = k
            for kk, v in T.items(): print(name, kk, "V0", v["V0"].get("trennschaerfe"), "V3g", v["V3g"].get("trennschaerfe"), "zuf", v["V0"].get("zufall"), flush=True)
        R["sek"] = round(time.time() - t0, 1); ERG[name] = R
        print(name, json.dumps({k: R[k] for k in R if k not in ("je_kamera", "paare", "teilmengen", "rang_sift", "null_alle")}), flush=True)
        json.dump(ERG, open(os.path.join(AUS_, "messung_e.json"), "w"), indent=1, ensure_ascii=False, default=lambda x: x.tolist() if hasattr(x, "tolist") else str(x))
    print("MESSUNG FERTIG", flush=True); raise SystemExit(0)


import pickle
CACHE = os.path.join(AUS_, "infos_o8_o4.pkl")
def mit_cache(infos, bounds, modus="flaeche", bekannt=()):
    keep = set(O["o8"]["kameras"]) | set(O["o4"]["kameras"])
    pickle.dump({k: v for k, v in infos.items() if k in keep}, open(CACHE, "wb"), protocol=4); print("CACHE geschrieben", len(keep), flush=True)
    return abfangen_e(infos, bounds, modus, bekannt)
if os.path.exists(CACHE) and not os.environ.get("NEU"):
    abfangen_e(pickle.load(open(CACHE, "rb")), None)
AF.kantentiefe = mit_cache
AF.main([f"{L}/repo/modelle/schwabentor-1122/objekt.json", "--stl", f"{L}/repo/modelle/stl/schwabentor-1122_1-87.stl", "--name", "mess", "--aus", AUS_, "--kameras", "0",
         "--kameras_wie", os.path.join(AUS_, "kameras.json"), "--bilder", "0", "--daten", f"{L}/daten", "--seg_dir", os.path.join(AUS_, "seg"),
         "--himmel_dir", os.path.join(AUS_, "himmel"), "--koerper_vorn"])
