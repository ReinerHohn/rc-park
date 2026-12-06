#!/usr/bin/env python3
"""test_vordach_pool.py - vordach_profil Prozess-Pool (05.12.2026, LZ1: 104 -> 27 s, JSON + Kontrollbild byte-gleich auf Schwabentor): Reihenfolge/Werte gleich seriell,
Fehler im Kind -> LAUTE Warnung + serieller Rest (gleiches Ergebnis), Schalter RCPARK_VORDACH_POOL=1 = kein Pool, Pool wird beendet. Synthetisch, < 5 s. rc 0 = gruen."""
import os, sys, io, contextlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import vordach_profil as V
F = []
def pruef(ok, was):
    print(("ok   " if ok else "ROT  ") + was)
    if not ok: F.append(was)
def quadrat(a): return a * a + 0.5
def kaputt(a):
    if a == 7: raise ValueError("Kind-Fehler")
    return a
os.environ["RCPARK_VORDACH_POOL"] = "3"; P = V._pool_starten(); pruef(P is not None, "Pool startet (3 Kinder)")
A = list(range(40)); pruef(V._pool_map(quadrat, A) == [quadrat(a) for a in A], "Pool-map gleich seriell, gleiche Reihenfolge")
try:
    o = io.StringIO()
    with contextlib.redirect_stdout(o): r = V._pool_map(kaputt, A)
except ValueError: r = "ValueError"
pruef(r == "ValueError" and "WARNUNG vordach_profil: Pool gescheitert" in o.getvalue() and V._POOL[0] is None, "Fehler im Kind: LAUTE Warnung, Pool beendet, serieller Rest wirft den echten Fehler (nie still)")
V._pool_beenden(); os.environ["RCPARK_VORDACH_POOL"] = "1"; pruef(V._pool_starten() is None and V._pool_map(quadrat, A) == [quadrat(a) for a in A], "RCPARK_VORDACH_POOL=1 = seriell")
print("ALLES GRUEN" if not F else f"{len(F)} ROT"); sys.exit(1 if F else 0)
