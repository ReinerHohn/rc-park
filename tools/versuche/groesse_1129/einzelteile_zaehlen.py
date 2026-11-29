#!/usr/bin/env python3
"""einzelteile_zaehlen.py <zonen.json> <zone-praefixe> <stl> [stl ...] - wie viele Einzelteil-Zonen liefert endmodell_tor.einzelteil_zonen je Elternzone?
(29.11.2026, Probe vor dem Pod-Lauf; CPU, nur lesen)."""
import sys, os, json, collections
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import endmodell_tor as ET

Z = json.load(open(sys.argv[1])); Z = Z.get("zonen", Z); pf = sys.argv[2].split(",")
Z = {z: e for z, e in Z.items() if any(z.startswith(p) for p in pf)}
obj = json.load(open("/home/oem/git/rc-park/modelle/schwabentor-1122/objekt.json"))
with __import__("pfade").arbeitsordner("einzelprobe_") as td:
    E = ET.einzelteil_zonen(sys.argv[3:], obj, Z, td, FA=json.load(open("/media/oem/scan/rc-park_daten/schwabentor-1122/fassade/fassaden.json"))["fassaden"])
c = collections.Counter(e["eltern"] for e in E.values())
for z in sorted(Z): print(f"{z}: {c.get(z, 0)} Einzelteile " + ", ".join(sorted(k.split('~')[1] for k in E if E[k]['eltern'] == z)[:6]))
print("gesamt", len(E))
