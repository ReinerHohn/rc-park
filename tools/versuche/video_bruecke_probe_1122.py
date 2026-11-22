#!/usr/bin/env python3
"""video_bruecke_probe_1122.py - SfM-PROBE (22.11.2026) fuer tools/video_bruecke.py: Brueckenbilder + je N Fotos aus Teil 0 und Teil 1 von schwabentor-1122 -> entsteht EIN
Modell mit Kameras beider Seiten? Nur in einer Kopie unter --aus (Kettenordner werden nur gelesen).
  1. bilder   (venv-seg)    Ordner mit Verknuepfungen (Namen wie im Sammelordner: eigen__*, video_bruecke_bruecke_<clip>_<t0>__vf_NNNN.jpg)
  2. merkmale (venv-seg)    ALIKED + LightGlue (Apache-2.0/BSD-3) auf einer Paarliste wie iphone_sfm.paarliste (Fotos x Fotos, Videobilder +-10 Nachbarn,
                            jedes 4. Videobild x alle Fotos und x Schluesselbilder anderer Clips) -> lg.npz (Format tools/lg_match.py)
  3. sfm      (venv-colmap) Datenbank (Bilder/Kameras ueber extract_features, Kamera je Clip ueber sfm_db_variante), Zuordnungen aus lg.npz, verify_matches,
                            globaler + schrittweiser Mapper; Bericht je Modell: Kameras je Gruppe (Teil 0 / Teil 1 / Bruecke je Clip)
  4. lage     (venv-colmap) Sim3 Teil-1-Modell -> Teil-0-Modell UEBER die Bruecke (gemeinsame Fotos im Probenmodell) gegen B_nach_A der GPS-Vereinigung
  python -I tools/versuche/video_bruecke_probe_1122.py <schritt> --aus DIR [--bruecke DIR ...] [--n 40]"""
import os, sys, json, glob, argparse, re, itertools, time
import numpy as np

KETTE = "/media/oem/scan/rc-park_daten/schwabentor-1122"; SM = f"{KETTE}/pipe/sfm/seiten_modelle"; FOTOS = f"{KETTE}/fotos"


def gruppe(n):
    if "__vf_" in n: return n.split("__vf_")[0]
    return "teil0" if n in T0 else "teil1" if n in T1 else "?"


def lies(p): return [l.strip() for l in open(p) if l.strip()]


T0 = set(); T1 = set()


