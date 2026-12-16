#!/usr/bin/env python3
"""test_abweichung_flach_band.py - Finder-Luecke WER178 (11.12.2026, Nord-Torbogen-Fix): die Wolken-Gegenprobe FLACH_M (0,15 m) war eine harte Kante -
fehlt_kante Nord z 25,6 (Eckquader) kippte bei unveraenderter Stelle von wolke_m -0,14 auf -0,15 und verdoppelte die Schwere (1,34 -> 2,68).
Prueft die echte Funktion gruppe_werten (Attrappe: 4 Fotos, ohne GPU/Bilder, < 2 s):
 (1) +-1 cm um FLACH_M aendert die Schwere hoechstens um 25 % (alt: Faktor 2);
 (2) weit innen (|wm| <= FLACH_M - Band) Daempfung wie bisher FLACH_DAEMPFUNG, weit aussen (>= FLACH_M + Band) keine - unveraendert gegen den alten Finder;
 (3) Schwere monoton in |wolke_m|; ohne Wolke keine Daempfung (wie bisher);
 (4) Band waechst mit der Streuung der wolke_m je Foto (Standardfehler des Medians), nie unter FLACH_BAND_M;
 (5) Malerei-Probe (farbkante_flach): im Band stetiger Schwere-Anteil statt Sprung 0 / voll; ohne Wolke weiter 'belegt' (Schwere 0).
Aufruf: tools/py tools/test_abweichung_flach_band.py  (rc 0 = gruen)."""
import os, sys
import numpy as np
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import abweichungsfinder as AF
F = 0


def pruef(ok, t):
    global F
    print(("ok    " if ok else "FEHLER ") + t)
    if not ok: F += 1


P = np.random.default_rng(3).normal(size=(80, 3)) * 0.3 + np.array([3.3, 18.3, 25.6])
infos = {n: dict(nr=n) for n in range(4)}


def schwere(wm, streu=0.0, art="fehlt_kante", geprueft=True):
    fl = [dict(nr=n, fl_m2=0.5, teil_m=2.0, abw_m=0.3, wolke_m=(None if wm is None else wm + streu * (n - 1.5))) for n in range(4)]
    b = AF.gruppe_werten(art, fl, [1.0] * 4, P, infos, None, geprueft)
    return b[0]


s14, s15, s16 = (schwere(-w)["schwere"] for w in (0.14, 0.15, 0.16))
pruef(max(s14, s15) / min(s14, s15) <= 1.25 and max(s15, s16) / min(s15, s16) <= 1.25,
      f"(1) +-1 cm um FLACH_M: Schwere {s14} / {s15} / {s16} (Verhaeltnis <= 1,25; alt 2,0)")
s_in, s_aus, s_ohne = schwere(-0.05)["schwere"], schwere(-0.30)["schwere"], schwere(None)["schwere"]
pruef(abs(s_in / s_aus - AF.FLACH_DAEMPFUNG) < 1e-2 and abs(s_ohne - s_aus) < 1e-6,
      f"(2/3) weit innen gedaempft wie bisher ({s_in} = {AF.FLACH_DAEMPFUNG} x {s_aus}), ohne Wolke ungedaempft ({s_ohne})")
reihe = [schwere(-w)["schwere"] for w in np.arange(0.0, 0.32, 0.01)]
pruef(all(b >= a - 1e-9 for a, b in zip(reihe, reihe[1:])), f"(3) Schwere monoton in |wolke_m| ({reihe[0]} .. {reihe[-1]})")
b0, b1 = schwere(-0.15), schwere(-0.15, streu=0.1)
pruef(b0.get("flach_band_m") is not None and abs(b0["flach_band_m"] - AF.FLACH_BAND_M) < 1e-9 and b1["flach_band_m"] > b0["flach_band_m"],
      f"(4) Band = max(FLACH_BAND_M, Standardfehler): ohne Streuung {b0.get('flach_band_m')}, Streuung 0,1 m -> {b1.get('flach_band_m')}")
# (5) Malerei-Probe: Fotos sagen 'eben' (farb_probe ja), bildfest nein - Wolke entscheidet stetig
alt_bf, alt_fp = AF.bildfest_probe, AF.farb_probe
AF.bildfest_probe = lambda fl_, infos_, art: (False, {}, [])
AF.farb_probe = lambda fl_, infos_, art, **kw: (True, {})
try:
    m = {w: schwere(-w, geprueft=False) for w in (0.05, 0.14, 0.15, 0.16, 0.30)}
    m0 = schwere(None, geprueft=False)
    ok5 = (m[0.05]["art"] == "farbkante_flach" and m[0.05]["schwere"] == 0.0 and m[0.30]["schwere"] > 0 and m[0.30]["art"] == "fehlt_kante"
           and 0 < m[0.14]["schwere"] < m[0.15]["schwere"] < m[0.16]["schwere"] < m[0.30]["schwere"] and m0["art"] == "farbkante_flach")
    pruef(ok5, "(5) Malerei-Probe stetig: " + ", ".join(f"{w}: {m[w]['art']} {m[w]['schwere']}" for w in m) + f", ohne Wolke {m0['art']}")
finally:
    AF.bildfest_probe, AF.farb_probe = alt_bf, alt_fp
print("FEHLER gesamt:", F)
sys.exit(1 if F else 0)
