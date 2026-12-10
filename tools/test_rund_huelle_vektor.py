#!/usr/bin/env python3
"""test_rund_huelle_vektor.py - B6 (10.12.2026, Plan plan_befunde_2026-12-10 B6: bauplan_rund_huelle 67-171 s, GPU 0 %, 4 Kerne). Profil auf echter Eingabe
(kurz_20261210_173934, cProfile 76 s): rund_aus_huelle.main 23 s EIGENE Zeit = Gitter X per Python-Liste je (z, x) (325 901 np.array), dazu
drehkoerper_aus_fotos.einseitig_halb 22 s (19 800 Zeilen, while-Schleife Pixel fuer Pixel mit np.arange + .all() = 11 Mio. Aufrufe). Kein GPU-Fall (Arrays je
Zeile < 1000 Werte, Python-Overhead): VEKTORISIERT, BITGLEICH.
  V1 neue Funktionen vorhanden (alter Stand: fehlen -> ROT): drehkoerper_aus_fotos.einseitig_halb ohne while-Schleife, rund_aus_huelle.gitter_punkte.
  V2 einseitig_halb == alte Schleife (Referenz hier im Test, woertlich) auf 3000 Zufallszeilen + Randfaelle (Achse am Rand, Lauf laenger als Zeile, alles Himmel,
     kein Himmel, Maske None/teilweise, NaN in d, ungleichmaessige Laeufe) - Rueckgabe identisch (inkl. inf/nan, Bitmuster).
  V3 gitter_punkte == Python-Liste [[A0 + x q0, A1 + x q1, z] for z in zs for x in xs] bitgleich (mehrere A, q, Schrittweiten).
  V4 Laufzeit: einseitig_halb neu >= 5x schneller auf 2000 Zeilen (Zeit nur Anzeige + Grenze).
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_rund_huelle_vektor.py   rc 0 bestanden, 1 Fehler."""
import os, sys, time, inspect
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import drehkoerper_aus_fotos as DK
import rund_aus_huelle as RH

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


def alt_einseitig(d, xs, himmel=None, schwelle=DK.DUNKEL):
    """Woertliche Kopie der Schleifenfassung vor B6 (10.12.2026) - Referenz."""
    d = np.nan_to_num(np.asarray(d, float), nan=0.0); xs = np.asarray(xs, float); dx = float(xs[1] - xs[0]); n = len(xs)
    sk = d <= schwelle
    if himmel is not None: sk_m = sk & np.asarray(himmel, bool)
    else: sk_m = sk
    a = np.abs(xs) <= DK.ACHSE_HALB_M
    if a.any() and sk_m[a].mean() >= 0.5: return np.nan, np.nan
    i0 = int(np.argmin(np.abs(xs))); lauf = max(1, int(round(DK.HIMMEL_LAUF_M / dx))); out = []
    for sg in (-1, 1):
        i = i0; kante = None
        while 0 <= i + sg * lauf < n:
            j = i + sg * np.arange(1, lauf + 1)
            if sk[j].all(): kante = i; break
            i += sg
        if kante is None: out.append(sg * np.inf); continue
        x_k = float(xs[kante]); hin = (sg * (xs - x_k) >= DK.HIMMEL_DAHINTER[0]) & (sg * (xs - x_k) <= DK.HIMMEL_DAHINTER[1])
        if hin.sum() < 2 or sk_m[hin].mean() < DK.HIMMEL_ANTEIL: out.append(sg * np.inf); continue
        out.append(x_k + sg * dx / 2)
    return out[0], out[1]


def bits(v): return np.asarray(v, np.float64).tobytes()


neu_da = hasattr(RH, "gitter_punkte") and "while" not in inspect.getsource(DK.einseitig_halb)
pruef(neu_da, "V1 einseitig_halb ohne while-Schleife + rund_aus_huelle.gitter_punkte vorhanden (alter Stand: fehlen)")

