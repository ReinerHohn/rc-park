#!/usr/bin/env python3
"""test_ecken_sichtzeile.py - Klickseite: ohne --stl ist die Sichtpruefung AUS und das steht sichtbar im Seitenkopf (14.12.2026, Zweig ecke-b-diagnose-1214; synthetisch, < 5 s, tools/py).
Anlass: Ecke B (First): Seite B8 wurde ohne --stl gebaut, Log "im Bild 736, frei 736" - 'frei' hiess nur 'im Bild'. Mit STL sind 574 von 708 Kameras verdeckt (Rundturm/Galerie
zwischen Kamera und First); die gezeigten Fotos (113428, 113514) sind verdeckt. Klasse: Kamerawahl ohne Sicht, still (klassen-absicherung Klasse 4, MM72): Fehlen der Pruefung muss laut sein.
T1 sicht_zeile(False, z) nennt 'Sichtpruefung AUS' und dass frei = nur im Bild.
T2 sicht_zeile(True, z) nennt Zahlen im Bild / frei / verdeckt / streifend, KEIN 'AUS'.
T3 sichtfotos_je_ecke baut die Zeile in filter_zeile und trichter ein (Quelltext), nie still.
Verwandt: tools/ecken_klickseite.py, tools/ecken_peilung.py (sicht_kandidaten), Doku/projekt/pipeline/ecke_b_diagnose_1214/README.md"""
import os, sys, inspect
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ecken_klickseite as KS

F = 0
def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F += 1

z = dict(im_bild=736, frei=736, verdeckt=0, streifend=0)
s0 = KS.sicht_zeile(False, z)
pruef("Sichtpruefung AUS" in s0 and "im Bild" in s0, f"T1 ohne STL laut: {s0[:120]}")
s1 = KS.sicht_zeile(True, dict(im_bild=708, frei=101, verdeckt=574, streifend=33))
pruef("AUS" not in s1 and "574" in s1 and "101" in s1 and "708" in s1, f"T2 mit STL zaehlt: {s1[:120]}")
q = inspect.getsource(KS.sichtfotos_je_ecke)
pruef("sicht_zeile(" in q and "sicht_geprueft" in q, "T3 sichtfotos_je_ecke nutzt sicht_zeile und meldet sicht_geprueft")
print("test_ecken_sichtzeile: " + ("alle bestanden" if F == 0 else f"{F} Fehler")); sys.exit(1 if F else 0)
