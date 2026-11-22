#!/usr/bin/env python3
"""speicher_profil.py - Speicher- und VRAM-Profil eines laufenden systemd-Jobs (rcpark-*) LESEND mitschreiben und je Kettenstufe auswerten (22.11.2026).

Anlass (Nutzer 22.11.: "dass die sich ein bisschen einschraenken, dass es stabil nebeneinander laeuft"): die Kette bucht 11000 MiB fuer den ganzen Lauf,
gemessen war nur die Gesamtspitze (MemoryPeak 10,06 GB, Lauf 1122n). Fuer eine Buchung JE STUFE braucht es den Bedarf je Stufe.
Das Werkzeug fasst den Job NICHT an: es liest nur /sys/fs/cgroup/<unit>/memory.* und nvidia-smi.

  messen  --unit rcpark-NAME [--aus CSV] [--takt 5] [--dauer S]   Proben bis der Dienst endet (oder --dauer): Zeit, memory.current, anon, file, swap,
                                                                   PSI (Unit und System), MemAvailable, SwapFree, VRAM der Job-Prozesse, VRAM gesamt
  stufen  --csv CSV --log KETTENLOG [--json AUS]                  Proben den Stufen des Kettenlogs zuordnen ('[HH:MM:SS] stufe: ...'): Spitze je Stufe
Spalten: anon = belegter Rechenspeicher (nicht verdraengbar ausser per Auslagerung) = das, was eine Buchung decken muss; file = Seitencache (verdraengbar).
Nur Standardbibliothek. Test: tools/test_speicher_profil.py."""
import os, sys, re, time, json, csv, argparse, subprocess

CG = "/sys/fs/cgroup"


