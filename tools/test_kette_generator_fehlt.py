#!/usr/bin/env python3
"""test_kette_generator_fehlt.py - Lehre Kette 1122ze (25.11.2026): der Lauf kam aus einem Arbeitsbaum, modelle/<ziel>_gen.py fehlte dort,
alle Bauten endeten rc 2 und 4,5 h lang massen die Folgestufen das STL des Vorlaufs. Die Kette muss ohne Generator SOFORT abbrechen.
Verwandt/Vorlaeufer: tools/test_kette_beleg.py (bauen_stl: STL nicht neu geschrieben), tools/gesamtkette.py.
Prueft am Quelltext (Syntaxbaum): der Abbruch GENERATOR_FEHLT steht VOR dem ersten Aufruf von bauen_abnehmen.sh und beendet mit SystemExit."""
import ast, os, sys
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gesamtkette.py"); s = open(p).read(); ast.parse(s)
def pruefe(text):
    i = text.find("GENERATOR_FEHLT"); j = text.find('lauf(B, "bauen",')
    if i < 0 or j < 0 or i > j: return False
    k = text.rfind("\n    if ", 0, i); block = text[k:j]
    return "_gen.py" in block and "not os.path.exists" in block and "raise SystemExit" in block[block.find("GENERATOR_FEHLT"):]
assert pruefe(s), "gesamtkette.py: Abbruch GENERATOR_FEHLT fehlt oder steht nicht vor dem ersten Bau"
assert not pruefe(s.replace("GENERATOR_FEHLT", "X")), "rote Probe: ohne den Abbruch muss die Pruefung scheitern"
assert not pruefe(s.replace("raise SystemExit(3)\n    if dran(\"bauen\"):", "pass\n    if dran(\"bauen\"):")), "rote Probe: ohne SystemExit muss die Pruefung scheitern"
print("test_kette_generator_fehlt: alle Pruefungen bestanden")
