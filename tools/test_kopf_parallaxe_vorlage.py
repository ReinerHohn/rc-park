#!/usr/bin/env python3
"""test_kopf_parallaxe_vorlage.py - Kopf-Parallaxe: Vorlage aus der Beleuchtungs-Mehrheit, Versatz gegen den Wandring, Standpunkte statt Fotos (06.12.2026), < 10 s, CPU.

Aufruf: tools/py tools/test_kopf_parallaxe_vorlage.py   (rc 0 = gruen, rc 1 = Fehler)
Befund: Abweichungsfinder Fleck auto12051442#1 (messen.md 05.12.): dunkle VORSTEHENDE Konsolen neben den Uhren Sued/Nord (f00/f01 z ~34,3-34,9) bleiben
Loch, weil linien_bauteile.ausladung_parallaxe f00 d -0,35 +- 0,20 (11 Fotos) / -0,48 +- 0,19 (10 Fotos) misst (Stand stand_20261206_112940).
Einzelfoto-Spur (Echtdaten): Vorlage = FRONTALSTES Foto = dl_openverse__ov_0034, ein NACHTFOTO aus 110 m (Flutlicht von unten, Schlagschatten der Konsole
nach OBEN, unscharf). Gegen diese Vorlage liegt der dunkle Fleck in allen Tagfotos ~0,10-0,13 m TIEFER, unabhaengig von der Blickrichtung (Versatz
konstant: a_z 0,44 -> dz -0,10 ... a_z 0,95 -> dz -0,13); 5 der 10 Fotos sind EINE Serie vom selben Standpunkt (IMG_20261106_113015-113029), der Median
zaehlt sie fuenfmal. Dazu verschieben sich ganze Einzelorthos gegeneinander (Registrierfehler, Wandring ov_0035 gegen od_08 0,28 m bei gleicher Blickrichtung).
KLASSE: Die Parallaxe misst Versatz gegen EIN Bezugsfoto und nimmt an, (1) die Vorlage sieht aus wie die anderen Fotos (gleiche Beleuchtung/Schaerfe),
(2) die Wand steht in allen Einzelorthos still, (3) jedes Foto ist ein unabhaengiger Blick. Ein Ausreisser-Bezugsfoto (Nacht, Gegenlicht, unscharf) oder
ein Registrierversatz wird so als Ausladung gelesen - mit beliebigem Vorzeichen.
Fix (generisch, ausladung_parallaxe): Vorlage = Medoid (Foto mit der hoechsten Median-Korrelation zu den anderen) statt frontalstes; Versatz je Foto
gegen den WANDRING um den Kopf (maskierte Korrelation, Kopf ausgeblendet) -> Ausladung gegen die sichtbare Wand; Fotos vom selben Standpunkt (< 1 m)
zaehlen als EIN Blick (Median je Standpunkt, Anzahl 'standpunkte').
Gegenproben: flache Wandmarke -> d ~ 0; Wand ohne Ringstruktur -> alte absolute Messung (bezug 'ortho'); bestehende Probe (g) in test_linien_bauteile.py.
"""
import sys, os, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import cv2
import linien_bauteile as L
F = 0


def pruef(ok, t):
    global F; print(("  ok     " if ok else "  FEHLER ") + t); F += not ok


c = 0.01; rast = (0.0, 12.0, c); Fw = dict(o=[0.0, 0.0], d=[1.0, 0.0], n=[0.0, -1.0])
PU, PZ = 6.0, 6.1; BOX = (5.8, 6.2, 5.8, 6.4)


def wand(rng, ring=True):
    g = np.full((1200, 1200), 175, np.float32) + rng.normal(0, 2.0, (1200, 1200)).astype(np.float32)     # glatter Putz (kaum Textur, wie Sued z 34)
    if ring: cv2.circle(g, (760, 560), 120, 40, 12); cv2.circle(g, (300, 300), 90, 60, 10); cv2.line(g, (100, 700), (1100, 640), 70, 6)   # Uhrring/Fuge neben dem Kopf = Wandstruktur
    return g