def unit_cgroup(unit):
    """cgroup-Ordner eines systemd-Benutzerdienstes ('' = nicht aktiv)."""
    try: p = subprocess.run(["systemctl", "--user", "show", "-p", "ControlGroup", "--value", unit], capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception: return ""
    return CG + p if p and os.path.isdir(CG + p) else ""


def _lies(pfad, ersatz=0):
    try: return open(pfad).read()
    except Exception: return ersatz


def stat_feld(d, feld):
    m = re.search(rf"^{feld} (\d+)$", _lies(os.path.join(d, "memory.stat"), ""), re.M)
    return int(m.group(1)) if m else 0


def psi(pfad):
    """(some avg10, full avg10) aus einer pressure-Datei."""
    t = _lies(pfad, ""); s = re.search(r"some avg10=([\d.]+)", t); f = re.search(r"full avg10=([\d.]+)", t)
    return (float(s.group(1)) if s else 0.0, float(f.group(1)) if f else 0.0)


def meminfo(feld):
    m = re.search(rf"^{feld}:\s+(\d+)", _lies("/proc/meminfo", ""), re.M)
    return int(m.group(1)) // 1024 if m else 0


def vram(pids, nvsmi="nvidia-smi"):
    """(VRAM der Prozesse in `pids` in MiB, VRAM gesamt belegt in MiB) aus nvidia-smi; ohne nvidia-smi (0, 0)."""
    try:
        a = subprocess.run([nvsmi, "--query-compute-apps=pid,used_memory", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10).stdout
        g = subprocess.run([nvsmi, "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10).stdout.split()
    except Exception: return 0, 0
    eigen = 0
    for z in a.splitlines():
        t = [x.strip() for x in z.split(",")]
        if len(t) == 2 and t[0].isdigit() and int(t[0]) in pids and t[1].isdigit(): eigen += int(t[1])
    return eigen, int(g[0]) if g and g[0].isdigit() else 0


def probe(d, nvsmi="nvidia-smi"):
    pids = {int(x) for x in _lies(os.path.join(d, "cgroup.procs"), "").split() if x.isdigit()}
    ps, pf = psi(os.path.join(d, "memory.pressure")); ss, sf = psi("/proc/pressure/memory"); ve, vg = vram(pids, nvsmi)
    mb = lambda b: int(b) // 1048576
    return dict(t=round(time.time(), 1), cur_mb=mb(_lies(os.path.join(d, "memory.current"), "0").strip() or 0), anon_mb=mb(stat_feld(d, "anon")), file_mb=mb(stat_feld(d, "file")),
                swap_mb=mb(_lies(os.path.join(d, "memory.swap.current"), "0").strip() or 0), psi_some=ps, psi_full=pf, sys_psi_some=ss, sys_psi_full=sf,
                avail_mb=meminfo("MemAvailable"), swapfrei_mb=meminfo("SwapFree"), vram_job_mb=ve, vram_ges_mb=vg, n_proz=len(pids))


SPALTEN = ["t", "cur_mb", "anon_mb", "file_mb", "swap_mb", "psi_some", "psi_full", "sys_psi_some", "sys_psi_full", "avail_mb", "swapfrei_mb", "vram_job_mb", "vram_ges_mb", "n_proz"]


def messen(unit, aus, takt=5.0, dauer=0.0, nvsmi="nvidia-smi"):
    d = unit_cgroup(unit)
    if not d: print(f"{unit}: nicht aktiv / keine cgroup", file=sys.stderr); return 2
    neu = not os.path.exists(aus); t0 = time.time(); n = 0
    with open(aus, "a", newline="") as f:
        w = csv.DictWriter(f, SPALTEN)
        if neu: w.writeheader()
        while os.path.isdir(d) and (not dauer or time.time() - t0 < dauer):
            w.writerow(probe(d, nvsmi)); f.flush(); n += 1; time.sleep(takt)
    print(f"{n} Proben -> {aus}"); return 0


def stufen_aus_log(log, datum=None):
    """[(start_epoch, name)] aus den Zeilen '[HH:MM:SS] name: befehl' des Kettenlogs. Datum = Tag der Logdatei (mtime), Mitternacht wird erkannt."""
    datum = datum or time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(log)))
    roh = [(m.group(1), m.group(2)) for m in (re.match(r"^\[(\d\d:\d\d:\d\d)\] ([\w.\-]+): ", z) for z in open(log, errors="replace")) if m]
    if not roh: return []
    t_ende = time.mktime(time.strptime(datum + " " + roh[-1][0], "%Y-%m-%d %H:%M:%S")); erg = []; tag = 0; vor = None
    for hms, name in reversed(roh):                                  # rueckwaerts: Datum gilt fuer die LETZTE Zeile, ueber Mitternacht einen Tag zurueck
        t = time.mktime(time.strptime(datum + " " + hms, "%Y-%m-%d %H:%M:%S")) - tag * 86400
        if vor is not None and t > vor: tag += 1; t -= 86400
        erg.append((t, name)); vor = t
    return list(reversed(erg))


def stufen(csvdatei, log, datum=None):
    """Spitze je Stufe: {stufe: dict(n, anon_max, cur_max, swap_max, vram_job_max, vram_ges_max, psi_max, avail_min)}; mehrfach vorkommende Stufen werden zusammengefasst."""
    P = [{k: float(v) for k, v in r.items()} for r in csv.DictReader(open(csvdatei))]
    S = stufen_aus_log(log, datum); erg = {}
    for i, (t0, name) in enumerate(S):
        t1 = S[i + 1][0] if i + 1 < len(S) else float("inf")
        q = [p for p in P if t0 <= p["t"] < t1]
        if not q: continue
        e = erg.setdefault(name, dict(n=0, anon_max=0, cur_max=0, swap_max=0, vram_job_max=0, vram_ges_max=0, psi_max=0.0, avail_min=10 ** 9, sekunden=0))
        e["n"] += len(q); e["sekunden"] += round(min(t1, q[-1]["t"]) - t0)
        for k, s in (("anon_max", "anon_mb"), ("cur_max", "cur_mb"), ("swap_max", "swap_mb"), ("vram_job_max", "vram_job_mb"), ("vram_ges_max", "vram_ges_mb")): e[k] = max(e[k], int(max(p[s] for p in q)))
        e["psi_max"] = max(e["psi_max"], max(p["psi_some"] for p in q)); e["avail_min"] = min(e["avail_min"], int(min(p["avail_mb"] for p in q)))
    return erg


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); sp = ap.add_subparsers(dest="b", required=True)
    m = sp.add_parser("messen"); m.add_argument("--unit", required=True); m.add_argument("--aus", required=True); m.add_argument("--takt", type=float, default=5.0); m.add_argument("--dauer", type=float, default=0.0)
    s = sp.add_parser("stufen"); s.add_argument("--csv", required=True); s.add_argument("--log", required=True); s.add_argument("--json"); s.add_argument("--datum")
    a = ap.parse_args(argv)
    if a.b == "messen": return messen(a.unit if a.unit.startswith("rcpark-") or a.unit.endswith(".service") else "rcpark-" + a.unit, a.aus, a.takt, a.dauer)
    erg = stufen(a.csv, a.log, a.datum)
    for n, e in sorted(erg.items(), key=lambda x: -x[1]["anon_max"]):
        print(f"{n:42s} anon {e['anon_max']:6d} MiB  cgroup {e['cur_max']:6d}  swap {e['swap_max']:5d}  VRAM job {e['vram_job_max']:5d} / ges {e['vram_ges_max']:5d}  PSI {e['psi_max']:5.1f}  {e['sekunden']:5d} s")
    if a.json: json.dump(erg, open(a.json, "w"), indent=1)
    return 0


if __name__ == "__main__": sys.exit(main())
