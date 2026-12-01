"""Test (01.12.2026, Befund KET48): KNEIFKANTEN-FLUT bricht LAUT und SOFORT ab, statt den Rechner einzufrieren; kleine Faelle bleiben bitgleich.
Anlass: Kurzkette 1201p, mindestwand (stl_schreiben) hinterliess 11 995 Null-Volumen-Splitter (Median 0,013 mm dick) -> 19 203 Kneifkanten; kneifkanten_schliessen
vereinigte 19 203 Kloetze mit dem 1,49-Mio.-Dreiecke-Modell (Generator 4,9 GB -> > 10 GB, Deckel) und haette danach Klotz fuer Klotz (Teile-Waechter, je Klotz
eine Vereinigung + Teilezaehlung am Vollmodell, ~0,4 s) Stunden gerechnet; real: 7 GB RAM + 15,5 GB Swap, Rechner eingefroren.
Geprueft:
  1. Schachbrett aus Wuerfeln (Kneifkanten an jeder Beruehrkante) mit Grenze unter der Kantenzahl -> SystemExit mit 'KNEIFKANTEN-FLUT' in der Meldung, ohne Vereinigung.
  2. Gleiches Schachbrett mit Grenze ueber der Kantenzahl -> Netz bitgleich zur Rechnung ohne Grenze (Grenze aendert keine Gestalt).
  3. bauteile setzt die glibc-Arenen-Zahl (MALLOC_ARENEN, Speicher-Zersplitterung der manifold-Threads) und ein STL aus stl_schreiben ist bitgleich mit/ohne
     (Kind-Prozesse, RCPARK_MALLOC_ARENEN=0 = glibc-Standard)."""
import os, sys, subprocess, hashlib, tempfile
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import numpy as np

FEHLER = []
def pruef(ok, text):
    print(("OK   " if ok else "ROT  ") + text, flush=True)
    if not ok: FEHLER.append(text)

def schachbrett(n=4):
    from manifold3d import Manifold as M
    k = None
    for i in range(n):
        for j in range(n):
            if (i + j) % 2: continue
            c = M.cube((1.0, 1.0, 1.0)).translate((float(i), float(j), 0.0)); k = c if k is None else k + c
    return k

def netz(m):
    me = m.to_mesh(); return hashlib.sha1(np.asarray(me.vert_properties).tobytes() + np.asarray(me.tri_verts).tobytes()).hexdigest()

if len(sys.argv) > 1 and sys.argv[1] == "kind":                      # Kind-Prozess fuer 3.: STL schreiben, Pruefsumme ausgeben
    import bauteile as BT
    from manifold3d import Manifold as M
    k = M.cube((6.0, 5.0, 12.0)) + M.cylinder(14.0, 1.2, 1.2, 64).translate((7.0, 2.0, 0.0)) + schachbrett(4).translate((0.0, 0.0, 12.0))
    for i in range(6): k = k - M.cube((0.6, 2.0, 1.0)).translate((1 + 0.8 * i, -0.5, 3 + (i % 2)))
    with tempfile.TemporaryDirectory() as td:
        d = os.path.join(td, "t.stl"); BT.stl_schreiben(k.scale((10.0, 10.0, 10.0)), d)
        print("ARENEN", BT.MALLOC_ARENEN, "SHA", hashlib.sha1(open(d, "rb").read()).hexdigest(), flush=True)
    sys.exit(0)

import bauteile as BT
k = schachbrett(4)
# 1. Flut: Grenze kleiner als die Kneifkantenzahl -> lauter Abbruch
try:
    os.environ["RCPARK_KNEIF_FLUT_MAX"] = "2"
    BT.kneifkanten_schliessen(k, r=0.05)
    pruef(False, "1. Flut (Grenze 2) bricht ab - lief stattdessen durch")
except SystemExit as e:
    pruef("KNEIFKANTEN-FLUT" in str(e), "1. Flut (Grenze 2) -> SystemExit mit KNEIFKANTEN-FLUT (%s)" % str(e)[:120])
finally:
    os.environ.pop("RCPARK_KNEIF_FLUT_MAX", None)
# 2. kleine Zahl: bitgleich mit und ohne Grenze
a = netz(BT.kneifkanten_schliessen(k, r=0.05))
os.environ["RCPARK_KNEIF_FLUT_MAX"] = "100000"; b = netz(BT.kneifkanten_schliessen(k, r=0.05)); os.environ.pop("RCPARK_KNEIF_FLUT_MAX")
pruef(a == b, "2. unter der Grenze bitgleich (%s / %s)" % (a[:10], b[:10]))
# 3. Arenen-Grenze: gesetzt, STL bitgleich zu glibc-Standard
def kind(env):
    r = subprocess.run([sys.executable, os.path.abspath(__file__), "kind"], capture_output=True, text=True, env=dict(os.environ, **env))
    z = [l for l in r.stdout.splitlines() if l.startswith("ARENEN")]
    return z[0].split() if z else ["?", "?", "?", r.stderr[-300:]]
s0, s2 = kind({"RCPARK_MALLOC_ARENEN": "0"}), kind({})
pruef(s2[1] not in ("0", "?"), "3a. bauteile begrenzt die glibc-Arenen (MALLOC_ARENEN=%s)" % s2[1])
pruef(s0[2] == s2[2] == "SHA" and s0[3] == s2[3],"3b. STL bitgleich glibc-Standard / begrenzt (%s / %s)" % (s0[3][:12], s2[3][:12]))
print("ERGEBNIS:", "ALLES GRUEN" if not FEHLER else "%d ROT" % len(FEHLER))
sys.exit(1 if FEHLER else 0)
