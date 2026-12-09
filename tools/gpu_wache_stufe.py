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


WAECHTER = ("gpu_wache", "job_start", "job_warten", "speicher", "auslastung_messen")      # Mitlaeufer, rechnen nie die Stufe
HUELLEN = ("kurzkette", "gesamtkette", "bauen_abnehmen")                                   # Ketten-/Bauhuellen: nur, wenn kein Blatt-Werkzeug da ist
SKRIPT = re.compile(r"([^/ ]+\.(?:py|sh))(?:\s|$)")


def werkzeug(procs):
    """09.12.2026 (Befund KET148: 3 Warnungen am 09.12. hiessen 'werkzeug=kurzkette.py stufe=-', die Last kam aus dach_veto_fototor bzw. dem Generator):
    procs = [(pid, ppid, cmdline)] des Jobs -> Skript, das WIRKLICH rechnet = haeufigstes Skript der BLATT-Prozesse (ohne Kind im Job); ein Blatt ohne
    eigenes Skript (multiprocessing-spawn, nackter python -c) erbt das naechste Skript seiner Vorfahren. Waechter zaehlen nie; Huellen (Kette, Bau-Skript)
    nur, wenn kein Blatt-Werkzeug laeuft (dann haeufigstes Skript aller Prozesse)."""
    from collections import Counter
    pp = {p: (q, c) for p, q, c in procs}; eltern = {q for _, q, _ in procs}

    def skript(c, aus):
        for s in SKRIPT.findall(c or ""):
            if not s.startswith(aus): return s
        return None
    z = Counter()
    for p, (q, c) in pp.items():
        if p in eltern: continue
        if any(s.startswith(WAECHTER) for s in SKRIPT.findall(c or "")): continue
        s, k, n = skript(c, WAECHTER + HUELLEN), q, 0
        while s is None and k in pp and n < 20: s = skript(pp[k][1], WAECHTER + HUELLEN); k = pp[k][0]; n += 1
        if s: z[s] += 1
    if not z: z = Counter(s for _, (q, c) in pp.items() for s in [skript(c, WAECHTER)] if s)
    return z.most_common(1)[0][0] if z else "-"


def procs_aus_cgroup(datei):
    out = []
    for p in open(datei).read().split():
        try:
            c = open(f"/proc/{p}/cmdline", "rb").read().replace(b"\0", b" ").decode(errors="replace")
            q = int(next(l.split()[1] for l in open(f"/proc/{p}/status") if l.startswith("PPid:")))
            out.append((int(p), q, c))
        except Exception: pass
    return out


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--werkzeug":                           # gpu_wache.sh: Werkzeug aus der cgroup des Jobs
        try: print(werkzeug(procs_aus_cgroup(sys.argv[2])))
        except Exception: print("-")
        sys.exit(0)
    try: txt = open(sys.argv[1], errors="replace").read()
    except Exception: txt = ""
    lt = time.localtime(); n, a = aktuelle_stufe(txt, lt.tm_hour * 3600 + lt.tm_min * 60 + lt.tm_sec)
    print(n, a)
