#!/usr/bin/env python3
"""zeilenzeit.py GENERATOR.py - Wandzeit je Zeile der obersten Ebene eines Generators (Hauptsitzung 30.11.2026, Profil schwabentor-1122; Quelle /media/oem/rcdaten/tmp/genprofil_1130).
Ausgabe: ZEILENZEIT gesamt + die 20 teuersten Zeilen. Aufruf ueber tools/gen_probe_ns.sh (Messkopie).
Verwandt: tools/laufzeit_bericht.py (Zeit je Kettenstufe), tools/gen_probe_ns.sh (Messkopie des Generators), tools/auslastung_messen.py."""
import sys, time, runpy, os
GEN = os.path.abspath(sys.argv[1]); t0 = time.time(); last = [None, t0]; zeiten = {}
def tr(frame, ev, arg):
    if frame.f_code.co_filename != GEN: return None
    def lokal(f, e, a):
        if e == "line" and f.f_back is None or (e == "line" and f.f_code.co_name == "<module>"):
            now = time.time()
            if last[0] is not None: zeiten[last[0]] = zeiten.get(last[0], 0) + now - last[1]
            last[0], last[1] = f.f_lineno, now
        return lokal
    return lokal
sys.settrace(tr)
try:
    sys.argv = [GEN]; runpy.run_path(GEN, run_name="__main__")
finally:
    sys.settrace(None); now = time.time()
    if last[0] is not None: zeiten[last[0]] = zeiten.get(last[0], 0) + now - last[1]
    src = open(GEN).read().split("\n"); ges = now - t0
    print(f"ZEILENZEIT gesamt {ges:.1f} s")
    for z, s in sorted(zeiten.items(), key=lambda kv: -kv[1])[:20]:
        print(f"ZEILENZEIT {s:7.1f} s  Z{z:3d}  {src[z-1].strip()[:120]}")
