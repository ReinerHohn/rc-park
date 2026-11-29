#!/usr/bin/env python3
"""stufen_graph.py - ABHAENGIGKEITSGRAPH der Gesamtkette aus der ECHTEN Datei-Spur je Stufe (28.11.2026, Laufzeit: 98 % CPU meist einfaedig, GPU ~2 %).
Eingabe: <daten>/stufen_spur.jsonl aus einem Lauf mit RCPARK_STUFEN_SPUR=1 (tools/gesamtkette.py _spur_vorher/_spur_nachher, tools/datei_spur.py).
Stufe B (spaeter) haengt von A (frueher) ab, wenn
  RAW  B liest/prueft/listet/sucht etwas, das A schreibt oder loescht (auch: Datei im von B gelisteten Ordner),
  WAW  beide schreiben dieselbe Datei,
  WAR  B schreibt/loescht, was A liest (sonst saehe A je nach Startzeit den neuen Stand),
  BERICHT B liest Kettenbericht/Kettenlog (befundliste, laufzeit, tauschtest) -> haengt von allen frueheren ab.
Ergebnis: (1) je Stufe die letzte Stufe, auf die sie warten muss, (2) Ideal-Wandzeit bei unbegrenzt vielen Faeden (frueheste Startzeit = Ende der Abhaengigkeiten)
gegen die Summe, (3) GRUPPEN = Folgen aufeinanderfolgender Stufen ohne Abhaengigkeit untereinander (die Form, die tools/stufen_parallel.ausfuehren braucht),
sortiert nach Ersparnis (Summe - laengste Stufe).
RESTRISIKO (nicht in der Spur): Python-Code der Kette ZWISCHEN den Stufen (z. B. json.dump(FK) nach mono, objekt.json-Eintraege in gesamtkette.py) -
jede Gruppe gilt erst nach einem Bitgleich-Lauf (tools/lauf_bitgleich.py) als belegt.
Verwandt/Vorlaeufer: tools/stufen_parallel.py (GRAPH von Hand, Gruppen 'ende'/'tor'/'mono'), tools/laufzeit_bericht.py (Zeiten je Stufe), Doku/projekt/pipeline/stufen_graph.md.
CLI: stufen_graph.py SPUR.jsonl [--aus graph.json] [--min_s 30] [--ab_start EPOCH]
Test: tools/test_stufen_graph.py. Nur Standardbibliothek."""
import os, sys, json, argparse

LESEN = ("eingaben", "nur_stat", "fehlend", "gelistet")
SCHREIBEN = ("ausgaben", "geloescht")
BERICHT_NAMEN = ("gesamtkette_bericht.json", "gesamtkette.log")


def laden(pfad, ab_start=None):
    L = []
    for z in open(pfad, errors="replace"):
        try: e = json.loads(z)
        except Exception: continue
        if ab_start is None or (e.get("start") or 0) >= ab_start: L.append(e)
    return L


def _unter(p, ordner):
    return p == ordner or p.startswith(ordner.rstrip("/") + "/")


def gruende(A, B):
    """-> Liste der Gruende, warum B (spaeter) auf A (frueher) warten muss; leer = unabhaengig."""
    wa = set(A.get("ausgaben", [])) | set(A.get("geloescht", [])); ra = set(A.get("eingaben", [])) | set(A.get("nur_stat", [])) | set(A.get("gelistet", []))
    wb = set(B.get("ausgaben", [])) | set(B.get("geloescht", [])); out = []
    for art in LESEN:
        for p in B.get(art, []):
            if p in wa: out.append(f"RAW {art} {p}"); break
            if art == "gelistet" and any(os.path.dirname(w) == p for w in wa): out.append(f"RAW Ordnerliste {p}"); break
    x = wa & wb
    if x: out.append(f"WAW {sorted(x)[0]}")
    y = wb & ra
    if y: out.append(f"WAR {sorted(y)[0]}")
    if any(os.path.basename(p) in BERICHT_NAMEN for p in B.get("eingaben", [])): out.append("BERICHT")
    return out


def graph(S):
    """-> je Stufe dict(stufe, sekunden, wartet_auf [Indizes], frueh_start, frueh_ende)."""
    G = []
    for i, B in enumerate(S):
        dep = [j for j in range(i) if gruende(S[j], B)]
        st = max((G[j]["frueh_ende"] for j in dep), default=0.0); d = float(B.get("sekunden") or 0)
        G.append(dict(stufe=B["stufe"], sekunden=d, wartet_auf=dep, frueh_start=st, frueh_ende=st + d))
    return G


def gruppen(S, min_s=30):
    """Maximale Folgen aufeinanderfolgender, paarweise unabhaengiger Stufen (>= 2, Summe >= min_s) -> [dict(stufen, summe_s, wand_s, ersparnis_s)]."""
    out, i = [], 0
    while i < len(S):
        j = i + 1
        while j < len(S) and all(not gruende(S[k], S[j]) for k in range(i, j)): j += 1
        g = S[i:j]
        if len(g) >= 2:
            sm = sum(float(e.get("sekunden") or 0) for e in g); mx = max(float(e.get("sekunden") or 0) for e in g)
            if sm >= min_s: out.append(dict(stufen=[e["stufe"] for e in g], summe_s=round(sm), wand_s=round(mx), ersparnis_s=round(sm - mx)))
        i = j if j > i + 1 else i + 1
    return sorted(out, key=lambda g: -g["ersparnis_s"])


def bericht(S, min_s=30):
    G = graph(S); summe = sum(g["sekunden"] for g in G); ideal = max((g["frueh_ende"] for g in G), default=0.0)
    return dict(stufen=len(S), summe_s=round(summe), ideal_wand_s=round(ideal), gruppen=gruppen(S, min_s),
                je_stufe=[dict(stufe=g["stufe"], sekunden=g["sekunden"], wartet_auf=[S[j]["stufe"] for j in g["wartet_auf"][-3:]],
                               grund=(gruende(S[g["wartet_auf"][-1]], S[i])[:1] if g["wartet_auf"] else [])) for i, g in enumerate(G)])


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("spur"); ap.add_argument("--aus", default=""); ap.add_argument("--min_s", type=float, default=30)
    ap.add_argument("--ab_start", type=float, default=None); a = ap.parse_args()
    S = laden(a.spur, a.ab_start)
    if not S: print("keine Stufen in der Spur"); return 2
    R = bericht(S, a.min_s)
    print(f"{R['stufen']} Stufen, Summe {R['summe_s']} s, ideal (unbegrenzt parallel, nur Dateiabhaengigkeiten) {R['ideal_wand_s']} s")
    for g in R["gruppen"][:12]: print(f"  GRUPPE spart {g['ersparnis_s']} s (Summe {g['summe_s']} s, Wand {g['wand_s']} s): {', '.join(g['stufen'])}")
    if a.aus: json.dump(R, open(a.aus, "w"), indent=1, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
