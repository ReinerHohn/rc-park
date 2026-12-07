#!/usr/bin/env python3
"""warteschlange.py - WARTESCHLANGE fuer tools/job_start.sh: hoechstens 1 Kette + 2 andere schwere Jobs gleichzeitig (30.11.2026, Irrfahrt-Bericht 2 G,
Nutzerentscheidung 30.11. "Dem Bericht folgen"; Rechner war ueberlastet: bis 5 Bauteil-Agenten + Pod/SfM/Handyfotos parallel, 29.11.).
Zahlen aus dem Entscheidungs-Register tools/entscheidungen.json 'warteschlange' (max_ketten, max_schwere_jobs, schwer_ab_ram_mb; Klasse B, Beleg Nutzer 30.11.).
Verwandt: tools/job_start.sh (ruft 'pruefen' vor der GPU-/RAM-Buchung), RAM-/GPU-Buchung .ram_buchung/.gpu_buchung (dieselben Dateien wie job_start.sh).

Klasse eines LAUFENDEN Jobs (rcpark-<name>.service aktiv, ohne -gpuwache): 'kette', wenn sein Befehl (ExecStart) tools/gesamtkette.py enthaelt;
'schwer', wenn er >= schwer_ab_ram_mb RAM oder > 0 MiB GPU gebucht hat; sonst leicht (zaehlt nicht).
Klasse des NEUEN Jobs: kette (Befehl mit gesamtkette.py, ausser --teilbau), schwer (JOB_RAM_MB >= schwer_ab oder GPU-Budget > 0), leicht.
  warteschlange.py pruefen NAME KLASSE   -> rc 0 frei (Zeile 'WARTESCHLANGE frei ...'), 4 voll (Zeile 'WARTESCHLANGE voll: ...')
  warteschlange.py klasse RAM_MB GPU_MB BEFEHL...  -> druckt kette|schwer|leicht
  warteschlange.py stand                 -> laufende Jobs mit Klasse
Tests: RCPARK_WS_AKTIV="name=kette,name2=schwer" ersetzt die Abfrage von systemd (nur Tests).
"""
import os, sys, json, subprocess, time

T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import entscheidungen as EN

RBUCH = "/media/oem/scan/rc-park_daten/.ram_buchung"; GBUCH = "/media/oem/scan/rc-park_daten/.gpu_buchung"
RC_VOLL = 4


def grenzen():
    W = EN.laden()["warteschlange"]
    return int(W["max_ketten"]), int(W["max_schwere_jobs"]), int(W["schwer_ab_ram_mb"])


MAX_KETTEN, MAX_SCHWERE_JOBS, SCHWER_AB_RAM_MB = grenzen()   # aus tools/entscheidungen.json (Klasse B, Beleg Nutzer 30.11.; tools/schwellen_register.json)


def _buchung(p):
    D = {}
    try:
        for z in open(p):
            t = z.split()
            if len(t) >= 2 and t[1].isdigit(): D[t[0]] = int(t[1])
    except OSError: pass
    return D


def laufend():
    """-> {name: klasse} der aktiven rcpark-Dienste."""
    if os.environ.get("RCPARK_WS_AKTIV") is not None:
        return dict(x.split("=", 1) for x in os.environ["RCPARK_WS_AKTIV"].split(",") if "=" in x)
    try: out = subprocess.run(["systemctl", "--user", "list-units", "rcpark-*", "--state=active", "--no-legend", "--plain"], capture_output=True, text=True, timeout=20).stdout
    except Exception: return {}
    _, _, schwer_ab = grenzen(); R = _buchung(RBUCH); G = _buchung(GBUCH); A = {}
    for z in out.splitlines():
        u = z.split()[0] if z.split() else ""
        if not u.startswith("rcpark-") or not u.endswith(".service") or u.endswith("-gpuwache.service"): continue
        n = u[len("rcpark-"):-len(".service")]
        try: ex = subprocess.run(["systemctl", "--user", "show", u, "-p", "ExecStart", "--value"], capture_output=True, text=True, timeout=10).stdout
        except Exception: ex = ""
        A[n] = "kette" if "gesamtkette.py" in ex and "--teilbau" not in ex else ("schwer" if R.get(n, 0) >= schwer_ab or G.get(n, 0) > 0 else "leicht")
    return A


def klasse(ram_mb, gpu_mb, befehl):
    _, _, schwer_ab = grenzen()
    if "gesamtkette.py" in befehl and "--teilbau" not in befehl: return "kette"
    return "schwer" if int(ram_mb or 0) >= schwer_ab or int(gpu_mb or 0) > 0 else "leicht"


def pruefen(name, kl, A=None):
    """-> (frei, text)."""
    # 07.12.2026 Zyklus-Schutz: der Eltern-Job (RCPARK_JOB, job_start laeuft INNERHALB eines Jobs) wartet auf dieses Kind - sein Platz sperrt es nicht
    el = os.environ.get("RCPARK_JOB") or ""
    mk, ms, _ = grenzen(); A = {n: k for n, k in (laufend() if A is None else A).items() if n != name and n != el}
    ke = sorted(n for n, k in A.items() if k == "kette"); sw = sorted(n for n, k in A.items() if k == "schwer")
    if kl == "kette" and len(ke) >= mk: return False, f"WARTESCHLANGE voll: {len(ke)} Kette(n) laufen ({', '.join(ke)}), hoechstens {mk} (tools/entscheidungen.json warteschlange)"
    if kl == "schwer" and len(sw) >= ms: return False, f"WARTESCHLANGE voll: {len(sw)} schwere Jobs laufen ({', '.join(sw)}), hoechstens {ms} neben der Kette (tools/entscheidungen.json warteschlange)"
    return True, f"WARTESCHLANGE frei: {kl} {name} (laufen: Ketten {len(ke)}/{mk}, schwere {len(sw)}/{ms})"


def main(a):
    if a[:1] == ["pruefen"] and len(a) >= 3:
        ok, t = pruefen(a[1], a[2]); print(t); return 0 if ok else RC_VOLL
    if a[:1] == ["klasse"] and len(a) >= 3: print(klasse(a[1] or 0, a[2] or 0, " ".join(a[3:]))); return 0
    if a[:1] == ["stand"]:
        for n, k in sorted(laufend().items()): print(f"{k:7s} {n}")
        return 0
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
