#!/usr/bin/env python3
"""cpu_deckel_waechter.py - merkt, wenn die CPU-Leistungsgrenze wieder runterrutscht (30.11.2026).
WARUM: Nutzer 30.11.: "Alle Kerne rechnen oft mit 100 % und der Luefter laeuft nur ab und zu" -> Firmware hatte am 28.11. 23:38 den MSR-PL2
auf 31 W gesetzt, tools/cpu_leistung_regler.sh stellte nur PL1 zurueck: 2 Tage exakt 31,0 W bei 63 C, Luefter 0 U/min. Nutzer: "Wir brauchen
einen Waechter, der merkt, wenn die CPU-Grenze wieder runterrutscht."
Unabhaengig vom Regler (prueft das ERGEBNIS, nicht die Einstellung) - laeuft als systemd-User-Dienst cpu-deckel-waechter (ohne root):
  alle INTERVALL s: Paketleistung aus energy_uj, Kernauslastung aus /proc/stat, Temperatur, PL1/PL2, Regler-Dienst.
  ALARM sofort:   PL1 oder PL2 < MIN_W, oder cpu_leistung_regler nicht aktiv.
  ALARM sofort (01.12.2026, Nutzer: "warum wird es immer wieder runtergesetzt ohne Warnung"): TAKT-DECKEL scaling_max_freq < 90 % von cpuinfo_max_freq
                   (Stresstest 01.12.: nach Hitzespitze 96 C hing der Deckel bei 2,0 GHz auf allen Kernen, kein Alarm - PL1/PL2 sahen normal aus).
  ALARM gedrosselt: >= LAST_KERNE Kerne beschaeftigt UND Paket < DECKEL_W UND Temperatur < KUEHL_C, N_MAL Messungen hintereinander
                   (= voll beschaeftigt, aber kuehl und wenig Watt -> Deckel, nicht Hitze).
  Alarm -> Zeile in WARNLOG (+ notify-send). Der UserPromptSubmit-Hook .claude/hooks/cpu_warnung_hinweis.py zeigt neue Zeilen in der naechsten
  Claude-Antwort; tools/hpwmi_pruefen.sh prueft PL2 bei jedem Sitzungsbeginn.
Verwandt: tools/cpu_leistung_regler.sh (stellt ein), tools/hpwmi_pruefen.sh, tools/gpu_wache.sh (gleiche Idee fuer die GPU), modelle/CPU_LEISTUNG.md.
  python3 -I tools/cpu_deckel_waechter.py              Dauerlauf (Dienst)
  python3 -I tools/cpu_deckel_waechter.py --einmal     eine Messung, Ausgabe + rc 1 bei Alarm
  python3 -I tools/cpu_deckel_waechter.py --installieren   User-Dienst anlegen + starten
"""
import os, sys, time, subprocess

RAPL = os.environ.get("RCPARK_RAPL", "/sys/class/powercap/intel-rapl:0")
WARNLOG = os.environ.get("RCPARK_CPU_WARNLOG", "/media/oem/scan/rc-park_daten/cpu_warnungen.log")
INTERVALL, MESS_S = 60, 10
MIN_W, DECKEL_W, KUEHL_C, LAST_KERNE, N_MAL = 50, 45, 75, 16, 3
TAKT_MIN_PROZENT = 90


def lies(p, d=0):
    try:
        return int(open(p).read().split()[0])
    except Exception:
        return d


def cpu_jiffies():
    z = open("/proc/stat").readline().split()[1:]
    v = [int(x) for x in z]
    return sum(v), v[3] + v[4]          # gesamt, idle+iowait


def temperatur():
    import glob
    for z in glob.glob("/sys/class/thermal/thermal_zone*"):
        try:
            if open(z + "/type").read().strip() == "x86_pkg_temp":
                return lies(z + "/temp") // 1000
        except Exception:
            pass
    return 0


def regler_aktiv():
    try:
        return subprocess.run(["systemctl", "is-active", "--quiet", "cpu_leistung_regler"]).returncode == 0
    except Exception:
        return True


def takt_deckel_prozent(wurzel="/sys/devices/system/cpu"):
    """-> (kleinster Anteil scaling_max/cpuinfo_max in %, zugehoeriger Deckel in MHz) ueber alle Kerne; (100, 0) wenn nicht lesbar."""
    best = (100, 0)
    try:
        for d in os.listdir(wurzel):
            if not (d.startswith("cpu") and d[3:].isdigit()): continue
            mx, hw = lies(f"{wurzel}/{d}/cpufreq/scaling_max_freq", 0), lies(f"{wurzel}/{d}/cpufreq/cpuinfo_max_freq", 0)
            if mx and hw and 100 * mx // hw < best[0]: best = (100 * mx // hw, mx // 1000)
    except Exception:
        pass
    return best


