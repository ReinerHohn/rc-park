#!/usr/bin/env python3
"""auslastung_messen.py <aus.jsonl> --eltern PID [--takt 10] [--max_h 12] - AUSLASTUNG WAEHREND DER KETTE (28.11.2026, Nutzer: "parallelisieren soll immer
mitlaufen, bei jedem Lauf pruefen, was sich noch verbessern laesst"; Kette 1127b 2,6 h bei Last ~8 von 28 Kernen, GPU 0 %).
06.12.2026 VRAM JE PROZESSBAUM: zusaetzlich vram_kette_mb (GPU-Prozesse, die Nachfahren von --eltern sind = die Kette samt Stufen), vram_fremd_mb (alle anderen) und
vram_pids [[pid, MiB, 'kette'|'fremd'], ...] aus nvidia-smi --query-compute-apps (Befund: vram_mb ist die GANZE Karte; Fremdlast blaeht den Stufenbedarf, Register
modelle/stufen_bedarf.json -> Parallelgruppen mono/tor blieben sequentiell). Alte Dateien ohne diese Felder gelten in stufen_parallel.bedarf_messen ehrlich als 'karte'.
Verwandt: tools/gpu_messen.py (VRAM je Befehl), tools/leistung_messen.py (Leistung je Stufe), tools/aufwand_log.py, tools/stufen_parallel.py (Verbraucher der Messung); tools/laufzeit_bericht.py (Auswertung je Stufe), tools/stufen_parallel.py (Parallelgruppen), tools/job_start.sh (Buchung), tools/aufwand_log.py.

Leichter Hintergrundprozess, den tools/gesamtkette.py zu Beginn eines Job-Laufs selbst startet (KEIN Cron/Zeitplan: er endet mit der Kette - Elternprozess weg,
max_h erreicht oder SIGTERM aus abschluss()). Je Takt eine JSON-Zeile: t (Epoche), kerne (belegte Kerne aus /proc/stat, 0..N), kerne_p / kerne_e (P-Kerne 0-15,
E-Kerne 16-27 - Speicher feedback-keine-ekern-bindung), gpu (Auslastung %), vram_mb, ram_frei_mb. nvidia-smi fehlt -> gpu None. Kosten je Takt: ein /proc-Lesen
+ ein nvidia-smi-Aufruf (~50 ms). Auswertung: tools/laufzeit_bericht.py --auslastung.
05.12.2026 (Auftrag bedarf-real): je Takt zusaetzlich baum(): ram_kette_mb / vram_kette_mb / kinder_n NUR der Nachfahren des Elternprozesses (ohne Fremdlast, ohne Messprozess);
Grundlage des selbstaktualisierenden Bedarfsregisters (stufen_parallel.bedarf_fortschreiben). vram_mb/ram_frei_mb (ganze Karte/Rechner) bleiben fuer Auslastung/Leerlauf.
"""
import glob, os, sys, json, time, argparse, subprocess


def cpu_zeiten():
    """{kern: (beschaeftigt, gesamt)} aus /proc/stat (Jiffies)."""
    out = {}
    for z in open("/proc/stat"):
        if z.startswith("cpu") and z[3:4].isdigit():
            f = z.split(); w = list(map(int, f[1:9])); idle = w[3] + w[4]
            out[int(f[0][3:])] = (sum(w) - idle, sum(w))
    return out


def gpu_lesen():
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10)
        u, m = r.stdout.strip().splitlines()[0].split(",")[:2]; return float(u), float(m)
    except Exception: return None, None


def gpu_apps_lesen():
    """[(pid, MiB)] aller GPU-Prozesse laut nvidia-smi (compute-apps); nicht lesbar -> None (nie raten). Keine Prozesse -> []."""
    try:
        r = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,used_memory", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10)
        if r.returncode != 0: return None
        return [(int(a.split(",")[0]), int(float(a.split(",")[1]))) for a in r.stdout.strip().splitlines() if "," in a and a.split(",")[1].strip().replace(".", "").isdigit()]
    except Exception: return None


