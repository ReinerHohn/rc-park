#!/usr/bin/env python3
"""test_abweichung_drucklinie.py - FOTOLINIE UNTER DEM DRUCKMASS ist keine fehlende Modellkante (18.12.2026, Fleck mg1217 #8 'fehlt_kante Nord z 10,5', S 2,00,
Vorbau-Untersicht: helle Brettfugen ~2 cm zwischen dunklen Bodenbrettern, Fotos 113514/113441; Doku galerie_f2_1216.md 'Finder: Klasse Kante unter Druckmass fehlt').
Synthetisch, CPU, < 2 s.

KLASSE (Messgeraet): Der Finder zaehlt jede lange Canny-Linie des Fotos auf dem Modell ohne Modellkante als fehlt_kante. Eine Linie schmaler als das
Druckmindestmass (0,8 mm bei 1:87 = 0,07 m im Original) kann das Modell nie als Kante haben - sie ist Bemalung. So ein Fleck verschwindet durch keinen
Modellbau und blockiert die Arbeitsliste.
FIX: abweichungsfinder.druck_linien (weisser/schwarzer Top-Hat mit Kreis DRUCKLINIE_M / Meter-je-Pixel) -> die beiden Canny-Flanken solcher Linien fallen aus
den Fotokanten (gezaehlt DRUCKLINIE_PX, Ausgabe 'druck_linien'). Stufenkanten breiter Flaechen bleiben.
  D1 helle 2-cm-Linien auf dunklem Grund (1 cm/px): Maske trifft die Linien, nicht die Raender eines 40-cm-Bandes.
  D2 grob aufgeloest (3 cm/px, Kreis < 3 px): keine Maske (nicht aufloesbar, nichts raten).
  D3 kontrastarme Linien (unter DRUCKLINIE_KONTRAST): keine Maske.
  D4 dunkle 3-cm-Fugen (schwarzer Top-Hat) werden erkannt, eine 12-cm-Leiste (baubar) nicht.
  D5 Canny-Flanken: nach dem Abzug bleiben die Bandraender, die Fugenflanken sind weg (wie im Finder: dilate 3 x 3).
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_abweichung_drucklinie.py
"""
import sys, os
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import abweichungsfinder as AF

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)

def bild(linien_px=2, abstand=25, kontrast=90, band=(150, 190), hell=True, n=200, grund=40):
    g = np.full((n, n), grund, np.float32); lin = np.zeros((n, n), bool)
    for y in range(10, 140, abstand): g[y:y + linien_px, :] += kontrast if hell else -kontrast; lin[y:y + linien_px, :] = True
    g[band[0]:band[1], :] = grund + 120
    return np.clip(g, 0, 255).astype(np.uint8), lin

g, lin = bild(); m = AF.druck_linien(g, 0.01)
pruef(m[lin].mean() > 0.9, f"D1 2-cm-Linien bei 1 cm/px erkannt ({m[lin].mean():.2f} der Linienpixel)")
rand = np.zeros_like(lin); rand[148:152, :] = True; rand[188:192, :] = True
pruef(m[rand].mean() < 0.05, f"D1 Raender des 40-cm-Bandes keine Linie ({m[rand].mean():.2f})")
pruef(not AF.druck_linien(g, 0.03).any(), "D2 3 cm/px (Kreis 2 px) -> keine Maske")
g3, lin3 = bild(kontrast=12); pruef(AF.druck_linien(g3, 0.01)[lin3].mean() < 0.05, "D3 kontrastarme Linien (12 Grauwerte) -> keine Maske")
g4, lin4 = bild(linien_px=3, hell=False, grund=160, kontrast=100); m4 = AF.druck_linien(g4, 0.01)
pruef(m4[lin4].mean() > 0.9, f"D4 dunkle 3-cm-Fugen erkannt ({m4[lin4].mean():.2f})")
g5, lin5 = bild(linien_px=12, abstand=40, hell=False, grund=160, kontrast=100); m5 = AF.druck_linien(g5, 0.01)
pruef(m5[lin5].mean() < 0.05, f"D4 12-cm-Leiste (baubar) keine Linie ({m5[lin5].mean():.2f})")
fe = cv2.Canny(g, 50, 150) > 0; weg = fe & cv2.dilate(m.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool); rest = fe & ~weg
fl = fe & cv2.dilate(lin.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
pruef(fl.sum() > 0 and (rest & fl).sum() <= 0.02 * fl.sum(), f"D5 Fugenflanken entfernt ({(rest & fl).sum()} von {fl.sum()} bleiben)")
pruef((rest & rand).sum() >= 0.9 * (fe & rand).sum() > 0, f"D5 Bandraender bleiben ({(rest & rand).sum()} von {(fe & rand).sum()})")
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "abweichungsfinder.py")).read()
pruef("druck_linien(gray" in src and "RCPARK_FINDER_DRUCKLINIE" in src and "DRUCKLINIE_PX[cam[\"nr\"]]" in src, "foto_messen nutzt druck_linien (Schalter, Zaehlung)")
print("ERGEBNIS:", "alle Pruefungen bestanden" if not F else f"{len(F)} Fehler"); sys.exit(1 if F else 0)
