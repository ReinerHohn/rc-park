"""Auswertung der Probe (regel_stabil.md). Aufruf: python3 auswerten.py <probe-dir> <ausgabe.json>"""
import sys, json, glob, os
import numpy as np
d = sys.argv[1]; erg = {"stab": {}, "null": {}}


def streu(pts):
    if len(pts) < 2: return None
    a = np.array(pts); m = np.median(a, 0); return float(np.sqrt(np.mean(np.sum((a - m) ** 2, 1))))


for f in sorted(glob.glob(d + "/stab_*.json")):
    j = json.load(open(f)); s = j["stelle"]
    for n in (24, 40, 60):
        L = [x for x in j["laeufe"] if x["n_soll"] == n]; r = {}
        for m in ("aus", "an"):
            g = [x[m] for x in L if x[m]["gueltig"]]; alle = [x[m]["punkt"] for x in L if x[m]["punkt"]]
            pts = [x["punkt"] for x in g]; med = np.median(np.array(pts), 0) if pts else None
            nah = None
            if med is not None: nah = sum(np.linalg.norm(np.array(p) - med) < 0.1 for p in pts) / len(L)   # Anteil aller Teilmengen gueltig UND < 0,1 m vom Median der gueltigen
            r[m] = dict(gueltig_anteil=len(g) / len(L), streuung_gueltige_m=streu(pts), streuung_alle_punkte_m=streu(alle), innerhalb_0_1_vom_median=nah,
                        median=None if med is None else np.round(med, 3).tolist(), n_teilmengen=len(L))
        r["nachzentriert"] = sum(1 for x in L if (x["an"].get("nachz") or {}).get("angewandt"))
        erg["stab"].setdefault(s, {})[str(n)] = r
for f in sorted(glob.glob(d + "/null_*.json")):
    j = json.load(open(f)); s = j["stelle"]
    for x in j["laeufe"]: erg["null"].setdefault(str(x["n_soll"]), {})[s] = dict(aus=x["aus"]["gueltig"], an=x["an"]["gueltig"], z_aus=x["aus"].get("z"), z_an=x["an"].get("z"), nachz=x["an"].get("nachz"))
for n, dd in erg["null"].items():
    erg["null"][n] = dict(stellen=dd, anzahl=len(dd), gueltig_aus=sum(v["aus"] for v in dd.values()), gueltig_an=sum(v["an"] for v in dd.values()), nachzentriert=sum(bool((v["nachz"] or {}).get("angewandt")) for v in dd.values()))
json.dump(erg, open(sys.argv[2], "w"), indent=1)
print("STABILITAET (Streuung gueltiger Punkte m / Anteil gueltig / Anteil innerhalb 0,1 m vom Median) aus -> an")
for s, dd in erg["stab"].items():
    for n, r in dd.items():
        f = lambda m: f"{r[m]['streuung_gueltige_m'] if r[m]['streuung_gueltige_m'] is None else round(r[m]['streuung_gueltige_m'], 3)}/{r[m]['gueltig_anteil']:.1f}/{r[m]['innerhalb_0_1_vom_median']}"
        print(f"{s:14s} {n:>3s}  aus {f('aus'):22s} an {f('an'):22s} nachz {r['nachzentriert']}")
for n, r in erg["null"].items(): print("NULL", n, "Fotos:", {k: v for k, v in r.items() if k != "stellen"})
