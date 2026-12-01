#!/usr/bin/env python3
"""limap_zone.py - MESSVERSUCH LIMAP je Bauteilzone (25.11.2026, Messplan Doku/projekt/kanten-messen/limap_messplan.md). NUR MESSUNG, kein Einbau.
3D-Linien einer Zone NUR aus Fotos + SfM-Posen/Intrinsik (kam_wand.json/kam_plus.json im Modellrahmen) per LIMAP-Linientriangulation
(exhaustive Linienpaare, keine Deskriptoren, keine Punkte, keine Gruppen/Fluchtpunkte, kein BA). KEINE Wolke, keine Tiefenkarten, kein sweep.npz,
kein ebene.stl als Eingabe. Nachbarn nur aus Kamerageometrie; Bereichskasten = Lage-Veto.
Synonyme: Linien-SfM, 3D-Linien, Line3D, LIMAP, DeepLSD, Linientriangulation, Kanten-Gegenprobe.
Verwandt/Vorlaeufer: tools/limap_lauf.py + tools/limap_auswerten.py (BS61, mit MVS-Tiefe), tools/limap_proto*.py (9.11., Wolkentiefe), tools/kanten_3d.py (Eigenbau LSD), tools/kanten_triangulation.py (Linienpaare ohne Wolke),
 tools/kanten_tiefe_sweep_flaeche.py (Sweep, Vergleich K_S), tools/linien_bauteile.py (Referenzkanten linien_auto), tools/teil_fotoform.py (Foto-Tor).
Lizenz: LIMAP BSD-3, DeepLSD MIT, ABER pytlsd-Kern (lsd.cpp) AGPL-3 -> Detektor 'deeplsd'/'lsd' nur Test; 'cvlsd' = OpenCV-LSD (BSD-artig).
Aufruf (venv /media/oem/rcdaten/venv-limap):
  limap_zone.py laufen  ZONE.json OUT [--detektor deeplsd|cvlsd] [--teil A|A1|A2] [--kontrolle keine|perm|stoer] [--seed 0] [--kasten_faktor 1 --kasten_versatz 0]
ZONE.json (aus limap_zone_vor.py): {kameras: {name: {Rn,tn,C,f,cx,cy,W,H,params}}, fotos_dir, A: [...], B: [...], A1, A2, box_c, box_ax (3x3), box_h (3), ...}
Ausgabe OUT/linien.npy (N,2,3 Modellrahmen) + OUT/linien_spur.npy (N, Anzahl Fotos) + OUT/lauf.json"""
import sys, os, json, time, shutil, resource
from pathlib import Path
import numpy as np

def opt(n, d, t=str): return t(sys.argv[sys.argv.index(n) + 1]) if n in sys.argv else d


def nachbarn_geo(K, namen, ziel, k=12, wmin=3.0, wmax=40.0):
    """Nachbarn je Foto NUR aus Kamerageometrie: Blick auf das Zonenziel, Schnittwinkel wmin..wmax Grad, Abstandsverhaeltnis 0,5-2 (nahe Winkelmitte zuerst)."""
    C = np.array([K[n]["C"] for n in namen], float); v = ziel - C; dist = np.linalg.norm(v, axis=1); v = v / dist[:, None]
    nb = {}
    for i in range(len(namen)):
        cw = np.degrees(np.arccos(np.clip(v @ v[i], -1, 1))); r = dist / dist[i]
        ok = [j for j in range(len(namen)) if j != i and wmin <= cw[j] <= wmax and 0.5 <= r[j] <= 2.0]
        ok.sort(key=lambda j: abs(cw[j] - 15.0)); nb[i] = ok[:k]
    return nb


def sieht(K, n, P):
    """Anteil der Punkte P, die vor der Kamera n im Bild liegen."""
    k = K[n]; R = np.array(k["Rn"]); t = np.array(k["tn"]); X = P @ R.T + t; z = X[:, 2]
    u = k["f"] * X[:, 0] / np.maximum(z, 1e-6) + k["cx"]; v = k["f"] * X[:, 1] / np.maximum(z, 1e-6) + k["cy"]
    return float(np.mean((z > 0.5) & (u >= 0) & (u < k["W"]) & (v >= 0) & (v < k["H"])))


