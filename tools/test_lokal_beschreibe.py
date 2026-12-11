#!/usr/bin/env python3
"""Test lokal_beschreibe.py ohne Server (Attrappen): parse nimmt JSON auch im Codeblock, fuellt fehlende Felder mit 'unklar', lehnt Unsinn ab; prompt nennt Bauteil + Verbot Masse."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lokal_beschreibe as L
F = 0
def pruefe(name, ok):
    global F
    print(("  ok    " if ok else "  FEHLER ") + name); F += 0 if ok else 1
d = L.parse('```json\n{"sichtbar": "ja", "ausrichtung": "frontal"}\n```')
pruefe("Codeblock-JSON geparst, fehlende Felder = unklar", d["sichtbar"] == "ja" and d["scharf"] == "unklar" and set(d) == set(L.FELDER))
try: L.parse("keine Ahnung"); pruefe("Unsinn wird abgelehnt", False)
except ValueError: pruefe("Unsinn wird abgelehnt (ValueError, nie still)", True)
try: L.parse("[1,2]"); pruefe("Liste statt Objekt abgelehnt", False)
except ValueError: pruefe("Liste statt Objekt abgelehnt", True)
p = L.prompt("Uhr Nord"); pruefe("Prompt nennt Bauteil und verbietet Masse", "Uhr Nord" in p and "Keine Masse" in p)
print("test_lokal_beschreibe: " + ("alle bestanden" if not F else f"{F} FEHLER")); sys.exit(1 if F else 0)
