#!/usr/bin/env python3
"""test_oeffnungen_ganze_wandbreite.py - Befund 18.12.2026 (Kurzkette kurz_20261218_171934, bauplan_oeffnungen_aussen dauerrot 17 Laeufe):
Fassade f07 = 0,56 m breiter LoD2-Wandstreifen (u -0,171..0,388) am Treppenturm; die 'bogen'-Zone u -0,167..0,385 (z 12..13) fuellt die GANZE Wandbreite.
Eine Wandoeffnung braucht Wand links UND rechts (Pfeiler/Laibung). Fuellt die Zone die ganze Breite, ist es kein Loch in DIESER Wand (Koerper davor/dahinter),
und die fehlende Tiefenkarte (Sweep dort NICHT BELASTBAR) darf nicht 'UNENTSCHIEDEN rc 3' ergeben. Klasse: Zone ohne Wandstreifen beidseits. < 1 s."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import oeffnungen_wandbild as O

F7 = dict(id="f07", u=[-0.17074176606317076, 0.3882608996695202])          # Rohdaten fassaden.json des Laufs
F00 = dict(id="f00", u=[-6.0, 6.0])
fehler = []
def pruef(b, t):
    if not b: fehler.append(t)
fn = getattr(O, "zone_ganze_wandbreite", None)
pruef(fn is not None, "zone_ganze_wandbreite fehlt")
if fn:
    pruef(fn(F7, [-0.167, 0.385, 12.03, 12.986]) is True, "f07-Zone fuellt die ganze Wandbreite -> True")
    pruef(fn(F00, [-2.4, 2.4, 0.0, 6.0]) is False, "Tor 4,8 m in 12 m Wand -> False")
    pruef(fn(F00, [-5.97, 0.0, 0.0, 6.0]) is False, "nur eine Seite am Rand (links) -> False (rechts Wand)")
    pruef(fn(dict(id="x"), [0, 1, 0, 1]) is False, "ohne Wandbreite kein Urteil -> False")
    pruef(fn(F7, [-0.05, 0.27, 12.03, 12.986]) is False, "Zone laesst links 0,12 m / rechts 0,12 m Wand -> False (Pfeiler da)")
print(("OK" if not fehler else "FEHLER " + "; ".join(fehler)) + " oeffnungen ganze Wandbreite")
sys.exit(1 if fehler else 0)
