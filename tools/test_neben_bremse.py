#!/usr/bin/env python3
"""Test Job-Klassen + Nebenjob-Bremse (22.11.2026): tools/neben_bremse.py, tools/neben_lauf.sh, JOB_KLASSE=neben in tools/job_start.sh.
1 Regel entscheiden() ohne cgroup (Stufen, Rueckweg erst nach 10 s frei, RAUS nur bei vollem Swap).
2 Echte Mini-Unit (300 MiB, rcpark-lastprobe-test-*): Bremse friert ein + lagert aus (memory.current faellt), taut nach 10 s frei wieder auf, Job laeuft weiter.
3 job_start.sh mit JOB_KLASSE=neben + eigener Buchungsdatei: Eigenschaften der Unit (MemoryHigh/Max/SwapMax, OOMScoreAdjust 900), Buchung in <datei>_neben,
  erzwungenes RAUS -> rc 75 + 'NEBEN_VERDRAENGT' im Log, Buchung danach weg.
Fasst nur eigene Units rcpark-lastprobe-test-* an. Aufruf: python3 -I tools/test_neben_bremse.py  (rc 0 = ok, ~40 s; braucht systemd --user, sonst SKIP)"""
import os, sys, time, subprocess, tempfile, shutil
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T); R = os.path.dirname(T)
import neben_bremse as NB
F = []
def ok(b, s):
    print(("    ok " if b else "    FEHLER ") + s, flush=True)
    if not b: F.append(s)
sh = lambda *c: subprocess.run(list(c), capture_output=True, text=True)

# 1 Regel
S = dict(eng=2000, halt=1000, frei=3500, swap_min=1500, min_high=256)
ok(NB.entscheiden(0, 5000, 9000, 0, None, 0, S) == 0, "genug frei -> FREI")
ok(NB.entscheiden(0, 1500, 9000, 0, None, 0, S) == 1 and NB.entscheiden(0, 3000, 9000, 15, None, 0, S) == 1, "MemAvailable < ENG oder Haupt-PSI > 10 bei < FREI -> ENG")
ok(NB.entscheiden(1, 800, 9000, 0, None, 0, S) == 2 and NB.entscheiden(0, 1800, 9000, 35, None, 0, S) == 2, "MemAvailable < HALT oder Haupt-PSI > 30 bei < ENG -> HALT")
ok(NB.entscheiden(0, 9000, 9000, 42, None, 0, S) == 0, "hohe Haupt-PSI bei viel freiem Speicher (Kette 22.11.: 42 % bei 10 GB frei) -> kein Eingriff")
ok(NB.entscheiden(2, 800, 1000, 0, None, 0, S) == 3 and NB.entscheiden(1, 800, 1000, 0, None, 0, S) == 2, "RAUS nur aus HALT und bei vollem Swap")
ok(NB.entscheiden(2, 4000, 9000, 0, 100, 105, S) == 2 and NB.entscheiden(2, 4000, 9000, 0, 100, 111, S) == 1, "Rueckweg erst nach 10 s frei, eine Stufe")
ok(NB.entscheiden(1, 2500, 9000, 0, None, 50, S) == 1, "zwischen ENG und FREI: Stufe halten (Hysterese)")

if sh("systemctl", "--user", "is-system-running").returncode not in (0, 1) and not sh("systemctl", "--user", "list-units", "--no-legend").stdout:
    print("SKIP: kein systemd --user"); sys.exit(1 if F else 0)
