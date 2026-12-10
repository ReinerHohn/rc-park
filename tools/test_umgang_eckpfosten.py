#!/usr/bin/env python3
"""test_umgang_eckpfosten.py - fester Test (10.12.2026, Planschritt P-A, Befund Agent a2774fbf: Umgang-Eckpfosten 0,38 m, innen hohl), synthetisch, venv-seg.

  A. HOHLKAMMER: Turmprisma + bauteile.umgang + aushoehlen (Wand 1,2 mm H0, ein Fenster). Vorher reichte die Erosion von aushoehlen ueber die Schwelle in jeden
     Pfosten (Kammer ~0,16 x 0,10 m im Eckpfosten, Lauf kurz_20261210_143447). Soll: Hohlraum schneidet den Umgang-Zuschlag (MASSIV) nicht, Aussenform gleich
     (Modell + Hohlraum = Koerper ohne Durchbruch), ein Koerper. Rote Probe: MASSIV vor aushoehlen geleert -> Hohlraum im Pfosten (der Test sieht den alten Fehler).
  B. FOTOMASS-LESER: umgang_eckpfosten_lesen ordnet den masstabelle-Eintrag ueber das Seitenpaar der Ecke zu (nicht ueber den Index); < GQ.MIN_FOTOS Fotos oder
     Breite unter Druckmass -> ungenutzt.
  C. EXPLIZITER ECKPFOSTEN: gemessene Kante u 0,15..0,33 -> an der Ecke vorn (u 0,05) kein Material mehr, im Messbereich (u 0,24) Material; die anderen Ecken
     bleiben bytegleich im Volumen (ungemessen = alte Silhouette).
rc 0 = alle bestanden, 1 = Fehler.
"""
import os, sys, json
os.environ.setdefault("SCALE", "87"); os.environ.setdefault("MINMM", "0.8")
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import numpy as np
import bauteile as BT, pfade
from manifold3d import Manifold as M, CrossSection

F = []
def pruef(ok, txt): print(("  ok  " if ok else "  FEHLER ") + txt); (None if ok else F.append(txt))

E = [(0.0, 0.0), (6.0, 0.0), (6.0, 6.0), (0.0, 6.0)]          # Ecke 0 = Seitenpaar -x|-y (Kanten 3 und 0)
Z0, Z1 = 10.0, 11.6
D = 1.2 * 87 / 1000.0


def turm():
    return M.extrude(CrossSection([E]), 13.0)


def bauen(eckpfosten=None, massiv=True):
    BT.DURCH.clear(); BT.HOHL.clear(); BT.MASSIV.clear()
    k = BT.umgang(turm(), E, Z0, Z1, tiefe=0.9, pfosten=3, riegel=0.25, riegel_oben=0.0, eckpfosten=eckpfosten)
    zus = BT.MASSIV[-1]
    if not massiv: BT.MASSIV.clear()                               # rote Probe = Verhalten vor 10.12.
    fen = M.cube((1.0, 1.0, 1.5)).translate((2.5, -0.5, 4.0))       # Fenster in Kante 0 (y = 0)
    kh, n_off, _ = BT.aushoehlen(k, d=D, schnitte=[fen], fenster=[], min_m3=0.1)
    return k, kh, BT.HOHL.get("raum"), zus, fen


print("A. Hohlkammer im Umgang-Zuschlag")
k, kh, raum, zus, fen = bauen()
pruef(raum is not None and raum.volume() > 1.0, "Hohlraum existiert (%.1f m3)" % (raum.volume() if raum is not None else 0))
v_in = (raum ^ zus).volume() if raum is not None else 0.0
pruef(v_in < 1e-6, "Hohlraum im Umgang-Zuschlag (Pfosten/Schwelle/Eckpfosten) %.6f m3 (Soll 0)" % v_in)
diff = ((k - fen) - (kh + raum)).volume(); ueber = (kh - k).volume()
pruef(abs(diff) < 1e-3 and ueber < 1e-3, "Aussenform gleich: (Koerper - Fenster) - (Modell + Hohlraum) %.5f m3, Modell ausserhalb Koerper %.5f m3" % (diff, ueber))
pruef(len(kh.decompose()) == 1, "ein Koerper (%d)" % len(kh.decompose()))
_, _, raum_alt, zus_alt, _ = bauen(massiv=False)
v_alt = (raum_alt ^ zus_alt).volume()
pruef(v_alt > 1e-3, "rote Probe: ohne MASSIV liegt Hohlraum im Zuschlag (%.4f m3) - Test sieht den alten Fehler" % v_alt)

