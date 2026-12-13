"""Auswertung Nullverteilung vs echte Ecken (ecken-zufall-1213): je Merkmal Null-Haelfte A vs echt -> Spannweiten, Ueberlappung, AUC; Holdout B nur berichten.
Aufruf: python3 -I tools/versuche/ecken_zufall_1213/auswerten.py <messung.jsonl> [--schwelle_log_nfa X]   (kleiner Wert = eher echte Ecke bei z/n umgedreht)"""
import sys, json
R = [json.loads(l) for l in open(sys.argv[1])]
# Merkmal -> (Schluessel, Richtung: +1 = groesser spricht fuer echte Ecke)
M = dict(n_fotos=("n_fotos", 1), a_zust_kand=("a_zust_kand", 1), a_kand=("a_kand", 1), zufall_z=("zufall_z", 1), ueberschuss=("zufall_ueberschuss", 1),
         log10_nfa=("log10_nfa", -1), kantenpaar=("kantenpaar_med", 1), staerke=("staerke_med", 1), fehler_px=("fehler_med", -1), spreizung=("spreizung", 1))
echt = [r for r in R if r["art"] == "echt"]; nA = [r for r in R if r["art"] == "null" and r["haelfte"] == "A"]; nB = [r for r in R if r["art"] == "null" and r["haelfte"] == "B"]
belegt = [r for r in echt if r["id"] in ("echt_B", "echt_L", "echt_R", "echt_SCHLITZ")]
print(f"Stellen: echt {len(echt)} (davon mit Marken belegt {len(belegt)}), Null A {len(nA)}, Null B {len(nB)}")
def auc(pos, neg):
    s = sum((1.0 if p > q else 0.5 if p == q else 0.0) for p in pos for q in neg); return s / max(1, len(pos) * len(neg))
for name, (k, sg) in M.items():
    e = [sg * r[k] for r in echt if r[k] is not None]; eb = [sg * r[k] for r in belegt if r[k] is not None]; a = [sg * r[k] for r in nA if r[k] is not None]; b = [sg * r[k] for r in nB if r[k] is not None]
    print(f"{name:12s} AUC(echt6|A)={auc(e, a):.2f} AUC(belegt4|A)={auc(eb, a):.2f}  echt[{sg*min(e) if sg>0 else sg*max(e):.2f}..]  belegt min={sg*min(eb):.2f}  NullA max={sg*max(a):.2f}  NullB max={sg*max(b):.2f}  "
          f"Ueberlappung belegt: {'nein' if min(eb) > max(a) else 'JA'}")
for r in R: print(f"  {r['id']:13s} {r['haelfte'] or '-'} {'G' if r['gueltig'] else '-'} n={r['n_fotos']:2d} E={r.get('zufall_erwartet')} z={r.get('zufall_z')} log10NFA={r.get('log10_nfa')} saat={r.get('n_saat')} kp={r['kantenpaar_med'] and round(r['kantenpaar_med'], 2)}")
