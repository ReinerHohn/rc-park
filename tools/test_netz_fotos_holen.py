#!/usr/bin/env python3
"""Test netz_fotos_holen (19.11.2026): Suchbegriffe aus objekt.json, Zwischenspeicher je Quelle (frisch = uebersprungen), Trockenlauf ohne Netz."""
import os, sys, json, tempfile, time, io, contextlib, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import netz_fotos_holen as N
b, s = N.suchbegriffe(dict(name="Martinstor", ort="Freiburg im Breisgau, Kaiser-Joseph-Strasse", bildquellen=dict(commons=dict(suchen=["Martinstor Freiburg", "martinstor"]))))
assert b == ["Martinstor Freiburg im Breisgau", "Martinstor", "Martinstor Freiburg"] and s == "Freiburg im Breisgau", (b, s)
t = tempfile.mkdtemp(prefix="netz_"); oj = os.path.join(t, "objekt.json"); json.dump(dict(name="Testtor", ort="Teststadt", koordinate_utm=[414127.0, 5316243.0]), open(oj, "w"))
g = N.geo(json.load(open(oj))); assert abs(g[0] - 47.993) < 0.01 and abs(g[1] - 7.849) < 0.01, g
aus = os.path.join(t, "netz"); os.makedirs(aus); json.dump({q: dict(zeit=time.time(), rc=0, bilder=3) for q in ("openverse", "commons_geo", "hochblick")}, open(os.path.join(aus, "netz_stand.json"), "w"))
f = io.StringIO()
with contextlib.redirect_stdout(f): rc = N.main([oj, "--aus", aus])                       # alles frisch -> kein Aufruf, rc 0
assert rc == 0 and f.getvalue().count("uebersprungen") == 3, f.getvalue()
f = io.StringIO()
with contextlib.redirect_stdout(f): rc = N.main([oj, "--aus", aus, "--neu", "--trocken"])
o = f.getvalue(); assert rc == 0 and "openverse_holen.py" in o and "--lat 47.99" in o and "online_ansichten_holen.py" in o and "Teststadt Luftbild" in o, o
assert "GLEICHZEITIG je Dienst: openverse || commons_geo -> hochblick ; danach openverse-Rest" in o, o
f = io.StringIO()
with contextlib.redirect_stdout(f): rc = N.main([oj, "--aus", aus, "--neu", "--trocken", "--nacheinander"])
assert rc == 0 and "GLEICHZEITIG" not in f.getvalue() and "openverse_holen.py" in f.getvalue()
# 20.11.2026: verschiedene Dienste gleichzeitig, gleicher Dienst nacheinander. Die Befehle werden durch kurze Schlaefer ersetzt, die Beginn und Ende mitschreiben.
zl = os.path.join(t, "zeiten.txt"); echt = N.befehle
N.befehle = lambda a, *r: {q: ["bash", "-c", 'echo "$0$1 A $(date +%s.%N)" >> ' + zl + '; sleep 0.5; echo "$0$1 E $(date +%s.%N)" >> ' + zl + '; echo "ausgabe von $0$1"', q] for q in ("openverse", "commons_geo", "hochblick")}
def zeiten():
    z = {}
    for l in open(zl).read().splitlines(): n, w, s_ = l.split(); z.setdefault(n, {})[w] = float(s_)
    os.remove(zl); return z
f = io.StringIO()
with contextlib.redirect_stdout(f): rc = N.main([oj, "--aus", aus, "--neu"])
o = f.getvalue(); z = zeiten(); ov1, ov2, cg, hb = z["openverse--ohne-wikimedia"], z["openverse"], z["commons_geo"], z["hochblick"]
assert rc == 0 and ov1["A"] < cg["E"] and cg["A"] < ov1["E"], "openverse (ohne Wikimedia) und commons_geo muessen sich ueberlappen: " + str(z)
assert cg["E"] <= hb["A"] and hb["E"] <= ov2["A"] and ov1["E"] <= ov2["A"], "gleicher Dienst (Wikimedia) nie gleichzeitig: " + str(z)
assert o.index("--- openverse") < o.index("ausgabe von openverse--ohne-wikimedia") < o.index("zweiter Durchgang") < o.index("--- commons_geo") < o.index("ausgabe von commons_geo") < o.index("--- hochblick") < o.index("NETZFOTOS:"), o
st = json.load(open(os.path.join(aus, "netz_stand.json"))); assert all(st[q]["rc"] == 0 for q in ("openverse", "commons_geo", "hochblick")) and "3 von 3 Quellen erreicht" in o, (st, o)
f = io.StringIO()
with contextlib.redirect_stdout(f): rc = N.main([oj, "--aus", aus, "--neu", "--nacheinander"])
z = zeiten(); assert rc == 0 and sorted(z) == ["commons_geo", "hochblick", "openverse"] and z["openverse"]["E"] <= z["commons_geo"]["A"] and z["commons_geo"]["E"] <= z["hochblick"]["A"], z
assert "3 von 3 Quellen erreicht" in f.getvalue() and "---" not in f.getvalue()
N.befehle = echt
shutil.rmtree(t); print("ok netz_fotos_holen")
