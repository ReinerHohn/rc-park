#!/usr/bin/env python3
"""test_bestand_waechter_am_ort.py - P-W 16.12.2026 (Kurzkette kurz_20261216_170815, Zahlen aus dem Lauf).
(1) 'fehlt' vs 'Mass geaendert': Schlitz f03 Bestand 0,87-0,98 x 17,83-18,58, neu 0,87-0,95 x 18,38-18,58 (IoU 0,19) -> ROT bleibt, Zeile nennt 'am Ort ... MASS GEAENDERT'.
(2) gestrichenes Phantom wieder gebaut: gestrichen f03 4,165-4,482 x 19,571-19,751, neu 4,165-4,465 x 19,741-19,901 (IoU 0,03) -> ROT 'PHANTOM WIEDER GEBAUT'.
(3) Linie neben gestrichener Linie (Abstand < Laenge, IoU < Schwelle) -> KEIN Phantom (Diagonale einer Linie ist ihre Laenge).
Ohne die Funktionen (Stand vor P-W) fehlten beide Hinweise: (1) nannte nur den Verwurf 'fuellt zu 100 % Steinfarbe', (2) blieb gruen."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bauteil_bestand_waechter as W

F = 0


def pruef(ok, text):
    global F
    print(("  ok     " if ok else "  FEHLER ") + text)
    if not ok: F += 1


def bt(fam, fid, u0, u1, z0, z1): return dict(familie=fam, fassade=fid, seite="West", u0=u0, u1=u1, z0=z0, z1=z1, quelle="fenster_bau.json")


best = [bt("fenster", "f03", 0.87, 0.98, 17.826, 18.576)]
neu = [bt("fenster", "f03", 0.87, 0.95, 18.376, 18.576), bt("fenster", "f03", 4.165, 4.465, 19.741, 19.901), bt("linie_gesims", "f00", -5.76, 5.99, 27.475, 27.765)]
gestr = [dict(bauteil=bt("fenster", "f03", 4.165, 4.482, 19.571, 19.751), grund="Phantom: Einzelstein im Putz", freigabe="Nutzer 01.12.2026"),
         dict(bauteil=bt("linie_gesims", "f00", -4.27, 6.15, 27.93, 28.07), grund="Phantom: glatter Putz", freigabe="Nutzer 01.12.2026")]
V = W.vergleichen(best, neu, gestrichen=gestr)
r1 = [z for z in V["rot"] if "fehlt gegenueber Bestand" in z]
pruef(len(r1) == 1 and "MASS GEAENDERT" in r1[0] and "z 18.38..18.58" in r1[0], "1. Schlitz bleibt ROT und nennt das geschrumpfte Bauteil am Ort: " + (r1[0][:200] if r1 else "-"))
r2 = [z for z in V["rot"] if "PHANTOM WIEDER GEBAUT" in z]
pruef(len(r2) == 1 and "u +4.31" in r2[0], "2. gestrichenes Phantom (IoU 0,03, Mitte 0,16 m) als ROT erkannt: " + (r2[0][:160] if r2 else "-"))
pruef(not any("linie_gesims" in z and "PHANTOM" in z for z in V["rot"]), "3. Linie 0,38 m neben gestrichener Linie ist kein Phantom")
V0 = W.vergleichen(best, neu)
pruef(not any("PHANTOM" in z for z in V0["rot"]), "4. ohne 'gestrichen' keine Phantomzeile (altes Verhalten)")
print("test_bestand_waechter_am_ort:", F, "Fehler")
sys.exit(1 if F else 0)
