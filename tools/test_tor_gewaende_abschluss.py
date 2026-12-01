#!/usr/bin/env python3
"""test_tor_gewaende_abschluss.py - Befund TOR41 (Kette 1201c gegen Bestand, 01.12.2026): oeffnung_bogen_f01 F1 0,516 -> 0,318.
Verwandt/Vorlaeufer: tools/test_kette_1122c.py (Teil B: Tor f00 lichte Weite 4,32 statt Aussenkante 5,27 - Gewaende-Wahl mit Ruecksprung).

Ursache (Klasse): oeffnungen_aus_kanten.gewaende_waehlen nahm am Suedtor f01 eine 'zweite parallele Kante' 0,46 m innen als Gewaende an (lichte Weite 3,84 statt
Aussenkante 4,77; Wandbild ortho_f01.png zeigt KEIN Gewaende - die Kante ist die Tunnelwand / das Nordportal im Durchblick). Belegt war sie nur an den
Laibungen (eigener Beleg 0,29 >= 2 x Untergrund 0,108; Ruecksprung rechts: Parallaxentiefe 0,22/0,40 gegen 0,14/-0,12), am ABSCHLUSS (Spitzbogen) nur 0,11 =
Zufallsuntergrund. Folge: Durchfahrt-Pruefung sah die Laibung nicht mehr (0,1/0,2 statt 0,9/1,0) -> Tor 0,6 m tief statt Durchfahrt.
Regel: ein Gewaende/eine Fase UMLAEUFT die Oeffnung -> zweite Kante auch am Abschluss >= Untergrund + GEWAENDE_ABSCHLUSS_MAD x MAD der Versatzkurve.
Proben (echte Zahlen aus audit/oeffnungen_kanten.json 1201c, tools/testdata/tor_gewaende_1201c.json):
  1 f01 (Durchfahrt ohne Gewaende): keine zweite Kante -> lichte Weite = Aussenkante 4,77 (ROT-Probe alter Code: 3,84)
  2 f00 (echte Fase, Hand 4,49 lichte Weite, test_kette_1122c): zweite Kante bleibt -> 4,42
  3 synthetisch: gleiche Kandidaten, Abschluss-Beleg 0,30 -> Gewaende angenommen (Regel sperrt nicht pauschal)
  4 kurve_streuung = MAD; ohne Kurve 0
Aufruf: python3 -I tools/test_tor_gewaende_abschluss.py (numpy/scipy; < 5 s). OEFFNUNGEN_MODUL=<pfad.py> prueft eine andere Fassung (Rot-Probe).
"""
import sys, os, json, inspect, importlib.util
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
_m = os.environ.get("OEFFNUNGEN_MODUL")
if _m:
    _s = importlib.util.spec_from_file_location("oeffnungen_aus_kanten", _m); O = importlib.util.module_from_spec(_s); _s.loader.exec_module(O)
else:
    import oeffnungen_aus_kanten as O
F_ = 0


def pruef(ok, t):
    global F_
    print(("  ok     " if ok else "  FEHLER ") + t); F_ += not ok


def lichte(T, abschluss=None):
    s = dict(T["s"]); kand = []
    for g, bv, be, ba in T["kand"]:
        kand.append((g, bv, (dict(T["innen"]), be, ba if abschluss is None else abschluss)))
    args = [s, kand, T["untergrund"], T["quellen"]]
    if "streuung" in inspect.signature(O.gewaende_waehlen).parameters:      # alter Code kennt keine Streuung (Rot-Probe ueber OEFFNUNGEN_MODUL)
        args.append(O.kurve_streuung(T["kurve"]))
    zw, g, gp = O.gewaende_waehlen(*args)
    si = zw[0] if (zw and g < 0) else s
    return round(si["uR"] - si["uL"], 3), gp


X = json.load(open(os.path.join(H, "testdata", "tor_gewaende_1201c.json")))["tore"]
f01, f00 = X["f01_wand_o0"], X["f00_wand_o0"]
b, gp = lichte(f01)
pruef(abs(b - (f01["s"]["uR"] - f01["s"]["uL"])) < 0.01, f"1 f01 Durchfahrt: lichte Weite {b} = Aussenkante {round(f01['s']['uR'] - f01['s']['uL'], 3)} (Bestand 4,72; 1201c 3,84), geprueft {gp}")
b, gp = lichte(f00)
pruef(abs(b - 4.42) <= 0.05, f"2 f00 echte Fase bleibt: lichte Weite {b} (Kette 4,42; Hand 4,49), geprueft {gp}")
b, gp = lichte(f01, abschluss=0.30)
pruef(abs(b - (f01["innen"]["uR"] - f01["innen"]["uL"])) < 0.01, f"3 Abschluss belegt (0,30): Gewaende angenommen -> {b}, geprueft {gp}")
if hasattr(O, "kurve_streuung"):
    st = O.kurve_streuung([[0, 0.1], [0.1, 0.2], [0.2, 0.1], [0.3, 0.3], [0.4, 0.1]])
    pruef(abs(st - 0.0) < 1e-9 and O.kurve_streuung([]) == 0.0 and abs(O.kurve_streuung([[0, 0.1], [0, 0.2], [0, 0.3]]) - 0.1) < 1e-9, f"4 kurve_streuung = MAD ({st})")
else:
    pruef(False, "4 kurve_streuung fehlt")
print(f"test_tor_gewaende_abschluss: {F_} Fehler"); sys.exit(1 if F_ else 0)
