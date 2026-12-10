#!/usr/bin/env python3
"""test_endmodell_zone_teile.py - Zone eines Elements aus der LAGE SEINER TEILE statt ganzer Wandbreite (Planschritt G5, 09.12.2026), < 2 s, CPU.
Befund (Kurzkette kurz_20261209_213122, Abweichungsfinder): Flecken #5 (Sued, Georgsbild-Malerei, Wandmitte), #7 (Sued, Uhr), #9 (Nord, Fensternische)
trugen das Etikett 'ortsteine_f0x_*', obwohl die Ortsteine an der Turmecke sitzen und im Foto richtig liegen (Rueckprojektion an 4 Fotos).
KLASSE: endmodell_tor.element_u_bereich kannte u nur aus Feldern u0/u1 oder Text 'u A..B'; alle 13 Ortstein-Elemente (und Uhr, Vorbau, Sohlbank,
Balkenkopf) fielen auf U_FALLBACK = ganze Fassadenbreite (12 m). Die Ortstein-Zone deckte so die ganze Wand (Messflaeche 55-76 m2) und
- stahl im Finder (Kasten-Zuordnung, abweichungsfinder.bauteil_beschriftung; auch Wahl im Bauschritt bei S3 element_ids) die Beschriftung von
  allem, was in der Wand kein eigenes Element hat (42 von 97 Befunden lagen in einer Ortstein-Zone),
- zaehlte in der Abdeckungskarte jede Wandkante als 'Ortsteine gemessen' (Sehen-fuer-jedes-Feature ohne Aussage).
Soll (echte Eingaben: tools/testdaten/g5_zone_teile_lauf213122.json):
 1. Ortsteine: u = Eckstreifen [u_ecke .. u_ecke +- max b] zur Wandmitte hin (+ Vorsprung um die Ecke, + U_RAND), u_quelle 'teile';
    Breite <= max b + Vorsprung + 2 U_RAND; alle 13 Kanten an allen 4 Seiten (Nullkontrolle West/Ost gleich behandelt).
 2. Die G5-Flecken #5, #7, #9 liegen in KEINER Ortstein-Zone mehr; #8 (Nord, Steinkante innen) bleibt in der Ortstein-Zone (Gegenprobe).
 3. Andere Teil-Schemata derselben Klasse: Uhr (mitte_u +- d_aussen/2), Vorbau (kasten.u0/u1), Sohlbank (masse[].u0/u1), Balkenkopf (u + teilung).
 4. Gegenprobe: Element ohne Teil-Lage bleibt sichtbar Fallback (fassade_ganz); Felder/Text haben weiter Vorrang.
 5. zonen_neu_zugeschnitten schneidet einen eingefrorenen Ganzwand-Kasten bei u_quelle 'teile' neu zu (Meldung).
 6. Quelltext: kein Einzelfall-Literal in element_u_bereich / element_u_teile."""
import sys, os, json, re, inspect
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import numpy as np
from pfade import temp_ordner
fehler = []
def fail(m): fehler.append(m); print("FEHLER:", m)
import endmodell_tor as ET
if not hasattr(ET, "element_u_teile"): print("FEHLER: endmodell_tor.element_u_teile fehlt (Zone aus der Lage der Teile)")

D = json.load(open(os.path.join(HIER, "testdaten", "g5_zone_teile_lauf213122.json")))
od = temp_ordner("zone_teile_"); daten = temp_ordner("zone_teile_daten_"); os.makedirs(os.path.join(daten, "fassade"))
json.dump(dict(fassaden=D["fassaden"]), open(os.path.join(daten, "fassade", "fassaden.json"), "w"))
EL = D["elemente"] + [dict(seite="wand", element="Kranz Fassade f01 z 22.0..23.0"),                        # ohne Teil-Lage: Fallback bleibt
                      dict(seite="wand", element="Band f00 z 17.18-17.56 m, u 0.45..2.33", masse=[dict(u0=-5.0, u1=5.0)])]   # Text hat Vorrang
json.dump(EL, open(os.path.join(od, "elemente.json"), "w"))
Z = ET.zonen_ableiten(od, daten, (-10.0, 7.0, 6.0, 25.0), 52.8)
FA = {F["id"]: F for F in D["fassaden"]}

# 1. Ortsteine
ort = {n: e for n, e in Z.items() if n.startswith("ortsteine")}
if len(ort) != 13: fail(f"1. {len(ort)} Ortstein-Zonen statt 13")
for e in D["elemente"]:
    if not str(e["element"]).startswith("Ortsteine"): continue
    fa = ET.RX_FASSADE.search(e["element"]).group(1); zb = ET.element_bereich(e, 52.8); nm = f"ortsteine_{fa}_z{ET._dm(zb[0])}-{ET._dm(zb[1])}"
    z = Z.get(nm)
    if not z: fail(f"1. Zone {nm} fehlt"); continue
    g = z["geo"]; ue = [s["u_ecke"] for s in e["ortsteine"]]; bmax = max(s["b"] for s in e["ortsteine"]); vor = float(e.get("vorsprung_m") or 0)
    breite = g["u1"] - g["u0"]; F = FA[fa]
    if z.get("u_quelle") != "teile": fail(f"1. {nm}: u_quelle {z.get('u_quelle')} statt 'teile' (u {g['u0']:.2f}..{g['u1']:.2f})")
    if breite > bmax + vor + 2 * ET.U_RAND + 1e-6 + (max(ue) - min(ue)): fail(f"1. {nm}: Breite {breite:.2f} m > Eckstreifen {bmax + vor + 2 * ET.U_RAND:.2f} m")
    if not (g["u0"] - 1e-6 <= min(ue) - 0 and max(ue) <= g["u1"] + 1e-6): fail(f"1. {nm}: Ecke u {min(ue):.2f}..{max(ue):.2f} nicht in der Zone {g['u0']:.2f}..{g['u1']:.2f}")
    innen = 0.5 * (F["u"][0] + F["u"][1]); mz = 0.5 * (g["u0"] + g["u1"])
    if np.sign(mz - np.mean(ue)) != np.sign(innen - np.mean(ue)): fail(f"1. {nm}: Streifen zeigt nach aussen (Mitte {mz:.2f}, Ecke {np.mean(ue):.2f}, Wandmitte {innen:.2f})")

