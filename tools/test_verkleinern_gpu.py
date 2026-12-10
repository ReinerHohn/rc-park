#!/usr/bin/env python3
"""test_verkleinern_gpu.py - wandbild_daten.verkleinern (Blockmittel nur ueber Daten) auf der GPU BITGLEICH zum alten float64-Weg (10.12.2026, Plan M2).

Anlass (Messung M2, cProfile auf kurz_20261210_051012): verkleinern = 47 von 80 s in bauplan_schlitze und 35,5 von 71 s in bauplan_ortsteine
(float64-Kopie des ganzen Wandbilds, Produkt mit der Maske, Reshape-Summe). Die Blocksummen sind Summen ganzer Zahlen (uint8 x 0/1) -> in Ganzzahl
exakt; float64 rechnete sie bisher auch exakt (Werte << 2^53). Darum: Summen + Zaehler ganzzahlig (GPU, sonst CPU-int), Division/Rundung wie bisher.
Prueft: (A) viele Varianten (Groessen gerade/ungerade, stufe 1..4, RGB/RGBA, ganz schwarz, ganz Daten, Pixel an der Schwelle 30/31) GPU == CPU == alt,
(B) GPU-Weg wurde wirklich genommen (Zaehler), (C) OOM -> Block halbiert, weiter GPU, gleich, (D) Gegenprobe stufe 1 = Kopie, (E) Schalter cpu = CPU-Weg.
Verwandt: tools/wandbild_daten.py, tools/ortsteine.py, tools/schlitze_wandbild.py; Vorlaeufer: tools/test_fassade_fein_mischrand.py (Regel TOR104)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import testgeraet as TG
import wandbild_daten as WD

fehler = []
if not hasattr(WD, "ZAEHLER"): fehler.append("B: wandbild_daten.ZAEHLER fehlt (kein GPU-Weg)"); WD.ZAEHLER = {}


def alt(rgb, stufe):
    """Wortgleiche Kopie des Weges bis 10.12.2026 (Bezug fuer Bitgleichheit)."""
    a = np.asarray(rgb)
    if stufe <= 1: return a.copy()
    H, W = a.shape[:2]; h, w = -(-H // stufe), -(-W // stufe)
    P = np.zeros((h * stufe, w * stufe, 3), np.float64); P[:H, :W] = a[..., :3]
    M = np.zeros((h * stufe, w * stufe), np.float64); M[:H, :W] = WD.hat_daten(a)
    s = (P * M[..., None]).reshape(h, stufe, w, stufe, 3).sum((1, 3)); n = M.reshape(h, stufe, w, stufe).sum((1, 3))
    out = np.zeros((h, w, 3), np.uint8); ok = n > 0
    out[ok] = np.clip(np.round(s[ok] / n[ok, None]), 0, 255).astype(np.uint8)
    return WD.heben(out, ok)


rng = np.random.default_rng(10122026)
faelle = []
for H, W in ((1, 1), (2, 3), (7, 5), (64, 64), (101, 257), (640, 1281)):
    for kan in (3, 4):
        a = rng.integers(0, 256, (H, W, kan), dtype=np.uint8)
        a[rng.random((H, W)) < 0.3] = 0                                      # Leere (kein Foto)
        dunkel = rng.random((H, W)) < 0.1; a[dunkel, :3] = rng.integers(9, 12, (int(dunkel.sum()), 3), dtype=np.uint8)   # Summe um die Schwelle 30
        faelle.append((f"{H}x{W}x{kan}", a))
halb = np.zeros((4, 8, 3), np.uint8); halb[:2, :2] = [[[40, 40, 40], [41, 41, 41]], [[40, 40, 40], [41, 41, 41]]]      # Mittel 40,5 -> 40 (halbe gerade)
halb[:2, 2:4] = [[[41, 41, 41], [42, 42, 42]], [[41, 41, 41], [42, 42, 42]]]; halb[2:, :8] = 200; halb[3, 1] = 0           # 41,5 -> 42; Block mit 3 Daten
faelle.append(("halbe", halb))
faelle.append(("schwarz", np.zeros((50, 70, 3), np.uint8)))
faelle.append(("voll255", np.full((33, 65, 3), 255, np.uint8)))
faelle.append(("schwelle", np.tile(np.array([[[10, 10, 10]], [[10, 10, 11]]], np.uint8), (20, 31, 1))))

dev = TG.geraet()
for modus in (["gpu", "cpu"] if dev == "cuda" else ["cpu"]):
    os.environ["RCPARK_VERKLEINERN_GPU"] = modus
    WD.ZAEHLER.clear()
    for name, a in faelle:
        for st in (1, 2, 3, 4):
            r, n = alt(a, st), WD.verkleinern(a, st)
            if r.dtype != n.dtype or r.shape != n.shape or not np.array_equal(r, n):
                fehler.append(f"A {modus} {name} stufe {st}: nicht bitgleich ({r.shape}/{n.shape}, {int((r != n).sum()) if r.shape == n.shape else '-'} Werte)")
    if modus == "gpu" and not WD.ZAEHLER.get("gpu"): fehler.append(f"B: GPU-Weg nie genommen (Zaehler {dict(WD.ZAEHLER)}) - Port fehlt oder Weiche falsch")
    if modus == "cpu" and WD.ZAEHLER.get("gpu"): fehler.append(f"E: Schalter cpu, trotzdem GPU ({dict(WD.ZAEHLER)})")

if dev == "cuda":                                                             # C: OOM-Halbierung
    os.environ["RCPARK_VERKLEINERN_GPU"] = "gpu"; os.environ["RCPARK_TEST_OOM_AB"] = "16"; WD.ZAEHLER.clear()
    a = next(x for nm, x in faelle if nm == "640x1281x3")
    if not np.array_equal(alt(a, 2), WD.verkleinern(a, 2)): fehler.append("C: nach OOM-Halbierung nicht bitgleich")
    if not WD.ZAEHLER.get("oom_halbiert"): fehler.append(f"C: OOM-Halbierung nicht ausgeloest ({dict(WD.ZAEHLER)})")
    os.environ.pop("RCPARK_TEST_OOM_AB")
else:
    print("HINWEIS test_verkleinern_gpu: keine CUDA-Karte frei - nur CPU-Weg geprueft")

a = faelle[3][1]; k = WD.verkleinern(a, 1)                                     # D: Gegenprobe stufe 1 = unveraenderte Kopie
if not (np.array_equal(k, a) and k is not a): fehler.append("D: stufe 1 muss eine unveraenderte Kopie sein")

print(f"test_verkleinern_gpu: {len(faelle)} Bilder x 4 Stufen, Geraet {dev}, " + (f"{len(fehler)} FEHLER" if fehler else "alles bitgleich"))
for f in fehler[:20]: print("  ", f)
sys.exit(1 if fehler else 0)
