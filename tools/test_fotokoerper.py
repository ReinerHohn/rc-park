"""Test (11.12.2026, P-J Wandbrunnen): foto_mass.kreis_aus_strahlen + bauteile.fotokoerper_aus_masstabelle, synthetisch.
  1 Kreis aus Strahlen dreier Kameras (z fest) trifft Mitte/R auf < 1 cm; zu wenig Punkte -> ValueError
  2 Fotokoerper: Kasten + Gesims-Schraege + Zylinder vor einer Wand werden gebaut, Belege mit gueltiger gestalt_quelle (foto_mass_punkte, >= 3 Fotos),
    Rueckseite erreicht die Wand (ein zusammenhaengender Koerper), Masse kommen aus den Protokollen
  3 ROT-Faelle: Protokoll mit 2 Kameras / Fotos uneinig / Teil unter 0,8 mm Druck -> 'NICHT gebaut', Koerper unveraendert
  4 Schritt steht in GESTALT_SCHRITTE (Gestalt-Pflicht greift)"""
import json, os, sys, tempfile
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import foto_mass as FM, bauteile as BT, gestalt_quelle as GQ
from manifold3d import Manifold as M

F = 0
def pruef(b, t):
    global F
    print(("  ok    " if b else "  FEHLER ") + t); F += 0 if b else 1

# 1 Kreis
rng = np.random.default_rng(1); c0, R0, z0 = np.array([-9.0, 19.3]), 1.0, 0.7
kams = [np.array([-14.0, 17.0, 1.7]), np.array([-13.0, 21.5, 1.6]), np.array([-15.0, 19.0, 2.2])]
st = []
for i, C in enumerate(kams):
    blick = np.arctan2(C[1] - c0[1], C[0] - c0[0])
    for a in blick + np.linspace(-1.2, 1.2, 9):
        X = np.array([c0[0] + R0 * np.cos(a), c0[1] + R0 * np.sin(a), z0]) + rng.normal(0, 0.003, 3)
        d = X - C; st.append((f"K{i}", C, d / np.linalg.norm(d)))
k = FM.kreis_aus_strahlen(st, z_fest=z0)
pruef(np.linalg.norm(np.array(k["mitte"]) - c0) < 0.01 and abs(k["R"] - R0) < 0.01, f"(1) Kreis Mitte {np.round(k['mitte'], 3).tolist()} R {k['R']:.3f} (soll -9,19.3 R 1)")
try: FM.kreis_aus_strahlen(st[:3], z_fest=z0); pruef(False, "(1) 3 Punkte -> ValueError")
except ValueError: pruef(True, "(1) zu wenig Punkte -> ValueError")

# 2/3 Fotokoerper
d = tempfile.mkdtemp(prefix="test_fotokoerper_"); mp = os.path.join(d, "messprotokoll"); os.makedirs(mp)
def prot(pid, n=3, u=0.02, **f):
    json.dump(dict(id=pid, beobachtungen=[dict(kamera=f"K-foto{i}") for i in range(n)], unsicherheit_m=u, **f), open(os.path.join(mp, pid + ".json"), "w"))
prot("M-a", P=[-9.0, 19.6, 1.5], z=1.5); prot("M-b", P=[-9.0, 18.6, 1.5], z=1.5)          # Kasten vorn, Wand bei x -8
prot("M-g1", P=[-9.2, 19.8, 1.8], z=1.8); prot("M-g2", P=[-9.2, 18.4, 1.8], z=1.8)        # Gesims weiter vorn
prot("M-k", mitte=[-9.0, 19.1], z=0.7); prot("M-r", P=[-10.0, 19.1, 0.7], z=0.7)
prot("M-2k", n=2, P=[-9.0, 19.6, 1.5], z=1.5); prot("M-un", u=0.6, P=[-9.0, 18.6, 1.5], z=1.5); prot("M-klein", P=[-9.0, 19.55, 1.5], z=1.5)
R_ = lambda p, f: {"p": p, "f": f}
def tabelle(teile):
    p = os.path.join(d, "masstabelle.json"); json.dump(dict(fotokoerper=[dict(name="T", seite="-x", bauart="wandbrunnen", teile=teile)]), open(p, "w")); return p
