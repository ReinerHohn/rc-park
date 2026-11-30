#!/usr/bin/env python3
"""cpu_deckel_waechter.py - merkt, wenn die CPU-Leistungsgrenze wieder runterrutscht (30.11.2026).
WARUM: Nutzer 30.11.: "Alle Kerne rechnen oft mit 100 % und der Luefter laeuft nur ab und zu" -> Firmware hatte am 28.11. 23:38 den MSR-PL2
auf 31 W gesetzt, tools/cpu_leistung_regler.sh stellte nur PL1 zurueck: 2 Tage exakt 31,0 W bei 63 C, Luefter 0 U/min. Nutzer: "Wir brauchen
einen Waechter, der merkt, wenn die CPU-Grenze wieder runterrutscht."
Unabhaengig vom Regler (prueft das ERGEBNIS, nicht die Einstellung) - laeuft als systemd-User-Dienst cpu-deckel-waechter (ohne root):
  alle INTERVALL s: Paketleistung aus energy_uj, Kernauslastung aus /proc/stat, Temperatur, PL1/PL2, Regler-Dienst.
  ALARM sofort:   PL1 oder PL2 < MIN_W, oder cpu_leistung_regler nicht aktiv.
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


def messen(sek=MESS_S):
    e1, (g1, i1), t1 = lies(RAPL + "/energy_uj"), cpu_jiffies(), time.time()
    time.sleep(sek)
    e2, (g2, i2), t2 = lies(RAPL + "/energy_uj"), cpu_jiffies(), time.time()
    n = os.cpu_count() or 1
    kerne = n * (1 - (i2 - i1) / max(1, g2 - g1))
    return dict(watt=max(0, e2 - e1) / 1e6 / (t2 - t1), kerne=kerne, temp=temperatur(),
                pl1=lies(RAPL + "/constraint_0_power_limit_uw") // 10**6, pl2=lies(RAPL + "/constraint_1_power_limit_uw") // 10**6,
                regler=regler_aktiv())


def urteil(m, schlecht_vorher=0):
    """-> (sofort_alarm_text oder None, ist_gedrosselt_bool)"""
    if m["pl1"] < MIN_W or m["pl2"] < MIN_W:
        return f"GRENZE GESUNKEN: PL1 {m['pl1']} W, PL2 {m['pl2']} W (< {MIN_W} W)", False
    if not m["regler"]:
        return "cpu_leistung_regler laeuft nicht (sudo systemctl restart cpu_leistung_regler)", False
    gedr = m["kerne"] >= LAST_KERNE and m["watt"] < DECKEL_W and m["temp"] < KUEHL_C
    return None, gedr


def melden(text, m):
    z = (f"{time.strftime('%FT%T')} WARNUNG CPU-DECKEL: {text} | Paket {m['watt']:.0f} W, {m['kerne']:.0f} Kerne beschaeftigt, "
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
        print(f"Paket {m['watt']:.0f} W, {m['kerne']:.0f} Kerne, {m['temp']} C, PL1 {m['pl1']} W, PL2 {m['pl2']} W, Regler "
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
