#!/usr/bin/env python3
"""test_ortsteine_parallaxe.py - synthetisch, < 3 s (05.12.2026, Abweichungsfinder Fleck auto12051417#1 'versetzt' Ost z 35, Element ortsteine_f02_z278-360).

Ursache (Klasse): Hinter einer Turmecke zeigt das entzerrte Wandbild HINTERGRUND (Stadt: weisse Fassaden = 'Putz', rote Daecher = 'Stein'), der bis an die
Wand reicht - OHNE trennende Nicht-Stein-Luecke. ortsteine.steinkante (BL3-Regel braucht eine Luecke) nahm ihn als Wand: Kante 0,9 m zu weit aussen, kanten_zonen
mass die Steinbreite bis zur ersten weissen Hintergrundfassade (kurz 0,2 m), Tor IoU 0,54 -> Wandende f02 z 27,8-36,0 nie gebaut, Finder sah die Zickzack-Kante
im Foto ohne Modellkante ('versetzt', 58/58 Fotos). Physik statt Farbe: die Wand liegt in der Entzerrungsebene - alle ausgerichteten Einzelfotos zeigen dort
dasselbe; Hintergrund hinter der Ecke wandert je Blickpunkt (Parallaxe) -> grosse Abweichung zwischen den Fotos. Fix: ortsteine.parallaxe_hintergrund.
Proben: ROT (a) Hintergrund ohne Luecke + Parallaxe -> Kante am Wandstein; (a2) gespiegelt; (b) ruhige Wand bis zur Kante (Stein durchgehend, keine Parallaxe)
-> nichts maskiert; (c) zu wenig Fotos -> nichts behauptet; (d) Helligkeitsunterschiede je Foto (Belichtung) sind keine Parallaxe;
(e) Ausrichtungs-Restfehler +-4 cm an Stein/Putz-Kontrast sind keine Parallaxe (sonst verlor f01 oben echte Ortsteine).
"""
import os, sys, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import ortsteine as OT
F = 0
C = 0.02
WAND_AB = 45          # Spalte der echten Ecke (0,9 m innerhalb der LoD2-Kante, wie f02)


def pruef(ok, t):
    global F; print(("  ok     " if ok else "  FEHLER ") + t); F += not ok


