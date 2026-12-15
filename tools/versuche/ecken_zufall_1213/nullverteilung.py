"""Nullverteilung der Ecken-Peilung (13.12.2026, Plan F, Zweig ecken-zufall-1213): misst tools/ecken_peilung.py an Stellen OHNE Ecke (Zufallsstichprobe
auf der Modelloberflaeche, fester Seed) und an echten Ecken; je Stelle Merkmale fuer eine Entscheidungsgroesse gegen Zufallsecken.

STICHPROBENREGEL (vor der Messung festgelegt, nicht nach Sicht der Fotos):
  Modell = STL der Kurzkette 20261213_003812 (Weltrahmen, zentrierung 'achse'), Dreiecke nach Flaeche gewichtet, Seed SEED.
  Schicht 'wand': |n_z| < 0,3 (lotrechte Wand), Schicht 'dach': n_z >= 0,3. Je Schicht N_WAND bzw. N_DACH Punkte, z >= Z_MIN.
  Ausschluss: Abstand zur naechsten Modell-Kante (Diederwinkel >= KANTE_GRAD) < KANTE_ABSTAND (Fenster 0,6 m + Rand) und < ECKE_ABSTAND zu einer echten Ecke.
  Haelfte: Ziehungsreihenfolge je Schicht abwechselnd A (Herleitung der Schwelle) / B (Holdout, nur Tor T1). Die alte rote Stelle (2,93/23,87/8,79) = Holdout extra.
  Echte Ecken: B/L/R per Fensterregel aus der Hypothese echt13, Schlitzfenster (Kugel 1,0 m wie Vorgaenger), plus N_MODELL_ECKEN Modell-Ecken:
  Eckpunkte, an denen >= 3 Modellkanten (Diederwinkel >= KANTE_GRAD, Laenge >= ECK_KANTE_M) mit 3 linear unabhaengigen Richtungen zusammenlaufen, Seed SEED.
  Fenster Null/Modell-Ecke: Ellipsoid 0,6 / 0,5 (Fensterregel-Zahlen POLY_E_LAENGS / TRAUF_BAND).

Aufruf: <venv-seg>/python -I tools/versuche/ecken_zufall_1213/nullverteilung.py stellen|messen <aus-ordner> [--nur ID,ID]
"""
import sys, os, json, math, time, argparse
import numpy as np, cv2
H_ = os.path.dirname(os.path.abspath(__file__)); T_ = os.path.dirname(os.path.dirname(H_)); sys.path.insert(0, T_)
import ecken_peilung as EP

KURZ = "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261213_003812/" + "repo"
OBJ = KURZ + "/modelle/schwabentor-1122/objekt.json"; STL = KURZ + "/modelle/stl/schwabentor-1122_1-87.stl"
HYP = "/media/oem/rcdaten/tmp/anschlussdach_1213/echt13/anschlussdach.json"
SEED = 1213; N_WAND = 18; N_DACH = 8; Z_MIN = 1.5; KANTE_GRAD = 30.0; KANTE_ABSTAND = 1.0; ECKE_ABSTAND = 1.5; ECK_KANTE_M = 0.8; N_MODELL_ECKEN = 2
RH, RV = 0.6, 0.5


def mesh_laden():
    import fotokanten_tor as FK, trimesh
    m = FK.stl_laden(STL, 87 / 1000.0); m = trimesh.Trimesh(m.vertices, m.faces, process=True); m.merge_vertices(); return m


def kanten(m):
    """Modellkanten mit Diederwinkel >= KANTE_GRAD -> (Endpunkte (n,2,3), Laenge)."""
    ang = np.degrees(m.face_adjacency_angles); e = m.face_adjacency_edges[ang >= KANTE_GRAD]; P = m.vertices[e]
    return e, P, np.linalg.norm(P[:, 1] - P[:, 0], axis=1)


