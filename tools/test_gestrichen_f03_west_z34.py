#!/usr/bin/env python3
"""test_gestrichen_f03_west_z34.py - Befund bestand_rueckschritt Kurzkette kurz_20261218_171934 / 162119 (Zahlen aus dem Lauf).
Bestand-Tor meldete 'BAUTEIL fenster f03 West u +0,95 z 34,31 fehlt (am Ort fenster u 0,67..1,10 z 34,14..35,24, IoU 0,37)'. Rohdaten: das Bauteil ist
das am 14.12. (Nutzer-Freigabe, 3 Originalfotos s0a_1213/west.jpg) gestrichene PHANTOM; der Kurzketten-Lauf hatte aber einen Bestand OHNE die Streichung
(Commit 37011fca7 lag nur auf Zweig west-bestand-1214, nicht in main) -> Bau baute es, Tor verglich gegen das alte Bauteil.
KLASSE: Daten-Fix (Bestand-Streichung) nicht in main = Kette misst gegen veralteten Bestand. Pruefung: mit dem echten Bestand des Repos wird die Fensterzeile
des Laufs (u 0,665..1,105 z 34,141..35,241, quelle schlitze_wandbild) NICHT gebaut und liegt unter fenster_gestrichen; ohne die Streichung schon (ROT-Probe).
Aufruf: /media/oem/scan/venv-seg/bin/python -I tools/test_gestrichen_f03_west_z34.py   rc 0 = gruen."""
import os, sys, json, shutil, tempfile
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import fassaden_kette as K
F = 0


def pruef(ok, t):
    global F
    print(("  ok     " if ok else "  FEHLER ") + t)
    if not ok: F += 1


def bauen(bauteile_json):
    with tempfile.TemporaryDirectory() as td:
        os.makedirs(td + "/audit"); os.makedirs(td + "/bestand"); oj = td + "/objekt.json"; json.dump({"name": "t"}, open(oj, "w"))
        shutil.copy(bauteile_json, td + "/bestand/bauteile.json")
        fa = td + "/audit/fenster_auto.json"
        json.dump({"f03": {"o": [0, 0], "d": [1, 0], "n": [0, 1], "fenster": [
            {"u0": 0.665, "u1": 1.105, "z0": 34.141, "z1": 35.241, "quelle": "schlitze_wandbild"},
            {"u0": 0.89, "u1": 1.01, "z0": 11.056, "z1": 11.956, "quelle": "fenster_auto"}]}}, open(fa, "w"))
        R = json.load(open(K.fenster_fuer_bau(oj, fa)))["f03"]
        return [x for x in R["fenster"] if x["z0"] > 33], R.get("fenster_gestrichen") or [], len(R["fenster"])


B = os.path.join(H, "..", "modelle", "schwabentor-1122", "bestand", "bauteile.json")
gebaut, gestr, n = bauen(B)
pruef(not gebaut and len(gestr) == 1 and n == 1, "1. Bestand des Repos: Phantom f03 West z 34,14-35,24 nicht gebaut, unter fenster_gestrichen; Fenster z 11,5 bleibt")
with tempfile.TemporaryDirectory() as td:   # ROT-Probe: Bestand ohne die Streichung
    d = json.load(open(B)); d["gestrichen"] = [g for g in d.get("gestrichen", []) if abs((g.get("bauteil") or {}).get("z0", 0) - 33.821) > 1e-3]
    p = td + "/b.json"; json.dump(d, open(p, "w"))
    g2, _, _ = bauen(p)
    pruef(len(g2) == 1, "2. Gegenprobe: ohne Streichung wird es gebaut (Test misst wirklich)")
print("test_gestrichen_f03_west_z34:", F, "Fehler"); sys.exit(1 if F else 0)
