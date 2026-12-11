#!/usr/bin/env python3
"""test_gpu_warnung_befund.py (09.12.2026): methoden_messpruefer.d_gpu_warnung_ohne_folge - GPU-Wache-Warnung ohne Folge bzw. Befund > 24 h unbearbeitet.
Anlass: 350 Warnungen, traufe_aus_fotos.py rechnete in jeder Kurzkette auf 21 Kernen ohne GPU, Befund 05.12. 'PRIORITAET 1' blieb 4 Tage offen."""
import importlib.util, json, os, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # pfade.temp_ordner (09.12.: Temp auf der Datenplatte, test_temp_ordner)
D = os.path.dirname(os.path.abspath(__file__)); fehler = 0
def pruef(ok, t):
    global fehler; print(("ok   " if ok else "FAIL ") + t); fehler += 0 if ok else 1
sp = importlib.util.spec_from_file_location("mm", os.path.join(D, "methoden_messpruefer.py")); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
tmp = __import__("pfade").temp_ordner("test_gpu_warnung_befund_"); jetzt = time.time()
def ts(h): return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(jetzt - h * 3600))
def w(werk, k, h, alt=False): return (f"{ts(h)} WARNUNG GPU-WACHE: rcpark-x stufe=- werkzeug={werk} rechnet auf {k} CPU-Kernen ohne GPU"
                                       + ("" if alt else " (zuordnung=cpu-zeit: x)") + " - Werkzeug auf GPU umstellen\n")
log = os.path.join(tmp, "w.log")
zeilen = ([w("a.py", 21, h) for h in (1, 2, 3)] + [w("b.py", 21, 5)] + [w("c.py", 2, h) for h in (1, 2, 3)]
          + [w("kurzkette.py", 21, h) for h in (1, 2, 3)] + [w("d.py", 12, h) for h in (1, 2)] + [w("e.py", 7, h, alt=True) for h in (1, 2, 3)])
open(log, "w").write("".join(zeilen))
bf = os.path.join(tmp, "b.json")
json.dump({"befunde": [dict(id="GPU-b", status="offen", erstellt=ts(48)[:16] + "+01:00", text="b.py rechnet ohne GPU"),
                       dict(id="GPU-d", status="offen", erstellt=ts(2)[:16] + "+01:00", text="d.py rechnet ohne GPU")]}, open(bf, "w"))
r = m.d_gpu_warnung_ohne_folge(log=log, befunde_datei=bf); o = {x["ort"]: x["befund"] for x in r}
pruef("a.py" in o and "keinem Befund" in o["a.py"], "3 Warnungen, kein Befund -> Warnung ohne Folge")
pruef("b.py" in o and "ohne Abarbeitung" in o["b.py"], "Befund > 24 h offen + Warnung -> Befund ohne Abarbeitung")
pruef("c.py" not in o, "unter 4 Kernen -> nicht gemeldet")
pruef("kurzkette.py" not in o, "Huelle (kurzkette.py) -> nicht gemeldet")
pruef("e.py" not in o, "WER179: Altformat stufe=- ohne zuordnung=cpu-zeit (Momentaufnahme) -> zaehlt nicht fuer ein Werkzeug")
pruef("d.py" not in o, "frischer Befund (2 h) -> noch kein Mangel")
pruef(m.d_gpu_warnung_ohne_folge(log=os.path.join(tmp, "fehlt.log"), befunde_datei=bf) == [], "Log fehlt -> leer, kein Absturz")
print("ERGEBNIS: " + ("GRUEN" if not fehler else f"ROT ({fehler})")); sys.exit(1 if fehler else 0)
