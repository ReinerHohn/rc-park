#!/usr/bin/env python3
"""job_fehler_waechter.py - Hook: Jobs/Ketten duerfen NIE still sterben (Nutzer 01.12.2026, Kette 1201d starb 50 min unbemerkt).

Aufruf:  job_fehler_waechter.py post   (PostToolUse: nach JEDEM Werkzeugaufruf; Exit 2 + stderr = Claude sieht es sofort)
         job_fehler_waechter.py stop   (Stop: Exit 2 verhindert das Beenden, solange ein Ereignis nie gemeldet wurde)
Ereignisse (jedes wird genau EINMAL laut gemeldet, danach in gesehen.json vermerkt):
  1. neue Zeile in job_fehler.log (tools/job_start.sh schreibt sie bei rc != 0)
  2. Log kette-*/kurzkette-* der letzten 6 h OHNE 'JOB_ENDE', dessen systemd-Einheit nicht mehr aktiv ist, aelter als 2 min (Kill ohne Abschlusszeile)
  4. GPU-KONFLIKT (Nutzer 02.12., Agent KET52 belegte 7,6 GB neben der Kette -> CUDA OOM in 2 Stufen): laeuft eine Kette und belegen GPU-Prozesse ausserhalb
     einer rcpark-*-Einheit (= nicht ueber tools/job_start.sh gebucht) >= GPU_UNGEBUCHT_MIB, oder ist die Summe > GPU_SUMME_MIB bei >= 2 Prozessen
  3. Log mit 'Traceback (most recent call last)' + laufender Einheit: Kette lebt, aber eine Stufe ist abgestuerzt -> Warnung
Umgebung (nur Tests): RCPARK_JFW_LOGS, RCPARK_JFW_FEHLERLOG, RCPARK_JFW_STATE, RCPARK_JFW_AKTIV (Datei mit aktiven Einheiten, sonst systemctl)."""
import os, sys, json, time, glob, subprocess

LOGS = os.environ.get("RCPARK_JFW_LOGS", "/media/oem/rcdaten/rc-park_tmp/logs")
FEHLERLOG = os.environ.get("RCPARK_JFW_FEHLERLOG", "/media/oem/scan/rc-park_daten/job_fehler.log")
STATE = os.environ.get("RCPARK_JFW_STATE", "/media/oem/scan/rc-park_daten/job_fehler_gesehen.json")
FENSTER_S = 6 * 3600       # nur Jobs der letzten 6 h (aelter = Altlast, kein Alarm)
GPU_UNGEBUCHT_MIB = 300    # ungebuchte Prozesse zusammen darunter = Rauschen (Desktop, nvtop); Beleg: Konflikt 02.12. waren 7600 MiB
GPU_SUMME_MIB = 7000       # VRAM-Summe aller Jobs laut Projektregel (CLAUDE.md Technik: <= 7000 MiB)
RUHE_S = 120               # Log muss so lange still sein, bevor "gestorben" gilt (Abschlusszeile braucht Sekunden)


def aktive_einheiten():
    f = os.environ.get("RCPARK_JFW_AKTIV")
    if f is not None:
        return set(open(f).read().split()) if os.path.exists(f) else set()
    try:
        o = subprocess.run(["systemctl", "--user", "list-units", "rcpark-*", "--no-legend", "--plain", "--state=active,activating"],
                           capture_output=True, text=True, timeout=10).stdout
        return {z.split()[0] for z in o.splitlines() if z.split()}
    except Exception:
        return None        # unbekannt: Ereignis 2 nicht melden (kein Fehlalarm)