def ortho(rng, C, d, nacht=False, t=(0.0, 0.0), ring=True, licht=(0.0, 0.0)):
    """Einzelortho: Wand fest (+ Registrierversatz t), Kopf d vor der Wand um d * (p - C) / (C_w - d) verschoben. nacht: Flutlicht von unten - Kopf hell,
    Schlagschatten nach OBEN auf die Wand (Wandebene, wandert nicht mit d)."""
    g = wand(np.random.default_rng(11), ring); Cw = float(-C[1])
    su, sz = d * (PU - C[0]) / (Cw - d), d * (PZ - C[2]) / (Cw - d)
    j0, i0 = int(round((5.85 + su + licht[0]) / c)), int(round((12 - 6.35 - sz - licht[1]) / c))   # licht: Fleck (Kopf + Schlagschatten) je Sitzung versetzt
    if nacht:
        js, is_ = int(round(5.85 / c)), int(round((12 - 6.35) / c))
        g[is_ - 30:is_ + 25, js - 2:js + 32] = 45                         # Schatten nach oben (auf der Wand)
        g[i0 + 20:i0 + 50, j0:j0 + 30] = 215                              # angestrahlte Unterseite
    else:
        g[i0:i0 + 50, j0:j0 + 30] = 35; g[i0 + 8:i0 + 14, j0 + 4:j0 + 26] = 120   # dunkle Konsole mit heller Kante
        g[i0 + 50:i0 + 70, j0:j0 + 30] = np.minimum(g[i0 + 50:i0 + 70, j0:j0 + 30], 110)   # Schlagschatten unten (Tag)
    M = np.float32([[1, 0, t[0] / c], [0, 1, -t[1] / c]]); g = cv2.warpAffine(g, M, (1200, 1200), borderValue=175)
    g = g + rng.normal(0, 3.0, g.shape).astype(np.float32)
    return np.clip(g, 1, 255).astype(np.uint8)


def szene(d, ring=True, mit_nacht=True, serie=True):
    rng = np.random.default_rng(5); fotos = []
    if mit_nacht: fotos.append(("nacht_frontal", ortho(rng, np.array([6.0, -110.0, 0.0]), d, nacht=True, ring=ring), np.array([6.0, -110.0, 0.0])))
    if serie:                                                             # Serie vom selben Standpunkt (5 Fotos), gemeinsamer Registrierversatz
        for k in range(5):
            C = np.array([6.3 + 0.05 * k, -18.0, -2.0]); fotos.append((f"serie{k}", ortho(rng, C, d, t=(0.02, -0.08), ring=ring), C))
    for k, (x, y, h, t) in enumerate(((2.0, 14.0, -3.0, (0.0, 0.03)), (10.0, 16.0, -6.0, (-0.03, 0.0)), (6.0, 11.0, -9.0, (0.02, 0.05)), (3.0, 20.0, 1.0, (0.0, -0.02)), (8.5, 13.0, -4.0, (0.01, -0.04)), (4.5, 17.0, -7.0, (-0.02, 0.02)))):
        C = np.array([x, -y, h]); fotos.append((f"tag{k}", ortho(rng, C, d, t=t, ring=ring), C))
    return fotos


def szene_sitzungen(d):
    """Drei Aufnahmesitzungen (Tage/Uhrzeiten), je 3 Standpunkte; je Sitzung sitzt der dunkle Fleck anders (Schlagschatten nach Sonnenstand), nicht blickabhaengig."""
    rng = np.random.default_rng(8); fotos = []; zeiten = {}
    for si, (licht, t0) in enumerate((((0.0, 0.0), 1.0e9), ((0.0, -0.12), 1.1e9), ((0.05, 0.10), 1.2e9))):
        for k, (x, y, h) in enumerate(((3.0 + si, 15.0, -2.0), (8.0 - si, 13.0, -6.0), (6.0, 11.0 + si, -9.0 + si))):
            C = np.array([x, -y, h]); nm = f"s{si}_{k}"; fotos.append((nm, ortho(rng, C, d, licht=licht), C)); zeiten[nm] = t0 + 60 * k
    fotos.append(("ohne_zeit", ortho(rng, np.array([5.0, -12.0, -5.0]), d, licht=(-0.06, 0.15)), np.array([5.0, -12.0, -5.0])))
    return fotos, zeiten


