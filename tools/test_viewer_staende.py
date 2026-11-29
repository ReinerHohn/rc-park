#!/usr/bin/env python3
"""test_viewer_staende.py - fester Mini-Test (< 1 s, ohne trimesh) fuer tools/viewer_staende.py (28.11.2026):
(1) --stand traegt ein, gleicher Name ersetzt, --weg entfernt, --liste baut nicht; (2) Dreieckszahl aus dem Binaer-STL-Kopf;
(3) Vorlage tools/viewer_v2.tpl.html hat Ueberblenden (u-a/u-b/r-u) und H0-Figur (c-f, 1,75 m).
Laufende Ausgaben werden nach ARCHIV kopiert - im Test auf einen Temp-Ordner umgebogen. Exit 0 = bestanden.
"""
import io, contextlib, json, os, struct, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import viewer_staende as V


def stl(p, n):
    with open(p, "wb") as f: f.write(b"\0" * 80 + struct.pack("<I", n) + b"\0" * 50 * n)


def lauf(*args):
    alt = sys.argv; sys.argv = ["x", *args]
    try:
        with contextlib.redirect_stdout(io.StringIO()): return V.main()
    finally: sys.argv = alt


def main():
    fehler = []
    with tempfile.TemporaryDirectory() as d:
        V.ARCHIV = os.path.join(d, "archiv"); ob = os.path.join(d, "modelle", "probe"); os.makedirs(ob); json.dump({}, open(os.path.join(ob, "objekt.json"), "w"))
        a, b = os.path.join(d, "a.stl"), os.path.join(d, "b.stl"); stl(a, 3); stl(b, 5); aus = os.path.join(d, "v.html"); o = ["--objekt", os.path.join(ob, "objekt.json"), "--aus", aus, "--liste"]
        lauf(*o, "--stand", "A=" + a + "=Bestand", "--stand", "B=" + b)
        L = json.load(open(aus + ".staende.json"))["staende"]
        if [(s["name"], s["dreiecke"]) for s in L] != [("A", 3), ("B", 5)]: fehler.append(f"eintragen {[(s['name'], s['dreiecke']) for s in L]}")
        if not L[0]["pfad"].startswith(V.ARCHIV) or not os.path.exists(L[0]["pfad"]) or not L[0]["herkunft"].startswith("Bestand"): fehler.append(f"einfrieren {L[0]}")
        lauf(*o, "--stand", "A=" + b)                                     # gleicher Name ersetzt, haengt hinten an
        L = json.load(open(aus + ".staende.json"))["staende"]
        if [(s["name"], s["dreiecke"]) for s in L] != [("B", 5), ("A", 5)]: fehler.append(f"ersetzen {[(s['name'], s['dreiecke']) for s in L]}")
        lauf(*o, "--weg", "B"); L = json.load(open(aus + ".staende.json"))["staende"]
        if [s["name"] for s in L] != ["A"]: fehler.append(f"weg {[s['name'] for s in L]}")
        if os.path.exists(aus): fehler.append("--liste hat gebaut")
    t = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "viewer_v2.tpl.html")).read()
    for k in ('id="u-a"', 'id="u-b"', 'id="r-u"', 'id="c-f"', "ueberblenden()", "1.625"):
        if k not in t: fehler.append(f"Vorlage ohne {k}")
    if fehler: print("ROT:", "; ".join(fehler)); return 1
    print("OK viewer_staende: Liste eintragen/ersetzen/entfernen, Einfrieren, Dreieckszahl, Vorlage Ueberblenden + H0-Figur"); return 0


if __name__ == "__main__":
    sys.exit(main())
