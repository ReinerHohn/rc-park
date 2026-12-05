#!/usr/bin/env python3
"""test_endmodell_zone_u.py - endmodell_tor misst die ZONE DES ELEMENTS, nicht das ganze Wandband (TOR88, 05.12.2026).
Befund (Schwabentor, Kette auto12050603): Element 'Fenster Fassade f03 u 0.93..1.14 z 28.79..31.04' (Schlitz 0,21 m breit) wurde als Zone fenster_f03_z288-310 mit u -5,1..6,7
(ganzes Wandband f03, 11,8 m) gemessen, weil zonen_ableiten u nur aus den Feldern u0/u1 las, nicht aus dem Elementtext. Das Urteil haengte an einem von 4 Fotos
(Praezision 0,569 -> 0,379; ueber 8 Laeufe 0,485..0,673).
Soll:
 1. u aus dem Elementtext 'u A..B' (Rand U_RAND), Felder u0/u1 haben Vorrang, ohne beides = Fallback ganze Fassade MIT u_quelle = 'fassade_ganz' (sichtbar).
 2. Mehrere Fassaden / Schreibweisen (Komma, '-', 'bis', negatives u) in einem Lauf.
 3. Bestand: eingefrorener Kasten mit falschem Zuschnitt (ganzes Band) wird neu zugeschnitten (Meldung, kein RUECKSCHRITT gegen den alten Kasten); gleich zugeschnittene
    und Fallback-Zonen bleiben eingefroren (Gegenprobe).
 4. Quelltext: main meldet Fallback + Neuzuschnitt; kein Einzelfall-Literal in element_u_bereich."""
import sys, os, json, re, inspect
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
from pfade import temp_ordner
fehler = []
def fail(m): fehler.append(m); print("FEHLER:", m)
import endmodell_tor as ET
if not hasattr(ET, "element_u_bereich") or not hasattr(ET, "zonen_neu_zugeschnitten"): print("FEHLER: element_u_bereich/zonen_neu_zugeschnitten fehlen"); sys.exit(1)

od = temp_ordner("zone_u_"); daten = temp_ordner("zone_u_daten_"); os.makedirs(os.path.join(daten, "fassade"))
FA = [dict(id="f03", o=[-1.55, 21.22], d=[-0.999, -0.041], n=[-0.041, 0.999], u=[-5.1, 6.67]), dict(id="f01", o=[-7.94, 14.90], d=[0.044, -0.999], n=[-0.999, -0.044], u=[-6.05, 5.98])]
json.dump(dict(fassaden=FA), open(os.path.join(daten, "fassade", "fassaden.json"), "w"))
EL = [dict(seite="wand", element="Fenster Fassade f03 u 0.93..1.14 z 28.79..31.04: Form aus Einzelfoto-Mehrheit"),                 # Text mit Punkt (Schwabentor #105)
      dict(seite="wand", element="Band f01 z 17.18-17.56 m, u 0.45..2.33"),                                                     # Text hinter dem z-Bereich
      dict(seite="wand", element="Fenster Fassade f01 z 18.93..19.53 u -4,21 bis -3,45"),                                       # Komma + 'bis' + negatives u
      dict(seite="wand", element="Gesims Fassade f03 z 11.04..11.97", u0=-2.0, u1=3.0),                                         # Felder haben Vorrang
      dict(seite="wand", element="Kranz Fassade f01 z 22.0..23.0")]                                                             # kein u: Fallback
json.dump(EL, open(os.path.join(od, "elemente.json"), "w"))
Z = ET.zonen_ableiten(od, daten, (-10.0, 7.0, 6.0, 25.0), 52.8)
def z_(fragment): return [(n, e) for n, e in Z.items() if fragment in n]
n, e = z_("fenster_f03_z288")[0]
if not (abs(e["geo"]["u0"] - (0.93 - ET.U_RAND)) < 1e-9 and abs(e["geo"]["u1"] - (1.14 + ET.U_RAND)) < 1e-9 and e.get("u_quelle") == "text"):
    fail(f"1. Schlitz f03: u {e['geo']['u0']:.2f}..{e['geo']['u1']:.2f} ({e.get('u_quelle')}) statt 0,83..1,24 aus dem Text")
