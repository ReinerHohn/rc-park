#!/usr/bin/env python3
"""test_stein_netz.py - synthetisch, < 30 s, nur CPU (Planschritt P-S 16.12.2026, V3-Mauerwerk-Verfahren in der Kette: Steinflaechen-Relief aus dem
OpenMVS-Netz-Hoehenbild, Schalter RCPARK_STEIN_NETZ, Standard AUS; Spec-Ausnahme 'OpenMVS-Netz' in modelle/SPEC_GESTALT_AUS_FOTOKANTEN.md).

Befund: Mauerwerk-Steinflaechen bleiben hinter V3 (Bosse-Bericht 16.12.: Einzelstein-Woelbung aus Fotos nicht messbar -> Familienwert). V3 baut das
Relief der Steinflaechen aus dem Netz-Hoehenbild (5 cm, geklemmt -0,10..+0,15 m). Die Kette segmentiert Steine aus Fotos und setzt jede Stirnflaeche eben.
ROT auf dem alten Stand (TEST_TOOLS=<Ordner mit altem quader_raster.py>): es gibt weder netz_ins_raster noch stein_netz_an noch quader_relief(netz=...).
Prueft:
  (a) Schalter: aus ohne Variable, '1' = alle Waende, 'w00,w05' = nur diese Waende (Relief-Dateiname <wand>_*.npz); Netz-Datei = <wand>.npz daneben.
  (b) netz_ins_raster: 5-cm-Netz (Rampe) ins 2-cm-Raster derselben Wand -> Werte an den Zellmitten auf 1 mm; Netzloch (rel 0) -> ungueltig.
  (c) ohne Netz: Stirnflaeche eben (Kern - Rand ~ 0). Mit Netz (Kuppe 4 cm je Stein): Kern - Rand = Netz-Woelbung (+-1,5 cm), Stein-Median (Lage)
      unveraendert (+-3 mm), Rillen gleiche Zellen (Umriss/Steinlage bleiben Fotokanten).
  (d) Stein mit Netzloch (> 1 - STEIN_NETZ_MIN_ANTEIL): bekommt KEIN Netz-Relief (kein stiller Rueckfall), wird im info gezaehlt.
  (e) Klemme: Ausreisser +0,5 m im Netz -> hoechstens +0,15 m ueber der Stirn.
  (f) Fugentiefe aus dem Netz: Netz-Fugen 8 cm tief -> Rillentiefe 8 cm (gemessen), flache Netz-Fugen -> Druckmindesttiefe.
  (g) Druckbarkeit druckerunabhaengig (MINMM x SCALE): Netz-Rauschen mit 4 cm Periode (< 7 cm = 0,8 mm H0) wird geglaettet (Rest < 25 %),
      info nennt den Anteil unter Mindestmass vorher/nachher.
"""
import os, sys, numpy as np
from scipy import ndimage as ndi
H = os.environ.get("TEST_TOOLS") or os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import quader_raster as Q
F = 0


def pruef(ok, t):
    global F; print(("  ok     " if ok else "  FEHLER ") + t, flush=True); F += not ok


def mauer(nx=6, ny=6, c=0.02, sw=0.6, sh=0.4):
    """Steine 60 x 40 cm, Fugen = 1-Zellen-Linien, Rand 0."""
    W, Hh = int(nx * sw / c), int(ny * sh / c); fuge = np.zeros((Hh, W), bool)
    for j in range(ny + 1): fuge[min(int(round(j * sh / c)), Hh - 1), :] = True
    for i in range(nx + 1): fuge[:, min(int(round(i * sw / c)), W - 1)] = True
    lab, n = ndi.label(~fuge); lab[[0, -1], :] = 0; lab[:, [0, -1]] = 0
    return np.unique(lab, return_inverse=True)[1].reshape(lab.shape).astype(np.int32), c


def kern_rand(h, lab):
    v = []
    for k, s_ in enumerate(ndi.find_objects(lab), start=1):
        if s_ is None: continue
        m = lab[s_] == k; dt = ndi.distance_transform_edt(np.pad(m, 1))[1:-1, 1:-1]; r = dt.max()
        if r < 3: continue
        v.append(float(np.median(h[s_][dt >= 0.5 * r]) - np.median(h[s_][m & (dt <= max(1.5, 0.3 * r))])))
    return float(np.median(v))


