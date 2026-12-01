#!/usr/bin/env python3
"""PreToolUse-Hook (Bash): blockiert JEDE Kernbindung per taskset auf einen Teilbereich (z. B. `taskset -c 16-27`), egal ob eine Kette laeuft.

Anlass (Nutzer 01.12.2026, ZWEI htop-Fotos): "Warum werden nur die Effizienzkerne benutzt? Ich drehe durch." Erst lief der Schnelltest ohne Kette auf E-Kernen 16-27,
dann (15:10) MIT Kette: die Stufe `bauen` nutzt nur einen Kern, 14 P-Kerne lagen brach, 12 E-Kerne ueberladen (Load 34). Die Regel "nur mit Kette binden" war falsch.
Richtig: nie binden; mit laufender Kette `nice -n 15` (die Kette behaelt Vorrang ueber die Prioritaet), Kerne 0-27 frei. Erlaubt bleibt `taskset -cp 0-27 <pid>` (Bindung aufheben)
und `taskset -cp <pid>` (abfragen). Fehler im Hook blockieren nie (exit 0).
"""
import json, os, re, subprocess, sys

# nur taskset an Befehlsposition (Zeilenanfang oder nach ; & | ( ), nicht als Text in Code/Strings (01.12.: Hook sperrte ein Python-Aenderungsskript)
MUSTER = re.compile(r"(^|[;&|(]|\n)\s*(\w+=\S*\s+)*taskset\s+(-a\s+)?-c\s*p?\s*([0-9,\-]+)")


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
        m = MUSTER.search(cmd)
        if not m or not any(c in m.group(4) for c in "-,") or m.group(4) == "0-27":    # nur Teilbereiche/Listen; reine Zahl = PID-Abfrage, 0-27 = Aufheben
            return 0
    except Exception:
        return 0
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason":
          "KEINE KERNBINDUNG (Nutzer 01.12., 2x htop-Foto: E-Kerne 100 %, P-Kerne leer): taskset weglassen. Mit laufender Kette nur `nice -n 15 <befehl>`, "
          "alle Kerne 0-27 frei. Aufheben einer Bindung: taskset -a -cp 0-27 <pid>."}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
