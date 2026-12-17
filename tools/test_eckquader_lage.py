#!/usr/bin/env python3
"""test_eckquader_lage.py - fester synthetischer Test (17.12.2026, Plan P-W Eckquader) fuer fassaden_kette.eck_lage_fassade + endmodell_tor.zonen_ableiten.
ANLASS: Finder a76d78c6053d / STL kurz_20261217_164222 beschriftete 4 der 14 groessten Flecken (Schwere 9,2) als 'eckquader_z100-267' / 'eckquader_z311-361'
mit Vermerk 'nur Grundriss-Scheibe' - das Element 'Eckquader Fassade w00 am Wandanfang' trug weder fNN noch u, zonen_ableiten legte die Zone ueber den
GANZEN Grundriss im z-Band. Die Flecken lagen auf Georgsbild-Malerei (Nord), Nachbarhaus (Ost), Christophorus-Malerei (Sued), Ostwand oben - keiner an einer
Ecke. Geprueft:
  (1) eck_lage_fassade: Reliefwand -> passende Fassade (parallel, nah), u-Bereich des Eckstreifens im Fassadenrahmen (auch bei gegenlaeufigem t/d);
      keine parallele/nahe Fassade -> None.
  (2) zonen_ableiten: Element im NEUEN Format (Text '... w00 = f03 ...', Felder u0/u1) -> Fassadenzone mit u aus dem Feld, keine Grundriss-Scheibe;
      ROTE PROBE: altes Format (ohne fNN/u) -> Grundriss-Scheibe (so war es im Lauf).
Werte sind Testgeometrie, kein Objektmass. < 3 s, nur CPU."""
import os, sys, json, tempfile
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import fassaden_kette as FK, endmodell_tor as ET

fehler = []
# Fassade f03: Wand y = 20, Normale +y, u laeuft in -x (d = (-1, 0)), o = (0, 20), u -6..6
F = [dict(id="f03", o=[0.0, 20.0], d=[-1.0, 0.0], n=[0.0, 1.0], u=[-6.0, 6.0]),
     dict(id="f00", o=[5.0, 15.0], d=[0.0, 1.0], n=[1.0, 0.0], u=[-6.0, 6.0])]
# Reliefwand w00 auf derselben Linie, t = (+1, 0) (gegenlaeufig zu d), a = (-6, 20.1), u0 = 0, 12 m breit, px 0.05
Z = dict(a=np.array([-6.0, 20.1, 0.0]), t=np.array([1.0, 0.0, 0.0]), n=np.array([0.0, 1.0, 0.0]), u0=0.0, px=0.05, rel=np.zeros((40, 240), np.float32))
la = FK.eck_lage_fassade(Z, "anfang", 1.5, F)      # Wandanfang x -6..-4.5 -> f03-u = -(x-0) = 4.5..6
le = FK.eck_lage_fassade(Z, "ende", 1.5, F)        # Wandende x 4.5..6 -> u -6..-4.5
if not la or la["fassade"] != "f03" or abs(la["u0"] - 4.5) > 0.01 or abs(la["u1"] - 6.0) > 0.01: fehler.append(f"(1) Wandanfang falsch verortet: {la}")
if not le or le["fassade"] != "f03" or abs(le["u0"] + 6.0) > 0.01 or abs(le["u1"] + 4.5) > 0.01: fehler.append(f"(1) Wandende falsch verortet: {le}")
Zq = dict(Z, a=np.array([-6.0, 23.0, 0.0]))                                    # 3 m vor der Fassade: keine passt
if FK.eck_lage_fassade(Zq, "anfang", 1.5, F) is not None: fehler.append("(1) Wand 3 m neben jeder Fassade trotzdem verortet")
if FK.eck_lage_fassade(dict(Z, n=np.array([1.0, 0.0, 0.0])), "anfang", 1.5, F[:1]) is not None: fehler.append("(1) quer stehende Fassade verortet")

# (2) zonen_ableiten
def zonen(el):
    with tempfile.TemporaryDirectory() as d:
        od = os.path.join(d, "obj"); os.makedirs(os.path.join(od, "audit")); os.makedirs(os.path.join(d, "daten", "fassade"))
        json.dump([el], open(os.path.join(od, "elemente.json"), "w")); json.dump(dict(fassaden=F), open(os.path.join(d, "daten", "fassade", "fassaden.json"), "w"))
        return ET.zonen_ableiten(od, os.path.join(d, "daten"), (-8.0, 10.0, 8.0, 22.0), 40.0)
alt = dict(seite="wand", element="Eckquader Fassade w00 am Wandanfang (z 10.0..26.7, 37 Lagen verzahnt)", eck_z0=10.0, eck_z1=16.7)
neu = dict(alt, element="Eckquader Fassade w00 = f03 am Wandanfang (z 10.0..26.7, 37 Lagen verzahnt)", u0=la["u0"] if la else 0.0, u1=la["u1"] if la else 0.0)
za = zonen(alt); zn = zonen(neu)
if not any(v.get("lage") == ET.LAGE_SCHEIBE for v in za.values()): fehler.append(f"(2) rote Probe: altes Format sollte Grundriss-Scheibe sein: {list(za)}")
zf = [(k, v) for k, v in zn.items() if k.startswith("eckquader")]
if len(zf) != 1 or zf[0][1].get("lage") or zf[0][1].get("fassade") != "f03" or zf[0][1].get("u_quelle") != "feld": fehler.append(f"(2) neues Format nicht verortet: {zn}")
elif not (zf[0][1]["geo"]["u0"] <= 4.5 and zf[0][1]["geo"]["u1"] >= 6.0 and zf[0][1]["geo"]["u1"] - zf[0][1]["geo"]["u0"] < 3.0): fehler.append(f"(2) u-Bereich falsch: {zf[0][1]['geo']}")

print("FEHLER:\n  " + "\n  ".join(fehler) if fehler else "OK test_eckquader_lage: Eckstreifen im Fassadenrahmen verortet, Zone statt Grundriss-Scheibe (rote Probe altes Format = Scheibe)")
sys.exit(1 if fehler else 0)
