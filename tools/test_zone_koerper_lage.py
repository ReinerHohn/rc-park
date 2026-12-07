#!/usr/bin/env python3
"""test_zone_koerper_lage.py - Element beschreibt einen gezonten Koerper (06.12.2026, Auftrag AF-KEGELDACH, Lauf main1206d Fleck #3).
Befund: der Abweichungsfinder beschriftete Fleck #3 (fehlt_kante Suedwand x -7,7, z 11..17,6, Ortsteine/Malerei) mit 'kegeldach_z140-152' - das
Kegeldach steht aber 9 m entfernt auf dem Treppenturm (x 1,48 y 22,81). Ursache-KLASSE: endmodell_tor.zonen_ableiten erkannte 'Element beschreibt
den gezonten Koerper rund0' nur an der Koerper-Id im Elementtext; Kegeldach und Rundkoerper-Sektoren nennen rund0 nur in gestalt_quelle.haufen bzw.
ihre Lage als 'bei x X y Y' -> Rueckfall Grundriss-SCHEIBE ueber das ganze Gebaeude (z aus dem ersten 'z a..b' im Text = Stange 14,0..15,2).
Folgen: (1) die Bauteil-Beschriftung des Finders (kleinste Messflaeche zuerst) haengte jeden Fleck im z-Band an das Kegeldach (Agentenauftrag am
falschen Bauteil), (2) die Messzone 'kegeldach' mass ein Band ueber den ganzen Turm statt des Dachs (stilles Gruen/Rot moeglich).
Prueft:
  1. ROT vorher: Element mit gestalt_quelle.haufen = Koerper-Id bzw. 'bei x X y Y' im Koerperkreis -> KEINE eigene Scheiben-Zone (der Koerper hat
     seine Zone aus der gebauten Geometrie, rund_<id>_dach); abdeckung_bauteile.bauteile legt es weiter auf die Koerper-Achse (gleiche Regel).
  2. GEGENPROBE: Element ohne Lage und ohne Koerperbezug -> weiter Scheibe (nichts verloren), aber als lage 'grundriss_scheibe' markiert.
  3. Finder-Beschriftung (abweichungsfinder.bauteil_beschriftung): verortete Zone vor Grundriss-Scheibe, auch wenn die Scheibe kleiner misst;
     nur Scheibe -> Bauteil bleibt, Vermerk 'nur Grundriss-Scheibe'.
Ohne GPU, ohne Daten (< 2 s)."""
import os, sys, json
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import endmodell_tor as ET, abdeckung_bauteile as AB
from pfade import temp_ordner

FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)

td = temp_ordner("test_zone_koerper_lage_")
od = os.path.join(td, "modelle", "obj"); os.makedirs(os.path.join(od, "audit"))
KOERPER = dict(haufen=[dict(id="rund0", form="rund", angenommen=True, kasten=[0.85, 21.68, 1.0, 3.95, 24.74, 10.94], kreis=dict(x=1.48, y=22.81, r=1.67),
                            dach=dict(gueltig=True, z_traufe=11.9, r_traufe=1.93, z_spitze=14.0, aufsatz=[dict(z_oben=15.4)]))])
GQ = dict(id="fm:rund_aus_umriss:rund0", werkzeug="rund_aus_umriss", art="foto", n_fotos=97, haufen="rund0")
ELEM = [
    dict(seite="dach", element="Kegeldach (kegel) Rundkoerper bei x 1.48 y 22.81: Traufe z 11.90 r 1.93 (Schaft 1.67), Neigung 47.4 Grad, Spitze z 14.00, "
         "Stange z 14.0..15.2 r 0.043 (ANNAHME Druckmass), Kugel z 15.2 r 0.175 (9 Fotos)", gestalt_quelle=GQ),                       # 0: haufen + Lage
    dict(seite="wand", element="Rundkoerper abgeflacht: Sektor 165 Grad, Flaeche 1.58 m vor der Achse (Kreis 1.665, d -0.08), z 0.0-11.83", gestalt_quelle=GQ),   # 1: nur haufen
    dict(seite="dach", element="Haube bei x 1.50 y 22.70: z 12.0..14.5"),                                                              # 2: nur Lage im Kreis
    dict(seite="wand", element="Band ohne Lage z 5.0-6.0"),                                                                            # 3: Gegenprobe
    dict(seite="dach", element="Erker bei x -6.0 y 12.0: z 8.0..9.0"),                                                                 # 4: Lage ausserhalb jedes Koerpers
]
json.dump(ELEM, open(os.path.join(od, "elemente.json"), "w")); json.dump(KOERPER, open(os.path.join(od, "audit", "koerper_auto.json"), "w"))
BBOX = (-9.0, 8.0, 6.0, 25.0)

