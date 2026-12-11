#!/usr/bin/env python3
"""Test GPU-Wache-Stufenzuordnung (KET40, 01.12.2026): die Wache darf eine 24-s-Stufe nicht fuer die Last der Minuten davor verantwortlich machen.
Verwandt: tools/gpu_wache_stufe.py, tools/gpu_wache.sh; Vorlaeufer: keiner."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu_wache_stufe as G
F = 0
def ok(b, t):
    global F
    print(("  ok    " if b else "  FEHLER ") + t)
    if not b: F += 1
log = "[15:44:00] fassaden_kette: x\n    rc 0 (3 s) ...\n[15:46:56] bauplan_ebenen_masse: tools/ebenen_masse.py\n    rc 0 (24 s)\n"
n, a = G.aktuelle_stufe(log, 15 * 3600 + 47 * 60 + 4)
ok((n, a) == ("bauplan_ebenen_masse", 8), "KET40-Fall: Meldung 15:47:04 -> Stufe bauplan_ebenen_masse, erst 8 s alt (nicht verantwortlich fuer 2 min Last)")
n, a = G.aktuelle_stufe(log, 15 * 3600 + 49 * 60)
ok(n == "bauplan_ebenen_masse" and a == 124, "gleiche Stufe nach 124 s: Alter waechst")
ok(G.aktuelle_stufe("", 100) == ("-", 0), "kein Kettenlog -> '-' (Wache verhaelt sich wie vorher)")
n, a = G.aktuelle_stufe("[23:59:50] a_stufe: x\n", 5)
ok(a == 15, "Mitternachtswechsel: Alter 15 s")
s = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "gpu_wache.sh")).read()
ok(re.match(r"(\S+) WARNUNG GPU-WACHE: rcpark-(kette-\S+?)(?:\s+stufe=(\S+))?\s+rechnet", "2026-12-01T15:47:04 WARNUNG GPU-WACHE: rcpark-kette-x stufe=bauen rechnet auf 8").group(3) == "bauen", "Hook-Muster liest die neue Meldung")
# 09.12.2026 KET148: Werkzeug = was rechnet (Blatt-Prozesse), nicht die Huelle kurzkette.py
PY = "/media/oem/scan/venv-seg/bin/python -u -W ignore -I"
kopf = [(1, 0, "/bin/bash -c trap : TERM; /x/tools/job_start.sh"), (2, 1, f"{PY} tools/kurzkette.py schwabentor-1122"), (3, 1, "/bin/bash tools/gpu_wache.sh kurz x.log"), (4, 2, "python3 -I tools/auslastung_messen.py a.jsonl --eltern 2")]
bau = kopf + [(10, 2, "bash tools/bauen_abnehmen.sh schwabentor-1122"), (11, 10, f"{PY} modelle/schwabentor-1122_gen.py --bauen")] + [(20 + i, 11, f"{PY} modelle/schwabentor-1122_gen.py --bauen") for i in range(4)]
ok(G.werkzeug(bau) == "schwabentor-1122_gen.py", f"KET148 int1209f (bauen): Werkzeug = Generator, nicht kurzkette.py ({G.werkzeug(bau)})")
dv = kopf + [(10, 2, f"{PY} tools/dach_veto_fototor.py modelle/schwabentor-1122/objekt.json")] + [(30 + i, 10, f"{PY} tools/dach_veto_fototor.py modelle/schwabentor-1122/objekt.json") for i in range(20)]
ok(G.werkzeug(dv) == "dach_veto_fototor.py", f"int1209b (fork-Pool 20 Kinder): dach_veto_fototor.py ({G.werkzeug(dv)})")
sp = kopf + [(10, 2, f"{PY} tools/konvergenz_wolke.py o.json --aus x")] + [(40 + i, 10, "/media/oem/scan/venv-seg/bin/python -c from multiprocessing.spawn import spawn_main; spawn_main(tracker_fd=5) --multiprocessing-fork") for i in range(3)]
ok(G.werkzeug(sp) == "konvergenz_wolke.py", f"spawn-Kinder ohne Skript erben das Skript des Vorfahren ({G.werkzeug(sp)})")
ok(G.werkzeug(kopf) == "kurzkette.py", f"Gegenprobe: nur die Kette selbst rechnet -> kurzkette.py ({G.werkzeug(kopf)})")
ok(G.werkzeug([]) == "-", "keine Prozesse -> '-'")

# 11.12.2026 WER179: Zuordnung nach CPU-ZEIT im Messfenster, nicht nach dem Skript zum Meldezeitpunkt.
# Synthetik: Stufe A (durchfahrt_innen_fotos.py, 6 Kerne) 02:42:31-02:43:59, Skript B (bogen_gewaende.py, 1 Kern) startet 02:44:00, Meldung 02:44:15.
import collections
HZ = 100
def t_s(h, m, sek): return h * 3600 + m * 60 + sek
STUFENLOG = (f"[02:41:42] bauplan_portal_profil: {PY} tools/portal_profil.py x\n    rc 0 (31 s)\n"
             f"[02:42:31] bauplan_durchfahrt_innen: {PY} tools/durchfahrt_innen_fotos.py /x/repo/mo\n    rc 0 (88 s)\n"
             f"[02:44:00] bauplan_bogen_gewaende: {PY} tools/bogen_gewaende.py /x/oeffnungen_auto.json\n")
def probe(t):
    """Prozesse des Jobs zur Zeit t (Sekunden seit Mitternacht): {pid: (ppid, cmdline, ticks, start)}."""
    p = {1: (0, "/bin/bash -c trap : TERM; tools/job_start.sh", 0, 0), 2: (1, f"{PY} tools/kurzkette.py schwabentor-1122", int(0.02 * HZ * t), 1),
         3: (2, f"{PY} tools/gesamtkette.py modelle/schwabentor-1122/objekt.json", int(0.03 * HZ * t), 2)}
    a0, a1, b0 = t_s(2, 42, 31), t_s(2, 43, 59), t_s(2, 44, 0)
    if a0 <= t <= a1: p[50] = (3, f"{PY} tools/durchfahrt_innen_fotos.py /x/repo/mo", int(6 * HZ * (t - a0)), a0)
    if t >= b0: p[60] = (3, f"{PY} tools/bogen_gewaende.py /x/oeffnungen_auto.json", int(1 * HZ * (t - b0)), b0)
    return p
def fenster(t0): return [(t, probe(t)) for t in range(t0, t0 + 61, 5)]
f1, f2 = fenster(t_s(2, 42, 15)), fenster(t_s(2, 43, 15))
ok(G.werkzeug([(p, q, c) for p, (q, c, _, _) in probe(t_s(2, 44, 15)).items()]) == "bogen_gewaende.py",
   "Altweg (Momentaufnahme 02:44:15) nennt bogen_gewaende.py - das war die Fehlzuordnung WER179")
try:
    c2 = G.cpu_je_werkzeug(f2, HZ)
    ok(c2.most_common(1)[0][0] == "durchfahrt_innen_fotos.py" and c2["durchfahrt_innen_fotos.py"] > 200 and c2["bogen_gewaende.py"] < 20,
       f"Fenster 02:43:15-02:44:15: CPU-Zeit je Werkzeug -> durchfahrt_innen_fotos.py vorn ({dict(c2)})")
    ok(G.stufe_zu("durchfahrt_innen_fotos.py", [STUFENLOG]) == "bauplan_durchfahrt_innen", "Werkzeug -> Stufe aus dem Stufenlog (Befehlszeile der Stufe)")
    ok(G.stufe_zu("gibtsnicht.py", [STUFENLOG]) == "-" and G.stufe_zu("bogen_gewaende.py", []) == "-", "unbekanntes Werkzeug / kein Stufenlog -> '-'")
    z = {}
    m1 = G.entscheiden(z, 6, False, G.cpu_je_werkzeug(f1, HZ), [STUFENLOG], fenster_s=60, jetzt="2026-12-11T02:43:15", einheit="rcpark-kurz-x")
    m2 = G.entscheiden(z, 6, False, c2, [STUFENLOG], fenster_s=60, jetzt="2026-12-11T02:44:15", einheit="rcpark-kurz-x")
    ok(m1 is None and m2 is not None, "Warnung erst nach 2 schlechten Fenstern desselben Werkzeugs")
    ok(bool(m2) and "stufe=bauplan_durchfahrt_innen werkzeug=durchfahrt_innen_fotos.py rechnet auf 6 CPU-Kernen ohne GPU" in m2 and "zuordnung=cpu-zeit" in m2,
       f"Warnung nennt Stufe A (durchfahrt_innen), nicht das gerade startende Skript B: {m2}")
    ok(re.match(r"(\S+) WARNUNG GPU-WACHE: \S+ stufe=\S+ werkzeug=(\S+) rechnet auf (\d+) CPU-Kernen ohne GPU", m2 or "") is not None,
       "Format bleibt lesbar fuer methoden_messpruefer.GPU_WARN_RE / gpu_wache_befund.MUSTER")
    ok(G.entscheiden(z, 6, False, c2, [STUFENLOG], fenster_s=60) is None, "nur EINE Warnung je Job (wie bisher)")
    z = {}
    G.entscheiden(z, 6, False, G.cpu_je_werkzeug(f1, HZ), [], fenster_s=60)
    ok(G.entscheiden(z, 6, False, collections.Counter({"bogen_gewaende.py": 300.0}), [], fenster_s=60) is None, "Werkzeugwechsel zwischen den Fenstern setzt den Zaehler zurueck")
    z = {}
    G.entscheiden(z, 6, True, c2, [], fenster_s=60)
    ok(G.entscheiden(z, 6, True, c2, [], fenster_s=60) is None, "Job auf der GPU -> keine Warnung")
    ok(G.entscheiden({"schlecht": 1, "schluessel": "durchfahrt_innen_fotos.py"}, 3, False, c2, [], fenster_s=60) is None, "<= 4 Kerne -> keine Warnung")
    p = G.probe_lesen([os.getpid()]); ok(os.getpid() in p and p[os.getpid()][2] >= 0, "probe_lesen liest /proc/<pid>/stat (utime+stime)")
    ok(isinstance(G.stufenlogs([os.getpid()], None), list), "stufenlogs() ohne Absturz")
except AttributeError as e:
    ok(False, f"CPU-Zeit-Zuordnung fehlt: {e}")
ok('--minute' in s and 'stufe_alt' not in s, "gpu_wache.sh nutzt gpu_wache_stufe.py --minute (CPU-Zeit-Zuordnung), nicht die Stufe/das Skript zum Meldezeitpunkt")
print("TEST GPU-WACHE-STUFE:", "OK" if F == 0 else f"{F} FEHLER"); sys.exit(1 if F else 0)
