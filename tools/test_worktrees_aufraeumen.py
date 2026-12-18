"""test_worktrees_aufraeumen.py - Aufraeumregeln (10.12.2026). Verwandt: tools/worktrees_aufraeumen.py. Vorlaeufer: keiner.
Echtes Wegwerf-Repo: ein sauberer gepushter Worktree wird entfernt, ein schmutziger und ein aktiver bleiben."""
import os, sys, subprocess, tempfile, shutil, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import worktrees_aufraeumen as W
import pfade; t = pfade.temp_ordner("wta_"); f = []
def sh(*a, cwd=t): return subprocess.run(a, cwd=cwd, capture_output=True, text=True)
try:
    o = os.path.join(t, "origin.git"); sh("git", "init", "-q", "--bare", o)
    r = os.path.join(t, "r"); sh("git", "clone", "-q", o, r); sh("git", "-C", r, "checkout", "-q", "-b", "main")
    open(os.path.join(r, "a"), "w").write("1"); sh("git", "-C", r, "add", "a"); sh("git", "-C", r, "-c", "user.email=a@b", "-c", "user.name=t", "commit", "-qm", "i"); sh("git", "-C", r, "push", "-q", "-u", "origin", "main")
    wd = os.path.join(r, ".claude", "worktrees"); os.makedirs(wd)
    for n in ("agent-sauber", "agent-schmutzig", "agent-aktiv", "agent-erzeugt"):
        sh("git", "-C", r, "worktree", "add", "-q", os.path.join(wd, n), "-b", "z-" + n); sh("git", "-C", os.path.join(wd, n), "push", "-q", "origin", "z-" + n)
    open(os.path.join(wd, "agent-schmutzig", "x"), "w").write("neu")
    os.makedirs(os.path.join(wd, "agent-erzeugt", "tools"), exist_ok=True); open(os.path.join(wd, "agent-erzeugt", "tools", "befunde_status.json"), "w").write("{}")
    sh("git", "-C", os.path.join(wd, "agent-erzeugt"), "add", "-f", "tools/befunde_status.json"); sh("git", "-C", os.path.join(wd, "agent-erzeugt"), "-c", "user.email=a@b", "-c", "user.name=t", "commit", "-qm", "e"); sh("git", "-C", os.path.join(wd, "agent-erzeugt"), "push", "-q", "origin", "z-agent-erzeugt")
    open(os.path.join(wd, "agent-erzeugt", "tools", "befunde_status.json"), "w").write('{"neu": 1}')   # NUR die vom Werkzeug erzeugte Datei geaendert
    W.SICHERUNG = os.path.join(t, "diffs")
    alt = time.time() - 3600
    for n in ("agent-sauber", "agent-schmutzig", "agent-erzeugt"):
        gd = os.path.join(r, ".git", "worktrees", n)
        for p in ("index", "HEAD"):
            if os.path.exists(os.path.join(gd, p)): os.utime(os.path.join(gd, p), (alt, alt))
        os.utime(os.path.join(wd, n), (alt, alt))
    pr = subprocess.Popen(["sleep", "60"], cwd=os.path.join(wd, "agent-sauber"))   # wartender Prozess im Worktree: darf NICHT entfernt werden
    W.ROOT = r; W.main([]); pr.kill()
    ex = lambda n: os.path.isdir(os.path.join(wd, n))
    if not ex("agent-sauber"): f.append("Worktree mit laufendem Prozess entfernt (wartender Agent verliert Messjob, 17.12.)")
    if not ex("agent-schmutzig"): f.append("schmutziger Worktree entfernt (Datenverlust!)")
    if ex("agent-erzeugt"): f.append("Worktree mit nur erzeugter Datei (befunde_status.json) nicht entfernt (Klasse 17.12.: Root-Abbrueche)")
    if not os.path.exists(os.path.join(t, "diffs", "agent-erzeugt.diff")): f.append("Diff der erzeugten Datei nicht gesichert")
    if not ex("agent-aktiv"): f.append("aktiver (frischer) Worktree entfernt")
finally: shutil.rmtree(t, ignore_errors=True)
print("test_worktrees_aufraeumen:", len(f), "Fehler"); [print(" FEHLER", x) for x in f]; sys.exit(1 if f else 0)