def modell_schreiben(K, namen, ziel_dir, kontrolle, seed, st_m=0.3, st_g=1.0):
    import pycolmap
    rng = np.random.default_rng(seed); rec = pycolmap.Reconstruction()
    posen = [(np.array(K[n]["Rn"], float), np.array(K[n]["tn"], float)) for n in namen]
    if kontrolle == "perm":                      # N1: Posen unter den Bildern vertauschen (Bilder bleiben)
        p = rng.permutation(len(namen)); posen = [posen[j] for j in p]
    for i, n in enumerate(namen):
        k = K[n]; R, t = posen[i]
        if kontrolle == "stoer":                 # N2: je Pose 0,3 m / 1 Grad zufaellig (Zentrum verschoben, Blick gedreht)
            from scipy.spatial.transform import Rotation as Ro
            dR = Ro.from_rotvec(rng.normal(size=3) / np.sqrt(3) * np.radians(st_g)).as_matrix()
            C = -R.T @ t; C = C + rng.normal(size=3) / np.sqrt(3) * st_m; R = dR @ R; t = -R @ C
        cam = pycolmap.Camera(model="SIMPLE_RADIAL", width=int(k["W"]), height=int(k["H"]),
                              params=[float(x) for x in k["params"][:4]], camera_id=i + 1)
        rec.add_camera_with_trivial_rig(cam)
        img = pycolmap.Image(name=n, camera_id=i + 1, image_id=i + 1)
        rec.add_image_with_trivial_frame(img, pycolmap.Rigid3d(pycolmap.Rotation3d(R), t))
    ziel_dir.mkdir(parents=True, exist_ok=True); rec.write(str(ziel_dir)); return rec


def cvlsd_registrieren():
    """OpenCV-LSD (BSD-artige OpenCV-Lizenz) als LIMAP-Detektor 'cvlsd' (Produktpfad, Tauschtest N4)."""
    import cv2
    from limap.image.line import register_detector as RD
    from limap.image.line.base_detector import BaseDetector
    class CvLSD(BaseDetector):
        def get_module_name(self): return "cvlsd"
        def detect(self, image_path):
            g = cv2.imread(str(image_path), 0); d = cv2.createLineSegmentDetector(cv2.LSD_REFINE_STD); L = d.detect(g)[0]
            if L is None: return np.zeros((0, 5))
            L = L.reshape(-1, 4); s = np.linalg.norm(L[:, 2:] - L[:, :2], axis=1)
            return np.hstack([L, s[:, None]])
    import limap.image.line.line_ops as LO
    alt = RD.get_detector
    def neu(method, loptions):
        return CvLSD(loptions.base_options) if method == "cvlsd" else alt(method, loptions)
    RD.get_detector = neu; LO.get_detector = neu
    from limap.image.line import register_detector as RD2
    alt_u = RD2.get_uncertainty2d
    def unsich(method): return alt_u("lsd") if method == "cvlsd" else alt_u(method)
    RD2.get_uncertainty2d = unsich
    import limap.image.line as LI; LI.get_uncertainty2d = unsich
    return neu