def stellen(aus):
    from scipy.spatial import cKDTree
    m = mesh_laden(); e, P, L = kanten(m); rng = np.random.RandomState(SEED)
    # Kantenpunkte alle 0,1 m
    pts = [P[i, 0] + (P[i, 1] - P[i, 0]) * s for i in range(len(P)) for s in np.linspace(0, 1, max(2, int(L[i] / 0.1) + 1))]
    kb = cKDTree(np.array(pts))
    # echte Ecken
    D = json.load(open(HYP)); D = D["daecher"][0] if "daecher" in D else D; echt = []
    for k in ("B", "L", "R"):
        z, rh, rv = EP.fenster_aus_hypothese(D, k); echt.append(dict(id=f"echt_{k}", art="echt", quelle="Fensterregel Hypothese echt13", zentrum=list(map(float, z)), rh=float(rh), rv=float(rv)))
    echt.append(dict(id="echt_SCHLITZ", art="echt", quelle="Schaft-Modell (Vorgaenger ecken-peilung-1213)", zentrum=[3.44, 22.54, 10.7], rh=1.0, rv=1.0))
    # Modell-Ecken: Ecken mit >= 3 langen Modellkanten in 3 unabhaengigen Richtungen
    lang = L >= ECK_KANTE_M; inc = {}
    for i in np.nonzero(lang)[0]:
        for a in e[i]: inc.setdefault(int(a), []).append(i)
    kand = []
    for v, li in inc.items():
        if len(li) < 3: continue
        dirs = np.array([(P[i, 1] - P[i, 0]) / L[i] for i in li])
        if np.linalg.svd(dirs, compute_uv=False)[-1 if len(dirs) >= 3 else 0] > 0.3 and m.vertices[v][2] >= 3.0: kand.append(v)
    kand = sorted(kand); bek = np.array([s["zentrum"] for s in echt])
    kand = [v for v in kand if np.min(np.linalg.norm(bek - m.vertices[v], axis=1)) > 2 * ECKE_ABSTAND]
    for j, v in enumerate(rng.permutation(kand)[:N_MODELL_ECKEN] if kand else []):
        echt.append(dict(id=f"echt_M{j}", art="echt", quelle=f"Modell-Ecke Vertex {int(v)} (>=3 Kanten >= {ECK_KANTE_M} m, {len(kand)} Kandidaten)", zentrum=np.round(m.vertices[v], 3).tolist(), rh=RH, rv=RV))
    bek = np.array([s["zentrum"] for s in echt])
    # Null-Stichprobe
    n = m.face_normals; A = m.area_faces; null = []
    for schicht, maske, N in (("wand", np.abs(n[:, 2]) < 0.3, N_WAND), ("dach", n[:, 2] >= 0.3, N_DACH)):
        w = np.where(maske, A, 0.0); w /= w.sum(); k = 0; versuche = 0
        while k < N and versuche < 20000:
            versuche += 1; f = rng.choice(len(w), p=w); r1, r2 = rng.rand(2)
            if r1 + r2 > 1: r1, r2 = 1 - r1, 1 - r2
            T = m.vertices[m.faces[f]]; X = T[0] + r1 * (T[1] - T[0]) + r2 * (T[2] - T[0])
            if X[2] < Z_MIN or kb.query(X)[0] < KANTE_ABSTAND or np.min(np.linalg.norm(bek - X, axis=1)) < ECKE_ABSTAND: continue
            null.append(dict(id=f"null_{schicht}{k:02d}", art="null", schicht=schicht, haelfte="A" if k % 2 == 0 else "B", zentrum=np.round(X, 3).tolist(), rh=RH, rv=RV,
                             normale=np.round(n[f], 3).tolist())); k += 1
        print(f"Schicht {schicht}: {k} Stellen aus {versuche} Ziehungen")
    null.append(dict(id="null_rot_alt", art="null", schicht="wand", haelfte="B", zentrum=[2.93, 23.87, 8.79], rh=RH, rv=RV, quelle="rote Stelle Vorgaenger (nur Holdout)"))
    out = dict(regel=__doc__.split("STICHPROBENREGEL")[1].split("Aufruf:")[0].strip(), seed=SEED, stl=STL, kanten=int(len(P)), modell_ecken_kandidaten=len(kand), stellen=echt + null)
    json.dump(out, open(os.path.join(aus, "stellen.json"), "w"), indent=1, ensure_ascii=False); print(f"{len(echt)} echte, {len(null)} Null-Stellen -> stellen.json")


