"""Auswertung ecken-richtung-1213. Aufruf: python3 -I auswerten.py <messung_roh.jsonl> herleiten | holdout [--min N]
herleiten: nur echte Ecken + Null Haelfte A (Haelfte B/Holdout werden NICHT ausgegeben). holdout: B + rote Stelle + Gesamt-AUC."""
import sys, json
R = [json.loads(l) for l in open(sys.argv[1])]; modus = sys.argv[2]; mn = int(sys.argv[sys.argv.index("--min") + 1]) if "--min" in sys.argv else None
echt = [r for r in R if r["art"] == "echt"]; nA = [r for r in R if r["art"] == "null" and r["haelfte"] == "A"]; nB = [r for r in R if r["art"] == "null" and r["haelfte"] == "B"]
def auc(pos, neg): return sum((1.0 if p > q else 0.5 if p == q else 0.0) for p in pos for q in neg) / max(1, len(pos) * len(neg))
def g(r, art, k):
    d = r.get("richtung_frei" if art == "frei" else "richtung") or {}; v = d.get(k); return v if v is not None else 0
MERK = [("alle", "n_beide"), ("frei", "n_beide"), ("alle", "n_d2"), ("frei", "n_d2"), ("alle", "n_zwei")]
def zeile(r):
    a = r.get("richtung") or {}; f = r.get("richtung_frei") or {}
    return f"  {r['id']:13s} {r['haelfte'] or '-'} n={r['n_fotos']:2d} frei={r['n_frei']} zwei={a.get('n_zwei')} d1={a.get('n_d1')} d2={a.get('n_d2')} beide={a.get('n_beide')} rms={a.get('rms_grad')} | frei: d1={f.get('n_d1')} d2={f.get('n_d2')} beide={f.get('n_beide')} rms={f.get('rms_grad')} | altG={r['alt_gueltig']} z={r['zufall_z']}"
if modus == "herleiten":
    print("echt + Null A"); [print(zeile(r)) for r in echt + nA]
    for art, k in MERK: print(f"{art:5s} {k:8s} AUC(echt6|A)={auc([g(r, art, k) for r in echt], [g(r, art, k) for r in nA]):.2f}  echt min={min(g(r, art, k) for r in echt)} NullA max={max(g(r, art, k) for r in nA)}")
else:
    print("Holdout B + rote Stelle"); [print(zeile(r)) for r in nB]
    for art, k in MERK: print(f"{art:5s} {k:8s} AUC(echt6|B)={auc([g(r, art, k) for r in echt], [g(r, art, k) for r in nB]):.2f} AUC(echt6|A+B)={auc([g(r, art, k) for r in echt], [g(r, art, k) for r in nA + nB]):.2f}  NullB max={max(g(r, art, k) for r in nB)}")
    if mn is not None:
        for art in ("alle", "frei"):
            ug = [r["id"] for r in nA + nB if g(r, art, "n_beide") >= mn]; eg = [r["id"] for r in echt if g(r, art, "n_beide") >= mn]
            print(f"Schwelle n_beide >= {mn} ({art}): Null gueltig {ug}; echt gueltig {eg}")
