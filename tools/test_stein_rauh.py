#!/usr/bin/env python3
"""test_stein_rauh.py - synthetisch, < 20 s, nur CPU (Planschritt P-S 16.12.2026, Nutzerentscheid: die lokale Feinrechnung (w*_misch 'fein', COLMAP
PatchMatch) darf die RAUHEIT der Steinflaechen liefern; Schalter RCPARK_STEIN_RAUH, Standard AUS).

Befund: V3-Steine rau/koernig wie das Foto, Kette glatte Kissen. Ursache (tools/versuche/stein_netz_1216/rauheit.py): V3 nimmt das Feinrelief (west_misch,
Rauheit < 7 cm RMS 4-7 mm), quader_raster setzt jede Stirn eben und wirft die Feinrechnung (6-8 mm) weg.
ROT auf dem alten Stand (TEST_TOOLS=<Ordner mit altem quader_raster.py>): kein stein_rauh_an, quader_relief kennt rauh= nicht.
Prueft:
  (a) Schalter wie RCPARK_STEIN_NETZ ('1' alle, 'w00,w05' je Wand, '0'/leer aus).
  (b) aus: Stirn eben. an: Rauheit-RMS der Stirn = Hochpass des Feinreliefs (+-30 %), Stein-Mittel unveraendert (+-2 mm), Rillen gleiche Zellen.
  (c) nur gemessene Zellen: Stein ohne Feinrechnung (Maske aus) bleibt eben (keine erfundene Rauheit).
  (d) Klemme +-3 cm (Ausreisser 0,3 m).
  (e) keine Einblutung der Fuge: Fugenzellen tief im Feinrelief erzeugen am Steinrand keinen Graben (Randzellen-RMS ~ Innen-RMS).
  (f) Rauschabzug aus der Messung: Zellrauschen (unkorreliert) dazu -> Faktor < 1 (Nachbarkorrelation), Ergebnis-RMS naeher an der echten Koernung als roh.
"""
import os, sys, numpy as np
from scipy import ndimage as ndi
H = os.environ.get("TEST_TOOLS") or os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import quader_raster as Q
F = 0


def pruef(ok, t):
    global F; print(("  ok     " if ok else "  FEHLER ") + t, flush=True); F += not ok


def mauer(nx=5, ny=5, c=0.02, sw=0.6, sh=0.4):
    W, Hh = int(nx * sw / c), int(ny * sh / c); fuge = np.zeros((Hh, W), bool)
    for j in range(ny + 1): fuge[min(int(round(j * sh / c)), Hh - 1), :] = True
    for i in range(nx + 1): fuge[:, min(int(round(i * sw / c)), W - 1)] = True
    lab, n = ndi.label(~fuge); lab[[0, -1], :] = 0; lab[:, [0, -1]] = 0
    return np.unique(lab, return_inverse=True)[1].reshape(lab.shape).astype(np.int32), c


print("(a) Schalter")
alt = os.environ.pop("RCPARK_STEIN_RAUH", None)
try:
    ok = hasattr(Q, "stein_rauh_an")
    pruef(ok and not Q.stein_rauh_an("/r/w00_misch.npz"), "ohne Variable aus")
    os.environ["RCPARK_STEIN_RAUH"] = "w00,w05"; pruef(ok and Q.stein_rauh_an("/r/w05_misch.npz") and not Q.stein_rauh_an("/r/w07_misch.npz"), "je Wand")
    os.environ["RCPARK_STEIN_RAUH"] = "1"; pruef(ok and Q.stein_rauh_an("/r/w07_misch.npz"), "'1' alle")
finally:
    os.environ.pop("RCPARK_STEIN_RAUH", None)
    if alt is not None: os.environ["RCPARK_STEIN_RAUH"] = alt

