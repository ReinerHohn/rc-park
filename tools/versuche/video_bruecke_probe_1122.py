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
    if n in T0: return "teil0"                 # zuerst: eigene Videobilder 'eigen__vf_*' gehoeren zu den Teilen
    if n in T1: return "teil1"
    return n.split("__vf_")[0] if "__vf_" in n else "?"


def lies(p): return [l.strip() for l in open(p) if l.strip()]


T0 = set(); T1 = set()


def auswahl(namen, n):
    if n <= 0: return [x for x in namen if "__vf_" not in x and os.path.exists(os.path.join(FOTOS, x))]      # Runde 2: ALLE Fotos des Teils (Steifigkeit)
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


REGEL = {}


def regel_laden(pfad):
    """Seiten-Pruefer der Kette (seiten_erkennen --streng): seiten.json 'gemeinschaft' + 'verwechselt' -> Paare zwischen verwechselten Gruppen sind verboten,
    genau wie in db_seiten.db. Bilder ohne Gruppe (Bruecke) sind frei."""
    if not pfad: return
    d = json.load(open(pfad)); REGEL["g"] = d["gemeinschaft"]; v = {tuple(sorted(x)) for x in d["verwechselt"]}
    # --streng: zwischen zwei Gruppen bleibt NUR, was bestaetigt ist (Verbindung bekannt und nicht 'verwechselt'); Gruppenpaare ohne Kettenverbindung = ungeprueft = weg
    REGEL["ok"] = {tuple(sorted((x["a"], x["b"]))) for x in d["verbindungen"]} - v


def verboten(x, y):
    g = REGEL.get("g")
    if not g or x not in g or y not in g or g[x] == g[y]: return False
    return tuple(sorted((g[x], g[y]))) not in REGEL["ok"]


def merkmale(a):
    import torch
    from lightglue import LightGlue, ALIKED
    from lightglue.utils import load_image
    d = os.path.join(a.aus, "bilder"); namen = sorted(os.listdir(d)); P = paarliste(namen); n_alle = len(P); P = [q for q in P if not verboten(*q)]; print(f"Seiten-Regel: {n_alle - len(P)} von {n_alle} Paaren verboten", flush=True); dev = "cuda" if torch.cuda.is_available() else "cpu"
    if dev != "cuda": print("WARNUNG: keine GPU")
    ext = ALIKED(max_num_keypoints=4096).eval().to(dev); lg = LightGlue(features="aliked").eval().to(dev); F = {}; t0 = time.time()
    for n in namen:
        for rs in (1600, 1280, 1024):                    # GPU-Speichermangel (paralleler Job): Bild wiederholen, kleiner statt Abbruch (22.11. OOM bei 1600)
            try:
                with torch.no_grad(): F[n] = ext.extract(load_image(os.path.join(d, n)).to(dev), resize=rs)
                break
            except torch.OutOfMemoryError:
                torch.cuda.empty_cache(); print(f"  OOM {n} bei {rs} px - wiederhole kleiner", flush=True)
        else: raise SystemExit(f"FEHLER: {n} auch bei 1024 px ohne GPU-Speicher")
    print(f"Merkmale {len(namen)} Bilder {time.time() - t0:.0f} s, {len(P)} Paare", flush=True)
    out = {"namen": np.array(namen)}
    for n in namen: out["kp_" + n] = F[n]["keypoints"][0].cpu().numpy().astype(np.float32)
    k = 0; alt = None
    if a.lg_alt:                                     # Paare zweier Bilder, die schon in der alten Datei mit GLEICHEN Schluesselpunkten standen, nicht neu rechnen
        Z = np.load(a.lg_alt, allow_pickle=True); an = set(Z["namen"].tolist())
        alt = {n for n in namen if n in an and np.array_equal(Z["kp_" + n], out["kp_" + n])}; zk = set(Z.files)
        print(f"alte Zuordnung: {len(alt)} von {len(namen)} Bildern uebernommen", flush=True)
    for x, y in P:
        if alt is not None and x in alt and y in alt:
            if f"m_{x}|{y}" in zk: out[f"m_{x}|{y}"] = Z[f"m_{x}|{y}"]; k += 1
            continue
        with torch.no_grad(): m = lg({"image0": F[x], "image1": F[y]})["matches"][0].cpu().numpy().astype(np.int32)
        if len(m) >= 15: out[f"m_{x}|{y}"] = m; k += 1
    out["meta"] = np.array(json.dumps(dict(extractor="aliked", max_kp=4096, resize=1600, paare=len(P))))
    np.savez_compressed(os.path.join(a.aus, f"lg{a.tag}.npz"), **out); print(f"Zuordnung {time.time() - t0:.0f} s: {k} von {len(P)} Paaren >= 15 Zuordnungen", flush=True)


