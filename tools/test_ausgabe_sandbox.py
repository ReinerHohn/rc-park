#!/usr/bin/env python3
"""test_ausgabe_sandbox.py - Mini-Test (< 2 s, ohne GPU) fuer tools/ausgabe_sandbox.py (07.12.2026, Raster-Neubau der Uhr-Variante entfaellt).
Prueft: (1) Befehl in der Sandbox schreibt/ueberschreibt (auch ueber .teil + Umbenennen), loescht und legt in Unterordnern an - die echten Ordner bleiben
bitgleich; (2) datei() liefert die geschriebene Fassung, None fuer geloeschte/unberuehrte; geschrieben() listet W/D vollstaendig; (3) Schreiben ausserhalb
der Ordner geht wie sonst durch (Temp/Slots); (4) rc des Befehls kommt durch; (5) verschachtelte Ordner und Pfade mit ',' werden verweigert.
Aufruf: python3 -I tools/test_ausgabe_sandbox.py   (rc 0 gruen; ohne unshare/overlayfs rc 1)
"""
import os, sys
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import ausgabe_sandbox as AS
from pfade import temp_ordner

F = 0


def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F += 1


def main():
    if not AS.verfuegbar(): print("FEHLER: Ausgabe-Sandbox nicht verfuegbar (unshare -rm / overlayfs userxattr)"); return 1
    t = temp_ordner("test_ausgabe_sandbox_"); a, b, frei = (os.path.join(t, n) for n in ("a", "b", "frei"))
    for d in (os.path.join(a, "relief"), b, frei): os.makedirs(d)
    for p, x in ((os.path.join(a, "e.json"), "E"), (os.path.join(a, "relief", "w.npz"), "W"), (os.path.join(a, "weg.json"), "X"), (os.path.join(b, "m.stl"), "S")):
        open(p, "w").write(x)
    vor = {os.path.join(w, n): open(os.path.join(w, n)).read() for d in (a, b) for w, _, fn in os.walk(d) for n in fn}
    arb = os.path.join(t, "arbeit")
    cmd = ["bash", "-c", f"cat {a}/e.json >/dev/null; echo neu > {a}/e.json; echo v > {a}/relief/w.npz; rm {a}/weg.json; mkdir -p {a}/neu/x; echo n > {a}/neu/x/n.txt; "
                         f"echo s > {b}/m.stl.teil; mv {b}/m.stl.teil {b}/m.stl; echo f > {frei}/slot; exit 3"]
    rc, _ = AS.lauf(cmd, [a, b], arb)
    pruef(rc == 3, f"rc des Befehls kommt durch ({rc})")
    nach = {os.path.join(w, n): open(os.path.join(w, n)).read() for d in (a, b) for w, _, fn in os.walk(d) for n in fn}
    pruef(nach == vor, f"echte Ordner unveraendert ({len(nach)} Dateien)")
    pruef(open(AS.datei(arb, [a, b], os.path.join(b, "m.stl"))).read() == "s\n", "datei(): STL-Fassung der Sandbox (ueber .teil + mv)")
    pruef(AS.datei(arb, [a, b], os.path.join(a, "weg.json")) is None and AS.datei(arb, [a, b], os.path.join(b, "nie.stl")) is None, "datei(): geloescht/unberuehrt -> None")
    g = AS.geschrieben(arb, [a, b]); r = lambda p: os.path.realpath(p)
    soll = {r(os.path.join(a, "e.json")): "W", r(os.path.join(a, "relief", "w.npz")): "W", r(os.path.join(a, "weg.json")): "D", r(os.path.join(a, "neu", "x", "n.txt")): "W", r(os.path.join(b, "m.stl")): "W"}
    pruef(g == soll, f"geschrieben(): {sorted((os.path.relpath(k, t), v) for k, v in g.items())}")
    pruef(os.path.exists(os.path.join(frei, "slot")), "ausserhalb der Ordner wird normal geschrieben")
    for falsch, was in (([a, os.path.join(a, "relief")], "verschachtelt"), ([os.path.join(t, "x,y")], "Komma")):
        os.makedirs(falsch[-1], exist_ok=True)
        try: AS.lauf(["true"], falsch, os.path.join(t, "arb2")); pruef(False, f"{was} nicht verweigert")
        except ValueError: pruef(True, f"{was} verweigert")
    AS.aufraeumen(arb); AS.aufraeumen(os.path.join(t, "arb2"))
    print("ERGEBNIS: " + ("alles gruen" if F == 0 else f"{F} FEHLER")); return 1 if F else 0


if __name__ == "__main__": sys.exit(main())
