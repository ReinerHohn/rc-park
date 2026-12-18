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
ERZEUGT = ("tools/befunde_status.json",)   # von Werkzeugen/Hooks selbst neu geschrieben (17.12.2026: einziger "Schmutz" in ALLEN 3 liegengebliebenen Worktrees -> nie entfernt -> Root-Abbrueche)
SICHERUNG = "/media/oem/rcdaten/tmp/worktree_diffs"
def schmutz_ohne_erzeugte(d):
    """git status --porcelain ohne die ERZEUGT-Dateien; deren Aenderung wird vorher als Diff gesichert (nichts geht verloren).
    Parsing ohne feste Spaltenbreite (g() strippt die erste Zeile: ' M x' -> 'M x')."""
    pf = lambda z: z.strip().split(None, 1)[1].strip().strip('"') if len(z.strip().split(None, 1)) == 2 else z.strip()
    zeilen = [z for z in g("status", "--porcelain", cwd=d)[1].splitlines() if z.strip()]
    return [z for z in zeilen if pf(z) not in ERZEUGT], [pf(z) for z in zeilen if pf(z) in ERZEUGT]
def erzeugte_sichern(d, dateien):
    try:
        os.makedirs(SICHERUNG, exist_ok=True); rc, diff = g("diff", "--", *dateien, cwd=d)
        if diff: open(os.path.join(SICHERUNG, os.path.basename(d) + ".diff"), "w").write(diff + "\n")
    except OSError: pass
    g("checkout", "--", *dateien, cwd=d)
def prozess_im_worktree(d):
    """True, wenn ein laufender Prozess (cwd oder Befehlszeile) im Worktree liegt: ein Agent, der auf seinen Messjob WARTET, ist nicht 'ruhig'
    (17.12.2026: Worktree des Beschleuniger-Agenten wurde nach 20 min Wartezeit entfernt, sein Messjob starb)."""
    d = os.path.realpath(d); me = os.getpid()
    for pid in filter(str.isdigit, os.listdir("/proc")):
        if int(pid) == me: continue
        try:
            if os.path.realpath(os.readlink(f"/proc/{pid}/cwd")).startswith(d): return True
            if d.encode() in open(f"/proc/{pid}/cmdline", "rb").read(): return True
        except OSError: continue
    return False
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
        echt, erz = schmutz_ohne_erzeugte(d)
        if echt: bleibt.append((d, "schmutzig")); continue
        sha = g("rev-parse", b)[1]; gesichert = g("rev-parse", "origin/" + b)[1] == sha or g("merge-base", "--is-ancestor", b, "origin/main")[0] == 0
        if not gesichert: bleibt.append((d, "Zweig nicht gepusht")); continue
        if ruhig < ruhe: bleibt.append((d, "aktiv (<%g min)" % ruhe)); continue
        if prozess_im_worktree(d): bleibt.append((d, "Prozess laeuft im Worktree (wartender Agent/Messjob)")); continue
        if not trocken:
            if erz: erzeugte_sichern(d, erz)
            g("worktree", "unlock", d); rc2, o = g("worktree", "remove", d)
        else: rc2 = 0
        (weg if rc2 == 0 else bleibt).append((d, "" if rc2 == 0 else "remove fehlgeschlagen"))
    print("WORKTREES AUFGERAEUMT: %d entfernt, %d bleiben%s" % (len(weg), len(bleibt), " (trocken)" if trocken else ""))
    for d, w in bleibt: print("  bleibt:", os.path.basename(d), w)
    return 0
if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
