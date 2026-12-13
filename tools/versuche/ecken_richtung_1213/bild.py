"""Bild ecken-richtung-1213: n_beide (Fotos mit beiden Kantenrichtungen zu 3D-Richtungen passend, tol 3 Grad) je Stelle, echt vs Null A vs Null B. Aufruf: tools/py bild.py <roh.jsonl> <aus.jpg>"""
import sys, json
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
R = [json.loads(l) for l in open(sys.argv[1])]
grp = [("echte Ecken", [r for r in R if r["art"] == "echt"], "#2a7"), ("Null A (Herleitung)", [r for r in R if r["art"] == "null" and r["haelfte"] == "A"], "#c55"), ("Null B (Holdout)", [r for r in R if r["art"] == "null" and r["haelfte"] == "B"], "#e93")]
fig, ax = plt.subplots(figsize=(14, 5)); x = 0; ticks = []; lab = []
for name, rs, c in grp:
    for r in rs:
        ax.bar(x, (r["richtung"] or {}).get("n_beide", 0), color=c); ticks.append(x); lab.append(r["id"].replace("null_", "").replace("echt_", "")); x += 1
    ax.bar(x, 0, color=c, label=name); x += 1
ax.axhline(5, color="k", ls="--", lw=1, label="Schwelle n_beide >= 5 (aus Null A + echt)"); ax.set_xticks(ticks); ax.set_xticklabels(lab, rotation=70, fontsize=8)
ax.set_ylabel("Fotos mit beiden Richtungen konsistent"); ax.set_title("Richtungs-Konsistenz: echte Ecken (gruen) und Zufallsstellen (rot/orange) ueberlappen - AUC 0,68 (A) / 0,64 (B)"); ax.legend(); fig.tight_layout(); fig.savefig(sys.argv[2], dpi=90)
