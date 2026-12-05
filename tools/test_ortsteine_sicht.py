#!/usr/bin/env python3
"""test_ortsteine_sicht.py - synthetisch, < 2 s (05.12.2026, Abweichungsfinder Fleck auto12050603#3: Ostwand f02 rechte Turmkante glatt, im Foto Eckquader
z 27.6-34.7 an BEIDEN Kanten).

Ursache (Klasse): ortsteine.bestaetigen verlangte, dass ein Einzelfoto >= min_sicht (0,5) der GANZEN Zone (2,5-m-Streifen ab der Kante) als Stein/Putz sieht -
gezaehlt nur dort, wo auch das Mosaik Stein/Putz kennt (K > 0). Kennt das Mosaik selbst nur < 50 % des Streifens (Schattenputz dunkel = unbekannt, Himmel hinter
der Ecke), kann KEIN Foto die Kante bestaetigen, egal wie genau es uebereinstimmt (f02 Wandende: Mosaik 53 % bekannt, 0 von 35 Fotos, obwohl 4 Fotos zu 0,91-0,96
einig waren) -> Kante verworfen -> Turmkante ohne Ortsteine. Richtig: Sicht = Anteil der vom Mosaik GEKANNTEN Zellen, die das Foto ebenfalls klassiert.
Proben: ROT (a) Mosaik kennt 45 % der Zone, 3 gleiche Fotos -> 3 Bestaetigungen; (b) vertauschte Stein/Putz-Fotos bestaetigen weiterhin nicht;
(c) Foto ohne Daten in der Zone bestaetigt nicht; (d) voll gesehene Zone wie bisher bestaetigt.
"""
import os, sys, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import ortsteine as OT
F = 0


def pruef(ok, t):
    global F; print(("  ok     " if ok else "  FEHLER ") + t); F += not ok


def wand(rng, stein_b=70, putz_b=20, dunkel=True, tausch=False):
    """Zone 200 x 200 Zellen: Ortsteine (lang/kurz im Wechsel) ab Spalte 0, dahinter heller Putz, Rest dunkler Schattenputz (unbekannt) bzw. heller Putz."""
    st, pu, ds = (165, 85, 70), (235, 230, 222), (70, 70, 72)
    im = np.zeros((200, 200, 3), np.float32); im[:] = ds if dunkel else pu
    for i in range(0, 200, 20):
        b = stein_b if (i // 20) % 2 == 0 else stein_b - 25
        im[i:i + 20, :b] = pu if tausch else st; im[i:i + 20, b:b + putz_b + (stein_b - b)] = st if tausch else pu
    return np.clip(im + rng.normal(0, 3, im.shape), 0, 255).astype(np.uint8)


def main():
    rng = np.random.default_rng(5)
    mos = wand(rng); kl = OT.klassen(mos); bek = float((kl > 0).mean())
    cols = np.arange(200); zone = [(0, 200, cols)]
    pruef(bek < 0.5, f"Attrappe: Mosaik kennt nur {bek:.2f} der Zone (< 0,5)")
    einz = [dict(rgb=wand(rng), dy=0, dx=0) for _ in range(3)]
    n = OT.bestaetigen(einz, kl, zone)[0]
    pruef(n == 3, f"ROT (a) 3 gleiche Fotos bestaetigen die halb bekannte Kante: {n} von 3")
    falsch = [dict(rgb=wand(rng, tausch=True), dy=0, dx=0) for _ in range(3)]
    n = OT.bestaetigen(falsch, kl, zone)[0]
    pruef(n == 0, f"(b) Fotos mit vertauschtem Stein/Putz bestaetigen nicht: {n}")
    leer = [dict(rgb=np.zeros_like(mos), dy=0, dx=0) for _ in range(3)]
    n = OT.bestaetigen(leer, kl, zone)[0]
    pruef(n == 0, f"(c) Fotos ohne Daten in der Zone bestaetigen nicht: {n}")
    halb = []
    for _ in range(3):
        a = wand(rng); a[:, :60] = 0; halb.append(dict(rgb=a, dy=0, dx=0))  # sieht nur den Rest - weniger als die Haelfte des Bekannten
    n = OT.bestaetigen(halb, kl, zone)[0]
    pruef(n == 0, f"(c2) Foto sieht < Haelfte der bekannten Zellen: bestaetigt nicht: {n}")
    voll = wand(rng, dunkel=False); klv = OT.klassen(voll)
    n = OT.bestaetigen([dict(rgb=wand(rng, dunkel=False), dy=0, dx=0) for _ in range(3)], klv, zone)[0]
    pruef(n == 3, f"(d) voll bekannte Zone ({float((klv > 0).mean()):.2f}) wie bisher: {n} von 3")
    print(f"test_ortsteine_sicht: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
