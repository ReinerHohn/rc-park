#!/usr/bin/env python3
"""test_bezug_aus_code_stand.py - Kurzkette/Teilbau misst gegen den Bestand-Bezug des CODE-Stands, nicht gegen die Kopie im eingefrorenen Stand (17.12.2026, P0-A).
Verwandt: tools/bauteil_schleife.py (ueberlagerung, bezug_ueberlagern, wahlen_ueberlagern), tools/kurzkette.py, tools/bestand_tor.py, tools/test_nutzer_wahl_dauerhaft.py (W8).
Anlass: Nutzerentscheid 14.12. (Commit 37011fca7, Freigabe "Ja, Bestand auf fotobelegten Stand gesetzt.") strich das Phantom f03 West z 34,31 aus
bestand/bauteile.json und setzte die Zone fenster_tuer_f04 auf 0,548. Die Kurzketten 1217r/1217s kopierten modelle/<ziel>/ aber aus dem eingefrorenen Stand
stand_20261212_102242 (vor dem Entscheid) -> kurz_20261217_081022 meldete weiter 'BAUTEIL fenster f03 (West, u +0.95, z 34.31) fehlt gegenueber Bestand'
und urteilte f04 gegen 0,727/0,756. Klasse: versionierter Nutzerentscheid am Bezug erreicht die Kurzkette nie (wie P-D 15.12. bei wahlen/).
B1 bezug_ueberlagern ersetzt bestand.json/bauteile.json der Kopie durch die des Code-Stands (gestrichenes Bauteil weg, Zonenwert neu), meldet die Dateien.
B2 gleicher Inhalt -> nichts kopiert (leere Liste).  B3 Code-Stand ohne bestand/ -> Kopie bleibt unveraendert (kein stiller Verlust).
B4 Quelltext: ueberlagerung() ruft bezug_ueberlagern; kurzkette liest die Zonenliste aus dem Bezug des Code-Stands. Synthetisch, < 1 s. rc 0 gruen."""
import json, os, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import bauteil_schleife as BS

fehler = []
def pruefe(b, t):
    print(("ok   " if b else "ROT  ") + t)
    if not b: fehler.append(t)

PH = {"familie": "fenster", "fassade": "f03", "seite": "West", "u0": 0.725, "u1": 1.173, "z0": 33.821, "z1": 34.801}
with tempfile.TemporaryDirectory() as t:
    code = os.path.join(t, "code"); cb = os.path.join(code, "modelle", "obj", "bestand"); os.makedirs(cb); os.makedirs(os.path.join(code, "tools"))
    json.dump({"bauteile": [], "gestrichen": [{"bauteil": PH, "grund": "Phantom", "freigabe": "Ja"}]}, open(os.path.join(cb, "bauteile.json"), "w"))
    json.dump({"zonen": {"fenster_tuer_f04": {"f1": {"a": 0.548}}}}, open(os.path.join(cb, "bestand.json"), "w"))
    R = os.path.join(t, "kopie"); kb = os.path.join(R, "modelle", "obj", "bestand"); os.makedirs(kb)
    json.dump({"bauteile": [PH], "gestrichen": []}, open(os.path.join(kb, "bauteile.json"), "w"))
    json.dump({"zonen": {"fenster_tuer_f04": {"f1": {"a": 0.727}}}}, open(os.path.join(kb, "bestand.json"), "w"))
    open(os.path.join(kb, "finder_bezug.json"), "w").write("{}")
    f = getattr(BS, "bezug_ueberlagern", None)
    if f is None: pruefe(False, "B1 bauteil_schleife.bezug_ueberlagern fehlt (Kopie behaelt den Bezug des eingefrorenen Stands)")
    else:
        log = []; n = f(R, "obj", os.path.join(code, "tools"), log=log.append)
        b = json.load(open(os.path.join(kb, "bauteile.json"))); z = json.load(open(os.path.join(kb, "bestand.json")))
        pruefe(sorted(n) == ["bauteile.json", "bestand.json"] and b["bauteile"] == [] and z["zonen"]["fenster_tuer_f04"]["f1"]["a"] == 0.548,
               f"B1 Kopie traegt den Bezug des Code-Stands (Phantom gestrichen, Zone 0,548): {n}")
        pruefe(any("BESTAND-BEZUG" in x for x in log), "B1 Log nennt 'BESTAND-BEZUG' (laut, nicht still)")
        pruefe(os.path.exists(os.path.join(kb, "finder_bezug.json")), "B1 andere Dateien in bestand/ bleiben")
        pruefe(f(R, "obj", os.path.join(code, "tools"), log=lambda x: None) == [], "B2 gleicher Inhalt -> nichts kopiert")
        leer = os.path.join(t, "leer"); os.makedirs(os.path.join(leer, "tools"))
        pruefe(f(R, "obj", os.path.join(leer, "tools"), log=lambda x: None) == [] and json.load(open(os.path.join(kb, "bauteile.json")))["bauteile"] == [],
               "B3 Code-Stand ohne bestand/ -> Kopie unveraendert")
s = open(os.path.join(H, "bauteil_schleife.py"), encoding="utf-8").read()
pruefe("bezug_ueberlagern(R, ziel, code_tools)" in s, "B4 ueberlagerung ruft bezug_ueberlagern")
k = open(os.path.join(H, "kurzkette.py"), encoding="utf-8").read()
pruefe("BEZUG_CODE" in k, "B4 kurzkette: Zonenliste aus dem Bestand-Bezug des Code-Stands (BEZUG_CODE)")
print(f"test_bezug_aus_code_stand: {'ROT ' + str(len(fehler)) if fehler else 'gruen'}")
sys.exit(1 if fehler else 0)
