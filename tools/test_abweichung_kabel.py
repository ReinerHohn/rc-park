#!/usr/bin/env python3
"""test_abweichung_kabel.py - abweichungsfinder.kabel_maske: Oberleitung im UNTEREN Himmel (Fleck auto12050603#1/#8, 05.12.2026).

Befund: Lauf auto12050603 Paket #1 'versetzt' Sued z 31,4 (S 4,29) + #8 z 22,5 (S 1,24): in den Einzelfotos (commons 052, Video LMS3Va6psfY vf_031)
laufen duenne Fahr-/Spanndraehte quer vor der hellen Suedwand und dem Zifferblatt -> lange gerade Fotolinien ohne Modellkante (fehlt_kante), mit
Mehrheit ueber 42 Fotos, weil die Draehte am Turm verankert sind (Tiefe ~ Wand). kabel_maske sollte sie als Stoerer nehmen, sah sie aber nicht:
sie sucht Kabel nur im Inneren der Himmelsmaske aus dem Cache (fotokanten_tor), und die deckt den unteren, helleren Himmel nicht (Rand in 052 bei
y ~280-300, in vf_031 bei ~220-290 px - genau dort haengen die Leitungen). SegFormer 'sky' deckt ihn ganz.
Klasse: Kabel-Stoerer haengt an EINER Himmelsquelle; jede Leitung im nicht erkannten Himmelsteil (Dunst, Verlauf, Gegenlicht) wird zur Scheinkante
auf jedem Bauwerk/Objekt. Fix: Himmel fuer die Kabelsuche = Cache-Himmel ODER SegFormer-Himmel, letzterer um KABEL_SEG_RAND vom Nicht-Himmel
weg erodiert (SegFormer-Raender sind weich: eine Traufe direkt am Himmel bleibt Bauwerkskante, kein Kabel).
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_abweichung_kabel.py   (< 5 s, CPU)
"""
import sys, os
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import abweichungsfinder as AF

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


H, W = 720, 1280
gray = np.full((H, W), 200, np.uint8)                  # heller Himmel
gray[250:, 450:750] = 235                              # Turmwand (hell, wie die Suedwand), oben offen bis y 250
gray[250:252, 450:750] = 90                            # Traufe: dunkle waagerechte Kante oben am Turm (Bauwerk, KEIN Kabel)
gray[600:, :] = 120                                    # Boden/Vordergrund
cv2.line(gray, (0, 400), (1279, 430), 40, 2)            # Oberleitung: quer durch den unteren Himmel UND ueber die Turmwand

sky_cache = np.zeros((H, W), bool); sky_cache[:180, :] = True          # Cache-Himmel: nur der obere, dunklere Teil (wie 052 / vf_031)
seg_sky = np.zeros((H, W), bool); seg_sky[:600, :] = True; seg_sky[244:, 450:750] = False   # SegFormer: ganzer Himmel, Turm 6 px zu gross (weicher Rand)
seg_weich = seg_sky.copy(); seg_weich[244:256, 450:750] = True        # Gegenprobe: SegFormer frisst 6 px vom Turm (Traufe IM SegFormer-Himmel)

def kabel(sky, seg):
    try: return AF.kabel_maske(gray, sky, seg_himmel=seg)
    except TypeError as ex: pruef(False, f"kabel_maske kennt keinen SegFormer-Himmel: {ex}"); return np.zeros((H, W), bool)

m = kabel(sky_cache, seg_sky)
ys = np.round(400 + 30 * np.arange(470, 730) / 1279.0).astype(int)
auf_wand = float(np.mean([m[y - 1:y + 2, x].any() for x, y in zip(range(470, 730), ys)]))
pruef(auf_wand >= 0.9, f"(a) Oberleitung im unteren Himmel: Stoerer auch ueber der Turmwand ({auf_wand:.0%} der Wandstrecke, Soll >= 90 %)")
pruef(not m[249:254, 470:730].any(), f"(b) Traufe am Himmelsrand bleibt Bauwerkskante (Kabelpixel {int(m[249:254, 470:730].sum())})")
m2 = kabel(sky_cache, seg_weich)
pruef(not m2[249:254, 470:730].any(), f"(c) SegFormer-Rand frisst 6 px vom Turm: Traufe trotzdem kein Kabel (Kabelpixel {int(m2[249:254, 470:730].sum())})")
m3 = AF.kabel_maske(gray, sky_cache)
pruef(not m3[410:425, 470:730].any(), "(d) ohne SegFormer-Himmel wie bisher (Cache-Himmel allein, Leitung unten ungesehen - Altverhalten unveraendert)")


# (e) DURCHHANG + kurzes Himmelsstueck (vf_031: Himmelsstueck links x 0-155, Turmwand x 430-700, Draht haengt ~10 px unter der Geraden des Himmelsstuecks):
#     die gerade 2-Laengen-Verlaengerung erreicht die Wand nicht -> Fortsetzung ueber duenne dunkle Linien, die fluchtend anschliessen.
#     Gegenprobe: eine Gesims-STUFENKANTE (hell/dunkel), fast fluchtend mit dem Draht, bleibt Bauwerkskante.
g2 = np.full((H, W), 200, np.uint8); g2[150:, 430:700] = 235; g2[600:, :] = 120
xs_ = np.arange(0, 1280); ys_ = (300 + 25 * xs_ / 430.0 + 0.00005 * xs_ ** 2).astype(int)   # leicht durchhaengend
for x_, y_ in zip(xs_, ys_):
    if x_ < 160 or 430 <= x_ < 700 or x_ >= 1100: g2[y_:y_ + 2, x_] = 40                   # Draht sichtbar: kurzes Himmelsstueck, ueber der Wand, rechts
for x_, y_ in zip(xs_, ys_):
    if 470 <= x_ < 690: g2[y_ + 25:600, x_] = 150                                             # Gesims: 25 px unter dem Draht, gleiche Neigung, Stufenkante
    if 430 <= x_ < 700: g2[y_:y_ + 2, x_] = 40
sk2 = np.zeros((H, W), bool); sk2[:120, :] = True
seg2 = np.zeros((H, W), bool); seg2[:600, :] = True; seg2[144:600, 424:706] = False
try: m5 = AF.kabel_maske(g2, sk2, seg_himmel=seg2)
except TypeError: m5 = np.zeros((H, W), bool)
wand = [(x_, y_) for x_, y_ in zip(xs_, ys_) if 450 <= x_ < 680]
anteil = float(np.mean([m5[y_ - 1:y_ + 3, x_].any() for x_, y_ in wand]))
pruef(anteil >= 0.8, f"(e) durchhaengender Draht, kurzes Himmelsstueck: Stoerer ueber der Wand {anteil:.0%} (Soll >= 80 %)")
ges = [(x_, y_ + 25) for x_, y_ in zip(xs_, ys_) if 480 <= x_ < 680]
n_ges = int(sum(m5[y_ - 1:y_ + 2, x_].any() for x_, y_ in ges))
pruef(n_ges <= 0.05 * len(ges), f"(f) Gesims-Stufenkante 25 px unter dem Draht, gleiche Neigung, bleibt Bauwerkskante (Kabel auf {n_ges}/{len(ges)} Spalten)")

print("ERGEBNIS: " + ("ALLE OK" if not F else f"{len(F)} FEHLER"))
sys.exit(1 if F else 0)
