#!/usr/bin/env python3
"""bruecke_ba.py - GEMEINSAMER BUENDELAUSGLEICH zweier ueber eine duenne Bruecke gekoppelter SfM-Teile (23.11.2026, Recherche duenne Bruecken Methode 5).

ANLASS: die starre Kopplung (seiten_eck_koppeln + bruecke_hebel, Sim3) trifft die Naht (direkte Spuren 0,2-0,4 m), ein in sich verformtes, neu gerechnetes Teil B
bleibt am fernen Ende aber 0,9-2,6 m daneben (Selbsttest Stufe 2 Kaufhaus k3: Naht 0,23 / Ende 0,95 m, Massstab +4,8 %; 3 Grad Biegung: Ende 2,64 m). Eine Sim3
kann Eigenverformung grundsaetzlich nicht abfangen. Hier werden beide Teile nach der starren Kopplung zu EINEM Modell vereint und gemeinsam ausgeglichen:
  zusammenfuehren(rA, rB, M_AB, rE, direkt): Kameras/Bilder von A (eigene Lage) und B (per M_AB in den Rahmen von A), Spuren vereint per Union-Find ueber
      (Bildname, Merkmal): A-Spuren, B-Spuren, Spuren des Zwischenmodells E (gleiche SIFT-Merkmale gemeinsamer Bilder, gleiche DB) und die DIREKTEN
      Brueckenzuordnungen (ALIKED+LightGlue, bruecke_hebel.paare_pruefen; als zusaetzliche Bildpunkte angehaengt, je Bild und ALIKED-Merkmal einer).
      Startpunkt: A-Punkt, sonst B-Punkt (transformiert), sonst lineare Triangulation (Winkel >= MIN_WINKEL_GRAD). Ein Bild je Spur nur einmal (kleinster Index).
  ausgleichen(rec, info, modus): pycolmap-BA (Ceres, Cauchy), Verlustskala abnehmend VERLUST_PX (grob -> fein), nach jeder Runde Beobachtungen mit Fehler
      > FILTER_FAKTOR x Skala (mind. FILTER_MIN_PX) weg. modus 'a_fest': Posen von A konstant (A = Eichung, 7 FG durch A gesichert), B ganz frei (jede Kamera
      einzeln -> Eigenverformung von B wird von den eigenen Spuren UND den Brueckenspuren korrigiert, anders als Sim3). modus 'frei': alle Kameras frei, Eichmass
      durch zwei Kameras (BundleAdjustmentGauge.TWO_CAMS_FROM_WORLD), danach per Sim3 der A-Kamerazentren auf das alte A zurueckgelegt. Intrinsik fest (ANNAHME:
      die Teile haben ihre Intrinsik schon ausgeglichen; frei liesse B die Verformung in die Brennweite schieben), Schalter intrinsik=True.
  urteil(): 'gut' nur, wenn nach dem feinsten Schritt >= MIN_BRUECKE Brueckenspuren (Beobachtungen in A- UND B-Bildern) ueberleben, Anteil >= MIN_BRUECKE_ANTEIL
      der Start-Brueckenspuren, und der B-Eigenfehler (Rueckprojektion) nicht ueber REST_FAKTOR x vorher steigt. Getrennt davon 'start_bestaetigt': der starre
      Anteil der Bewegung von B (Sim3 B-Zentren Start -> Ende) liegt im Band der Startkopplung (bruecke_hebel.bestaetigt). Eine falsche Startkopplung (Pflicht-
      Negativfall 0,5 m / 2 Grad) darf nie 'gut' UND 'start_bestaetigt' zugleich sein.
  teil_ba(rec): letzter globaler BA EINES Teils (Mapper-Abschluss nachgeholt: Brennweite + Verzeichnung frei, Filter, Eichmass 2 Kameras) - Probe, ob die
      Eigenverformung ein Mapper-Artefakt ist (billigster Hebel, vor der Kopplung).
Belege / Messung: tools/versuche/bruecke_ba_stufe2.py (Selbsttest Stufe 2, Wahrheit = Ursprungsmodell), Doku/projekt/lage-seiten.md. Test: tools/test_bruecke_ba.py."""
import os, sys, numpy as np, pycolmap
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import seiten_eck_koppeln as EK
from sim3_robust import umeyama, matrix, anwenden

