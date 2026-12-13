"""Neuberechnung der Tor-Ergebnisse in Metern aus VORHANDENEN Rohdaten (keine neuen Messlaeufe). Aufruf: tools/py neuberechnung.py (aus dem Repo-Wurzelordner).
Eingaben (Pfade oben anpassen): rows.json (Zweig restfehler-ursache-1213, Rohzeilen je Beobachtung: res px, dist m), K-*.json der Kurzkette kurz_20261213_003812,
tor_t2.json (Zweig wand-eckstein-1213), Peilungen + Codex-Marken (anschlussdach_1213/ecken_peilung, anschluss_fotomarken.json)."""
import sys, os, json, glob
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "tools"))
import tor_meter as TM, fassade_ein_foto as FE, anschlussdach_mass as AM

MP = "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261213_003812/repo/modelle/schwabentor-1122/messprotokoll"
HIER = os.path.dirname(os.path.abspath(__file__))
D = "/tmp/claude-29999/s/679559159377/scratchpad/d/"
PEIL = "/media/oem/rcdaten/tmp/anschlussdach_1213/ecken_peilung/"
rows = json.load(open(os.path.join(HIER, "..", "restfehler_ursache_1213", "rows.json")))["rows"]


def K_(n): return json.load(open(f"{MP}/K-{n}.json"))["kamera"]


def zeile(name, px, d, m, pxtor=None, bem=""):
    pg = "-" if pxtor is None else ("gruen" if px <= pxtor else "ROT")
    print(f"{name:34s} px {px:6.1f}  Entf {d:5.1f} m  Meter {m:5.3f}  alt(px-Tor {pxtor}) {pg:5s}  neu(<= {TM.METER_TOR}) {TM.urteil(m)}  {bem}")


print("== A) Restfehler der Triangulation (rows.json): Claude-Augen B/R/L, Codex B/L/R")
for satz in ("opus_B", "opus_R", "opus_L", "codex_B", "codex_L", "codex_R"):
    r = [x for x in rows if x["satz"] == satz]
    ms = [x["res"] * x["dist"] / K_(x["foto"])["f_px"] for x in r]
    zeile(satz + f" (n={len(r)})", float(np.median([x["res"] for x in r])), float(np.median([x["dist"] for x in r])), float(np.median(ms)), 8.0,
          "Tor px<=8 (Vorschlag restfehler_ursache T3)")
print("   Zusammenfassung Opus B+R: Median", round(float(np.median([x["res"] * x["dist"] / K_(x["foto"])["f_px"] for x in rows if x["satz"] in ("opus_B", "opus_R")])), 3),
      "m; Codex alle:", round(float(np.median([x["res"] * x["dist"] / K_(x["foto"])["f_px"] for x in rows if x["satz"].startswith("codex")])), 3), "m")

print("== B) wand-eckstein T2 (tor_t2.json, Punkte auf Kontur, Grenze je Ecke aus der Datei)")
T = json.load(open(D + "tor_t2.json"))
for k, e in T["ecken"].items():
    fo = e["je_foto"]; P = e["auf_kontur"]; Ks = [K_(n) for n in fo]
    mm, md, _ = TM.meter_median(Ks, P, list(fo.values()))
    zeile(f"T2 Ecke {k}", float(np.median(list(fo.values()))), md, mm, e["grenze"], "auf Kontur")

print("== C) Peilung gegen Codex-Marken (roh, ecken_peilung_tor)")
M = json.load(open(D + "marken.json"))["punkte"]
for name, pf, bez in (("B", "n_B.json", "First"), ("L", "n_L.json", "links"), ("R", "n_R.json", "rechts")):
    J = json.load(open(PEIL + pf)); P = np.array(J["punkt"]); ds, Ks = [], []
    for c in M[name]["kameras"]:
        K = FE.kamera(os.path.join(MP, f"K-{c['foto']}.json")); u, w, _ = AM.projektion(K)[2](P[None]); Ks.append(K)
        ds.append(float(np.hypot(u[0] - c["markiert_px"][0], w[0] - c["markiert_px"][1])))
    mm, md, _ = TM.meter_median(Ks, P, ds)
    zeile(f"Peilung {bez} ({name}) vs Codex", float(np.median(ds)), md, mm, 15.0)

print("== D) rechte Traufe nach Wandprojektion (26,1 px, Tor 18,6): gebauter Punkt nicht mehr im Rohdatensatz; Rekonstruktion ANNAHME: roher R (3,3737/21,5008/11,8521) +- 0,1 m in y")
P0 = np.array(json.load(open(PEIL + "n_R.json"))["punkt"])
for dy in (-0.1, 0.0, 0.1):
    P = P0 + [0, dy, 0]; ds, Ks = [], []
    for c in M["R"]["kameras"]:
        K = FE.kamera(os.path.join(MP, f"K-{c['foto']}.json")); u, w, _ = AM.projektion(K)[2](P[None]); Ks.append(K)
        ds.append(float(np.hypot(u[0] - c["markiert_px"][0], w[0] - c["markiert_px"][1])))
    mm, md, _ = TM.meter_median(Ks, P, ds)
    zeile(f"R roh + dy {dy:+.1f}", float(np.median(ds)), md, mm, 18.6, "Rekonstruktion")
