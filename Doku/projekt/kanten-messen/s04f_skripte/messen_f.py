"""S04f NUR MESSEN (11.12.2026): hebt ein Abgleich ueber Gradienten-RICHTUNG (Orientierung, nicht Betrag) bzw. ueber STRUKTURIERTE Kanten (lange
zusammenhaengende Konturen statt Texturpunkte) die Trennschaerfe am Brunnen (Ort 8) ueber 0,5, ohne Kontrollorte zu verschlechtern?
Gleicher Messweg wie S04c (messen_c.py per exec: gleiche STL kurz_20261210_113528, gleiche Kameras orte.json, gleiche Quellpunkte N_MAX 3000 Seed 0,
gleiche Partner-Sicht/Geometrie). Nur die Trefferfunktion je Partner/Tiefe wechselt. Varianten (VORAB festgelegt, alle gemeldet):
  V0   Finder heute (LSD-Richtungsklasse +-1 in <= kt_tol)       -> Nullprobe gegen S04c (Ort 8 0,30 / Ort 4 0,76 / Ort 2 0,48)
  V3g  NCC 17x17 >= 0,6                                            -> Nullprobe gegen S04c (Ort 8 0,43)
  V5a  Orientierungskorrelation OC 17x17 >= 0,5   V5b OC 11x11 >= 0,5   V5c OC 17x17 >= 0,3   V5d OC 17x17 >= 0,7
  V6a  Partnerkante nur auf langer Kontur (Canny, Erstreckung >= 24 px = 3 x KT_MIN_PX), Richtungsklasse +-1 aus dem Gradienten, <= kt_tol
  V6b  wie V6a, >= 48 px      V6c  wie V6a, zusaetzlich nur Quellpunkte auf langer Kontur (<= 1,5 px) im Quellfoto (Teilmenge)
  V7   dichte Gradienten-Richtung je Pixel (|grad| ueber Rauschschwelle, +-11,25 Grad zur projizierten Kantenrichtung) in <= kt_tol
  V8   V5a UND V6a (Struktur und Fleck-Richtung zugleich)
Erfolgskriterium (Auftrag, vorab): Trennschaerfe >= 0,5 an Ort 8 UND Ort 2 (Ost) und Ort 4 (Kontrolle) nicht schlechter als V0.
Aufruf: python messen_f.py <worktree> <aus>"""
import sys, os, json, math, time
W_ = sys.argv[1]; AUS_ = sys.argv[2]
_src = open("/media/oem/rcdaten/tmp/s04c_trenn/messen_c.py").read().split("\nAF.kantentiefe = abfangen")[0]
exec(compile(_src, "/media/oem/rcdaten/tmp/s04c_trenn/messen_c.py", "exec"))
import kanten_abgleich_richtung as KR
VARF = ["V0", "V3g", "V5a", "V5b", "V5c", "V5d", "V6a", "V6b", "V6c", "V7", "V8", "V5e", "V5f", "V9"]
# NACHGESCHOBEN nach dem ersten Lauf (11.12., nicht vorab festgelegt): V5e/V5f OC 17x17 auf Gauss-1,5-geglaetteten Bildern >= 0,5 / >= 0,3
# (Pruefung, ob OC nur an der Pixel-Skala scheitert); V9 = V3g nur an Quellpunkten auf langer Kontur (Teilmenge wie V6c)
_GL = {}
def glatt(inf):
    if inf["nr"] not in _GL: _GL[inf["nr"]] = cv2.GaussianBlur(grau(inf)["g"], (0, 0), 1.5)
    return _GL[inf["nr"]]
_LK = {}


