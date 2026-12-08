#!/usr/bin/env python3
"""Warter-Waechter (Nutzer 08.12.2026 "Ja"; 3. Wiederholung desselben Fehlers: Job per `nohup job_warten.sh ... &` gestartet
-> keine Benachrichtigung beim Ende -> 10 min bis 4,5 h Leerlauf; Memory feedback-job-immer-mit-warter wirkte nicht).
PreToolUse auf Bash: verweigert jeden AUFRUF von tools/job_warten.sh, der nicht als eigener Bash-Aufruf mit
run_in_background=true laeuft (auch nohup/setsid/& davor oder dahinter). Lesende Befehle (grep, cat, sed, git ...) bleiben frei.
Fehler im Hook selbst blockieren nie (exit 0). Test: python3 -I tests/test_warter_waechter.py"""
import json, re, sys

SEGMENT = re.compile(r"&&|\|\||;|\||\n")
LESEND = {"grep", "egrep", "rg", "cat", "sed", "head", "tail", "less", "ls", "git", "wc", "vim", "nano", "awk", "echo",
          "python", "python3", "diff", "stat", "file", "bash -n", "test"}


def aufruf(befehl):
    """True, wenn ein Segment job_warten.sh AUSFUEHRT (bash/sh/exec/nohup/setsid/Pfad davor)."""
    for seg in SEGMENT.split(befehl):
        if "job_warten.sh" not in seg:
            continue
        toks = [t for t in seg.split() if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", t)]
        if not toks:
            continue
        if toks[0] in ("bash", "sh", "exec", "nohup", "setsid", "time", "nice", "env", "timeout") or toks[0].endswith("job_warten.sh"):
            if toks[0] == "bash" and len(toks) > 1 and toks[1] == "-n":
                continue
            return True
    return False


def pruefen(daten):
    ti = daten.get("tool_input") or {}
    befehl = ti.get("command") or ""
    if not aufruf(befehl):
        return None
    mit_hintergrund_zeichen = bool(re.search(r"\bnohup\b|\bsetsid\b|&\s*$|&\s*(?:\n|$)|>\s*\S+\s+2>&1\s*&", befehl))
    if ti.get("run_in_background") is True and not mit_hintergrund_zeichen:
        return None
    return ("WARTER-WAECHTER: job_warten.sh nur als EIGENER Bash-Aufruf mit run_in_background=true, ohne nohup/setsid/& "
            "(sonst keine Benachrichtigung beim Jobende = Leerlauf, 3x passiert: 08.12.). Aufruf wiederholen mit "
            "run_in_background=true und ohne nohup/&.")


def main():
    try:
        daten = json.load(sys.stdin)
        grund = pruefen(daten)
    except Exception:
        return 0
    if grund:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                 "permissionDecisionReason": grund}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
