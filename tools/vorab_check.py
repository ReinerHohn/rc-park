#!/usr/bin/env python3
"""vorab_check.py - Vorab-Pruefung vor Agenten-/Messstart OHNE Modell (11.12.2026; Lehre: Root < 3 GB blockierte zwei Messjobs erst NACH dem Bau).
Verwandt: tools/job_start.sh (Platz-Tor 3 GB), tools/lokal_llm.sh, .claude/workflows/v3-bauteil.js. Ausgabe: eine JSON-Zeile {ok, root_frei_gb, rcdaten_frei_gb, gpu_frei_mib, gpu_gebucht, grund}.
ok = Root >= 4 GB frei. Aufruf: python3 -I tools/vorab_check.py [--min_root_gb 4]"""
import os, sys, json, shutil, subprocess, argparse
BUCH = "/media/oem/scan/rc-park_daten/.gpu_buchung"


def gb(p):
    try: return round(shutil.disk_usage(p).free / 1e9, 1)
    except OSError: return None


def gpu_frei():
    try:
        t, u = subprocess.run(["nvidia-smi", "--query-gpu=memory.total,memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10).stdout.split(",")
        return int(t) - int(u)
    except Exception: return None


def pruefe(root_gb, rc_gb, minimum):
    if root_gb is None: return False, "Root-Platz nicht lesbar"
    if root_gb < minimum: return False, f"Root nur {root_gb} GB frei (< {minimum} GB, Job-Tor braucht 3 GB): erst Platz schaffen (eigene gemergte Worktrees entfernen)"
    return True, "ok" + (f" (rcdaten nur {rc_gb} GB frei)" if rc_gb is not None and rc_gb < 10 else "")


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--min_root_gb", type=float, default=4.0); a = ap.parse_args(argv)
    r, c = gb("/"), gb("/media/oem/rcdaten"); ok, grund = pruefe(r, c, a.min_root_gb)
    try: geb = [l.split()[0] for l in open(BUCH).read().splitlines() if l.strip()]
    except OSError: geb = []
    print(json.dumps(dict(ok=ok, root_frei_gb=r, rcdaten_frei_gb=c, gpu_frei_mib=gpu_frei(), gpu_gebucht=geb, grund=grund), ensure_ascii=False)); return 0 if ok else 3


if __name__ == "__main__": sys.exit(main())
