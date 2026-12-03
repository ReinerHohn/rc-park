#!/usr/bin/env python3
"""test_cpu_deckel_waechter.py - Takt-Deckel-Alarm (01.12.2026): synthetischer sysfs-Baum, scaling_max 2,0 von 5,5 GHz -> ALARM; voll -> kein Alarm."""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
import cpu_deckel_waechter as w
def baum(w_, maxima, hw=5500000):
    for i, mx in enumerate(maxima):
        d = f"{w_}/cpu{i}/cpufreq"; os.makedirs(d)
        open(d + "/scaling_max_freq", "w").write(str(mx)); open(d + "/cpuinfo_max_freq", "w").write(str(hw))
f = 0
with tempfile.TemporaryDirectory() as t1, tempfile.TemporaryDirectory() as t2:
    baum(t1, [2000000] * 4); baum(t2, [5500000] * 3 + [5400000])
    a = w.takt_deckel_prozent(t1); b = w.takt_deckel_prozent(t2)
    m = dict(pl1=55, pl2=130, regler=True, kerne=28, watt=60, temp=78)
    ua, _ = w.urteil(dict(m, takt=a)); ub, _ = w.urteil(dict(m, takt=b))
    if not (a == (36, 2000) and ua and ua.startswith("TAKT-DECKEL")): print("FEHLER Deckel 2 GHz nicht erkannt:", a, ua); f = 1
    if ub is not None: print("FEHLER voller Takt loest Alarm aus:", b, ub); f = 1
if w.takt_deckel_prozent("/nicht/da") != (100, 0): print("FEHLER nicht lesbar muss (100,0) sein"); f = 1
# 03.12.: energy_uj nur root lesbar -> watt None darf keinen Deckel-Alarm ausloesen (Fehlalarm '0 W bei 68 C' 02:28)
mu = dict(pl1=100, pl2=130, regler=True, kerne=28, watt=None, temp=68, takt=(100, 0))
if w.urteil(mu) != (None, False): print("FEHLER watt unbekannt loest Deckel aus:", w.urteil(mu)); f = 1
if w.urteil(dict(mu, watt=0.0)) != (None, True): print("FEHLER rote Probe: 0 W gelesen muss gedrosselt sein"); f = 1
if "?" not in w._w(mu): print("FEHLER Anzeige unbekannte Leistung"); f = 1
if not f: print("cpu_deckel_waechter: Takt-Deckel-Alarm ok (2 GHz -> Alarm, voll -> ruhig, nicht lesbar -> ruhig)")
sys.exit(f)