def main():
    p = L.ausladung_parallaxe(szene(0.30), rast, Fw, 0.0, BOX)
    pruef(p is not None and abs(p["d"] - 0.30) <= 0.07 and p["d"] - p["streuung"] >= 0.15,
          f"ROT-FALL Konsole 0,30 vor der Wand, Nachtfoto frontal + Serie + Registrierversatz -> d 0,30: {p and {k: p.get(k) for k in ('d', 'streuung', 'fotos', 'standpunkte', 'vorlage', 'bezug')}}")
    pruef(p is not None and p.get("vorlage") != "nacht_frontal", f"Vorlage nicht das Ausreisser-Foto (Nacht): {p and p.get('vorlage')}")
    pruef(p is not None and p.get("standpunkte") is not None and p["standpunkte"] <= 8 and p["fotos"] >= p["standpunkte"],
          f"Serie vom selben Standpunkt zaehlt einmal: fotos {p and p.get('fotos')}, standpunkte {p and p.get('standpunkte')} (soll <= 8 bei 12 Fotos)")
    p0 = L.ausladung_parallaxe(szene(0.0), rast, Fw, 0.0, BOX)
    pruef(p0 is not None and abs(p0["d"]) <= 0.04, f"Gegenprobe flache Wandmarke (d 0) -> d ~ 0: {p0 and {k: p0.get(k) for k in ('d', 'streuung', 'fotos', 'bezug')}}")
    pn = L.ausladung_parallaxe(szene(0.30, ring=False, mit_nacht=False, serie=False), rast, Fw, 0.0, BOX)
    pruef(pn is not None and pn.get("bezug") == "ortho" and abs(pn["d"] - 0.30) <= 0.07,
          f"Gegenprobe Wand ohne Ringstruktur: absolute Messung (bezug ortho) wie bisher: {pn and {k: pn.get(k) for k in ('d', 'fotos', 'bezug')}}")
    fs, zt = szene_sitzungen(0.30)
    ps = L.ausladung_parallaxe(fs, rast, Fw, 0.0, BOX, zeiten=zt)
    pruef(ps is not None and abs(ps["d"] - 0.30) <= 0.06 and ps.get("sitzungen") == 3,
          f"ROT-FALL Licht je Sitzung (Fleck um 0..0,15 m versetzt): mit Aufnahmezeiten d 0,30 aus 3 Sitzungen: {ps and {k: ps.get(k) for k in ('d', 'streuung', 'standpunkte', 'sitzungen')}}")
    pa = L.ausladung_parallaxe(fs, rast, Fw, 0.0, BOX)
    pruef(pa is None or abs(pa["d"] - 0.30) > 0.06 or pa["streuung"] > 0.1,
          f"Gegenprobe: ohne Zeiten ist dieselbe Szene NICHT sicher messbar (Sitzungsversatz steckt im Versatz): {pa and {k: pa.get(k) for k in ('d', 'streuung')}}")
    f1 = [x for x in fs if x[0].endswith("_0") or x[0] == "ohne_zeit"]
    p1 = L.ausladung_parallaxe(f1, rast, Fw, 0.0, BOX, zeiten=zt)
    pruef(p1 is None, f"Je Sitzung nur 1 Standpunkt -> Parallaxe nicht messbar (None), kein Scheinwert: {p1 and {k: p1.get(k) for k in ('d', 'streuung')}}")
    print(f"test_kopf_parallaxe_vorlage: {F} Fehler"); return 1 if F else 0


if __name__ == "__main__":
    sys.exit(main())
