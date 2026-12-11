#!/usr/bin/env python3
"""test_gpu_wache_befund.py - GPU-WACHE -> Befund (03.12.2026, Nutzer: "Ja, bau den Waechter ein").
1 Meldung = kein Befund; 2 Meldungen derselben Stufe = Befund GPU-<stufe> PRIORITAET 1; 3. Meldung = kein Duplikat;
stufe '-' -> Schluessel = Werkzeug-Skript; Testlaeufer (schnelltest.sh) nie; verschiedene Stufen nie zusammengezaehlt; gpu_wache.sh ruft das Werkzeug auf.
Verwandt: tools/gpu_wache_befund.py, tools/gpu_wache.sh. Vorlaeufer: keiner."""
import json, os, sys, tempfile, shutil
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
T = tempfile.mkdtemp(prefix="gwb_", dir="/media/oem/rcdaten/tmp" if os.path.isdir("/media/oem/rcdaten/tmp") else None)
os.environ["RCPARK_BEFUNDE"] = os.path.join(T, "b.json")
json.dump({"frist_h": 24, "befunde": []}, open(os.environ["RCPARK_BEFUNDE"], "w"))
import gpu_wache_befund as G, befund_status as BS
fehler = []
def pruef(b, t): print(("ok   " if b else "FEHLER ") + t); b or fehler.append(t)
def zeile(e, s, w=None, alt=False): return (f"2026-12-03T19:00:00 WARNUNG GPU-WACHE: rcpark-{e} stufe={s}" + (f" werkzeug={w}" if w else "") + " rechnet auf 7 CPU-Kernen ohne GPU"
                                            + ("" if alt else " (zuordnung=cpu-zeit: x)") + "\n")
def lauf(zeilen):
    wl = os.path.join(T, "w.log"); open(wl, "w").write("".join(zeilen)); G.main([wl]); return {b["id"]: b for b in BS.laden()["befunde"]}
try:
    B = lauf([zeile("k1", "uhr_variante")]); pruef(not B, "1 Meldung -> kein Befund")
    B = lauf([zeile("k1", "uhr_variante"), zeile("k2", "uhr_variante")])
    pruef("GPU-uhr_variante" in B and "PRIORITAET 1" in B["GPU-uhr_variante"]["text"] and B["GPU-uhr_variante"]["status"] == "offen", "2 Meldungen derselben Stufe -> GPU-uhr_variante offen, PRIORITAET 1")
    B = lauf([zeile("k1", "uhr_variante")] * 3); pruef(sum(i == "GPU-uhr_variante" for i in B) == 1 and len(B) == 1, "3. Meldung -> kein Duplikat")
    B = lauf([zeile("a", "-", "synth_3d_befund.py"), zeile("b", "-", "synth_3d_befund.py")]); pruef("GPU-synth_3d_befund.py" in B, "stufe '-' -> Schluessel Werkzeug-Skript")
    B = lauf([zeile("a", "-", "bogen_gewaende.py", alt=True), zeile("b", "-", "bogen_gewaende.py", alt=True)])
    pruef("GPU-bogen_gewaende.py" not in B, "WER179: Altformat stufe=- ohne zuordnung=cpu-zeit (Momentaufnahme) -> kein Befund auf das Werkzeug")
    B = lauf([zeile("a", "uhr_variante", alt=True), zeile("b", "uhr_variante", alt=True)]); pruef("GPU-uhr_variante" in B, "Altformat MIT Stufe zaehlt weiter")
    B = lauf([zeile("a", "-", "schnelltest.sh"), zeile("b", "-", "schnelltest.sh"), zeile("c", "-"), zeile("d", "-")])
    pruef(not any("schnelltest" in i for i in B) and len(B) == 2, "Testlaeufer und Meldungen ohne Stufe/Werkzeug -> kein Befund")
    B = lauf([zeile("a", "fassaden_kette"), zeile("b", "oeffnungen_wandbild")]); pruef("GPU-fassaden_kette" not in B and "GPU-oeffnungen_wandbild" not in B, "verschiedene Stufen nie zusammengezaehlt")
    sh = open(os.path.join(HIER, "gpu_wache.sh")).read()
    st = open(os.path.join(HIER, "gpu_wache_stufe.py")).read()
    pruef("gpu_wache_befund.py" in sh and "--minute" in sh and "werkzeug={wz}" in st, "gpu_wache.sh ruft gpu_wache_befund.py; Warnzeile (werkzeug=) kommt aus gpu_wache_stufe.py --minute")
finally:
    shutil.rmtree(T, ignore_errors=True)
print("FEHLER:", len(fehler)); sys.exit(1 if fehler else 0)