def messen(sek=MESS_S):
    # 03.12.2026: energy_uj ist seit Linux 5.10 nur fuer root lesbar; laeuft der Waechter als Nutzer, lieferte lies() 0 -> 'Paket 0 W' und
    # Fehlalarm 'voll beschaeftigt aber nur 0 W', sobald die Temperatur unter KUEHL_C fiel (02:28 bei 68 C). Unlesbar = watt None (unbekannt),
    # dann urteilt nur PL1/PL2/Takt/Regler (der 31-W-Fall 28.-30.11. war ein gesunkenes PL1 - das bleibt lesbar).
    e1, (g1, i1), t1 = lies(RAPL + "/energy_uj", None), cpu_jiffies(), time.time()
    time.sleep(sek)
    e2, (g2, i2), t2 = lies(RAPL + "/energy_uj", None), cpu_jiffies(), time.time()
    n = os.cpu_count() or 1
    kerne = n * (1 - (i2 - i1) / max(1, g2 - g1))
    return dict(watt=None if e1 is None or e2 is None else max(0, e2 - e1) / 1e6 / (t2 - t1), kerne=kerne, temp=temperatur(),
                pl1=lies(RAPL + "/constraint_0_power_limit_uw") // 10**6, pl2=lies(RAPL + "/constraint_1_power_limit_uw") // 10**6,
                regler=regler_aktiv(), takt=takt_deckel_prozent())


def urteil(m, schlecht_vorher=0):
    """-> (sofort_alarm_text oder None, ist_gedrosselt_bool)"""
    if m["pl1"] < MIN_W or m["pl2"] < MIN_W:
        return f"GRENZE GESUNKEN: PL1 {m['pl1']} W, PL2 {m['pl2']} W (< {MIN_W} W)", False
    if m.get("takt", (100, 0))[0] < TAKT_MIN_PROZENT:
        return f"TAKT-DECKEL: Kerne auf {m['takt'][1]} MHz begrenzt ({m['takt'][0]} % des Maximums) - Ursache Hitzespitze/Firmware, scaling_max_freq zuruecksetzen", False
    if not m["regler"]:
        return "cpu_leistung_regler laeuft nicht (sudo systemctl restart cpu_leistung_regler)", False
    gedr = m["watt"] is not None and m["kerne"] >= LAST_KERNE and m["watt"] < DECKEL_W and m["temp"] < KUEHL_C
    return None, gedr


def _w(m):
    return "? W (energy_uj nur root)" if m.get("watt") is None else f"{m['watt']:.0f} W"


def melden(text, m):
    z = (f"{time.strftime('%FT%T')} WARNUNG CPU-DECKEL: {text} | Paket {_w(m)}, {m['kerne']:.0f} Kerne beschaeftigt, "
         f"{m['temp']} C, PL1 {m['pl1']} W, PL2 {m['pl2']} W")
    print(z, flush=True)
    try:
        os.makedirs(os.path.dirname(WARNLOG), exist_ok=True)
        open(WARNLOG, "a").write(z + "\n")
    except Exception:
        pass
    try:
        subprocess.run(["notify-send", "-u", "critical", "CPU gedrosselt", text], timeout=5)
    except Exception:
        pass


def installieren():
    d = os.path.expanduser("~/.config/systemd/user"); os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "cpu-deckel-waechter.service"), "w").write(
        "[Unit]\nDescription=RC-Park CPU-Deckel-Waechter (meldet gesunkene Leistungsgrenze)\n\n[Service]\n"
        f"ExecStart=/usr/bin/python3 -I {os.path.abspath(__file__)}\nRestart=always\nRestartSec=30\nNice=10\n\n"
        "[Install]\nWantedBy=default.target\n")
    for c in (["daemon-reload"], ["enable", "--now", "cpu-deckel-waechter.service"]):
        subprocess.run(["systemctl", "--user"] + c, check=True)
    print("installiert: systemctl --user status cpu-deckel-waechter")


def main():
    if "--installieren" in sys.argv:
        return installieren()
    if "--einmal" in sys.argv:
        m = messen(); a, g = urteil(m)
        print(f"Paket {_w(m)}, {m['kerne']:.0f} Kerne, {m['temp']} C, PL1 {m['pl1']} W, PL2 {m['pl2']} W, Regler "
              f"{'aktiv' if m['regler'] else 'AUS'} -> {a or ('GEDROSSELT (einmalig)' if g else 'ok')}")
        return 1 if (a or g) else 0
    schlecht, gemeldet = 0, None
    while True:
        m = messen(); a, g = urteil(m)
        schlecht = schlecht + 1 if g else 0
        text = a or (f"voll beschaeftigt aber nur {m['watt']:.0f} W bei {m['temp']} C ({schlecht}x hintereinander) - Leistungsdeckel"
                     if schlecht >= N_MAL else None)
        art = text.split(":")[0][:20] if text else None
        if text and art != gemeldet:
            melden(text, m)
        if not text and gemeldet:
            melden("wieder normal", m)
        gemeldet = art
        time.sleep(max(0, INTERVALL - MESS_S))


if __name__ == "__main__":
    sys.exit(main())