def kuppe(lab, hoehe):
    """Kuppe je Stein (cos-Form, Rand 0, Mitte hoehe)."""
    out = np.zeros(lab.shape)
    for k, s_ in enumerate(ndi.find_objects(lab), start=1):
        if s_ is None: continue
        m = lab[s_] == k; ii, jj = np.nonzero(m); ci, cj = ii.mean(), jj.mean(); ri, rj = (ii.max() - ii.min()) / 2 + 1, (jj.max() - jj.min()) / 2 + 1
        g = np.cos(np.clip(np.abs(np.arange(m.shape[0])[:, None] - ci) / ri, 0, 1) * np.pi / 2) * np.cos(np.clip(np.abs(np.arange(m.shape[1])[None, :] - cj) / rj, 0, 1) * np.pi / 2)
        out[s_][m] = hoehe * g[m]
    return out


print("(a) Schalter + Netz-Datei")
alt = os.environ.pop("RCPARK_STEIN_NETZ", None)
try:
    pruef(hasattr(Q, "stein_netz_an") and not Q.stein_netz_an("/x/relief/w00_misch.npz"), "ohne Variable aus")
    os.environ["RCPARK_STEIN_NETZ"] = "1"; pruef(hasattr(Q, "stein_netz_an") and Q.stein_netz_an("/x/relief/w07_foto.npz"), "'1' = alle Waende")
    os.environ["RCPARK_STEIN_NETZ"] = "w00,w05"
    pruef(hasattr(Q, "stein_netz_an") and Q.stein_netz_an("/x/relief/w05_misch.npz") and not Q.stein_netz_an("/x/relief/w01_misch.npz"), "'w00,w05' nur diese Waende")
    os.environ["RCPARK_STEIN_NETZ"] = "0"; pruef(hasattr(Q, "stein_netz_an") and not Q.stein_netz_an("/x/relief/w00_misch.npz"), "'0' aus")
    pruef(hasattr(Q, "netz_datei") and Q.netz_datei("/x/relief/w05_misch_q.npz") == "/x/relief/w05.npz", "Netz-Datei <wand>.npz daneben")
finally:
    os.environ.pop("RCPARK_STEIN_NETZ", None)
    if alt is not None: os.environ["RCPARK_STEIN_NETZ"] = alt

print("(b) netz_ins_raster")
a = np.array([1.0, 2.0]); t = np.array([1.0, 0.0])
Hn, Wn = 80, 60; zz_n = 0.0 + (Hn - 1 - np.arange(Hn) + 0.5) * 0.05; uu_n = 0.1 + (np.arange(Wn) + 0.5) * 0.05
reln = (0.01 * uu_n[None, :] + 0.02 * zz_n[:, None]).astype(np.float32); reln[30:34, 20:24] = 0.0
N = dict(rel=reln, a=a, t=t, u0=0.1, z0=0.0, px=0.05)
Hz, Wz = 150, 120; Z = dict(rel=np.zeros((Hz, Wz), np.float32), a=a, t=t, u0=0.1, z0=0.0, px=0.02)
if hasattr(Q, "netz_ins_raster"):
    hn, ok = Q.netz_ins_raster(Z, N)
    zz = (Hz - 1 - np.arange(Hz) + 0.5) * 0.02; uu = 0.1 + (np.arange(Wz) + 0.5) * 0.02; soll = 0.01 * uu[None, :] + 0.02 * zz[:, None]
    pruef(hn.shape == (Hz, Wz) and np.abs(hn - soll)[ok].max() < 0.001 and ok.mean() > 0.9, f"Rampe auf 1 mm (max {np.abs(hn - soll)[ok].max() * 1000:.2f} mm, gueltig {ok.mean():.2f})")
    # Netzloch Zeilen 30..33 / Spalten 20..23 (5 cm) -> z 2,30..2,50 / u 1,10..1,30 ungueltig
    i_ = int(round((Hz - 1) - (2.40 / 0.02 - 0.5))); j_ = int(round((1.2 - 0.1) / 0.02 - 0.5))
    pruef(not ok[i_, j_], "Netzloch ungueltig")
else: pruef(False, "netz_ins_raster fehlt")

