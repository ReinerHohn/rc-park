#!/usr/bin/env python3
"""test_relief_lage.py - fester synthetischer Test (17.12.2026, Plan P-W Feinrelief) fuer fassaden_kette.wand_lage_fassade + endmodell_tor.zonen_ableiten.
ANLASS: Finder a76d78c6053d / STL kurz_20261217_164222: 22 Flecken (6 der groessten, Schwere ~11 von 65) hiessen 'feinrelief_z0-100' mit Vermerk
'nur Grundriss-Scheibe' - das Element 'Feinrelief Fassade w00 aus Einzelfotos (Feld u 0.1..7.6, z 0.0..10.0)' nannte nur die Reliefwand w00 (kein fNN),
zonen_ableiten legte die Zone ueber den GANZEN Grundriss z 0..10 (Durchfahrt innen, Nord-Galerie, Nachbarhaus West), die Feinreliefs w01..w07 blieben
als 'Zonenname schon vergeben' ungemessen. Gleiche Klasse wie Eckquader (test_eckquader_lage.py) und G5 Ortsteine.
Geprueft:
  (1) wand_lage_fassade: Wand-u-Bereich -> Fassade + u im Fassadenrahmen (gegenlaeufiges t/d), keine nahe/parallele Fassade -> None.
  (2) zonen_ableiten: drei Reliefwaende auf EINER Fassade (neues Format '= f00' + u0/u1) -> drei Fassadenzonen, keine Scheibe, keine Luecke;
      ROTE PROBE altes Format (nur wNN) -> eine Grundriss-Scheibe + 2 Luecken 'Zonenname schon vergeben' (so war es im Lauf).
Werte sind Testgeometrie, kein Objektmass. < 3 s, nur CPU."""
import os, sys, json, tempfile
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import fassaden_kette as FK, endmodell_tor as ET

fehler = []
# Fassade f00: Wand x = 4, Normale +x, d = (0, 1), o = (4, 15), u -6..6
F = [dict(id="f00", o=[4.0, 15.0], d=[0.0, 1.0], n=[1.0, 0.0], u=[-6.0, 6.0]),
     dict(id="f03", o=[0.0, 21.0], d=[-1.0, 0.0], n=[0.0, 1.0], u=[-6.0, 6.0])]
# Reliefwand w02 auf x = 3.9, t = (0, -1) (gegenlaeufig zu d), a = (3.9, 18), u0 = 0.1, 4.8 m breit
Z = dict(a=np.array([3.9, 18.0, 0.0]), t=np.array([0.0, -1.0, 0.0]), n=np.array([1.0, 0.0, 0.0]), u0=0.1, px=0.02, rel=np.zeros((500, 240), np.float32))
lg = FK.wand_lage_fassade(Z, 0.1, 4.9, F)          # y 17.9..13.1 -> f00-u = y - 15 = -1.9..2.9
if not lg or lg["fassade"] != "f00" or abs(lg["u0"] + 1.9) > 0.01 or abs(lg["u1"] - 2.9) > 0.01: fehler.append(f"(1) Wandbereich falsch verortet: {lg}")
if FK.wand_lage_fassade(dict(Z, a=np.array([7.0, 18.0, 0.0])), 0.1, 4.9, F) is not None: fehler.append("(1) Wand 3 m neben jeder Fassade trotzdem verortet")
if FK.wand_lage_fassade(Z, 0.1, 4.9, F[1:]) is not None: fehler.append("(1) quer stehende Fassade verortet")
if FK.wand_lage_fassade(Z, 2.0, 2.0, F) is not None: fehler.append("(1) leerer Bereich verortet")
ec = FK.eck_lage_fassade(Z, "anfang", 1.0, F)       # Eckquader nutzt dieselbe Abbildung: Wand-u 0.1..1.1 -> y 17.9..16.9 -> u 1.9..2.9
if not ec or abs(ec["u0"] - 1.9) > 0.01 or abs(ec["u1"] - 2.9) > 0.01: fehler.append(f"(1) eck_lage_fassade nach Umbau falsch: {ec}")

def zonen(els):
    L = []
    with tempfile.TemporaryDirectory() as d:
        od = os.path.join(d, "obj"); os.makedirs(os.path.join(od, "audit")); os.makedirs(os.path.join(d, "daten", "fassade"))
        json.dump(els, open(os.path.join(od, "elemente.json"), "w")); json.dump(dict(fassaden=F), open(os.path.join(d, "daten", "fassade", "fassaden.json"), "w"))
        return ET.zonen_ableiten(od, os.path.join(d, "daten"), (-8.0, 8.0, 5.0, 25.0), 50.0, luecken=L), L

alt = [dict(seite="wand", element=f"Feinrelief Fassade {w} aus Einzelfotos (Feld u 0.1..{b:.1f}, z 0.0..10.0)") for w, b in (("w01", 3.6), ("w02", 4.9), ("w03", 3.4))]
U = ((-6.0, -2.6), (-1.9, 2.9), (3.0, 6.3))
neu = [dict(e, element=e["element"].replace(" aus", " = f00 aus"), u0=u[0], u1=u[1]) for e, u in zip(alt, U)]
za, la = zonen(alt); zn, ln = zonen(neu)
if not any(v.get("lage") == ET.LAGE_SCHEIBE for v in za.values()) or sum("schon vergeben" in l["grund"] for l in la) != 2:
    fehler.append(f"(2) rote Probe: altes Format sollte 1 Scheibe + 2 Luecken sein: {list(za)} / {[l['grund'] for l in la]}")
zf = {k: v for k, v in zn.items() if k.startswith("feinrelief")}
if len(zf) != 3 or ln or any(v.get("lage") or v.get("fassade") != "f00" or v.get("u_quelle") != "feld" for v in zf.values()):
    fehler.append(f"(2) neues Format: erwartet 3 Fassadenzonen f00 ohne Luecke: {list(zf)} / {[l['grund'] for l in ln]}")
else:
    us = sorted((v["geo"]["u0"], v["geo"]["u1"]) for v in zf.values())
    if any(abs(a - u[0]) > 0.01 or abs(b - u[1]) > 0.01 for (a, b), u in zip(us, U)): fehler.append(f"(2) u-Bereiche falsch: {us}")

print("FEHLER:\n  " + "\n  ".join(fehler) if fehler else "OK test_relief_lage: Reliefwand im Fassadenrahmen verortet, je Wand eine Zone statt Grundriss-Scheibe (rote Probe altes Format)")
sys.exit(1 if fehler else 0)
