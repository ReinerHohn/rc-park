#!/usr/bin/env python3
"""test_gepaart_messen_worktree.py - Klasse 'Messgeraet falsch verdrahtet': gepaart_messen.py muss aus einem Worktree/einer Kopie ohne messprotokoll und
bestand/finder_*.json die Daten im Haupt-Checkout (git-common-dir) bzw. per --daten_repo finden und bei fehlenden Daten LAUT mit rc 2 enden (nie 'keine Kameras').
Verwandt: tools/gepaart_messen.py, tools/gepaart_messen.sh. Nutzt --trocken (kein Finder). GEPAART_PY=<datei> prueft eine andere Fassung (rote Probe).
rc 0 = ok, 1 = Fehler."""
import os, sys, json, subprocess, tempfile
H = os.path.dirname(os.path.abspath(__file__)); G = os.environ.get("GEPAART_PY") or os.path.join(H, "gepaart_messen.py")
sys.path.insert(0, H); import pfade; d = os.path.realpath(pfade.temp_ordner()); fehler = []


def mk(wurzel, vollst):
    od = os.path.join(wurzel, "modelle", "t-obj"); os.makedirs(os.path.join(od, "bestand")); os.makedirs(os.path.join(od, "messprotokoll")); json.dump({}, open(os.path.join(od, "objekt.json"), "w"))
    if vollst:
        json.dump({}, open(os.path.join(od, "messprotokoll", "a.json"), "w"))
        for f in ("finder_fotosatz.json", "finder_bezug.json"): json.dump({}, open(os.path.join(od, "bestand", f), "w"))


def git(*a): return subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *a], capture_output=True, text=True)


haupt = os.path.join(d, "haupt"); os.makedirs(haupt); git("-C", haupt, "init", "-q"); mk(haupt, True)
git("-C", haupt, "add", "-A"); git("-C", haupt, "commit", "-q", "-m", "x", "--allow-empty")
wt = os.path.join(d, "wt"); mk(wt, False)
for n in ("alt.stl", "neu.stl", "daten"): open(os.path.join(d, n), "w").write("x")


def lauf(*extra, repo=wt):
    return subprocess.run([sys.executable, G, os.path.join(d, "alt.stl"), os.path.join(d, "neu.stl"), "--tag", "t", "--aus", os.path.join(d, "aus"), "--daten", os.path.join(d, "daten"),
                           "--repo", repo, "--objekt", "t-obj", "--trocken", *extra], capture_output=True, text=True)


r = lauf("--daten_repo", haupt)                                   # 1 explizite Daten-Wurzel
if r.returncode != 0 or haupt not in r.stdout: fehler.append(f"--daten_repo nicht benutzt: rc {r.returncode} {r.stdout[-150:]} {r.stderr[-150:]}")
wt2 = os.path.join(d, "wt2"); git("-C", haupt, "worktree", "add", "-q", wt2, "-b", "w2")   # 2 echter Worktree (Daten nur im Haupt-Checkout, nicht eingecheckt)
for f in ("messprotokoll/a.json", "bestand/finder_fotosatz.json", "bestand/finder_bezug.json"):
    p = os.path.join(wt2, "modelle", "t-obj", f)
    if os.path.exists(p): os.remove(p)
r = lauf(repo=wt2)
if r.returncode != 0 or ("--bezug " + os.path.join(haupt, "modelle")) not in r.stdout: fehler.append(f"Haupt-Checkout nicht gefunden: rc {r.returncode} {r.stdout[-150:]} {r.stderr[-150:]}")
r = lauf(repo=wt)                                                 # 3 nirgends vollstaendig -> rc 2, benannt
if r.returncode != 2 or "messprotokoll" not in r.stdout: fehler.append(f"fehlende Daten nicht laut: rc {r.returncode} {r.stdout[-150:]}")
wt3 = os.path.join(d, "wt3"); git("-C", haupt, "worktree", "add", "-q", wt3, "-b", "w3")   # 4 Worktree mit TEILMENGE der Messprotokolle (17.12.: 72 von 2397 -> 1 Kamera)
for i in range(3): json.dump({}, open(os.path.join(haupt, "modelle", "t-obj", "messprotokoll", f"m{i}.json"), "w"))
r = lauf(repo=wt3)
if r.returncode != 0 or ("--bezug " + os.path.join(haupt, "modelle")) not in r.stdout: fehler.append(f"Teilmenge Messprotokolle im Worktree statt Haupt-Checkout: rc {r.returncode} {r.stdout[-200:]}")
print("FEHLER " + "; ".join(fehler) if fehler else "OK gepaart_messen aus Worktree: Daten-Repo gefunden, Fehlmeldung laut"); sys.exit(1 if fehler else 0)
