#!/usr/bin/env python3
"""v3_bauweise.py - zeigt, WIE das Handmodell V3 ein Bauteil gebaut hat (11.12.2026; Lehre: V3-Auftraege wurden ohne Lesen des V3-Generators geschrieben -> Uhr-Agent erfand alles neu).
Verwandt: modelle/schwab_v3_gen.py, modelle/schwab_v3/MASSNACHWEIS.md, .claude/workflows/v3-bauteil.js (ersetzt die Lese-Stufe, kein Agent noetig).
Aufruf: python3 -I tools/v3_bauweise.py <Stichwort> [<Stichwort> ...] [--repo REPO] [--kontext 2]
Druckt (max ~80 Zeilen): Zeilen aus schwab_v3_gen.py, die ein Stichwort enthalten (+/- Kontext), und passende Zeilen aus MASSNACHWEIS.md. Nur Lesehilfe: V3-Zahlen nie in den Code, V3-Rumpf (LoD2 x 0,933) und OpenMVS-Relief sind verboten (SPEC_GESTALT_AUS_FOTOKANTEN)."""
import os, sys, argparse

HIER = os.path.dirname(os.path.abspath(__file__)); MAXZ = 80


def treffer(zeilen, stichworte, kontext):
    """-> sortierte Zeilenindizes (0-basiert), die ein Stichwort (ohne Gross/Klein) enthalten, samt Kontext."""
    st = [s.lower() for s in stichworte]; idx = set()
    for i, z in enumerate(zeilen):
        if any(s in z.lower() for s in st): idx.update(range(max(0, i - kontext), min(len(zeilen), i + kontext + 1)))
    return sorted(idx)


def ausgabe(quelle, zeilen, idx, limit):
    out = []; vorher = None
    for i in idx[:limit]:
        if vorher is not None and i != vorher + 1: out.append("  ...")
        out.append(f"{quelle}:{i + 1}: {zeilen[i].rstrip()[:230]}"); vorher = i
    if len(idx) > limit: out.append(f"  (+{len(idx) - limit} weitere Zeilen in {quelle}, Stichwort enger waehlen)")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("stichworte", nargs="+"); ap.add_argument("--repo", default=os.path.dirname(HIER)); ap.add_argument("--kontext", type=int, default=2); a = ap.parse_args(argv)
    gen = os.path.join(a.repo, "modelle", "schwab_v3_gen.py"); mn = os.path.join(a.repo, "modelle", "schwab_v3", "MASSNACHWEIS.md"); fehlt = [p for p in (gen, mn) if not os.path.exists(p)]
    if fehlt: print("FEHLT: " + ", ".join(fehlt)); return 2
    zg = open(gen, encoding="utf-8").read().splitlines(); zm = open(mn, encoding="utf-8").read().splitlines()
    ig, im = treffer(zg, a.stichworte, a.kontext), treffer(zm, a.stichworte, 0)
    if not ig and not im: print(f"KEIN TREFFER fuer {a.stichworte} in V3 (anderes Stichwort, z. B. 'Uhr', 'Galerie', 'Torbogen', 'Laterne', 'Fenster'): V3 hat das Bauteil evtl. nicht"); return 3
    print("\n".join(ausgabe("schwab_v3_gen.py", zg, ig, MAXZ // 2 + 20) + ausgabe("MASSNACHWEIS.md", zm, im, 25))); return 0


if __name__ == "__main__": sys.exit(main())
