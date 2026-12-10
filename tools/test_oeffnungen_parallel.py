#!/usr/bin/env python3
"""test_oeffnungen_parallel.py - B6 (10.12.2026, bauplan_oeffnungen_wandbild 82-132 s bei GPU 0 %, Profil echte Eingabe: 1010 Nelder-Mead-Ausgleiche auf Kleinstfeldern
= 67 von 127 s, sequentiell - kein GPU-Fall): oeffnungen_aus_kanten rechnet die (unabhaengigen) Waende in fork-Prozessen; Ergebnis und Ausgabe-Reihenfolge gleich.
  P1 je_wand_parallel + WAND_PROZESSE vorhanden, main nutzt es (alter Stand: fehlt -> ROT).
  P2 n = 1 / 2 / 4: Ergebnisse (verschachtelte dicts/Arrays/float) identisch und in Eingabereihenfolge, gedruckter Text je Wand vollstaendig in Reihenfolge.
  P3 Fehler in einem Kind -> Ausnahme im Hauptprozess (nie still verloren).
  P4 eine Wand / n > Wandzahl -> kein Pool noetig, gleiches Ergebnis.
Echte Gegenprobe (Doku laufzeit-gpu.md B6): ganze Stufe alt/neu auf kurz_20261210_173934, alle Ausgabedateien bytegleich.
Aufruf: /media/oem/scan/venv-seg/bin/python -W ignore -I tools/test_oeffnungen_parallel.py   rc 0 bestanden, 1 Fehler."""
import os, sys, inspect, pickle
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import oeffnungen_aus_kanten as OK

F = []
def pruef(ok, text):
    print(("ok   " if ok else "FEHLER ") + text, flush=True)
    if not ok: F.append(text)


da = hasattr(OK, "je_wand_parallel") and hasattr(OK, "WAND_PROZESSE") and "je_wand_parallel" in inspect.getsource(OK.main)
pruef(da, "P1 je_wand_parallel/WAND_PROZESSE vorhanden, main nutzt es (alter Stand: fehlt)")
if not da:
    print("ERGEBNIS: 1 FEHLER"); sys.exit(1)

def wand(e):
    import io, contextlib
    b = io.StringIO()
    with contextlib.redirect_stdout(b):
        rng = np.random.default_rng(e["seed"]); x = rng.normal(size=50); print(f"{e['id']}: Summe {x.sum()!r}"); print(f"  zweite Zeile {e['id']}")
        r = None if e.get("leer") else dict(id=e["id"], wert=float(x.mean()), liste=[float(v) for v in x[:5]], tief=dict(a=[1, 2, (3, 4)]))
    return b.getvalue(), r

W = [dict(id=f"f{i:02d}", seed=i, leer=(i == 3)) for i in range(7)]
ref = OK.je_wand_parallel(wand, W, 1)
for n in (2, 4):
    r = OK.je_wand_parallel(wand, W, n)
    pruef(r == ref and repr(r) == repr(ref), f"P2 n={n}: Ergebnisse + Texte identisch zu n=1, Reihenfolge f00..f06 ({''.join(t[0][:3] for t in r)})")

def kaputt(e):
    if e["id"] == "f02": raise ValueError("Testfehler f02")
    return wand(e)
try:
    OK.je_wand_parallel(kaputt, W, 3); pruef(False, "P3 Fehler im Kind haette eine Ausnahme sein muessen")
except ValueError as x:
    pruef("f02" in str(x), f"P3 Fehler im Kind kommt im Hauptprozess an ({x})")
pruef(repr(OK.je_wand_parallel(wand, W[:1], 4)) == repr(ref[:1]), "P4 eine Wand, n=4: gleich")
n_, t_ = OK.wand_prozesse(4); pruef(1 <= n_ <= min(4, OK.WAND_PROZESSE) and "MemAvailable" in t_, f"P5 Prozesszahl nach RAM sichtbar: {t_}")
alt_ram = OK.WAND_RAM_MB; OK.WAND_RAM_MB = 10 ** 9; n_, t_ = OK.wand_prozesse(4); OK.WAND_RAM_MB = alt_ram
pruef(n_ == 1, f"P5 zu wenig RAM -> 1 Prozess (alter Weg): {n_}")
print("ERGEBNIS:", "BESTANDEN" if not F else f"{len(F)} FEHLER")
sys.exit(1 if F else 0)