def kantenpaar(gray, uv):
    """Anteil der Gradientenenergie im Ring 6..20 px (Bild <= 1600) um den Kandidaten, der auf die ZWEI staerksten Richtungen (+-10 Grad, >= 30 Grad auseinander) faellt."""
    h, w = gray.shape; s = min(1.0, EP.BILD_MAX / max(h, w)); x0, y0 = uv[0] * s, uv[1] * s; R = 20
    xa, ya = int(x0) - R - 2, int(y0) - R - 2
    if xa < 0 or ya < 0 or xa + 2 * R + 5 >= w * s or ya + 2 * R + 5 >= h * s: return None
    big = cv2.resize(gray, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else gray
    g = cv2.GaussianBlur(big[ya:ya + 2 * R + 5, xa:xa + 2 * R + 5].astype(np.float32), (0, 0), 1.0)
    gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3); gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3); yy, xx = np.mgrid[0:g.shape[0], 0:g.shape[1]]
    rr = np.hypot(xx + xa - x0, yy + ya - y0); ring = (rr >= 6) & (rr <= R); E = (gx ** 2 + gy ** 2)[ring]
    if E.sum() <= 0: return None
    th = (np.degrees(np.arctan2(gy[ring], gx[ring])) % 180.0); hist = np.bincount((th // 5).astype(int) % 36, weights=E, minlength=36)
    sm = hist + np.roll(hist, 1) + np.roll(hist, -1) + np.roll(hist, 2) + np.roll(hist, -2)   # +-10 Grad
    i1 = int(np.argmax(sm)); d = np.minimum(np.abs(np.arange(36) - i1), 36 - np.abs(np.arange(36) - i1)); sm2 = np.where(d >= 6, sm, -1); i2 = int(np.argmax(sm2))
    return float((sm[i1] + sm[i2]) / E.sum())                                                  # gleichverteilt ~0,28, zwei gerade Kanten ~1


def sicht(mesh_ri, fotos, X):
    """Fotos, deren Sehstrahl zum Punkt X nicht vorher das Modell trifft (Verdeckung, Rand 0,3 m)."""
    C = np.array([EP.strahl(f["K"], f["K"]["cx"], f["K"]["cy"])[0] for f in fotos]); d = X - C; L = np.linalg.norm(d, axis=1); d /= L[:, None]
    loc, ir, _ = mesh_ri.intersects_location(C, d, multiple_hits=False); frei = np.ones(len(C), bool)
    for p, i in zip(loc, ir):
        if np.linalg.norm(p - C[i]) < L[i] - 0.3: frei[i] = False
    return frei


def messen(aus, nur=None):
    from trimesh.ray.ray_pyembree import RayMeshIntersector
    S = json.load(open(os.path.join(aus, "stellen.json")))["stellen"]; m = mesh_laden(); ri = RayMeshIntersector(m)
    obj = json.load(open(OBJ)); od = os.path.dirname(OBJ); fd = os.path.join(os.path.dirname(os.path.dirname(od)), obj["fotos_dir"])
    D = json.load(open(HYP)); D = D["daecher"][0] if "daecher" in D else D; sp_ = np.array(D["achse"] + [D["kegel"]["z_spitze"]], float)
    pf = os.path.join(aus, "messung.jsonl"); fertig = set()
    if os.path.exists(pf): fertig = {json.loads(l)["id"] for l in open(pf)}
    for s in S:
        if s["id"] in fertig or (nur and s["id"] not in nur): continue
        t0 = time.time(); fo = EP.fotos_laden(od, fd, s["zentrum"], s["rh"], 60, radius_z=s["rv"], log=lambda *a: None)
        ri_ = (lambda P: (sp_ - P) / np.linalg.norm(sp_ - P)) if s["id"] == "echt_B" else None
        o = EP.peilen(fo, s["zentrum"], s["rh"], radius_z=s["rv"], richtung=ri_)
        X = np.array(o["punkt"] if o["punkt"] else s["zentrum"]); fr = sicht(ri, fo, X); fr0 = sicht(ri, fo, np.array(s["zentrum"]))
        name2i = {f["name"]: i for i, f in enumerate(fo)}; kp = []
        for q in o["fotos"]:
            v = kantenpaar(fo[name2i[q["foto"]]]["gray"], q["kandidat_px"]); kp.append(v) if v is not None else None
        tr = o["trichter"]; alt = o.get("alternativen") or []
        r = dict(id=s["id"], art=s["art"], haelfte=s.get("haelfte"), schicht=s.get("schicht"), gueltig=o["gueltig"], grund=o["grund"], punkt=o["punkt"],
                 n_fotos=o["n_fotos"], fotos_fenster=tr["mit_fenster"], fotos_kand=tr["mit_kandidaten"], sicht_frei=int(fr.sum()), sicht_frei_zentrum=int(fr0.sum()),
                 spreizung=o["spreizung_grad"], fehler_med=o["fehler_px_median"], fehler_max=o["fehler_px_max"],
                 zweit_n=(alt[0]["n"] if alt else 0), staerke_med=(float(np.median([q["staerke"] for q in o["fotos"]])) if o["fotos"] else None),
                 kantenpaar_med=(float(np.median(kp)) if kp else None), zust_sichtfrei=int(sum(1 for q in o["fotos"] if fr[name2i[q["foto"]]])), sek=round(time.time() - t0, 1))
        zf = o.get("zufall") or {}; r.update(zufall_erwartet=zf.get("erwartet"), zufall_z=zf.get("z"), zufall_ueberschuss=zf.get("ueberschuss"), log10_nfa=zf.get("log10_nfa"), n_saat=zf.get("n_saat"))
        r["a_zust_fenster"] = r["n_fotos"] / max(1, r["fotos_fenster"]); r["a_kand"] = r["fotos_kand"] / max(1, r["fotos_fenster"])
        r["a_zust_kand"] = r["n_fotos"] / max(1, r["fotos_kand"]); r["a_zust_sicht"] = r["zust_sichtfrei"] / max(1, r["sicht_frei"])
        open(pf, "a").write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"{s['id']:14s} {'G' if r['gueltig'] else '-'} n={r['n_fotos']:2d}/{r['fotos_kand']:2d}/{r['fotos_fenster']:2d} sicht={r['sicht_frei']:2d} sp={r['spreizung']:5.1f} "
              f"px={r['fehler_med']} kp={r['kantenpaar_med'] and round(r['kantenpaar_med'], 2)} {r['sek']} s  {r['grund'][:50]}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("modus", choices=["stellen", "messen"]); ap.add_argument("aus"); ap.add_argument("--nur", default=None); a = ap.parse_args()
    os.makedirs(a.aus, exist_ok=True)
    stellen(a.aus) if a.modus == "stellen" else messen(a.aus, a.nur.split(",") if a.nur else None)
