#!/usr/bin/env python3
"""Verwandt: tools/vorab_tor.py, tools/warteschlange.py, tools/jobplan.py
haenger_waechter.py - HAENGER-WAECHTER fuer alle Warter im Betrieb (07.12.2026, Nutzer "nie wieder haengen": Kurzkette kurz-vz1 wartete 1 h in
job_start.sh ram_buchen, sichtbar nur als Logzeile alle 600 s; vorher job_start-Haenger bei JOB_RAM_MB=8000 und eine von Hand geloeschte GPU-Buchung).
Jeder Warter (tools/job_start.sh Warteschlange/GPU/RAM, tools/gpu_buchung.py belegen, tools/gpu_slot.py) traegt sich in ein Warte-Register ein
(<DATEN>/.job_warten/<name>.<art>.json: pid, seit, grund, Bedarf RAM/GPU, Eltern-Job RCPARK_JOB) und loescht sich beim Weiterlaufen.
Bewertung je Eintrag:
  - PID tot -> Eintrag verfaellt (kein Dauerrest).
  - ZYKLUS: der Eltern-Job des Warters (RCPARK_JOB) steht in seinem Wartegrund und laeuft -> sofort melden (Eltern wartet auf Kind, Kind auf Eltern).
  - HAENGER: wartet >= HAENGER_S, obwohl RAM (MemAvailable >= Bedarf) und GPU (belegt + Bedarf <= JOB_GPU_LIMIT_MB) real frei sind -> Befund.
  - sonst 'wartet berechtigt' (Ressource wirklich knapp) -> nur Stand, kein Befund.
Meldung: Zeile in <DATEN>/haenger_warnungen.log + stderr + Befund in tools/befunde_status.json (quelle werkzeug, objekt system, je Warte-Episode einmal).
  python3 -I tools/haenger_waechter.py warte NAME ART SEIT RAM_MB GPU_MB GRUND...   (Warter: eintragen/aktualisieren und bewerten; rc 0, 1 = Haenger/Zyklus gemeldet)
  python3 -I tools/haenger_waechter.py fertig NAME ART                             (Warter laeuft weiter: Eintrag loeschen)
  python3 -I tools/haenger_waechter.py pruefen                                     (alle Warter bewerten, tote verfallen; rc 1 = Haenger/Zyklus)
  python3 -I tools/haenger_waechter.py stand                                       (Liste ohne Meldung)
Umgebung: RCPARK_WARTEN_DIR (Register), RCPARK_BEFUNDE (befund_status), JOB_HAENGER_S (Schwelle), HW_MEMAVAILABLE_MB (Test), JOB_NVSMI (Test, wie job_start).
Kein Hook (Werkzeug); job_start.sh ruft 'warte' je Wartetakt, tools/job_wache.sh ruft 'pruefen'. Test: tools/test_haenger.sh, tools/test_haenger_waechter.py.
"""
import os, sys, json, time, re, subprocess

T = os.path.dirname(os.path.abspath(__file__))
DATEN = "/media/oem/scan/rc-park_daten"
HAENGER_S = 900          # Register tools/schwellen_register.json (Klasse B: Auftrag 07.12. "> 15 min wartet, waehrend RAM/GPU real frei")
GPU_LIMIT_MB = 7000      # gleiche Rechnergrenze wie tools/job_start.sh JOB_GPU_LIMIT_MB (CLAUDE.md: VRAM-Summe <= 7000 MiB)


def _dir(): return os.environ.get("RCPARK_WARTEN_DIR") or os.path.join(DATEN, ".job_warten")
def _schwelle(): return int(os.environ.get("JOB_HAENGER_S") or HAENGER_S)
def _datei(name, art): return os.path.join(_dir(), re.sub(r"[^\w.-]", "_", f"{name}.{art}") + ".json")


def lebt(pid):
    try: os.kill(int(pid), 0); return True
    except PermissionError: return True
    except (OSError, ValueError, TypeError): return False


def ram_frei_mb():
    if os.environ.get("HW_MEMAVAILABLE_MB"): return int(os.environ["HW_MEMAVAILABLE_MB"])
    try: return int([z.split()[1] for z in open("/proc/meminfo") if z.startswith("MemAvailable")][0]) // 1024
    except Exception: return None


