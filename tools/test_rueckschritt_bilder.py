"""test_rueckschritt_bilder.py - Stellenwahl von tools/rueckschritt_bilder.py (10.12.2026). Verwandt: tools/rueckschritt_bilder.py. Vorlaeufer: keiner.
Synthetisch: neue Bestenliste mit einer Region +40 m (gegen Bezug), einer gleichen und einem rest_rueckschritt-Fleck; erwartet genau diese zwei Stellen, nahe Stellen zusammengefasst."""
import sys, os, json, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rueckschritt_bilder as R
import pfade
def mk(d, rot, befunde):
    os.makedirs(os.path.join(d, "bestenliste")); os.makedirs(os.path.join(d, "repo", "modelle", "schwabentor-1122", "audit"))
    json.dump(dict(rot=[dict(ort=o, laenge_m=l) for o, l in rot]), open(os.path.join(d, "bestenliste", "bestenliste_tor.json"), "w"))
    json.dump(dict(befunde=befunde), open(os.path.join(d, "repo", "modelle", "schwabentor-1122", "audit", "abweichungen_liste.json"), "w"))
t = pfade.temp_ordner("rueckschritt_bilder") if hasattr(pfade, "temp_ordner") else tempfile.mkdtemp()
n, b = os.path.join(t, "neu"), os.path.join(t, "bezug")
mk(b, [([0, 0, 5], 20.0), ([5, 5, 5], 30.0)], [])
mk(n, [([0, 0, 5], 25.0), ([5, 5, 5], 75.0), ([9, 9, 9], 3.0)], [dict(art="rest_rueckschritt", mitte=[5.5, 5.0, 5.0], schwere=0.5), dict(art="rest_rueckschritt", mitte=[-9, -9, 2], schwere=0.2)])
S = R.stellen(n, b, 15.0, 12); f = []
if len(S) != 2: f.append(f"Stellenzahl {len(S)} statt 2 (+45-m-Region und fernes rest_rueckschritt; nahes zusammengefasst; +5 m und +3 m nicht)")
if S and S[0]["gewicht"] < S[-1]["gewicht"]: f.append("Reihenfolge: groesstes Gewicht zuerst")
if any(abs(x["mitte"][0] - 0) < 1 and abs(x["mitte"][1]) < 1 for x in S): f.append("+5-m-Region (unter Schwelle 15 m) darf keine Stelle sein")
print("test_rueckschritt_bilder:", len(f), "Fehler"); [print(" FEHLER", x) for x in f]; sys.exit(1 if f else 0)
