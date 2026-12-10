#!/usr/bin/env python3
"""test_morph_gpu.py - B6 (10.12.2026): abweichungsfinder.teil_nachbar (cv2.erode float32, ELLIPSE bis 121 x 121, 82 ms je Foto-Messung, Profil
umgang_eckbeleg) rechnet ueber tools/morph_gpu.erode auf der GPU, BITGLEICH zu cv2.erode.
  M1 teil_nachbar nutzt morph_gpu (alter Stand: nein -> ROT).
  M2 BITGLEICH viele Varianten: ELLIPSE r 1..60 (auch gerade/ungerade, 1 x 1), RECT, CROSS, float32 mit Wachposten 1e6 und Bereichen, uint8, schmale Bilder
     (Element groesser als das Bild), 1-Zeilen-Bild.
  M3 GPU-Weg wirklich genommen (wenn CUDA da; sonst ehrlich 'nicht pruefbar').
  M4 Gegenprobe/Fehlerpfade: Element mit Luecke in einer Zeile -> CPU mit Grund; NaN im Bild -> CPU mit Grund; Schalter cpu -> CPU; Ergebnis jeweils == cv2.
  M5 teil_nachbar alt (cv2) == neu auf synthetischer Teilkarte (NaN-Stellen, mpp-abhaengiger Radius).
  M6 Quelltext: keine Objekt-/Foto-Literale, keine Formkonstanten (Element wird gelesen).
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_morph_gpu.py   rc 0 bestanden, 1 Fehler."""
import os, sys, re, inspect, time
import numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("RCPARK_TEILNACHBAR_GPU", "gpu")      # Test: GPU erzwingen, wenn CUDA da (Weiche ohne Platzfrage)
import abweichungsfinder as AF

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


try:
    import morph_gpu as MG
except ImportError:
    MG = None
pruef(MG is not None and "morph_gpu" in inspect.getsource(AF.teil_nachbar), "M1 teil_nachbar rechnet ueber morph_gpu.erode (alter Stand: cv2.erode direkt)")
if MG is None:
    print("ERGEBNIS: 1 FEHLER"); sys.exit(1)
try:
    import torch; cuda = torch.cuda.is_available()
except Exception: cuda = False

rng = np.random.default_rng(11)
print("M2 bitgleich")
faelle = []
for r in (0, 1, 2, 3, 7, 12, 25, 40, 60):
    faelle.append((f"ELLIPSE r{r}", cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))))
faelle += [("ELLIPSE 6x10", cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 7))), ("RECT 5x9", np.ones((5, 9), np.uint8)),
           ("CROSS 7", cv2.getStructuringElement(cv2.MORPH_CROSS, (7, 7)))]
bilder = []
b = rng.uniform(0, 40, (480, 640)).astype(np.float32); b[rng.random(b.shape) < 0.2] = 1e6; b[100:200, 300:350] = 0.25; bilder.append(("float32 640x480", b))
bilder.append(("uint8 300x200", rng.integers(0, 256, (200, 300)).astype(np.uint8)))
bilder.append(("float32 schmal 40x9", rng.uniform(0, 5, (9, 40)).astype(np.float32)))
bilder.append(("float32 1 Zeile", rng.uniform(0, 5, (1, 50)).astype(np.float32)))
abw = []; n = 0; MG.ZAEHLER.update(gpu=0, cpu=0, grund={})
for bn, B in bilder:
    for en, E in faelle:
        a = cv2.erode(B, E); g = MG.erode(B, E); n += 1
        if a.dtype != g.dtype or a.shape != g.shape or a.tobytes() != g.tobytes(): abw.append(f"{bn}/{en}")
pruef(not abw, f"{n} Faelle bitgleich zu cv2.erode" + (f": {abw[:4]}" if abw else ""))
print("M3 GPU-Weg")
if cuda: pruef(MG.ZAEHLER["gpu"] == n, f"alle {n} Faelle auf der GPU gerechnet ({MG.ZAEHLER})")
else: print(f"   nicht pruefbar: keine CUDA-Karte - CPU-Rueckfall {MG.ZAEHLER}")
print("M4 Fehlerpfade")
E = np.ones((5, 5), np.uint8); E[2, 2] = 0
B = bilder[0][1]; MG.ZAEHLER.update(gpu=0, cpu=0, grund={})
pruef(np.array_equal(MG.erode(B, E), cv2.erode(B, E)) and MG.ZAEHLER["grund"].get("Element-Zeile nicht zusammenhaengend") == 1, "Luecke im Element -> CPU mit Grund, gleich")
Bn = B.copy(); Bn[5, 5] = np.nan
pruef(MG.erode(Bn, faelle[3][1]).tobytes() == cv2.erode(Bn, faelle[3][1]).tobytes() and MG.ZAEHLER["grund"].get("nicht endliche Werte") == 1, "NaN -> CPU mit Grund, gleich")
os.environ["RCPARK_TEILNACHBAR_GPU"] = "cpu"
pruef(np.array_equal(MG.erode(B, faelle[5][1]), cv2.erode(B, faelle[5][1])) and MG.ZAEHLER["grund"].get("keine GPU (Weiche/Karte)") == 1, "Schalter cpu -> CPU, gleich")
os.environ["RCPARK_TEILNACHBAR_GPU"] = "gpu"
print("M5 teil_nachbar alt == neu")
tm = rng.uniform(0.5, 30, (600, 800)).astype(np.float32); tm[rng.random(tm.shape) < 0.1] = np.nan
mpp = rng.uniform(0.005, 0.05, (600, 800)).astype(np.float32); hit = rng.random((600, 800)) < 0.7
def alt(tm, mpp, hit):
    m_ = float(np.median(mpp[hit])); r = int(min(60, max(1, round(AF.NACHBAR_M / m_))))
    t_ = np.where(np.isfinite(tm), tm, np.float32(1e6)).astype(np.float32)
    return cv2.erode(t_, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))).astype(np.float32), r
for s_ in (1.0, 0.3, 3.0):
    ref, r = alt(tm, mpp * s_, hit); t0 = time.time(); neu = AF.teil_nachbar(tm, mpp * s_, hit); tn = time.time() - t0
    t0 = time.time(); alt(tm, mpp * s_, hit); ta = time.time() - t0
    pruef(ref.tobytes() == neu.tobytes(), f"teil_nachbar Radius {r}: bitgleich (cv2 {ta * 1000:.0f} ms, neu {tn * 1000:.0f} ms)")
print("M6 Quelltext")
src = "\n".join(z.split("#")[0] for z in inspect.getsource(MG).splitlines() if not z.strip().startswith(('"', "'")))
lit = re.findall(r"schwabentor|martinstor|IMG_|usb0|MORPH_ELLIPSE", src, re.I)
pruef(not lit, f"keine Objekt-Literale/Formannahme in morph_gpu ({lit})")
print("ERGEBNIS:", "BESTANDEN" if not F else f"{len(F)} FEHLER")
sys.exit(1 if F else 0)
