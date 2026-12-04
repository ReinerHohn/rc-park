#!/usr/bin/env python3
"""EINE Endlich-Pruefung fuer Messwerte in Vergleichs-Toren (04.12.2026, Klasse NaN; Befund M4-Stufigkeit-Agent).
Warum: NaN ist bei jedem Vergleich (<, >, abs(d) > tol) False. Ein Tor, das nur 'is None' abfaengt, wertet NaN still als 'gleich'/'gruen'/'weniger' -
ein Rueckschritt verschwindet. Regel 'ungemessen = ROT': ein nicht-endlicher Messwert (None/NaN/inf/keine Zahl) ist NICHT GEMESSEN, nie gleich.
Aufruf (Bibliothek, kein CLI):
  import messwert as MW
  MW.endlich(x)      -> float oder None (None/NaN/+-inf/keine Zahl = ungemessen; Zahl-Strings werden gelesen)
  MW.art(x)          -> 'NaN' | 'inf' | '-inf' | 'None' | 'keine Zahl' | 'endlich'  (fuer die laute Zeile)
  MW.zeile(zone, w)  -> '<zone> NICHT GEMESSEN (<w>)', w z. B. 'f1 NaN'
Benutzt von: tools/rueckprojektion.py (gepaart -> bestand_tor.urteil, endmodell_tor, wahl), tools/tauschtest.py (gegenprobe), tools/bestand_tor.py (bestand_diff).
Test: tools/test_tore_nan.py. Vorbild: _zahl() in tools/stufigkeit_tor.py (M4-Zweig).
Verwandt: tools/stufigkeit_tor.py (_zahl), tools/fotokanten_tor.py (isfinite + boden_px), tools/kein_durchlass.py."""
import math


def endlich(x):
    """Messwert -> float, oder None wenn ungemessen (None/NaN/inf/kein Zahlwert). Nie still als 0 oder 'gleich' werten."""
    if x is None: return None
    try: x = float(x)
    except (TypeError, ValueError): return None
    return x if math.isfinite(x) else None


def art(x):
    """Wie ein Messwert ungemessen ist (Text fuer die rote Zeile)."""
    if x is None: return "None"
    try: f = float(x)
    except (TypeError, ValueError): return "keine Zahl"
    if math.isnan(f): return "NaN"
    if math.isinf(f): return "inf" if f > 0 else "-inf"
    return "endlich"


def zeile(zone, was):
    return f"{zone} NICHT GEMESSEN ({was})"