tmp = tempfile.mkdtemp(prefix="nebenbremse_", dir=os.environ.get("TMPDIR") if os.path.isdir(os.environ.get("TMPDIR", "")) else None)
PY = "/usr/bin/python3"; LAST = os.path.join(T, "versuche", "lastprobe.py")
try:
    # 2 Bremse an einer echten Mini-Unit (Messwerte gespielt)
    u = "rcpark-lastprobe-test-bremse"; sh("systemctl", "--user", "stop", u); sh("systemctl", "--user", "reset-failed", u)
    r = sh("systemd-run", "--user", "--unit", u, "--collect", "-p", "RuntimeMaxSec=120", "-p", "MemoryMax=600M", "-p", "MemoryHigh=500M", "-p", "MemorySwapMax=600M",
           PY, "-I", LAST, "--gb", "0.3", "--rampe-s", "1", "--runden", "10000000", "--pause-s", "0.05")
    ok(r.returncode == 0, "Mini-Unit gestartet " + r.stderr.strip()[:100]); time.sleep(3)
    B = NB.Bremse(u, os.path.join(tmp, "b.log"), 500, dict(S, min_high=32)); cg = B.d; ok(bool(cg), "cgroup gefunden")
    vor = B._lies_mb("memory.current"); NB.meminfo = lambda: (500, 9000); NB.haupt_cgroups = lambda e, b=None: []; NB.buchung_platz = lambda b=None: 100000
    B.schritt(); time.sleep(0.5)
    frz = "frozen 1" in open(os.path.join(cg, "cgroup.events")).read(); nach = B._lies_mb("memory.current"); sw = B._lies_mb("memory.swap.current")
    ok(B.stufe == 2 and frz, f"HALT: eingefroren (Stufe {B.stufe})")
    ok(nach < vor - 150 and sw > 100, f"HALT: ausgelagert, belegt {vor} -> {nach} MiB, Swap {sw} MiB")
    NB.meminfo = lambda: (9000, 9000); B.schritt(); ok(B.stufe == 2, "frei, aber noch keine 10 s: bleibt HALT")
    B.frei_seit = time.time() - 11; B.schritt(); time.sleep(0.5)
    ok(B.stufe == 1 and "frozen 0" in open(os.path.join(cg, "cgroup.events")).read(), "nach 10 s frei: aufgetaut (Stufe 1)")
    B.frei_seit = time.time() - 11; B.schritt()
    for _ in range(10): B.schritt()
    ok(B.stufe == 0 and B.high == 500, f"zurueck auf FREI, memory.high wieder {B.high} MiB")
    time.sleep(3); NB.buchung_platz = lambda b=None: 0; B.schritt(); B.schritt()                                  # Hauptbuchung waechst (Kette bucht je Stufe): vorab einengen, ohne Speichermangel
    ok(B.stufe == 1 and B.high <= 500 - 256, f"Hauptbuchung laesst nichts uebrig: Nebenjob VORAB eingeengt (Stufe {B.stufe}, memory.high {B.high} MiB)")
    NB.buchung_platz = lambda b=None: 100000; B.frei_seit = time.time() - 11
    for _ in range(6): B.schritt()
    ok(B.stufe == 0 and B.high == 500, f"Buchung wieder frei: memory.high zurueck auf {B.high} MiB")
    ok(sh("systemctl", "--user", "is-active", u).stdout.strip() == "active", "Mini-Unit lebt nach HALT/Auftauen weiter")
    sh("systemctl", "--user", "stop", u)

    # 3 job_start.sh JOB_KLASSE=neben, erzwungenes RAUS
    n = "lastprobe-test-js"; log = os.path.join(tmp, "js.log"); rb = os.path.join(tmp, "rb"); open(rb, "w").close()
    for x in ("", "-bremse"): sh("systemctl", "--user", "stop", f"rcpark-{n}{x}"); sh("systemctl", "--user", "reset-failed", f"rcpark-{n}{x}")
    env = dict(os.environ, JOB_RAM_BUCHUNG=rb, JOB_KLASSE="neben", JOB_RAM_MB="400", JOB_GPU_MB="0", JOB_OHNE_GPU_SPERRE="1", RCPARK_OHNE_GPU_WACHE="1",
               RCPARK_DATEN_MIN_GB="1", BREMSE_HALT_MB="1000000", BREMSE_SWAP_MIN_MB="1000000", JOB_NEBEN_SWAP_MB="1500")
    r = subprocess.run(["bash", os.path.join(T, "job_start.sh"), n, log, PY, "-I", LAST, "--gb", "0.2", "--rampe-s", "2", "--runden", "10000000", "--pause-s", "0.05"],
                       cwd=R, env=env, capture_output=True, text=True)
    ok(r.returncode == 0 and "Nebenjob: MemoryHigh 512M, MemoryMax 800M" in r.stdout, "job_start neben: " + r.stdout.strip().splitlines()[-1][:120] if r.stdout.strip() else r.stderr[-200:])
    p = sh("systemctl", "--user", "show", f"rcpark-{n}", "-p", "MemoryHigh", "-p", "MemoryMax", "-p", "MemorySwapMax", "-p", "OOMScoreAdjust", "-p", "OOMPolicy").stdout
    ok("MemoryMax=838860800" in p and "MemorySwapMax=1572864000" in p and "OOMScoreAdjust=900" in p and "OOMPolicy=continue" in p, "Unit-Eigenschaften: " + p.replace("\n", " ")[:200])
    ok(os.path.exists(rb + "_neben") and open(rb + "_neben").read().startswith(n + " 400 ") and open(rb).read() == "", "Buchung in der Neben-Datei, Hauptbuchung leer")
    t0 = time.time()
    while time.time() - t0 < 30 and "JOB_ENDE" not in (open(log).read() if os.path.exists(log) else ""): time.sleep(0.5)
    L = open(log).read() if os.path.exists(log) else ""
    ok("JOB_ENDE rc=75" in L and "NEBEN_VERDRAENGT" in L and "(RAUS)" in L, "erzwungenes RAUS -> rc 75, NEBEN_VERDRAENGT, Bremse-Zeilen im Log")
    time.sleep(1); ok(open(rb + "_neben").read().strip() == "", "Neben-Buchung nach Ende entfernt")
finally:
    for x in ("rcpark-lastprobe-test-bremse", "rcpark-lastprobe-test-js", "rcpark-lastprobe-test-js-bremse"): sh("systemctl", "--user", "stop", x)
    shutil.rmtree(tmp, ignore_errors=True)
print(("OK neben_bremse" if not F else f"FEHLER neben_bremse: {len(F)}"), flush=True); sys.exit(1 if F else 0)
