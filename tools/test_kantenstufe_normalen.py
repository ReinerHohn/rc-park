#!/usr/bin/env python3
"""test_kantenstufe_normalen.py - Waechter fuer die Aussenrichtung der Normalen eines OFFENEN Messkoerpers (kantenstufe.normalen_aussen; CPU, < 10 s; 29.11.2026).

Befund: kanten/messkoerper.stl (Schwabentor) ist nicht geschlossen (18 Teilstuecke, 106 offene Kanten, Windung uneinheitlich) -> --rang wand rechnete
zweiseitig (|cos|), Rueckwaende fielen nur ueber den groben Tiefenpuffer weg. Fix: Strahlen je Dreieck, Seite mit mehr freier Sicht = aussen; Guard 90 %.
 A  Quader ohne Boden, Normalen zufaellig umgedreht: >= 99 % der Flaeche zeigt danach nach aussen, Guard einseitig.
 B  Turm + Vorbau (zwei offene Quader ohne Boden, beruehrend), Normalen zufaellig umgedreht: >= 95 % der Flaeche aussen, einseitig.
 C  Einzelne freistehende Wandscheibe (keine Aussenrichtung bestimmbar): Guard -> zweiseitig, Meldung im Text.
 D  stichprobe_ausgerichtet: geschlossener Quader ueber das Volumen (keine Strahlen), offener ueber normalen_aussen; Rang wand mit
    ausgerichteten Normalen zaehlt beim offenen Quader die Rueckwand nicht (wie geschlossen).
rc 0 = bestanden.
Verwandt: tools/test_kantenstufe_rang_wand.py (Rang wand, geschlossene Szene), kantenstufe.traufkanten (Strahlzaehlung fuer Wandoberkanten).
Vorlaeufer: keiner.
"""
import sys, os
import numpy as np, trimesh
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import kantenstufe as KS
from test_kantenstufe_rang_wand import kam
F_ = 0


def pruef(ok, t):
    global F_
    print(("  ok     " if ok else "  FEHLER ") + t, flush=True); F_ += not ok


def offen(ext, mitte, rng):
    b = trimesh.creation.box(ext); b.apply_translation(mitte); aussen = b.face_normals.copy()
    keep = ~((aussen[:, 2] < -0.9))                                              # Boden weg
    F = b.faces[keep].copy(); aussen = aussen[keep]
    flip = rng.random(len(F)) < 0.5; F[flip] = F[flip][:, ::-1]                    # Windung uneinheitlich
    return F, b.vertices, aussen


def netz(teile):
    Vs, Fs, As = [], [], []; o = 0
    for F, V, A in teile: Fs.append(F + o); Vs.append(V); As.append(A); o += len(V)
    return trimesh.Trimesh(np.vstack(Vs), np.vstack(Fs), process=False), np.vstack(As)


def stimmig(S, N, soll):
    A = S.area_faces; return float(A[(N * soll).sum(1) > 0.5].sum() / A.sum())


def main():
    rng = np.random.default_rng(1)
    S, soll = netz([offen((10, 8, 10), (0, 0, 5), rng)])
    N, ein, info = KS.normalen_aussen(S)
    pruef(not S.is_watertight and stimmig(S, N, soll) >= 0.99 and info["normalen_einseitig"], f"A offener Quader: aussen stimmig {stimmig(S, N, soll):.2f}, {info['normalen_text']}")
    S2, soll2 = netz([offen((10, 8, 20), (0, 0, 10), rng), offen((10, 4, 6), (0, -6, 3), rng)])
    N2, ein2, info2 = KS.normalen_aussen(S2)
    pruef(stimmig(S2, N2, soll2) >= 0.95 and info2["normalen_einseitig"], f"B Turm + Vorbau: aussen stimmig {stimmig(S2, N2, soll2):.2f}, {info2['normalen_text']}")
    w = trimesh.Trimesh([[0, 0, 0], [10, 0, 0], [10, 0, 10], [0, 0, 10]], [[0, 1, 2], [0, 2, 3]], process=False); w.apply_translation([0, 0, 2])
    N3, ein3, info3 = KS.normalen_aussen(w)
    pruef(not info3["normalen_einseitig"] and not ein3.any() and "zweiseitig" in info3["normalen_text"], f"C Wandscheibe: Guard zweiseitig ({info3['normalen_text']})")
    box = trimesh.creation.box((10, 8, 10)); box.apply_translation([0, 0, 5])
    P, Nb, zw, ib = KS.stichprobe_ausgerichtet(box)
    pruef(not zw.any() and ib["normalen_text"] == "geschlossener Koerper", "D geschlossener Quader: Volumen-Normalen, einseitig")
    Po, No, zwo, io = KS.stichprobe_ausgerichtet(S)
    _, _, _, M = KS.wand_kennwerte(kam([0, -40, 1.6], [0, 0, 5]), Po, No, zweiseitig=zwo, maske=True)
    hinten = np.abs(Po[:, 1] - 4) < 1e-6; vorne = np.abs(Po[:, 1] + 4) < 1e-6
    _, _, _, Mz = KS.wand_kennwerte(kam([0, -40, 1.6], [0, 0, 5]), Po, No, zweiseitig=True, maske=True)
    pruef(not zwo.any() and M[hinten].sum() == 0 and M[vorne].mean() > 0.95, f"D offener Quader ausgerichtet: Rueckwand {int(M[hinten].sum())} (soll 0), Vorderwand {M[vorne].mean():.2f}; "
          f"zweiseitig + Tiefenpuffer Rueckwand {int(Mz[hinten].sum())}")
    print("BESTANDEN" if F_ == 0 else f"{F_} FEHLER"); return 1 if F_ else 0


if __name__ == "__main__":
    sys.exit(main())
