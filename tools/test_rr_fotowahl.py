#!/usr/bin/env python3
"""test_rr_fotowahl.py - Rueckrechnung nutzt die EINE Fotowahl (tools/fotowahl.py) (03.12.2026).
Befund: echt 03.12. Durchfahrt f00 - rueckrechnung_kette nahm Fotos nur nach Geometrie (bauteil_korrektur.fotos_fuer_zone), das verwackelte
IMG_20261106_113432 zaehlte mit. Jetzt: doppelter Vorrat -> fotowahl_filter (Grund je Foto) -> auf --fotos auffuellen.
Prueft ohne Bilder/GPU: (1) fotowahl_filter streicht genau die Fotos, die fotowahl.fotowahl ausschliesst, Reihenfolge bleibt, Grund im info;
(2) Fehler in der Fotowahl -> laute WARNUNG + alter Weg (nie still); (3) der Kettenpfad ruft fotowahl_filter auf und fuellt auf (Quelltextprobe).
Echt-Beleg: /media/oem/rcdaten/tmp/rueckrechnung_0312/logs/kette_fw1.log (113431/113432 "unscharf/verwackelt").
Verwandt: tools/test_eine_fotowahl.py, tools/test_foto_suche.py. Vorlaeufer: keiner.
Aufruf: python3 -I tools/test_rr_fotowahl.py"""
import os, sys, io, contextlib, inspect
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rueckrechnung_kette as RK
import fotowahl as FW
import foto_suche as FS

F = 0
def pruef(ok, text):
    global F
    print(("  ok    " if ok else "  FEHLER ") + text)
    if not ok: F += 1

GEO = dict(o=[0, 0], d=[1, 0], n=[0, 1], u0=0, u1=1, z0=0, z1=1, w0=-0.5, w1=1.5)
fotos = ["a", "verwackelt", "b", "fern", "c"]
FS.kameras_objekt = lambda objp, daten=None: ({n: object() for n in fotos}, None, None)
FW.fotowahl = lambda kams, zone, bl, ml: dict(gewaehlt=["a", "b", "c"], ausgeschlossen={"verwackelt": "unscharf/verwackelt", "fern": "zu fern", "fremd": "x"})
RK._KAMS.clear()
neu, info = RK.fotowahl_filter(fotos, GEO, "/x/objekt.json", "/x", {"frei": 5})
pruef(neu == ["a", "b", "c"], f"streicht ausgeschlossene, Reihenfolge bleibt: {neu}")
pruef(info.get("fotowahl_aus") == {"verwackelt": "unscharf/verwackelt", "fern": "zu fern"} and info.get("frei") == 5, "Grund je Foto im info, altes info bleibt")

def kaputt(*a, **k): raise RuntimeError("kein kam.json")
FS.kameras_objekt = kaputt; RK._KAMS.clear(); buf = io.StringIO()
with contextlib.redirect_stdout(buf): neu, info = RK.fotowahl_filter(fotos, GEO, "/y/objekt.json", "/y")
pruef(neu == fotos and "WARNUNG" in buf.getvalue() and "fotowahl_fehler" in info, "Fehler -> laute WARNUNG + alter Weg")

q = inspect.getsource(RK.kette)
pruef("fotowahl_filter(" in q and "fotos[:a.fotos]" in q and "2 if FOTOWAHL_AN" in q, "Kettenpfad: doppelter Vorrat, Fotowahl, auffuellen")
pruef(RK.FOTOWAHL_AN == (os.environ.get("RCPARK_RR_FOTOWAHL", "1") != "0"), "Schalter RCPARK_RR_FOTOWAHL (Standard an)")
print(f"ERGEBNIS: {'OK' if F == 0 else f'{F} FEHLER'}")
sys.exit(1 if F else 0)
