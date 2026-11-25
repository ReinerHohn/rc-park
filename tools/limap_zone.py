#!/usr/bin/env python3
"""limap_zone.py - MESSVERSUCH LIMAP je Bauteilzone (25.11.2026, Messplan Doku/projekt/kanten-messen/limap_messplan.md). NUR MESSUNG, kein Einbau.
3D-Linien einer Zone NUR aus Fotos + SfM-Posen/Intrinsik (kam_wand.json/kam_plus.json im Modellrahmen) per LIMAP-Linientriangulation
(exhaustive Linienpaare, keine Deskriptoren, keine Punkte, keine Gruppen/Fluchtpunkte, kein BA). KEINE Wolke, keine Tiefenkarten, kein sweep.npz,
kein ebene.stl als Eingabe. Nachbarn nur aus Kamerageometrie; Bereichskasten = Lage-Veto.
Synonyme: Linien-SfM, 3D-Linien, Line3D, LIMAP, DeepLSD, Linientriangulation, Kanten-Gegenprobe.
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


def modell_schreiben(K, namen, ziel_dir, kontrolle, seed):
    import pycolmap
    rng = np.random.default_rng(seed); rec = pycolmap.Reconstruction()
    posen = [(np.array(K[n]["Rn"], float), np.array(K[n]["tn"], float)) for n in namen]
    if kontrolle == "perm":                      # N1: Posen unter den Bildern vertauschen (Bilder bleiben)
        p = rng.permutation(len(namen)); posen = [posen[j] for j in p]
    for i, n in enumerate(namen):
        k = K[n]; R, t = posen[i]
        if kontrolle == "stoer":                 # N2: je Pose 0,3 m / 1 Grad zufaellig (Zentrum verschoben, Blick gedreht)
            from scipy.spatial.transform import Rotation as Ro
            dR = Ro.from_rotvec(rng.normal(size=3) / np.sqrt(3) * np.radians(1.0)).as_matrix()
            C = -R.T @ t; C = C + rng.normal(size=3) / np.sqrt(3) * 0.3; R = dR @ R; t = -R @ C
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
        def detect(self, camview):
            g = cv2.imread(camview.image_name(), 0)
            if g is None: g = (camview.read_image(set_gray=True)).astype(np.uint8)
            d = cv2.createLineSegmentDetector(cv2.LSD_REFINE_STD); L = d.detect(g)[0]
            if L is None: return np.zeros((0, 5))
            L = L.reshape(-1, 4); s = np.linalg.norm(L[:, 2:] - L[:, :2], axis=1)
            return np.hstack([L, s[:, None]])
    alt = RD.get_detector
    def neu(method, loptions):
        return CvLSD(loptions) if method == "cvlsd" else alt(method, loptions)
    RD.get_detector = neu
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
    modell_schreiben(K, namen, out / "modell", kontrolle, seed)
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
    final = AST(o, img_dir, out / "modell", out / "limap", neighbors=neighbors, ranges=ranges)
    L, spur = linien_lesen(final, out / "limap")
    np.save(out / "linien.npy", L); np.save(out / "linien_spur.npy", spur)
    json.dump(dict(detektor=det, teil=teil, kontrolle=kontrolle, seed=seed, fotos=len(namen), linien=int(len(L)), spur_ge4=int((spur >= 4).sum()),
                   sekunden=round(time.time() - t0, 1), ram_mb=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024), kasten=[kf, kv],
                   ranges=[r.tolist() for r in ranges]), open(out / "lauf.json", "w"), indent=1)
    print("FERTIG", len(L), "Linien", "%.0fs" % (time.time() - t0))


def linien_lesen(final_dir, arbeit):
    """3D-Linien + Spurlaenge aus dem LIMAP-Endmodell (API in Phase 2 ermittelt)."""
    from limap.scene import HolisticReconstruction
    hr = HolisticReconstruction.read(str(final_dir)) if hasattr(HolisticReconstruction, "read") else None
    raise NotImplementedError("linien_lesen: API pruefen (%s)" % type(hr))


if __name__ == "__main__":
    {"laufen": laufen}[sys.argv[1]]()