def in_geo(P, g, rand=0.0):                                    # wie abweichungsfinder.in_geo (Finder nicht importieren: torch)
    o = np.asarray(g["o"][:2], float); q = np.asarray(P, float)[:2] - o; u = q @ np.asarray(g["d"][:2], float); w = q @ np.asarray(g["n"][:2], float)
    return g["u0"] - rand <= u <= g["u1"] + rand and g["w0"] - rand <= w <= g["w1"] + rand and g["z0"] - rand <= P[2] <= g["z1"] + rand
RAND = 0.4                                                     # 0.5 * BUENDEL_M wie abweichungsfinder.abdeckung
B = {b["id"]: b for b in D["befunde"]}
drin = lambda i: sorted(n for n, e in ort.items() if in_geo(B[i]["mitte"], e["geo"], RAND))
# 2. G5-Flecken
for i in (5, 7, 9):
    if drin(i): fail(f"2. Fleck #{i} ({B[i]['seite']}, Wandmitte/Uhr/Fenster) liegt noch in Ortstein-Zone(n) {drin(i)}")
if not drin(8): fail("2. Gegenprobe: Fleck #8 (Nord, Steinkante innen am Eckstreifen) liegt in keiner Ortstein-Zone mehr")
n_drin = sum(1 for i in B if drin(i)); print(f"  Ortstein-Befunde (Kasten-Etikett im Lauf): {len(B)} -> in Ortstein-Zone nach Teil-Lage: {n_drin}")

# 3. andere Teil-Schemata
def zone(prefix):
    L = [(n, e) for n, e in Z.items() if n.startswith(prefix)]
    return L[0] if L else (None, None)
for pre, (a, b) in (("Uhr f01", (-0.192 - 4.978 / 2, -0.192 + 4.978 / 2)), ("Vorbau f00", (-3.82, 4.48)), ("2 Sohlbank", (-2.873, 3.398)), ("Balkenkopf-Reihe f00", (-2.72, -2.72 + 5.79))):
    e = [x for x in D["elemente"] if x["element"].startswith(pre)][0]; F = FA[ET.RX_FASSADE.search(e["element"]).group(1)]
    u0, u1, q = ET.element_u_bereich(e, F)                     # Uhr/Sohlbank haben hier keine Zone (z nur als mitte_z / in masse) - u-Bereich direkt
    if q != "teile" or u0 > a + 1e-6 or u1 < b - 1e-6 or u0 < a - 0.5 or u1 > b + 0.5:
        fail(f"3. {pre}: u {u0:.2f}..{u1:.2f} ({q}) statt {a:.2f}..{b:.2f} aus den Teilen")

# 4. Gegenproben
n, e = zone("kranz_f01")
if not e or e.get("u_quelle") != ET.U_FALLBACK: fail(f"4. Element ohne Teil-Lage nicht mehr sichtbar Fallback ({(e or {}).get('u_quelle')})")
n, e = zone("band_f00")
if not e or e.get("u_quelle") != "text": fail(f"4. Text 'u A..B' verlor den Vorrang vor Teilen ({(e or {}).get('u_quelle')})")

# 5. Bestand neu zuschneiden
n, e = zone("ortsteine_f01_z89")
if e:
    alt = dict(zonen={n: dict(geo=dict(e["geo"], u0=FA["f01"]["u"][0], u1=FA["f01"]["u"][1]), fotos=["a", "b", "c"], f1={"a": 0.5})})
    _, neu = ET.zonen_neu_zugeschnitten(alt, Z)
    if [w["zone"] for w in neu] != [n] or neu[0].get("quelle") != "teile": fail(f"5. eingefrorener Ganzwand-Kasten nicht neu zugeschnitten: {neu}")

# 6. Quelltext
for fn in ("element_u_bereich", "element_u_teile"):
    if not hasattr(ET, fn): continue
    code = re.sub(r'""".*?"""', "", "\n".join(l.split("#")[0] for l in inspect.getsource(getattr(ET, fn)).splitlines()), flags=re.S)
    if re.search(r"f0\d|schwab|martins|kaufhaus|fenster|ortstein|uhr\b|vorbau|sohlbank|balken|anfang|-?\d+\.\d{2,}", code, re.I): fail(f"6. Einzelfall-Literal in {fn}")
print("ALLE PRUEFUNGEN BESTANDEN" if not fehler else f"{len(fehler)} FEHLER"); sys.exit(1 if fehler else 0)
