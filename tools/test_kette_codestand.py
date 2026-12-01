#!/usr/bin/env python3
"""test_kette_codestand.py (~3 s) - CODESTAND-PREFLIGHT der Kette (tools/kette_codestand.py) und Zweig-Inventur (tools/zweige_inventur.py) an einem Wegwerf-Repo.
Verwandt: tools/test_bestand_eingang_herkunft.py (Codestand im Bestand-Tor). Vorlaeufer: keiner (Fall 1128e/f 28.11.2026: Kette aus main ohne merge-1128).
  1. ROTE PROBE: main ohne Integrationszweig -> gesperrt ('NICHT in diesem Code-Stand'); nach Merge frei.
  2. ROTE PROBE: detached / Agentenzweig / uncommittete tools-Datei -> gesperrt; Integrationszweig selbst als Checkout frei.
  3. RCPARK_PREFLIGHT_ZWEIG=0 -> nicht gesperrt, aber 'ueberstimmt' im Stempel. Kein Git / Ziel _schnelltest* -> keine Sperre.
  4. zweige_inventur: junger lokaler Zweig mit eigenem Commit weder in main noch Allowlist noch origin -> rc 3 (ROTE PROBE);
     in Allowlist -> rc 0; Zweig in Integrationszweig enthalten wird genannt; Muster kreis/* ausgenommen."""
import os, sys, subprocess, json
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HIER)
import kette_codestand as KC, zweige_inventur as ZI, pfade

FEHLER = []
def pruef(ok, text):
    print(("    ok " if ok else "    FEHLER ") + text)
    if not ok: FEHLER.append(text)

T = pfade.temp_ordner("codestand_"); R = os.path.join(T, "repo"); O = os.path.join(T, "origin.git")
ENV = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
def g(*a, cwd=None): return subprocess.run(["git", *a], cwd=cwd or R, capture_output=True, text=True, env=ENV)
def datei(p, txt):
    os.makedirs(os.path.dirname(os.path.join(R, p)), exist_ok=True); open(os.path.join(R, p), "w").write(txt)
def commit(p, txt, msg):
    datei(p, txt); g("add", p); g("commit", "-q", "-m", msg)

os.makedirs(R); g("init", "-q", "-b", "main"); commit("tools/a.py", "x=1\n", "start")
subprocess.run(["git", "init", "-q", "--bare", O], capture_output=True); g("remote", "add", "origin", O); g("push", "-q", "origin", "main")
g("checkout", "-q", "-b", "integ-x"); commit("tools/b.py", "y=2\n", "Kamerawahl je Zone"); g("checkout", "-q", "main"); commit("doku.md", "d\n", "main weiter")

S = KC.stempel(R)
pruef(S["git"] and S["zweig"] == "main" and not S["detached"] and len(S["head"]) == 40, f"0. Stempel main @{S['head'][:9]}")
G = KC.pruefen(S, liste=["integ-x"], wurzel=R)
pruef(len(G) == 1 and "NICHT in diesem Code-Stand" in G[0] and "integ-x" in G[0], f"1. ROTE PROBE main ohne Integrationszweig gesperrt: {G}")
g("merge", "-q", "--no-edit", "integ-x")
pruef(KC.pruefen(KC.stempel(R), liste=["integ-x"], wurzel=R) == [], "1. nach Merge frei")
g("checkout", "-q", "--detach", "HEAD~1")
G = KC.pruefen(KC.stempel(R), liste=[], wurzel=R); pruef(any("detached" in x for x in G), f"2. ROTE PROBE detached gesperrt: {G[:1]}")
g("checkout", "-q", "main"); g("checkout", "-q", "-b", "worktree-agent-abc"); commit("tools/c.py", "z=3\n", "Agent Befund")
G = KC.pruefen(KC.stempel(R), liste=["integ-x"], wurzel=R); pruef(any("weder main noch Integrationszweig" in x for x in G), f"2. ROTE PROBE Agentenzweig gesperrt: {G[:1]}")
g("checkout", "-q", "integ-x")
pruef(KC.pruefen(KC.stempel(R), liste=["integ-x"], wurzel=R) == [], "2. Integrationszweig als Checkout frei")
g("checkout", "-q", "main"); datei("tools/a.py", "x=99\n")
S = KC.stempel(R); G = KC.pruefen(S, liste=[], wurzel=R)
pruef(S["tools_uncommittet"] == ["tools/a.py"] and any("uncommittete tools-Dateien" in x for x in G), f"2. ROTE PROBE uncommittete tools-Datei gesperrt: {G}")
os.environ["RCPARK_PREFLIGHT_ZWEIG"] = "0"; S3, G3, sp = KC.preflight(R, drucken=False); del os.environ["RCPARK_PREFLIGHT_ZWEIG"]
pruef(G3 and not sp and S3["ueberstimmt"], "3. RCPARK_PREFLIGHT_ZWEIG=0: nicht gesperrt, ueberstimmt vermerkt")
_, _, sp = KC.preflight(R, drucken=False); pruef(sp, "3. ohne Schalter gesperrt")
g("checkout", "-q", "--", "tools/a.py")
N = os.path.join(T, "ohne_git"); os.makedirs(N)
pruef(KC.pruefen(KC.stempel(N), liste=["integ-x"], wurzel=N) == [] and KC.stempel(N)["git"] is False, "3. kein Git (git archive): nur Stempel, keine Sperre")
pruef(KC.pruefen(dict(git=True, detached=True, head="0" * 40), liste=[], ziel="_schnelltest_x") == [], "3. Testziel _schnelltest*: keine Sperre")