def szene(n_fotos=8, hintergrund=True, gain_streu=0.0, seed=3, wackel=0):
    """Mosaik + ausgerichtete Einzelfotos, 300 x 300 Zellen, Spalte 0 = LoD2-Kante, Wand in +x. Wand: Putz hell (200) + Zickzack-Stein dunkelrot ab WAND_AB.
    Hintergrund Spalte 0..WAND_AB: abwechselnd weisse Fassaden und rote Daecher, je Foto um bis zu 0,5 m verschoben (Parallaxe)."""
    rng = np.random.default_rng(seed)
    wand = np.zeros((300, 300, 3), np.float32); wand[:] = (205, 200, 195)
    for i in range(0, 300, 20):
        b = 70 if (i // 20) % 2 == 0 else 40; wand[i:i + 20, WAND_AB:WAND_AB + b] = (150, 60, 50)
    wand += rng.normal(0, 4, wand.shape).astype(np.float32)

    def hg(versatz):
        a = np.zeros((300, 300, 3), np.float32)
        for k in range(-10, 30):                                       # Streifen 12 Zellen breit, wechselnd Fassade/Dach, je Zeilenblock andere Phase
            x0 = k * 12 + versatz
            for i in range(0, 300, 37):
                col = (230, 228, 225) if (k + i // 37) % 2 == 0 else (160, 70, 55)
                a[i:i + 37, max(0, x0):max(0, x0 + 12)] = col
        return a
    def bild(versatz, gain):
        a = hg(versatz) if hintergrund else wand.copy()
        a[:, WAND_AB:] = wand[:, WAND_AB:]
        if not hintergrund: a[:, :WAND_AB] = wand[:, :WAND_AB]
        if wackel: a = np.roll(a, (int(rng.integers(-wackel, wackel + 1)), int(rng.integers(-wackel, wackel + 1))), (0, 1))   # Restfehler der Ausrichtung
        return np.clip(a * gain + rng.normal(0, 3, a.shape), 0, 255).astype(np.uint8)
    mos = bild(0, 1.0)
    einz = [dict(rgb=bild(int(rng.integers(-25, 26)), 1.0 + rng.uniform(-gain_streu, gain_streu)), dy=0, dx=0, einig=0.9) for _ in range(n_fotos)]
    kl = OT.klassen(mos)
    return kl, mos.astype(np.float32).mean(2), mos.astype(np.int32).sum(2) > 30, einz


def main():
    kl, hell, daten, einz = szene()
    j_alt = OT.steinkante(kl, C, 0, 1)
    print(f"  (Beleg) steinkante ohne Parallaxe-Maske: Spalte {j_alt} (echte Ecke {WAND_AB})")
    if not hasattr(OT, "parallaxe_hintergrund"):
        pruef(False, "ROT (a) ortsteine.parallaxe_hintergrund fehlt - Hintergrund ohne Luecke wird Wand (steinkante Spalte %d statt %d)" % (j_alt, WAND_AB))
        print(f"test_ortsteine_parallaxe: {F} Fehler"); return 1
    k2, info = OT.parallaxe_hintergrund(kl, hell, daten, einz, C, 0, 1)
    j = OT.steinkante(k2, C, 0, 1)
    pruef(abs(j - WAND_AB) <= 3, f"ROT (a) Hintergrund ohne Luecke, Parallaxe -> Kante am Wandstein: {j} (soll {WAND_AB}), info {info[:1]}")
    zonen, b = OT.kanten_zonen(k2, C, j, 1)
    bb = b[~np.isnan(b)]
    pruef(len(zonen) == 1 and bb.size > 200 and abs(np.median(bb) - 1.1) < 0.35,
          f"(a) Steinbreite ab der echten Ecke (lang 1,4 / kurz 0,8 m): Median {np.median(bb) if bb.size else float('nan'):.2f} m, Zonen {len(zonen)}")
    kr = kl[:, ::-1].copy(); hr = hell[:, ::-1].copy(); dr = daten[:, ::-1].copy(); er = [dict(e, rgb=e["rgb"][:, ::-1].copy()) for e in einz]
    k3, _ = OT.parallaxe_hintergrund(kr, hr, dr, er, C, 299, -1)
    j = OT.steinkante(k3, C, 299, -1)
    pruef(abs(j - (299 - WAND_AB)) <= 3, f"ROT (a2) gespiegelt (Wandende rechts): {j} (soll {299 - WAND_AB})")
    kl, hell, daten, einz = szene(hintergrund=False)
    k2, info = OT.parallaxe_hintergrund(kl, hell, daten, einz, C, 0, 1)
    pruef((k2 == kl).all(), f"(b) ruhige Wand bis zur Kante -> nichts maskiert ({int((k2 != kl).sum())} Zellen geaendert)")
    kl, hell, daten, einz = szene(n_fotos=2)
    k2, info = OT.parallaxe_hintergrund(kl, hell, daten, einz, C, 0, 1)
    pruef((k2 == kl).all(), f"(c) nur 2 Fotos -> keine Behauptung ({int((k2 != kl).sum())} Zellen geaendert)")
    kl, hell, daten, einz = szene(hintergrund=False, gain_streu=0.3)
    k2, info = OT.parallaxe_hintergrund(kl, hell, daten, einz, C, 0, 1)
    pruef((k2 == kl).all(), f"(d) Belichtung je Foto +-30 % ohne Hintergrund -> nichts maskiert ({int((k2 != kl).sum())} Zellen)")
    kl, hell, daten, einz = szene(hintergrund=False, wackel=2)
    for e in einz: e["rgb"][:, :WAND_AB - 30] = 0                              # Wand beginnt am Bildrand nach 15 Zellen Nichts (wie Turmkante + Himmel abgeschnitten)
    k0, i0_ = OT.parallaxe_hintergrund(kl, hell, daten, einz, C, 0, 1, toleranz=0.0)
    k2, info = OT.parallaxe_hintergrund(kl, hell, daten, einz, C, 0, 1)
    pruef((k2 == kl).all(), f"(e) Ausrichtungsfehler +-4 cm an Stein/Putz-Kontrast sind keine Parallaxe ({int((k2 != kl).sum())} Zellen; ohne Toleranz {int((k0 != kl).sum())})")
    # (f) 07.12.2026 (Kurzkette af-west, Ost f02 'ende'): zweiter Versuch auch, wenn der erste GAR KEINE Kante liefert (Hintergrund ohne Luecke kann die Zone
    # unter min_hoehe druecken - dann scheitert kein Tor, aber das Wandende ist ebenso gescheitert); bestandene Enden bleiben unberuehrt
    if not hasattr(OT, "parallaxe_versuchen"): pruef(False, "ROT (f) ortsteine.parallaxe_versuchen fehlt (Wandende ohne Kante bekommt keinen zweiten Versuch)")
    else:
        pruef(OT.parallaxe_versuchen([]), "(f) Wandende ohne Kante -> zweiter Versuch mit Parallaxe")
        pruef(OT.parallaxe_versuchen([dict(tor=dict(bestanden=False))]), "(f) Kante am Tor gescheitert -> zweiter Versuch")
        pruef(not OT.parallaxe_versuchen([dict(tor=dict(bestanden=True))]), "(f) bestandene Kante -> kein zweiter Versuch (bitgleich)")
    print(f"test_ortsteine_parallaxe: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
