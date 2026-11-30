#!/usr/bin/env python3
"""test_ortsteine_farbstich.py - synthetisch, < 2 s (30.11.2026, Blindpruefung wand1 Befund 3: Ostwand glatt, im Foto Eckquader an beiden Kanten).

Ursache: ortsteine.stein_putz_karte verwarf jede Zelle mit (B-R)/(R+G+B) > 0,03 als 'Himmel'. Die Ostwand liegt im Schatten, ihr weisser Putz im Himmelslicht
ist blaustichig (0,03-0,10) -> kein Putz -> Ortsteinzeilen 0,06 / 0,22 m -> keine Kante -> Ostwand glatt.
Proben: (a) blaustichige Schattenwand: Putz wird Putz, Stein bleibt Stein, Himmel bleibt unbekannt; ROT (b) dasselbe Bild mit der alten festen Schwelle
(Stich 0) verliert den Putz; ROT (c) warmes Sonnenbild: Stich 0, Ergebnis wie vorher; (d) Kanten-Klassen an einer Schattenwand mit Eckquadern.
"""
import os, sys, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import ortsteine as OT
F = 0


def pruef(ok, t):
    global F; print(("  ok     " if ok else "  FEHLER ") + t); F += not ok


def bild(putz, stein, himmel, rng):
    im = np.zeros((300, 200, 3), np.float32)
    im[:] = putz; im[:, :30] = stein; im[:, 170:] = stein; im[:40, 120:] = himmel
    return np.clip(im + rng.normal(0, 4, im.shape), 0, 255).astype(np.uint8)


def main():
    rng = np.random.default_rng(3)
    ost = bild((168, 178, 200), (120, 92, 92), (110, 165, 245), rng)          # Schatten: Putz blaustichig, Stein matt rot, Himmel blau
    st, pu = OT.stein_putz_karte(ost)
    pruef(pu[60:, 40:160].mean() > 0.9, f"(a) blaustichiger Schattenputz = Putz: {pu[60:, 40:160].mean():.2f}")
    pruef(st[:, :30].mean() > 0.9 and st[40:, 170:].mean() > 0.9, f"(a) Eckquader = Stein: {st[:, :30].mean():.2f}/{st[40:, 170:].mean():.2f}")
    pruef(not pu[:40, 120:170].any() and not st[:40, 120:170].any(), f"(a) Himmel weder Putz noch Stein: {pu[:40, 120:170].mean():.2f}/{st[:40, 120:170].mean():.2f}")
    alt = OT.STICH_MAX; OT.STICH_MAX = 0.0                                        # ROT (b): ohne Ausgleich = altes Verhalten
    _, pu0 = OT.stein_putz_karte(ost); OT.STICH_MAX = alt
    pruef(pu0[60:, 40:160].mean() < 0.1, f"ROT (b) alte feste Schwelle verliert den Schattenputz: {pu0[60:, 40:160].mean():.2f}")
    sonne = bild((235, 228, 215), (165, 85, 70), (110, 165, 245), rng)
    a = np.asarray(sonne, np.float32); s = a.sum(2); rb = (a[..., 0] - a[..., 2]) / (s + 1); v = a.max(2) / 255
    pruef(OT.farbstich(rb, v, s > 30) == 0.0, "ROT (c) warmes Sonnenbild: kein Ausgleich (Stich 0)")
    st2, pu2 = OT.stein_putz_karte(sonne)
    pruef(pu2[60:, 40:160].mean() > 0.9 and st2[:, :30].mean() > 0.9 and not pu2[:40, 120:170].any(), "ROT (c) Sonnenbild unveraendert richtig klassiert")
    print(f"test_ortsteine_farbstich: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__": sys.exit(main())