def laufen():
    zone = json.load(open(sys.argv[2])); out = Path(sys.argv[3]); out.mkdir(parents=True, exist_ok=True)
    det = opt("--detektor", "deeplsd"); teil = opt("--teil", "A"); kontrolle = opt("--kontrolle", "keine"); seed = opt("--seed", 0, int)
    kf = opt("--kasten_faktor", 1.0, float); kv = opt("--kasten_versatz", 0.0, float)
    K = zone["kameras"]; namen = sorted(zone[teil]); t0 = time.time()
    img_dir = out / "bilder"; img_dir.mkdir(exist_ok=True)
    for n in namen:
        q = os.path.realpath(os.path.join(zone["fotos_dir"], n)); z = img_dir / n
        if not z.exists(): os.symlink(q, z)
    modell_schreiben(K, namen, out / "modell", kontrolle, seed, opt("--stoer_m", 0.3, float), opt("--stoer_grad", 1.0, float))
    box_c = np.array(zone["box_c"]) + kv * np.array(zone["box_ax"])[2]; box_h = np.array(zone["box_h"]) * kf; ax = np.array(zone["box_ax"])
    ecken = np.array([box_c + sx * box_h[0] * ax[0] + sy * box_h[1] * ax[1] + sz * box_h[2] * ax[2]
                      for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)])
    ranges = (ecken.min(0), ecken.max(0))
    nb_i = nachbarn_geo(K, namen, np.array(zone["box_c"]), k=opt("--nb", 12, int))
    neighbors = {i + 1: [j + 1 for j in v] for i, v in nb_i.items()}
    if det == "cvlsd": cvlsd_registrieren()
    from limap.runners.automatic_structure_triangulation import AutomaticStructureTriangulationOptions as O, automatic_structure_triangulation as AST
    o = O(); o.use_exhaustive_line_matching = True; o.use_groups = False; o.run_bundle_adjustment = False; o.n_visible_views = 3
    o.max_image_dim = opt("--max_dim", 1600, int); o.cleanup_frontend_workspace = False
    idesc = o._image_description; idesc.skip_point_detection = True; idesc.skip_group_description = True
    idesc.line_detection.detector_method = det; idesc.line_detection.extractor_method = None; idesc.line_detection.compute_descinfo = False
    iass = o._image_association; iass.skip_point_matching = True; iass.skip_group_matching = True; iass.skip_group_voting = True
    iass.vp_geometric_verification = False; iass.plane_geometric_verification = False
    lt = o._structure_triangulation.line_triangulation; lt.use_point_assisted_triangulation = False; lt.use_vp_assisted_triangulation = False
    o.weight_path = Path(opt("--gewichte", "/media/oem/rcdaten/tmp/limap_agent/gewichte"))
    # 28.11.2026 TEST T1 (Nutzer: Lizenz beim Testen egal): Zusatzwege einzeln zuschaltbar. Ohne Schalter = Messplan 25.11. (streng, punktfrei).
    #  --gluestick : Linienzuordnung GlueStick (wireframe-Deskriptor) statt exhaustive Paare
    #  --vp        : Fluchtpunkte (JLinkage) je Bild + VP-gestuetzte Triangulation + VP-Pruefung (nur Bildlinien, keine Punkte)
    #  --ebenen    : Ebenen pxwplanar (Gruppen) + Ebenenpruefung (nur mit --vp sinnvoll)
    #  --punkte    : ALIKED + LightGlue Punkte, punktgestuetzte Triangulation (Punkte aus FOTO-Zuordnung, keine Wolke)
    #  --ba        : LIMAP-Ausgleich der Linien (Posen bleiben)
    #  --setze PFAD=WERT (mehrfach): z. B. line_triangulation.IoU_threshold=0 (Pfad unter o._structure_triangulation bzw. o.)
    modus = []
    if "--gluestick" in sys.argv:
        o.use_exhaustive_line_matching = False; idesc.line_detection.extractor_method = "wireframe"; idesc.line_detection.compute_descinfo = True
        o._image_association.line_matcher.method = "gluestick"
        if "--topk" in sys.argv: o._image_association.line_matcher._matching_options.base_options.topk = opt("--topk", 0, int)   # 0 = 1:1, k = k Kandidaten je Linie
        modus.append("topk%d" % o._image_association.line_matcher._matching_options.base_options.topk)
        modus.append("gluestick")
    if "--vp" in sys.argv:
        o.use_groups = True; idesc.skip_group_description = False; idesc.group_description.detect_vp = True; idesc.group_description.detect_plane = "--ebenen" in sys.argv
        iass.skip_group_matching = False; iass.skip_group_voting = False; iass.vp_geometric_verification = True; iass.plane_geometric_verification = "--ebenen" in sys.argv
        lt.use_vp_assisted_triangulation = True; modus.append("vp" + ("+ebenen" if "--ebenen" in sys.argv else ""))
        # pylimap 2.0 Bindungsfehler (28.11.): convert_vpresults_to_groups2d nimmt kein Python-dict -> je Bild einzeln umwandeln
        import limap.image.groups.group_ops as GO
        from limap.image.groups import vplib as VPL
        GO.convert_vpresults_to_groups2d = lambda vr: {k_: VPL.convert_vpresult_to_groups2d(v_) for k_, v_ in vr.items()}
    if "--punkte" in sys.argv:
        idesc.skip_point_detection = False; iass.skip_point_matching = False; lt.use_point_assisted_triangulation = True; modus.append("punkte")
    if "--ba" in sys.argv:
        o.run_bundle_adjustment = True; modus.append("ba")
    gesetzt = {}
    for i, a_ in enumerate(sys.argv):
        if a_ == "--setze":
            pfad, wert = sys.argv[i + 1].split("=", 1); teile = pfad.split(".")
            ziel = o._structure_triangulation if teile[0] in ("line_triangulation", "group_triangulation") else o
            for t_ in teile[:-1]: ziel = getattr(ziel, t_)
            alt_ = getattr(ziel, teile[-1]); typ = type(alt_); w_ = (wert.lower() in ("1", "true", "ja")) if typ is bool else typ(wert)
            setattr(ziel, teile[-1], w_)
            if "linker" in pfad and len(teile) == 3:          # pybind-Unterstruktur: Kopie zurueckschreiben
                setattr(lt, teile[1], ziel)
            nach = o._structure_triangulation if teile[0] in ("line_triangulation", "group_triangulation") else o
            for t_ in teile: nach = getattr(nach, t_)
            gesetzt[pfad] = [alt_, nach]
            if nach != w_: print("SETZEN WIRKUNGSLOS", pfad, w_, nach); sys.exit(3)
    # --det_aus LAUF: 2D-Linien eines frueheren Laufs (gleiche Bilder/Teil) wiederverwenden -> kein DeepLSD/GPU noetig; --merge = 2D-Stuecke
    # vorher mit LIMAP merge_lines verbinden (lange Gesimskanten zerfallen sonst in Stuecke ohne Epipolar-Ueberlappung)
    if "--det_aus" in sys.argv:
        q = Path(opt("--det_aus", "")) / "limap" / "frontend" / "line_detections"; z_ = out / "limap" / "frontend" / "line_detections"
        if not z_.exists():                                                   # nach Bildname umnummern (Teil A1/A2 hat andere image_id)
            import pycolmap
            qid = {im.name: i for i, im in pycolmap.Reconstruction(str(Path(opt("--det_aus", "")) / "modell")).images.items()}
            for d_ in [p_ for p_ in q.iterdir() if p_.is_dir()]:
                sd_ = d_ / "segments"; zd_ = z_ / d_.name / "segments"; zd_.mkdir(parents=True, exist_ok=True)
                for i, n in enumerate(namen):
                    if n in qid and (sd_ / f"segments_{qid[n]}.txt").exists(): shutil.copy(sd_ / f"segments_{qid[n]}.txt", zd_ / f"segments_{i + 1}.txt")
        if "--merge" in sys.argv:
            from limap.image.line.line_utils import merge_lines
            import limap.util.io as limapio
            sd = z_ / det / "segments"; n0 = n1 = 0
            for f in sorted(sd.glob("segments_*.txt")):
                iid = int(f.stem.split("_")[1]); s_ = limapio.read_txt_segments(str(sd), iid); n0 += len(s_)
                m_ = merge_lines(np.asarray(s_)[:, :4].reshape(-1, 2, 2)).reshape(-1, 4); n1 += len(m_)
                limapio.save_txt_segments(str(sd), iid, m_)
            print("MERGE 2D", n0, "->", n1); modus.append("merge2d")
        o.skip_exists = True; modus.append("det_aus")
    final = AST(o, img_dir, out / "modell", out / "limap", neighbors=neighbors, ranges=ranges)
    W = waechter(out / "limap", o)
    if not W["gueltig"]: print("WAECHTER UNGUELTIG" if not modus else "WAECHTER (Testmodus %s, Abweichung erwartet)" % modus, W)
    L, spur = linien_lesen(final, out / "limap")
    np.save(out / "linien.npy", L); np.save(out / "linien_spur.npy", spur)
    json.dump(dict(detektor=det, teil=teil, kontrolle=kontrolle, seed=seed, fotos=len(namen), linien=int(len(L)), spur_ge4=int((spur >= 4).sum()),
                   sekunden=round(time.time() - t0, 1), stoer=[opt("--stoer_m", 0.3, float), opt("--stoer_grad", 1.0, float)], ram_mb=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024), kasten=[kf, kv],
                   ranges=[r.tolist() for r in ranges], waechter=W, modus=modus, gesetzt=gesetzt,
                   nachbarn=opt("--nb", 12, int)), open(out / "lauf.json", "w"), indent=1)
    print("FERTIG", len(L), "Linien", "%.0fs" % (time.time() - t0))


