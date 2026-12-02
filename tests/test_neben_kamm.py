#!/usr/bin/env python3
"""test_neben_kamm.py - KET51 Runde 2 (02.12.2026, Koordinator: "blaues Feld der Tuer f04 an Ober-/Unterkante kammartige Zacken"): die GEOMETRIE ist glatt
(Zylindermantel in Zeilen 0,5 m, jede Zeile als Zickzack-Streifen schmaler Dreiecke), aber neben_details.auswahl nahm ein Dreieck nur, wenn seine MITTE im Kasten
lag. In einer Streifen-Zeile, die ueber die Kastenkante reicht, liegen die Mitten abwechselnd bei 1/3 und 2/3 der Zeilenhoehe -> jedes zweite Dreieck blau = KAMM
(haarfeine senkrechte Spitzen). Ursache-Klasse: Bauteil-Auswahl je ganzem Dreieck nach Mittelpunkt an Streifen-Triangulierung (Rundkoerper-Mantel, Faecher).
Folgen: Kamm im Bild, Ecken/m in stufigkeit_tor/zonen_frontbild aufgeblaeht, Sicht/Beleg und konvergenz zaehlen eine zerrissene Flaeche.
Regel jetzt: ein Dreieck gehoert dazu, wenn es den Kasten in u und z UEBERLAPPT (Mitte nur noch fuer die Tiefe w) - der Guard ecken_im_kasten (alle Ecken im
Kasten + Spielraum, 1122q Faecher bis zur Traufe) bleibt unveraendert.
  1. synthetisch: Zickzack-Streifen ueber der Kastenoberkante -> alle Dreiecke der Zeile gleich (kein Wechsel); ROT am alten Code (Wechsel je Dreieck).
  2. Guard unveraendert: Faecher-Splitter bis weit ueber den Kasten bleibt draussen; Dreieck ganz ausserhalb des Kastens bleibt draussen.
Echte Daten (Teilbau KET51 Tuer f04) per Bild geprueft: /media/oem/rcdaten/tmp/ket51/kamm_vorher.png -> kamm_nachher.png (294 -> 353 Dreiecke, kein Kamm).
"""
import os, sys
import numpy as np
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(os.path.dirname(HIER), "tools"))
import neben_details as ND

FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)


def streifen(u0, u1, z0, z1, n, w=0.0):
    """Zickzack-Streifen: n Spalten, je Spalte 2 Dreiecke (wie ein triangulierter Zylindermantel-Ring), Ebene y = w (o=0, d=x, n=y)."""
    T = []; us = np.linspace(u0, u1, n + 1)
    for a, b in zip(us[:-1], us[1:]):
        T.append([[a, w, z0], [b, w, z0], [a, w, z1]]); T.append([[b, w, z0], [b, w, z1], [a, w, z1]])
    return np.array(T, float)


def wechsel(sel):
    return int(np.sum(sel[1:] != sel[:-1]))


def main():
    B = dict(art="fassade", o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, 1.0], u0=0.0, u1=1.2, z0=0.3, z1=2.87, w0=-0.3, w1=0.3)
    print("1. Zickzack-Zeile ueber der Kastenoberkante (wie Zylinder f04 z 2,75..3,25)")
    T = streifen(0.1, 1.1, 2.75, 3.25, 40); s = ND.auswahl(T, B)
    pruef(wechsel(s) == 0, f"Zeile einheitlich (Wechsel {wechsel(s)}, ausgewaehlt {int(s.sum())}/{len(s)}) - Kamm = Wechsel > 0")
    pruef(s.all(), "Zeile ueberlappt den Kasten und liegt im Spielraum -> ganz Bauteil")
    T = streifen(0.1, 1.1, 0.0, 0.33, 40); s = ND.auswahl(T, B)
    pruef(wechsel(s) == 0, f"Unterkante z 0..0,33: Wechsel {wechsel(s)}")
    print("2. Guard unveraendert")
    fan = np.array([[[0.5, 0.0, 1.5], [0.6, 0.0, 1.5], [0.55, 0.0, 9.0]]])         # Mitte im Kasten? (z 4,0 nein) - Splitter bis zur Traufe
    fan2 = np.array([[[0.5, 0.0, 1.0], [0.6, 0.0, 1.0], [0.55, 0.0, 5.0]]])        # Mitte z 2,33 im Kasten, Spitze weit draussen
    pruef(not ND.auswahl(fan, B).any() and not ND.auswahl(fan2, B).any(), "Faecher-Splitter bis weit ueber den Kasten bleibt draussen")
    weg = streifen(0.1, 1.1, 3.5, 4.0, 4)
    pruef(not ND.auswahl(weg, B).any(), "Zeile ganz ueber dem Kasten (+ Spielraum) bleibt draussen")
    tief = streifen(0.1, 1.1, 1.0, 1.5, 4, w=1.0)
    pruef(not ND.auswahl(tief, B).any(), "Tiefe ausserhalb w0..w1 bleibt draussen")
    print(f"test_neben_kamm: {'FEHLER ' + str(len(FEHLER)) if FEHLER else 'alle ok'}")
    return 1 if FEHLER else 0


if __name__ == "__main__": sys.exit(main())