def ppid_von(pid):
    try: return int(open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()[1])
    except Exception: return None


def vram_zuordnen(apps, eltern, ppid_fn=ppid_von):
    """GPU-Prozesse -> Kette (Nachfahre von eltern) / fremd. apps None (nvidia-smi nicht lesbar) -> alle Felder None."""
    if apps is None: return dict(vram_kette_mb=None, vram_fremd_mb=None, vram_pids=None)
    kette = fremd = 0; pids = []
    for pid, mb in apps:
        p, n = pid, 0
        while p and p > 1 and p != eltern and n < 64: p = ppid_fn(p); n += 1
        ist = p == eltern
        if ist: kette += mb
        else: fremd += mb
        pids.append([pid, mb, "kette" if ist else "fremd"])
    return dict(vram_kette_mb=kette, vram_fremd_mb=fremd, vram_pids=pids)
def _ppid_map():
    """{pid: (ppid, rss_mib)} aus /proc/<pid>/stat + statm (ein Lesen je Prozess, ~2 ms je 100 Prozesse)."""
    out = {}
    for d in glob.glob("/proc/[0-9]*"):
        try:
            st = open(d + "/stat").read(); pp = int(st[st.rindex(")") + 2:].split()[1])
            rss = int(open(d + "/statm").read().split()[1]) * os.sysconf("SC_PAGE_SIZE") // 2 ** 20
            out[int(d[6:])] = (pp, rss)
        except Exception: continue
    return out


def baum(eltern, eigene=None, gpu_apps=None):
    """BAUMMESSUNG (05.12.2026, Auftrag bedarf-real; vorher nur ganze Karte / ganzer Rechner: nvidia-smi memory.used und MemAvailable-Differenz enthielten jede Fremdlast -
    bestand_tor 7791 MiB VRAM, stufigkeit_tor 5108 MiB RAM bei CPU-Stufe -> falsche Wartezeiten 386 s, Register aufgeblaeht). Nur die Nachfahren von `eltern` (die Stufen der Kette;
    der Elternprozess selbst und `eigene` = dieser Messprozess zaehlen NICHT): ram_kette_mb = Summe PSS (15.12.2026; vorher RSS = fork-Erbe je Arbeiter doppelt, siehe _pss_mib;
    ram_messart 'pss', Rueckfall RSS je Prozess -> 'rss'), vram_kette_mb = Summe
    der Compute-Apps dieser Prozesse laut nvidia-smi (inkl. CUDA-Kontext + vom Allokator gehaltenem Zwischenspeicher = REGISTRIERTER Bedarf), kinder_n = direkte Kinder des
    Elternprozesses mit Speicher (>= 2 = zwei Stufen/Nebenprozesse gleichzeitig -> keine Stufe 'allein gesehen'). gpu_apps = {pid: MiB} (Test), sonst nvidia-smi."""
    eigene = eigene or os.getpid(); M = _ppid_map(); kinder = {}
    for pid, (pp, _) in M.items(): kinder.setdefault(pp, []).append(pid)
    nach, stack = set(), [k for k in kinder.get(eltern, []) if k != eigene]
    direkt = list(stack)
    while stack:
        p = stack.pop()
        if p in nach: continue
        nach.add(p); stack += kinder.get(p, [])
    if gpu_apps is None:
        gpu_apps = {}
        try:
            r = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,used_memory", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10)
            for z in r.stdout.strip().splitlines():
                a = z.split(","); gpu_apps[int(a[0])] = int(float(a[1]))
        except Exception: gpu_apps = None
    pss = {p: _pss_mib(p) for p in nach if p in M}
    ram = sum(M[p][1] if v is None else v for p, v in pss.items())
    art = "pss" if all(v is not None for v in pss.values()) else "rss"
    return dict(ram_kette_mb=ram, ram_messart=art, kinder_n=sum(1 for p in direkt if p in M and M[p][1] > 0),
                vram_kette_mb=None if gpu_apps is None else sum(m for p, m in gpu_apps.items() if p in nach))