def linien_lesen(final_dir, arbeit):
    """3D-Linien (N,2,3) + Spurlaenge (Zahl der Bilder) aus dem LIMAP-Endmodell (pylimap 2.0 HolisticReconstruction)."""
    from limap.scene import HolisticReconstruction as H
    try: hr = H.read(str(final_dir))
    except TypeError: hr = H(); hr.read(str(final_dir))
    sr = hr.structure_recon; L = []; sp = []
    items = sr.lines3D.items() if hasattr(sr.lines3D, "items") else [(i, sr.line(i)) for i in sr.line3D_ids()]
    for i, l in items:
        a = np.asarray(l.start, float).ravel(); b = np.asarray(l.end, float).ravel(); L.append([a, b])
        tr = l.track; n = len(set(getattr(tr, "image_ids", None) or [getattr(e, "image_id", j) for j, e in enumerate(getattr(tr, "elements", []))]))
        sp.append(n)
    return np.asarray(L, float).reshape(-1, 2, 3), np.asarray(sp, int)


def waechter(arbeit, o):
    """Kein Punkt darf in die Linien gehen: Zwischenmodell point_triangulation muss 0 3D-Punkte haben; Pflichtschalter protokollieren."""
    import pycolmap
    pt = Path(arbeit) / "point_triangulation"; n3 = pycolmap.Reconstruction(str(pt)).num_points3D() if pt.exists() else 0
    lt = o._structure_triangulation.line_triangulation
    sch = dict(use_exhaustive_line_matching=o.use_exhaustive_line_matching, use_groups=o.use_groups, run_bundle_adjustment=o.run_bundle_adjustment,
               skip_point_detection=o._image_description.skip_point_detection, skip_point_matching=o._image_association.skip_point_matching,
               use_point_assisted_triangulation=lt.use_point_assisted_triangulation, use_vp_assisted_triangulation=lt.use_vp_assisted_triangulation,
               detector=o._image_description.line_detection.detector_method, extractor=o._image_description.line_detection.extractor_method)
    soll = dict(use_exhaustive_line_matching=True, use_groups=False, run_bundle_adjustment=False, skip_point_detection=True, skip_point_matching=True,
                use_point_assisted_triangulation=False, use_vp_assisted_triangulation=False, extractor=None)
    ok = n3 == 0 and all(sch[k] == v for k, v in soll.items())
    return dict(punkte3d_zwischen=int(n3), schalter=sch, gueltig=bool(ok))