VERLUST_PX = (16.0, 4.0, 1.5)   # ANNAHME: Startfehler der Kopplung an der Naht ~0,2-0,4 m = zig Pixel -> erst grob (Cauchy 16 px), dann fein
FILTER_FAKTOR = 3.0
FILTER_MIN_PX = 4.0
MIN_WINKEL_GRAD = 1.0           # Triangulation neuer (nur direkter / nur E-) Spuren: Strahlwinkel >= 1 Grad
MIN_BRUECKE = 100               # = MIN_PUNKTE der Kopplung (seiten_eck_koppeln)
MIN_BRUECKE_ANTEIL = 0.5        # ANNAHME: mindestens die Haelfte der Start-Brueckenspuren muss den feinen Ausgleich ueberleben
REST_FAKTOR = 1.5               # ANNAHME: B-Rueckprojektionsfehler (Median) darf durch die Bruecke hoechstens x1,5 steigen
MAX_ITER = 100


class _UF:
    def __init__(self): self.p = []
    def neu(self): self.p.append(len(self.p)); return len(self.p) - 1
    def finde(self, x):
        p = self.p
        while p[x] != x: p[x] = p[p[x]]; x = p[x]
        return x
    def vereinen(self, a, b):
        a, b = self.finde(a), self.finde(b)
        if a != b: self.p[max(a, b)] = min(a, b)


def _pose(im):
    cw = im.cam_from_world(); return np.asarray(cw.rotation.matrix(), float), np.asarray(cw.translation, float)


def _rigid(R, t): return pycolmap.Rigid3d(pycolmap.Rotation3d(np.asarray(R, float)), np.asarray(t, float))


def _triangulieren(Rs, ts, ns):
    """Lineare Triangulation (normierte Bildkoordinaten). -> (X oder None, Strahlwinkel Grad)."""
    A = []
    for R, t, n in zip(Rs, ts, ns):
        P = np.c_[R, t]; A.append(n[0] * P[2] - P[0]); A.append(n[1] * P[2] - P[1])
    _, _, Vt = np.linalg.svd(np.array(A)); h = Vt[-1]
    if abs(h[3]) < 1e-12: return None, 0.0
    X = h[:3] / h[3]
    if any((R @ X + t)[2] <= 0 for R, t in zip(Rs, ts)): return None, 0.0
    C = [-R.T @ t for R, t in zip(Rs, ts)]; d = [(X - c) / max(np.linalg.norm(X - c), 1e-12) for c in C]; w = 0.0
    for i in range(len(d)):
        for j in range(i + 1, len(d)): w = max(w, float(np.degrees(np.arccos(np.clip(d[i] @ d[j], -1, 1)))))
    return X, w


def direkte_zuordnungen(z2d):
    """bruecke_hebel.paare_pruefen-'_z2d' -> Liste (bild_a, bild_b, xy_a, xy_b, kp_a, kp_b) (nur Eintraege mit Merkmalsindizes, ab 23.11.2026)."""
    return [(z[5], z[6], np.asarray(z[9], float), np.asarray(z[10], float), np.asarray(z[7], int), np.asarray(z[8], int)) for z in z2d if len(z) >= 11]


