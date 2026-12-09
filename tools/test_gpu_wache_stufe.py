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
ok('[ "$stufe" = "$stufe_alt" ] || schlecht=0' in s, "gpu_wache.sh setzt den Zaehler bei Stufenwechsel zurueck")
ok(re.search(r"stufe=\$stufe( werkzeug=\S+)? rechnet auf", s) is not None, "Meldung enthaelt stufe=<name> (Stop-Hook liest es; seit edfd2f495 auch werkzeug=<name>)")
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
ok("gpu_wache_stufe.py\" --werkzeug" in s, "gpu_wache.sh holt das Werkzeug ueber gpu_wache_stufe.py --werkzeug")
print("TEST GPU-WACHE-STUFE:", "OK" if F == 0 else f"{F} FEHLER"); sys.exit(1 if F else 0)
