#!/usr/bin/env python3
"""gpu_wache_stufe.py - welche Kettenstufe laeuft GERADE? (fuer tools/gpu_wache.sh)
Lehre 01.12.2026 (KET40): Die GPU-Wache meldete nach 2 Minuten CPU-Last ohne GPU, und der Stop-Hook ordnete die Meldung der Stufe zu, die ZUM ZEITPUNKT der
Meldung lief - das war eine 24-s-Stufe (bauplan_ebenen_masse, 0,27 % der Kette), die Last kam aus den Minuten davor. Agent-Messung: Port lohnt nicht -> Befund widerlegt.
Jetzt zaehlt die Wache nur, wenn BEIDE Messungen in DERSELBEN Stufe liegen (Stufenwechsel setzt den Zaehler zurueck) und schreibt `stufe=<name>` in die Meldung.
Aufruf: gpu_wache_stufe.py <kettenlog>  -> "<stufe> <sekunden seit Stufenbeginn>" oder "- 0" (kein Kettenlog / noch keine Stufe).
Verwandt: tools/gpu_wache.sh, tools/job_start.sh, .claude/hooks/rueckschritt_waechter.py (liest `stufe=`), tools/test_gpu_wache_stufe.py; Vorlaeufer: keiner."""
import re, sys, time


def aktuelle_stufe(text, jetzt_s):
    """text = Kettenlog; jetzt_s = Sekunden seit Mitternacht (lokal). -> (name, alter_s) der letzten '[hh:mm:ss] name:'-Zeile, sonst ('-', 0)."""
    letzte = None
    for z in text.splitlines():
        m = re.match(r"\[(\d\d):(\d\d):(\d\d)\] ([A-Za-z0-9_]+):", z)
        if m: letzte = (m.group(4), int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3)))
    if not letzte: return "-", 0
    return letzte[0], (jetzt_s - letzte[1]) % 86400


if __name__ == "__main__":
    try: txt = open(sys.argv[1], errors="replace").read()
    except Exception: txt = ""
    lt = time.localtime(); n, a = aktuelle_stufe(txt, lt.tm_hour * 3600 + lt.tm_min * 60 + lt.tm_sec)
    print(n, a)
