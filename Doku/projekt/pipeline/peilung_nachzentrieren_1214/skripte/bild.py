"""Bild: Streuung der gepeilten Ecken L/R (Hypothese der Kette) je Fotozahl, Grundriss. Aufruf: tools/py bild.py <probe-dir> <ausgabe.jpg>"""
import sys, json, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
d = sys.argv[1]; fig, ax = plt.subplots(2, 3, figsize=(15, 9.5))
for r, s in enumerate(("kette_L", "kette_R")):
    j = json.load(open(f"{d}/stab_{s}.json")); z = j["zentrum"]
    for c, n in enumerate((24, 40, 60)):
        a = ax[r, c]; L = [x for x in j["laeufe"] if x["n_soll"] == n]
        t = np.linspace(0, 2 * np.pi, 100); a.plot(z[0] + j["rh"] * np.cos(t), z[1] + j["rh"] * np.sin(t), "k--", lw=1.5, label="Suchfenster (r 0,6 m)")
        for m, mk, col in (("aus", "o", "tab:blue"), ("an", "D", "tab:red")):
            for i, x in enumerate(L):
                p = x[m]["punkt"]
                if p: a.scatter(p[0] + (0.012 if m == "an" else 0), p[1], marker=mk, s=110, c=col if x[m]["gueltig"] else "none", edgecolors=col, linewidths=2.5, label=f"{'Nachzentrieren AN' if m == 'an' else 'AUS'} (gefuellt = gueltig)" if i == 0 else None)
        a.plot(*z[:2], "k+", ms=16, mew=2.5); a.set_aspect("equal"); a.set_xlim(z[0] - 1.1, z[0] + 1.1); a.set_ylim(z[1] - 1.1, z[1] + 1.1)
        g = sum(x["an"]["gueltig"] for x in L); a.set_title(f"Ecke {s[-1]}, {n} Fotos: {g}/5 gueltig", fontsize=17, fontweight="bold"); a.tick_params(labelsize=13); a.grid(alpha=.3)
        a.set_xlabel("x (m)", fontsize=14); a.set_ylabel("y (m)", fontsize=14)
        if r == 0 and c == 0: a.legend(fontsize=11, loc="lower left")
fig.suptitle("Gepeilte Ecken je 5 zufaellige Fototeilmengen (Grundriss; + = Fenstermitte der Kette)", fontsize=19, fontweight="bold"); fig.tight_layout()
fig.savefig(sys.argv[2], dpi=70, pil_kwargs=dict(quality=80))
