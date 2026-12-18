#!/usr/bin/env python3
"""test_bestand_codestand.py - 18.12.2026 P0-C, Klasse 'Bestand aus Stand, der kein Vorfahr von main ist' (tools/bestand_codestand.py).
Anlass: Bestand-STL f456c650 (kurz_20261217_164222) aus int1217x/1217y (Commit 96aa5df04), Finder und Agentenzweige aus main - unbemerkt.
Synthetisches Git-Repo: main (A) + Integrationszweig int-x (B). Prueft:
  1 Bezuege (stand.json fortgeschrieben.commit, Rauschband-objekt -> kurz_*/kurzkette_ergebnis.json, finder_bezug lauf) aus B -> ROT gegen main,
    Zeile nennt int-x und 'in tools/integrationszweige.txt: NEIN'
  2 int-x in integrationszweige.txt -> weiter ROT (kein Vorfahr), Zeile nennt int-x als gelistet
  3 int-x nach main gemergt -> GRUEN
  4 Codestand nicht vermerkt (stand.json ohne commit, Lauf ohne Ergebnis) -> ROT 'unbekannt'
  5 CLI-Exit 1 bei rot, 0 bei gruen. rc 0 = gut."""
import os, sys, json, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pfade
import bestand_codestand as BC
F = []
def pruef(ok, t):
    print(("ok   " if ok else "FEHLT") + " " + t)
    if not ok: F.append(t)
def git(*a): return subprocess.run(["git", "-C", R, *a], capture_output=True, text=True, check=True).stdout.strip()

d = pfade.temp_ordner("test_bestand_cs_")
R = os.path.join(d, "repo"); os.makedirs(os.path.join(R, "tools"))
git("init", "-q", "-b", "main"); git("config", "user.email", "t@t"); git("config", "user.name", "t")
open(os.path.join(R, "a.txt"), "w").write("a"); git("add", "a.txt"); git("commit", "-q", "-m", "A")
git("checkout", "-q", "-b", "int-x"); open(os.path.join(R, "b.txt"), "w").write("b"); git("add", "b.txt"); git("commit", "-q", "-m", "B")
B_ = git("rev-parse", "HEAD"); git("checkout", "-q", "main")
KW = os.path.join(d, "kurz", "obj"); TW = os.path.join(d, "teilbau")
for n in ("kurz_20261217_164222", "kurz_20261209_204451"):
    os.makedirs(os.path.join(KW, n)); json.dump({"commit": B_}, open(os.path.join(KW, n, "kurzkette_ergebnis.json"), "w"))
os.makedirs(os.path.join(TW, "obj", "stand_20261217_135150"))
json.dump({"fortgeschrieben": {"commit": B_}}, open(os.path.join(TW, "obj", "stand_20261217_135150", "stand.json"), "w"))
json.dump({"objekt": os.path.join(KW, "kurz_20261217_164222", "repo", "modelle", "obj", "objekt.json"), "stl_sha1": "f456c650"},
          open(os.path.join(R, "tools", "abweichung_rauschen.json"), "w"))
os.makedirs(os.path.join(R, "modelle", "obj", "bestand"))
json.dump({"lauf": "kurz_20261209_204451"}, open(os.path.join(R, "modelle", "obj", "bestand", "finder_bezug.json"), "w"))
open(os.path.join(R, "tools", "integrationszweige.txt"), "w").write("# leer\n")
bz = lambda: BC.bezuege(R, "obj", kurz_wurzel=KW, teilbau_wurzel=TW)
try:
    rot, z = BC.pruefen(R, "obj", "main", B=bz())
    pruef(len(rot) == 3 and all("KEIN Vorfahr" in x and "int-x" in x and "integrationszweige.txt: NEIN" in x for x in rot), f"1 drei Bezuege aus int-x -> ROT mit Zweig und NEIN ({rot[:1]})")
    rot2, _ = BC.pruefen(R, "obj", "main", B=bz(), liste=["int-x"])
    pruef(len(rot2) == 3 and all("integrationszweige.txt: int-x" in x for x in rot2), f"2 gelistet -> weiter ROT, Liste genannt ({rot2[:1]})")
    git("merge", "-q", "--no-ff", "-m", "M", "int-x")
    rot3, z3 = BC.pruefen(R, "obj", "main", B=bz())
    pruef(not rot3 and len(z3) == 3, f"3 nach Merge GRUEN ({rot3})")
    json.dump({"ziel": "obj"}, open(os.path.join(TW, "obj", "stand_20261217_135150", "stand.json"), "w"))
    os.remove(os.path.join(KW, "kurz_20261209_204451", "kurzkette_ergebnis.json"))
    rot4, _ = BC.pruefen(R, "obj", "main", B=bz())
    pruef(len(rot4) == 2 and all("unbekannt" in x for x in rot4), f"4 Codestand nicht vermerkt -> ROT unbekannt ({rot4})")
    env = dict(os.environ, RCPARK_KURZKETTE_WURZEL=os.path.join(d, "kurz"), RCPARK_TEILBAU_WURZEL=TW)
    cli = lambda: subprocess.run([sys.executable, "-I", os.path.join(os.path.dirname(os.path.abspath(__file__)), "bestand_codestand.py"),
                                  "--ziel", "obj", "--repo", R, "--ref", "main"], capture_output=True, text=True, env=env)
    r1 = cli()
    json.dump({"fortgeschrieben": {"commit": B_}}, open(os.path.join(TW, "obj", "stand_20261217_135150", "stand.json"), "w"))
    json.dump({"commit": B_}, open(os.path.join(KW, "kurz_20261209_204451", "kurzkette_ergebnis.json"), "w"))
    r0 = cli()
    pruef(r1.returncode == 1 and r0.returncode == 0 and "GRUEN" in r0.stdout, f"5 CLI rot=1/gruen=0 ({r1.returncode}/{r0.returncode} {r0.stdout[-120:]!r})")
finally:
    import shutil; shutil.rmtree(d, ignore_errors=True)
print("ERGEBNIS", "OK" if not F else f"{len(F)} FEHLT")
sys.exit(1 if F else 0)
