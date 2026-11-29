#!/usr/bin/env python3
"""profilplot.py - Laterne als Drehprofil r(z): STL-Schnitte mehrerer Staende (V3 ausgerichtet, Kette alt, Kette neu) + Profilpunkte aus den Fotos
(tools/drehprofil_punkte.py, Block laterne_foto.profil_punkte) mit Fotozahl und MAD je Punkt (29.11.2026, Laternen-Agent).
Kein Kettenwerkzeug - Pruefbild fuer den Bericht. V3 nur als STL (keine Handzahlen hier).
Aufruf: venv-seg python -I profilplot.py --achse x,y --stl v3=A.stl --stl alt=B.stl --stl neu=C.stl --punkte neu=lf.json [--z0 46 --z1 54] --aus bild.png
"""
import sys, json, argparse, numpy as np


def schnitt_r(mesh, A, z, r_max=2.2):
    """Groesster und flaechengleicher Radius des Querschnitts in Hoehe z um die Achse A (nur Teile innerhalb r_max)."""
    s = mesh.section(plane_origin=[A[0], A[1], z], plane_normal=[0, 0, 1])
    if s is None: return np.nan, np.nan
    r = np.hypot(s.vertices[:, 0] - A[0], s.vertices[:, 1] - A[1]); r = r[r < r_max]
    if not len(r): return np.nan, np.nan
    # flaechengleich: Schnittlinien als Polygonzug je Verbindung, Flaeche nach Gauss (nur geschlossene Linien innerhalb r_max)
    fl = 0.0
    for e in s.discrete:
        e = np.asarray(e)[:, :2] - np.asarray(A)
        if np.hypot(*e.mean(0)) < r_max and len(e) > 2: fl += abs(0.5 * np.sum(e[:, 0] * np.roll(e[:, 1], -1) - np.roll(e[:, 0], -1) * e[:, 1]))
    return float(r.max()), (np.sqrt(fl / np.pi) if fl > 0 else np.nan)


def main(argv=None):
    import trimesh, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
    ap = argparse.ArgumentParser(); ap.add_argument("--achse", required=True); ap.add_argument("--stl", action="append", default=[]); ap.add_argument("--punkte", action="append", default=[])
    ap.add_argument("--z0", type=float, default=46.0); ap.add_argument("--z1", type=float, default=54.0); ap.add_argument("--aus", required=True); ap.add_argument("--json"); ap.add_argument("--fk", type=float, default=0.087, help="STL-Einheit -> m (1:87 in mm = 0,087; wie konvergenz.teile_schreiben)")
    a = ap.parse_args(argv); A = [float(v) for v in a.achse.split(",")]; zs = np.arange(a.z0, a.z1, 0.05); out = {}
    fig, ax = plt.subplots(figsize=(8, 10)); farben = ["#1f77b4", "#d62728", "#2ca02c", "#9467bd", "#ff7f0e"]
    for i, e in enumerate(a.stl):
        nm, p = e.split("=", 1); m = trimesh.load(p); m.apply_scale(a.fk); R = np.array([schnitt_r(m, A, z) for z in zs])
        out[nm] = dict(z=zs.round(3).tolist(), r_max=np.round(R[:, 0], 3).tolist(), r_flaeche=np.round(R[:, 1], 3).tolist())
        ax.plot(R[:, 0], zs, "-", color=farben[i % 5], lw=1.6, label=f"{nm}: STL groesster Radius")
        ax.plot(R[:, 1], zs, ":", color=farben[i % 5], lw=1.0, label=f"{nm}: STL flaechengleich")
    for e in a.punkte:
        nm, p = e.split("=", 1); J = json.load(open(p)); PP = J.get("profil_punkte") or J
        if not PP.get("punkte"): continue
        for k, v in PP["punkte"].items():
            if not isinstance(v, dict) or "z" not in v: continue
            r_ = v.get("r", 0.0); ax.errorbar([r_], [v["z"]], yerr=[1.4826 * (v.get("mad") or 0)], xerr=[1.4826 * (v.get("mad_r") or 0)], fmt="ko", ms=5, capsize=3)
            ax.annotate(f"{k} ({v.get('n')} F.)", (r_, v["z"]), textcoords="offset points", xytext=(8, -3), fontsize=8)
        if PP.get("profil"): pr = np.array(PP["profil"]); ax.plot(pr[:, 1], pr[:, 0], "k--", lw=1, label=f"{nm}: Vektorprofil aus Punkten")
        for nr, s in (PP.get("synthese") or {}).items():
            ax.plot([s["hals"][1]], [s["hals"][0]], ".", color="0.6", ms=3); ax.plot([s["krempe"][1]], [s["krempe"][0]], ".", color="0.6", ms=3)
    ax.set_xlabel("Radius r [m] (Umkreis)"); ax.set_ylabel("Hoehe z [m]"); ax.set_xlim(0, 2.2); ax.grid(alpha=0.3); ax.legend(fontsize=7, loc="upper right")
    ax.set_title("Laterne Schwabentor-1122: Drehprofil r(z)\nSchwarz = Profilpunkte aus Fotos (Mehrheit, Fehlerbalken 1,48 MAD), grau = Einzelfotos (Synthese)", fontsize=9)
    fig.tight_layout(); fig.savefig(a.aus, dpi=110)
    if a.json: json.dump(out, open(a.json, "w"))
    print("->", a.aus)


if __name__ == "__main__":
    sys.exit(main())
