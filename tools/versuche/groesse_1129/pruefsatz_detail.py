#!/usr/bin/env python3
"""pruefsatz_detail.py <dv> <zone> [modell ...] - Detail der einen Rueckprojektion je Modell fuer eine Zone: F1/fehlt/erfunden (gute Fotos), Groesse d_m
nach Nullniveau, Rand-Anteil, gepaart gegen v3_a (29.11.2026, Befund-Pruefsatz: warum wurde ein Befund verfehlt?). Nur lesen."""
import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import rueckprojektion as RP

D, Z = sys.argv[1], sys.argv[2]
mm = sys.argv[3:] or sorted(f[5:-5] for f in os.listdir(D) if f.startswith("mess_"))
M = {m: json.load(open(os.path.join(D, f"mess_{m}.json")))["teile"] for m in mm + ["v3_a"]}
for m in mm:
    T = M[m]; N = RP.nullniveau(T); U = RP.bauteil(T.get(Z) or {}, null=N); G = U.get("groesse") or {}
    g = RP.gepaart(M["v3_a"].get(Z) or {}, T.get(Z) or {})
    print(f"{m:8s} {Z}: F1 {U.get('f1')} fehlt {U.get('fehlt')} erfunden {U.get('erfunden')} n_gut {U.get('n_gut')} | Groesse {G.get('urteil')} d {G.get('d_m')} m "
          f"(Schwelle {G.get('schwelle_m')}, Mehrheit {G.get('mehrheit')}) unter_druckmass {U.get('unter_druckmass')} | gegen V3 {g['urteil']} d {g.get('d')} {g.get('richtung')}")