def zusammenfuehren(rA, rB, M_AB, rE=None, direkt=(), mit_e=True, mit_direkt=True):
    """A + B (B per M_AB in den Rahmen von A) -> (Rekonstruktion, info). info: namen_a, namen_b, bild_id je Name, Klasse je 3D-Punkt ('a'|'b'|'ab'), Zaehler."""
    s, Rm, tm = EK.zerlegen(M_AB); rec = pycolmap.Reconstruction(); info = dict(namen_a=set(), namen_b=set(), bild_id={}, quelle={}, n_sift={})
    cam_neu, nid = {}, [1]
    def kamera(src, cam):
        k = (src, cam.camera_id)
        if k not in cam_neu:
            c = pycolmap.Camera(cam.todict()); c.camera_id = nid[0]; nid[0] += 1; rec.add_camera_with_trivial_rig(c); cam_neu[k] = c.camera_id
        return cam_neu[k]
    bilder = {}   # name -> [xy (n x 2), cam_id, R, t, src]
    for src, r in (("a", rA), ("b", rB)):
        for im in r.images.values():
            if not im.has_pose: continue
            if im.name in bilder: info["namen_" + src].add(im.name); continue     # Bild in beiden Teilen: Lage von A, Merkmale gemeinsam
            R, t = _pose(im)
            if src == "b": R, t = R @ Rm.T, s * t - R @ Rm.T @ tm
            xy = np.array([q.xy for q in im.points2D], float).reshape(-1, 2); bilder[im.name] = [xy, kamera(src, r.cameras[im.camera_id]), R, t, src]
            info["n_sift"][im.name] = len(xy); info["namen_" + src].add(im.name)
    # zusaetzliche Bildpunkte der direkten Zuordnungen
    extra = {}   # (name, ALIKED-Merkmal) -> angehaengter Bildpunkt-Index (hinter den SIFT-Punkten)
    zuord = [z for z in (direkt if mit_direkt else ()) if z[0] in bilder and z[1] in bilder]
    neu_xy = {}
    for a, b, xa, xb, ka, kb in zuord:
        for n, xs, ks in ((a, xa, ka), (b, xb, kb)):
            liste = neu_xy.setdefault(n, [])
            for x, k in zip(xs, ks):
                if (n, int(k)) not in extra: extra[(n, int(k))] = info["n_sift"][n] + len(liste); liste.append(np.asarray(x, float))
    for n, liste in neu_xy.items(): bilder[n][0] = np.vstack([bilder[n][0], np.array(liste).reshape(-1, 2)])
    iid = 1
    for n in sorted(bilder):
        xy, cid, R, t, src = bilder[n]; im = pycolmap.Image(name=n, keypoints=xy, camera_id=cid, image_id=iid)
        rec.add_image_with_trivial_frame(im, _rigid(R, t)); info["bild_id"][n] = iid; iid += 1
    # Spuren vereinen
    uf, knoten, xyz_a, xyz_b = _UF(), {}, {}, {}
    def kn(n, i):
        k = (n, int(i))
        if k not in knoten: knoten[k] = uf.neu()
        return knoten[k]
    def spuren(r, wo, xyz=None, M=None):
        names = {im.image_id: im.name for im in r.images.values() if im.has_pose}; nn = 0
        ok = {i for i, n in names.items() if n in bilder and info["n_sift"][n] == r.images[i].num_points2D()}
        for pid, p in r.points3D.items():
            el = [(names[e.image_id], e.point2D_idx) for e in p.track.elements if e.image_id in ok and names[e.image_id] in wo]
            if len(el) < (1 if xyz is not None else 2): continue
            ks = [kn(n, i) for n, i in el]
            for k in ks[1:]: uf.vereinen(ks[0], k)
            if xyz is not None: xyz.setdefault(ks[0], []).append(np.asarray(p.xyz, float) if M is None else anwenden(M, np.asarray(p.xyz, float)[None])[0])
            nn += 1
        return nn
    info["spuren_a"] = spuren(rA, info["namen_a"], xyz_a); info["spuren_b"] = spuren(rB, info["namen_b"], xyz_b, M_AB)
    info["spuren_e"] = spuren(rE, set(bilder)) if (rE is not None and mit_e) else 0
    nd = 0
    for a, b, xa, xb, ka, kb in zuord:
        for k1, k2 in zip(ka, kb): uf.vereinen(kn(a, extra[(a, int(k1))]), kn(b, extra[(b, int(k2))])); nd += 1
    info["zuordnungen_direkt"] = nd
    gruppen = {}
    for (n, i), k in knoten.items(): gruppen.setdefault(uf.finde(k), []).append((n, i))
    wurzel_xyz = {}
    for src, d in (("a", xyz_a), ("b", xyz_b)):
        for k, v in d.items(): wurzel_xyz.setdefault(uf.finde(k), {}).setdefault(src, []).extend(v)
    klasse, zaehler = {}, dict(a=0, b=0, ab=0, verworfen_trianguliert=0, doppelt_im_bild=0)
    for w, obs in gruppen.items():
        je = {}
        for n, i in sorted(obs, key=lambda o: o[1]):
            if n in je: zaehler["doppelt_im_bild"] += 1; continue
            je[n] = i
        if len(je) < 2: continue
        q = wurzel_xyz.get(w, {})
        if "a" in q: X = np.median(np.array(q["a"]), 0)
        elif "b" in q: X = np.median(np.array(q["b"]), 0)
        else:
            ns = list(je); Rs = [bilder[n][2] for n in ns]; ts = [bilder[n][3] for n in ns]
            nrm = [rec.cameras[bilder[n][1]].cam_from_img(bilder[n][0][je[n]][None].astype(float))[0] for n in ns]
            X, wk = _triangulieren(Rs, ts, nrm)
            if X is None or wk < MIN_WINKEL_GRAD: zaehler["verworfen_trianguliert"] += 1; continue
        tr = pycolmap.Track([pycolmap.TrackElement(info["bild_id"][n], int(i)) for n, i in je.items()])
        pid = rec.add_point3D(np.asarray(X, float), tr)
        ha = any(n in info["namen_a"] for n in je); hb = any(n in info["namen_b"] and n not in info["namen_a"] for n in je)
        k = "ab" if (ha and hb) else ("a" if ha else "b"); klasse[pid] = k; zaehler[k] += 1
    info["klasse"] = klasse; info["zaehler"] = zaehler; info["ids_a"] = {info["bild_id"][n] for n in info["namen_a"]}
    info["ids_b"] = {info["bild_id"][n] for n in info["namen_b"] - info["namen_a"]}
    return rec, info