print("(b)-(e) quader_relief mit Rauheit")
lab, c = mauer(); rng = np.random.default_rng(3)
korn = ndi.gaussian_filter(rng.normal(0, 1, lab.shape), 0.8); korn *= 0.007 / korn.std()          # Koernung ~ 7 mm RMS, Strukturen 2-5 cm
t = 0.05 + korn; t[lab == 0] = 0.05 - 0.06                                                          # Fugen im Feinrelief 6 cm tief
stein = lab > 0; innen = ndi.binary_erosion(stein, iterations=4)
try:
    h0, i0 = Q.quader_relief(t, lab, c)
    li0 = np.where(innen, lab, 0); mw0 = np.r_[0.0, np.nan_to_num(np.asarray(ndi.mean(h0, li0, np.arange(1, lab.max() + 1))))][li0]
    pruef(np.std((h0 - mw0)[innen]) < 0.0005, f"aus: Stirn je Stein eben (std {np.std((h0 - mw0)[innen]) * 1000:.2f} mm)")
    h1, i1 = Q.quader_relief(t, lab, c, rauh=np.ones(lab.shape, bool))
    hp_soll = korn - ndi.gaussian_filter(korn, Q.STEIN_RAUH_SIGMA / c)
    r1 = (h1 - h0)[innen]; s_soll = np.std(hp_soll[innen])
    s_soll = s_soll * i1.get("stein_rauh", {}).get("faktor", 1.0)
    pruef(abs(np.std(r1) - s_soll) <= 0.3 * s_soll, f"an: Rauheit {np.std(r1) * 1000:.1f} mm = Hochpass Feinrelief {s_soll * 1000:.1f} mm (+-30 %)")
    pruef(np.corrcoef(r1, hp_soll[innen])[0, 1] > 0.8, f"Rauheit folgt dem Feinrelief (r {np.corrcoef(r1, hp_soll[innen])[0, 1]:.2f})")
    ids = np.arange(1, lab.max() + 1); li = np.where(innen, lab, 0)
    dm = np.abs(np.asarray(ndi.mean(h1, li, ids)) - np.asarray(ndi.mean(h0, li, ids)))
    pruef(np.nanmax(dm) < 0.002, f"Stein-Mittel unveraendert (max {np.nanmax(dm) * 1000:.1f} mm)")
    r0 = h0 < 0.05 - 0.03; pruef(np.array_equal(r0, h1 < 0.05 - 0.03 - 0.0) or np.array_equal(r0, (h1 < 0.05 - 0.03) & ~(innen & ~r0)), f"Rillen gleiche Zellen")
    pruef("stein_rauh" in i1 and i1["stein_rauh"].get("rms_mm") is not None and "druck" in i1["stein_rauh"], f"info stein_rauh {i1.get('stein_rauh', {}).get('rms_mm')} mm + Druckmerkmal")
    # (c) Stein 1 ohne Feinrechnung
    m = np.ones(lab.shape, bool); m[lab == 1] = False; h2, _ = Q.quader_relief(t, lab, c, rauh=m)
    in1 = innen & (lab == 1); pruef(np.std(h2[in1]) < 0.0005, f"Stein ohne Feinrechnung eben (std {np.std(h2[in1]) * 1000:.2f} mm)")
    # (d) Klemme
    t3 = t.copy(); ii, jj = np.argwhere(innen & (lab == 7))[3]; t3[ii, jj] += 0.3; h3, _ = Q.quader_relief(t3, lab, c, rauh=np.ones(lab.shape, bool))
    pruef(float(np.max(np.abs(h3 - h0)[innen])) <= Q.STEIN_RAUH_KLEMME + 1e-6, f"Klemme {np.max(np.abs(h3 - h0)[innen]) * 100:.1f} cm <= 3 cm")
    # (e) keine Einblutung der Fuge: Randring (1-3 Zellen vom Rand) im Mittel nicht tiefer als innen
    ring = ndi.binary_erosion(stein, iterations=1) & ~ndi.binary_erosion(stein, iterations=3) & ~r0
    dr = float(np.mean((h1 - h0)[ring])); pruef(abs(dr) < 0.002, f"keine Fugen-Einblutung am Steinrand (Mittel {dr * 1000:.1f} mm)")
    # (f) Zellrauschen
    rausch = rng.normal(0, 0.008, lab.shape); h6, i6 = Q.quader_relief(t + rausch, lab, c, rauh=np.ones(lab.shape, bool)); sr = i6["stein_rauh"]
    echt = np.std(hp_soll[innen]); roh = np.std(((t + rausch) - ndi.gaussian_filter(t + rausch, Q.STEIN_RAUH_SIGMA / c))[innen]); erg = np.std((h6 - h0)[innen])
    pruef(sr["faktor"] < i1["stein_rauh"]["faktor"] and abs(erg - echt) < abs(roh - echt), f"Rauschabzug: Faktor {sr['faktor']} (ohne Rauschen {i1['stein_rauh']['faktor']}), RMS {erg * 1000:.1f} mm naeher an echt {echt * 1000:.1f} als roh {roh * 1000:.1f}")
except TypeError as e:
    pruef(False, f"quader_relief kennt rauh= nicht ({e})")
except AttributeError as e:
    pruef(False, f"fehlt: {e}")

print("ERGEBNIS:", "alle bestanden" if F == 0 else f"{F} FEHLER"); sys.exit(1 if F else 0)
