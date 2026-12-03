#!/usr/bin/env python3
"""test_eine_fotowahl.py - WAECHTER "eine Fotowahl" (03.12.2026, Nutzer: "Warum haben wir es nicht schon lange drin? Ich dachte, das ist die Methode").
Lehre: Bis 03.12. hatte jede Stufe ihre eigene Fotowahl (10 Funktionen in tools/), die Rueckrechnung gar keine -> verwackelte Fotos zaehlten mit.
Seit Merge e34c2f034 gibt es EINE Fotowahl je Bauteil: tools/fotowahl.py. Neue Entscheidungslogik gehoert dorthin.
Regel: Eine Funktion mit Fotowahl-Namen (gute_fotos, fotos_waehlen, foto_wahl, waehle_fotos, beste_fotos, fotos_auswaehlen) ausserhalb von
tools/fotowahl.py ist ROT - ausser sie steht in ALT (Bestand 03.12., wird auf fotowahl.py umgestellt; die Liste darf nur schrumpfen).
Verwandt: tools/fotowahl.py, tools/test_foto_suche.py. Vorlaeufer: keiner.
Aufruf: python3 -I tools/test_eine_fotowahl.py  (rc 0 = gruen, 1 = rot)"""
import os, re, sys

T = os.path.dirname(os.path.abspath(__file__))
MUSTER = re.compile(r"^\s*def (gute_fotos|fotos_waehlen|foto_wahl|waehle_fotos|beste_fotos|fotos_auswaehlen)\b", re.M)
ZENTRAL = "fotowahl.py"
# Bestand 03.12.2026 (vor der zentralen Fotowahl). Nur entfernen, nie ergaenzen.
# 03.12.2026 umgestellt und gestrichen: endmodell_tor.py, vordach_profil.py, oeffnung_bauart.py, dach_wandbild.py (tools/test_fotowahl_stufen.py)
ALT = {"editor_modell.py", "hintergrundhaus.py", "kante_signiert.py", "kanten_tor.py", "param_suche.py", "rueckprojektion.py"}


def funde(ordner=None):
    ordner = ordner or T; out = {}
    for n in sorted(os.listdir(ordner)):
        if not n.endswith(".py") or n == ZENTRAL or n == os.path.basename(__file__): continue
        try: s = open(os.path.join(ordner, n), encoding="utf-8", errors="replace").read()
        except OSError: continue
        m = MUSTER.findall(s)
        if m: out[n] = m
    return out


def main():
    f = funde(); neu = {k: v for k, v in f.items() if k not in ALT}
    weg = sorted(ALT - set(f))
    if not os.path.exists(os.path.join(T, ZENTRAL)):
        print("ROT: tools/fotowahl.py fehlt (zentrale Fotowahl)"); return 1
    if neu:
        for k, v in neu.items(): print(f"ROT: eigene Fotowahl in tools/{k}: {', '.join(v)} -> tools/fotowahl.py benutzen")
        return 1
    print(f"OK: eine Fotowahl (tools/fotowahl.py); Altbestand noch {len(ALT) - len(weg)} Werkzeuge" +
          (f", schon umgestellt: {', '.join(weg)} (aus ALT streichen)" if weg else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
