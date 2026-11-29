#!/usr/bin/env python3
"""dach_schnitt_1129.py <objekt.json> <dach_punkte.json> <aus.png> name=STL ... - Schnittprofil Nord-Sued (Ebene y = Dachachse) und Ost-West (x = Achse) der STL
(Dachbereich z >= 34) + DOM1-Laser auf derselben Linie (nur Gegenprobe/Hoehe) + triangulierte Traufecken. Wie Beweisbild beweis_dachprofil_v3_gegen_1129a.png."""
import sys, os, json, numpy as np, trimesh
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import dach_punkte as DP
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
oj, pj, aus = sys.argv[1:4]; stls = [a.split("=", 1) for a in sys.argv[4:]]; SC = 87.0 / 1000.0
obj = json.load(open(oj)); E = json.load(open(pj)); A = np.array(E["achse"]); lp = np.array(DP.laser_pixel_laden(obj, A, radius=10))
fig, axs = plt.subplots(1, 2, figsize=(15, 6.5)); farben = ["tab:green", "tab:gray", "tab:red", "tab:blue"]
for ax, (ach, nm) in zip(axs, ((0, "Nord-Sued (x, Schnitt y = Achse)"), (1, "Ost-West (y, Schnitt x = Achse)"))):
    no = np.zeros(3); no[1 - ach] = 1.0; org = np.array([A[0], A[1], 0.0])
    for (n, p), c in zip(stls, farben):
        m = trimesh.load(p); m.apply_scale(SC); sec = m.section(plane_origin=org, plane_normal=no)
        if sec is None: continue
        first = True
        for d in sec.discrete:
            if d[:, 2].max() < 34: continue
            ax.plot(d[:, ach] - A[ach], d[:, 2], color=c, lw=1.6 if n != "Kette-neu" else 2.4, label=n if first else None); first = False
    if len(lp):
        q = lp[np.abs(lp[:, 1 - ach] - A[1 - ach]) < 0.5]; q = q[q[:, 2] > 34]
        ax.plot(q[:, ach] - A[ach], q[:, 2], "k^", ms=6, label="DOM1-Laser (1-m-Pixel, nur Hoehe)")
    for e in E["ecken"]:
        ax.plot(e["P"][ach] - A[ach], e["P"][2], "o", mfc="none", mec="orange", ms=10, mew=2)
    ax.plot([], [], "o", mfc="none", mec="orange", ms=10, mew=2, label="Traufecken trianguliert (Fotos)")
    ax.set_xlim(-9.5, 9.5); ax.set_ylim(34, 53); ax.set_aspect("equal"); ax.grid(alpha=0.3); ax.set_title(nm); ax.set_xlabel("m von der Achse"); ax.set_ylabel("z m")
axs[0].legend(loc="upper right", fontsize=8)
p = E["profil"]; fig.suptitle(f"Dach Schwabentor-1122: Punktedach (Profil {p['modell']}, Knoten {p['knoten']}) gegen Stand 032940 und V3 (ICP-ausgerichtet s 1,0347)", fontsize=10)
fig.tight_layout(); fig.savefig(aus, dpi=90); print("->", aus)
