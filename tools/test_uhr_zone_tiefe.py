#!/usr/bin/env python3
"""test_uhr_zone_tiefe.py - Messzone der V3-Uhr liegt auf der gepeilten Wandebene (14.12.2026, Kurzkette 200809: neben_detail_uhr_f00 'Sicht 0 %, nicht bewerten').
KLASSE: die Messzone eines Bauteils (neben_details.zonen_bauteile, Tiefe w0 = -0,3 vor der Fassade) kennt die Lage des Bauteils nicht; sitzt es hinter der
gebauten Wand (V3-Uhr Nord: Ebene -0,54 gegen gebaut -0,405, Anzug), waehlt die Zone keine Dreiecke -> Sicht 0 %, das Bauteil ist UNGEMESSEN (verstoesst gegen
'SEHEN FUER JEDES FEATURE'). Soll: bauteil_zonen traegt w_ebene aus U['v3'], zonen_bauteile setzt w0 = min(-0,3, w_ebene - 0,3)."""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pfade
import befundliste as BL
import neben_details as ND

d = pfade.temp_ordner("uhr_zone_tiefe_")
uhr = {"u": 0.2, "z": 32.4, "d_aussen": 5.0, "kasten": [-2.4, 2.8, 29.9, 34.9], "v3": {"u": 0.2, "z": 32.4, "d_aussen": 5.0, "w_ebene": -0.54, "n_fotos": 22}}
alt = {"u": 0.2, "z": 32.4, "d_aussen": 5.0, "kasten": [-2.4, 2.8, 29.9, 34.9]}
fehler = []
for nm, U, soll in (("v3", uhr, -0.84), ("alt", alt, -0.3)):
    json.dump({"f00": {"o": [0, 0], "d": [1, 0], "n": [0, 1], "uhren": [U]}}, open(os.path.join(d, "uhren_auto.json"), "w"))
    Z = [z for z in BL.bauteil_zonen(d) if z["name"].startswith("uhren")]
    B = ND.zonen_bauteile(d, {"f00": {"o": [0, 0], "d": [1, 0], "n": [0, 1]}})
    b = [x for x in B if x["name"].startswith("uhr")]
    if len(Z) != 1 or len(b) != 1: fehler.append(f"FEHLER {nm}: Zonen {len(Z)}, Bauteile {len(b)}"); continue
    if abs(b[0]["w0"] - soll) > 1e-6: fehler.append(f"FEHLER {nm}: w0 {b[0]['w0']} statt {soll} (Uhr hinter der gebauten Wand faellt aus der Zone)")
print("\n".join(fehler) if fehler else "OK: Uhr-Zone reicht bis hinter die gepeilte Ebene (V3), ohne v3 unveraendert -0,3")
sys.exit(1 if fehler else 0)
