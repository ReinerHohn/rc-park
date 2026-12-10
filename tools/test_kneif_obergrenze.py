"""test_kneif_obergrenze.py - kneifkanten_schliessen hat eine ABSOLUTE Klotz-Obergrenze und meldet, was es deshalb offen laesst (10.12.2026). Sekunden, < 300 MB, ohne GPU.
Anlass: Befund Kasten Nordkonsole (Finder kurz_20261210_004631 #23/#43): Verdacht, dass kneifkanten_schliessen (stl_schreiben, r 0,25 mm) ueber 6 Runden x 1,5 und den
Teile-Waechter x 4 Kloetze bis 0,25 x 1,5^5 x 4 = 7,6 mm Druck = 0,66 m echt setzt - ohne Grenze ein Kasten in Bauteilgroesse ohne Fotobeleg.
Verwandt: tools/test_kneif_flut.py (Flut-Abbruch), tools/test_hohlraum_schrittweise.py (Teile-Waechter).
Geprueft:
  1. Obergrenze unter dem Start-r: kein Klotz, Koerper unveraendert, Kneifkanten als 'weggelassen (Obergrenze)' gezaehlt und mit Ort gemeldet (sichtbar, nicht still).
  2. Viele Varianten (Wuerfelpaare an Kante in x/y/z-Richtung, Groessen 1/10/100, Schachbrett): jedes benutzte r <= r_max; Standard r_max = KNEIF_R_MAX_FAKTOR x r.
  3. Gegenprobe: ohne Kneifkante bleibt der Koerper bitgleich, Bericht 0 weggelassen; unter der Grenze schliesst er wie bisher (offen_ende 0).
  4. Umgebung RCPARK_KNEIF_R_MAX ueberschreibt; Quelltext ohne Einzelfall-Literale (keine Orts-/Wandnamen)."""
import os, sys, re, inspect, hashlib
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import numpy as np
from manifold3d import Manifold as M
import bauteile as BT

FEHLER = []
def pruef(ok, text):
    print(("OK   " if ok else "ROT  ") + text, flush=True)
    if not ok: FEHLER.append(text)

def netz(m):
    me = m.to_mesh(); return hashlib.sha1(np.asarray(me.vert_properties).tobytes() + np.asarray(me.tri_verts).tobytes()).hexdigest()

def paar(s, achse):
    """Zwei Wuerfel der Kante s, die sich nur an EINER Kante beruehren (Kneifkante parallel zu 'achse')."""
    a = M.cube((s, s, s)); d = [s, s, s]; d[achse] = 0.0
    return a + M.cube((s, s, s)).translate(tuple(d))

def schliessen(k, **kw):
    rep = {}
    try: out = BT.kneifkanten_schliessen(k, bericht=rep, **kw)
    except TypeError as e: pruef(False, f"kneifkanten_schliessen kennt bericht/r_max nicht ({e})"); return k, None
    return out, rep

# 1. Obergrenze unter dem Start-r
k = paar(10.0, 2); out, rep = schliessen(k, r=0.25, r_max=0.1, stellen=3)
if rep is not None:
    pruef(netz(out) == netz(k), "1. r_max < r: Koerper unveraendert (kein Klotz)")
    pruef(rep.get("weggelassen_obergrenze", 0) >= 1 and rep.get("orte_obergrenze"), f"1. Kneifkante als weggelassen (Obergrenze) gemeldet: {rep.get('weggelassen_obergrenze')} Ort(e) {str(rep.get('orte_obergrenze'))[:60]}")
    pruef(rep.get("offen_ende", 0) >= 1, f"1. offene Kneifkanten am Ende sichtbar: {rep.get('offen_ende')}")

# 2. Varianten: jedes benutzte r <= r_max, Standard-Grenze = Faktor x r
n_var = 0
for s in (1.0, 10.0, 100.0):
    for ax in (0, 1, 2):
        r0 = 0.02 * s; out, rep = schliessen(paar(s, ax), r=r0, stellen=4)
        if rep is None: break
        n_var += 1
        rm = BT.KNEIF_R_MAX_FAKTOR * r0
        pruef(abs(rep["r_max"] - rm) < 1e-9 and all(x <= rm + 1e-9 for x in rep["r_benutzt"]), f"2. s {s:g} Achse {ax}: r_max {rep['r_max']:.4g} = {BT.KNEIF_R_MAX_FAKTOR:g} x r, benutzt {rep['r_benutzt']}")
        pruef(out.volume() - paar(s, ax).volume() <= 8 * rm ** 2 * (s + 2 * rm) + 1e-9, f"2. s {s:g} Achse {ax}: Volumenzuwachs {out.volume() - paar(s, ax).volume():.4g} <= Klotz bei r_max")
