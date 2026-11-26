#!/usr/bin/env python3
"""test_galerie_knaggen_pfosten.py - fester Test (26.11.2026) fuer ebenen_masse.knaggen_pfosten (Galerie-Pfosten aus Kanten + Knaggen).
Verwandt/Vorlaeufer: tools/test_vorbau_pfosten.py, tools/test_vorbau_keine_treppe.py.
Befund: Fotozaehlung Schwabentor 1122 (Fotos 113312, 113231, 113337: 3 Pfosten auf dem Holm unter dem Vordach, 6 Streben), Kette 1122zj zaehlte 4:
Kanten-Pfosten -3,57 / 0,33 / 4,24 + Phantom -2,87 aus der Eckknagge u -3,42..-2,32 (Mitte 0,7 m neben dem Eckpfosten, alte Regel 'Mitte < 0,6 m').
  1. ROTE PROBE: alte Regel (Abstand zur Knaggenmitte < 0,6) auf den Lauf-Werten -> 4 Pfosten.
  2. knaggen_pfosten auf denselben Werten -> 3 Pfosten (-3,57 / 0,33 / 4,24), keine 'Knagge im Bruestungsfeld'.
  3. Mittelpfosten ohne Kantenpunkte (1122w): Knagge in der Feldmitte, Pfosten nur an den Enden -> Pfosten aus der Knagge ergaenzt.
Werte = Testgeometrie aus dem Laufprotokoll (vorbauten_auto.json 1122zj), kein Sollmass im Code. < 1 s."""
import os, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import ebenen_masse as EM

F = []
PF = [dict(u=-3.57, breite=None, punkte=826), dict(u=0.33, breite=None, punkte=879), dict(u=4.24, breite=0.22, punkte=1301)]
KN = [dict(u0=-3.42, u1=-2.32, punkte=386), dict(art="kopfband", u0=-0.12, u1=0.33, punkte=769), dict(art="kopfband", u0=0.33, u1=0.83, punkte=769),
      dict(u0=3.78, u1=4.28, punkte=202)]


def alt(pf, kn):                                   # Regel bis 26.11.2026 (ebenen_masse.main, Knaggenmitte < 0,6 m)
    out = [dict(p) for p in pf]
    for k in kn:
        um = 0.5 * (k["u0"] + k["u1"])
        if not any(abs(p["u"] - um) < 0.6 for p in out): out.append(dict(u=round(um, 2), quelle="Knagge im Bruestungsfeld"))
    return sorted(out, key=lambda p: p["u"])


a = alt(PF, KN)
if len(a) != 4: F.append(f"1. rote Probe: alte Regel sollte den Phantompfosten erzeugen (4), gibt {len(a)}")
if not hasattr(EM, "knaggen_pfosten"): F.append("2. ebenen_masse.knaggen_pfosten fehlt (alte Regel inline: 4 statt 3 Pfosten)")
else:
    n = EM.knaggen_pfosten(PF, KN)
    if [p["u"] for p in n] != [-3.57, 0.33, 4.24]: F.append(f"2. Pfosten {[p['u'] for p in n]} statt [-3.57, 0.33, 4.24] (Eckknagge am Eckpfosten ist kein Pfosten)")
    m = EM.knaggen_pfosten([dict(u=-3.5, breite=None, punkte=50), dict(u=4.2, breite=None, punkte=60)], [dict(u0=0.1, u1=0.6, punkte=40)])
    if len(m) != 3 or m[1].get("quelle") != "Knagge im Bruestungsfeld" or abs(m[1]["u"] - 0.35) > 1e-6: F.append(f"3. Mittelpfosten aus Knagge fehlt: {m}")
if F: print("FEHLER test_galerie_knaggen_pfosten:", "; ".join(F)); sys.exit(1)
print("OK test_galerie_knaggen_pfosten: Eckknagge am Eckpfosten kein Phantompfosten (3 statt 4), Mittelpfosten aus Knagge bleibt")
