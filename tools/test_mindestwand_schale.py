#!/usr/bin/env python3
"""test_mindestwand_schale.py - BL6 (01.12.2026): mindestwand darf keine Splitter/Kneifkanten erzeugen (Kette 1201c: 12 203 Teile, 19 203 Kneifkanten, > 8 GB).
Verwandt: tools/test_druck_duenn.py (Wand >= MINMM, Aussenseite unveraendert), tools/test_hohlraum_schrittweise.py (_schalenband 1 vs 6 Scheiben), tools/test_speicher_bomben.py.
Vorlaeufer: keiner (Probe /tmp-Skript mw_probe.py der BL6-Runde).

Synthetischer Hohlturm (aushoehlen, Wand 1,2 mm H0, 17 Grad gedreht, 6 Fenster), danach viele kurze Fugen 0,5 mm tief + 2 Ruecksprunge 0,9 mm tief
(wie spaete Fugen/Relief): jede Fuge duennt die Schale -> eigenes Bandstueck.
  1. ROTE PROBE alter Weg (RCPARK_MINDESTWAND_ALT=1, Band ankleben): Band zerfaellt in ~1 Stueck je Fuge, model + band hat > 1 Teil oder Kneifkanten.
  2. Neuer Weg ((model + R) - R'): 1 Teil, 0 Kneifkanten, gleiches Zusatzvolumen wie das Band (mengengleich), Aussenbox unveraendert.
  3. Fuge genau auf einer Scheibengrenze (z = 2/8 der Hoehe, durchgehende Fugen): 0 Kneifkanten (Scheibengrenze weicht Ecken-Hoehen aus).
rc 0 = alle bestanden, 1 = Fehler. Laufzeit ~ 5 s (tools/py)."""
import os, sys
os.environ.setdefault("SCALE", "87"); os.environ.setdefault("MINMM", "0.8")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bauteile as BT
from manifold3d import Manifold as M, OpType

K = 1000.0 / 87.0; D = 1.2 * 87 / 1000.0; F = []
def pruef(ok, txt): print(("  ok  " if ok else "  FEHLER ") + txt); (None if ok else F.append(txt))


def turm(kurz, reihen=20, winkel=17.0):
    BT.DURCH.clear(); BT.HOHL.clear()
    k = M.cube((6.0, 6.0, 14.0)).translate((-3.0, -3.0, 0.0)).rotate((0.0, 0.0, winkel))
    fen = [M.cube((0.8, 1.0, 1.4)).translate((-0.4 + dx, -3.5, z)).rotate((0.0, 0.0, winkel)) for z in (3.0, 7.0, 11.0) for dx in (-1.5, 1.5)]
    k, _n, _v = BT.aushoehlen(k, d=D, schnitte=fen, fenster=[], min_m3=0.1)
    tief = 0.5 * 87 / 1000.0; br = 0.06; fu = []
    for i in range(1, reihen):
        z = 14.0 * i / reihen
        for s in range(4):
            if kurz: fu += [M.cube((0.5, tief + 0.01, br)).translate((-2.9 + j + (0.4 if i % 2 else 0.0), -3.01, z)).rotate((0.0, 0.0, 90.0 * s)) for j in range(6)]
            else: fu.append(M.cube((6.2, tief + 0.01, br)).translate((-3.1, -3.01, z)).rotate((0.0, 0.0, 90.0 * s)))
    fu += [M.cube((1.0, 0.9 * 87 / 1000.0 + 0.01, 1.0)).translate((-0.5, -3.01, z)).rotate((0.0, 0.0, 90.0)) for z in (2.0, 9.0)]
    k = k - M.batch_boolean([f.rotate((0.0, 0.0, winkel)) for f in fu], OpType.Add); k = k.scale((K, K, K)); k.num_tri(); return k


def kneif(m):
    me = m.to_mesh(); V = np.asarray(me.vert_properties)[:, :3].astype(np.float64); T = np.asarray(me.tri_verts)
    vq, inv = BT.unique_zeilen(np.round(V, 3), inverse=True, stellen=3); T = inv[T]; T = T[(T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 0] != T[:, 2])]
    e = np.sort(np.r_[T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]], axis=1); _u, c = BT.unique_zeilen(e, counts=True); return int((c > 2).sum())


