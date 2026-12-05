#!/usr/bin/env python3
"""tor89_freiraum_seeds.py - Wiederholungsmessung fuer Befund TOR89 (05.12.2026): tools/freiraum_tor.py auf DEMSELBEN STL mit verschiedenen
Proben-Seeds (die Flaechenproben werden ueber das GANZE Netz gezogen - jede Geometrieaenderung irgendwo verschiebt alle Proben, wie ein anderer Seed).
Frage: wechseln die kleinen ohne_zone-Bloecke (1-2 Bloecke, 6-9 % durchschaut) bei gleicher Geometrie ihr Urteil?
Aufruf (CPU, venv-seg): tor89_freiraum_seeds.py <objekt.json> <daten> <aus_dir> NAME=STL@SEED ...  -> <aus_dir>/<NAME>.json + Zusammenfassung stdout
"""
import sys, os, json, functools
HIER = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, HIER)
import freiraum_tor as FT

_messen = FT.messen


def main():
    op, daten, aus_dir = sys.argv[1:4]; os.makedirs(aus_dir, exist_ok=True)
    for spec in sys.argv[4:]:
        name, rest = spec.split("=", 1); stl, seed = rest.rsplit("@", 1)
        FT.messen = functools.partial(_messen, seed=int(seed))
        aus = os.path.join(aus_dir, name + ".json")
        FT.main([op, "--daten", daten, "--stl", stl, "--aus", aus, "--ohne_bilder"])
        B = json.load(open(aus))
        print(f"== {name} seed {seed}: p0 {B.get('p0')} ohne_zone {len(B.get('ohne_zone') or [])}: " +
              "; ".join(f"{e['name']} {e['durchschaut']}/{e['beobachtet']}" for e in B.get("ohne_zone") or []), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