print("B. Fotomass-Leser (masstabelle konstanten.umgang_eckpfosten)")
T = pfade.temp_ordner("umgang_eckpfosten_")
os.makedirs(os.path.join(T, "obj", "audit"), exist_ok=True); datei = os.path.join(T, "obj", "audit", "umgang_auto.json")
def mt(eintrag):
    json.dump(dict(konstanten=dict(umgang_eckpfosten=eintrag)), open(os.path.join(T, "obj", "masstabelle.json"), "w"))
mt({"-x|-y": {"-y": dict(u=[0.15, 0.33], fotos=4)}})
ep, z = BT.umgang_eckpfosten_lesen(datei, E)
pruef(ep is not None and ep[0] == {0: (0.15, 0.33)} and all(v is None for v in ep[1:]), "Ecke -x|-y -> Index 0, Kante 0 (-y): %s | %s" % (ep, z))
ep_r, _ = BT.umgang_eckpfosten_lesen(datei, E[1:] + E[:1])          # Ecken rotiert: dieselbe Ecke steht jetzt an Index 3
pruef(ep_r is not None and ep_r[3] == {3: (0.15, 0.33)}, "Zuordnung ueber Seitenpaar, nicht Index: %s" % ep_r)
mt({"-x|-y": {"-y": dict(u=[0.15, 0.33], fotos=2)}})
ep2, z2 = BT.umgang_eckpfosten_lesen(datei, E)
pruef(ep2 is None and "verworfen" in z2, "2 Fotos < MIN_FOTOS -> ungenutzt (%s)" % z2)
mt({"-x|-y": {"-y": dict(u=[0.15, 0.19], fotos=5)}})
ep3, z3 = BT.umgang_eckpfosten_lesen(datei, E)
pruef(ep3 is None, "Breite 0,04 m unter Druckmass -> ungenutzt (%s)" % z3)

print("C. Expliziter Eckpfosten an der gemessenen Ecke")
k_alt = BT.umgang(turm(), E, Z0, Z1, tiefe=0.9, pfosten=3, riegel=0.25, riegel_oben=0.0); BT.MASSIV.clear()
k_neu = BT.umgang(turm(), E, Z0, Z1, tiefe=0.9, pfosten=3, riegel=0.25, riegel_oben=0.0, eckpfosten=[{0: (0.15, 0.33)}, None, None, None]); BT.MASSIV.clear()
zm = 0.5 * (Z0 + 0.25 + Z1)
def voll(kk, x, y): return (kk ^ M.cube((0.04, 0.04, 0.04)).translate((x - 0.02, y - 0.02, zm))).volume() > 1e-6
pruef(voll(k_alt, 0.05, -0.02) and not voll(k_neu, 0.05, -0.02), "u 0,05 vorn: alt Material, neu frei (Ecke offen wie im Foto)")
pruef(voll(k_neu, 0.24, -0.02) and voll(k_neu, 0.24, 0.25), "u 0,24: neu Material (Pfosten vorn und in der Tiefe)")
pruef(voll(k_neu, 0.24, -0.05) and voll(k_neu, 0.24, 0.27), "ungemessene Kante -x: Silhouette entlang -x bleibt y -0,08..0,30 (Punkte y -0,05 / 0,27)")
box = M.cube((1.2, 1.2, 3.0)).translate((5.4, 5.4, 9.5))
va, vn = (k_alt ^ box).volume(), (k_neu ^ box).volume()
pruef(abs(va - vn) < 1e-9, "andere Ecke (+x|+y) unveraendert: %.6f / %.6f m3" % (va, vn))

print("FEHLER: %d" % len(F) if F else "alle bestanden")
sys.exit(1 if F else 0)
