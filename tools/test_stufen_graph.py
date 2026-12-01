#!/usr/bin/env python3
"""test_stufen_graph.py - Test von tools/stufen_graph.py (Abhaengigkeiten aus der Datei-Spur; 30.11.2026 nachgetragen, stufen_graph.md nannte ihn schon).
Synthetische Spur: a schreibt x; b liest y (unabhaengig von a); c liest x (RAW auf a); d schreibt y (WAR auf b); e haengt an x an (datei_spur: Lesen+Schreiben -> RAW+WAW);
f liest den Kettenbericht (BERICHT). Erwartet: Gruppe [a, b] mit Ersparnis = min, c wartet auf a, d auf b, e auf a+c(lesen) , f auf alle; Ideal-Wandzeit < Summe."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stufen_graph as SG


def main():
    S = [dict(stufe="a", sekunden=100, ausgaben=["/d/x"]), dict(stufe="b", sekunden=60, eingaben=["/d/y"]),
         dict(stufe="c", sekunden=10, eingaben=["/d/x"]), dict(stufe="d", sekunden=5, ausgaben=["/d/y"]),
         dict(stufe="e", sekunden=5, eingaben=["/d/x"], ausgaben=["/d/x"]), dict(stufe="f", sekunden=1, eingaben=["/d/gesamtkette_bericht.json"])]
    R = SG.bericht(S, min_s=0); f = []
    G = {g["stufe"]: g for g in R["je_stufe"]}
    if not any(g["stufen"][:2] == ["a", "b"] and g["ersparnis_s"] == 60 for g in R["gruppen"]): f.append(f"Gruppe a+b fehlt: {R['gruppen']}")
    if "a" not in G["c"]["wartet_auf"]: f.append(f"c wartet nicht auf a: {G['c']}")
    if "b" not in G["d"]["wartet_auf"]: f.append(f"d wartet nicht auf b (WAR): {G['d']}")
    if not SG.gruende(S[2], S[4]): f.append("e (Anhaengen an x) haengt nicht von c (liest x) ab")
    if len(SG.graph(S)[5]["wartet_auf"]) != 5: f.append("f (Bericht) wartet nicht auf alle")
    if not R["ideal_wand_s"] < R["summe_s"]: f.append(f"ideal {R['ideal_wand_s']} nicht < Summe {R['summe_s']}")
    for x in f: print("FEHLER", x)
    print(f"test_stufen_graph: {len(f)} Fehler"); return 1 if f else 0


if __name__ == "__main__":
    sys.exit(main())