def gpu_belegt_mb():
    cmd = (os.environ.get("JOB_NVSMI") or "nvidia-smi").split()
    try: return int(subprocess.run(cmd + ["--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=20).stdout.split()[0])
    except Exception: return None


def aktiv(n):
    try: return subprocess.run(["systemctl", "--user", "is-active", "--quiet", f"rcpark-{n}"], timeout=20).returncode == 0
    except Exception: return False


def bewerten(e, jetzt, ram_frei, gpu_belegt, schwelle, ist_aktiv=aktiv, limit=None):
    """-> (zustand, text); zustand in tot | zyklus | haenger | berechtigt | kurz. Fehlt eine Messung, gilt die Ressource NICHT als frei (kein Fehlalarm)."""
    if not lebt(e.get("pid")): return "tot", "Warter-Prozess beendet"
    d = int(jetzt - float(e.get("seit") or jetzt)); el = e.get("eltern") or ""; g = e.get("grund") or ""
    if el and el != e.get("name") and re.search(r"(^|[^\w-])" + re.escape(el) + r"([^\w-]|$)", g) and ist_aktiv(el):
        return "zyklus", f"ZYKLUS: {e['name']} ({e.get('art')}) wartet seit {d} s auf seinen eigenen Eltern-Job {el} ({g[:200]})"
    if d < schwelle: return "kurz", f"wartet {d} s"
    lim = int(limit or os.environ.get("JOB_GPU_LIMIT_MB") or GPU_LIMIT_MB)
    rf = ram_frei is not None and ram_frei >= int(e.get("ram_mb") or 0)
    gf = int(e.get("gpu_mb") or 0) <= 0 or (gpu_belegt is not None and gpu_belegt + int(e.get("gpu_mb") or 0) <= lim)
    mess = f"RAM frei {ram_frei} MiB (Bedarf {e.get('ram_mb')}), GPU belegt {gpu_belegt} MiB (Bedarf {e.get('gpu_mb')}, Grenze {lim})"
    if rf and gf: return "haenger", f"HAENGER: {e['name']} ({e.get('art')}) wartet seit {d} s, obwohl {mess} - Grund: {g[:220]}"
    return "berechtigt", f"wartet berechtigt seit {d} s ({mess})"


def melden(e, text):
    """Einmal je Warte-Episode: Log + stderr + Befund (quelle werkzeug). -> True, wenn neu gemeldet."""
    if e.get("gemeldet"): return False
    zeile = time.strftime("%FT%T") + " " + text
    print(zeile, file=sys.stderr, flush=True)
    try:
        with open(os.path.join(DATEN, "haenger_warnungen.log"), "a") as f: f.write(zeile + "\n")
    except OSError: pass
    bid = "HNG" + re.sub(r"\W", "", f"{e['name']}{e.get('art', '')}")[:40] + time.strftime("%m%d%H%M", time.localtime(float(e.get("seit") or time.time())))
    try:
        subprocess.run([sys.executable, "-I", os.path.join(T, "befund_status.py"), "neu", "--quelle", "werkzeug", "--objekt", "system", "--id", bid,
                        "--text", text[:420] + " - Werkzeug tools/haenger_waechter.py; Ursache suchen (Buchung, Zyklus, toter Eintrag)"], capture_output=True, timeout=60)
    except Exception: pass
    e["gemeldet"] = time.time(); return True


def _lesen(p):
    try: return json.load(open(p))
    except Exception: return None


def _schreiben(p, e):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + ".tmp", "w") as f: json.dump(e, f)
    os.replace(p + ".tmp", p)


def warte(name, art, seit, ram_mb, gpu_mb, grund, pid=None, eltern=None):
    """Eintragen/aktualisieren + bewerten. -> (zustand, text)."""
    p = _datei(name, art); alt = _lesen(p) or {}
    e = dict(name=name, art=art, pid=int(pid or os.getppid()), seit=float(seit), ram_mb=int(ram_mb or 0), gpu_mb=int(gpu_mb or 0), grund=grund,
             eltern=os.environ.get("RCPARK_JOB", "") if eltern is None else eltern, gemeldet=alt.get("gemeldet") if float(alt.get("seit") or -1) == float(seit) else None)
    z, t = bewerten(e, time.time(), ram_frei_mb(), gpu_belegt_mb(), _schwelle())
    if z in ("zyklus", "haenger"): melden(e, t)
    _schreiben(p, e); return z, t


def fertig(name, art):
    try: os.remove(_datei(name, art))
    except OSError: pass


def pruefen(melden_=True):
    """Alle Eintraege bewerten; tote verfallen. -> Liste (zustand, text)."""
    R = []; rf, gb, s = ram_frei_mb(), gpu_belegt_mb(), _schwelle()
    try: dateien = sorted(f for f in os.listdir(_dir()) if f.endswith(".json"))
    except OSError: dateien = []
    for f in dateien:
        p = os.path.join(_dir(), f); e = _lesen(p)
        if not e: continue
        z, t = bewerten(e, time.time(), rf, gb, s)
        if z == "tot":
            try: os.remove(p)
            except OSError: pass
        elif z in ("zyklus", "haenger") and melden_ and melden(e, t): _schreiben(p, e)
        R.append((z, f"{e.get('name')} [{e.get('art')}] {t}"))
    return R


def main(a):
    if a[:1] == ["warte"] and len(a) >= 6:
        z, t = warte(a[1], a[2], a[3], a[4], a[5], " ".join(a[6:])); print(f"{z}: {t}"); return 1 if z in ("zyklus", "haenger") else 0
    if a[:1] == ["fertig"] and len(a) >= 3: fertig(a[1], a[2]); return 0
    if a[:1] in (["pruefen"], ["stand"]):
        R = pruefen(melden_=a[0] == "pruefen")
        for z, t in R: print(f"{z:10s} {t}"[:400])
        n = sum(z in ("zyklus", "haenger") for z, _ in R)
        print(f"HAENGER-WAECHTER: {len(R)} Warter, {n} Haenger/Zyklus (Schwelle {_schwelle()} s)"); return 1 if n else 0
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