def _pss_mib(pid):
    """15.12.2026 (H4, kurz_20261215_124004: bauplan_traufe_foto/-dachflaeche_foto nie vorgezogen 'Budget: RAM 15795+0 > 6800'): RSS-SUMME zaehlt Seiten, die ein
    fork-Pool (dachflaeche_aus_umriss.je_foto_parallel, 28 Arbeiter) vom Elternprozess erbt, je Arbeiter neu -> 15 795 MiB > MemTotal 15 691 MiB (physikalisch unmoeglich),
    ru_maxrss des Stufenprozesses 958 MiB. PSS (/proc/<pid>/smaps_rollup) teilt gemeinsame Seiten auf die Teilhaber auf -> Summe = echter Bedarf. None = nicht lesbar
    (dann RSS, Probe heisst ram_messart 'rss')."""
    try:
        for z in open(f"/proc/{pid}/smaps_rollup"):
            if z.startswith("Pss:"): return int(z.split()[1]) // 1024
    except Exception: return None
    return None


def ram_frei():
    try: return int([z.split()[1] for z in open("/proc/meminfo") if z.startswith("MemAvailable")][0]) // 1024
    except Exception: return None


def speicher_druck():
    """01.12.2026 (Messlauf RAM 16 -> 32 GB): kumulierte Speicher-Wartezeit (PSI some/full, Mikrosekunden), Swap belegt (MB), Seiten ein/aus (vmstat).
    Fehlt PSI (Kernel ohne), kommen None-Werte - die Auswertung tools/ram_messlauf.py meldet das, statt zu raten."""
    d = dict(psi_some_us=None, psi_full_us=None, swap_mb=None, pswpin=None, pswpout=None)
    try:
        for z in open("/proc/pressure/memory"):
            w = z.split(); d["psi_" + w[0] + "_us"] = int([x for x in w if x.startswith("total=")][0][6:])
    except Exception: pass
    try:
        m = {z.split()[0]: int(z.split()[1]) for z in open("/proc/meminfo")}; d["swap_mb"] = (m["SwapTotal:"] - m["SwapFree:"]) // 1024
        v = {z.split()[0]: int(z.split()[1]) for z in open("/proc/vmstat") if z.startswith(("pswpin", "pswpout"))}; d["pswpin"] = v.get("pswpin"); d["pswpout"] = v.get("pswpout")
    except Exception: pass
    return d


def _lies(pfad, f=int):
    try: return f(open(pfad).read().split()[0])
    except Exception: return None


