#!/usr/bin/env python3
"""test_tor_meter.py - Meter-Auswertung der Ecken-Tore (13.12.2026, Plan F, Zweig tore-meter-1213). Synthetisch + Rohdaten (wenn vorhanden), < 5 s, CPU.
  1 px -> m: m = px * Entfernung / f_px (Kamera 10 m und 30 m)
  2 gleicher 0,10-m-Versatz am Objekt: in px nah ~3x groesser als fern, in Metern gleich (Kern der Ursache restfehler_ursache_1213)
  3 px-Tore unveraendert: ecken_peilung_tor.py / endpunkt_tor_meter.py behalten px-Zeile und rc-Logik (Quelltext)
  4 Schwelle METER_TOR im Register mit Beleg UND dem Hinweis 'nicht unabhaengig'
  5 Rohdaten (nur wenn /media/oem/rcdaten da): Claude B/R 0,085-0,094 m, Codex 0,078 m je <= 0,01 m (rows.json + K-*.json der Kurzkette)
Aufruf: tools/py tools/test_tor_meter.py"""
import os, sys, json
import numpy as np, cv2
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
F = 0


def pruef(ok, text):
    global F
    print(("ok   " if ok else "ROT  ") + text); F += 0 if ok else 1


import tor_meter as TM


def kam(d, f=2000.0):
    return dict(rvec=[0.0, 0.0, 0.0], t=[0.0, 0.0, d], f_px=f, cx=1000.0, cy=750.0, k1=0.0)


P = np.array([0.0, 0.0, 0.0])
m10, d10 = TM.meter_je_foto(kam(10), P, 10.0); m30, d30 = TM.meter_je_foto(kam(30), P, 10.0)
pruef(abs(m10 - 0.05) < 1e-9 and abs(m30 - 0.15) < 1e-9 and abs(d10 - 10) < 1e-9, f"1 px->m: 10 px = {m10:.3f} m bei 10 m, {m30:.3f} m bei 30 m (erwartet 0,05 / 0,15)")


def px_versatz(K, dx):
    R = cv2.Rodrigues(np.array(K["rvec"]))[0]; t = np.array(K["t"])
    pr = lambda X: K["f_px"] * (R @ X + t)[0] / (R @ X + t)[2]
    return abs(pr(np.array([dx, 0.0, 0.0])) - pr(P))


pn, pf = px_versatz(kam(10), 0.1), px_versatz(kam(30), 0.1)
mn, _ = TM.meter_je_foto(kam(10), P, pn); mf, _ = TM.meter_je_foto(kam(30), P, pf)
pruef(pn / pf > 2.5 and abs(mn - 0.1) < 0.002 and abs(mf - 0.1) < 0.002, f"2 0,10 m Versatz: {pn:.1f} px nah / {pf:.1f} px fern, Meter {mn:.3f} / {mf:.3f}")
pruef(TM.urteil(0.11) == "GRUEN" and TM.urteil(0.13) == "ROT", "2b Meter-Urteil an der Schwelle")
med, medd, _ = TM.meter_median([kam(10), kam(20), kam(30)], P, [10, 10, 10]); pruef(abs(med - 0.1) < 1e-9 and abs(medd - 20) < 1e-9, "2c Median je Punkt")

q = open(os.path.join(HIER, "ecken_peilung_tor.py")).read(); e = open(os.path.join(HIER, "endpunkt_tor_meter.py")).read()
pruef('Median {np.median(ds):.1f} px, Max {max(ds):.1f} px' in q and "ok = np.median(ds) <= gr; rc |= 0 if ok else 1" in q, "3a ecken_peilung_tor: px-Zeile und rc-Logik unveraendert, Meter nur zusaetzlich")
pruef("gr = max(15.0, 2 * float(np.median(loo)))" in e and "return 0 if all(e[\"px_gruen\"]" in e, "3b endpunkt_tor_meter: px-Grenze max(15, 2*loo), rc nur aus px")

R = json.load(open(os.path.join(HIER, "schwellen_register.json")))["eintraege"].get("tools/tor_meter.py:METER_TOR")
pruef(bool(R) and abs(R["wert"] - TM.METER_TOR) < 1e-12 and "nicht unabhaengig" in R["beleg"] and "0,078" in R["beleg"], "4 Register: METER_TOR mit Beleg und Hinweis 'nicht unabhaengig'")

MP = "/media/oem/rcdaten/rc-park_kurzkette/schwabentor-1122/kurz_20261213_003812/repo/modelle/schwabentor-1122/messprotokoll"
RJ = os.path.join(HIER, "..", "Doku", "projekt", "pipeline", "restfehler_ursache_1213", "rows.json")
if os.path.isdir(MP) and os.path.exists(RJ):
    rows = json.load(open(RJ))["rows"]; K = lambda n: json.load(open(f"{MP}/K-{n}.json"))["kamera"]
    med_m = lambda sel: float(np.median([x["res"] * x["dist"] / K(x["foto"])["f_px"] for x in rows if sel(x["satz"])]))
    ob, orr, cx = med_m(lambda s: s == "opus_B"), med_m(lambda s: s == "opus_R"), med_m(lambda s: s.startswith("codex"))
    pruef(0.085 - 0.01 <= ob <= 0.094 + 0.01 and 0.085 - 0.01 <= orr <= 0.094 + 0.01, f"5a Rohdaten Claude B {ob:.3f} / R {orr:.3f} m (Soll 0,085-0,094 +-0,01)")
    pruef(abs(cx - 0.078) <= 0.01, f"5b Rohdaten Codex {cx:.3f} m (Soll 0,078 +-0,01)")
else:
    print("skip 5 (Rohdaten nicht da)")
print(f"{F} Fehler"); sys.exit(1 if F else 0)
