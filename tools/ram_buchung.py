#!/usr/bin/env python3
"""ram_buchung.py - RAM-Buchung eines laufenden Jobs JE STUFE aendern (20.11.2026, Logbuch Kettentest Punkt 5; Vorbild tools/gpu_buchung.py).

Anlass: Die Gesamtkette bucht in tools/job_start.sh ihren RAM (JOB_RAM_MB=11000) fuer den GANZEN Lauf, braucht ihn aber nur in wenigen Stufen
(Netzstufen ~0,1 GB, Mapper 2,5-6 GB, Fusion nach Bildzahl). Am 20.11. konnte deshalb stundenlang keine zweite Kette starten, waehrend 1 Kern rechnete.
Hier senkt/hebt der Job seine Buchung selbst. Gleiche Datei und gleiche Sperre wie job_start.sh (rc-park_daten/.ram_buchung, flock auf .ram_buchung.lock,
Zeilen 'NAME MiB ZEIT'), gleiche Grenze (JOB_RAM_LIMIT_MB, sonst 85 % MemTotal), gleiche Verfallsregel (Dienst nicht aktiv und Eintrag aelter als 120 s).

  import ram_buchung as RB
  RB.aendern(7300)      # Buchung des laufenden Jobs auf 7300 MiB; SENKEN sofort, ERHOEHEN wartet (Meldung alle 10 min), bis Summe der anderen + 7300 <= Grenze
  RB.belegen(7300)      # dasselbe (Name wie in gpu_buchung)
  RB.frei()             # Eintrag des Jobs entfernen
  python3 tools/ram_buchung.py zeigen | aendern <MiB> | frei

Der Jobname kommt aus RCPARK_JOB (setzt job_start.sh). OHNE RCPARK_JOB oder OHNE Buchungsdatei tun alle Funktionen NICHTS und geben None zurueck
(Tests, Handaufruf). RCPARK_RAM_MB (setzt job_start.sh aus JOB_RAM_MB) ist die OBERGRENZE des Jobs = sein MemoryHigh: mehr wird nie gebucht.
Wartezeit hoechstens RCPARK_RAM_WARTE_S (Standard 6 h, wie gpu_buchung); danach wird TROTZDEM gebucht und laut gemeldet (Rueckgabe False) - der Job soll
nicht ewig haengen, MemoryHigh bremst dann. RCPARK_RAM_BUCHUNG = andere Buchungsdatei (nur Tests).
Rueckgabe aendern/belegen: True = gebucht, False = nach Zeitlimit erzwungen, None = nichts getan."""
import os, sys, time, fcntl, subprocess

BUCH = os.environ.get("RCPARK_RAM_BUCHUNG") or "/media/oem/scan/rc-park_daten/.ram_buchung"
NAME = os.environ.get("RCPARK_JOB", "")
OBER = int(os.environ.get("RCPARK_RAM_MB", "0") or 0)                       # Obergrenze des Jobs (JOB_RAM_MB beim Start); 0 = nur die Rechnergrenze


def mem_gb(feld="MemTotal", ersatz=15.0):
    """Wert aus /proc/meminfo in GB (MemTotal, MemAvailable); nicht lesbar = ersatz."""
    try: return int([l for l in open("/proc/meminfo") if l.startswith(feld + ":")][0].split()[1]) / 1048576
    except Exception: return ersatz


def grenze():
    """Rechnergrenze in MiB wie job_start.sh: JOB_RAM_LIMIT_MB, sonst 85 % von MemTotal."""
    g = os.environ.get("JOB_RAM_LIMIT_MB", "")
    return int(g) if g.strip().isdigit() else int(mem_gb("MemTotal") * 1024 * 0.85)


def fusion_mb(bilder=None, grob=False):
    """RAM-Bedarf der Fusion in MiB: 45 MiB je Bild (grob 12; Messung 18.11.: 100 Bilder 1600 px = 4,1 GB), hoechstens 60 % des Rechners - darueber rechnet
    tools/pipeline_objekt.py als TEILFUSION mit hoechstens 60 % des freien Speichers. + 500 MiB Luft. bilder=None = Bildzahl unbekannt -> Obergrenze."""
    ober = 0.6 * mem_gb("MemTotal") * 1024
    return int(ober if bilder is None else min(bilder * (12 if grob else 45), ober)) + 500


def _aktiv(n):
    try: return subprocess.run(["systemctl", "--user", "is-active", "--quiet", f"rcpark-{n}"], capture_output=True).returncode == 0
    except Exception: return False


def _lesen():
    """Gueltige Eintraege [(name, MiB, zeit)]; verfallene (Dienst tot und aelter als 120 s) und kaputte Zeilen fallen weg."""
    z = []
    for l in open(BUCH).read().splitlines() if os.path.exists(BUCH) else []:
        t = l.split()
        try:
            if len(t) >= 3 and (_aktiv(t[0]) or time.time() - float(t[2]) < 120): z.append((t[0], int(t[1]), t[2]))
        except ValueError: pass
    return z