# ------------------------------------------------------------------ Vorbereitung (Zone, Kameras, Holdout-Bloecke, Referenzkanten)
def ebene_w(e, u, z):
    ne = e.get("neigung") or {}
    if "a" in ne: return float(ne["a"] + ne.get("b_u", 0.0) * (u - ne.get("u_ref", 0.0)) + ne.get("c_z", 0.0) * (z - ne.get("z_ref", 0.0)))
    return float(e.get("w", 0.0))


def welt(e, u, z, w_rel=0.0):
    o, d, n = (np.asarray(e[k], float) for k in ("o", "d", "n")); w = ebene_w(e, u, z) + w_rel; xy = o + u * d + w * n
    return np.array([xy[0], xy[1], z])


def vorbereiten():
    """vor EBENEN.json EBENE KAM.json FOTOS LINIEN_AUTO.json FASSADE Z0 Z1 U0 U1 AUS.json [--rand 0.5] [--tiefe 1.5] [--bloecke 6]"""
    E = {e["id"]: e for e in json.load(open(sys.argv[2]))["ebenen"]}; e = E[sys.argv[3]]; K = json.load(open(sys.argv[4])); fotos = sys.argv[5]
    LA = json.load(open(sys.argv[6])); fid = sys.argv[7]; z0, z1, u0, u1 = (float(x) for x in sys.argv[8:12]); aus = sys.argv[12]
    rand = opt("--rand", 0.5, float); tiefe = opt("--tiefe", 1.5, float); nbl = opt("--bloecke", 6, int)
    d3 = np.r_[np.asarray(e["d"], float), 0.0]; n3 = np.r_[np.asarray(e["n"], float), 0.0]; zz = np.array([0, 0, 1.0])
    uc, zc = (u0 + u1) / 2, (z0 + z1) / 2; box_c = welt(e, uc, zc); box_h = [(u1 - u0) / 2 + rand, (z1 - z0) / 2 + rand, tiefe]
    gitter = np.array([welt(e, u, z) for u in np.linspace(u0, u1, 7) for z in np.linspace(z0, z1, 3)])
    seite = opt("--seite", 0.26, float)                                                                     # nur Kameras VOR der Wand (n zeigt nach aussen, wie Sweep --nb_seite)
    vor = lambda n: float((np.array(K[n]["C"]) - box_c) @ n3 / np.linalg.norm(np.array(K[n]["C"]) - box_c)) >= seite
    namen = [n for n in sorted(K) if os.path.exists(os.path.join(fotos, n)) and vor(n) and sieht(K, n, gitter) >= 0.6]
    C = np.array([K[n]["C"] for n in namen]); v = C - box_c; az = np.degrees(np.arctan2(v @ d3, v @ n3))   # Blickwinkel in der Wand (0 = frontal)
    reihe = np.argsort(az); bl = np.array_split(reihe, nbl); B = set()
    for j in range(1, nbl, 3): B |= {namen[i] for i in bl[j]}                                              # Bloecke 1, 4: zusammenhaengende Blickwinkel
    A = [n for n in namen if n not in B]
    blick = lambda n: (box_c - np.array(K[n]["C"])) / np.linalg.norm(box_c - np.array(K[n]["C"]))
    BA = np.array([blick(n) for n in A]); Bn = []
    for n in sorted(B):
        if np.degrees(np.arccos(np.clip((BA @ blick(n)).max(), -1, 1))) >= 3.0: Bn.append(n)         # Serienbild-Schutz
    rng = np.random.default_rng(0); Ap = list(rng.permutation(A)); A1, A2 = sorted(Ap[0::2]), sorted(Ap[1::2])
    ref = []
    for k in LA["fassaden"][fid]["kanten"]:
        if z0 <= k["z"] <= z1 and min(u1, k["u1"]) - max(u0, k["u0"]) > 0.3:
            w = k.get("ausladung") or 0.0; a, b = max(u0, k["u0"]), min(u1, k["u1"])
            ref.append(dict(quelle="linien_auto", z=k["z"], u0=a, u1=b, ausladung=k.get("ausladung"), richtung="waagerecht",
                            P=[welt(e, a, k["z"], w).tolist(), welt(e, b, k["z"], w).tolist()]))
    json.dump(dict(ebene=e["id"], fassade=fid, zone=[u0, u1, z0, z1], kameras={n: K[n] for n in namen}, fotos_dir=os.path.realpath(fotos),
                   A=sorted(A), B=Bn, A1=A1, A2=A2, box_c=box_c.tolist(), box_ax=[d3.tolist(), zz.tolist(), n3.tolist()], box_h=box_h, ref=ref,
                   azimut={n: round(float(x), 1) for n, x in zip(namen, az)}), open(aus, "w"), indent=1)
    print("Zone", e["id"], "Fotos", len(namen), "A", len(A), "B", len(Bn), "(B gestrichen %d)" % (len(B) - len(Bn)), "Referenzkanten", len(ref))