def fehler(rec, info):
    """Rueckprojektionsfehler (px) je Beobachtung, getrennt nach Punktklasse -> dict(klasse: array), plus 'b_bilder' (alle Beobachtungen in B-Bildern)."""
    out = {"a": [], "b": [], "ab": [], "b_bilder": []}
    for pid, p in rec.points3D.items():
        k = info["klasse"].get(pid, "a"); X = p.xyz
        for e in p.track.elements:
            im = rec.images[e.image_id]; pr = im.project_point(X)
            d = 1e6 if pr is None else float(np.linalg.norm(np.asarray(pr) - im.points2D[e.point2D_idx].xy))
            out[k].append(d)
            if e.image_id in info["ids_b"]: out["b_bilder"].append(d)
    return {k: np.array(v) for k, v in out.items()}


def _filtern(rec, grenze_px):
    weg = []
    for pid, p in rec.points3D.items():
        for e in p.track.elements:
            im = rec.images[e.image_id]; pr = im.project_point(p.xyz)
            if pr is None or np.linalg.norm(np.asarray(pr) - im.points2D[e.point2D_idx].xy) > grenze_px: weg.append((pid, e.image_id, e.point2D_idx))
    n = 0
    for pid, i, k in weg:
        if rec.exists_point3D(pid) and rec.images[i].points2D[k].has_point3D(): rec.delete_observation(i, k); n += 1
    return n


def _ba(rec, ids, konstant=(), skala=1.5, intrinsik=False, eichung_zwei=False, max_iter=MAX_ITER, verlust=True):
    opt = pycolmap.BundleAdjustmentOptions(); opt.refine_focal_length = intrinsik; opt.refine_extra_params = intrinsik; opt.refine_principal_point = False
    if verlust: opt.ceres.loss_function_type = pycolmap.LossFunctionType.CAUCHY; opt.ceres.loss_function_scale = float(skala)
    opt.ceres.solver_options.max_num_iterations = max_iter; opt.print_summary = False
    cfg = pycolmap.BundleAdjustmentConfig()
    for i in ids: cfg.add_image(i)
    for i in konstant: cfg.set_constant_rig_from_world_pose(rec.images[i].frame_id)
    if eichung_zwei: cfg.fix_gauge(pycolmap.BundleAdjustmentGauge.TWO_CAMS_FROM_WORLD)
    s = pycolmap.create_default_bundle_adjuster(opt, cfg, rec).solve()
    return dict(anfang=float(getattr(s, "initial_cost", np.nan)), ende=float(getattr(s, "final_cost", np.nan)))


def zentren(rec, ids=None):
    return {rec.images[i].name: np.asarray(rec.images[i].projection_center(), float) for i in (ids if ids is not None else rec.reg_image_ids())}


