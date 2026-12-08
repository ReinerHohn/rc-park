#!/usr/bin/env python3
"""test_urteil_zusammenlegung.py - kette_urteil.bauteile_urteil: ZUSAMMENGELEGTE Bauteilgruppe ist nicht 'weg' (08.12.2026, Urteil 220518).
Fall: Stand/Vorlauf 'Ortsteine/Eckverzahnung Fassade f03 am Wandende' z 27,8..31,0 (6 Lagen) + z 32,0..35,7 (8 Lagen); Lauf EINE Gruppe z 27,6..35,7 (14 Lagen,
24 Steine). Die Mittelpunkt-Paarung (PAAR_M/NAH_M) paarte nur eine Stand-Gruppe, die andere zaehlte als 'NEU Bauteil weg' - obwohl gebaut (Messgeraet-Fehler).
  R  echte Namen -> beide Stand-Gruppen gepaart, KEIN NEU, Grund 'zusammengelegt'. ROT mit altem Code (1 NEU).
  G  Gegenprobe: Lauf-Gruppe deckt den Stand-Bereich NICHT mehrheitlich (z 33,0..35,7 gegen 27,8..31,0) -> bleibt NEU (weg).
  A  andere Fassade gleicher Hoehe deckt nicht (Gruppe = Bauart + Fassade).
Aufruf: python3 -I tools/test_urteil_zusammenlegung.py (KU_PFAD=<alte kette_urteil.py> = rote Probe)."""
import os, sys, importlib.util
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
pfad = os.environ.get("KU_PFAD") or os.path.join(HIER, "kette_urteil.py")
spec = importlib.util.spec_from_file_location("ku_probe", pfad); KU = importlib.util.module_from_spec(spec); spec.loader.exec_module(KU)
F = 0


def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F += 1


def el(name): return dict(name=name, klasse="vektor_fotomass")


A = "Ortsteine/Eckverzahnung Fassade f03 am Wandende: 8 Lagen (14 Steine), z 32.0..35.7, lang 1.48 / kurz 1.14 m, Zahnung 0.86"
B = "Ortsteine/Eckverzahnung Fassade f03 am Wandende: 6 Lagen (8 Steine), z 27.8..31.0, lang 1.23 / kurz 0.80 m, Zahnung 0.80"
C = "Ortsteine/Eckverzahnung Fassade f03 am Wandende: 41 Lagen (113 Steine), z 8.9..26.3, lang 2.14 / kurz 1.88 m, Zahnung 0.68"
L1 = "Ortsteine/Eckverzahnung Fassade f03 am Wandende: 14 Lagen (24 Steine), z 27.6..35.7, lang 1.21 / kurz 0.87 m, Zahnung 0.38"
L2 = "Ortsteine/Eckverzahnung Fassade f03 am Wandende: 40 Lagen (108 Steine), z 8.9..26.2, lang 2.10 / kurz 1.76 m, Zahnung 0.64"


def main():
    print(f"test_urteil_zusammenlegung ({os.path.basename(pfad)}):")
    S = [el(A), el(B), el(C)]
    U = KU.bauteile_urteil(S, [el(L1), el(L2)], S)
    neu = [z for z in U["zeilen"] if z["ampel"] == "NEU"]
    pruef(not neu, f"R: zusammengelegte Gruppe 27,6..35,7 deckt 27,8..31,0 und 32,0..35,7 -> kein NEU ({[(z['id'], z['grund']) for z in neu]})")
    pruef(any("zusammengelegt" in z["grund"] for z in U["zeilen"]), "R: Grund nennt die Zusammenlegung")
    U = KU.bauteile_urteil(S, [el(L1.replace("27.6..35.7", "33.0..35.7")), el(L2)], S)
    pruef(any(z["ampel"] == "NEU" and "27.8" in z["stand"] for z in U["zeilen"]), "G: Lauf-Gruppe 33,0..35,7 deckt 27,8..31,0 nicht -> NEU bleibt")
    U = KU.bauteile_urteil(S, [el(L1.replace("f03", "f01")), el(L2)], S)
    pruef(sum(z["ampel"] == "NEU" for z in U["zeilen"]) == 2, "A: gleiche Hoehe an anderer Fassade deckt nicht -> beide oberen Gruppen NEU")
    print(f"ERGEBNIS: {F} Fehler")
    return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
