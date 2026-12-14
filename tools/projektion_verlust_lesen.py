#!/usr/bin/env python3
"""projektion_verlust_lesen.py <ordner> [--schwelle 0.05] [--json] - liest alle *_projektion_verlust_<stufe>.json unter <ordner> (rekursiv) und fasst je Stufe zusammen.

Verwandt: tools/projektion_verlust.py (Schreiber), tools/relief_einsatz.py, tools/fassaden_kette.py, Doku/projekt/pipeline/projektion_verlust_1214/README.md
Ausgabe je Stufe: Zahl Waende, Meter-Verlust Median/Max (verlust_m), mittlerer Klemmanteil; danach Warnliste (verlust_m > Schwelle, Standard 0,05 m) je Wand.
Nur Warnliste, KEIN Tor (Schwelle nur Anzeige). rc 0 immer, rc 2 = keine Dateien gefunden.
"""
import os, sys, json, glob, argparse, statistics

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("ordner"); ap.add_argument("--schwelle", type=float, default=0.05); ap.add_argument("--json", action="store_true"); a = ap.parse_args()
    fs = sorted(glob.glob(os.path.join(a.ordner, "**", "*_projektion_verlust_*.json"), recursive=True))
    if not fs: print(f"keine Protokolle unter {a.ordner}"); return 2
    je = {}
    for f in fs:
        try: d = json.load(open(f))
        except (OSError, ValueError) as e: print(f"UNLESBAR {f}: {e}"); continue
        d["_datei"] = f; je.setdefault(d.get("stufe", "?"), []).append(d)
    out = {}
    for st, L in sorted(je.items()):
        v = [float(x.get("verlust_m", 0)) for x in L]; k = [float(x.get("klemm_anteil", 0)) for x in L]
        warn = [(x.get("wand"), x["verlust_m"]) for x in L if float(x.get("verlust_m", 0)) > a.schwelle]
        out[st] = dict(waende=len(L), verlust_median_m=round(statistics.median(v), 4), verlust_max_m=round(max(v), 4), klemm_anteil_mittel=round(sum(k) / len(k), 4), warnliste=warn)
    if a.json: print(json.dumps(out, indent=1)); return 0
    for st, o in out.items():
        print(f"{st}: {o['waende']} Waende, Verlust Median {o['verlust_median_m']:.3f} m, Max {o['verlust_max_m']:.3f} m, Klemmanteil Mittel {o['klemm_anteil_mittel']:.3f}")
        for w, x in sorted(o["warnliste"], key=lambda t: -t[1]): print(f"  WARN {st} wand={w} verlust_m={x:.3f} > {a.schwelle}")
    return 0

if __name__ == "__main__": sys.exit(main())
