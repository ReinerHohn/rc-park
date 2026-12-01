#!/usr/bin/env python3
"""test_ekern_waechter.py - Hook .claude/hooks/ekern_waechter.py (Nutzer 01.12.2026: "wenn keine Kette laeuft, Vollgas").
Ohne laufende Kette: taskset -c 16-27 an Befehlsposition -> deny; derselbe Text in Code/Strings (Aenderungsskript) -> frei."""
import json, os, subprocess, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
H = os.path.join(R, ".claude", "hooks", "ekern_waechter.py")
T = "task" + "set -c 16-27"
FAELLE = [(f"{T} bash x", True), (f"cd a && {T} py", True), (f"X=1 {T} y", True), (f"a; {T} z", True),
          (f'python3 - <<EOF\ns="PIN=\\"{T} \\""\nEOF', False), (f"grep -n '{T}' tools/job_start.sh", False), ("bash tools/schnelltest.sh", False)]


def sperrt(cmd, kette):
    env = dict(os.environ, RCPARK_TEST_KETTE_LAEUFT="1" if kette else "0")
    out = subprocess.run([sys.executable, "-I", H], input=json.dumps({"tool_input": {"command": cmd}}), capture_output=True, text=True, env=env).stdout
    return "deny" in out


fehler = []
for cmd, soll in FAELLE:
    if sperrt(cmd, False) != soll: fehler.append(f"ohne Kette: {cmd!r} sperrt={not soll} (soll {soll})")
    if sperrt(cmd, True): fehler.append(f"mit Kette darf nichts gesperrt werden: {cmd!r}")
print("\n".join(fehler) or "ok", f"\ntest_ekern_waechter: {len(fehler)} Fehler")
sys.exit(1 if fehler else 0)