sb = None
for i in range(3):
    for j in range(3):
        if (i + j) % 2 == 0: c = M.cube((1.0, 1.0, 1.0)).translate((float(i), float(j), 0.0)); sb = c if sb is None else sb + c
out, rep = schliessen(sb, r=0.05)
if rep is not None:
    n_var += 1; pruef(rep["offen_ende"] == 0 and rep["weggelassen_obergrenze"] == 0, f"2./3. Schachbrett unter der Grenze wie bisher geschlossen (offen {rep['offen_ende']}, weggelassen {rep['weggelassen_obergrenze']})")
pruef(n_var >= 10, f"2. Varianten gerechnet: {n_var}")

# 3. Gegenprobe ohne Kneifkante
k = M.cube((5.0, 5.0, 5.0)); out, rep = schliessen(k, r=0.25, stellen=3)
if rep is not None: pruef(netz(out) == netz(k) and rep["weggelassen_obergrenze"] == 0 and rep["offen_ende"] == 0, "3. Wuerfel ohne Kneifkante bitgleich, 0 weggelassen")

# 4. Umgebung + Quelltext
os.environ["RCPARK_KNEIF_R_MAX"] = "0.01"
try:
    out, rep = schliessen(paar(10.0, 0), r=0.25, stellen=3)
    if rep is not None: pruef(rep["r_max"] == 0.01 and rep["weggelassen_obergrenze"] >= 1, f"4. RCPARK_KNEIF_R_MAX ueberschreibt (r_max {rep['r_max']})")
finally: os.environ.pop("RCPARK_KNEIF_R_MAX", None)
src = re.sub(r'"""[\s\S]*?"""', "", re.sub(r"#.*", "", inspect.getsource(BT.kneifkanten_schliessen) + (inspect.getsource(BT.kneif_r_max) if hasattr(BT, "kneif_r_max") else "")))   # Code ohne Kommentare/Docstrings (Historie nennt Orte)
pruef(not re.search(r"w0\d|schwabentor|konsole|nord", src, re.I), "4. Quelltext ohne Wand-/Objekt-/Bauteilnamen")

# 5. GRENZE NACH WIRKUNG (10.12.2026, Folgeauftrag Kurzkette 030824: absolute Grenze liess 4 statt 2 Kneifkanten offen): Kneifkante zwischen zwei Hohlraeumen
#    im Koerper. Duenne Schlitze (Klotz liegt fast ganz im Koerper, Zusatzvolumen 2 w r L klein) -> trotz r > r_max geschlossen; dicke Hohlraeume (Klotz fuellt
#    sichtbar auf = Kasten-Klasse) -> offen + gemeldet. Mass: Zusatzvolumen <= (2 r_max)^3.
def schlitze(w):
    return M.cube((4.0, 4.0, 3.0)).translate((-2.0, -2.0, -1.0)) - M.cube((w, 1.0, 1.0)).translate((-w, 0.0, 0.0)) - M.cube((1.0, w, 1.0)).translate((0.0, -w, 0.0))
for w_, soll_zu in ((0.01, True), (0.5, False)):
    k = schlitze(w_); out, rep = schliessen(k, r=0.25, stellen=4, r_max=0.1, ohne_neue_teile=True)
    if rep is None: continue
    zuw = out.volume() - k.volume()
    if soll_zu: pruef(rep["offen_ende"] == 0 and 0 < zuw <= 8 * 0.1 ** 3 + 1e-9, f"5. duenne Schlitze w {w_}: Klotz im Koerper geschlossen trotz r > r_max (offen {rep['offen_ende']}, Zusatz {zuw:.4g} <= {8 * 0.1 ** 3:.4g})")
    else: pruef(zuw <= 8 * 0.1 ** 3 + 1e-9 and rep["weggelassen_obergrenze"] >= 1, f"5. dicke Hohlraeume w {w_}: kein sichtbarer Auffuell-Klotz (Zusatz {zuw:.4g}), gemeldet {rep['weggelassen_obergrenze']}")

print("ERGEBNIS test_kneif_obergrenze:", "ROT " + str(len(FEHLER)) if FEHLER else "alle bestanden")
sys.exit(1 if FEHLER else 0)
