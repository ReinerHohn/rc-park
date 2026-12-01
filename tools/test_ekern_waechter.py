#!/usr/bin/env python3
"""test_ekern_waechter.py - Hook .claude/hooks/ekern_waechter.py (Nutzer 01.12.2026: "Vollgas", dann 15:10 zweites htop-Foto MIT Kette).
JEDE Teilbereich-Bindung (16-27, 16-23, 0-3,16-27) an Befehlsposition -> deny, mit UND ohne Kette; Text in Code/Strings, Aufheben (-cp 0-27 pid), Abfragen (-cp pid) -> frei."""
import json, os, subprocess, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
H = os.path.join(R, ".claude", "hooks", "ekern_waechter.py")
T = "task" + "set -c 16-27"
FAELLE = [(f"{T} bash x", True), (f"cd a && {T} py", True), (f"X=1 {T} y", True), (f"a; {T} z", True),
          ("task" + "set -c 16-23 x", True), ("task" + "set -a -c 0-3,16-27 x", True), ("task" + "set -a -cp 0-27 123", False), ("task" + "set -cp 123", False), ("nice -n 15 bash tools/schnelltest.sh", False),
          (f'python3 - <<EOF\ns="PIN=\\"{T} \\""\nEOF', False), (f"grep -n '{T}' tools/job_start.sh", False), ("bash tools/schnelltest.sh", False)]


def sperrt(cmd, kette):
    env = dict(os.environ, RCPARK_TEST_KETTE_LAEUFT="1" if kette else "0")
    out = subprocess.run([sys.executable, "-I", H], input=json.dumps({"tool_input": {"command": cmd}}), capture_output=True, text=True, env=env).stdout
    return "deny" in out


fehler = []
for cmd, soll in FAELLE:
    for kette in (False, True):
        if sperrt(cmd, kette) != soll: fehler.append(f"{'mit' if kette else 'ohne'} Kette: {cmd!r} sperrt={not soll} (soll {soll})")
print("\n".join(fehler) or "ok", f"\ntest_ekern_waechter: {len(fehler)} Fehler")
sys.exit(1 if fehler else 0)
