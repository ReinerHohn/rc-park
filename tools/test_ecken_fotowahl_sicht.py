#!/usr/bin/env python3
"""test_ecken_fotowahl_sicht.py - Fotowahl der Klickseite: Sichtpruefung VOR dem Lagebeleg, nie still ohne STL (14.12.2026, Zweig fotowahl-sicht-1214; synthetisch, < 5 s, CPU; tools/py).
Anlass: Ecke B (First): 574 von 708 Kameras im Bild sehen B nicht (Rundturm/Galerie davor); Seite B8 ohne --stl zeigte verdeckte Fotos; Lagebeleg prueft keine Sicht (54 von 77 belegten verdeckt);
Pool 16 fand nur 5 von 23 freien belegten. Klasse: Kamerawahl ohne Sicht, still (klassen-absicherung Klasse 4, MM72).
T1 ein verdecktes Foto (sicht != '') steht nie in Hauptliste/weitere, auch nicht mit hoechstem Rang + Lagebeleg; sein Lagebeleg wird nicht einmal berechnet; Zaehlung n_verdeckt.
T2 Pool gestaffelt aus freien Fotos: ein belegtes Foto hinter 40 unbelegten wird gefunden; bei genug Belegten in der ersten Stufe wird nicht weiter geprueft (Laufzeit).
T3 Blickspreizung < 20 Grad: ehrlicher Hinweis mit Zahl (kein stilles Auswaehlen), notfall True.
T4 ohne STL: stl_finden liest den objekt.json-Verweis (relativ zum Repo-Stamm), None wenn nichts da; sicht_hinweis nennt 'Sichtpruefung AUS' und ist leer mit STL; main kennt --ohne_sicht; Seite zeigt den Hinweis rot.
Verwandt: tools/ecken_fotowahl.py (auswahl_lage), tools/ecken_klickseite.py, tools/test_ecken_fotowahl_lage.py, tools/test_ecken_sichtzeile.py, Doku/projekt/pipeline/ecke_b_diagnose_1214/README.md"""
import os, sys, json, tempfile, inspect
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import ecken_fotowahl as EF, ecken_klickseite as KS

F = 0
def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F += 1

X = np.zeros(3)
def kc(name, az):
    C = 10.0 * np.array([np.sin(np.radians(az)), -np.cos(np.radians(az)), 0.0]); return (100.0, az, 0.0, C, name, {}, "/x/" + name)
def lage(ok): return dict(ok=ok, abstand_px=5.0 if ok else 65.0, tol_px=23.0, grund="")

# T1
liste = [(kc("v_rang1", 0), 9.0), (kc("v_rang2", 50), 8.5), (kc("b1", 100), 8.0), (kc("b2", 150), 7.0), (kc("b3", -100), 6.0)]
sicht = {"v_rang1": "verdeckt", "v_rang2": "streifend"}
gerufen = []
def hol(c): gerufen.append(c[4]); return lage(True)
E = EF.auswahl_lage(liste, hol, X, n=5, sicht=sicht)
alle = [c[4] for c in E["wahl"]] + [c[4] for c in E["weitere"]]
pruef(not any(n.startswith("v_") for n in alle), f"T1 verdeckte/streifende nie in Hauptliste/weitere ({alle})")
pruef(not any(n.startswith("v_") for n in gerufen), f"T1 Lagebeleg nie fuer verdeckte berechnet ({gerufen})")
pruef(E.get("n_verdeckt") == 2 and "verdeckt" in E["zeile"], f"T1 Zaehlung n_verdeckt={E.get('n_verdeckt')}, Zeile nennt sie: '{E['zeile']}'")

# T2
viele = [(kc(f"u{i}", 15 * i - 100), 20.0 - i * 0.1) for i in range(40)] + [(kc("b_spaet", 170), 0.5)]
def hol2(c): return lage(c[4] == "b_spaet")
E2 = EF.auswahl_lage(viele, hol2, X, n=5)
pruef(E2["n_belegt"] == 1, f"T2 belegtes Foto hinter 40 unbelegten gefunden (belegt {E2['n_belegt']}, geprueft {E2['n_geprueft']})")
pruef(E2["n_geprueft"] == 41, f"T2 Pool nicht bei {EF.POOL_LAGE} gedeckelt: geprueft {E2['n_geprueft']} von 41")
gerufen.clear()
gut = [(kc(f"g{i}", 30 * i - 150), 20.0 - i) for i in range(10)] + [(kc(f"h{i}", 20 * i - 100), 1.0 - i * 0.01) for i in range(60)]
E3 = EF.auswahl_lage(gut, hol, X, n=5)
pruef(len(E3["wahl"]) == 5 and len(gerufen) <= 2 * EF.POOL_LAGE, f"T2 Staffelung: genug Belegte in Stufe 1 -> nur {len(gerufen)} von {len(gut)} geprueft")

# T3
eng = [(kc(f"e{i}", 3 * i), 9.0 - i) for i in range(6)]
E4 = EF.auswahl_lage(eng, {c[4]: lage(True) for c, _ in eng}, X, n=5)
pruef(len(E4["wahl"]) == 1 and E4["notfall"], f"T3 enge Fotos: nur {len(E4['wahl'])} gewaehlt, notfall {E4['notfall']}")
pruef("Blickspreizung" in E4["hinweis"] and "Grad" in E4["hinweis"], f"T3 Hinweis nennt Blickspreizung: '{E4['hinweis']}'")

pruef("nur 1 von 6" in E4["zeile"] and "Blickspreizung" in E4["zeile"], f"T3 Kopfzeile nennt, dass die Spreizung Fotos ausschliesst: '{E4['zeile'][-170:]}'")

# T4
with tempfile.TemporaryDirectory() as t:
    od = os.path.join(t, "repo", "modelle", "obj"); os.makedirs(od); os.makedirs(os.path.join(t, "repo", "modelle", "stl"))
    obj = os.path.join(od, "objekt.json"); json.dump({"stl": "modelle/stl/x.stl"}, open(obj, "w"))
    pruef(KS.stl_finden(obj) is None, "T4 STL fehlt -> None (kein Raten)")
    open(os.path.join(t, "repo", "modelle", "stl", "x.stl"), "w").write("x")
    pruef(KS.stl_finden(obj) == os.path.join(t, "repo", "modelle", "stl", "x.stl"), "T4 STL aus objekt.json-Verweis gefunden")
    json.dump({}, open(obj, "w")); pruef(KS.stl_finden(obj) is None, "T4 ohne Verweis -> None")
pruef("Sichtpruefung AUS" in KS.sicht_hinweis(None) and KS.sicht_hinweis("/x.stl") == "", "T4 sicht_hinweis laut ohne STL, leer mit STL")
pruef("--ohne_sicht" in inspect.getsource(KS.main) and "stl_finden(" in inspect.getsource(KS.main), "T4 main sucht STL selbst, --ohne_sicht ist der einzige Weg ohne")
pruef("sicht_hinweis" in KS.SEITE and "sicht_hinweis" in inspect.getsource(KS.daten_bauen), "T4 Seite zeigt sicht_hinweis")
print("test_ecken_fotowahl_sicht: " + ("alle bestanden" if F == 0 else f"{F} Fehler")); sys.exit(1 if F else 0)