print("(c)-(g) quader_relief mit Netz")
lab, c = mauer(); front = 0.05 + 0.0 * lab
t0 = np.full(lab.shape, 0.05)                                     # Feinrelief ohne Fugen (Fugentiefe kommt nur aus dem Netz)
try:
    h0, i0 = Q.quader_relief(t0, lab, c)
    kr0 = kern_rand(h0, lab); pruef(abs(kr0) < 0.003, f"ohne Netz eben (Kern-Rand {kr0 * 100:.2f} cm)")
    netz = t0 + kuppe(lab, 0.04); ok_n = np.ones(lab.shape, bool)
    h1, i1 = Q.quader_relief(t0, lab, c, netz=netz, netz_ok=ok_n)
    kr1 = kern_rand(h1, lab); krn = kern_rand(netz, lab)
    pruef(krn > 0.015 and abs(kr1 - krn) <= max(0.25 * krn, 0.005), f"mit Netz Kern-Rand {kr1 * 100:.2f} cm = Netz {krn * 100:.2f} cm (+-25 %)")
    ids = np.arange(1, lab.max() + 1); m0 = np.asarray(ndi.median(h0, lab, ids)); m1 = np.asarray(ndi.median(h1, lab, ids))
    # Median ohne Rillenzellen vergleichen (Rillen gleich)
    r0 = h0 < front - 0.03; r1 = h1 < front - 0.03
    pruef(np.array_equal(r0, r1), f"Rillenzellen gleiche Lage ({int(r0.sum())} / {int(r1.sum())}; Grund unter der gebauten Steinkante)")
    lab_ohne = np.where(r0, 0, lab); m0b = np.asarray(ndi.mean(h0, lab_ohne, ids)); m1b = np.asarray(ndi.mean(h1, lab_ohne, ids))
    pruef(np.nanmax(np.abs(m1b - m0b)) < 0.003, f"Stein-Lage (Mittel) unveraendert (max {np.nanmax(np.abs(m1b - m0b)) * 1000:.1f} mm)")
    pruef(bool(i1.get("stein_netz", {}).get("gebaut")), "info stein_netz gebaut")
    # (d) Netzloch auf Stein 1
    ok_d = ok_n.copy(); s1 = lab == 1; ok_d[s1] = False
    h2, i2 = Q.quader_relief(t0, lab, c, netz=netz, netz_ok=ok_d)
    inner = ndi.binary_erosion(s1, iterations=5)
    pruef(np.ptp(h2[inner]) < 0.002 and i2.get("stein_netz", {}).get("ohne_netz") == 1, f"Stein ohne Netz bleibt eben, gezaehlt ({i2.get('stein_netz', {}).get('ohne_netz')})")
    # (e) Klemme
    netz_e = netz.copy(); ii, jj = np.argwhere(ndi.binary_erosion(lab == 5, iterations=6))[0]; netz_e[ii - 1:ii + 2, jj - 1:jj + 2] += 0.5
    h3, i3 = Q.quader_relief(t0, lab, c, netz=netz_e, netz_ok=ok_n)
    pruef(float(np.max(h3 - h0)) <= 0.15 + 1e-6, f"Klemme: max ueber Stirn {np.max(h3 - h0) * 100:.1f} cm <= 15 cm")
    # (f) Fugentiefe aus dem Netz
    fuge_netz = np.where(lab == 0, 0.05 - 0.08, netz); h4, i4 = Q.quader_relief(t0, lab, c, netz=fuge_netz, netz_ok=ok_n)
    tn = i4.get("stein_netz", {}).get("fugentiefe_netz_m")
    pruef(tn is not None and abs(tn - 0.08) < 0.015 and abs(i4["rille_tiefe_m"] - tn) < 0.002, f"Netz-Fuge 8 cm -> gemessen {tn}, Rille {i4['rille_tiefe_m']}")
    pruef(abs(i1["rille_tiefe_m"] - Q.druckmass()[1]) < 0.002, f"flache Netz-Fuge -> Druckmindesttiefe {i1['rille_tiefe_m']}")
    # (g) Druckbarkeit: 4-cm-Rauschen (Schachbrett 2 Zellen)
    yy, xx = np.indices(lab.shape); rau = 0.02 * np.where(((yy // 1) + (xx // 1)) % 2 == 0, 1.0, -1.0)
    h5, i5 = Q.quader_relief(t0, lab, c, netz=netz + rau, netz_ok=ok_n)
    inner_all = ndi.binary_erosion(lab > 0, iterations=4); rest = (h5 - h1)[inner_all]
    sn = i5.get("stein_netz", {})
    pruef(np.std(rest) < 0.25 * 0.02, f"Rauschen 4 cm geglaettet (Rest {np.std(rest) * 1000:.1f} mm von 20 mm)")
    pruef("unter_mindestmass_vorher" in sn and "unter_mindestmass_nachher" in sn and sn["unter_mindestmass_nachher"] < sn["unter_mindestmass_vorher"],
          f"info Anteil unter Mindestmass vorher {sn.get('unter_mindestmass_vorher')} / nachher {sn.get('unter_mindestmass_nachher')}")
except TypeError as e:
    pruef(False, f"quader_relief kennt netz= nicht ({e})")

print("ERGEBNIS:", "alle bestanden" if F == 0 else f"{F} FEHLER"); sys.exit(1 if F else 0)
