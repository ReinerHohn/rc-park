#!/usr/bin/env python3
"""Fotowahl fuer B reproduzieren: sichtfotos_je_ecke ohne und mit --stl (nur lesend, keine Seite). Zeigt Trichter, Pool, Lagebeleg je gewaehltem Foto.
Aufruf: tools/py Doku/projekt/pipeline/ecke_b_diagnose_1214/fotowahl_mit_ohne_stl.py"""
import sys, os, json
HIER = os.path.dirname(os.path.abspath(__file__)); WT = os.path.abspath(os.path.join(HIER, "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(WT, "tools")); sys.path.insert(0, HIER)
import ecken_klickseite as KS, diagnose as D

out = {}
for label, stl in [("ohne_stl", None), ("mit_stl", D.STL)]:
    fotos, info = KS.sichtfotos_je_ecke(D.OD + "/objekt.json", D.P6, n=5, stl=stl, protokoll=D.MP, fotos_dir=D.FD, log=lambda s: print(label, s[:700]))
    out[label] = dict(trichter=info["trichter"], gewaehlt=[(f["name"], bool(f.get("weitere")), (info["lagen"].get(f["name"]) or {}).get("ok")) for f in fotos], lage_zeile=info.get("lage_zeile"), hinweis=info["hinweis"], notfall=info["notfall"])
    print(label, json.dumps(out[label], ensure_ascii=False)[:1500])
json.dump(out, open(os.path.join(HIER, "fotowahl_mit_ohne_stl.json"), "w"), indent=1, ensure_ascii=False)
