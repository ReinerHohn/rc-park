#!/usr/bin/env python3
"""profilplot.py - Tuermchenhaube r(z): STL-Schnitte (V3 ausgerichtet, Stand 032940, Teilbau neu) um die Tuermchenachse (STL in mm 1:87 -> m) + Profilpunkte aus den Fotos
(drehprofil_punkte.punkte_haube, Block haube_punkte.profil_punkte, Fotozahl je Punkt) - Pruefbild fuer den Bericht, kein Kettenwerkzeug (29.11.2026).
STL-Schnitt: groesster Radius je Hoehe der Teile innerhalb r_max um die Achse, nur auf der FREIEN Seite (Sektor weg von der Turmwand, --sektor Grad +-60).
Aufruf: venv-seg python -I profilplot.py --achse x,y --sektor 200 --stl v3=A.stl --stl alt=B.stl --stl neu=C.stl --punkte haube_punkte.json --aus bild.png"""
import sys, json, argparse, numpy as np


def schnitt_r(mesh, A, z, sek, r_max=2.6):
    s = mesh.section(plane_origin=[A[0], A[1], z], plane_normal=[0, 0, 1])
    if s is None: return np.nan
    v = s.vertices[:, :2] - A; r = np.hypot(v[:, 0], v[:, 1]); w = np.degrees(np.arctan2(v[:, 1], v[:, 0]))
    d = np.abs((w - sek + 180) % 360 - 180); m = (r < r_max) & (d <= 60)
    return float(r[m].max()) if m.any() else np.nan


def main(argv=None):
    import trimesh, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    ap = argparse.ArgumentParser(); ap.add_argument("--achse", required=True); ap.add_argument("--sektor", type=float, default=180.0)
    ap.add_argument("--stl", action="append", default=[]); ap.add_argument("--punkte"); ap.add_argument("--z0", type=float, default=10.5); ap.add_argument("--z1", type=float, default=16.0)
    ap.add_argument("--aus", required=True); a = ap.parse_args(argv)
    A = np.array([float(t) for t in a.achse.split(",")]); zs = np.arange(a.z0, a.z1, 0.05); fig, ax = plt.subplots(figsize=(6, 8)); out = {}
    for e, c in zip(a.stl, ("tab:green", "tab:red", "tab:blue", "tab:purple")):
        nm, p = e.split("=", 1); M = trimesh.load(p, force="mesh"); M.apply_scale(87 / 1000.0); R = np.array([schnitt_r(M, A, z, a.sektor) for z in zs])
        ax.plot(R, zs, color=c, label=nm); out[nm] = dict(z=zs.round(3).tolist(), r=np.round(R, 3).tolist())
    if a.punkte:
        J = json.load(open(a.punkte)); J = J.get("haube_punkte", J)
        for q in J.get("profil_punkte") or []:
            ax.errorbar(q["r"], q["z"], xerr=1.4826 * q.get("mad", 0), fmt="ko", ms=3); ax.annotate(str(q["n"]), (q["r"], q["z"]), fontsize=6, xytext=(3, 0), textcoords="offset points")
        for q in J.get("aufsatz") or []:
            if q.get("art") == "kugel": ax.errorbar(q["r"], q["z"], fmt="k*", ms=8); ax.annotate(f"Kugel {q['n']} Fotos", (q["r"], q["z"]), fontsize=7, xytext=(4, 0), textcoords="offset points")
    ax.set_xlabel("r [m] (freie Seite)"); ax.set_ylabel("z [m]"); ax.set_xlim(0, 2.6); ax.grid(alpha=.3); ax.legend()
    ax.set_title("Tuermchenhaube Schwabentor-1122 r(z)\nschwarz = Profilpunkte aus Fotos (Zahl = Fotos, Balken 1,48 MAD)", fontsize=9)
    fig.tight_layout(); fig.savefig(a.aus, dpi=110); json.dump(out, open(a.aus.rsplit(".", 1)[0] + ".json", "w"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
