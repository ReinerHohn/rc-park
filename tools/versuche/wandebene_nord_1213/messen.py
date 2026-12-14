"""Wandebene Nordwand (G1, 14.12.2026): Kandidaten aus dem Modell-STL -> Fotowahl mit Verdeckung -> ecken_peilung.peilen -> Restfehler in m (tor_meter).
Nur Messung, keine Aenderung an Kette/Finder. Aufruf: /media/oem/scan/venv-seg/bin/python -I tools/versuche/wandebene_nord_1213/messen.py <ausordner> [wand|dach|echt|alle]
Regel: Doku/projekt/pipeline/wandebene_nord_1213/regel_nord.md. rc 0."""
import sys, os, json, numpy as np, trimesh, collections
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(H, "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import fotokanten_tor as FK, ecken_peilung as EP, tor_meter as TM
KK = "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261213_003812/repo"
STL = KK + "/modelle/stl/schwabentor-1122_1-87.stl"; OBJ = KK + "/modelle/schwabentor-1122/objekt.json"
ZUF = os.path.join(H, "stellen_zufall.json")           # Kopie aus origin/ecken-zufall-1213 (nur Positionen)
box = lambda P: (P[:, 0] > -0.5) & (P[:, 0] < 5.5) & (P[:, 2] > 8.5) & (P[:, 2] < 16.5) & (P[:, 1] > 20.6) & (P[:, 1] < 22.2)


def modell():
    m_ = FK.stl_laden(STL, 87 / 1000.0); m = trimesh.Trimesh(m_.vertices, m_.faces, process=True); m.merge_vertices(); return m


def wand_kandidaten(m):
    V = m.vertices; ang = m.face_adjacency_angles; adj = m.face_adjacency_edges
    E = np.unique(np.sort(adj[ang > np.radians(60)], axis=1), axis=0); E = E[box(V[E].mean(1))]
    dd = collections.defaultdict(list)
    for a, b in E:
        dd[a].append(b); dd[b].append(a)
    pts = []
    for v, l in dd.items():
        if V[v][1] < 21.30 or not box(V[v:v + 1])[0]: continue
        dirs = np.array([(V[b] - V[v]) / np.linalg.norm(V[b] - V[v]) for b in l if np.linalg.norm(V[b] - V[v]) > 0.1])
        if len(dirs) >= 2 and np.linalg.matrix_rank(dirs, tol=0.3) >= 2: pts.append(V[v])
    out = []                                                  # Cluster 0,3 m (Fenster-Rand-Ecken liegen 0,15-0,3 m auseinander; r 0,5 m)
    for p in sorted(pts, key=lambda q: (q[0], q[2])):
        if all(np.linalg.norm(p[[0, 2]] - q[[0, 2]]) > 0.3 for q in out): out.append(p)
    return [dict(id=f"wand{i:02d}", art="wand", zentrum=[round(float(q[0]), 3), round(float(q[1]), 3), round(float(q[2]), 3)], rh=0.5, rv=0.5) for i, q in enumerate(out)]


def stellen(was, m):
    Z = json.load(open(ZUF))["stellen"]; S = []
    if was in ("wand", "alle"): S += wand_kandidaten(m)
    if was in ("echt", "alle"): S += [dict(id=s["id"], art="traufe", zentrum=s["zentrum"], rh=0.5, rv=0.5) for s in Z if s["id"] in ("echt_B", "echt_L", "echt_R")]
    if was in ("dach", "alle"): S += [dict(id=s["id"], art="dach", zentrum=s["zentrum"], rh=0.5, rv=0.5) for s in Z if s["id"].startswith("null_dach") and s["id"] <= "null_dach05"]
    if was == "dach2": S += dach2(m)
    return S


def dach2(m, n=6, seed=1213):
    """Ersatz-Nullprobe: 6 zufaellige Dachpunkte (n_z >= 0,3) in z 9..25 und x -6..6 (von unten sichtbarer Bereich), flaechengewichtet, Seed 1213, >= 0,6 m von Diederkanten (grob: Dreiecksschwerpunkte, nicht Kantenpunkte)."""
    rng = np.random.default_rng(seed); c = m.triangles_center; ok = (m.face_normals[:, 2] >= 0.3) & (c[:, 2] > 9) & (c[:, 2] < 25) & (np.abs(c[:, 0]) < 6) & (c[:, 1] > 9)
    idx = np.nonzero(ok)[0]; w = m.area_faces[idx] / m.area_faces[idx].sum(); ch = rng.choice(idx, n, replace=False, p=w)
    return [dict(id=f"dach2_{i}", art="dach", zentrum=[round(float(v), 3) for v in c[j]], rh=0.5, rv=0.5) for i, j in enumerate(ch)]


def messen(s, m, fd):
    X = np.array(s["zentrum"], float); N = EP.flaechennormale(m, X); od = os.path.dirname(OBJ); log = []
    fo = EP.fotos_laden(od, fd, X, s["rh"], 40, None, log=lambda *a: log.append(" ".join(str(x) for x in a)), radius_z=s["rv"], verdeckung=True, modell=m, normale=N)
    r = dict(id=s["id"], art=s["art"], zentrum=s["zentrum"], n_gewaehlt=len(fo), log=log[-2:])
    if len(fo) < 3: r.update(gueltig=False, grund="weniger als 3 frei sehende Fotos gewaehlt"); return r
    o = EP.peilen(fo, X, s["rh"], radius_z=s["rv"]); r.update({k: o.get(k) for k in ("gueltig", "grund", "punkt", "n_fotos", "spreizung_grad", "fehler_px_median", "fehler_px_max", "zweitbeste", "zufall")})
    if o["punkt"] and o["fotos"]:
        Ks = {f["name"]: f["K"] for f in fo}; use = [(Ks[f["foto"]], f["reproj_px"]) for f in o["fotos"] if f["foto"] in Ks]
        mm, dd, lst = TM.meter_median([u[0] for u in use], o["punkt"], [u[1] for u in use]); r.update(fehler_m_median=round(mm, 3), abstand_kamera_m=round(dd, 1), fehler_m_max=round(max(lst), 3))
    return r


def main():
    aus = sys.argv[1]; was = sys.argv[2] if len(sys.argv) > 2 else "alle"; os.makedirs(aus, exist_ok=True)
    m = modell(); obj = json.load(open(OBJ)); fd = os.path.join(KK, obj["fotos_dir"]) if not os.path.isabs(obj["fotos_dir"]) else obj["fotos_dir"]
    if not os.path.isdir(fd): fd = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(OBJ))), obj["fotos_dir"])
    S = stellen(was, m); json.dump(S, open(os.path.join(aus, f"stellen_{was}.json"), "w"), indent=1); print("Fotoordner", fd, os.path.isdir(fd), "Stellen", len(S), flush=True)
    f = open(os.path.join(aus, f"messung_{was}.jsonl"), "w")
    for s in S:
        r = messen(s, m, fd); f.write(json.dumps(r, ensure_ascii=False) + "\n"); f.flush()
        print(r["id"], r["art"], "gueltig" if r.get("gueltig") else "-", r.get("n_fotos"), r.get("spreizung_grad"), r.get("fehler_m_median"), (r.get("grund") or "")[:70], flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
