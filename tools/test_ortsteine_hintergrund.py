#!/usr/bin/env python3
"""test_ortsteine_hintergrund.py - synthetisch, < 2 s (05.12.2026, BL3 / Abweichungsfinder auto12050603#3: Ostwand f02 rechte Turmkante glatt, im Foto Eckquader).

Ursache (Klasse): ortsteine.steinkante nahm den ersten Steinlauf von aussen als Wandkante. Hinter der Ecke sieht das entzerrte Wandbild HINTERGRUND (Nachbardach,
rot/braun = farblich 'Stein', f02: 0,3 m breit) - als erster Lauf von aussen gewaehlt, lag die Kante 0,7 m neben der Wand, die Lagen wurden ueber Nachbarhaus/Himmel
gesetzt, Tor IoU 0,53 -> Kante verworfen -> Turmkante glatt. Richtig: ein durch Nicht-Stein abgetrennter Aussenstreifen vor weiterem Wandstein ist Hintergrund.
Proben: ROT (a) Hintergrundstreifen + Luecke + Wandstein -> Kante am Wandstein; (b) durchgehender Wandstein (kein Streifen) -> Kante wie bisher an der Aussenkante;
(c) Aussenstreifen, danach nur Putz (kein weiterer Stein) -> bleibt Kante (nichts verworfen, was Wand sein koennte); (d) beide Richtungen.
"""
import os, sys, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import ortsteine as OT
F = 0
C = 0.02


def pruef(ok, t):
    global F; print(("  ok     " if ok else "  FEHLER ") + t); F += not ok


def karte(aussen=(0, 15), luecke=(15, 21), wand_ab=21, wandstein=True, richtung=1):
    """Klassenbild 400 x 300 (Spalte 0 = LoD2-Kante, Wand in +x): aussen Hintergrundstein, Luecke hell (Himmel/Putz-Klasse), dann Wandstein (lang/kurz im Wechsel) + Putz."""
    kl = np.full((400, 300), 2, np.int8)
    kl[:, aussen[0]:aussen[1]] = 1; kl[:, luecke[0]:luecke[1]] = 2
    if wandstein:
        for i in range(0, 400, 20):
            b = 70 if (i // 20) % 2 == 0 else 40; kl[i:i + 20, wand_ab:wand_ab + b] = 1
    else:
        kl[:, wand_ab:] = 2
    return kl if richtung > 0 else kl[:, ::-1].copy()


def main():
    kl = karte(); j = OT.steinkante(kl, C, 0, 1)
    pruef(abs(j - 21) <= 2, f"ROT (a) Hintergrundstreifen (Spalte 0-15) + Luecke -> Kante am Wandstein (Spalte 21): {j}")
    j = OT.steinkante(karte(richtung=-1), C, 299, -1)
    pruef(abs(j - (299 - 21)) <= 2, f"ROT (a2) gleiche Karte gespiegelt (Wandende rechts): {j} (soll {299 - 21})")
    kl = karte(aussen=(0, 21), luecke=(21, 21)); j = OT.steinkante(kl, C, 0, 1)
    pruef(j <= 2, f"(b) durchgehender Wandstein ab Spalte 0 -> Kante bleibt aussen: {j}")
    kl = karte(wandstein=False); j = OT.steinkante(kl, C, 0, 1)
    pruef(j <= 2, f"(c) Aussenstreifen, dahinter nur Putz -> bleibt Kante: {j}")
    kl = karte(luecke=(15, 17), wand_ab=17); j = OT.steinkante(kl, C, 0, 1)
    pruef(j <= 2, f"(d) nur 4-cm-Luecke (Fuge im Stein) trennt nicht: {j}")
    print(f"test_ortsteine_hintergrund: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