# ------------------------------------------------------------------ Bewertung am Holdout-Foto (M1, M2, M3, Zufallsbasis)
def proj(k, P):
    R = np.array(k["Rn"]); t = np.array(k["tn"]); X = P @ R.T + t; z = X[:, 2]; x = X[:, 0] / np.maximum(z, 1e-6); y = X[:, 1] / np.maximum(z, 1e-6)
    k1 = k["params"][3] if len(k["params"]) > 3 else 0.0; f = 1 + k1 * (x * x + y * y)
    return np.c_[k["f"] * x * f + k["cx"], k["f"] * y * f + k["cy"]], z


_KARTE = {}
def karte(pfad, s):
    import cv2
    if pfad in _KARTE: return _KARTE[pfad]
    g = cv2.imread(pfad, 0); g = cv2.resize(g, None, fx=s, fy=s, interpolation=cv2.INTER_AREA); g = cv2.GaussianBlur(g, (3, 3), 0)
    m = np.zeros(g.shape, bool)
    for lo, hi in ((40, 100), (60, 150), (90, 220)): m |= cv2.Canny(g, lo, hi) > 0                                  # mehrstufig
    gx = cv2.Sobel(g, cv2.CV_32F, 1, 0); gy = cv2.Sobel(g, cv2.CV_32F, 0, 1); ang = np.arctan2(gy, gx)
    _KARTE[pfad] = (m, ang); return m, ang


def linie_score(m, ang, p, q, tol=2, wtol=10.0, n=60):
    """Anteil der Stuetzstellen p->q mit Canny-Pixel <= tol px, dessen Gradient <= wtol Grad zur Liniennormalen steht."""
    H, W = m.shape; dvec = q - p; L = np.linalg.norm(dvec)
    if L < 8: return None
    nrm = np.arctan2(dvec[0], -dvec[1]); ts = np.linspace(0.05, 0.95, n); pts = p[None] + ts[:, None] * dvec[None]; hit = 0; gueltig = 0
    for x, y in pts:
        xi, yi = int(round(x)), int(round(y))
        if not (tol <= xi < W - tol and tol <= yi < H - tol): continue
        gueltig += 1; mm = m[yi - tol:yi + tol + 1, xi - tol:xi + tol + 1]
        if not mm.any(): continue
        da = np.abs(((ang[yi - tol:yi + tol + 1, xi - tol:xi + tol + 1] - nrm + np.pi / 2) % np.pi) - np.pi / 2)
        if (mm & (da <= np.radians(wtol))).any(): hit += 1
    return hit / gueltig if gueltig >= n // 2 else None


