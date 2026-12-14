import json, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Ellipse
S = "/tmp/claude-29999/s/679559159377/scratchpad"
T = {r["id"]: r for r in json.load(open(S + "/tabelle.json"))}
hk = {"L": [0.475, 21.2859, 11.9], "R": [3.2048, 21.3968, 11.9]}
he = {"L": [0.3322, 21.2801, 11.9], "R": [3.3047, 21.4009, 11.9]}
RH, RV = 0.6, 0.5
fig, ax = plt.subplots(2, 1, figsize=(13, 11), dpi=80)
for a, (ix, iy, tx, ty) in zip(ax, [(0, 1, "x (m)", "y (m)  GRUNDRISS"), (0, 2, "x (m)", "z (m)  AUFRISS")]):
    for H, c, nm in ((hk, "tab:red", "Hypothese Kette"), (he, "tab:blue", "Hypothese echt13")):
        for e, p in H.items():
            a.add_patch(Ellipse((p[ix], p[iy]), 2 * RH, 2 * (RH if iy == 1 else RV), fill=False, ec=c, lw=2, ls="--"))
            a.plot(p[ix], p[iy], "s", c=c, ms=13, label=nm if e == "L" else None)
    for k, (c, m, nm) in {"kette_24_L": ("tab:red", "x", "gepeilt Kette-Hyp 24 Fotos (ungueltig)"), "kette_60_L": ("tab:orange", "x", "gepeilt Kette-Hyp 60 (ungueltig: ausserhalb Fenster)"),
                          "echt13_24_L": ("tab:cyan", "o", "gepeilt echt13 24 (gueltig)"), "echt13_60_L": ("tab:blue", "o", "gepeilt echt13 60 (gueltig)")}.items():
        p = T[k]["punkt"]; a.plot(p[ix], p[iy], m, c=c, ms=15, mew=4 if m == "x" else 1, mfc=c if m == "o" else None, label=nm)
    for k in ("kette_24_R", "kette_60_R", "echt13_60_R"):
        p = T[k]["punkt"]; a.plot(p[ix], p[iy], "o", c="green", ms=11, label="gepeilt R (gueltig, alle Faelle)" if k == "kette_24_R" else None)
    a.set_xlim(-1.0, 4.2); a.set_xlabel(tx, fontsize=16); a.set_ylabel(ty, fontsize=16); a.tick_params(labelsize=14); a.grid(alpha=.3)
    if iy == 1: a.set_ylim(20.6, 22.2)
    else: a.set_ylim(11.0, 12.8)
ax[0].legend(fontsize=12, loc="upper right", ncol=2)
ax[0].set_title("Ecken-Peilung Kette kurz_20261214_084218: Fenster (gestrichelt, r 0,6 m) um Hypothese; Kette-Fenster L verfehlt die Ecke knapp\n"
                "Sweep L-Fenstermitte x: gueltig bei 0,1-0,3 (24 Fotos) / 0,0-0,4 (60); Kette x=0,475, echt13 x=0,332", fontsize=13)
fig.tight_layout(); fig.savefig(S + "/peilung_kette_ursache.jpg", format="jpg", pil_kwargs=dict(quality=80))
