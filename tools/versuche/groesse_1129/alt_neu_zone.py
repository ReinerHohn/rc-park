#!/usr/bin/env python3
"""alt_neu_zone.py <mess.json> <zone> - warum urteilt das alte endmodell_tor (Median-Praezision ALLER Fotos) anders als die eine Rueckprojektion (gute Fotos)?
Je Foto: praez/recall, px_je_m, Schaerfe, gut ja/nein (29.11.2026, Befund umriss_auto_2). Nur lesen."""
import sys, os, json
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import rueckprojektion as RP

T = json.load(open(sys.argv[1]))["teile"]; je = T[sys.argv[2]]
ff = [f for f, v in je.items() if not f.startswith("_") and isinstance(v, dict) and "praez" in v]
gut = set(RP.gute_fotos({f: je[f] for f in ff}))
for f in sorted(ff, key=lambda f: je[f]["praez"]):
    g = je[f].get("groesse") or {}
    print(f"{'GUT ' if f in gut else '    '}{f:48s} P {je[f]['praez']:.3f} R {je[f]['recall']:.3f} px/m {g.get('px_je_m')} schaerfe {g.get('schaerfe')} sicht {je[f].get('sicht_px')} mk {je[f].get('mk_px')}")
print("Median P alle", round(float(np.median([je[f]['praez'] for f in ff])), 3), "| gute", round(float(np.median([je[f]['praez'] for f in gut])), 3), "| n", len(ff), len(gut))
