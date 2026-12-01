#!/usr/bin/env python3
"""test_cache_namensraum.py - WAECHTER Fehlerklasse "Cache-Schreiber ausserhalb des Namensraums veraendern geteilte Ordner ohne Inhaltsaenderung"
(01.12.2026, Kurzkette-1201f VERWEIGERT 'STAND NICHT GESCHLOSSEN: 14 Aussenverweise ... fest (Fingerabdruck fehlt/geaendert)'):
ein Probelauf im Namensraum (ketten_probe_schwab, fbA 01.12. 03:03 / spurA 30.11. 23:28) rief foto_stoermaske --roh mit 0 zu rechnenden Fotos; roh_main schrieb
roh/bericht.json trotzdem neu (Inhalt gleich, nur mtime neu) in den GEMEINSAMEN Cache /media/oem/scan/rc-park_tmp/stoermaske -> Ordner-Fingerabdruck
(stand_huelle: Anzahl+Summe+neueste mtime) des eingefrorenen Teilbau-Stands geaendert -> Stand offen, Kette blockiert.
  a  pfade.schreibe_wenn_anders: gleicher Inhalt -> Datei NICHT angefasst (mtime gleich, rc False); anderer Inhalt -> geschrieben (rc True); fehlt -> angelegt.
  b  foto_stoermaske roh_main mit 0 zu rechnenden Fotos, zweimal: roh/bericht.json mtime + stand_huelle.fingerabdruck(roh) unveraendert.
  c  NAMENSRAUM: RCPARK_CACHE_WURZEL=<x> leitet jeden festen Cache-Ordner der Werkzeuge (Modulkonstante unter /media/oem/scan/rc-park_tmp) nach <x> um
     (foto_stoermaske/stoer_sicht/laterne/flaechen_mass/... im Unterprozess importiert).
  d  KLASSE statisch: kein tools/*.py (ausser test_*) hat eine Modulkonstante, die fest auf "/media/oem/scan/rc-park_tmp/..." zeigt (nur ueber pfade.cache_ordner).
  e  ketten_probelauf.sh setzt RCPARK_CACHE_WURZEL in seinen Namensraum.
CPU, ohne Daten, < 30 s. rc 0 = bestanden. Python: venv-seg (cv2/numpy fuer foto_stoermaske)."""
import sys, os, re, json, time, argparse, subprocess, tempfile, types
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(H); sys.path.insert(0, H)
F_ = 0


def pruef(ok, t):
    global F_
    print(("  ok     " if ok else "  FEHLER ") + t, flush=True); F_ += not ok


import pfade
td = pfade.temp_ordner("test_cache_ns_")

# a  Hilfsfunktion
print("a  schreibe_wenn_anders")
f = getattr(pfade, "schreibe_wenn_anders", None)
pruef(f is not None, "pfade.schreibe_wenn_anders vorhanden")
if f:
    p = os.path.join(td, "a", "x.json")
    pruef(f(p, '{"a": 1}') is True and open(p).read() == '{"a": 1}', "fehlende Datei angelegt (rc True)")
    os.utime(p, ns=(1_000_000_000_000_000_000, 1_000_000_000_000_000_000)); m0 = os.stat(p).st_mtime_ns
    pruef(f(p, '{"a": 1}') is False and os.stat(p).st_mtime_ns == m0, "gleicher Inhalt -> nicht angefasst (mtime gleich, rc False)")
    pruef(f(p, b'{"a": 1}') is False and os.stat(p).st_mtime_ns == m0, "gleicher Inhalt als bytes -> nicht angefasst")
    pruef(f(p, '{"a": 2}') is True and open(p).read() == '{"a": 2}' and os.stat(p).st_mtime_ns != m0, "anderer Inhalt -> geschrieben (rc True)")
    pruef(not [n for n in os.listdir(os.path.dirname(p)) if n != "x.json"], "keine Zwischendatei liegen geblieben")

