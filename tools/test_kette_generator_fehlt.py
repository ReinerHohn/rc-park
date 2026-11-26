#!/usr/bin/env python3
"""test_kette_generator_fehlt.py - Lehre Kette 1122ze (25.11.2026): der Lauf kam aus einem Arbeitsbaum, modelle/<ziel>_gen.py fehlte dort,
alle Bauten endeten rc 2 und 4,5 h lang massen die Folgestufen das STL des Vorlaufs. Die Kette muss ohne Generator SOFORT abbrechen.
Verwandt/Vorlaeufer: tools/test_kette_beleg.py (bauen_stl: STL nicht neu geschrieben), tools/gesamtkette.py, tools/test_kette_preflight.py (PREFLIGHT, seit 25.11. abends:
die Pruefung lebt in tools/kette_preflight.py generator_fehlt() - EINE Stelle fuer Preflight und den Bau-Eingang).
Prueft am Quelltext (Syntaxbaum): der Abbruch GENERATOR_FEHLT (generator_fehlt()) steht VOR dem ersten Aufruf von bauen_abnehmen.sh und beendet mit SystemExit;
und am Verhalten: generator_fehlt() meldet einen fehlenden Generator (Pfad aus objekt.json 'generator') und schweigt, wenn er da ist."""
import ast, os, sys, json, tempfile, shutil
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
p = os.path.join(H, "gesamtkette.py"); s = open(p).read(); ast.parse(s)
def pruefe(text):
    i = text.find('kette_preflight").generator_fehlt(ROOT'); j = text.find('lauf(B, "bauen",')
    if i < 0 or j < 0 or i > j: return False
    return "raise SystemExit(3)" in text[i:j] and "print(gf_" in text[i:j]
assert pruefe(s), "gesamtkette.py: Abbruch GENERATOR_FEHLT (kette_preflight.generator_fehlt) fehlt oder steht nicht vor dem ersten Bau"
assert not pruefe(s.replace('kette_preflight").generator_fehlt(ROOT', 'X')), "rote Probe: ohne den Abbruch muss die Pruefung scheitern"
assert not pruefe(s.replace("        raise SystemExit(3)\n    if dran(\"bauen\"):", "        pass\n    if dran(\"bauen\"):")), "rote Probe: ohne SystemExit muss die Pruefung scheitern"
import kette_preflight as K
td = __import__("pfade").temp_ordner(); os.makedirs(os.path.join(td, "modelle", "o")); json.dump(dict(generator="python3 modelle/o_gen.py x.stl"), open(os.path.join(td, "modelle", "o", "objekt.json"), "w"))
assert "GENERATOR_FEHLT: modelle/o_gen.py fehlt" in K.generator_fehlt(td, "o"), "generator_fehlt: fehlender Generator nicht gemeldet"
open(os.path.join(td, "modelle", "o_gen.py"), "w").write("pass\n"); assert K.generator_fehlt(td, "o") == "", "generator_fehlt: vorhandener Generator gemeldet"
shutil.rmtree(td)
print("test_kette_generator_fehlt: alle Pruefungen bestanden")
