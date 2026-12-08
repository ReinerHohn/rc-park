#!/usr/bin/env python3
"""test_schlitz_mosaik_parallaxe.py - KLASSEN-MELDER 'Mosaik weicht von der Einzelfoto-Formfamilie ab' in tools/schlitze_wandbild.py (08.12.2026).

Befund (Kurzkette 220518 = int1208j + West-Fix 'Messflaeche = Koerper'): Schlitz West f03 u 4,17-4,46 z 19,74-19,90 (Bestand + Vorlauf 194055: 17 von 18
Einzelfotos) wurde STILL verworfen: 'Formfamilie nur in 0 von 18'. Das Wandbild zeigte ihn verschmiert (Kasten 0,28 x 0,10 m), sieben scharfe Einzelfotos
sahen ihn untereinander einig 0,28-0,32 x 0,16-0,18 m ('andere Form'). Nullkontrolle: alle Laeufe mit frischem Wandbild UND Anzug (1207 12:55/15:56/16:29)
fanden ihn, beide Laeufe mit Messflaeche = Koerper (120747, 220518) verwarfen ihn. Niemand meldete, WARUM - die Klasse (Messflaeche neben der Wand ->
Parallaxe -> Mosaik verschmiert) blieb unsichtbar.
  R  echte Zahlen 220518: Mosaik 0,28 x 0,10, Einzelfotos 7 x ~0,30 x 0,16 -> Meldung (n 7, h ~0,16). ROT mit altem Code (Funktion fehlt).
  G  Gegenprobe: 'andere Form' streut wild (Schatten/Steine, keine Familie) -> keine Meldung.
  K  zu wenige Fotos (< min_fotos) -> keine Meldung.
  S  Quelltext: bestaetigen() sammelt die Formen nur, wenn eine Liste uebergeben wird (Signatur rueckwaertsvertraeglich), main meldet 'SCHLITZ MOSAIK-PARALLAXE'.
Aufruf: python3 -I tools/test_schlitz_mosaik_parallaxe.py  (SW_PFAD=<alte schlitze_wandbild.py> = rote Probe)."""
import os, sys, inspect, importlib.util
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
pfad = os.environ.get("SW_PFAD") or os.path.join(HIER, "schlitze_wandbild.py")
spec = importlib.util.spec_from_file_location("schlitze_probe", pfad); SW = importlib.util.module_from_spec(spec); spec.loader.exec_module(SW)
F = 0


def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F += 1


def main():
    print(f"test_schlitz_mosaik_parallaxe ({os.path.basename(pfad)}):")
    if not hasattr(SW, "mosaik_parallaxe"):
        pruef(False, "R: schlitze_wandbild.mosaik_parallaxe fehlt - Schlitz f03 z 19,8 (7 Einzelfotos einig 0,30 x 0,16 gegen Mosaik 0,28 x 0,10) still verworfen")
        print(f"ERGEBNIS: {F} Fehler"); return 1
    k = dict(u0=4.165, u1=4.445, z0=19.681, z1=19.781)
    andere = [(0.30, 0.16), (0.32, 0.16), (0.31, 0.16), (0.28, 0.16), (0.30, 0.18), (0.30, 0.16), (0.28, 0.16)]
    r = SW.mosaik_parallaxe(k, andere)
    pruef(bool(r) and r["n"] == 7 and abs(r["h"] - 0.16) < 0.01 and abs(r["mosaik_h"] - 0.10) < 0.005, f"R: Meldung fuer den Fall 220518 ({r})")
    wild = [(0.05, 0.40), (0.60, 0.08), (0.20, 0.20), (0.90, 0.30), (0.12, 0.70)]
    pruef(SW.mosaik_parallaxe(k, wild) is None, "G: wild streuende 'andere Form' (keine Familie) -> keine Meldung")
    pruef(SW.mosaik_parallaxe(k, andere[:2]) is None, "K: nur 2 Fotos (< 3) -> keine Meldung")
    sig = inspect.signature(SW.bestaetigen)
    pruef("andere" in sig.parameters and sig.parameters["andere"].default is None, "S: bestaetigen(..., andere=None) rueckwaertsvertraeglich")
    src = inspect.getsource(SW.main)
    pruef("SCHLITZ MOSAIK-PARALLAXE" in src and "mosaik_parallaxe(k, andere_" in src, "S: main meldet die Klasse als Zeile + Feld mosaik_parallaxe")
    print(f"ERGEBNIS: {F} Fehler")
    return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
