"""test_job_start_env.py - 07.12.2026: systemd-run erbt die Umgebung nicht; RCPARK_STUFEN_CACHE=1 kam in keinem vollen Lauf an.
Prueft (ohne Dienst zu starten): job_start.sh reicht alle RCPARK_*-Variablen per --setenv durch. ROT-Probe: alte Fassung ohne RC_ENV."""
import os, re, subprocess, sys
T = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(T, "job_start.sh")).read()
fehler = 0
def pruef(ok, text):
    global fehler
    print(("OK    " if ok else "FEHLER ") + text); fehler += (not ok)
zeile = next((z for z in src.splitlines() if z.startswith("RC_ENV=()")), None)
pruef(zeile is not None, "job_start.sh sammelt RCPARK_*-Variablen (RC_ENV)")
pruef(bool(re.search(r'systemd-run --user --unit "rcpark-\$NAME"[^\n]*"\$\{RC_ENV\[@\]\}"', src)), "Haupt-systemd-run bekommt \"${RC_ENV[@]}\"")
if zeile:
    sk = zeile + '\nprintf "%s\\n" "${RC_ENV[@]}"\n'
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "RCPARK_STUFEN_CACHE": "1", "RCPARK_JOB": "x", "ANDERE": "y"}
    out = subprocess.run(["bash", "-c", sk], env=env, capture_output=True, text=True).stdout.split()
    pruef("--setenv=RCPARK_STUFEN_CACHE=1" in out, "RCPARK_STUFEN_CACHE=1 wird durchgereicht")
    pruef(not any("RCPARK_JOB" in o or "ANDERE" in o for o in out), "RCPARK_JOB (selbst gesetzt) und Fremdvariablen nicht doppelt")
print(f"test_job_start_env: {fehler} Fehler"); sys.exit(1 if fehler else 0)