def hardware_werte():
    """01.12.2026 (Messlauf Sweet Spot: Kuehlung/Leistung/RAM): Paket-Temperatur, Luefter, Paket-Leistung (RAPL-Energie, kumuliert in uJ), Takt (Mittel/Max aller Threads in MHz),
    Drosselzaehler (kumuliert: Paket und Summe Kerne), NVMe-Temperatur, GPU-Temperatur/-Leistung/-Drosselgruende, PSI cpu/io. Fehlende Quelle -> None (nie raten)."""
    d = {}
    hw = {}
    for h in glob.glob("/sys/class/hwmon/hwmon*"):
        n = _lies(h + "/name", str)
        if n: hw[n] = h
    t = _lies(hw["coretemp"] + "/temp1_input") if "coretemp" in hw else None; d["temp_paket_c"] = None if t is None else round(t / 1000, 1)
    t = _lies(hw["nvme"] + "/temp1_input") if "nvme" in hw else None; d["temp_nvme_c"] = None if t is None else round(t / 1000, 1)
    d["fan1_rpm"] = _lies(hw["hp"] + "/fan1_input") if "hp" in hw else None; d["fan2_rpm"] = _lies(hw["hp"] + "/fan2_input") if "hp" in hw else None
    d["energie_uj"] = _lies("/sys/class/powercap/intel-rapl:0/energy_uj")
    d["pl1_w"] = None if _lies("/sys/class/powercap/intel-rapl:0/constraint_0_power_limit_uw") is None else _lies("/sys/class/powercap/intel-rapl:0/constraint_0_power_limit_uw") // 1000000
    f = [x for x in (_lies(c) for c in glob.glob("/sys/devices/system/cpu/cpu[0-9]*/cpufreq/scaling_cur_freq")) if x]
    d["mhz_mittel"] = round(sum(f) / len(f) / 1000) if f else None; d["mhz_max"] = round(max(f) / 1000) if f else None
    d["drossel_paket"] = _lies("/sys/devices/system/cpu/cpu0/thermal_throttle/package_throttle_count")
    k = [x for x in (_lies(c) for c in glob.glob("/sys/devices/system/cpu/cpu[0-9]*/thermal_throttle/core_throttle_count")) if x is not None]
    d["drossel_kerne"] = sum(k) if k else None
    for n in ("cpu", "io"):
        try:
            for z in open("/proc/pressure/" + n):
                w = z.split(); d[f"psi_{n}_{w[0]}_us"] = int([x for x in w if x.startswith("total=")][0][6:])
        except Exception: pass
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=temperature.gpu,power.draw,clocks_throttle_reasons.active", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10)
        a = [x.strip() for x in r.stdout.strip().splitlines()[0].split(",")]; d["gpu_temp_c"] = float(a[0]); d["gpu_w"] = float(a[1]); d["gpu_drossel"] = a[2]
    except Exception: pass
    return d


def lebt(pid):
    try: os.kill(pid, 0); return True
    except ProcessLookupError: return False
    except PermissionError: return True


def probe(alt, neu, p_kerne=16):
    """Belegte Kerne zwischen zwei cpu_zeiten-Staenden (gesamt, P, E)."""
    k = kp = ke = 0.0
    for c, (b1, g1) in neu.items():
        b0, g0 = alt.get(c, (b1, g1)); d = (b1 - b0) / (g1 - g0) if g1 > g0 else 0.0
        k += d; kp += d if c < p_kerne else 0.0; ke += d if c >= p_kerne else 0.0
    return round(k, 2), round(kp, 2), round(ke, 2)


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("aus"); ap.add_argument("--eltern", type=int, required=True)
    ap.add_argument("--takt", type=float, default=10.0); ap.add_argument("--max_h", type=float, default=12.0)
    a = ap.parse_args(argv)
    os.makedirs(os.path.dirname(os.path.abspath(a.aus)), exist_ok=True)
    try: os.nice(10)
    except OSError: pass
    t0 = time.time(); alt = cpu_zeiten()
    with open(a.aus, "a") as f:
        while lebt(a.eltern) and time.time() - t0 < a.max_h * 3600:
            time.sleep(a.takt); neu = cpu_zeiten(); k, kp, ke = probe(alt, neu); alt = neu; g, v = gpu_lesen()
            apps = gpu_apps_lesen(); zu = vram_zuordnen(apps, a.eltern); bm = baum(a.eltern, os.getpid(), None if apps is None else dict(apps))    # Baum (bedarf-real) gewinnt bei vram_kette_mb; fremd/pids kommen aus vram_zuordnen
            f.write(json.dumps(dict(t=round(time.time(), 1), kerne=k, kerne_p=kp, kerne_e=ke, gpu=g, vram_mb=v, ram_frei_mb=ram_frei(), **{**zu, **bm}, **speicher_druck(), **hardware_werte())) + "\n"); f.flush()      # 16.12.: Kurzkette beendet die Auswertungs-Messung per terminate; f.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
