#!/usr/bin/env python3
"""speicher_wache.py NAME LOG - waehrend Job rcpark-NAME laeuft alle 10 s RAM+Swap je Prozess der Job-Gruppe messen (Nutzer 01.12.2026: Speicher-Bomben automatisch finden).
Verwandt: tools/speicher_bomben.py (OOM-Parser, statischer Scan), tools/gpu_wache.sh (gleiche Bauart: Wache je Job), tools/auslastung_messen.py; Vorlaeufer: tools/gpu_wache.sh.
Lehre: Kurzketten 1201m-q starben, weil EIN Prozess 8,4 GB RAM + 15,2 GB Swap brauchte (Rechner 15 GB); niemand sah es vor dem OOM-Kill.
  - Ein Prozess > 90 % des physischen RAMs (RAM+Swap) ODER freier Swap < 10 %: WARNUNG ins Job-Log + speicher_warnungen.log + Befund (befund_status.py, 1x je Job).
  - Am Ende: eine Zeile je Job nach speicher_spitzen.jsonl (Spitze je Prozessname) - so wird jeder Lauf zur Messung. Gestartet von tools/job_start.sh (RCPARK_OHNE_SPEICHERWACHE=1 aus).
Aufruf-Hilfsfunktionen sind testbar: prozess_gesamt_kb(statustext), pruefen(prozesse, ram_kb, swap_frei_kb, swap_gesamt_kb)."""
import os, sys, re, json, time, subprocess, datetime as dt

DATEN = "/media/oem/scan/rc-park_daten"
HIER = os.path.dirname(os.path.abspath(__file__))


def prozess_gesamt_kb(status):
    """(name, rss_kb + swap_kb) aus dem Text von /proc/<pid>/status."""
    n = re.search(r"^Name:\s*(.+)$", status, re.M); r = re.search(r"^VmRSS:\s*(\d+)", status, re.M); s = re.search(r"^VmSwap:\s*(\d+)", status, re.M)
    return (n.group(1).strip() if n else "?", (int(r.group(1)) if r else 0) + (int(s.group(1)) if s else 0))


def pruefen(prozesse, ram_kb, swap_frei_kb, swap_gesamt_kb):
    """prozesse: {pid: (name, gesamt_kb)} -> Liste Warntexte (leer = ok)."""
    w = []
    if prozesse:
        pid, (name, g) = max(prozesse.items(), key=lambda kv: kv[1][1])
        if g > 0.9 * ram_kb: w.append("SPEICHER-BOMBE: Prozess %s (pid %s) belegt %.1f GB (RAM+Swap) bei %.1f GB physischem RAM" % (name, pid, g / 1048576, ram_kb / 1048576))
    if swap_gesamt_kb and swap_frei_kb < 0.1 * swap_gesamt_kb: w.append("SPEICHERDRUCK: freier Swap %.1f von %.1f GB" % (swap_frei_kb / 1048576, swap_gesamt_kb / 1048576))
    return w


def meminfo():
    d = {}
    for z in open("/proc/meminfo"):
        k, v = z.split(":", 1); d[k] = int(v.split()[0])
    return d


def main(name, log):
    u = "rcpark-" + name; sleep = 10
    time.sleep(15)
    cg = subprocess.run(["systemctl", "--user", "show", "-p", "ControlGroup", "--value", u], capture_output=True, text=True).stdout.strip()
    pfad = "/sys/fs/cgroup" + cg + "/cgroup.procs"
    if not cg or not os.path.exists(pfad): return 0
    spitze = {}; gemeldet = False; m = meminfo(); ram = m["MemTotal"]; t0 = time.time()
    while subprocess.run(["systemctl", "--user", "is-active", "--quiet", u]).returncode == 0:
        try: pids = [int(x) for x in open(pfad).read().split()]
        except OSError: break
        proz = {}
        for p in pids:
            try: proz[p] = prozess_gesamt_kb(open("/proc/%d/status" % p).read())
            except OSError: pass
        for p, (n, g) in proz.items(): spitze[n] = max(spitze.get(n, 0), g)
        m = meminfo(); w = pruefen(proz, ram, m.get("SwapFree", 0), m.get("SwapTotal", 0))
        if w and not gemeldet:
            gemeldet = True; msg = "%s WARNUNG SPEICHER-WACHE: %s: %s - Ursache im Code suchen (RCPARK_RAMPROFIL=1, tools/speicher_bomben.py statisch)" % (dt.datetime.now().strftime("%FT%T"), u, "; ".join(w))
            for f in (log, DATEN + "/speicher_warnungen.log"):
                try: open(f, "a").write(msg + "\n")
                except OSError: pass
            try: subprocess.run([sys.executable, "-I", os.path.join(HIER, "befund_status.py"), "neu", "--quelle", "kette", "--objekt", "system", "--id", "SPW" + re.sub(r"\W", "", name)[:40],
                                 "--text", "SPEICHER " + msg[20:420]], capture_output=True, timeout=60)
            except Exception: pass
        time.sleep(sleep)
    if spitze:
        top = sorted(spitze.items(), key=lambda kv: -kv[1])[:5]
        try: open(DATEN + "/speicher_spitzen.jsonl", "a").write(json.dumps(dict(zeit=dt.datetime.now().isoformat(timespec="seconds"), job=name, dauer_s=int(time.time() - t0), ram_gb=round(ram / 1048576, 1),
                                                                                   spitze_gb={k: round(v / 1048576, 2) for k, v in top}, gewarnt=gemeldet)) + "\n")
        except OSError: pass
        try: open(log, "a").write("SPEICHER-SPITZE %s: %s\n" % (u, ", ".join("%s %.1f GB" % (k, v / 1048576) for k, v in top)))
        except OSError: pass
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]) if len(sys.argv) > 2 else 2)