# 4. Inventur: worktree-agent-abc (eigener Commit, nur lokal), kreis/obj/r1 (ausgenommen), integ-x ist gemergt; neuer Zweig in integ-y enthalten
g("checkout", "-q", "-b", "kreis/obj/r1"); commit("k.txt", "k\n", "kreis"); g("checkout", "-q", "main")
g("checkout", "-q", "-b", "agent-teil"); commit("t.txt", "t\n", "Teilarbeit"); g("checkout", "-q", "-b", "integ-y"); g("checkout", "-q", "main")
AL = os.path.join(T, "zweige_bewusst.md"); open(AL, "w").write("# bewusst\n- `nix` - Grund\n")
J = ZI.inventur(R, basis="main", allowlist=AL, integration=["integ-y"])
n = {e["zweig"]: e for e in J["zweige"]}
pruef("kreis/obj/r1" not in n and "integ-x" not in n, f"4. ausgenommen/gemergt nicht gelistet ({sorted(n)})")
pruef(n.get("worktree-agent-abc", {}).get("nur_lokal") and n["worktree-agent-abc"]["commits"] == 1 and n["worktree-agent-abc"]["gefahr"], "4. ROTE PROBE Agentenzweig nur lokal, 1 Commit, Gefahr")
pruef("integ-y" in (n.get("agent-teil", {}).get("in_integration") or []), f"4. agent-teil in Integrationszweig integ-y genannt ({n.get('agent-teil', {}).get('in_integration')})")
pruef(J["rc"] == 3, f"4. rc 3 bei Gefahr (rc {J['rc']})")
open(AL, "w").write("- `worktree-agent-abc` - verworfen, Ursache benannt\n- `agent-teil` - liegt in integ-y\n- `integ-y` - Integrationsziel\n")
J = ZI.inventur(R, basis="main", allowlist=AL, integration=["integ-y"])
pruef(J["rc"] == 0 and all(e["bewusst"] for e in J["zweige"]), f"4. alle in Allowlist -> rc 0 (rc {J['rc']})")
open(AL, "w").write("- `agent-teil` - liegt in integ-y\n- `integ-y` - x\n"); g("push", "-q", "origin", "worktree-agent-abc")
g("fetch", "-q", "origin")
J = ZI.inventur(R, basis="main", allowlist=AL, integration=["integ-y"]); n = {e["zweig"]: e for e in J["zweige"]}
pruef(not n["worktree-agent-abc"]["nur_lokal"] and J["rc"] == 0, f"4. nach Push auf origin: nicht mehr nur lokal, rc 0 (rc {J['rc']})")
print("ERGEBNIS: " + ("alle Pruefungen bestanden" if not FEHLER else f"{len(FEHLER)} FEHLER"))
sys.exit(1 if FEHLER else 0)