def lk(inf):
    nr = inf["nr"]
    if nr not in _LK:
        g = grau(inf)["g"]; ang, mag = KR.kanten_richtung(g)
        st = inf["stoer"] | (inf["sky"] if inf.get("sky") is not None else False)
        kl = ((ang // 22.5).astype(np.int32) % 8) + 1
        m24 = KR.lange_konturen(g, 24) & ~st; m48 = KR.lange_konturen(g, 48) & ~st
        # Rauschschwelle V7: Sobel (3x3, Gewicht 8) auf Gauss 1 px -> 8 x G_MIN
        m7 = (mag >= 8 * KR.G_MIN) & ~st
        a5 = (ang // 5.0).astype(np.int32) % 36 + 1
        _LK[nr] = dict(k24=np.where(m24, kl, 0).astype(np.uint8), k48=np.where(m48, kl, 0).astype(np.uint8), f7=np.where(m7, a5, 0).astype(np.uint8),
                       naeh24=cv2.distanceTransform((~m24).astype(np.uint8), cv2.DIST_L2, 5) <= 1.5,
                       anteil24=float(m24.mean()), anteil48=float(m48.mean()), anteil7=float(m7.mean()))
    return _LK[nr]


def oc_karte(io, nb, uvs, refs, nrs, X, okmask, PR, gfn=None):
    """OC je (Punkt, Tiefe): (2PR+3)^2-Quellfleck frontoparallel in Tiefe z des Sweep-Orts in den Partner abgetastet, Gradient auf dem abgetasteten Fleck
    (Warp-Drehung damit ausgeglichen), Kennzahl kanten_abgleich_richtung.orientierungs_korrelation ueber das innere (2PR+1)^2."""
    gfn = gfn or (lambda i: grau(i)["g"])
    inf = io[nb]; gp = torch.tensor(gfn(inf), dtype=torch.float32, device=DEV)[None, None]; H, W = inf["H"], inf["W"]
    n, nD, _ = X.shape; out = torch.full((n, nD), float("nan"), device=DEV); Q = PR + 1; S = 2 * Q + 1
    o = np.stack(np.meshgrid(np.arange(-Q, Q + 1), np.arange(-Q, Q + 1)), -1).reshape(-1, 2).astype(np.float32); ot = torch.tensor(o, device=DEV)
    Rb = torch.tensor(inf["R"], dtype=torch.float32, device=DEV); tb = torch.tensor(inf["t"], dtype=torch.float32, device=DEV)
    for r in np.unique(refs):
        sel = np.flatnonzero(refs == r); src = io[nrs[r]]; gs = torch.tensor(gfn(src), dtype=torch.float32, device=DEV)[None, None]
        Rs = torch.tensor(src["R"], dtype=torch.float32, device=DEV); ts_ = torch.tensor(src["t"], dtype=torch.float32, device=DEV)
        for c0 in range(0, len(sel), 128):
            s = sel[c0:c0 + 128]; m = torch.tensor(okmask[s], device=DEV)
            if not m.any(): continue
            uv = torch.tensor(uvs[s], dtype=torch.float32, device=DEV); pu = uv[:, None, :] + ot[None]
            gx = (pu[..., 0] / src["W"]) * 2 - 1; gy = (pu[..., 1] / src["H"]) * 2 - 1
            sp = torch.nn.functional.grid_sample(gs, torch.stack([gx, gy], -1)[None], align_corners=False)[0, 0]
            Xs = torch.tensor(X[s], dtype=torch.float32, device=DEV); zc = (Xs @ Rs.T + ts_)[..., 2].clamp(min=0.3)
            xc = (pu[:, None, :, 0] - src["cx"]) / src["f"] * zc[..., None]; yc = (pu[:, None, :, 1] - src["cy"]) / src["f"] * zc[..., None]
            Pw = (torch.stack([xc, yc, zc[..., None].expand_as(xc)], -1) - ts_) @ Rs; Pb = Pw @ Rb.T + tb; zb = Pb[..., 2].clamp(min=0.3)
            ub = inf["f"] * Pb[..., 0] / zb + inf["cx"]; vb = inf["f"] * Pb[..., 1] / zb + inf["cy"]
            inn = ((ub >= 0) & (ub < W) & (vb >= 0) & (vb < H) & (Pb[..., 2] > 0.3)).all(-1)
            bp = torch.nn.functional.grid_sample(gp, torch.stack([ub / W * 2 - 1, vb / H * 2 - 1], -1).reshape(1, -1, S * S, 2), align_corners=False)[0, 0].reshape(len(s), nD, S, S)
            oc = KR.orientierungs_korrelation(sp.reshape(len(s), 1, S, S).expand(-1, nD, -1, -1), bp)
            ok = inn & m
            out[s] = torch.where(ok, oc, torch.full_like(oc, float("nan")))
    return out.cpu().numpy()


def rechne_f(io, P, P2, uv, ref, nrs):
    N = len(P); C = np.array([-io[k]["R"].T @ io[k]["t"] for k in nrs]); d = P - C[ref]; dist = np.linalg.norm(d, axis=1); d /= np.maximum(dist, 1e-9)[:, None]
    ns = int(round(AF.KT_SWEEP_M / AF.KT_SCHRITT_M)); D = np.arange(-ns, ns + 1) * AF.KT_SCHRITT_M; nD = len(D)
    okD = dist[:, None] + D[None, :] > 0.5
    X = P[:, None, :] + D[None, :, None] * d[:, None, :]; X2 = P2[:, None, :] + D[None, :, None] * d[:, None, :]
    score = {v: np.zeros((N, nD), np.float32) for v in VARF}; nvis = np.zeros(N, np.int32); noc = np.zeros((N, nD), np.int32); t_oc = 0.0
    # Quellpunkt auf langer Kontur im eigenen Foto (V6c)
    auf_lk = np.zeros(N, bool)
    for i, k in enumerate(nrs):
        s_ = np.flatnonzero(ref == i)
        if not len(s_): continue
        L_ = lk(io[k]); u = np.clip(np.round(uv[s_, 0] - 0.5).astype(int), 0, io[k]["W"] - 1); v = np.clip(np.round(uv[s_, 1] - 0.5).astype(int), 0, io[k]["H"] - 1)
        auf_lk[s_] = L_["naeh24"][v, u]
    for nb in io:
        inf = io[nb]
        if inf.get("kt") is None: continue
        u, v, z, ok = AF._projektion(P, inf)
        if nb in nrs: ok &= ref != nrs.index(nb)
        if not ok.any(): continue
        dm = inf["tiefe"][v, u].astype(np.float32); ok &= (dm >= z - np.maximum(0.3, 0.04 * z)); ok &= ~inf["stoer"][v, u]
        if inf.get("sky") is not None: ok &= ~inf["sky"][v, u]
        j = np.flatnonzero(ok)
        if not len(j): continue
        tol = float(inf.get("kt_tol") or AF.KT_TOL_PX)
        ua0, va0, _ = AF._kt_proj(X[j, ns], inf); ua1, va1, _ = AF._kt_proj(X[j, ns + 1], inf); ub0, vb0, _ = AF._kt_proj(X2[j, ns], inf)
        ev = np.stack([ua1 - ua0, va1 - va0], 1) / AF.KT_SCHRITT_M; lv = np.stack([ub0 - ua0, vb0 - va0], 1)
        rate0 = np.linalg.norm(ev, axis=1); sw = np.abs(ev[:, 0] * lv[:, 1] - ev[:, 1] * lv[:, 0]) / np.maximum(rate0 * np.linalg.norm(lv, axis=1), 1e-9)
        m_ = (rate0 >= 2 * tol / AF.KT_MIN_M) & (sw >= math.sin(math.radians(AF.KT_EPI_GRAD))); j = j[m_]
        if not len(j): continue
        G = grau(inf); L_ = lk(inf)
        u1, v1, z1 = AF._kt_proj(X[j], inf); u2, v2, _ = AF._kt_proj(X2[j], inf)
        ang = (np.degrees(np.arctan2(v2 - v1, u2 - u1)) + 90.0) % 180.0; b_ = (ang // 22.5).astype(np.int32) % 8; f_ = (ang // 5.0).astype(np.int32) % 36
        ui = np.round(u1 - 0.5).astype(int); vi = np.round(v1 - 0.5).astype(int)
        im = okD[j] & (z1 > 0.3) & (ui >= 0) & (ui < inf["W"]) & (vi >= 0) & (vi < inf["H"]); ui = np.where(im, ui, 0); vi = np.where(im, vi, 0)

        def klassen_hit(nah, bins, nbin, breite):
            h = np.zeros(im.shape, bool)
            for i in range(nbin):
                s_ = im & (bins == i)
                if not s_.any(): continue
                acc = np.zeros(int(s_.sum()), bool)
                for k in range(-breite, breite + 1): acc |= nah[(i + k) % nbin][vi[s_], ui[s_]]
                h[s_] = acc
            return h
        nah0 = AF._kt_nah(inf, tol); h0 = np.zeros(im.shape, bool)
        for i in range(8):
            s_ = im & (b_ == i)
            if s_.any(): h0[s_] = nah0[i][vi[s_], ui[s_]]
        score["V0"][j] += h0
        h6 = klassen_hit(nah_bins(L_["k24"], 8, tol, np.ones_like(L_["k24"], bool)), b_, 8, 1); score["V6a"][j] += h6; score["V6c"][j] += h6
        score["V6b"][j] += klassen_hit(nah_bins(L_["k48"], 8, tol, np.ones_like(L_["k48"], bool)), b_, 8, 1)
        score["V7"][j] += klassen_hit(nah_bins(L_["f7"], 36, tol, np.ones_like(L_["f7"], bool)), f_, 36, 2)
        ncg = ncc_karte(io, nb, P, uv[j], ref[j], nrs, X[j], im, PR=8); score["V3g"][j] += ncg >= 0.6; score["V9"][j] += ncg >= 0.6
        og = oc_karte(io, nb, uv[j], ref[j], nrs, X[j], im, 8, glatt)
        t0 = time.time()
        o17 = oc_karte(io, nb, uv[j], ref[j], nrs, X[j], im, 8); o11 = oc_karte(io, nb, uv[j], ref[j], nrs, X[j], im, 5); t_oc += time.time() - t0
        with np.errstate(invalid="ignore"):
            score["V5a"][j] += o17 >= 0.5; score["V5b"][j] += o11 >= 0.5; score["V5c"][j] += o17 >= 0.3; score["V5d"][j] += o17 >= 0.7
            score["V8"][j] += (o17 >= 0.5) & h6; score["V5e"][j] += og >= 0.5; score["V5f"][j] += og >= 0.3
        noc[j] += np.isfinite(o17)
        nvis[j] += 1
    return dict(D=D, X=X, score=score, nvis=nvis, noc=noc, auf_lk=auf_lk, t_oc=round(t_oc, 1))


def abfangen_f(infos, bounds, modus="flaeche", bekannt=()):
    ERG = {}
    faelle = [("ort8", "o8"), ("ort4_kontrolle", "o4"), ("ort2_ost", "o2"), ("ort1_west", "o1"), ("ort5_durchfahrt", "o5")]
    nur = os.environ.get("NUR")
    for name, ok_ in faelle:
        if nur and name not in nur.split(","): continue
        t0 = time.time(); io = ort_io(infos, O[ok_]["kameras"], O[ok_]["kasten"]); P, P2, uv, ref, nrs = sweep_var(io)
        if len(P) > N_MAX:
            s = np.sort(np.random.default_rng(0).choice(len(P), N_MAX, replace=False)); P, P2, uv, ref = P[s], P2[s], uv[s], ref[s]
        S = rechne_f(io, P, P2, uv, ref, nrs); D = S["D"]; alle = np.ones(len(P), bool)
        R = dict(fotos=len(io), punkte=int(len(P)), sek=round(time.time() - t0, 1), t_oc=S["t_oc"], quellen_auf_langer_kontur=int(S["auf_lk"].sum()),
                 oc_messbar_anteil=round(float((S["noc"] > 0).mean()), 3),
                 konturanteil={nr: dict(k24=round(_LK[nr]["anteil24"], 4), k48=round(_LK[nr]["anteil48"], 4), g7=round(_LK[nr]["anteil7"], 4)) for nr in io if nr in _LK})
        R["varianten"] = {v: ts(S["score"][v], S["nvis"], D, S["auf_lk"] if v in ("V6c", "V9") else alle) for v in VARF}
        for v in VARF:
            k = (S["nvis"] >= AF.MIN_FOTOS) & (S["auf_lk"] if v in ("V6c", "V9") else alle)
            R["varianten"][v]["urteil"] = KR.trennschaerfe(S["score"][v][k] / np.maximum(S["nvis"][k], 1)[:, None], D)["urteil"]
        if name == "ort8":
            kp = (in_box(S["X"], BOX_BRUNNEN) & (D[None, :] < 0)).any(1); R["koerper_punkte"] = int(kp.sum())
            R["koerper"] = {v: ts(S["score"][v], S["nvis"], D, kp & (S["auf_lk"] if v in ("V6c", "V9") else alle)) for v in VARF}
        np.savez_compressed(os.path.join(AUS_, f"{name}_f.npz"), ref=ref, uv=uv, nrs=np.array(nrs), nvis=S["nvis"], auf_lk=S["auf_lk"], D=D,
                            **{f"s_{v}": S["score"][v].astype(np.float16) for v in VARF})
        ERG[name] = R
        print(name, json.dumps({k: R[k] for k in ("fotos", "punkte", "sek", "t_oc", "quellen_auf_langer_kontur", "oc_messbar_anteil")}), flush=True)
        for v in VARF: print(f"  {name} {v:4s} alle {R['varianten'][v]}" + (f"  koerper {R['koerper'][v]}" if name == "ort8" else ""), flush=True)
        json.dump(ERG, open(os.path.join(AUS_, os.environ.get("MESS_AUS", "messung_f.json")), "w"), indent=1, ensure_ascii=False)
    print("MESSUNG FERTIG", flush=True); raise SystemExit(0)


L = os.environ.get("LAUF", L)   # Lauf-Ordner (S04c-Lauf kurz_20261210_113528 ist geloescht; Cache s04e = dessen infos fuer o8/o4)
if os.environ.get("CACHE"):
    import pickle
    abfangen_f(pickle.load(open(os.environ["CACHE"], "rb")), None)
AF.kantentiefe = abfangen_f
C4 = "/media/oem/rcdaten/tmp/s04c_trenn"
AF.main([f"{L}/repo/modelle/schwabentor-1122/objekt.json", "--stl", f"{L}/repo/modelle/stl/schwabentor-1122_1-87.stl", "--name", "mess", "--aus", AUS_, "--kameras", "0",
         "--kameras_wie", os.path.join(AUS_, "kameras.json"), "--bilder", "0", "--daten", f"{L}/daten", "--seg_dir", os.path.join(C4, "seg"),
         "--himmel_dir", os.path.join(C4, "himmel"), "--koerper_vorn"])
