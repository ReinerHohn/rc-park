#!/usr/bin/env python3
"""test_abweichung_kleinstufe.py - MODELLIERTE KLEINSTUFE (< TOL_M) deckt die Fotolinie ab (18.12.2026, Fleck mg1217 #5 'fehlt_kante Nord z 23,7',
S 2,30, Ortstein-Innenkante f00 links), synthetisch, < 2 s, CPU.

KLASSE (Messgeraet): modellkanten() kennt innere Kanten nur als Tiefensprung > TOL_M (0,2 m) oder Knick > KNICK_GRAD. Eine modellierte Stufe darunter
(Ortsteine 5-7 cm vor dem Putz, Lisene, Sohlbank, Faschen) ist frontal gesehen zwei parallele Flaechen ohne Knick - ihre Seitenflaeche ist hoechstens
1 px breit. Der Finder sieht die Modellkante also nicht, und JEDE Farb-/Schattenkante, die das Foto genau dort zeigt (Stein/Putz-Grenze), wird
fehlt_kante - egal wie gut das Modell ist. Die Malerei-Probe rettet das nur, wenn der Tiefen-Sweep eindeutig ist; an Quaderfugen (viele parallele
senkrechte Kanten) ist er es nicht (Fleck #5: 576 von 600 Punkten 'unklar').
FIX: Tiefensprung zwischen STUFE_MIN_M und TOL_M zwischen PARALLELEN Flaechen = weiche Modellkante mw (deckt Fotolinien ab wie die Facetten einer
Rundung, zaehlt nie als 'zu viel'). Eine fehlende oder versetzte Stufe bleibt fehlt_kante (das Modell muss die Kante an der Fotostelle HABEN).
  K1 frontale Wand mit 6-cm-Stufe (Steinstreifen vor dem Putz): alt keine Modellkante dort (rot vorher), neu mw genau an der Stufe, mi unveraendert.
  K2 Nullkontrolle: ebene Wand frontal und schraege Ebene (4 m z je Pixel) -> keine Kleinstufe.
  K3 Rauschen: 1-cm-Stufe (unter STUFE_MIN_M, Rendergenauigkeit) -> keine Kante.
  K4 Sprung >= TOL_M bleibt harte Kante mi (nicht doppelt in mw).
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_abweichung_kleinstufe.py
"""
import sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["RCPARK_FINDER_KLEINSTUFE"] = "1"   # Standard ist AUS (18.12.): der Test prueft die Klasse bei eingeschaltetem Schalter
import abweichungsfinder as AF

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


def wand(stufe_m, spalte=24, H=32, W=48, abstand=40.0, mpp=0.05):
    """Kamera blickt frontal (+y) auf eine Wand bei y = abstand; Spalten < spalte springen um stufe_m vor (Steinstreifen). Punkte im Weltrahmen."""
    yy, xx = np.indices((H, W), dtype=np.float32)
    y = np.full((H, W), abstand, np.float32); y[:, :spalte] -= stufe_m
    tiefe = y.copy()
    punkte = np.stack((xx * mpp, y, yy * mpp), -1).astype(np.float32)
    nrm = np.zeros((H, W, 3), np.float32); nrm[..., 1] = -1
    return np.ones((H, W), bool), tiefe, nrm, punkte


def main():
    hit, tiefe, nrm, P = wand(0.06)
    _, mi, mw = AF.modellkanten(hit, tiefe, nrm, punkte=P)
    an_stufe = mw[:, 23] | mw[:, 24]
    pruef(not mi[:, 22:26].any(), "K1 6-cm-Stufe ist keine harte Kante (unter TOL_M, wie bisher)")
    pruef(an_stufe.mean() > 0.95 and not mw[:, :22].any() and not mw[:, 26:].any(),
          f"K1 6-cm-Stufe ist weiche Modellkante genau an der Stufe (Anteil {an_stufe.mean():.2f}, sonst leer)")
    hit, tiefe, nrm, P = wand(0.0)
    _, mi, mw = AF.modellkanten(hit, tiefe, nrm, punkte=P)
    pruef(not mi.any() and not mw.any(), "K2 ebene Wand frontal: keine Kante")
    H, W = 32, 48; yy, xx = np.indices((H, W), dtype=np.float32)
    schraeg = 20 + 4 * xx; pk = np.stack((xx, schraeg, yy), -1)
    nn = np.broadcast_to(np.array([4.0, -1.0, 0.0], np.float32) / np.sqrt(17), (H, W, 3))
    _, mi, mw = AF.modellkanten(np.ones((H, W), bool), schraeg, nn, punkte=pk)
    pruef(not mi.any() and not mw.any(), "K2 schraege Ebene (4 m z je Pixel): keine Kleinstufe")
    hit, tiefe, nrm, P = wand(0.01)
    _, mi, mw = AF.modellkanten(hit, tiefe, nrm, punkte=P)
    pruef(not mi.any() and not mw.any(), f"K3 1-cm-Stufe (unter STUFE_MIN_M {getattr(AF, 'STUFE_MIN_M', None)}) bleibt ohne Kante")
    hit, tiefe, nrm, P = wand(0.5)
    _, mi, mw = AF.modellkanten(hit, tiefe, nrm, punkte=P)
    pruef(mi[:, 23].all() and not mw[:, 22:26].any(), "K4 0,5-m-Sprung bleibt harte Kante, nicht zusaetzlich weich")
    print("ALLE OK" if not F else f"{len(F)} FEHLER")
    return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
