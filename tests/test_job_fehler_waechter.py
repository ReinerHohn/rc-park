#!/usr/bin/env python3
"""Test .claude/hooks/job_fehler_waechter.py (01.12.2026): Jobs duerfen nie still sterben. 5 Faelle, rc 0 = gruen."""
import os, sys, tempfile, subprocess, time, shutil
H = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".claude", "hooks", "job_fehler_waechter.py")
FEHLER = []
def lauf(env, modus="post"):
    e = dict(os.environ, **env); return subprocess.run([sys.executable, "-I", H, modus], env=e, capture_output=True, text=True)
def pruef(ok, t):
    print(("ok   " if ok else "FEHLT"), t); (not ok) and FEHLER.append(t)
d = tempfile.mkdtemp(prefix="jfw_")
try:
    L = os.path.join(d, "logs"); os.makedirs(L)
    env = dict(RCPARK_JFW_LOGS=L, RCPARK_JFW_FEHLERLOG=os.path.join(d, "fehler.log"), RCPARK_JFW_STATE=os.path.join(d, "g.json"), RCPARK_JFW_AKTIV=os.path.join(d, "aktiv.txt"))
    open(env["RCPARK_JFW_AKTIV"], "w").write("")
    r = lauf(env); pruef(r.returncode == 0, "1 leer: kein Alarm")
    open(env["RCPARK_JFW_FEHLERLOG"], "w").write(time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - 600)) + " kette-x rc=1 log=/x | TypeError\n")
    r = lauf(env); pruef(r.returncode == 2 and "FEHLER BEENDET" in r.stderr, "2 Eintrag in job_fehler.log: Alarm (Exit 2)")
    r = lauf(env); pruef(r.returncode == 0, "3 dasselbe Ereignis nur EINMAL gemeldet")
    open(env["RCPARK_JFW_FEHLERLOG"], "a").write("2026-11-15T10:08:24 alt rc=7 log=/x | Altlast\n")
    r = lauf(env); pruef(r.returncode == 0, "3b Altlast (> 6 h) loest keinen Alarm aus")
    p = os.path.join(L, "kette-t.log"); open(p, "w").write("Stufe bauen ...\n"); t = time.time() - 600; os.utime(p, (t, t))
    r = lauf(env); pruef(r.returncode == 2 and "STILL GESTORBEN" in r.stderr, "4 Log ohne JOB_ENDE, Einheit tot, 10 min still: Alarm")
    p2 = os.path.join(L, "kette-l.log"); open(p2, "w").write("Traceback (most recent call last)\n  x\n"); open(env["RCPARK_JFW_AKTIV"], "w").write("rcpark-kette-l.service\n")
    r = lauf(env); pruef(r.returncode == 2 and "ABGESTUERZT" in r.stderr, "5 laufende Kette mit Traceback im Log: Alarm")
    open(os.path.join(L, "kurzkette-ok.log"), "w").write("KURZKETTE GRUEN\nJOB_ENDE rc=0\n")
    r = lauf(env); pruef(r.returncode == 0, "6 sauber beendeter Job: kein Alarm")
finally:
    shutil.rmtree(d, ignore_errors=True)
print("test_job_fehler_waechter:", len(FEHLER), "Fehler"); sys.exit(1 if FEHLER else 0)