def lauf(kurz, alt):
    km = turm(kurz); os.environ["RCPARK_MINDESTWAND_ALT"] = "1" if alt else "0"
    erg, info = BT.mindestwand(km); erg.num_tri(); os.environ.pop("RCPARK_MINDESTWAND_ALT", None)
    return km, erg, info


km, ea, ia = lauf(True, True)
na, ka = BT._zahl_teile(ea), kneif(ea)
pruef(na > 1 or ka > 0, f"1. ROTE PROBE alter Weg (Band ankleben): {na} Teile, {ka} Kneifkanten (soll > 1 Teil oder > 0 Kneifkanten)")
_km, en, inn = lauf(True, False)
nn, kn = BT._zahl_teile(en), kneif(en)
pruef(nn == 1 and kn == 0, f"2. neuer Weg: {nn} Teile, {kn} Kneifkanten (soll 1 / 0)")
dv = en.volume() - km.volume()
# 1 % statt exakt: der neue Weg rastert Ecken auf 1/1024 mm (_raster, < STL-Rundung 1 um); bei ~45 000 mm2 Oberflaeche verschiebt das ~6 mm3
pruef(ia and inn and dv > 100.0 and abs(dv - ia["band_mm3"]) < 0.01 * ia["band_mm3"], f"2. Zusatzvolumen {dv:.2f} mm3 = Band alt {ia and ia['band_mm3']} mm3 +- 1 % (mengengleich bis auf Raster 1/1024 mm)")
pruef(np.allclose(en.bounding_box(), km.bounding_box(), atol=1e-3), "2. Aussenbox unveraendert")
pruef(en.num_tri() <= 1.2 * ea.num_tri(), f"2. Dreiecke neu {en.num_tri()} <= 1,2 x alt {ea.num_tri()}")
_k3, e3, _i3 = lauf(False, False)
pruef(kneif(e3) == 0 and BT._zahl_teile(e3) == 1, f"3. Fuge auf Scheibengrenze: {kneif(e3)} Kneifkanten, {BT._zahl_teile(e3)} Teile (soll 0 / 1)")


def hohlkasten():                                                          # wie test_druck_duenn: achsparallel, Fenster, Fugen 0,7 mm tief in Wand x = 0
    BT.DURCH.clear(); BT.HOHL.clear()
    k, _n, _v = BT.aushoehlen(M.cube((4.0, 4.0, 4.0)), d=D, schnitte=[M.cube((0.8, 1.0, 1.2)).translate((1.6, -0.5, 1.4))], fenster=[], min_m3=0.1)
    for z in (0.5, 1.0, 3.0, 3.5): k = k - M.cube((0.7 * 87 / 1000.0, 3.0, 0.8 * 87 / 1000.0)).translate((-0.01, 0.5, z))
    return k.scale((K, K, K))


for g_, soll in (("0", False), ("1024", True)):
    os.environ["RCPARK_MINDESTWAND_RASTER"] = g_; e4, _i4 = BT.mindestwand(hohlkasten()); e4.num_tri(); n4, k4 = BT._zahl_teile(e4), kneif(e4)
    if soll: pruef(n4 == 1 and k4 <= 2, f"4. Hohlkasten mit Raster 1/1024 mm: {n4} Teile, {k4} Kneifkanten (soll 1 / <= 2)")
    else: pruef(n4 > 1 or k4 > 10, f"4. ROTE PROBE Hohlkasten ohne Raster: {n4} Teile, {k4} Kneifkanten (soll > 1 Teil oder > 10 Kneifkanten - Gleitkomma-Fast-Koplanaritaet)")
os.environ.pop("RCPARK_MINDESTWAND_RASTER", None)
print("test_mindestwand_schale:", "alle Pruefungen bestanden" if not F else f"{len(F)} FEHLER"); sys.exit(1 if F else 0)
