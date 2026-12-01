#!/usr/bin/env python3
"""PreToolUse-Hook (Bash): blockiert `taskset -c 16-27` (nur E-Kerne), wenn KEINE volle Kette laeuft.

Anlass (Nutzer 01.12.2026, htop-Fotos): "Warum werden nur die Effizienzkerne benutzt? Ich drehe durch." Claude hatte den Schnelltest
ohne laufende Kette auf die E-Kerne 16-27 gebunden -> P-Kerne 0-15 leer. E-Kern-Bindung ist nur noetig, solange eine Kette (rcpark-kette-*)
die P-Kerne braucht. Fehler im Hook blockieren nie (exit 0).
"""
import json, os, re, subprocess, sys

# nur taskset an Befehlsposition (Zeilenanfang oder nach ; & | ( ), nicht als Text in Code/Strings (01.12.: Hook sperrte ein Python-Aenderungsskript)
MUSTER = re.compile(r"(^|[;&|(]|\n)\s*(\w+=\S*\s+)*taskset\s+(-a\s+)?-c\s*p?\s*16-27")


def kette_laeuft():
    t = os.environ.get("RCPARK_TEST_KETTE_LAEUFT")          # nur tools/test_ekern_waechter.py
    if t in ("0", "1"): return t == "1"
    out = subprocess.run(["systemctl", "--user", "list-units", "rcpark-kette-*", "--no-legend", "--state=active"],
                         capture_output=True, text=True, timeout=5).stdout
    return any(z.split()[0].endswith(".service") and "gpuwache" not in z for z in out.splitlines() if z.strip())


def main():
    try:
        d = json.load(sys.stdin)
        cmd = (d.get("tool_input") or {}).get("command", "")
        if not MUSTER.search(cmd) or kette_laeuft():
            return 0
    except Exception:
        return 0
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason":
          "KEINE KETTE LAEUFT: nicht auf E-Kerne 16-27 binden (Nutzer 01.12.: 'Warum werden nur die Effizienzkerne benutzt?'). "
          "taskset weglassen, alle Kerne 0-27 nutzen."}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