def foto_beleg(zone, P, langseite=1600):
    """Je 3D-Segment: Zahl der Holdout-Fotos mit (Score - Zufallsbasis) >= 0,3, dazu mittlerer Score/Basis."""
    K = zone["kameras"]; erg = []
    for seg in P:
        seg = np.asarray(seg, float); beleg = 0; sc = []; ba = []
        for n in zone["B"]:
            k = K[n]; uv, z = proj(k, seg)
            if (z < 0.5).any(): continue
            s = langseite / max(k["W"], k["H"]); uv = uv * s; m, ang = karte(os.path.join(zone["fotos_dir"], n), s)
            H, W = m.shape
            if not all(0 <= a < W and 0 <= b < H for a, b in uv): continue
            r = linie_score(m, ang, uv[0], uv[1])
            if r is None: continue
            dv = uv[1] - uv[0]; nv = np.array([-dv[1], dv[0]]) / np.linalg.norm(dv); mit = uv.mean(0); basis = []
            for off in (-20, -10, -5, 5, 10, 20): b_ = linie_score(m, ang, uv[0] + off * nv, uv[1] + off * nv); basis.append(b_)
            for w in (-3, 3):
                c, s_ = np.cos(np.radians(w)), np.sin(np.radians(w)); Rm = np.array([[c, -s_], [s_, c]])
                basis.append(linie_score(m, ang, mit + Rm @ (uv[0] - mit), mit + Rm @ (uv[1] - mit)))
            basis = [x for x in basis if x is not None]; b0 = float(np.mean(basis)) if basis else 1.0
            sc.append(r); ba.append(b0); beleg += (r - b0) >= 0.3
        erg.append(dict(fotos=len(sc), beleg=int(beleg), score=round(float(np.mean(sc)), 3) if sc else None, basis=round(float(np.mean(ba)), 3) if ba else None))
    return erg


def abstand_gerade(X, a, b):
    d = (b - a) / np.linalg.norm(b - a); v = X - a; return np.linalg.norm(v - np.outer(v @ d, d), axis=1), v @ d


def abdeckung(ref, segs, ok, tol=0.05, zelle=0.1):
    """Belegte Laenge (m) jeder Referenzkante: Zellen entlang der Kante, die ein belegtes Segment mit beiden Endpunkten <= tol abdeckt."""
    a, b = np.asarray(ref[0], float), np.asarray(ref[1], float); L = np.linalg.norm(b - a); nz = max(1, int(L / zelle)); bel = np.zeros(nz, bool)
    for s, g in zip(segs, ok):
        if not g: continue
        dist, t = abstand_gerade(np.asarray(s, float), a, b)
        if dist.max() <= tol:
            i0, i1 = sorted(np.clip((t / L * nz).astype(int), 0, nz - 1)); bel[i0:i1 + 1] = True
    return float(bel.sum() * L / nz), float(L)


def abdeckung_punkte(ref, Pp, tol=0.05, zelle=0.1, minp=2):
    a, b = np.asarray(ref[0], float), np.asarray(ref[1], float); L = np.linalg.norm(b - a); nz = max(1, int(L / zelle))
    dist, t = abstand_gerade(Pp, a, b); sel = (dist <= tol) & (t >= 0) & (t <= L); idx = np.clip((t[sel] / L * nz).astype(int), 0, nz - 1)
    cnt = np.bincount(idx, minlength=nz); return float((cnt >= minp).sum() * L / nz), float(L)


