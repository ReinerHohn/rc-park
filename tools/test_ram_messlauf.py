#!/usr/bin/env python3
"""test_ram_messlauf.py - Auswertung tools/ram_messlauf.py rechnet PSI-Differenzen richtig und meldet fehlende Felder (kein Raten). Verwandt: tools/ram_messlauf.py, tools/auslastung_messen.py"""
import os, sys, json
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
from pfade import temp_ordner
import ram_messlauf as R, auslastung_messen as A
d = temp_ordner("ram_messlauf_"); fehler = []
def ok(c, t):
    print(("  ok  " if c else "  FEHLER ") + t); (c or fehler.append(t))
p = os.path.join(d, "p.jsonl")
with open(p, "w") as f:
    for i in range(7): f.write(json.dumps(dict(t=1000 + 10 * i, ram_frei_mb=1000 if i < 2 else 5000, psi_full_us=i * 2_000_000, psi_some_us=i * 4_000_000, swap_mb=100 * i, pswpin=i, pswpout=10 * i)) + "\n")
r = R.auswerten(p)
ok(r["dauer_min"] == 1.0 and r["full_s"] == 12 and r["some_s"] == 24 and r["swap_spitze_mb"] == 600 and r["seiten_aus"] == 60, f"Rechnung: {r}")
ok(abs(r["anteil_proben_ram_unter_1500mb"] - 2 / 7) < 0.001, "Anteil knapper Proben")
q = os.path.join(d, "alt.jsonl"); open(q, "w").write(json.dumps(dict(t=1, ram_frei_mb=9)) + "\n")
ok("fehler" in R.auswerten(q), "alte Probe ohne PSI -> Fehlermeldung statt Zahl")
s = A.speicher_druck(); ok(set(s) == {"psi_some_us", "psi_full_us", "swap_mb", "pswpin", "pswpout"} and s["swap_mb"] is not None, "Sampler liefert die Felder")
print("ALLE PROBEN BESTANDEN" if not fehler else f"{len(fehler)} Fehler"); sys.exit(1 if fehler else 0)