print("V2 einseitig_halb == Schleife")
rng = np.random.default_rng(5); n_f = 0; abw = []
for k in range(3000):
    dx = float(rng.choice([0.005, 0.01, 0.013, 0.02, 0.05, 0.11])); xr = float(rng.uniform(0.3, 4.0)); x0 = -xr + float(rng.uniform(-0.3, 0.3)) * (k % 3 == 0)
    xs = np.arange(x0, xr + 1e-9, dx)
    if len(xs) < 2: continue
    # Koerper um die Achse mit Zufallsbreite, Draehte, Wand auf einer Seite, Rauschen
    d = np.zeros(len(xs)); r_l, r_r = rng.uniform(0, xr), rng.uniform(0, xr); d[(xs > -r_l) & (xs < r_r)] = 1.0
    for _ in range(rng.integers(0, 4)):
        c = rng.uniform(-xr, xr); d[np.abs(xs - c) < rng.uniform(0.005, 0.12)] = rng.uniform(0.3, 1.2)
    if k % 5 == 0: d[xs > rng.uniform(0, xr)] = 1.0
    if k % 7 == 0: d += rng.normal(0, 0.3, len(xs))
    if k % 11 == 0: d[rng.random(len(xs)) < 0.05] = np.nan
    if k % 13 == 0: d[:] = 0.0
    if k % 17 == 0: d[:] = 1.0
    hm = None if k % 2 else (rng.random(len(xs)) < rng.uniform(0.5, 1.0))
    sw = DK.DUNKEL if k % 4 else float(rng.uniform(0.2, 0.8))
    a = alt_einseitig(d, xs, hm, sw)
    b = DK.einseitig_halb(d, xs, hm, sw) if neu_da else a
    n_f += 1
    if bits(a) != bits(b): abw.append((k, a, b))
pruef(neu_da and not abw, f"{n_f} Zeilen identisch (Bitmuster inkl. inf/nan)" + (f": {abw[:3]}" if abw else ""))
# Randfaelle ausdruecklich
xs = np.arange(-0.04, 0.03, 0.01); rf = [(np.ones(len(xs)), xs, None), (np.zeros(len(xs)), xs, None), ((np.arange(len(xs)) < 3).astype(float), xs, None)]
xs2 = np.arange(0.0, 2.0, 0.01); rf += [(np.r_[np.ones(50), np.zeros(150)], xs2, None), (np.r_[np.zeros(150), np.ones(50)], xs2 - 1.99, None)]
pruef(neu_da and all(bits(alt_einseitig(*r)) == bits(DK.einseitig_halb(*r)) for r in rf), f"{len(rf)} Randfaelle (Achse am Rand, Lauf > Zeile, alles/kein Himmel) identisch")

print("V3 gitter_punkte == Python-Liste")
ok3 = True
for A, q, xs, zs in [(np.array([1.234, -5.6]), np.array([0.6, -0.8]), np.arange(-3.1, 3.1 + 1e-9, 0.013), np.round(np.arange(2.0, 14.0 + 1e-9, 0.05), 2)),
                     (np.array([-0.1, 0.07]), np.array([np.sin(1.1), -np.cos(1.1)]), np.arange(-0.5, 0.5 + 1e-9, 0.01), np.round(np.arange(0.0, 1.0, 0.1), 2))]:
    ref = np.array([[A[0] + x * q[0], A[1] + x * q[1], z] for z in zs for x in xs])
    neu = RH.gitter_punkte(A, q, xs, zs) if neu_da else ref
    ok3 &= neu.dtype == ref.dtype and neu.shape == ref.shape and neu.tobytes() == ref.tobytes()
pruef(neu_da and ok3, "Gitter bitgleich (2 Achsen/Richtungen/Schrittweiten)")

print("V4 Laufzeit")
if neu_da:
    xs = np.arange(-3.0, 3.0 + 1e-9, 0.01); Z = [np.where(np.abs(xs) < rng.uniform(0.5, 2.5), 1.0, 0.0) for _ in range(2000)]
    t0 = time.time(); [alt_einseitig(d, xs) for d in Z]; ta = time.time() - t0
    t0 = time.time(); [DK.einseitig_halb(d, xs) for d in Z]; tn = time.time() - t0
    pruef(tn * 5 <= ta, f"2000 Zeilen: Schleife {ta:.2f} s, neu {tn:.2f} s ({ta / max(tn, 1e-9):.0f}x)")
print("ERGEBNIS:", "BESTANDEN" if not F else f"{len(F)} FEHLER")
sys.exit(1 if F else 0)