def sfm(a):
    import pycolmap, sqlite3, subprocess, shutil
    d = os.path.join(a.aus, "bilder"); db0 = os.path.join(a.aus, f"db_roh{a.tag}.db"); db = os.path.join(a.aus, f"db{a.tag}.db")
    for p in [x + e for x in (db0, db) for e in ("", "-wal", "-shm")]:      # Reste eines abgebrochenen Laufs (db-wal) machten db_roh.db "malformed"
        if os.path.exists(p): os.remove(p)
    so = pycolmap.FeatureExtractionOptions(); so.sift.max_num_features = 64; so.max_image_size = 640
    pycolmap.extract_features(db0, d, camera_mode=pycolmap.CameraMode.PER_IMAGE, extraction_options=so)
    subprocess.run([sys.executable, "-I", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sfm_db_variante.py"), db0, db, "--kamera-je-clip"], check=True)
    Z = np.load(a.lg or os.path.join(a.aus, f"lg{a.tag}.npz"), allow_pickle=True); con = sqlite3.connect(db); cur = con.cursor()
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
        if a.ohne_querpaare and {gruppe(x), gruppe(y)} == {"teil0", "teil1"}: continue
        if verboten(x, y): continue      # nur die Bruecke verbindet die Teile (Kette: Seiten-Pruefer loescht verwechselte Paare)
        if ia > ib: ia, ib = ib, ia; m = m[:, ::-1].copy()
        cur.execute("insert into matches (pair_id, rows, cols, data) values (?,?,?,?)", (int(pycolmap.image_pair_to_pair_id(ia, ib)), m.shape[0], 2, m.tobytes())); paare.append(f"{x} {y}")
    con.commit(); con.close(); pf = os.path.join(a.aus, f"paare{a.tag}.txt"); open(pf, "w").write("\n".join(paare) + "\n")
    pycolmap.set_random_seed(0); pycolmap.verify_matches(db, pf)
    if a.bruecke_seiten: subprocess.run(["/media/oem/scan/venv-seg/bin/python", "-I", os.path.abspath(__file__), "seiten", "--aus", a.aus, "--tag", a.tag, "--db", db], check=True)   # networkx nur in venv-seg
    con = sqlite3.connect(db); nm = dict(con.execute("select image_id, name from images")); quer = {}
    for pid, rows in con.execute("select pair_id, rows from two_view_geometries where rows >= 15"):
        g = tuple(sorted((gruppe(nm[pid // 2147483647]), gruppe(nm[pid % 2147483647]))))
        if g[0] != g[1]: quer[g] = quer.get(g, 0) + 1
    con.close(); print("verifizierte Paare zwischen Gruppen (>= 15 Inlier):", json.dumps({f"{k[0]}|{k[1]}": v for k, v in sorted(quer.items())}), flush=True)
    erg = dict(quer={f"{k[0]}|{k[1]}": v for k, v in quer.items()}, modelle={})
    for art in ("global", "inkrementell"):
        out = os.path.join(a.aus, f"sparse{a.tag}_{art}"); shutil.rmtree(out, ignore_errors=True); os.makedirs(out); t0 = time.time()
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
    json.dump(erg, open(os.path.join(a.aus, f"sfm_ergebnis{a.tag}.json"), "w"), indent=1)


def bruecke_seiten_sperren(db, a, min_w=30, fenster=10, rein=0.8):
    """B4 (Koordinator 22.11.): Brueckenbilder einer SEITE zuordnen - mit derselben Funktion wie der Seiten-Pruefer (seiten_erkennen.gemeinschaften, Louvain,
    Kantengewicht = verifizierte Inlier >= min_w, Aufloesung 2,0). Seite einer Gemeinschaft = Teil, dem >= rein ihrer Fotos angehoeren; sonst/ohne Fotos = keine Seite.
    ZEITKETTE: Folge eines Clips, deren Nachbarbilder je >= min_w verifizierte Inlier haben (Riss = Schnitt/Luecke -> neues Glied). Gesperrt werden danach:
    Brueckenbild(Seite A) <-> Foto(Teil B != A), Brueckenbild ohne Seite <-> Foto, Brueckenbild <-> Brueckenbild ausser (gleiches Glied und <= fenster Bilder
    auseinander) oder (gleiche Seite). Die Seiten verbindet damit NUR eine Zeitkette, die selbst durch den Bogen laeuft."""
    import sqlite3
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); import seiten_erkennen as SE
    MAXID = 2147483647; con = sqlite3.connect(db); nm = dict(con.execute("select image_id, name from images"))
    inl = {(pid // MAXID, pid % MAXID): r for pid, r in con.execute("select pair_id, rows from two_view_geometries")}
    C = SE.gemeinschaften([(x, y, w) for (x, y), w in inl.items() if w >= min_w], list(nm))
    seite_g = {}
    for k, c in enumerate(C):
        z = {}
        for i in c:
            g = gruppe(nm[i])
            if g in ("teil0", "teil1"): z[g] = z.get(g, 0) + 1
        tot = sum(z.values()); best = max(z, key=z.get) if z else None
        seite_g[k] = best if best and z[best] >= rein * tot else None
    seite = {i: seite_g[k] for k, c in enumerate(C) for i in c}
    clips = {}
    for i, n in nm.items():
        if "__vf_" in n and gruppe(n) not in ("teil0", "teil1"):
            q, nr = n.rsplit("__vf_", 1); clips.setdefault(q, []).append((int(nr.split(".")[0]), i))
    kette = {}; pos = {}; bericht = {}
    for c, L in clips.items():
        L = [i for _, i in sorted(L)]; g = 0; nb = []
        for j, i in enumerate(L):
            if j:
                w = inl.get(tuple(sorted((L[j - 1], i))), 0); nb.append(w)
                if w < min_w: g += 1
            kette[i] = (c, g); pos[i] = j
        sq = "".join({"teil0": "0", "teil1": "1", None: "."}[seite[i]] for i in L)
        glieder = {}
        for i in L: glieder.setdefault(kette[i][1], set()).add(seite[i])
        verbindet = [k for k, v in glieder.items() if {"teil0", "teil1"} <= v]
        bericht[c] = dict(bilder=len(L), nachbar_inlier=nb, schwaechstes=min(nb) if nb else None, glieder=g + 1, seiten=sq, verbindende_glieder=verbindet)
        print(f"  {c}: {len(L)} Bilder, {g + 1} Glied(er), schwaechstes Nachbarpaar {min(nb) if nb else '-'} Inlier, Seiten {sq}, Seiten verbindende Glieder {verbindet}", flush=True)
    weg = []
    for (x, y) in inl:
        bx, by = x in kette, y in kette
        if not (bx or by): continue
        if bx and by:
            ok = (kette[x] == kette[y] and abs(pos[x] - pos[y]) <= fenster) or (seite[x] is not None and seite[x] == seite[y])
        else:
            b, f = (x, y) if bx else (y, x); ok = seite[b] is not None and seite[b] == gruppe(nm[f])
        if not ok: weg.append((int(x * MAXID + y),))
    con.executemany("delete from two_view_geometries where pair_id = ?", weg); con.executemany("delete from matches where pair_id = ?", weg); con.commit(); con.close()
    print(f"Brueckenseiten: {len(C)} Gemeinschaften, {len(weg)} Brueckenpaare gesperrt", flush=True)
    json.dump(dict(bericht=bericht, gesperrt=len(weg), seite={nm[i]: v for i, v in seite.items() if i in kette}), open(os.path.join(a.aus, f"bruecke_seiten{a.tag}.json"), "w"), indent=1)


def umeyama(X, Y):
    """Sim3 mit Y ~ s R X + t."""
    mx, my = X.mean(0), Y.mean(0); Xc, Yc = X - mx, Y - my; U, S, Vt = np.linalg.svd(Yc.T @ Xc / len(X)); D = np.eye(3)
    if np.linalg.det(U @ Vt) < 0: D[2, 2] = -1
    R = U @ D @ Vt; s = np.trace(np.diag(S) @ D) / Xc.var(0).sum(); return s, R, my - s * R @ mx


def zentren(pfad):
    import pycolmap
    r = pycolmap.Reconstruction(pfad); return {im.name: np.asarray(im.projection_center()) for im in r.images.values() if im.has_pose}


def ransac_sim3(X, Y, it=2000, tol_rel=0.05, saat=0, tol_abs=None):
    """tol_abs (Einheiten von Y) statt tol_rel x Spannweite: 22.11. Runde 2 - eine Kettenkamera 2277 km 'am Mond' machte die relative Schwelle 114 km breit,
    alles war Inlier und der Rest-Median 298 m (Koordinator-Rueckfrage; Selbsttest 0 m, Runde-1-Kontrolle 1,07 m alt / 0,41 m fest)."""
    rng = np.random.default_rng(saat); best = (None, [])
    span = np.linalg.norm(Y - Y.mean(0), axis=1).max() if tol_abs is None else tol_abs / tol_rel
    for _ in range(it):
        i = rng.choice(len(X), 4, replace=False); s, R, t = umeyama(X[i], Y[i]); f = np.linalg.norm((s * (R @ X.T)).T + t - Y, axis=1); inl = np.flatnonzero(f < tol_rel * span)
        if len(inl) > len(best[1]): best = ((s, R, t), inl)
    s, R, t = umeyama(X[best[1]], Y[best[1]]); return (s, R, t), best[1]


def grundriss(pfad, png, gr=900):
    """Draufsicht eines Probenmodells: Ebene der Kamerazentren (2 Hauptachsen), Punkte grau, Kameras Teil 0 blau, Teil 1 rot, Bruecke gruen."""
    import pycolmap, cv2
    r = pycolmap.Reconstruction(pfad); C = {im.name: np.asarray(im.projection_center()) for im in r.images.values() if im.has_pose}
    X = np.array(list(C.values())); m = X.mean(0); _, _, Vt = np.linalg.svd(X - m); E = Vt[:2]
    P = np.array([p.xyz for p in r.points3D.values()]) if r.num_points3D() else np.zeros((0, 3))
    q = np.vstack([(X - m) @ E.T, (P[::max(1, len(P) // 5000)] - m) @ E.T]); lo, hi = np.percentile(q, 3, 0), np.percentile(q, 97, 0); r_ = hi - lo; lo, hi = lo - 0.15 * r_, hi + 0.15 * r_; k = (gr - 40) / max(hi - lo)   # Fernkameras/Ausreisser nicht massgebend
    px = lambda v: (int(20 + (v[0] - lo[0]) * k), int(gr - 20 - (v[1] - lo[1]) * k))
    im = np.full((gr, gr, 3), 255, np.uint8)
    for v in ((P[::max(1, len(P) // 30000)] - m) @ E.T):
        x, y = px(v)
        if 0 <= x < gr and 0 <= y < gr: im[y, x] = (150, 150, 150)
    farbe = dict(teil0=(200, 60, 0), teil1=(0, 0, 220))
    for n, c in C.items():
        cv2.circle(im, px((c - m) @ E.T), 4, farbe.get(gruppe(n), (0, 170, 0)), -1)
    cv2.putText(im, f"{os.path.basename(os.path.dirname(pfad))}/{os.path.basename(pfad)}: blau Teil 0, rot Teil 1, gruen Bruecke", (10, 20), 0, 0.5, (0, 0, 0), 1)
    cv2.imwrite(png, im); print("Grundriss ->", png)


def lage(a):
    erg = json.load(open(os.path.join(a.aus, f"sfm_ergebnis{a.tag}.json"))); V = json.load(open(f"{SM}/vereinen_0_1_gps/vereinen.json"))
    A = zentren(V["modell_a"]); Bm = zentren(V["modell_b"]); M_gps = np.array(V["B_nach_A"]); m_a = V["rahmen_a"]["massstab"]      # Teil-0-Einheiten -> Meter (GPS-Rahmen)
    aus = {}
    for art, L in erg["modelle"].items():
        for m in L[:3]:
            try: grundriss(m["pfad"], os.path.join(a.aus, f"grundriss{a.tag}_{art}_{m['nr']}.png"))
            except Exception as e: print("Grundriss nicht gezeichnet:", e)
        for m in L:
            if not (m["je_gruppe"].get("teil0", 0) >= 3 and m["je_gruppe"].get("teil1", 0) >= 3): continue
            P = zentren(m["pfad"]); n0 = [n for n in P if n in A and gruppe(n) == "teil0"]; n1 = [n for n in P if n in Bm and gruppe(n) == "teil1"]
            if len(n0) < 4 or len(n1) < 4: continue
            sg = np.cbrt(np.linalg.det(M_gps[:3, :3]))                                                      # Teil-1-Einheiten -> Teil-0-Einheiten (GPS-Vereinigung, nur fuer die Schwelle)
            S0, i0 = ransac_sim3(np.array([P[n] for n in n0]), np.array([A[n] for n in n0]), tol_abs=a.tol_m / m_a)            # Probe -> Teil 0, Schwelle in METERN
            S1, i1 = ransac_sim3(np.array([P[n] for n in n1]), np.array([Bm[n] for n in n1]), tol_abs=a.tol_m / m_a / sg)      # Probe -> Teil 1
            s0, R0, t0 = S0; s1, R1, t1 = S1
            # Teil 1 -> Probe -> Teil 0:  x_P = (R1^T (x_B - t1)) / s1 ;  x_A = s0 R0 x_P + t0
            s = s0 / s1; R = R0 @ R1.T; t = t0 - s * R @ t1
            Mb = np.eye(4); Mb[:3, :3] = s * R; Mb[:3, 3] = t
            sg = np.cbrt(np.linalg.det(M_gps[:3, :3])); Rg = M_gps[:3, :3] / sg
            dw = np.degrees(np.arccos(np.clip((np.trace(R @ Rg.T) - 1) / 2, -1, 1)))
            c1 = np.array([Bm[n] for n in n1]); pb = (s * (R @ c1.T)).T + t; pg = (sg * (Rg @ c1.T)).T + M_gps[:3, 3]
            versatz_m = float(np.median(np.linalg.norm(pb - pg, axis=1)) * m_a)
            r0 = np.linalg.norm((s0 * (R0 @ np.array([P[n] for n in n0]).T)).T + t0 - np.array([A[n] for n in n0]), axis=1) * m_a
            rest0 = float(np.median(r0[i0])); rest0_alle = float(np.median(r0))
            r1 = np.linalg.norm((s1 * (R1 @ np.array([P[n] for n in n1]).T)).T + t1 - np.array([Bm[n] for n in n1]), axis=1) * m_a * sg; rest1 = float(np.median(r1[i1]))
            aus[f"{art}_{m['nr']}"] = dict(teil0_gemeinsam=len(n0), teil0_inlier=len(i0), teil1_gemeinsam=len(n1), teil1_inlier=len(i1), B_nach_A_bruecke=Mb.tolist(),
                                          massstab_b_nach_a_bruecke=round(float(s), 4), massstab_b_nach_a_gps=round(float(sg), 4), massstab_verhaeltnis=round(float(s / sg), 4),
                                          drehung_unterschied_grad=round(float(dw), 2), versatz_teil1_kameras_m=round(versatz_m, 2), rest_teil0_m=round(rest0, 3), rest_teil0_alle_m=round(rest0_alle, 3), rest_teil1_m=round(rest1, 3), tol_m=a.tol_m)
            print(f"  {art} Modell {m['nr']}: Teil 0 {len(i0)}/{len(n0)}, Teil 1 {len(i1)}/{len(n1)} Inlier; Bruecke gegen GPS: Drehung {dw:.1f} Grad, Massstab x{s / sg:.3f}, "
                  f"Teil-1-Kameras {versatz_m:.2f} m versetzt (Rest Median Inlier Teil 0 {rest0:.2f} m, alle {rest0_alle:.2f} m; Teil 1 {rest1:.2f} m; Schwelle {a.tol_m} m)", flush=True)
    json.dump(aus, open(os.path.join(a.aus, f"lage_ergebnis{a.tag}.json"), "w"), indent=1)


def wand(a):
    """Wanddicke (tools/wand_dicke_tor.py, Grenzen unveraendert) fuer Teil 1 gelegt UEBER DIE BRUECKE gegen UEBER DAS GPS (B_nach_A): Kopien von seiten_modelle.json
    (vereint [0, 1]) und SFM-AUSRICHTUNG (Teil-1-Kameras = Teil-0-Ausrichtung o B_nach_A) unter --aus; Kettenordner nur gelesen."""
    import subprocess, pycolmap
    sm = json.load(open(f"{KETTE}/pipe/sfm/seiten_modelle.json")); au = json.load(open(a.ausrichtung)); V = json.load(open(f"{SM}/vereinen_0_1_gps/vereinen.json"))
    st = {k: np.asarray(v["standort"], float) for k, v in au["kameras"].items() if v.get("standort") is not None}
    A = zentren(V["modell_a"]); n0 = [n for n in A if os.path.splitext(n)[0] in st or n in st]
    sA, RA, tA = umeyama(np.array([A[n] for n in n0]), np.array([st.get(os.path.splitext(n)[0], st.get(n)) for n in n0]))      # Teil 0 -> Ausrichtung
    Bm = pycolmap.Reconstruction(V["modell_b"]); L = json.load(open(os.path.join(a.aus, f"lage_ergebnis{a.tag}.json"))); varianten = dict(gps=np.array(V["B_nach_A"]))
    for k_, v_ in L.items():
        if not a.modell or k_ in a.modell: varianten[f"bruecke_{k_}"] = np.array(v_["B_nach_A_bruecke"])
    sm2 = dict(sm); sm2["vereint"] = [0, 1]; sm2["ergebnis"] = dict(sm.get("ergebnis") or {}, art="vereint"); smp = os.path.join(a.aus, "seiten_modelle_probe.json"); json.dump(sm2, open(smp, "w"))
    for nm_, M in varianten.items():
        au2 = json.loads(json.dumps(au)); k = 0
        for im in Bm.images.values():
            if not im.has_pose: continue
            c = M[:3, :3] @ np.asarray(im.projection_center()) + M[:3, 3]; y = sA * RA @ c + tA
            key = os.path.splitext(im.name)[0]; au2["kameras"][key] = dict(au2["kameras"].get(key, {}), standort=[float(x) for x in y]); k += 1
        ap_ = os.path.join(a.aus, f"ausrichtung{a.tag}_{nm_}.json"); json.dump(au2, open(ap_, "w"))
        r = subprocess.run([sys.executable, "-I", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "wand_dicke_tor.py"), a.objekt, "--seiten", smp, "--ausrichtung", ap_,
                            "--aus", os.path.join(a.aus, f"wand_dicke{a.tag}_{nm_}.json")], capture_output=True, text=True)
        print(f"== Teil 1 ueber {nm_} gelegt ({k} Kameras), wand_dicke_tor rc {r.returncode}:"); print("\n".join(r.stdout.strip().splitlines()[-8:]), r.stderr[-300:])


def schiedsrichter(a):
    """C: Bruecke als SCHIEDSRICHTER statt Lagequelle. Kandidatenlagen von Teil 1 im Modellrahmen (seiten_lod2_je_teil: GPS-Rahmen, LoD2-Bestwert fein, Bestwert
    Suche, zweitbeste Suche) gegen die Lage, die Teil 0 (LoD2-fein) o Bruecke (B_nach_A) ergibt: Abstand der Teil-1-Kameras (Median, m) und Drehunterschied."""
    import math
    J = json.load(open(f"{SM}/vereinen_0_1_lod2/lod2_teile.json")); V = json.load(open(f"{SM}/vereinen_0_1_gps/vereinen.json"))
    Ta = np.array(J["teile"]["a"]["T"]); tb = J["teile"]["b"]; Tg = np.array(tb["T_gps"]); C1 = np.array(list(zentren(V["modell_b"]).values()))
    auf = lambda M, X: X @ M[:3, :3].T + M[:3, 3]
    G = auf(Tg, C1); c = np.median(G, 0)
    def lage2d(d, s, tau):
        R = np.eye(4); w = math.radians(d); R2 = np.array([[math.cos(w), -math.sin(w)], [math.sin(w), math.cos(w)]]); R[:2, :2] = R2 / s; R[:2, 3] = c[:2] - R2 @ c[:2] / s + np.asarray(tau); return R @ Tg
    S = tb["suche"]; kand = dict(gps=Tg, lod2_fein=np.array(tb["T"]), suche_best=lage2d(S["dreh_grad"], S["massstab"], S["versatz"]),
                                 suche_zweit=lage2d(S["zweit_lage"]["dreh_grad"], S["zweit_lage"]["massstab"], S["zweit_lage"]["versatz"]))
    L = json.load(open(os.path.join(a.aus, f"lage_ergebnis{a.tag}.json"))); aus = {}
    def rot(M): s_ = np.cbrt(np.linalg.det(M[:3, :3])); return M[:3, :3] / s_, s_
    for mk, v in L.items():
        Mb = Ta @ np.array(v["B_nach_A_bruecke"]); P = auf(Mb, C1); Rb, sb = rot(Mb); zeile = {}
        for k, M in kand.items():
            Rk, sk = rot(M); dw = math.degrees(math.acos(np.clip((np.trace(Rb @ Rk.T) - 1) / 2, -1, 1)))
            zeile[k] = dict(abstand_m=round(float(np.median(np.linalg.norm(auf(M, C1) - P, axis=1))), 2), dreh_grad=round(dw, 1), massstab=round(float(sb / sk), 3))
        best = min(zeile, key=lambda k: zeile[k]["abstand_m"]); srt = sorted(zeile.values(), key=lambda z: z["abstand_m"])
        aus[mk] = dict(kandidaten=zeile, naechster=best, trennung=round(srt[1]["abstand_m"] / max(srt[0]["abstand_m"], 1e-6), 2))
        print(f"  {mk}: " + "; ".join(f"{k} {z['abstand_m']} m / {z['dreh_grad']} Grad / x{z['massstab']}" for k, z in zeile.items()) + f"  -> naechster {best} (Trennung x{aus[mk]['trennung']})", flush=True)
    json.dump(aus, open(os.path.join(a.aus, f"schiedsrichter{a.tag}.json"), "w"), indent=1)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("schritt", choices=["bilder", "merkmale", "sfm", "lage", "wand", "schiedsrichter", "seiten"]); ap.add_argument("--aus", required=True)
    ap.add_argument("--bruecke", nargs="*", default=[]); ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--bruecke-seiten", action="store_true", help="sfm: Brueckenbilder je Seite (Gemeinschaften wie Seiten-Pruefer), Seiten nur ueber Zeitketten verbinden")
    ap.add_argument("--lg-alt", help="merkmale: fruehere lg.npz desselben Bildordners - Paare alter Bilder uebernehmen")
    ap.add_argument("--db", help="seiten: Datenbank (verifiziert)")
    ap.add_argument("--lg", help="sfm: Zuordnungsdatei (Standard <aus>/lg<tag>.npz)")
    ap.add_argument("--tol-m", type=float, default=1.0, help="RANSAC-Schwelle Sim3 in Metern (lage)")
    ap.add_argument("--seiten-regel", help="seiten.json der Kette: Paare zwischen 'verwechselt'-Gruppen weglassen (Regel des Seiten-Pruefers)")
    ap.add_argument("--modell", nargs="*", help="wand: nur diese Probenmodelle (z. B. inkrementell_0)"); ap.add_argument("--tag", default=""); ap.add_argument("--ohne-querpaare", action="store_true", help="sfm: keine direkten Foto-Paare Teil 0 <-> Teil 1")
    ap.add_argument("--objekt", help="objekt.json (Schritt wand)"); ap.add_argument("--ausrichtung", help="SFM-AUSRICHTUNG-<obj>.json (Schritt wand)"); a = ap.parse_args()
    if os.path.isfile(os.path.join(a.aus, "gruppen.json")):
        g = json.load(open(os.path.join(a.aus, "gruppen.json"))); T0.update(g["teil0"]); T1.update(g["teil1"])
    regel_laden(a.seiten_regel)
    dict(bilder=bilder, merkmale=merkmale, sfm=sfm, lage=lage, wand=wand, schiedsrichter=schiedsrichter, seiten=lambda a: bruecke_seiten_sperren(a.db, a))[a.schritt](a)