def auswahl(namen, n):
    e = [x for x in namen if x.startswith("eigen__") and os.path.exists(os.path.join(FOTOS, x))]
    return e[::max(1, len(e) // n)][:n]


def bilder(a):
    d = os.path.join(a.aus, "bilder"); os.makedirs(d, exist_ok=True)
    t0 = auswahl(lies(f"{SM}/teil0.txt"), a.n); t1 = auswahl(lies(f"{SM}/teil1.txt"), a.n); br = []
    for n in t0 + t1:
        z = os.path.join(d, n)
        if not os.path.lexists(z): os.symlink(os.path.realpath(os.path.join(FOTOS, n)), z)
    for b in a.bruecke:
        q = "video_bruecke_" + os.path.basename(b.rstrip("/"))
        for f in sorted(glob.glob(os.path.join(b, "vf_*.jpg"))):
            z = os.path.join(d, f"{q}__{os.path.basename(f)}"); br.append(os.path.basename(z))
            if not os.path.lexists(z): os.symlink(os.path.realpath(f), z)
    json.dump(dict(teil0=t0, teil1=t1, bruecke=br), open(os.path.join(a.aus, "gruppen.json"), "w"), indent=1)
    print(f"{len(t0)} Fotos Teil 0, {len(t1)} Fotos Teil 1, {len(br)} Brueckenbilder -> {d}")


def paarliste(namen, nachbarn=10, schluessel=4):
    clips = {}; fotos = []
    for n in namen:
        m = re.match(r"(.+)__vf_(\d+)\.", n)
        if m: clips.setdefault(m.group(1), []).append((int(m.group(2)), n))
        else: fotos.append(n)
    paare = set(itertools.combinations(sorted(fotos), 2)); schl = []
    for k, L in clips.items():
        L = [n for _, n in sorted(L)]
        for i, n in enumerate(L):
            for j in range(i + 1, min(len(L), i + 1 + nachbarn)): paare.add((n, L[j]))
        schl += [(k, n) for n in L[::schluessel]]
    for k, n in schl:
        for f in fotos: paare.add(tuple(sorted((n, f))))
    for (k1, x), (k2, y) in itertools.combinations(schl, 2):
        if k1 != k2: paare.add(tuple(sorted((x, y))))
    return sorted(paare)


def merkmale(a):
    import torch
    from lightglue import LightGlue, ALIKED
    from lightglue.utils import load_image
    d = os.path.join(a.aus, "bilder"); namen = sorted(os.listdir(d)); P = paarliste(namen); dev = "cuda" if torch.cuda.is_available() else "cpu"
    if dev != "cuda": print("WARNUNG: keine GPU")
    ext = ALIKED(max_num_keypoints=4096).eval().to(dev); lg = LightGlue(features="aliked").eval().to(dev); F = {}; t0 = time.time()
    for n in namen:
        with torch.no_grad(): F[n] = ext.extract(load_image(os.path.join(d, n)).to(dev), resize=1600)
    print(f"Merkmale {len(namen)} Bilder {time.time() - t0:.0f} s, {len(P)} Paare", flush=True)
    out = {"namen": np.array(namen)}
    for n in namen: out["kp_" + n] = F[n]["keypoints"][0].cpu().numpy().astype(np.float32)
    k = 0
    for x, y in P:
        with torch.no_grad(): m = lg({"image0": F[x], "image1": F[y]})["matches"][0].cpu().numpy().astype(np.int32)
        if len(m) >= 15: out[f"m_{x}|{y}"] = m; k += 1
    out["meta"] = np.array(json.dumps(dict(extractor="aliked", max_kp=4096, resize=1600, paare=len(P))))
    np.savez_compressed(os.path.join(a.aus, "lg.npz"), **out); print(f"Zuordnung {time.time() - t0:.0f} s: {k} von {len(P)} Paaren >= 15 Zuordnungen", flush=True)


def sfm(a):
    import pycolmap, sqlite3, subprocess, shutil
    d = os.path.join(a.aus, "bilder"); db0 = os.path.join(a.aus, "db_roh.db"); db = os.path.join(a.aus, "db.db")
    for p in (db0, db):
        if os.path.exists(p): os.remove(p)
    so = pycolmap.FeatureExtractionOptions(); so.sift.max_num_features = 64; so.max_image_size = 640
    pycolmap.extract_features(db0, d, camera_mode=pycolmap.CameraMode.PER_IMAGE, extraction_options=so)
    subprocess.run([sys.executable, "-I", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sfm_db_variante.py"), db0, db, "--kamera-je-clip"], check=True)
    Z = np.load(os.path.join(a.aus, "lg.npz"), allow_pickle=True); con = sqlite3.connect(db); cur = con.cursor()
    ids = {n: i for i, n in cur.execute("select image_id, name from images")}
    typ = cur.execute("select sql from sqlite_master where name='descriptors'").fetchone()[0]
    for t in ("keypoints", "descriptors", "matches", "two_view_geometries"): cur.execute(f"delete from {t}")
    for n, i in ids.items():
        kp = Z["kp_" + n].astype(np.float32); cur.execute("insert into keypoints (image_id, rows, cols, data) values (?,?,?,?)", (i, kp.shape[0], 2, kp.tobytes()))
        dz = np.zeros((kp.shape[0], 128), np.uint8).tobytes()
        if "type" in typ: cur.execute("insert into descriptors (image_id, type, rows, cols, data) values (?,?,?,?,?)", (i, 0, kp.shape[0], 128, dz))
        else: cur.execute("insert into descriptors (image_id, rows, cols, data) values (?,?,?,?)", (i, kp.shape[0], 128, dz))
    paare = []
    for key in Z.files:
        if not key.startswith("m_"): continue
        x, y = key[2:].split("|"); ia, ib = ids[x], ids[y]; m = Z[key].astype(np.uint32)
        if ia > ib: ia, ib = ib, ia; m = m[:, ::-1].copy()
        cur.execute("insert into matches (pair_id, rows, cols, data) values (?,?,?,?)", (int(pycolmap.image_pair_to_pair_id(ia, ib)), m.shape[0], 2, m.tobytes())); paare.append(f"{x} {y}")
    con.commit(); con.close(); pf = os.path.join(a.aus, "paare.txt"); open(pf, "w").write("\n".join(paare) + "\n")
    pycolmap.set_random_seed(0); pycolmap.verify_matches(db, pf)
    con = sqlite3.connect(db); nm = dict(con.execute("select image_id, name from images")); quer = {}
    for pid, rows in con.execute("select pair_id, rows from two_view_geometries where rows >= 15"):
        g = tuple(sorted((gruppe(nm[pid // 2147483647]), gruppe(nm[pid % 2147483647]))))
        if g[0] != g[1]: quer[g] = quer.get(g, 0) + 1
    con.close(); print("verifizierte Paare zwischen Gruppen (>= 15 Inlier):", json.dumps({f"{k[0]}|{k[1]}": v for k, v in sorted(quer.items())}), flush=True)
    erg = dict(quer={f"{k[0]}|{k[1]}": v for k, v in quer.items()}, modelle={})
    for art in ("global", "inkrementell"):
        out = os.path.join(a.aus, f"sparse_{art}"); shutil.rmtree(out, ignore_errors=True); os.makedirs(out); t0 = time.time()
        try:
            if art == "global": K = pycolmap.global_mapping(db, d, out, options=pycolmap.GlobalPipelineOptions())
            else:
                o = pycolmap.IncrementalPipelineOptions(); o.min_focal_length_ratio = 0.4; o.max_focal_length_ratio = 3.5; K = pycolmap.incremental_mapping(db, d, out, options=o)
        except Exception as e: print(art, "FEHLER", e); continue
        erg["modelle"][art] = []
        for i, r in sorted(K.items(), key=lambda kv: -kv[1].num_reg_images()):
            c = {}
            for im in r.images.values():
                if im.has_pose: c[gruppe(im.name)] = c.get(gruppe(im.name), 0) + 1
            erg["modelle"][art].append(dict(nr=i, kameras=r.num_reg_images(), punkte=r.num_points3D(), je_gruppe=c, pfad=os.path.join(out, str(i))))
            print(f"  {art} Modell {i}: {r.num_reg_images()} Kameras, {r.num_points3D()} Punkte, je Gruppe {c}  ({time.time() - t0:.0f} s)", flush=True)
    json.dump(erg, open(os.path.join(a.aus, "sfm_ergebnis.json"), "w"), indent=1)


def umeyama(X, Y):
    """Sim3 mit Y ~ s R X + t."""
    mx, my = X.mean(0), Y.mean(0); Xc, Yc = X - mx, Y - my; U, S, Vt = np.linalg.svd(Yc.T @ Xc / len(X)); D = np.eye(3)
    if np.linalg.det(U @ Vt) < 0: D[2, 2] = -1
    R = U @ D @ Vt; s = np.trace(np.diag(S) @ D) / Xc.var(0).sum(); return s, R, my - s * R @ mx


def zentren(pfad):
    import pycolmap
    r = pycolmap.Reconstruction(pfad); return {im.name: np.asarray(im.projection_center()) for im in r.images.values() if im.has_pose}


def ransac_sim3(X, Y, it=2000, tol_rel=0.05, saat=0):
    rng = np.random.default_rng(saat); best = (None, [])
    span = np.linalg.norm(Y - Y.mean(0), axis=1).max()
    for _ in range(it):
        i = rng.choice(len(X), 4, replace=False); s, R, t = umeyama(X[i], Y[i]); f = np.linalg.norm((s * (R @ X.T)).T + t - Y, axis=1); inl = np.flatnonzero(f < tol_rel * span)
        if len(inl) > len(best[1]): best = ((s, R, t), inl)
    s, R, t = umeyama(X[best[1]], Y[best[1]]); return (s, R, t), best[1]


def lage(a):
    erg = json.load(open(os.path.join(a.aus, "sfm_ergebnis.json"))); V = json.load(open(f"{SM}/vereinen_0_1_gps/vereinen.json"))
    A = zentren(V["modell_a"]); Bm = zentren(V["modell_b"]); M_gps = np.array(V["B_nach_A"]); m_a = V["rahmen_a"]["massstab"]      # Teil-0-Einheiten -> Meter (GPS-Rahmen)
    aus = {}
    for art, L in erg["modelle"].items():
        for m in L:
            if not (m["je_gruppe"].get("teil0", 0) >= 3 and m["je_gruppe"].get("teil1", 0) >= 3): continue
            P = zentren(m["pfad"]); n0 = [n for n in P if n in A and gruppe(n) == "teil0"]; n1 = [n for n in P if n in Bm and gruppe(n) == "teil1"]
            if len(n0) < 4 or len(n1) < 4: continue
            S0, i0 = ransac_sim3(np.array([P[n] for n in n0]), np.array([A[n] for n in n0]))            # Probe -> Teil 0
            S1, i1 = ransac_sim3(np.array([P[n] for n in n1]), np.array([Bm[n] for n in n1]))           # Probe -> Teil 1
            s0, R0, t0 = S0; s1, R1, t1 = S1
            # Teil 1 -> Probe -> Teil 0:  x_P = (R1^T (x_B - t1)) / s1 ;  x_A = s0 R0 x_P + t0
            s = s0 / s1; R = R0 @ R1.T; t = t0 - s * R @ t1
            Mb = np.eye(4); Mb[:3, :3] = s * R; Mb[:3, 3] = t
            sg = np.cbrt(np.linalg.det(M_gps[:3, :3])); Rg = M_gps[:3, :3] / sg
            dw = np.degrees(np.arccos(np.clip((np.trace(R @ Rg.T) - 1) / 2, -1, 1)))
            c1 = np.array([Bm[n] for n in n1]); pb = (s * (R @ c1.T)).T + t; pg = (sg * (Rg @ c1.T)).T + M_gps[:3, 3]
            versatz_m = float(np.median(np.linalg.norm(pb - pg, axis=1)) * m_a)
            rest0 = float(np.median(np.linalg.norm((s0 * (R0 @ np.array([P[n] for n in n0]).T)).T + t0 - np.array([A[n] for n in n0]), axis=1)) * m_a)
            rest1 = float(np.median(np.linalg.norm((s * (R @ c1.T)).T + t - np.array([A[n] for n in n1 if n in A]) , axis=1)) * m_a) if all(n in A for n in n1) else None
            aus[f"{art}_{m['nr']}"] = dict(teil0_gemeinsam=len(n0), teil0_inlier=len(i0), teil1_gemeinsam=len(n1), teil1_inlier=len(i1), B_nach_A_bruecke=Mb.tolist(),
                                          massstab_b_nach_a_bruecke=round(float(s), 4), massstab_b_nach_a_gps=round(float(sg), 4), massstab_verhaeltnis=round(float(s / sg), 4),
                                          drehung_unterschied_grad=round(float(dw), 2), versatz_teil1_kameras_m=round(versatz_m, 2), rest_teil0_m=round(rest0, 3))
            print(f"  {art} Modell {m['nr']}: Teil 0 {len(i0)}/{len(n0)}, Teil 1 {len(i1)}/{len(n1)} Inlier; Bruecke gegen GPS: Drehung {dw:.1f} Grad, Massstab x{s / sg:.3f}, "
                  f"Teil-1-Kameras {versatz_m:.2f} m versetzt (Teil-0-Rest {rest0:.2f} m)", flush=True)
    json.dump(aus, open(os.path.join(a.aus, "lage_ergebnis.json"), "w"), indent=1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("schritt", choices=["bilder", "merkmale", "sfm", "lage"]); ap.add_argument("--aus", required=True)
    ap.add_argument("--bruecke", nargs="*", default=[]); ap.add_argument("--n", type=int, default=40); a = ap.parse_args()
    if os.path.isfile(os.path.join(a.aus, "gruppen.json")):
        g = json.load(open(os.path.join(a.aus, "gruppen.json"))); T0.update(g["teil0"]); T1.update(g["teil1"])
    dict(bilder=bilder, merkmale=merkmale, sfm=sfm, lage=lage)[a.schritt](a)