n, e = z_("band_f01_z172")[0]
if not (abs(e["geo"]["u0"] - 0.35) < 1e-9 and abs(e["geo"]["u1"] - 2.43) < 1e-9): fail(f"2. Band f01: u {e['geo']['u0']}..{e['geo']['u1']}")
n, e = z_("fenster_f01_z189")[0]
if not (abs(e["geo"]["u0"] - (-4.31)) < 1e-9 and abs(e["geo"]["u1"] - (-3.35)) < 1e-9): fail(f"2. Fenster f01 'u -4,21 bis -3,45': u {e['geo']['u0']}..{e['geo']['u1']}")
n, e = z_("gesims_f03")[0]
if not (e["geo"]["u0"] == -2.0 and e["geo"]["u1"] == 3.0 and e.get("u_quelle") == "feld"): fail("1. Felder u0/u1 verloren den Vorrang")
n, e = z_("kranz_f01")[0]
if not (e["geo"]["u0"] == -6.05 and e["geo"]["u1"] == 5.98 and e.get("u_quelle") == ET.U_FALLBACK): fail(f"1. Fallback ganze Fassade nicht sichtbar gekennzeichnet ({e.get('u_quelle')})")
# 3. Bestand
alt = lambda g: dict(geo=g, fotos=["a", "b", "c"], f1={"a": 0.5}, seit="2026-12-01_1133")
breit = dict(Z[z_("fenster_f03_z288")[0][0]]["geo"], u0=-5.1, u1=6.67)
B = dict(zonen={z_("fenster_f03_z288")[0][0]: alt(breit),                                                         # falscher Zuschnitt (ganzes Band) -> neu
               z_("gesims_f03")[0][0]: alt(dict(Z[z_("gesims_f03")[0][0]]["geo"])),                              # gleich zugeschnitten -> bleibt
               z_("kranz_f01")[0][0]: alt(dict(Z[z_("kranz_f01")[0][0]]["geo"], u0=-6.0)),                       # Fallback-Zone (u_quelle fassade_ganz) -> bleibt eingefroren
               "dach_scheibe": alt(dict(art="fassade", u0=0, u1=5))})                                            # nicht abgeleitet -> bleibt
B2, neu = ET.zonen_neu_zugeschnitten(B, Z)
if [w["zone"] for w in neu] != [z_("fenster_f03_z288")[0][0]]: fail(f"3. neu zugeschnitten: {[w['zone'] for w in neu]}")
if z_("fenster_f03_z288")[0][0] in B2["zonen"] or len(B2["zonen"]) != 3: fail("3. Bestand ohne den falschen Kasten erwartet, Rest unveraendert")
if not neu or neu[0]["u_alt"] != [-5.1, 6.67] or neu[0]["u_neu"][0] != 0.83: fail(f"3. Meldung u_alt/u_neu: {neu}")
if ET.zonen_neu_zugeschnitten(None, Z) != (None, []): fail("3. Bestand None")
B3, neu3 = ET.zonen_neu_zugeschnitten(B2, Z)
if neu3 or B3 is not B2: fail("3. zweiter Durchlauf meldet erneut (nicht idempotent)")
# 4. Quelltext
code = re.sub(r'""".*?"""', "", "\n".join(l.split("#")[0] for l in inspect.getsource(ET.element_u_bereich).splitlines()), flags=re.S)
if re.search(r"f0\d|schwab|martins|kaufhaus|fenster", code, re.I): fail("4. Einzelfall-Literal in element_u_bereich")
src = open(os.path.join(HIER, "endmodell_tor.py")).read()
if "ENDMODELL u-FALLBACK" not in src or "ENDMODELL ZONE NEU ZUGESCHNITTEN" not in src: fail("4. main meldet Fallback/Neuzuschnitt nicht")
print("ALLE PRUEFUNGEN BESTANDEN" if not fehler else f"{len(fehler)} FEHLER"); sys.exit(1 if fehler else 0)
