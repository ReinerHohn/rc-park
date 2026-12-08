"""Test 08.12.2026: tools/befunde_status.json (Zustandsdatei, vom Hook geschrieben) macht den Codestand nicht 'unsauber'; echter Code schon."""
import os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kurzkette as K

def run(*a, cwd): subprocess.run(a, cwd=cwd, check=True, capture_output=True)

with tempfile.TemporaryDirectory() as d:
    run("git", "init", "-q", cwd=d); run("git", "config", "user.email", "t@t", cwd=d); run("git", "config", "user.name", "t", cwd=d)
    os.makedirs(os.path.join(d, "tools"))
    for f in ("befunde_status.json", "x.py"): open(os.path.join(d, "tools", f), "w").write("{}\n" if f.endswith("json") else "a=1\n")
    run("git", "add", "-A", cwd=d); run("git", "commit", "-qm", "i", cwd=d)
    open(os.path.join(d, "tools", "befunde_status.json"), "w").write('{"a":1}\n')
    c = K.codestand(d)
    assert c["sauber"], f"Zustandsdatei darf den Codestand nicht unsauber machen: {c}"
    open(os.path.join(d, "tools", "x.py"), "w").write("a=2\n")
    c = K.codestand(d)
    assert not c["sauber"] and c["geaendert"] == ["tools/x.py"], c
print("ALLE OK")