try:
    L = []
    Z = ET.zonen_ableiten(od, None, BBOX, 52.8, luecken=L); nm = sorted(Z)
    print("  Zonen:", nm)
    pruef("rund_rund0_dach" in Z, "1a. Koerper rund0 hat seine Dachzone aus der gebauten Geometrie")
    pruef(not any(z.startswith("kegeldach_") for z in nm), "1b. Kegeldach (gestalt_quelle.haufen rund0, 'bei x 1.48 y 22.81') -> keine eigene Scheiben-Zone ueber den ganzen Grundriss")
    pruef(not any(z.startswith("rundkoerper_") for z in nm), "1c. Rundkoerper-Sektor (nur gestalt_quelle.haufen rund0) -> keine Scheiben-Zone")
    pruef(not any(z.startswith("haube_") for z in nm), "1d. Element mit 'bei x y' im Kreis von rund0 (ohne Id) -> beschreibt den Koerper, keine Scheibe")
    pruef(not any(l_["index"] in (0, 1, 2) for l_ in L), "1e. beschreibende Elemente sind keine Luecke (UNGEPRUEFT ROT) - sie werden in der Koerperzone gemessen")
    sch = [z for z in nm if z.startswith("band_")]
    pruef(len(sch) == 1 and Z[sch[0]].get("lage") == "grundriss_scheibe", f"2a. GEGENPROBE Element ohne Lage bleibt Scheiben-Zone, markiert lage=grundriss_scheibe ({[(z, Z[z].get('lage')) for z in sch]})")
    er = [z for z in nm if z.startswith("erker_")]
    pruef(len(er) == 1, f"2b. GEGENPROBE 'bei x -6.0 y 12.0' ausserhalb jedes Koerpers wird nicht verschluckt ({er})")
    pruef(all(Z[z].get("lage") is None for z in nm if not z.startswith(("band_", "erker_"))), "2c. Koerperzonen tragen keine Scheiben-Marke")
    # abdeckung_bauteile: dieselbe Regel (Element auf der Koerper-Achse) - war schon richtig, muss richtig bleiben
    B = {b["name"]: b for b in AB.bauteile(od, BBOX, 52.8)}
    kd = next((b for n, b in B.items() if n.startswith("kegeldach_")), None)
    pruef(kd is not None and kd["geo"]["art"] == "rund" and abs(kd["geo"]["achse"][0] - 1.48) < 0.01, "1f. abdeckung_bauteile: Kegeldach auf der Achse von rund0 (unveraendert)")
    rk = next((b for n, b in B.items() if n.startswith("rundkoerper_")), None)
    pruef(rk is not None and rk["geo"]["art"] == "rund", "1g. abdeckung_bauteile: Rundkoerper-Sektor ueber gestalt_quelle.haufen auf der Koerperachse (nicht Grundriss-Scheibe)")
    # 3. Finder-Beschriftung
    import abweichungsfinder as AF
    befunde = [dict(id=3, art="fehlt_kante", mitte=[-7.68, 14.14, 14.08]), dict(id=7, art="fehlt_kante", mitte=[0.0, 0.0, 5.5])]
    abd = [dict(element="kegeldach_z140-152", messflaeche_m2=8.9, befunde=[3], lage="grundriss_scheibe"),
           dict(element="ortsteine_f01_z89-202", messflaeche_m2=41.5, befunde=[3]),
           dict(element="eckquader_z100-265", messflaeche_m2=122.0, befunde=[3], lage="grundriss_scheibe"),
           dict(element="band_z50-60", messflaeche_m2=3.0, befunde=[7], lage="grundriss_scheibe")]
    AF.bauteil_beschriftung(befunde, abd)
    pruef(befunde[0]["bauteil"] == "ortsteine_f01_z89-202", f"3a. Fleck #3: verortete Zone (Ortsteine f01) vor kleinerer Grundriss-Scheibe ({befunde[0].get('bauteil')})")
    pruef(befunde[0]["bauteile"][:1] == ["ortsteine_f01_z89-202"] and set(befunde[0]["bauteile"]) == {"ortsteine_f01_z89-202", "kegeldach_z140-152", "eckquader_z100-265"}, "3b. Liste bauteile: verortete zuerst, Scheiben danach (nichts verloren)")
    pruef(befunde[1]["bauteil"] == "band_z50-60" and "Grundriss-Scheibe" in str(befunde[1].get("bauteil_vermerk")), f"3c. nur Scheibe -> Bauteil bleibt, Vermerk ({befunde[1].get('bauteil_vermerk')})")
except Exception as ex:
    import traceback; traceback.print_exc(); FEHLER.append(f"Ausnahme {ex!r}")

print(("FEHLER: " + str(len(FEHLER))) if FEHLER else "test_zone_koerper_lage: alle Pruefungen bestanden")
sys.exit(1 if FEHLER else 0)
