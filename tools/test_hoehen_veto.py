#!/usr/bin/env python3
"""test_hoehen_veto.py - Hoehen-Angleich: rotes Wolken-Veto sperrt die Korrektur, Veto nur fuer die eigene Wolkenlinie, EINIG_M hergeleitet, stabile Kennung.

Anlass (Lauf 1204j, rot_inventar-Klasse 'quellen_veto|schritte: rot - Ursache klaeren', Pruefung echter_mangel_bauen 05.12.2026):
  S  Sued (-x) z 19.644, t 11.3..15.3: Fotokantenspitze z 18.66 (-0,98 m, 9 Fotos) liegt auf der Unterkante der GEMALTEN Inschrift
     'St. Georgius patronus Friburgi'; die echte Verdachung (rote Platte) liegt bei z 19,1..19,3 (bestand/beweis_verdachung_f01_z18_phantom_1201.jpg,
     12 Fotos, TOR33 widerlegt). Die Wolke (-0,44 -> z 19,20) lag richtig, Veto rot - trotzdem angenommen=True -> Verdachung 0,98 m nach unten gebaut.
     Soll: Veto rot (|Wolke - Foto| > EINIG_M) -> Korrektur NICHT angenommen, Linie bleibt beim Vormodell; die Rotmeldung bleibt (nicht stumm).
  N  Nord-Fall (+x z 11.119): Wolkenlinie +1,19 m (> MAX_DZ) bei z 12,30 gehoert zum Nachbarzug z 12.322 -> kein Veto (Tor-Fehlalarm).
  E  EINIG_M = sqrt(VOTE_TOL^2 + KANT_BIN^2 + KANT_FENSTER^2) (Messaufloesung beider Quellen), kein freies Literal.
  K  Kennung je Zug aus der FOTOKANTE (Datenhoehe), nicht aus der Vormodell-Hoehe z: dieselbe Fotokante bei verschobenem Vormodell -> gleiche Kennung.
  G  Generator (bauteile.hoehen_aus_json) mit einer ALTEN JSON (Lauf 1204j: angenommen=True + veto) wendet die Korrektur nicht an und meldet das Veto weiter.
Nur CPU, < 10 s. Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_hoehen_veto.py
"""
import sys, os, io, json, contextlib
os.environ["CUDA_VISIBLE_DEVICES"] = ""
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pfade import temp_ordner
import hoehen_angleich as HA
import gestalt_quelle as GQ

F = 0


def pruef(ok, text):
    global F
    print(("    ok    " if ok else "    FEHLER ") + text)
    if not ok: F += 1


