#!/usr/bin/env python3
"""test_gestrichen_nicht_bauen.py - P-W 17.12.2026 (Kurzkette kurz_20261216_224400, Zahlen aus dem Lauf).
KLASSE: Nutzer-Streichung wirkt nur im Waechter, nicht im Bau. bestand/bauteile.json 'gestrichen' (Fenster f03 u 4,165-4,482 z 19,571-19,751
'Einzelstein im Putz', Nutzer 01.12.) las nur bauteil_bestand_waechter; schlitze_wandbild fand den dunklen Stein (L 27 vor Putz L 70, 17/18 Fotos) jeden Lauf
neu, fenster_fuer_bau schnitt ihn als Loch (auch im Alt-Stand kurz_20261216_205319 OHNE den Fenster-Fix p-w-fenster-f03-1216 - der Fix war nicht Ursache,
nur der neue Phantom-Waechter machte es sichtbar).
Pruefungen: (1) fenster_fuer_bau baut das gestrichene Phantom NICHT, legt es sichtbar unter 'fenster_gestrichen' (Grund/Freigabe/Beleg) ab;
(2) der Schlitz f03 z 17,81-18,81 (Fix 16.12.) und alle anderen Fenster bleiben; (3) Zuordnung = dieselbe Funktion wie im Waechter (gleiche Familie+Fassade,
IoU oder Mittenabstand <= Diagonale) - Fenster einer anderen Fassade an gleicher Stelle bleibt; (4) ohne Bestanddatei unveraendert."""
import os, sys, json, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fassaden_kette as K

F = 0


def pruef(ok, text):
    global F
    print(("  ok     " if ok else "  FEHLER ") + text)
    if not ok: F += 1


def fe(u0, u1, z0, z1, **k): return dict(u0=u0, u1=u1, z0=z0, z1=z1, **k)


with tempfile.TemporaryDirectory() as td:
    ob = os.path.join(td, "obj"); os.makedirs(os.path.join(ob, "audit")); os.makedirs(os.path.join(ob, "bestand"))
    oj = os.path.join(ob, "objekt.json"); json.dump({"name": "t"}, open(oj, "w"))
    D = {"f03": {"o": [0, 0], "d": [1, 0], "n": [0, 1], "fenster": [
            fe(0.84, 0.96, 17.85, 18.77, quelle="loch_gewaende"),          # Schlitz z 18,2 (Fix 16.12.) - muss bleiben
            fe(0.89, 1.01, 11.056, 11.956, quelle="fenster_auto"),         # Schlitz z 11,5 - bleibt
            fe(4.165, 4.465, 19.741, 19.901, quelle="schlitze_wandbild")]},  # Einzelstein im Putz - gestrichen
         "f00": {"o": [0, 0], "d": [1, 0], "n": [1, 0], "fenster": [fe(4.165, 4.465, 19.741, 19.901, quelle="andere Fassade")]}}
    fa = os.path.join(ob, "audit", "fenster_auto.json"); json.dump(D, open(fa, "w"))
    aus = K.fenster_fuer_bau(oj, fa)
    R = json.load(open(aus))
    pruef(len(R["f00"]["fenster"]) == 1 and len(R["f03"]["fenster"]) == 3, "4. ohne bestand/bauteile.json nichts gestrichen")
    json.dump({"bauteile": [], "gestrichen": [
        {"bauteil": {"familie": "fenster", "fassade": "f03", "seite": "West", "u0": 4.165, "u1": 4.482, "z0": 19.571, "z1": 19.751, "quelle": "fenster_bau.json"},
         "grund": "Phantom: Einzelstein im Putz, kein Fenster", "beleg": "beweis.jpg", "freigabe": "Nutzer 01.12.2026"}]},
        open(os.path.join(ob, "bestand", "bauteile.json"), "w"))
    aus = K.fenster_fuer_bau(oj, fa)
    R = json.load(open(aus)); f3 = R["f03"]["fenster"]; g = R["f03"].get("fenster_gestrichen") or []
    pruef(not any(abs(x["u0"] - 4.165) < 1e-6 for x in f3), "1a. gestrichenes Phantom f03 u 4,17 z 19,82 wird nicht gebaut")
    pruef(len(g) == 1 and "Einzelstein" in str(g[0].get("gestrichen")) and "Nutzer 01.12" in str(g[0].get("gestrichen")), "1b. sichtbar unter 'fenster_gestrichen' mit Grund/Freigabe: " + json.dumps(g)[:160])
    pruef(any(abs(x["z0"] - 17.85) < 1e-6 and abs(x["z1"] - 18.77) < 1e-6 for x in f3) and len(f3) == 2, "2. Schlitz z 17,85-18,77 und z 11,5 bleiben unveraendert")
    pruef(len(R["f00"]["fenster"]) == 1, "3. gleiche Stelle auf anderer Fassade (f00) bleibt")
print("test_gestrichen_nicht_bauen:", F, "Fehler")
sys.exit(1 if F else 0)
