#!/usr/bin/env python3
"""test_finder_schwere_kantenflaeche.py - FINDER-LUECKE 'gesehen, aber zu klein gewichtet' (11.12.2026, Planschritt P-J, Sued-Torbogen f01).

Anlass: Der Sued-Torbogen der Kette war fast rund statt spitz (Lauf kurz_20261210_230349). Der Abweichungsfinder sah ihn (Befund 66 zuviel_kante
[-7,49 17,14 4,97], abw 0,33 m), reihte ihn aber auf Rang 66 von 123 (S 0,208). Ursache-KLASSE (Messgeraet, nicht Bauteil): die Flaeche eines
KANTENflecks war Linienpixel x 3 px Breite = 3 x Laenge x (m je px). Damit
  (a) wuchs die Schwere mit dem KAMERAABSTAND (Fernblick 6 cm/px = doppelt so schwer wie Nahblick 1,5 cm/px bei derselben Kante) - Torbogen,
      Fuss und Durchfahrt werden aus der Strasse nah fotografiert, Dach/Umgang/Laterne nur aus der Ferne;
Fix (SCHWERE_KANTENFLAECHE): Schwere-Flaeche = Kantenlaenge m (Summe m je px) x Toleranzband TOL_M. Mindestfleck und Buendeln bleiben auf der
alten Flaeche (gleiche Befundmenge). Verworfen: Laenge x Abweichung (Rauschflecken ohne Partnerkante liegen an der Kappe und wuchsen staerker als
echte Fehler, test_abweichung_bogen_umriss rot) - darum K2: die Abweichung selbst bevorzugt nichts.
  K1 gleiche 3D-Kante, gleiche Abweichung, Nah- und Fernfoto -> gleiche Schwere-Flaeche (+-10 %); alt: Faktor 4.
  K2 Abweichung an der Kappe (0,6 m) bekommt keine groessere Schwere-Flaeche als 0,21 m (Rauschflecken ohne Partnerkante nicht bevorzugt).
  K3 Gruppe: dieselbe Kante in 3 Nahfotos (1,5 cm/px) gegen 3 Fernfotos (6 cm/px) -> gleiche Schwere (+-10 %); alt: Fernblick doppelt so schwer.
  K4 Mindestfleck-Flaeche (flaeche_m2) unveraendert durch den Schalter (Befundmenge gleich).
Rot mit altem Lineal: RCPARK_TEST_ALTES_LINEAL=1 setzt SCHWERE_KANTENFLAECHE=False (K1-K3 rot). Ohne GPU, < 5 s.
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_finder_schwere_kantenflaeche.py
"""
import sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import abweichungsfinder as AF

if os.environ.get("RCPARK_TEST_ALTES_LINEAL") == "1": AF.SCHWERE_KANTENFLAECHE = False
F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


def strich(mpp, abw_m, laenge_m=2.0, nr="a", z=5.0, art="zuviel_kante"):
    """Waagerechte Modellkante laenge_m lang, im Bild 1 px dick, mpp m je px, jedes Pixel abw_m neben der Fotokante -> Flecken (flecken())."""
    n = int(round(laenge_m / mpp)); H, W = 40, n + 40
    maske = np.zeros((H, W), bool); maske[20, 20:20 + n] = True
    wert = np.zeros((H, W), np.float32); wert[maske] = abw_m
    P3 = np.full((H, W, 3), np.nan, np.float32); xs = np.arange(W, dtype=np.float32)
    P3[20, :, 0] = (xs - 20) * mpp; P3[20, :, 1] = 0.0; P3[20, :, 2] = z
    mppk = np.full((H, W), mpp, np.float32); teil = np.full((H, W), 5.0, np.float32)
    return AF.flecken(maske, wert, P3, mppk, teil, art, nr)


nah = strich(0.015, 0.4)[0]; fern = strich(0.06, 0.4)[0]
r_neu = fern["fs_m2"] / nah["fs_m2"]; r_alt = fern["fl_m2"] / nah["fl_m2"]
pruef(abs(r_neu - 1.0) <= 0.1, f"K1 Kameraabstand: Schwere-Flaeche fern/nah {r_neu:.2f} (soll 1 +- 0,1; altes Streifenmass {r_alt:.2f})")

g = strich(0.03, 0.6)[0]; k = strich(0.03, 0.21)[0]
r2 = g["fs_m2"] / k["fs_m2"]
pruef(r2 <= 1.0 + 1e-6, f"K2 Abweichung 0,6 gegen 0,21 m: Schwere-Flaeche x {r2:.2f} (soll <= 1, Kappe nicht bevorzugt)")


def gruppe(mpp, abw_m, z):
    fl_ = [dict(strich(mpp, abw_m, nr=f"f{i}_{z}", z=z)[0]) for i in range(3)]
    infos = {x["nr"]: dict(nr=x["nr"]) for x in fl_}
    P = np.concatenate([x["P"] for x in fl_])
    b = AF.gruppe_werten("zuviel_kante", fl_, [1.0] * len(fl_), P, infos)
    return b[0]


bogen = gruppe(0.015, 0.33, 5.0); dach = gruppe(0.06, 0.33, 40.0)
r3 = dach["schwere"] / max(bogen["schwere"], 1e-9)
pruef(abs(r3 - 1.0) <= 0.1, f"K3 dieselbe Kante nah S {bogen['schwere']} / fern S {dach['schwere']} = {r3:.2f} (soll 1 +- 0,1; Sued-Torbogen-Fall: nah fotografiert)")

alt = AF.SCHWERE_KANTENFLAECHE
AF.SCHWERE_KANTENFLAECHE = not alt; a2 = strich(0.03, 0.4)[0]; AF.SCHWERE_KANTENFLAECHE = alt; a1 = strich(0.03, 0.4)[0]
pruef(abs(a1["fl_m2"] - a2["fl_m2"]) < 1e-9 and "flaeche_schwere_m2" in bogen, f"K4 Mindestfleck-Flaeche unabhaengig vom Schalter ({a1['fl_m2']:.4f}), Ausgabe flaeche_schwere_m2")

print("FERTIG", "rot" if F else "gruen", f"({len(F)} Fehler)")
sys.exit(1 if F else 0)