def main():
    print("test_hoehen_veto:")
    WS = lambda d: dict(delta=d, stuetze=0.5, stuetze0=0.0, zweite=0.0, mehrdeutig=False)
    if not hasattr(HA, "entscheiden"): pruef(False, "S/N: HA.entscheiden fehlt (Annahme trotz Veto steckt ungetestet in messen)")
    else:
        # --- S: Sued z 19.644 (Lauf 1204j)
        erg, vet = HA.entscheiden(19.644, -0.981, WS(-0.444), [])
        pruef(vet is not None and erg == "behalten", f"S: Fotokante -0,98 / Wolke -0,44 -> Veto rot und NICHT angeglichen (ergebnis {erg}, veto {bool(vet)})")
        erg, vet = HA.entscheiden(19.644, -0.60, WS(-0.55), [])
        pruef(vet is None and erg == "angleichen", f"S: Quellen einig (-0,60 / -0,55) -> angleichen ohne Veto ({erg})")
        erg, vet = HA.entscheiden(19.644, -0.60, dict(WS(None)), [])
        pruef(vet is None and erg == "angleichen", f"S: keine Wolkenmehrheit -> Fotokante allein entscheidet, kein Veto ({erg})")
        # --- T: TOR84 (Lauf 1204j, Stufigkeit ROT linien_f01_7): +y z 26.766 Fotokanten +0,62 / Wolke +0,45 (Veto rot) wurde angenommen und
        #     verschob Gesims f01/f03 + Eckquader w00 an der Ecke -> gestapelte Zellflanken (u -6..-4.5 z 27). Kurzkette Stand 224618:
        #     main fa1a5ce6d 0,98 % ROT, mit Veto-Sperre e35b169f6 0,00 % gruen.
        erg, vet = HA.entscheiden(26.766, 0.623, WS(0.45), [])
        pruef(vet is not None and erg == "behalten", f"T: TOR84 Gesims-Linie +y z 26,77: Fotokante +0,62 / Wolke +0,45 -> Veto rot, NICHT angeglichen ({erg})")
        # --- N: Wolkenlinie gehoert zum Nachbarzug
        erg, vet = HA.entscheiden(11.119, -0.408, WS(1.185), [12.322])
        pruef(vet is None and erg == "angleichen", f"N: Wolke +1,19 (> MAX_DZ, Nachbarzug 12,32) -> kein Veto ({erg}, {vet})")
        erg, vet = HA.entscheiden(11.50, -0.40, WS(0.80), [12.322])
        pruef(vet is None, f"N: Wolke +0,80 -> z 12,30 liegt naeher am Nachbarzug 12,32 als an 11,50 -> kein Veto ({vet})")
        erg, vet = HA.entscheiden(11.50, -0.40, WS(0.80), [])
        pruef(vet is not None and erg == "behalten", f"N: ohne Nachbarzug bleibt die Abweichung ein Veto ({erg})")
    # --- E: EINIG_M hergeleitet
    soll = float(np.sqrt(HA.VOTE_TOL ** 2 + HA.KANT_BIN ** 2 + HA.KANT_FENSTER ** 2))
    pruef(abs(HA.EINIG_M - soll) < 1e-3 and "EINIG_M" in getattr(HA, "EINIG_HERLEITUNG", ""), f"E: EINIG_M {HA.EINIG_M} = sqrt(VOTE_TOL^2+KANT_BIN^2+KANT_FENSTER^2) = {soll:.3f}, Herleitung im Code")
    # --- K: Kennung aus der Fotokante
    if not hasattr(HA, "zug_kennung"): pruef(False, "K: HA.zug_kennung fehlt (Kennung je Vormodell-z)"); k1 = k2 = ""
    else: k1 = HA.zug_kennung("-x", -1, 11.34, 15.34, 18.663)
    if k1: k2 = HA.zug_kennung("-x", -1, 11.34, 15.34, 18.67)
    pruef(bool(k1) and k1 == k2 and "19.6" not in k1, f"K: Kennung je Zug aus der Fotokante, unabhaengig vom Vormodell ({k1!r} / {k2!r})")
    # --- G: Generator mit ALTER JSON (angenommen=True + veto) - Lauf 1204j
    from manifold3d import Manifold as M
    import bauteile as BT
    R0 = temp_ordner("test_hoehen_veto_"); jp = os.path.join(R0, "hoehen_angleich.json")
    gq = GQ.messung("hoehen_angleich", n_fotos=9, achse="-x", z=18.663, punkte=162)
    J = dict(korrekturen=[dict(achse="-x", z=19.644, dz=-0.981, t0=-2.0, t1=2.0, stuetze=0.5, angenommen=True, bauteile=[], gestalt_quelle=gq,
                               grund="Fotokanten -0.98 m (9 Fotos); VETO Wolke -0.44 m rot",
                               veto=dict(art="hoehe", quelle="dichte Wolke", wert_m=0.537, grenze_m=0.15, urteil="rot - Ursache klaeren", text="Wolke -0.44 m gegen Fotokanten -0.98 m (formt nicht um)"))],
             anker=[], seiten_rahmen=[dict(achse="-x", i=0, sg=-1.0, j=1, mitte=0.0, r_wand=5.0)])
    json.dump(J, open(jp, "w"))
    k0 = M.cube((10.0, 8.0, 25.0)).translate((-5.0, -4.0, 0.0)) + M.cube((0.4, 4.0, 0.2)).translate((-5.4, -2.0, 19.1))   # Verdachung z 19,1..19,3
    GQ.zuruecksetzen()
    with contextlib.redirect_stdout(io.StringIO()): k1_, bel = BT.hoehen_aus_json(k0, jp)
    vet_ = [x for v in GQ._VETO.values() for x in v]
    platte = lambda k: k.trim_by_plane((-1.0, 0.0, 0.0), 5.1).bounding_box()
    pruef(abs(platte(k1_)[2] - 19.1) < 0.02, f"G: Verdachung bleibt bei z 19,1 (Korrektur mit rotem Veto nicht angewendet; Unterkante {platte(k1_)[2]:.2f})")
    pruef(len(vet_) == 1 and "nicht angewendet" in vet_[0]["text"], f"G: Veto weiter rot gemeldet (nicht stumm): {[x['element'] + ' | ' + x['text'] for x in vet_]}")
    print(f"test_hoehen_veto: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
