#!/usr/bin/env python3
"""Platzpruefung vor Laeufen: freie GB auf Root- und Datenplatte. Exit 0 = beide ueber Grenze, Exit 3 sonst."""
import argparse, math, shutil, sys, os, subprocess
HART_GB = 3.0   # Root-Mindestgrenze laut Nutzer 06.12.2026; Aufraeumen startet bereits bei 12 GB (Nutzer 18.12.2026: Ketten brachen bei 1,4 GB Root-Rest ab, Aufraeumen frueher).

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root-min-gb", type=float, default=3)
    p.add_argument("--root-aufraeumen-gb", type=float, default=12,
                   help="Root-Platzwaechter einmal aufrufen, sobald / unter diese freie GB-Zahl faellt")
    p.add_argument("--daten-min-gb", type=float, default=15)   # Nutzer 21.11.2026: 15 GB (vorher 5)
    p.add_argument("--daten-pfad", default="/media/oem/scan")
    p.add_argument("--nicht-aufraeumen", action="store_true")
    a = p.parse_args()
    if not a.nicht_aufraeumen:   # 10.12.2026 WER171: Agenten-Worktrees (je ~690 MB) fuellten Root, Ketten brachen ab
        try: subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'worktrees_aufraeumen.py')], stdout=sys.stderr, timeout=300)
        except Exception: pass
    r = pruefen(a)
    root_frei = shutil.disk_usage("/").free / 1e9
    if (r or root_frei < a.root_aufraeumen_gb) and not a.nicht_aufraeumen:
        print(f"PLATZ-Aufraeumen: Root {root_frei:.1f} GB frei (Start ab {a.root_aufraeumen_gb:g} GB)", file=sys.stderr)
        env = dict(os.environ, WAECHTER_ROOT_MIN_GB=str(a.root_aufraeumen_gb),
                   WAECHTER_MIN_GB=str(math.ceil(a.daten_min_gb + 2)))
        subprocess.run(["bash", os.path.join(os.path.dirname(os.path.abspath(__file__)), "platz_waechter.sh"), "einmal"],
                       stdout=sys.stderr, env=env)
        r = pruefen(a)
    if r == 1:
        print("PLATZ WARNUNG: unter Mindestgrenze, aber ueber Notgrenze %g GB - Lauf geht weiter, Aufraeumen pruefen" % HART_GB, file=sys.stderr); return 0
    if r == 2:
        print("PLATZ ZU KNAPP (unter Notgrenze %g GB) - Lauf abgebrochen (Exit 3). Platz schaffen (coredumps/journal brauchen sudo)." % HART_GB, file=sys.stderr); return 3
    return 0


def pruefen(a):
    """0 = alles ueber Grenze, 1 = unter Grenze aber ueber HART_GB, 2 = unter HART_GB oder nicht lesbar."""
    st = 0
    for name, pfad, grenze in (("Root", "/", a.root_min_gb), ("Daten", a.daten_pfad, a.daten_min_gb)):
        try:
            frei = shutil.disk_usage(pfad).free / 1e9
        except OSError as e:
            print(f"PLATZ FEHLER: {name} ({pfad}) nicht lesbar: {e}", file=sys.stderr)
            st = 2
            continue
        zu = frei < grenze
        print(f"{name:5s} {pfad}: {frei:6.1f} GB frei (Grenze {grenze:g} GB) {'ZU WENIG' if zu else 'ok'}")
        if zu: st = max(st, 2 if frei < HART_GB else 1)
    return st

if __name__ == "__main__":
    sys.exit(main())
