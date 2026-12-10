#!/usr/bin/env python3
"""karten_cache.py - Bildlese-Cache je Prozess fuer Stabilkarten und Stoermasken (10.12.2026, Planschritt M2 Laufzeit).

WARUM: bauplan_ebenen (Kurzkette 10.12.: 141 s auf dem kritischen Pfad) liest je Zone im Vorlauf-Sweep, im Hauptlauf-Sweep und in foto_uebereinstimmung
dieselben Stabilkarten (kanten/stabil/*.png, 1500 x 2185) und Rohmasken (stoer_sicht.roh_maske): Lauf 10.12. 1329 Kartenlesungen fuer 499 verschiedene
Karten, je Karte ~11 ms PNG-Dekodieren + ~15 ms Maske (Profil 2 Zonen: imread 16,6 von 47,6 s). Seit die Sweeps im Prozess laufen (tools/skript_im_prozess.py),
kann ein Prozess-Cache sie teilen.
WIE: lesen(pfad, flags) = cv2.imread mit LRU-Cache, Schluessel (absoluter Pfad, flags, mtime_ns, Groesse) -> eine neu geschriebene Datei wird neu gelesen.
Rueckgabe ist immer eine KOPIE (Aufrufer duerfen sie aendern, z. B. stoer_sicht.karten_maskieren setzt Kartenpixel auf 0) -> Ergebnis bitgleich zu cv2.imread.
Standard AUS (Groesse 0 = jeder Aufruf liest direkt): nur ein Aufrufer, der viele Leser im selben Prozess hat, schaltet ihn ein (groesse_mb(n)); Unterprozesse
bleiben aus. Zaehler: stand() -> dict(treffer, gelesen, mb).
Test: tools/test_karten_cache.py. Nutzer: tools/kanten_tiefe_sweep_flaeche.py, tools/stoer_sicht.py roh_maske, tools/ebenen_bauplan.py (schaltet ein).
Verwandt: tools/skript_im_prozess.py (Sweeps im Prozess), tools/stoer_sicht.py (Rohmasken je Foto auf der Platte).
Vorlaeufer: Stabilkarten-Cache in foto_uebereinstimmung (07.12., zurueckgenommen: allein nur Rauschen, Doku/projekt/betrieb/laufzeit-gpu.md)."""
import os
from collections import OrderedDict

_C = OrderedDict(); _MAX = [0]; _BYTES = [0]; _Z = dict(treffer=0, gelesen=0)


def groesse_mb(mb):
    """Obergrenze in MB setzen (0 = aus, Cache geleert)."""
    _MAX[0] = max(0, int(mb)) * 2**20
    _kuerzen()


def _kuerzen():
    while _C and (_BYTES[0] > _MAX[0] or _MAX[0] == 0):
        _, a = _C.popitem(last=False); _BYTES[0] -= a.nbytes


def lesen(pfad, flags=0):
    import cv2
    if _MAX[0] <= 0: return cv2.imread(pfad, flags)
    try: st = os.stat(pfad)
    except OSError: return cv2.imread(pfad, flags)
    k = (os.path.abspath(pfad), int(flags), st.st_mtime_ns, st.st_size)
    a = _C.get(k)
    if a is not None:
        _C.move_to_end(k); _Z["treffer"] += 1; return a.copy()
    a = cv2.imread(pfad, flags); _Z["gelesen"] += 1
    if a is None or a.nbytes > _MAX[0]: return a
    _C[k] = a; _BYTES[0] += a.nbytes; _kuerzen()
    return a.copy()


def stand():
    return dict(_Z, mb=round(_BYTES[0] / 2**20, 1), max_mb=_MAX[0] // 2**20, eintraege=len(_C))
