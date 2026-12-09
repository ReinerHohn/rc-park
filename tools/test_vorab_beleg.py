#!/usr/bin/env python3
"""test_vorab_beleg.py (09.12.2026): nur OFFENE/in_arbeit-Befunde schuetzen einen Kurzketten-Lauf vor dem Loeschen (vorab_tor.beleg_texte).
Anlass: jede Namens-Erwaehnung (auch erledigte Befunde, Uebergabe) schuetzte alle alten Laeufe -> nichts loeschbar, Kette wartete nachts auf 'Ja'."""
import importlib.util, json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # pfade.temp_ordner (09.12.: Temp auf der Datenplatte, test_temp_ordner)
D = os.path.dirname(os.path.abspath(__file__)); fehler = 0
def pruef(ok, t):
    global fehler; print(("ok   " if ok else "FAIL ") + t); fehler += 0 if ok else 1
tmp = __import__("pfade").temp_ordner("test_vorab_beleg_"); f = os.path.join(tmp, "b.json")
json.dump({"befunde": [dict(id="A", status="offen", beleg="/x/kurz_20261201_000001/b.jpg"),
                       dict(id="B", status="in_arbeit", beleg="/x/kurz_20261201_000002/b.jpg"),
                       dict(id="C", status="gebaut", beleg="/x/kurz_20261201_000003/b.jpg"),
                       dict(id="D", status="widerlegt", beleg="/x/kurz_20261201_000004/b.jpg")]}, open(f, "w"))
os.environ["VORAB_BEFUNDE"] = f; os.environ.pop("VORAB_REF", None)
sp = importlib.util.spec_from_file_location("vorab_tor", os.path.join(D, "vorab_tor.py")); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
t = " ".join(m.beleg_texte().values())
pruef("kurz_20261201_000001" in t and "kurz_20261201_000002" in t, "offen + in_arbeit schuetzen")
pruef("kurz_20261201_000003" not in t and "kurz_20261201_000004" not in t, "gebaut/widerlegt schuetzen NICHT")
open(f, "w").write("{kaputt"); t = " ".join(m.beleg_texte().values())
pruef("kaputt" in t, "unlesbare Befunddatei -> vorsichtig: ganze Datei als Bezug")
print("ERGEBNIS: " + ("GRUEN" if not fehler else f"ROT ({fehler})")); sys.exit(1 if fehler else 0)
