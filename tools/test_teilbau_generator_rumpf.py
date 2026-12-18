#!/usr/bin/env python3
"""test_teilbau_generator_rumpf.py - Kurzkette/Teilbau-Kopie nimmt den Generator-Rumpf modelle/<ziel>_gen.py vom AKTUELLEN Code, nicht vom eingefrorenen Stand
(18.12.2026, Kurzkette kurz_20261218_171934: bauweise #122 'Rueckwand hinter 13 Oeffnungen' dauerrot UNGEMESSEN, obwohl main seit 3d668ec88 (16.12.) gestalt_quelle
durchreicht; der Stand stand_20261217_135150 trug den Rumpf vom 04.12. ohne den Fix. Klasse: Fix im Generator-Rumpf wirkt in keiner Kurzkette, weil tools/ ueberlagert
wird, der Rumpf aber Kopie des Standes bleibt - 'Fix nicht in der Pruefstrecke'). Ohne GPU, < 2 s, synthetisch.
 1. ROTE PROBE: nach ueberlagerung() == Rumpf des Code-Repos (neuer Inhalt), nicht der des Standes.
 2. Der Stand bleibt unveraendert. 3. Fehlt der Rumpf im Code-Repo -> Rumpf des Standes (Rueckfall, nichts bricht)."""
import os, sys, json
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
os.environ["RCPARK_PLATZ_TOR"] = "test_ersetzt"
os.environ.pop("RCPARK_TEILBAU", None)
import bauteil_schleife as BS
from pfade import temp_ordner

FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)

def aufbau(mit_haupt_rumpf):
    td = temp_ordner("test_teilbau_rumpf_"); ZIEL = "tb_rumpf"
    SD = os.path.join(td, "w", ZIEL, "stand_1"); SM = os.path.join(SD, "repo", "modelle"); SZ = os.path.join(SM, ZIEL)
    os.makedirs(SZ); os.makedirs(os.path.join(SM, "stl")); os.makedirs(os.path.join(SD, "daten"))
    json.dump(dict(name=ZIEL, stl=f"modelle/stl/{ZIEL}_1-87.stl", generator="true"), open(os.path.join(SZ, "objekt.json"), "w"))
    open(os.path.join(SM, "stl", f"{ZIEL}_1-87.stl"), "wb").write(b"solid x\nendsolid x\n")
    open(os.path.join(SM, f"{ZIEL}_gen.py"), "w").write("# alter Rumpf (Stand)\n")
    HAUPT = os.path.join(td, "haupt"); os.makedirs(os.path.join(HAUPT, "modelle", "stl"))      # Repo des Standes (kann veraltet sein, z. B. der Haupt-Checkout)
    CODE = os.path.join(td, "code"); os.makedirs(os.path.join(CODE, "tools")); os.makedirs(os.path.join(CODE, "modelle"))   # Code-Repo des Laufs (Integrationszweig/main)
    if mit_haupt_rumpf: open(os.path.join(CODE, "modelle", f"{ZIEL}_gen.py"), "w").write("# neuer Rumpf (Code-Repo des Laufs)\n")
    AUS = os.path.join(td, "w", ZIEL, "kurz_1"); os.makedirs(AUS)
    return ZIEL, SD, HAUPT, AUS, CODE

ZIEL, SD, HAUPT, AUS, CODE = aufbau(True)
R = BS.ueberlagerung(SD, AUS, ZIEL, HAUPT, code_tools=os.path.join(CODE, "tools"))
inhalt = open(os.path.join(R, "modelle", f"{ZIEL}_gen.py")).read()
pruef("neuer Rumpf" in inhalt, f"ROTE PROBE Kopie traegt den Rumpf des Code-Repos ({inhalt.strip()})")
pruef(open(os.path.join(SD, "repo", "modelle", f"{ZIEL}_gen.py")).read().startswith("# alter"), "Stand-Rumpf unveraendert")
pruef(not os.path.islink(os.path.join(R, "modelle", f"{ZIEL}_gen.py")), "Rumpf ist eine Kopie (kein Verweis)")

ZIEL, SD, HAUPT, AUS, CODE = aufbau(False)
R = BS.ueberlagerung(SD, AUS, ZIEL, HAUPT, code_tools=os.path.join(CODE, "tools"))
pruef("alter Rumpf" in open(os.path.join(R, "modelle", f"{ZIEL}_gen.py")).read(), "Rueckfall: ohne Rumpf im Code-Repo bleibt der des Standes")
print(("OK" if not FEHLER else "FEHLER " + "; ".join(FEHLER)) + " teilbau generator-rumpf")
sys.exit(1 if FEHLER else 0)