wand = M.cube((8.0, 6.0, 4.0)).translate((-8.0, 16.0, 0.0))
gut = [dict(name="Kasten", form="prisma", lagen=[dict(z="boden", vorn=[R_("M-a", "P"), R_("M-b", "P")]), dict(z=R_("M-a", "z"), vorn=[R_("M-a", "P"), R_("M-b", "P")])]),
       dict(name="Gesims", form="prisma", lagen=[dict(z=R_("M-a", "z"), vorn=[R_("M-a", "P"), R_("M-b", "P")]), dict(z=R_("M-g1", "z"), vorn=[R_("M-g1", "P"), R_("M-g2", "P")])]),
       dict(name="Trog", form="zylinder", mitte=R_("M-k", "mitte"), rand=R_("M-r", "P"), z0="boden", z1=R_("M-k", "z"))]
k2, bel = BT.fotokoerper_aus_masstabelle(wand, tabelle(gut))
gebaut = [b for b in bel if b.get("rolle") != "nicht_gebaut"]
pruef(len(gebaut) == 3 and all(GQ.beleg_pruefen(b) is None for b in gebaut), f"(2) 3 Teile gebaut, gestalt_quelle gueltig: {[(b['element'], GQ.beleg_pruefen(b)) for b in bel]}")
pruef(all(b["gestalt_quelle"]["werkzeug"] == "foto_mass_punkte" for b in gebaut), "(2) Werkzeug foto_mass_punkte")
bb = np.asarray(k2.bounding_box()); pruef(abs(bb[0] + 10.0) < 0.01 and k2.volume() > wand.volume() + 1.0, f"(2) Trog reicht bis x -10 (R 1 aus Protokoll): {bb[0]:.3f}, Volumen {wand.volume():.1f} -> {k2.volume():.2f}")
pruef(len(k2.decompose()) == 1, f"(2) ein zusammenhaengender Koerper (Rueckseite in der Wand): {len(k2.decompose())} Teile")
pruef(abs(gebaut[1]["lagen"][1]["vorn"][0][0] + 9.2) < 1e-6, "(2) Gesims-Vorderkante aus Protokoll M-g1 (x -9,2)")
for name, teile, soll in (("2 Kameras", [dict(name="K", form="prisma", lagen=[dict(z="boden", vorn=[R_("M-2k", "P"), R_("M-b", "P")]), dict(z=R_("M-a", "z"), vorn=[R_("M-2k", "P"), R_("M-b", "P")])])], "Kameras"),
                          ("uneinig", [dict(name="K", form="prisma", lagen=[dict(z="boden", vorn=[R_("M-a", "P"), R_("M-un", "P")]), dict(z=R_("M-a", "z"), vorn=[R_("M-a", "P"), R_("M-un", "P")])])], "uneinig"),
                          ("unter Mindestmass", [dict(name="K", form="prisma", lagen=[dict(z="boden", vorn=[R_("M-a", "P"), R_("M-klein", "P")]), dict(z=R_("M-a", "z"), vorn=[R_("M-a", "P"), R_("M-klein", "P")])])], "Breite")):
    k3, b3 = BT.fotokoerper_aus_masstabelle(wand, tabelle(teile))
    pruef(abs(k3.volume() - wand.volume()) < 1e-6 and b3 and b3[0].get("rolle") == "nicht_gebaut" and soll in b3[0]["element"], f"(3) ROT {name} -> nicht gebaut: {b3[0]['element'] if b3 else b3}")

# 4 Pflicht
pruef("fotokoerper_aus_masstabelle" in BT.GESTALT_SCHRITTE and getattr(BT.fotokoerper_aus_masstabelle, "gestalt_pflicht", None), "(4) Gestalt-Pflicht-Dekorator aktiv")
import shutil; shutil.rmtree(d)
print("ERGEBNIS:", "alle Pruefungen bestanden" if F == 0 else f"{F} FEHLER"); sys.exit(1 if F else 0)
