"""Test (01.12.2026): bauteile.hohlraum wertet jeden Schnitt sofort aus (RAM-Spitze Generator) und liefert dieselbe Gestalt wie die alte lazy Kette.
Gleiches Volumen (<1e-6 relativ), gleiche Bounding-Box, gleiche Zahl Teile; Dreieckszahl/Reihenfolge duerfen abweichen. Spitze: je Sonde im Kind-Prozess (ru_maxrss)."""
import os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import manifold3d as M
import bauteile as BT

def alt(koerper, d, decke=None, boden=None):                              # unveraenderte lazy Fassung bis 30.11.
    v = koerper; r = d * 0.7071
    for dx, dy in ((d, 0), (-d, 0), (0, d), (0, -d), (r, r), (r, -r), (-r, r), (-r, -r)): v = v ^ koerper.translate((dx, dy, 0.0))
    v = v ^ koerper.translate((0.0, 0.0, -(decke or d))) ^ koerper.translate((0.0, 0.0, boden or d))
    for dx, dy in ((d, 0), (-d, 0), (0, d), (0, -d)):
        for dz in (-0.5 * d, 0.5 * d): v = v ^ koerper.translate((0.7 * dx, 0.7 * dy, dz))
    return v

def koerper():
    k = M.Manifold.cube((6.0, 5.0, 12.0)).translate((0, 0, 0))
    k = k + M.Manifold.cube((8.0, 1.0, 1.0)).translate((-1, 2, 5))        # Auskragung
    k = k + M.Manifold.cylinder(14.0, 1.2, 1.2, 48).translate((7.0, 2.0, 0))
    for i in range(6): k = k - M.Manifold.cube((0.6, 2.0, 1.0)).translate((1 + 0.8 * i, -0.5, 3 + (i % 2)))   # Fenster
    return k

def sonde(modus):
    import resource
    k = koerper(); k.num_tri()
    v = (alt if modus == "alt" else BT.hohlraum)(k, 0.3); n = v.num_tri()
    print(round(v.volume(), 9), v.bounding_box(), len([t for t in v.decompose() if t.volume() > 1e-3]), n, resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)

if len(sys.argv) > 1 and sys.argv[1] in ("alt", "neu"):
    sonde(sys.argv[1]); sys.exit(0)

k = koerper(); k.num_tri()
va, vn = alt(k, 0.3), BT.hohlraum(k, 0.3)
assert va.volume() > 1.0, "Hohlraum leer - Testkoerper falsch"
assert abs(va.volume() - vn.volume()) < 1e-6 * va.volume(), (va.volume(), vn.volume())
assert all(abs(a - b) < 1e-6 for a, b in zip(va.bounding_box(), vn.bounding_box())), "Bounding-Box weicht ab"
echt = lambda v: sorted(round(t.volume(), 6) for t in v.decompose() if t.volume() > 1e-3)   # Nullvolumen-Splitter (4 Dreiecke) filtert aushoehlen ueber min_m3 ohnehin
assert echt(va) == echt(vn), ("Hohlraumteile weichen ab", echt(va), echt(vn))
print("test_hohlraum_schrittweise ok: Volumen %.4f m3 gleich, %d Dreiecke alt / %d neu" % (vn.volume(), va.num_tri(), vn.num_tri()))

# mindestwand scheibenweise == in einem Stueck (Volumen des Schalenbands), 01.12.2026
R = k.translate((0.0, 0.0, 0.0)); R = M.Manifold.cube((5.4, 4.4, 11.4)).translate((0.3, 0.3, 0.3)); solid = k + R; solid.num_tri()
b1 = BT._schalenband(solid, R, 0.12, scheiben=1); b6 = BT._schalenband(solid, R, 0.12, scheiben=6)
assert abs(b1.volume() - b6.volume()) < 1e-6 * max(b1.volume(), 1.0) and b1.volume() > 1e-6, (b1.volume(), b6.volume())
print("test_mindestwand_scheiben ok: Band %.5f m3 gleich bei 1 und 6 Scheiben" % b6.volume())

# kneifkanten_schliessen: Klotz-Vereinigung gesammelt (01.12.2026) - Beruehrkante wird geschlossen, Volumen waechst nur um die Kloetze, kein neues Teil
A = M.Manifold.cube((1.0, 1.0, 1.0)); Bk = M.Manifold.cube((1.0, 1.0, 1.0)).translate((1.0, 1.0, 0.0))     # Beruehrung nur an einer Kante
kk = A + Bk; v0 = kk.volume(); kg = BT.kneifkanten_schliessen(kk, r=0.05, stellen=3, ohne_neue_teile=True)
assert 0 < kg.volume() - v0 < 0.01 and len(kg.decompose()) == 1, (v0, kg.volume(), len(kg.decompose()))
assert abs(BT.kneifkanten_schliessen(kg, r=0.05, stellen=3).volume() - kg.volume()) < 1e-12, "zweiter Lauf muss ohne Kneifkante unveraendert sein"
print("test_kneifkanten_gesammelt ok")

# _zahl_teile == len(decompose()) (01.12.2026, decompose-Bombe in kneifkanten_schliessen)
for ko in (A, A + M.Manifold.cube((1, 1, 1)).translate((3, 0, 0)), A + Bk, A + M.Manifold.cube((1, 1, 1)).translate((3, 0, 0)) + M.Manifold.cube((2, 2, 2)).translate((0, 5, 0))):
    assert BT._zahl_teile(ko) == len(ko.decompose()), (BT._zahl_teile(ko), len(ko.decompose()))
print("test_zahl_teile ok")
