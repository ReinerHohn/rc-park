"""Messung ecken-richtung-1213: dieselben 33 Stellen wie ecken_zufall_1213 (stellen.json dort), Richtungs-Konsistenz + Verdeckungsprobe als Merkmale.
Schwelle RICHT_MIN_FOTOS wird fuer die Messung auf 0 gesetzt (alter Pfad = gueltig), die neue Gueltigkeit wertet auswerten.py aus den Rohmassen.
Aufruf: <venv-seg>/python -I tools/versuche/ecken_richtung_1213/messen.py <aus.jsonl> [--nur ID,ID] [--tol GRAD]"""
import sys, os, json, time, argparse
import numpy as np
H_ = os.path.dirname(os.path.abspath(__file__)); T_ = os.path.dirname(os.path.dirname(H_)); sys.path.insert(0, T_); sys.path.insert(0, os.path.join(os.path.dirname(H_), "ecken_zufall_1213"))
import ecken_peilung as EP
import nullverteilung as NV
STELLEN = os.path.join(os.path.dirname(T_), "Doku/projekt/pipeline/ecken_zufall_1213/stellen.json")
ap = argparse.ArgumentParser(); ap.add_argument("aus"); ap.add_argument("--nur", default=None); ap.add_argument("--tol", type=float, default=None); a = ap.parse_args()
from trimesh.ray.ray_pyembree import RayMeshIntersector
S = json.load(open(STELLEN))["stellen"]; m = NV.mesh_laden(); ri = RayMeshIntersector(m); EP.RICHT_MIN_FOTOS = 0
if a.tol: EP.RICHT_TOL_GRAD = a.tol
obj = json.load(open(NV.OBJ)); od = os.path.dirname(NV.OBJ); fd = os.path.join(os.path.dirname(os.path.dirname(od)), obj["fotos_dir"])
D = json.load(open(NV.HYP)); D = D["daecher"][0] if "daecher" in D else D; sp_ = np.array(D["achse"] + [D["kegel"]["z_spitze"]], float)
fertig = {json.loads(l)["id"] for l in open(a.aus)} if os.path.exists(a.aus) else set()
for s in S:
    if s["id"] in fertig or (a.nur and s["id"] not in a.nur.split(",")): continue
    t0 = time.time(); fo = EP.fotos_laden(od, fd, s["zentrum"], s["rh"], 60, radius_z=s["rv"], log=lambda *x: None)
    rich = (lambda P: (sp_ - P) / np.linalg.norm(sp_ - P)) if s["id"] == "echt_B" else None
    o = EP.peilen(fo, s["zentrum"], s["rh"], radius_z=s["rv"], richtung=rich, modell=ri)
    zf = o.get("zufall") or {}; r = dict(id=s["id"], art=s["art"], haelfte=s.get("haelfte"), alt_gueltig=o["gueltig"], grund=o["grund"], punkt=o["punkt"], n_fotos=o["n_fotos"],
        fehler_med=o["fehler_px_median"], fehler_max=o["fehler_px_max"], zufall_z=zf.get("z"), n_frei=o.get("n_frei"), richtung=o.get("richtung"), richtung_frei=o.get("richtung_frei"), sek=round(time.time() - t0, 1))
    open(a.aus, "a").write(json.dumps(r, ensure_ascii=False) + "\n")
    rf = r["richtung_frei"] or {}; rr = r["richtung"] or {}
    print(f"{r['id']:14s} altG={'G' if r['alt_gueltig'] else '-'} n={r['n_fotos']:2d} frei={r['n_frei']} beide(alle/frei)={rr.get('n_beide')}/{rf.get('n_beide')} d1/d2={rr.get('n_d1')}/{rr.get('n_d2')} rms={rr.get('rms_grad')} {r['sek']}s", flush=True)