def ausgleichen(rec, info, modus="a_fest", intrinsik=False, verlust_px=VERLUST_PX):
    """Gemeinsamer BA (in place). -> dict(runden, fehler_vorher/nachher je Klasse, Brueckenspuren, Bewegung von B/A)."""
    ids = sorted(rec.reg_image_ids()); ca0 = zentren(rec, sorted(info["ids_a"])); cb0 = zentren(rec, sorted(info["ids_b"]))
    f0 = fehler(rec, info); ab0 = int(sum(1 for p in rec.points3D if info["klasse"].get(p) == "ab")); runden = []
    for sk in verlust_px:
        r = _ba(rec, ids, konstant=sorted(info["ids_a"]) if modus == "a_fest" else (), skala=sk, intrinsik=intrinsik, eichung_zwei=(modus == "frei"))
        r["skala_px"] = sk; r["gefiltert"] = _filtern(rec, max(FILTER_FAKTOR * sk, FILTER_MIN_PX)); runden.append(r)
    if modus == "frei":    # Eichmass zurueck: A-Zentren auf ihr altes Lager
        c1 = zentren(rec, sorted(info["ids_a"])); n = sorted(ca0); M = matrix(*umeyama(np.array([c1[k] for k in n]), np.array([ca0[k] for k in n])))
        rec.transform(pycolmap.Sim3d(M[:3, :]))
    f1 = fehler(rec, info); ab1 = int(sum(1 for p in rec.points3D if info["klasse"].get(p) == "ab"))
    cb1 = zentren(rec, sorted(info["ids_b"])); ca1 = zentren(rec, sorted(info["ids_a"])); nb = sorted(cb0)
    X0 = np.array([cb0[k] for k in nb]); X1 = np.array([cb1[k] for k in nb]); s, R, t = umeyama(X0, X1); Mb = matrix(s, R, t)
    ausd = EK.ausdehnung(X0); verf = np.linalg.norm(anwenden(Mb, X0) - X1, axis=1)
    med = lambda v: round(float(np.median(v)), 3) if len(v) else None
    return dict(modus=modus, intrinsik=intrinsik, runden=runden, brueckenspuren_start=ab0, brueckenspuren_ende=ab1,
                fehler_px_vorher={k: med(v) for k, v in f0.items()}, fehler_px_nachher={k: med(v) for k, v in f1.items()},
                b_starr=dict(M=Mb.tolist(), drehung_grad=round(EK.winkel(R), 4), massstab_rel=round(s - 1, 5), versatz_rel=round(float(np.median(np.linalg.norm(anwenden(Mb, X0) - X0, axis=1))) / max(ausd, 1e-12), 5)),
                b_verformung_rel=dict(median=round(float(np.median(verf)) / max(ausd, 1e-12), 5), p90=round(float(np.percentile(verf, 90)) / max(ausd, 1e-12), 5)),
                a_bewegung_rel=round(float(np.median([np.linalg.norm(ca1[k] - ca0[k]) for k in ca0])) / max(EK.ausdehnung(np.array(list(ca0.values()))), 1e-12), 5))


def urteil(erg, M_AB_start, PB, sigma_rad):
    """-> (gut, start_bestaetigt, gruende). M_AB_start = Startkopplung B -> A, PB = Punkte von B (eigener Rahmen)."""
    import bruecke_hebel as BH
    g = []; n0, n1 = erg["brueckenspuren_start"], erg["brueckenspuren_ende"]
    if n1 < MIN_BRUECKE: g.append(f"Brueckenspuren {n1} < {MIN_BRUECKE}")
    if n0 and n1 < MIN_BRUECKE_ANTEIL * n0: g.append(f"Brueckenspuren {n1}/{n0} < {MIN_BRUECKE_ANTEIL:.0%}")
    bv, bn = erg["fehler_px_vorher"].get("b"), erg["fehler_px_nachher"].get("b")
    if bv and bn and bn > REST_FAKTOR * max(bv, 0.3): g.append(f"B-Rueckprojektion {bn} > {REST_FAKTOR} x {bv} px")
    M_end = np.asarray(erg["b_starr"]["M"]) @ M_AB_start; ok_s, d = BH.bestaetigt(M_end, M_AB_start, PB, sigma_rad)
    return not g, bool(ok_s), dict(gruende=g or ["stimmig"], start=d)


def teil_ba(rec, runden=3, filter_px=4.0, intrinsik=True):
    """Letzter globaler BA eines Teils (in place, wie der Abschluss des schrittweisen Mappers: Brennweite + Verzeichnung frei, quadratischer Verlust, danach
    Beobachtungen > filter_px weg, 'runden' mal). Eichmass: zwei Kameras fest. -> dict(fehler_px vorher/nachher, Bewegung der Kamerazentren relativ)."""
    info = dict(klasse={}, ids_b=set()); ids = sorted(rec.reg_image_ids()); c0 = zentren(rec, ids); f0 = fehler(rec, info)["a"]; rr = []
    for _ in range(runden):
        r = _ba(rec, ids, intrinsik=intrinsik, eichung_zwei=True, verlust=False); r["gefiltert"] = _filtern(rec, filter_px); rr.append(r)
    c1 = zentren(rec, ids); n = sorted(c0); X0 = np.array([c0[k] for k in n]); X1 = np.array([c1[k] for k in n]); M = matrix(*umeyama(X0, X1))
    v = np.linalg.norm(anwenden(M, X0) - X1, axis=1) / max(EK.ausdehnung(X0), 1e-12); f1 = fehler(rec, info)["a"]
    return dict(runden=rr, fehler_px_vorher=round(float(np.median(f0)), 3), fehler_px_nachher=round(float(np.median(f1)), 3),
                verformung_rel_median=round(float(np.median(v)), 5), verformung_rel_p90=round(float(np.percentile(v, 90)), 5))
