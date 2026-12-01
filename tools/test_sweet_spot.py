#!/usr/bin/env python3
"""test_sweet_spot.py - Auswertung tools/sweet_spot.py: Temperatur-/Takt-/Leistungsrechnung an synthetischer Probe, alte Probe -> Fehlermeldung, Sampler liefert Felder. Verwandt: tools/sweet_spot.py, tools/auslastung_messen.py"""
import os, sys, json
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
from pfade import temp_ordner
import sweet_spot as S, auslastung_messen as A
d = temp_ordner("sweet_spot_"); fehler = []
def ok(c, t):
    print(("  ok  " if c else "  FEHLER ") + t); (c or fehler.append(t))
p = os.path.join(d, "p.jsonl")
with open(p, "w") as f:
    for i in range(10):
        f.write(json.dumps(dict(t=100 + 10 * i, kerne=24, ram_frei_mb=900 if i == 3 else 4000, temp_paket_c=80 + 2 * i, drossel_paket=100 + 5 * i, drossel_kerne=1000 + i, mhz_mittel=4000 - 100 * i, mhz_max=5000,
                                energie_uj=1_000_000 + i * 650_000_000, pl1_w=70, fan1_rpm=4000, fan2_rpm=4200, temp_nvme_c=50, psi_full_us=i * 1_000_000, psi_some_us=i * 3_000_000,
                                psi_cpu_some_us=i * 1_000_000, psi_io_some_us=0, psi_io_full_us=0, swap_mb=10 * i, gpu_temp_c=40, gpu_w=5.0)) + "\n")
r = S.auswerten(p)
ok(r["temp_paket"]["max"] == 98 and r["temp_paket"]["anteil_ab_90c"] == 0.5 and r["temp_paket"]["anteil_ab_95c"] == 0.2, f"Temperatur: {r['temp_paket']}")
ok(r["drossel_paket_zuwachs"] == 45 and r["drossel_kerne_zuwachs"] == 9, "Drosselzaehler-Zuwachs")
ok(abs(r["leistung_w"]["unter_last_mittel"] - 65.0) < 0.01 and r["leistung_w"]["anteil_nahe_pl1"] == 0.0, f"Leistung 65 W = 93 % PL1, unter 95 %: {r['leistung_w']}")
ok(r["takt_mhz"]["unter_last_mittel"] == 3550.0, f"Takt: {r['takt_mhz']}")
q = os.path.join(d, "alt.jsonl"); open(q, "w").write("\n".join(json.dumps(dict(t=i, kerne=3, ram_frei_mb=5)) for i in range(5)) + "\n")
ok("fehler" in S.auswerten(q), "alte Probe ohne Hardwarefelder -> Fehlermeldung")
h = A.hardware_werte(); ok(all(k in h for k in ("temp_paket_c", "energie_uj", "mhz_mittel", "drossel_paket")) and h["temp_paket_c"] is not None, f"Sampler liefert Felder: {sorted(h)[:6]}")
ok(len(S.urteil(r)) == 4, "vier Urteilszeilen")
print("ALLE PROBEN BESTANDEN" if not fehler else f"{len(fehler)} Fehler"); sys.exit(1 if fehler else 0)
