#!/usr/bin/env python3
"""gpu_wache_stufe.py - welche Kettenstufe laeuft GERADE? (fuer tools/gpu_wache.sh)
Lehre 01.12.2026 (KET40): Die GPU-Wache meldete nach 2 Minuten CPU-Last ohne GPU, und der Stop-Hook ordnete die Meldung der Stufe zu, die ZUM ZEITPUNKT der
Meldung lief - das war eine 24-s-Stufe (bauplan_ebenen_masse, 0,27 % der Kette), die Last kam aus den Minuten davor. Agent-Messung: Port lohnt nicht -> Befund widerlegt.
Jetzt zaehlt die Wache nur, wenn BEIDE Messungen in DERSELBEN Stufe liegen (Stufenwechsel setzt den Zaehler zurueck) und schreibt `stufe=<name>` in die Meldung.
Aufruf: gpu_wache_stufe.py <kettenlog>  -> "<stufe> <sekunden seit Stufenbeginn>" oder "- 0" (kein Kettenlog / noch keine Stufe).
        gpu_wache_stufe.py --minute ZUSTAND.json CGROUP_ORDNER JOBLOG EINHEIT -> ein 60-s-Messfenster, Zuordnung nach CPU-Zeit je Werkzeug (11.12., WER179);
        druckt die Warnzeile (oder nichts), rc 0; rc 3 = cgroup weg (Job zu Ende).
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


# ---------------------------------------------------------------------------------------------------------------------------------------------------
# 11.12.2026 (Befund WER179): Zuordnung nach CPU-ZEIT im Messfenster statt Momentaufnahme. Belegt: alle 4 Warnungen 'werkzeug=bogen_gewaende.py'
# (10.12. 20:20, 11.12. 02:44, 06:24, 07:19) kamen aus durchfahrt_innen_fotos.py, das die zwei Messminuten lang rechnete und Sekunden vor der Meldung
# endete; die Momentaufnahme (werkzeug()) sah dann nur das gerade startende bogen_gewaende.py (~1 Kern). stufe war '-', weil das Job-Log der Kurzkette
# keine '[hh:mm:ss] stufe:'-Zeilen hat (die stehen in <lauf>/kurzkette.log, das stdout von gesamtkette.py).
# Jetzt: Probe aller Job-Prozesse alle TAKT_S Sekunden (/proc/<pid>/stat utime+stime), CPU-Sekunden je Werkzeug-Skript im Fenster; ein Werkzeug,
# das zwischen zwei Proben endet, verliert hoechstens TAKT_S Sekunden. Stufe = Stufenzeile, deren Befehl das Werkzeug nennt (Stufenlog per fd 1/2
# der Job-Prozesse gefunden). Zaehler nur, wenn beide Fenster DASSELBE Werkzeug vorn haben (Nachfolger von KET40 'dieselbe Stufe').
TAKT_S = 5          # Probe-Abstand im Fenster; Klasse B: Verlust eines endenden Werkzeugs <= TAKT_S s CPU je Prozess (Messgenauigkeit, keine Gestalt)
FENSTER_S = 60      # wie bisher gpu_wache.sh (sleep 60)


def _skript(c, aus):
    for s in SKRIPT.findall(c or ""):
        if not s.startswith(aus): return s
    return None


def schluessel_je_pid(probe):
    """probe = {pid: (ppid, cmdline, ticks, start)} -> {pid: werkzeug}. Eigenes Skript (ohne Waechter/Huellen), sonst das des naechsten Vorfahren
    (multiprocessing-spawn, python -c); sonst eigenes Huellen-/Waechter-Skript (Kette rechnet selbst); sonst '-'."""
    out = {}
    for p, v in probe.items():
        s, k, n = _skript(v[1], WAECHTER + HUELLEN), v[0], 0
        while s is None and k in probe and n < 20: s = _skript(probe[k][1], WAECHTER + HUELLEN); k = probe[k][0]; n += 1
        out[p] = s or _skript(v[1], ()) or "-"
    return out


def cpu_je_werkzeug(proben, hz=None):
    """proben = [(t, probe), ...] zeitlich geordnet -> Counter werkzeug -> CPU-Sekunden zwischen erster und letzter Probe.
    Prozess in beiden Proben (gleiche pid UND Startzeit): Differenz; neu geborener Prozess: seine ganze CPU-Zeit (er entstand im Intervall)."""
    from collections import Counter
    import os as _os
    hz = hz or _os.sysconf("SC_CLK_TCK"); z = Counter()
    for (_, alt), (_, neu) in zip(proben, proben[1:]):
        sch = schluessel_je_pid(neu)
        for p, (q, c, ticks, start) in neu.items():
            a = alt.get(p)
            d = ticks - a[2] if a and a[3] == start else ticks
            if d > 0: z[sch[p]] += d / hz
    return z


def probe_lesen(pids):
    """-> {pid: (ppid, cmdline, utime+stime in ticks, starttime)} aus /proc; verschwundene Prozesse fehlen still."""
    out = {}
    for p in pids:
        try:
            st = open(f"/proc/{p}/stat").read(); r = st[st.rfind(")") + 2:].split()
            c = open(f"/proc/{p}/cmdline", "rb").read().replace(b"\0", b" ").decode(errors="replace")
            out[int(p)] = (int(r[1]), c, int(r[11]) + int(r[12]), int(r[19]))
        except Exception: pass
    return out


STUFEN_RE = re.compile(r"^\[(\d\d):(\d\d):(\d\d)\] ([A-Za-z0-9_]+): (.*)$", re.M)


def stufe_zu(werkzeug, texte):
    """Letzte Stufenzeile '[hh:mm:ss] name: befehl' (in irgendeinem Stufenlog), deren Befehl das Werkzeug-Skript nennt -> name, sonst '-'."""
    if not werkzeug or werkzeug == "-": return "-"
    w = re.compile(r"(?:^|[/ ])" + re.escape(werkzeug) + r"(?:\s|$)"); best = None
    for txt in texte:
        for m in STUFEN_RE.finditer(txt or ""):
            if w.search(m.group(5)): best = m.group(4)
    return best or "-"


def stufenlogs(pids, joblog, max_b=2_000_000):
    """Texte der Stufenlogs: Job-Log + alle regulaeren Dateien, auf die fd 1/2 der Job-Prozesse zeigen (kurzkette.py leitet gesamtkette.py nach
    <lauf>/kurzkette.log um). Nur Dateien mit Stufenzeilen; je Datei die letzten max_b Bytes."""
    import os as _os, stat as _stat
    gesehen, texte = set(), []
    wege = ([joblog] if joblog else []) + [f"/proc/{p}/fd/{f}" for p in pids for f in (1, 2)]
    for w in wege:
        try:
            if not _stat.S_ISREG(_os.stat(w).st_mode): continue          # Pipes/Terminals nie oeffnen (Lesen staehle die Ausgabe des Jobs)
            with open(w, "rb") as fh:
                st = _os.fstat(fh.fileno())
                if not _stat.S_ISREG(st.st_mode) or (st.st_dev, st.st_ino) in gesehen: continue
                gesehen.add((st.st_dev, st.st_ino)); fh.seek(max(0, st.st_size - max_b))
                t = fh.read().decode(errors="replace")
            if STUFEN_RE.search(t): texte.append(t)
        except Exception: pass
    return texte


def entscheiden(zust, kerne, gpu, anteile, texte, fenster_s=FENSTER_S, jetzt=None, einheit="-"):
    """Ein Messfenster auswerten. zust (dict, wird fortgeschrieben): schlecht, schluessel, fenster, gemeldet. -> Warnzeile oder None.
    Schlecht = > 4 Kerne im Mittel und kein Job-Prozess auf der GPU (wie bisher). Zaehler nur, wenn das Werkzeug mit der meisten CPU-Zeit in beiden
    Fenstern dasselbe ist; die Warnung nennt das Werkzeug mit der meisten CPU-Zeit ueber BEIDE Fenster und seine Stufe."""
    from collections import Counter
    top = anteile.most_common(1)[0][0] if anteile else "-"
    if kerne > 4 and not gpu:
        if zust.get("schluessel") != top: zust["schlecht"] = 0; zust["fenster"] = []
        zust["schlecht"] = zust.get("schlecht", 0) + 1; zust.setdefault("fenster", []).append(dict(anteile))
    else:
        zust["schlecht"] = 0; zust["fenster"] = []
    zust["schluessel"] = top
    if zust["schlecht"] < 2 or zust.get("gemeldet"): return None
    summe = Counter()
    for f in zust["fenster"][-2:]: summe.update(f)
    ges = sum(summe.values()) or 1.0; dauer = fenster_s * min(2, len(zust["fenster"]))
    wz, sek = summe.most_common(1)[0]
    rest = ", ".join(f"{k} {v / dauer:.1f}" for k, v in summe.most_common(4)[1:])
    zust["gemeldet"] = True
    jetzt = jetzt or time.strftime("%Y-%m-%dT%H:%M:%S")
    return (f"{jetzt} WARNUNG GPU-WACHE: {einheit} stufe={stufe_zu(wz, texte)} werkzeug={wz} rechnet auf {kerne} CPU-Kernen ohne GPU "
            f"(zuordnung=cpu-zeit: {wz} {sek / dauer:.1f} Kerne = {100 * sek / ges:.0f} % der Prozess-CPU in {dauer} s; sonst {rest or '-'}) "
            f"- Werkzeug auf GPU umstellen (Nutzerregel), Job pruefen")


def minute(zustand_datei, cg, joblog, einheit, fenster_s=FENSTER_S, takt=TAKT_S):
    """Ein Messfenster live: cgroup cg (Ordner mit cpu.stat, cgroup.procs), Proben alle takt s -> druckt Warnzeile oder nichts. rc 0; rc 3 = cgroup weg."""
    import json, os as _os, subprocess

    def usage():
        return int(next(l.split()[1] for l in open(f"{cg}/cpu.stat") if l.startswith("usage_usec")))

    def pids(): return open(f"{cg}/cgroup.procs").read().split()
    try: zust = json.load(open(zustand_datei))
    except Exception: zust = {}
    try: u0 = usage(); t0 = time.time()
    except Exception: return 3
    proben, alle = [(t0, probe_lesen(pids()))], set()
    while time.time() - t0 < fenster_s - 0.5:
        time.sleep(min(takt, max(0.5, fenster_s - (time.time() - t0))))
        try: proben.append((time.time(), probe_lesen(pids())))
        except Exception: return 3
    try: u1 = usage()
    except Exception: return 3
    for _, p in proben: alle.update(p)
    kerne = int((u1 - u0) / 1e6 / max(1.0, time.time() - t0))
    gpu = False
    try:
        g = subprocess.run(["nvidia-smi", "--query-compute-apps=pid", "--format=csv,noheader"], capture_output=True, text=True, timeout=20).stdout.split()
        gpu = any(int(x) in alle for x in g if x.isdigit())
    except Exception: pass
    m = entscheiden(zust, kerne, gpu, cpu_je_werkzeug(proben), stufenlogs(sorted(proben[-1][1]), joblog), fenster_s=fenster_s, einheit=einheit)
    try: json.dump(zust, open(zustand_datei, "w"))
    except Exception: pass
    if m: print(m)
    return 0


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
    if len(sys.argv) > 5 and sys.argv[1] == "--minute":                             # gpu_wache.sh: ein 60-s-Fenster mit CPU-Zeit-Zuordnung (WER179)
        sys.exit(minute(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5]))
    if len(sys.argv) > 2 and sys.argv[1] == "--werkzeug":                           # gpu_wache.sh: Werkzeug aus der cgroup des Jobs
        try: print(werkzeug(procs_aus_cgroup(sys.argv[2])))
        except Exception: print("-")
        sys.exit(0)
    try: txt = open(sys.argv[1], errors="replace").read()
    except Exception: txt = ""
    lt = time.localtime(); n, a = aktuelle_stufe(txt, lt.tm_hour * 3600 + lt.tm_min * 60 + lt.tm_sec)
    print(n, a)