def _schreiben(z):
    with open(BUCH + ".tmp", "w") as f: f.write("".join(f"{n} {m} {t}\n" for n, m, t in z))
    os.replace(BUCH + ".tmp", BUCH)


def an(name=None):
    """True, wenn gebucht werden kann: Jobname bekannt und Buchungsdatei vorhanden."""
    return bool(name or NAME) and os.path.exists(BUCH)


def gebucht(name=None):
    """Aktuelle Buchung des Jobs in MiB (0 = kein Eintrag)."""
    name = name or NAME
    return next((m for n, m, _ in _lesen() if n == name), 0) if an(name) else 0


def aendern(mb, name=None, warte_s=None, takt_s=20.0, melde_s=600.0, ober=None):
    name = name or NAME
    if not an(name): return None
    ober = OBER if ober is None else ober; g = grenze(); mb = int(mb); wunsch = mb
    if ober > 0: mb = min(mb, ober)
    mb = max(0, min(mb, g))
    if mb < wunsch: print(f"RAM-Buchung {name}: Bedarf {wunsch} MiB ueber der Obergrenze - gebucht werden {mb} MiB (Job-Obergrenze {ober or '-'}, Rechnergrenze {g})", flush=True)
    warte_s = float(os.environ.get("RCPARK_RAM_WARTE_S", "21600")) if warte_s is None else warte_s
    t0 = time.time(); gemeldet = 0.0
    while True:
        with open(BUCH + ".lock", "a") as L:
            fcntl.flock(L, fcntl.LOCK_EX); z = _lesen(); alt = next((m for n, m, _ in z if n == name), 0); rest = [e for e in z if e[0] != name]; summe = sum(m for _, m, _ in rest)
            passt = mb <= alt or summe + mb <= g; zwang = not passt and time.time() - t0 > warte_s
            if passt or zwang:
                _schreiben(rest + [(name, mb, str(int(time.time())))])
                if zwang: print(f"ACHTUNG RAM-Buchung {name}: nach {time.time() - t0:.0f} s Warten TROTZDEM {mb} MiB gebucht (andere {summe} MiB, Grenze {g} MiB) - Speicher kann knapp werden", flush=True)
                elif mb != alt: print(f"RAM-Buchung {name}: {alt} -> {mb} MiB (andere Jobs {summe} MiB, Grenze {g} MiB" + (f", gewartet {time.time() - t0:.0f} s" if time.time() - t0 > takt_s else "") + ")", flush=True)
                return not zwang
            andere = " ".join(f"{n}={m}" for n, m, _ in rest)
        if time.time() - gemeldet > melde_s: print(f"RAM-Buchung {name}: warte auf {mb} MiB (habe {alt}, andere {summe} MiB: {andere}; Grenze {g} MiB, seit {time.time() - t0:.0f} s)", flush=True); gemeldet = time.time()
        time.sleep(takt_s)


belegen = aendern


def frei(name=None):
    name = name or NAME
    if not an(name): return None
    with open(BUCH + ".lock", "a") as L:
        fcntl.flock(L, fcntl.LOCK_EX); z = _lesen(); _schreiben([e for e in z if e[0] != name])
    print(f"RAM-Buchung {name}: freigegeben", flush=True); return True


def rss_sitzung_mb(sid):
    """Summe des belegten Arbeitsspeichers (RSS, MiB) aller Prozesse der Sitzung `sid` (eine Kettenstufe laeuft mit start_new_session, sid = ihre PID).
    Gemeinsam genutzte Seiten zaehlen je Prozess mit - der Wert ist eine Obergrenze. Dient nur dem Nachmessen der Bedarfstabelle in gesamtkette.py."""
    seiten = 0
    for d in os.listdir("/proc"):
        if not d.isdigit(): continue
        try:
            r = open(f"/proc/{d}/stat").read().rsplit(")", 1)[1].split()
            if int(r[3]) == int(sid): seiten += int(r[21])
        except Exception: pass
    return int(seiten * os.sysconf("SC_PAGE_SIZE") / 1048576)


if __name__ == "__main__":
    b = sys.argv[1] if len(sys.argv) > 1 else "zeigen"
    if b == "frei": frei()
    elif b in ("aendern", "belegen") and len(sys.argv) > 2: sys.exit(0 if aendern(int(sys.argv[2])) in (True, None) else 1)
    else: print((open(BUCH).read() if os.path.exists(BUCH) else "(keine Buchungsdatei)") + f"Grenze {grenze()} MiB, Job '{NAME}' Obergrenze {OBER or '-'} MiB")
