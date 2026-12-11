#!/usr/bin/env python3
"""gpu_wache_befund.py - aus wiederholten GPU-WACHE-Warnungen einen GPU-Befund mit hoechster Prioritaet machen (03.12.2026).

Nutzer 03.12. abends ("Ja, bau den Waechter ein"): KET37/KET38 ("Stufe rechnet auf der CPU, GPU leer") lagen 2 Tage offen, die GPU-Wache
meldete mehrfach, niemand zog den Umbau vor. Regel jetzt: meldet die GPU-Wache DENSELBEN Schluessel (Kettenstufe, sonst Werkzeug-Skript)
zum zweiten Mal, entsteht automatisch ein Befund in tools/befunde_status.json (quelle kette, ID GPU-<schluessel>, Text mit PRIORITAET 1).
Offene Befunde > 24 h machen den Schnelltest rot (befund_status --pruefen) - der Umbau kann nicht mehr liegen bleiben.

Aufruf (aus tools/gpu_wache.sh nach jeder Warnung): gpu_wache_befund.py [WARNUNGSLOG]   -> druckt "neu GPU-..." oder nichts; rc 0.
Ausnahmen: Einheiten mit 'schnelltest' im Namen (WER170) und Testlaeufer (viele kleine, unabhaengige Pruefprogramme, kein Werkzeug zum Portieren).
Verwandt: tools/gpu_wache.sh, tools/gpu_wache_stufe.py, tools/befund_status.py. Vorlaeufer: keiner.
"""
import os, re, sys
from collections import defaultdict

HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import befund_status as BS

WL = "/media/oem/scan/rc-park_daten/gpu_warnungen.log"
AUSNAHMEN = {"schnelltest.sh", "regression.py", "bauen_abnehmen.sh"}   # Testlaeufer/Pruefstand: Sammlung vieler Pruefungen, kein Port-Ziel
MUSTER = re.compile(r"WARNUNG GPU-WACHE: (\S+) stufe=(\S+)(?: werkzeug=(\S+))?")


def schluessel(einheit, stufe, werkzeug):
    """Kettenstufe, wenn bekannt; sonst das Werkzeug-Skript; sonst nichts (Einheitsnamen wechseln je Lauf -> kein verlaesslicher Schluessel)."""
    if "schnelltest" in (einheit or ""): return None   # 10.12.2026 (WER170): Schnelltest-Einheiten sind kein Port-Ziel (auch Altwarnungen im Log)
    if stufe and stufe != "-": return stufe
    if werkzeug and werkzeug != "-" and werkzeug not in AUSNAHMEN: return werkzeug
    return None


def momentaufnahme(zeile):
    """11.12.2026 (WER179): Warnung ohne Stufe und ohne 'zuordnung=cpu-zeit' = Altformat, Werkzeug war das Skript ZUM MELDEZEITPUNKT (4x bogen_gewaende.py,
    gerechnet hatte durchfahrt_innen_fotos.py). Solche Zeilen lenken keinen Befund mehr auf ein Werkzeug."""
    m = MUSTER.search(zeile)
    return bool(m) and m.group(2) == "-" and "zuordnung=cpu-zeit" not in zeile


def zaehlen(zeilen):
    z = defaultdict(list)
    for l in zeilen:
        m = MUSTER.search(l)
        if not m or momentaufnahme(l): continue
        k = schluessel(*m.groups())
        if k: z[k].append(l.strip())
    return z


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    wl = argv[0] if argv else WL
    if not os.path.exists(wl): return 0
    z = zaehlen(open(wl, errors="replace").read().splitlines())
    d = BS.laden(); da = {b["id"] for b in d["befunde"]}
    for k, L in sorted(z.items()):
        i = "GPU-" + re.sub(r"[^A-Za-z0-9_.-]", "_", k)
        if len(L) < 2 or i in da: continue
        t = (f"PRIORITAET 1 (Nutzerregel 03.12.: alles auf die GPU): '{k}' rechnet laut GPU-Wache {len(L)}x auf der CPU ohne GPU "
             f"(zuletzt: {L[-1][:160]}) - auf GPU umbauen, Abnahme gleiche Ergebnisse + Laufzeit vorher/nachher")
        rc = BS.main(["neu", "--id", i, "--quelle", "kette", "--text", t])
        if rc: print(f"FEHLER Befund {i} nicht angelegt (rc {rc})", file=sys.stderr); return rc
    return 0


if __name__ == "__main__":
    sys.exit(main())