def gpu_prozesse():
    """-> [(pid, mib, gebucht)] der GPU-Rechenprozesse; gebucht = cgroup enthaelt rcpark- (ueber job_start.sh gestartet). Test: RCPARK_JFW_GPU = Datei 'pid mib cgroup'."""
    f = os.environ.get("RCPARK_JFW_GPU")
    if f is not None:
        out = []
        for z in (open(f).read().splitlines() if os.path.exists(f) else []):
            t = z.split(None, 2)
            if len(t) >= 2: out.append((int(t[0]), int(t[1]), "rcpark-" in (t[2] if len(t) > 2 else "")))
        return out
    try:
        o = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,used_memory", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10).stdout
    except Exception:
        return []
    out = []
    for z in o.splitlines():
        try: pid, mib = (int(x) for x in z.replace(",", " ").split()[:2])
        except ValueError: continue
        out.append((pid, mib, "rcpark-" in lies(f"/proc/{pid}/cgroup")))
    return out


def lies(pfad, ab=0):
    try:
        with open(pfad, errors="replace") as f:
            f.seek(ab); return f.read()
    except OSError:
        return ""


def ereignisse(jetzt=None):
    jetzt = jetzt or time.time(); ev = []
    if os.path.exists(FEHLERLOG):
        for z in lies(FEHLERLOG).splitlines():
            if not z.strip(): continue
            try:
                if jetzt - time.mktime(time.strptime(z[:19], "%Y-%m-%dT%H:%M:%S")) > FENSTER_S: continue   # Altlast, kein Alarm
            except ValueError:
                continue
            ev.append(("fehlerlog:" + z[:80], "JOB MIT FEHLER BEENDET: " + z[:300]))
    akt = aktive_einheiten()
    for p in glob.glob(os.path.join(LOGS, "*.log")):
        n = os.path.basename(p)[:-4]
        if not (n.startswith("kette-") or n.startswith("kurzkette-")): continue
        try: st = os.stat(p)
        except OSError: continue
        if jetzt - st.st_mtime > FENSTER_S: continue
        t = lies(p); einheit = f"rcpark-{n}.service"; lebt = akt is not None and einheit in akt
        if "JOB_ENDE" not in t and akt is not None and not lebt and jetzt - st.st_mtime > RUHE_S:
            ev.append((f"still:{n}:{int(st.st_mtime)}", f"JOB STILL GESTORBEN (kein JOB_ENDE, Einheit nicht aktiv, Log seit {int((jetzt - st.st_mtime) / 60)} min unveraendert): {p}"))
        if lebt and "Traceback (most recent call last)" in t:
            ev.append((f"traceback:{n}", f"JOB LAEUFT, ABER EINE STUFE IST ABGESTUERZT (Traceback im Log): {p}"))
    if akt and any(e.startswith("rcpark-kette-") and not e.endswith(("-gpuwache.service", "-speicherwache.service")) for e in akt):
        g = gpu_prozesse(); ungebucht = [(p, m) for p, m, b in g if not b]
        if sum(m for _, m in ungebucht) >= GPU_UNGEBUCHT_MIB or (len(g) >= 2 and sum(m for _, m, _ in g) > GPU_SUMME_MIB):
            ev.append(("gpu:" + ",".join(str(p) for p, _ in sorted(ungebucht)) + f":{len(g)}",
                       "GPU-KONFLIKT NEBEN LAUFENDER KETTE (CUDA-OOM-Gefahr, Kette hat Vorrang): ungebucht " + ", ".join(f"pid {p} {m} MiB" for p, m in ungebucht)
                       + f"; Summe {sum(m for _, m, _ in g)} MiB. Sofort den Verursacher (Agent?) stoppen lassen bzw. dem Nutzer melden; GPU nur ueber tools/job_start.sh buchen"))
    return ev


def laden():
    try: return set(json.load(open(STATE)))
    except Exception: return set()


def main(modus):
    gesehen = laden(); neu = [(k, t) for k, t in ereignisse() if k not in gesehen]
    if not neu: return 0
    try:
        os.makedirs(os.path.dirname(STATE), exist_ok=True)
        json.dump(sorted(gesehen | {k for k, _ in neu}), open(STATE, "w"))
    except OSError:
        pass
    sys.stderr.write("JOB-FEHLER-WAECHTER (nie still scheitern, Nutzer 01.12.): dem Nutzer SOFORT melden, Ursache im Log suchen, Neustart nur nach Fix:\n"
                     + "\n".join("- " + t for _, t in neu) + "\n")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "post"))
