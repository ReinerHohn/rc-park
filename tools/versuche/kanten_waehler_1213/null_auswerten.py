"""T2 Kontrolle gegen Zufall (13.12.2026): wertet stellen_aus.jsonl (tools/kanten_waehler.py stellen) aus. WERT_MIN = Minimum der gewaehlten Wertungen der 6 echten Stellen (Regel vorab).
Verwandt: tools/kanten_waehler.py, Doku/projekt/pipeline/kanten_waehler_1213/regel_waehler.md. Aufruf: python3 -I null_auswerten.py <stellen_aus.jsonl> <aus.json>"""
import sys, json
S = [json.loads(l) for l in open(sys.argv[1])]; ech = [s for s in S if s["art"] == "echt"]; nul = [s for s in S if s["art"] == "null"]
wm = min(s["max_wertung"] for s in ech); mw = sorted(s["max_wertung"] for s in nul); auc = lambda a, b: sum((x > y) + 0.5 * (x == y) for x in a for y in b) / (len(a) * len(b))
o = dict(n_echt=len(ech), n_null=len(nul), echt_max_wertung={s["id"]: s["max_wertung"] for s in ech}, WERT_MIN=wm, null_max_wertung_sortiert=mw, null_ueber_wert_min=sum(m >= wm for m in mw), anteil_null_ueber=round(sum(m >= wm for m in mw) / len(nul), 3),
         null_ohne_kandidat=sum(s["n_kand"] == 0 for s in nul), auc_wertung=round(auc([s["max_wertung"] for s in ech], mw), 2), auc_je_kriterium={})
for k in ("k1", "k2", "k3", "k4"):
    f = lambda s: max([c[k] for c in s["kandidaten"]], default=0.0); a = [f(s) for s in ech]; b = [f(s) for s in nul]
    o["auc_je_kriterium"][k] = dict(auc=round(auc(a, b), 2), echt=[round(x, 2) for x in a], null_median=round(sorted(b)[len(b) // 2], 2))
json.dump(o, open(sys.argv[2], "w"), indent=1); print(json.dumps({k: v for k, v in o.items() if k != "auc_je_kriterium"})); print(json.dumps(o["auc_je_kriterium"]))
