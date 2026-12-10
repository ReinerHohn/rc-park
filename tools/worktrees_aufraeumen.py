#!/usr/bin/env python3
"""worktrees_aufraeumen.py [--trocken] [--ruhe_min 20] - entfernt SAUBERE Agenten-Worktrees unter .claude/worktrees, deren Zweig gesichert ist (10.12.2026).
Anlass: 16 Agenten-Worktrees x ~690 MB = 11 GB auf Root; Platz-Tor sperrte 3 von 9 Kettenlaeufen (Befund WER171). Nutzer: "immer aufraeumen, wegen Platz nie abbrechen".
Regeln (nie --force): Worktree sauber (git status leer), Zweig gesichert (== origin/<zweig> ODER Vorfahr von origin/main), seit --ruhe_min Minuten keine Aktivitaet
(index/HEAD-Zeit; laufende Agenten sind nie ruhig), Sperre (locked) wird vorher aufgehoben (Sperre stammt vom Agentenlauf). Schmutzige/ungesicherte bleiben und werden genannt.
Aufruf automatisch aus tools/platz_pruefen.py vor dem Platz-Urteil. Verwandt: tools/platz_pruefen.py, tools/platz_waechter.sh, tools/test_worktrees_aufraeumen.py. Vorlaeufer: keiner."""
import os, sys, subprocess, time, glob
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def g(*a, cwd=None):
    r = subprocess.run(["git", *a], cwd=cwd or ROOT, capture_output=True, text=True); return r.returncode, r.stdout.strip()
def aktiv_min(d):
    zs = []
    rc, gd = g("rev-parse", "--git-dir", cwd=d)
    if rc == 0:
        gd = gd if os.path.isabs(gd) else os.path.join(d, gd)
        zs = [os.path.getmtime(p) for p in (os.path.join(gd, "index"), os.path.join(gd, "HEAD")) if os.path.exists(p)]
    zs.append(os.path.getmtime(d))
    return (time.time() - max(zs)) / 60
def main(a):
    trocken = "--trocken" in a; ruhe = float(a[a.index("--ruhe_min") + 1]) if "--ruhe_min" in a else 20.0
    g("fetch", "-q"); weg = []; bleibt = []
    for d in sorted(glob.glob(os.path.join(ROOT, ".claude", "worktrees", "agent-*"))):
        rc, b = g("rev-parse", "--abbrev-ref", "HEAD", cwd=d)
        if rc: continue
        ruhig = aktiv_min(d)   # VOR git status (status schreibt den Index und wuerde die Ruhezeit auf 0 setzen)
        if g("status", "--porcelain", cwd=d)[1]: bleibt.append((d, "schmutzig")); continue
        sha = g("rev-parse", b)[1]; gesichert = g("rev-parse", "origin/" + b)[1] == sha or g("merge-base", "--is-ancestor", b, "origin/main")[0] == 0
        if not gesichert: bleibt.append((d, "Zweig nicht gepusht")); continue
        if ruhig < ruhe: bleibt.append((d, "aktiv (<%g min)" % ruhe)); continue
        if not trocken: g("worktree", "unlock", d); rc2, o = g("worktree", "remove", d)
        else: rc2 = 0
        (weg if rc2 == 0 else bleibt).append((d, "" if rc2 == 0 else "remove fehlgeschlagen"))
    print("WORKTREES AUFGERAEUMT: %d entfernt, %d bleiben%s" % (len(weg), len(bleibt), " (trocken)" if trocken else ""))
    for d, w in bleibt: print("  bleibt:", os.path.basename(d), w)
    return 0
if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