# b  foto_stoermaske roh_main, 0 Fotos zu rechnen
print("b  foto_stoermaske --roh ohne Arbeit schreibt nichts")
try:
    import numpy as np, cv2
    import foto_stoermaske as FS, stand_huelle as SH
    ks = types.ModuleType("kantenstufe")
    ks.kameras = lambda A, bd: {"f1.jpg": dict(C=[0.0, 0.0, 10.0], f=1000.0, W=100, H=80)}
    sys.modules["kantenstufe"] = ks
    aus = os.path.join(td, "cache"); od = os.path.join(aus, "_obj_test", FS.ROH); os.makedirs(od, exist_ok=True)
    cv2.imwrite(os.path.join(od, "f1.png"), np.full((80, 100), 255, np.uint8))
    au = os.path.join(td, "ausrichtung.json"); json.dump({"kameras": {}}, open(au, "w"))
    ns = argparse.Namespace(ausrichtung=au, bilder=td, ausgabe=aus, objekt="_obj_test", neu=False, nur_liste=False, stl=None, kein_owl=True)
    import io, contextlib
    with contextlib.redirect_stdout(io.StringIO()): rc1 = FS.roh_main(ns)
    bp = os.path.join(od, "bericht.json")
    pruef(rc1 == 0 and os.path.exists(bp), f"erster Lauf rc {rc1}, bericht.json angelegt")
    os.utime(bp, ns=(1_000_000_000_000_000_000, 1_000_000_000_000_000_000)); os.utime(od, ns=(1_000_000_000_000_000_000, 1_000_000_000_000_000_000))
    m0 = os.stat(bp).st_mtime_ns; fa0 = SH.fingerabdruck(od); fz0 = SH.fingerabdruck(os.path.join(aus))
    with contextlib.redirect_stdout(io.StringIO()): rc2 = FS.roh_main(ns)
    pruef(rc2 == 0 and os.stat(bp).st_mtime_ns == m0, f"zweiter Lauf (0 zu rechnen) rc {rc2}: bericht.json mtime unveraendert ({os.stat(bp).st_mtime_ns} vs {m0})")
    pruef(SH.fingerabdruck(od) == fa0 and SH.fingerabdruck(aus) == fz0, "Ordner-Fingerabdruck (stand_huelle) von roh/ und Cache unveraendert")
except ImportError as e:
    pruef(False, f"foto_stoermaske nicht ladbar ({e}) - mit venv-seg starten")

# c  Namensraum-Umleitung
print("c  RCPARK_CACHE_WURZEL leitet feste Caches um")
X = os.path.join(td, "ns")
prog = r"""
import sys, os, json
sys.path.insert(0, sys.argv[1])
res = {}
for mod, attr in [("stoer_sicht", "CACHE"), ("foto_stoermaske", "CACHE"), ("laterne_aus_fotos", "STOER_CACHE"), ("flaechen_mass", "CACHE"),
                  ("formfamilie_pruefen", "ARBEIT_STD"), ("formfund_pruefen", "ARBEIT_STD"), ("foto_lokal", "TMP"), ("tor_verschiebung", "TMP"),
                  ("realitaet_form", "CACHE_STD"), ("foto_feinsuche", "TMP"), ("betrachter_note", "FEIN")]:
    try:
        m = __import__(mod); res[mod + "." + attr] = getattr(m, attr, None)
    except BaseException as e: res[mod + "." + attr] = "IMPORT " + type(e).__name__ + " " + str(e)[:80]
print(json.dumps(res))
"""
r = subprocess.run([sys.executable, "-W", "ignore", "-I", "-c", prog, H], capture_output=True, text=True, timeout=300,
                   env=dict(os.environ, RCPARK_CACHE_WURZEL=X, CUDA_VISIBLE_DEVICES=""))
try: res = json.loads(r.stdout.strip().splitlines()[-1])
except Exception: res = {}; pruef(False, f"Unterprozess ohne Ergebnis: {(r.stderr or '')[-300:]}")
for k, v in res.items():
    if isinstance(v, str) and v.startswith("IMPORT "): print(f"  (uebersprungen {k}: {v[:120]})"); continue
    pruef(isinstance(v, str) and v.startswith(X + os.sep), f"{k} = {v}")

# d  statisch: keine festen Cache-Konstanten mehr
print("d  keine Modulkonstante fest auf /media/oem/scan/rc-park_tmp")
pat = re.compile(r'^([A-Z][A-Z_0-9]*)\s*=\s*"/media/oem/scan/rc-park_tmp[^"]*"', re.M)
fest = []
for n in sorted(os.listdir(H)):
    if not n.endswith(".py") or n.startswith("test_"): continue
    for m in pat.finditer(open(os.path.join(H, n), errors="ignore").read()): fest.append(f"{n}:{m.group(1)}")
pruef(not fest, f"{len(fest)} feste Cache-Konstanten (nicht umleitbar): {', '.join(fest[:12])}")

# e  Probelauf setzt den Namensraum
print("e  ketten_probelauf.sh setzt RCPARK_CACHE_WURZEL")
sh = open(os.path.join(H, "ketten_probelauf.sh")).read()
pruef(re.search(r"export RCPARK_CACHE_WURZEL=\"?\$W", sh) is not None, "ketten_probelauf.sh: export RCPARK_CACHE_WURZEL=$W/...")

print(f"test_cache_namensraum: {F_} Fehler")
sys.exit(1 if F_ else 0)
