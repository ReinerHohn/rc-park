#!/usr/bin/env python3
"""test_durchfahrt_gpu_rueckfall.py - 14.12.2026 (Befund GPU-bauplan_durchfahrt_innen, Klasse 'CPU-Stufe ohne GPU').

Rueckfall von tools/durchfahrt_innen_fotos.py auf die CPU (kein torch/CUDA, GPU belegt, Weiche 'cpu') muss LAUT sein und im Stufenlog
markiert (Zeile 'CPU-STUFE-OHNE-GPU: durchfahrt_innen_fotos (<Grund>)'), damit GPU-Wache/Lauf-Auswertung den Grund sehen statt nur '7 Kerne ohne GPU'.
Synthetisch (kein Foto, keine GPU noetig): kante_gpu.geraet_flexibel wird ersetzt. Die Meldung kommt EINMAL je Grund und Prozess.
Aufruf: tools/py tools/test_durchfahrt_gpu_rueckfall.py ; rc 0 = gruen, 1 = Fehler. Verwandt: tools/test_durchfahrt_innen_gpu.py, tools/gpu_wache.sh."""
import sys, os, io, contextlib, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import durchfahrt_innen_fotos as DI

fehler = []
def pruef(ok, text):
    print(("    ok   " if ok else "FEHLER  ") + text)
    if not ok: fehler.append(text)

def lauf(ersatz):
    """_geraet() mit ersetzter Weiche; liefert (Ergebnis, Ausgabe)."""
    import kante_gpu as KG
    alt = KG.geraet_flexibel; KG.geraet_flexibel = ersatz
    if hasattr(DI, "_RUECKFALL_GEMELDET"): DI._RUECKFALL_GEMELDET.clear()
    b = io.StringIO()
    try:
        with contextlib.redirect_stdout(b): r = DI._geraet()
    finally: KG.geraet_flexibel = alt
    return r, b.getvalue()

def boese(*a, **k): raise ImportError("kein torch (synthetisch)")

r, o = lauf(lambda *a, **k: None)
pruef(r is None, "Weiche sagt CPU -> _geraet() None")
pruef("CPU-STUFE-OHNE-GPU" in o and "durchfahrt_innen_fotos" in o, f"Weiche CPU: Marker im Stufenlog ({o.strip()[:90]!r})")

r, o = lauf(boese)
pruef(r is None, "Importfehler -> _geraet() None (CPU-Weg)")
pruef("CPU-STUFE-OHNE-GPU" in o and "ImportError" in o, f"Importfehler: Marker mit Grund ({o.strip()[:90]!r})")

r, o = lauf(lambda *a, **k: "cuda-ersatz")
pruef(r == "cuda-ersatz" and "CPU-STUFE-OHNE-GPU" not in o, "GPU frei: kein Marker")

# einmal je Grund: zweiter Aufruf schweigt, nicht doppelt zugemuellt
import kante_gpu as KG
alt = KG.geraet_flexibel; KG.geraet_flexibel = lambda *a, **k: None
try:
    if hasattr(DI, "_RUECKFALL_GEMELDET"): DI._RUECKFALL_GEMELDET.clear()
    b = io.StringIO()
    with contextlib.redirect_stdout(b): DI._geraet(); DI._geraet(); DI._geraet()
finally: KG.geraet_flexibel = alt
pruef(b.getvalue().count("CPU-STUFE-OHNE-GPU") == 1, "3 Aufrufe -> genau 1 Marker")

# Quelltext: jeder CPU-Zweig der Weiche geht ueber die Meldung
q = open(DI.__file__).read()
pruef("CPU-STUFE-OHNE-GPU" in q, "Quelltext enthaelt Marker (Klasse 'CPU-Stufe ohne GPU')")

print("FEHLER" if fehler else "ok: alle Pruefungen gruen"); sys.exit(1 if fehler else 0)