def bewerten():
    """bewerten ZONE.json LAUF_DIR [--sweepA SWEEP_A.npz] [--verschieben dz dw] [--aus J]"""
    zone = json.load(open(sys.argv[2])); lauf = Path(sys.argv[3]); L = np.load(lauf / "linien.npy") if (lauf / "linien.npy").exists() else np.zeros((0, 2, 3))
    spur = np.load(lauf / "linien_spur.npy") if (lauf / "linien_spur.npy").exists() else np.zeros(len(L))
    if "--verschieben" in sys.argv:
        i = sys.argv.index("--verschieben"); dz, dw = float(sys.argv[i + 1]), float(sys.argv[i + 2]); ax = np.array(zone["box_ax"])
        L = L + dz * ax[1] + dw * ax[2]
    ax = np.array(zone["box_ax"]); c = np.array(zone["box_c"]); h = np.array(zone["box_h"])
    loc = lambda X: np.abs((X - c) @ ax.T)
    innen = np.array([(loc(s) <= h).all() for s in L], bool) if len(L) else np.zeros(0, bool)
    saum = np.array([(loc(s) <= h + 0.5).all() and not i for s, i in zip(L, innen)], bool) if len(L) else np.zeros(0, bool)
    Lz = L[innen]; fb = foto_beleg(zone, Lz); ok = [f["beleg"] >= 3 for f in fb]
    fb_saum = foto_beleg(zone, L[saum]); ref = zone["ref"]; fr = foto_beleg(zone, [r["P"] for r in ref])
    SA = np.load(opt("--sweepA", ""))["P"] if "--sweepA" in sys.argv else None
    zeilen = []; KL = KS = KREF = 0.0
    for r, f in zip(ref, fr):
        lb, lg = abdeckung(r["P"], Lz, ok); KL += lb; KREF += lg
        sb = abdeckung_punkte(r["P"], SA)[0] if SA is not None and f["beleg"] >= 3 else 0.0; KS += sb
        zeilen.append(dict(z=r["z"], u0=r["u0"], u1=r["u1"], laenge=round(lg, 2), limap_m=round(lb, 2), sweepA_m=round(sb, 2), foto_ref=f))
    extra = []
    for s, f, g in zip(Lz, fb, ok):
        if not g: continue
        nah_ref = any(abstand_gerade(s, np.asarray(r["P"][0]), np.asarray(r["P"][1]))[0].max() <= 0.05 for r in ref)
        nah_sw = False
        if SA is not None:
            pts = np.linspace(s[0], s[1], 10); dd = np.min(np.linalg.norm(SA[None, :, :] - pts[:, None, :], axis=2), axis=0) if len(SA) < 200000 else None
            nah_sw = dd is not None and (dd <= 0.05).sum() >= 10
        if not nah_ref and not nah_sw:
            uz = (s - c) @ ax.T; extra.append(dict(P=s.round(3).tolist(), laenge=round(float(np.linalg.norm(s[1] - s[0])), 2),
                                                    u=uz[:, 0].round(2).tolist(), z=(uz[:, 1] + c[2]).round(2).tolist(), w=uz[:, 2].round(3).tolist(), beleg=f["beleg"]))
    erg = dict(linien=int(len(L)), in_zone=int(innen.sum()), belegt=int(sum(ok)), saum_belegt=int(sum(f["beleg"] >= 3 for f in fb_saum)),
               K_L=round(KL, 2), K_S=round(KS, 2) if SA is not None else None, K_ref=round(KREF, 2), M3_anzahl=len(extra), M3_laenge=round(sum(x["laenge"] for x in extra), 2),
               score_mittel=round(float(np.mean([f["score"] for f in fb if f["score"] is not None])), 3) if fb else None,
               basis_mittel=round(float(np.mean([f["basis"] for f in fb if f["basis"] is not None])), 3) if fb else None,
               referenz=zeilen, zusatz=extra, B=len(zone["B"]))
    json.dump(erg, open(opt("--aus", str(lauf / "bewertung.json")), "w"), indent=1)
    print(json.dumps({k: v for k, v in erg.items() if k not in ("referenz", "zusatz")}))


def bild():
    """bild ZONE.json LAUF_DIR BILD.jpg [--foto NAME]: Holdout-Foto, LIMAP-Linien gruen (belegt dick), Referenz-/Sweep-Kanten rot."""
    import cv2
    zone = json.load(open(sys.argv[2])); lauf = Path(sys.argv[3]); L = np.load(lauf / "linien.npy"); K = zone["kameras"]
    n = opt("--foto", None) or max(zone["B"], key=lambda x: -abs(zone["azimut"][x])); k = K[n]; s = 1600 / max(k["W"], k["H"])
    g = cv2.imread(os.path.join(zone["fotos_dir"], n)); g = cv2.resize(g, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    for seg, col, w in [(r["P"], (0, 0, 255), 2) for r in zone["ref"]] + [(x, (0, 220, 0), 1) for x in L]:
        uv, z = proj(k, np.asarray(seg, float))
        if (z > 0.5).all(): cv2.line(g, tuple(int(v) for v in uv[0] * s), tuple(int(v) for v in uv[1] * s), col, w, cv2.LINE_AA)
    bw = json.load(open(lauf / "bewertung.json")) if (lauf / "bewertung.json").exists() else {}
    txt = "%s | LIMAP gruen %d (belegt %d) | Referenz rot | K_L %.1f m K_S %s m von %.1f m | M3 %d" % (n[:40], len(L), bw.get("belegt", -1), bw.get("K_L", 0), bw.get("K_S"), bw.get("K_ref", 0), bw.get("M3_anzahl", -1))
    cv2.rectangle(g, (0, 0), (g.shape[1], 30), (0, 0, 0), -1); cv2.putText(g, txt, (8, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)
    cv2.imwrite(sys.argv[4], g, [cv2.IMWRITE_JPEG_QUALITY, 85]); print("Bild", sys.argv[4], n)


if __name__ == "__main__":
    {"laufen": laufen, "vor": vorbereiten, "bewerten": bewerten, "bild": bild}[sys.argv[1]]()
